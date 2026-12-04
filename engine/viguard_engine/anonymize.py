"""Ẩn danh và khôi phục (module M2).

Bản khung dùng mã giữ chỗ dạng [LOAI_SO] và đồng nhất thực thể theo chuỗi
đã chuẩn hóa. Các việc còn lại:
  - CK12: dữ liệu giả hợp lý (surrogate), khôi phục bền vững với biến thể mã
"""

from __future__ import annotations

import re
from collections import defaultdict

from .entities import AnonymizeResult, Entity, Mode, RestoreResult

_REDACTED = "[DA_CHE]"
_PLACEHOLDER = re.compile(r"\[([A-Z_]+_\d+)\]")


def _key(e: Entity) -> tuple[str, str]:
    return e.type, " ".join(e.text.split()).casefold()


def anonymize(text: str, entities: list[Entity], mode: Mode = Mode.REVERSIBLE) -> AnonymizeResult:
    """Thay thực thể bằng mã giữ chỗ. Cùng một giá trị luôn nhận cùng một mã."""
    codes: dict[tuple[str, str], str] = {}
    counters: dict[str, int] = defaultdict(int)
    mapping: dict[str, str] = {}
    parts: list[str] = []
    cursor = 0
    for e in sorted(entities, key=lambda x: x.start):
        if e.start < cursor:
            continue  # bỏ qua thực thể chồng lấn chưa được giải quyết
        parts.append(text[cursor:e.start])
        if mode is Mode.REDACT:
            parts.append(_REDACTED)
        else:
            k = _key(e)
            if k not in codes:
                counters[e.type] += 1
                codes[k] = f"[{e.type}_{counters[e.type]}]"
                mapping[codes[k]] = e.text
            parts.append(codes[k])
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
