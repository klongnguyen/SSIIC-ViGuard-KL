"""Điểm neo của khối chữ ký trong hợp đồng, phiếu: dùng chung cho Word (S1) và PDF/ảnh (S2).

Mô hình nhận diện chỉ đọc chữ, không thấy ảnh. Ngữ cảnh "đây là chỗ ký" lấy từ những dòng chữ đi kèm chữ ký:
"ĐẠI DIỆN BÊN A", "(Ký, ghi rõ họ tên)", "Ký tên, đóng dấu", "Signature"... Văn bản đối chiếu được bỏ dấu và
hạ chữ thường vì kết quả OCR hay mất dấu tiếng Việt.
"""

from __future__ import annotations

import re
import unicodedata

_D = str.maketrans({"đ": "d", "Đ": "d"})


def fold(text: str) -> str:
    """Hạ chữ thường, bỏ dấu, gộp khoảng trắng: 'Ký, ghi rõ họ tên' -> 'ky, ghi ro ho ten'."""
    text = unicodedata.normalize("NFD", text.translate(_D))
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return " ".join(text.casefold().split())


# Cụm nói thẳng về việc ký: đủ làm điểm neo ở bất kỳ vị trí nào trong dòng
_STRONG = re.compile(
    r"\bky\s*(?:,|ten\b|va\b|ghi\b|nhan\b|xac\b|\))"
    r"|\bky\)|\(ky\b|\bghi ro ho ten\b|\bchu ky\b|\bnguoi ky\b|\bdong dau\b|\bky va dong\b"
    r"|\bsignature\b|\bsigned by\b|\bsigned:|\bauthori[sz]ed (?:signatory|representative)\b"
    r"|\bfor and on behalf of\b|\bsign here\b"
)
# Tiêu đề khối ký: chỉ tính khi CẢ dòng là tiêu đề (câu văn "Đại diện bên A là ông..." không phải điểm neo)
_HEADING = re.compile(
    r"(?:nguoi )?dai dien(?: cua| cho)?(?: ben| party)? [a-e]"
    r"|dai dien(?: ben)? (?:thue|cho thue|mua|ban|giao|nhan|cung cap|su dung)(?: dich vu)?"
    r"|dai dien (?:hop phap|theo phap luat)"
    r"|(?:tong )?giam doc|chu tich|truong phong|ke toan truong|nguoi lao dong|nguoi su dung lao dong"
    r"|ben [a-e]|party [a-e]|the (?:buyer|seller|lessor|lessee)|buyer|seller|lessor|lessee"
)
MAX_HEADING_CHARS = 48


def is_anchor(text: str) -> bool:
    """Dòng/đoạn này có phải điểm neo của khối chữ ký không."""
    t = fold(text)
    if not t:
        return False
    if _STRONG.search(t):
        return True
    t = t.strip(" :.-–—*()[]_")
    return len(t) <= MAX_HEADING_CHARS and _HEADING.fullmatch(t) is not None


def is_caption(text: str) -> bool:
    """Dòng chú thích dưới chỗ ký ('(Ký, ghi rõ họ tên)'): chữ ký nằm PHÍA TRÊN dòng này."""
    t = fold(text)
    return bool(_STRONG.search(t))
