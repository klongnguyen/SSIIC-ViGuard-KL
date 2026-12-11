"""Kiểm tra tính hợp lệ của định danh có cấu trúc (việc VL07).

Mỗi hàm nhận chuỗi đã được regex bắt và trả True nếu chuỗi đúng quy tắc,
giúp loại bỏ các dãy số trùng định dạng nhưng không phải định danh
(ví dụ mã đơn hàng 12 số).
"""

from __future__ import annotations

import re
from datetime import date

_DIGITS = re.compile(r"\D")

# Trọng số chữ số kiểm tra của mã số thuế, đối chiếu với python-stdnum (stdnum.vn.mst)
_MST_WEIGHTS = (31, 29, 23, 19, 17, 13, 7, 5, 3)

# Mã nơi đăng ký khai sinh (3 chữ số đầu của số CCCD) của 63 tỉnh, thành phố
# trước đợt sắp xếp năm 2025, theo Thông tư 07/2016/TT-BCA (sửa đổi bởi Thông tư 59/2021/TT-BCA).
# Số CCCD đã cấp giữ nguyên mã cũ sau khi sáp nhập tỉnh, nên danh sách này vẫn dùng được.
# Trưởng nhóm đã đối chiếu đủ 63 mã với phụ lục ngày 07/12/2026 (docs/doi-chieu-ma-tinh-cccd.md, quyết định Q2).
CCCD_PROVINCE_CODES: frozenset[str] = frozenset(
    "001 002 004 006 008 010 011 012 014 015 017 019 020 022 024 025 026 027 030 031 "
    "033 034 035 036 037 038 040 042 044 045 046 048 049 051 052 054 056 058 060 062 "
    "064 066 067 068 070 072 074 075 077 079 080 082 083 084 086 087 089 091 092 093 "
    "094 095 096".split()
)
assert len(CCCD_PROVINCE_CODES) == 63

# Chữ số thứ 4 mã hóa giới tính và thế kỷ sinh: 0, 1 là thế kỷ 20; 2, 3 là thế kỷ 21.
# Các giá trị 4–9 ứng với thế kỷ 22 trở đi nên chưa thể xuất hiện trên giấy tờ thật.
_CCCD_CENTURY_DIGITS = "0123"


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


def is_dummy_number(digits: str) -> bool:
    """Dãy số "điền cho có": toàn một chữ số (000000000) hoặc tăng/giảm liên tiếp (123456789).

    Hay gặp trong biểu mẫu và tài liệu hướng dẫn, không phải định danh của ai.
    """
    if len(set(digits)) == 1:
        return True
    steps = {(int(b) - int(a)) % 10 for a, b in zip(digits, digits[1:])}
    return steps == {1} or steps == {9}


def is_valid_cccd(value: str) -> bool:
    """Số CCCD 12 số: mã tỉnh hợp lệ, chữ số giới tính/thế kỷ hợp lệ, năm sinh không ở tương lai."""
    digits = only_digits(value)
    if len(digits) != 12 or is_dummy_number(digits[3:]):
        return False
    if digits[:3] not in CCCD_PROVINCE_CODES or digits[3] not in _CCCD_CENTURY_DIGITS:
        return False
    birth_year = (1900 if digits[3] in "01" else 2000) + int(digits[4:6])
    return birth_year <= date.today().year


def is_valid_cmnd(value: str) -> bool:
    """CMND 9 số (mẫu cũ), hoặc CMND 12 số (cấp 2012–2016, cùng cấu trúc với số định danh/CCCD).

    9 số không có quy tắc kiểm tra chung nên chỉ loại dãy điền cho có; 12 số phải đúng cấu trúc CCCD.
    Bộ nhận diện còn bắt buộc có từ khóa "CMND"/"chứng minh" ngay trước (loại theo nhãn trên giấy tờ)."""
    digits = only_digits(value)
    if len(digits) == 12:
        return is_valid_cccd(digits)
    return len(digits) == 9 and not is_dummy_number(digits)


def is_valid_bank_account(value: str) -> bool:
    """Số tài khoản ngân hàng 8–19 số. Không có quy tắc kiểm tra chung nên chỉ loại
    dãy điền cho có; bộ nhận diện còn bắt buộc có từ khóa "STK" hoặc tên ngân hàng."""
    digits = only_digits(value)
    return 8 <= len(digits) <= 19 and not is_dummy_number(digits)


_MOBILE_PREFIXES = ("03", "05", "07", "08", "09")


def is_valid_mobile(value: str) -> bool:
    """Số di động Việt Nam 10 số, chấp nhận tiền tố +84 hoặc 84."""
    digits = only_digits(value)
    if digits.startswith("84") and len(digits) == 11:
        digits = "0" + digits[2:]
    return len(digits) == 10 and digits.startswith(_MOBILE_PREFIXES)


# Mã vùng điện thoại cố định sau đợt chuyển đổi mã vùng năm 2017: 0 + mã vùng + số thuê bao luôn đủ 11 chữ số
# (Hà Nội 24, TP.HCM 28 kèm 8 số; 61 tỉnh còn lại mã 3 số 2xx kèm 7 số). 63 mã, cần đối chiếu với văn bản gốc như Q2.
LANDLINE_AREA_CODES: frozenset[str] = frozenset(
    "24 28 203 204 205 206 207 208 209 210 211 212 213 214 215 216 218 219 220 221 222 225 226 227 228 229 "
    "232 233 234 235 236 237 238 239 251 252 254 255 256 257 258 259 260 261 262 263 269 270 271 272 273 274 "
    "275 276 277 290 291 292 293 294 296 297 299".split()
)
assert len(LANDLINE_AREA_CODES) == 63


def phone_digits(value: str) -> str:
    """Chữ số của một số điện thoại, đưa tiền tố quốc gia (+84, 84, (+84) (0)) về số 0 đầu."""
    digits = only_digits(value)
    if digits.startswith("840") and len(digits) in (12, 13):  # (+84) (0) 28 ...: bỏ "84", giữ số 0
        return digits[2:]
    if digits.startswith("84") and len(digits) in (11, 12):
        return "0" + digits[2:]
    return digits


def is_valid_landline(value: str) -> bool:
    """Số cố định Việt Nam dạng mới: 11 chữ số, bắt đầu 02 và mã vùng nằm trong 63 mã."""
    digits = phone_digits(value)
    return (len(digits) == 11 and digits.startswith("02")
            and (digits[1:3] in LANDLINE_AREA_CODES or digits[1:4] in LANDLINE_AREA_CODES))


# Đầu số di động 11 chữ số trước khi chuyển sang 10 chữ số (2018): 012x, 016x, 0186, 0188, 0199.
# Vẫn gặp trong hợp đồng, hồ sơ cũ; là số cá nhân nên nhận mặc định (cần từ khóa vì dãy 11 số dễ trùng số khác).
OLD_MOBILE_PREFIXES = frozenset({f"012{d}" for d in "0123456789"} | {f"016{d}" for d in "23456789"}
                                | {"0186", "0188", "0199"})


def is_old_mobile(value: str) -> bool:
    """Số di động 11 chữ số đầu cũ (0168 123 4567, +84 168 123 4567)."""
    digits = phone_digits(value)
    return len(digits) == 11 and digits[:4] in OLD_MOBILE_PREFIXES and not is_dummy_number(digits[4:])


def is_phone_number(value: str) -> bool:
    """Dãy có hình dạng số điện thoại trong nước (0 + 9–10 chữ số): số bàn mã vùng cũ, số chưa chuẩn.

    Không có quy tắc kiểm tra riêng nên bộ nhận diện bắt buộc có từ khóa (điện thoại, ĐT, Tel, Fax...) ngay trước."""
    digits = phone_digits(value)
    return 10 <= len(digits) <= 11 and digits[0] == "0" and not is_dummy_number(digits[1:])


def is_valid_hotline(value: str) -> bool:
    """Tổng đài 1800/1900 (8 hoặc 10 chữ số); bộ nhận diện bắt buộc có từ khóa ngữ cảnh."""
    digits = only_digits(value)
    return len(digits) in (8, 10) and digits[:4] in ("1800", "1900")


# --- Kiểm hình thức theo loại (dùng chung cho lọc gợi ý lớp 2 và kiến trúc lai) ---

_EMAIL_FULL = re.compile(r"[^@\s]+@[^@\s]+\.[A-Za-z]{2,}")
_DATE_PARTS = re.compile(r"(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4})")


def is_valid_date(value: str) -> bool:
    """Ngày dd/mm/yyyy có thật, từ năm 1900 và không ở tương lai."""
    m = _DATE_PARTS.search(value)
    if not m:
        return False
    d, mo, y = (int(x) for x in m.groups())
    try:
        born = date(y, mo, d)
    except ValueError:
        return False
    return 1900 <= y and born <= date.today()


def form_ok(vtype: str, value: str) -> bool:
    """Giá trị có đúng hình thức của loại không (SDT, STK, SO_THE, DINH_DANH, NGAY_SINH, EMAIL). Loại khác: True."""
    if vtype == "SDT":
        return is_phone_number(value)
    if vtype == "STK":
        return is_valid_bank_account(value)
    if vtype == "SO_THE":
        return is_valid_luhn(value)
    if vtype == "DINH_DANH":
        digits = only_digits(value)
        return len(digits) in (9, 12) and not is_dummy_number(digits)
    if vtype == "NGAY_SINH":
        return is_valid_date(value)
    if vtype == "EMAIL":
        return _EMAIL_FULL.fullmatch(value.strip()) is not None
    return True
