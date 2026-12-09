"""Ẩn danh và khôi phục (module M2).

Bản khung dùng mã giữ chỗ dạng [LOAI_SO] và đồng nhất thực thể theo chuỗi
đã chuẩn hóa. Các việc còn lại:
  - CK12: dữ liệu giả hợp lý (surrogate), khôi phục bền vững với biến thể mã
"""

from __future__ import annotations

import re
from collections import defaultdict

from .detect import normalize
from .entities import AnonymizeResult, Entity, Mode, RestoreResult

_REDACTED = "[DA_CHE]"
# Mã loại bắt đầu bằng chữ, cho phép chữ số (nhãn tùy biến "Mã dự án 2026" -> [MA_DU_AN_2026_1]), quyết định Q7
_PLACEHOLDER = re.compile(r"\[([A-Z][A-Z0-9_]*_\d+)\]")

# Loại chỉ gồm chữ số: "0912.345.678" và "0912345678" là cùng một số, nhận cùng một mã (Mục 3.4.4)
_NUMERIC_TYPES = frozenset({"SDT", "CCCD", "CMND", "MST", "SO_THE", "STK", "BHXH"})


def _key(e: Entity) -> tuple[str, str]:
    if e.type in _NUMERIC_TYPES:
        digits = re.sub(r"\D", "", e.text)
        if e.type == "SDT" and digits.startswith("84") and len(digits) == 11:
            digits = "0" + digits[2:]  # +84 912 345 678 và 0912 345 678 là cùng một số
        return e.type, digits
    return e.type, " ".join(e.text.split()).casefold()


def plan_replacements(text: str, entities: list[Entity],
                      mode: Mode = Mode.REVERSIBLE) -> tuple[list[tuple[Entity, str]], dict[str, str]]:
    """Gán mã giữ chỗ cho từng thực thể (theo vị trí tăng dần). Cùng một giá trị luôn nhận cùng một mã.

    text phải đã chuẩn hóa NFC. Báo ValueError nếu một thực thể không khớp văn bản hoặc hai thực thể
    chồng lấn: bỏ qua lặng lẽ sẽ để lọt một phần dữ liệu gốc ra ngoài.
    Dùng chung cho văn bản (anonymize) và tài liệu (docx_mask), để cách đánh số giống nhau.
    """
    codes: dict[tuple[str, str], str] = {}
    counters: dict[str, int] = defaultdict(int)
    mapping: dict[str, str] = {}
    plan: list[tuple[Entity, str]] = []
    cursor = 0
    for e in sorted(entities, key=lambda x: x.start):
        if e.start < cursor:
            raise ValueError(f"Thực thể chồng lấn tại vị trí {e.start}")
        if e.start < 0 or e.end > len(text) or e.end <= e.start or text[e.start:e.end] != normalize(e.text):
            raise ValueError(f"Thực thể {e.type} tại {e.start}..{e.end} không khớp văn bản đã chuẩn hóa NFC")
        if mode is Mode.REDACT:
            plan.append((e, _REDACTED))
        else:
            k = _key(e)
            if k not in codes:
                counters[e.type] += 1
                codes[k] = f"[{e.type}_{counters[e.type]}]"
                mapping[codes[k]] = e.text
            plan.append((e, codes[k]))
        cursor = e.end
    return plan, mapping


def anonymize(text: str, entities: list[Entity], mode: Mode = Mode.REVERSIBLE) -> AnonymizeResult:
    """Thay thực thể bằng mã giữ chỗ. Cùng một giá trị luôn nhận cùng một mã.

    text được chuẩn hóa NFC giống detect(), nên vị trí từ detect() luôn khớp.
    Báo ValueError nếu một thực thể không khớp văn bản hoặc hai thực thể chồng lấn.
    """
    text = normalize(text)
    plan, mapping = plan_replacements(text, entities, mode)
    parts: list[str] = []
    cursor = 0
    for e, code in plan:
        parts.append(text[cursor:e.start])
        parts.append(code)
        cursor = e.end
    parts.append(text[cursor:])
    return AnonymizeResult("".join(parts), mapping if mode is Mode.REVERSIBLE else {}, list(entities))


def restore(text: str, mapping: dict[str, str]) -> RestoreResult:
    """Thay mã giữ chỗ trong phản hồi của LLM bằng giá trị gốc."""
    unresolved: list[str] = []

    def repl(m: re.Match[str]) -> str:
        code = m.group(0)
        if code in mapping:
            return mapping[code]
        unresolved.append(code)
        return code

    # TODO(CK12): chấp nhận biến thể mất ngoặc, đổi hoa thường, thêm dấu
    return RestoreResult(_PLACEHOLDER.sub(repl, text), unresolved)
