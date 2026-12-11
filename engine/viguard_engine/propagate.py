"""Che mọi lần xuất hiện của một giá trị đã nhận diện được (lan che).

Mô hình và luật thường bắt được một giá trị ở chỗ này nhưng sót ở chỗ khác trong cùng tài liệu: họ tên IN HOA ở
khối chữ ký, tên công ty nhắc lại ở phụ lục, số điện thoại viết lại không có từ khóa. Người nhận bản che chỉ cần thấy
một lần là biết giá trị, nên một thực thể chỉ được bảo vệ khi MỌI lần nhắc đều bị che (cách đo theo thực thể của TAB).

Quy tắc, cố ý hẹp để không che nhầm từ thường:
  - Loại chỉ gồm chữ số (SĐT, CCCD, MST...): tìm cùng dãy chữ số, cho phép khác dấu ngăn (cách, chấm, gạch), ít nhất
    8 chữ số, không dính vào dãy số dài hơn.
  - Email: cùng địa chỉ, không phân biệt hoa thường.
  - Loại chữ (họ tên, tổ chức, địa chỉ, nhãn riêng): từ 2 từ và 6 ký tự trở lên, khớp nguyên từ, khoảng trắng giữa
    các từ được phép khác nhau, không phân biệt hoa thường NHƯNG chỗ khớp phải có ít nhất một chữ hoa ("NGUYỄN VĂN AN"
    và "Nguyễn Văn An" là một; "văn minh" viết thường không bị che theo "Văn Minh").
Chỉ thêm chỗ chưa bị thực thể nào phủ; không sửa thực thể đã có. Tắt bằng policy {"propagate_values": False}
để đo đối chứng.
"""

from __future__ import annotations

import re
from bisect import bisect_left

from .entities import Entity

_DIGIT_TYPES = frozenset({"SDT", "CCCD", "CMND", "MST", "SO_THE", "STK", "BHXH"})
MIN_DIGITS = 8
MIN_WORDS = 2
MIN_CHARS = 6
MAX_VALUES = 2000  # số giá trị khác nhau tối đa đem đi tìm, giữ thời gian chạy tuyến tính theo tài liệu


def _pattern(e: Entity, value: str) -> tuple[re.Pattern[str], bool] | None:
    """(biểu thức tìm, có cần chữ hoa trong chỗ khớp) cho một giá trị; None nếu giá trị quá ngắn để lan."""
    if e.type in _DIGIT_TYPES:
        digits = re.sub(r"\D", "", value)
        if len(digits) < MIN_DIGITS:
            return None
        return re.compile(r"(?<!\d)(?<!\d[ .-])" + r"[ .\-]?".join(digits) + r"(?![ .-]?\d)"), False
    if e.type == "EMAIL":
        return re.compile(r"(?<![\w.+-])" + re.escape(value) + r"(?![\w-])", re.IGNORECASE), False
    words = value.split()
    if len(words) < MIN_WORDS or len(value) < MIN_CHARS:
        return None
    return re.compile(r"(?<!\w)" + r"\s+".join(re.escape(w) for w in words) + r"(?!\w)", re.IGNORECASE), True


class _Taken:
    """Tập đoạn đã bị phủ, kiểm tra chồng lấn bằng tìm kiếm nhị phân."""

    def __init__(self, entities: list[Entity]) -> None:
        self.spans = sorted((e.start, e.end) for e in entities)

    def free(self, start: int, end: int) -> bool:
        # Các đoạn đã có không chồng nhau và đã sắp xếp: chỉ đoạn liền trước và liền sau điểm chèn có thể chạm
        i = bisect_left(self.spans, (start, end))
        for j in (i - 1, i):
            if 0 <= j < len(self.spans):
                a, b = self.spans[j]
                if a < end and b > start:
                    return False
        return True

    def add(self, start: int, end: int) -> None:
        i = bisect_left(self.spans, (start, end))
        self.spans.insert(i, (start, end))


def propagate_values(text: str, entities: list[Entity]) -> list[Entity]:
    """Thực thể MỚI cho các lần xuất hiện khác của giá trị đã nhận diện, chưa bị thực thể nào phủ.

    entities phải không chồng lấn nhau (kết quả đã qua bước gộp chồng lấn), vị trí tính trên text đã chuẩn hóa NFC.
    """
    taken = _Taken(entities)
    seen: set[tuple[str, str]] = set()
    added: list[Entity] = []
    for e in sorted(entities, key=lambda x: (-(x.end - x.start), x.start)):  # giá trị dài trước: tên đầy đủ trước tên ngắn
        value = text[e.start:e.end]
        key = (e.type, " ".join(value.split()).casefold())
        if key in seen:
            continue
        seen.add(key)
        if len(seen) > MAX_VALUES:
            break
        found = _pattern(e, value)
        if found is None:
            continue
        pattern, needs_upper = found
        for m in pattern.finditer(text):
            if needs_upper and not any(ch.isupper() for ch in m.group()):
                continue
            if not taken.free(m.start(), m.end()):
                continue
            taken.add(m.start(), m.end())
            added.append(Entity(m.start(), m.end(), e.type, m.group(), e.score, e.source))
    return added
