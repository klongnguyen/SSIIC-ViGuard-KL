"""Kiểm tra tính hợp lệ của định danh có cấu trúc (việc VL07).

Mỗi hàm nhận chuỗi đã được regex bắt và trả True nếu chuỗi đúng quy tắc,
giúp loại bỏ các dãy số trùng định dạng nhưng không phải định danh
(ví dụ mã đơn hàng 12 số).
"""

from __future__ import annotations

import re

_DIGITS = re.compile(r"\D")

# Trọng số chữ số kiểm tra của mã số thuế, đối chiếu với python-stdnum (stdnum.vn.mst)
_MST_WEIGHTS = (31, 29, 23, 19, 17, 13, 7, 5, 3)

# TODO(VL07): điền danh sách mã tỉnh hợp lệ (3 chữ số đầu của số CCCD)
# theo văn bản quy định của Bộ Công an. Khi còn rỗng, chỉ kiểm tra độ dài.
CCCD_PROVINCE_CODES: frozenset[str] = frozenset()


def only_digits(value: str) -> str:
    return _DIGITS.sub("", value)


def is_valid_mst(value: str) -> bool:
    """Mã số thuế 10 số, hoặc 13 số dạng 10 số + mã chi nhánh 3 số (có thể có dấu gạch)."""
    digits = only_digits(value)
    if len(digits) not in (10, 13):
        return False
    if len(digits) == 13 and digits[10:] == "000":
        return False
    total = sum(w * int(d) for w, d in zip(_MST_WEIGHTS, digits[:9]))
    check = 10 - (total % 11)
    return check < 10 and check == int(digits[9])


def is_valid_luhn(value: str) -> bool:
    """Thuật toán Luhn (ISO/IEC 7812-1) cho số thẻ thanh toán 12–19 số."""
    digits = only_digits(value)
    if not 12 <= len(digits) <= 19:
        return False
    total = 0
    for i, ch in enumerate(reversed(digits)):
        d = int(ch)
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def is_valid_cccd(value: str) -> bool:
    """Số CCCD 12 số; kiểm tra mã tỉnh khi đã có danh sách."""
    digits = only_digits(value)
    if len(digits) != 12:
        return False
    if CCCD_PROVINCE_CODES and digits[:3] not in CCCD_PROVINCE_CODES:
        return False
    return True


_MOBILE_PREFIXES = ("03", "05", "07", "08", "09")


def is_valid_mobile(value: str) -> bool:
    """Số di động Việt Nam 10 số, chấp nhận tiền tố +84 hoặc 84."""
    digits = only_digits(value)
    if digits.startswith("84") and len(digits) == 11:
        digits = "0" + digits[2:]
    return len(digits) == 10 and digits.startswith(_MOBILE_PREFIXES)
