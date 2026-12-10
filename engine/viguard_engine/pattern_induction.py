"""P1: sinh mẫu regex (cú pháp RE2) từ vài giá trị ví dụ của quản trị viên.

Quản trị viên nhập vài mã thật ("PRJ-ALPHA-26", "PRJ-BETA-26") thay vì tự viết regex. Mỗi ví dụ được tách thành các đoạn
liền nhau: đoạn chữ, đoạn số và từng ký tự ngăn cách. Ví dụ cùng cấu trúc thì ghép theo vị trí:
  - đoạn giống hệt ở mọi ví dụ (và là chữ) giữ nguyên văn;
  - đoạn khác nhau thành lớp ký tự với độ dài nhỏ nhất–lớn nhất đã thấy ([A-Z]{4,5}, \\d{2});
  - đoạn số luôn tổng quát hóa thành \\d{n} (số năm, số thứ tự đổi theo từng mã);
  - ký tự ngăn cách (-, /, ., khoảng trắng) giữ nguyên văn.
Cấu trúc quá khác nhau (nhiều hơn MAX_SHAPES kiểu) thì từ chối thay vì đoán. Mẫu sinh ra qua đúng kiểm tra RE2 của
chính sách (custom.compile_regex), và nếu có tài liệu âm thì báo ngay những chỗ nó bắt nhầm.

Đây là thuật toán xác định, giải thích được, không phải mô hình học máy.
"""

from __future__ import annotations

import re
from collections import OrderedDict

from .custom import compile_regex
from .detect import normalize

MAX_EXAMPLES = 50
MAX_EXAMPLE_LEN = 200
MAX_SHAPES = 3
MAX_NEGATIVES = 5
MAX_NEGATIVE_CHARS = 200_000
MAX_NEGATIVE_REPORT = 10
_META = set("\\.^$*+?()[]{}|")  # "-" và "/" không cần thoát khi nằm ngoài lớp ký tự


def _esc(ch: str) -> str:
    return "\\" + ch if ch in _META else ch


def _runs(text: str) -> list[tuple[str, str]]:
    """Tách thành đoạn ("L", chữ) | ("D", số) | ("S", một ký tự ngăn cách)."""
    out: list[tuple[str, str]] = []
    for ch in text:
        kind = "L" if ch.isalpha() else "D" if ch.isdigit() else "S"
        if kind != "S" and out and out[-1][0] == kind:
            out[-1] = (kind, out[-1][1] + ch)
        else:
            out.append((kind, ch))
    return out


def _letter_class(values: list[str]) -> str:
    joined = "".join(values)
    ascii_only = joined.isascii()
    if all(v.isupper() for v in values):
        return "[A-Z]" if ascii_only else r"\p{Lu}"
    if all(v.islower() for v in values):
        return "[a-z]" if ascii_only else r"\p{Ll}"
    return "[A-Za-z]" if ascii_only else r"\p{L}"


def _quant(values: list[str]) -> str:
    lo, hi = min(map(len, values)), max(map(len, values))
    return f"{{{lo}}}" if lo == hi else f"{{{lo},{hi}}}"


def _shape_pattern(group: list[list[tuple[str, str]]]) -> str:
    parts = []
    for pos in range(len(group[0])):
        kind = group[0][pos][0]
        values = [g[pos][1] for g in group]
        if kind == "S":
            parts.append(_esc(values[0]))
        elif kind == "D":
            parts.append(r"\d" + _quant(values))
        elif len(set(values)) == 1:
            parts.append("".join(_esc(c) for c in values[0]))
        else:
            parts.append(_letter_class(values) + _quant(values))
    return "".join(parts)


def induce_pattern(examples: list[str], negatives: list[str] | None = None) -> dict:
    """Sinh mẫu regex từ ví dụ. Trả {"pattern", "shapes", "examples", "negative_matches", "negative_count", "warnings"}.

    Báo ValueError (thông báo tiếng Việt, không lặp lại nội dung ví dụ) khi ví dụ không dùng được.
    """
    cleaned: list[str] = []
    for raw in examples:
        e = " ".join(normalize(raw).split())
        if e and e not in cleaned:
            cleaned.append(e)
    cleaned = cleaned[:MAX_EXAMPLES]
    if not cleaned:
        raise ValueError("Cần ít nhất một ví dụ.")
    if any(len(e) > MAX_EXAMPLE_LEN for e in cleaned):
        raise ValueError(f"Mỗi ví dụ tối đa {MAX_EXAMPLE_LEN} ký tự.")
    if not any(c.isalnum() for e in cleaned for c in e):
        raise ValueError("Ví dụ phải có chữ cái hoặc chữ số.")

    shapes: "OrderedDict[tuple, list]" = OrderedDict()
    for e in cleaned:
        runs = _runs(e)
        key = tuple(k if k != "S" else ("S", v) for k, v in runs)  # ký tự ngăn cách nằm trong cấu trúc
        shapes.setdefault(key, []).append(runs)
    if len(shapes) > MAX_SHAPES:
        raise ValueError(f"Các ví dụ có {len(shapes)} kiểu cấu trúc khác nhau (tối đa {MAX_SHAPES}). "
                         "Hãy nhập các ví dụ cùng một kiểu, hoặc tách thành nhiều nhãn.")

    warnings: list[str] = []
    if len(cleaned) == 1:
        warnings.append("Chỉ có 1 ví dụ: phần chữ được giữ nguyên, chỉ tổng quát hóa phần số. Thêm ví dụ để mẫu tổng quát hơn.")
    groups = list(shapes.values())
    patterns = [_shape_pattern(g) for g in groups]
    body = patterns[0] if len(patterns) == 1 else "(?:" + "|".join(patterns) + ")"
    if not any(any(ch.isalpha() for _, ch in g[0] if _ == "L") for g in groups):
        warnings.append("Mẫu không có phần chữ cố định nên có thể bắt nhầm nhiều dãy khác; hãy quét thử trên tài liệu không có bí mật.")
    # \b chỉ khi mọi kiểu cấu trúc bắt đầu/kết thúc bằng chữ hoặc số ASCII (RE2 coi chữ có dấu là không phải ký tự từ,
    # ký tự ngăn cách ở đầu/cuối thì cũng không có ranh giới từ)
    def edge(index: int) -> bool:
        return all(run[index][0] != "S" and run[index][1].isascii() for g in groups for run in g)

    start = r"\b" if edge(0) else ""
    end = r"\b" if edge(-1) else ""
    pattern = start + body + end
    compiled = compile_regex(pattern)  # ValueError nếu RE2 từ chối; thông báo không lặp lại mẫu
    uncovered = [e for e in cleaned if compiled.fullmatch(e) is None]
    if uncovered:
        raise ValueError(f"Mẫu sinh ra không khớp {len(uncovered)} ví dụ; hãy kiểm tra lại ví dụ.")

    found: list[str] = []
    count = 0
    for text in (negatives or [])[:MAX_NEGATIVES]:
        for m in compiled.finditer(normalize(text)[:MAX_NEGATIVE_CHARS]):
            count += 1
            if m.group() not in found and len(found) < MAX_NEGATIVE_REPORT:
                found.append(m.group())
    if count:
        warnings.append(f"Mẫu bắt {count} chỗ trong tài liệu không chứa bí mật: hãy thêm ví dụ hoặc làm mẫu chặt hơn.")
    return {"pattern": pattern, "shapes": len(shapes), "examples": len(cleaned),
            "negative_matches": found, "negative_count": count, "warnings": warnings}
