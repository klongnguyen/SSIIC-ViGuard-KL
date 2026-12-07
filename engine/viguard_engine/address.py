"""Bắt địa chỉ theo nhãn đứng trước ("Địa chỉ:", "Trụ sở:", "Address:"), không cần mô hình.

Mô hình hay cắt địa chỉ dài thành mảnh và gần như bỏ qua địa chỉ tiếng Anh kiểu Việt
("51 highway, 5 quarter, 10 hamlet, Phuoc An commune"). Trong hợp đồng, hóa đơn, hồ sơ, địa chỉ
gần như luôn đứng sau một nhãn, nên lấy trọn phần sau nhãn tới hết trường là cách chắc và dễ giải thích.

Phần sau nhãn kết thúc ở: xuống dòng, dấu chấm phẩy, dấu chấm hết câu (trừ "TP.", "P.", "Q."...),
hoặc nhãn trường khác ("Điện thoại:", "MST:", ", Tel 028..."). Dài quá _MAX_LEN thì cắt ở dấu phẩy gần nhất.
"""

from __future__ import annotations

import re

from .entities import Entity, EntitySource

_VI_LABEL = (
    r"địa chỉ(?:[ \t]+(?:trụ sở(?:[ \t]+chính)?|thường trú|tạm trú|cư trú|liên hệ|liên lạc|giao hàng|nhận hàng"
    r"|công ty|nhà|văn phòng|chi nhánh|nhà máy|kho|xuất hóa đơn|xuất hoá đơn))?"
    r"|trụ sở(?:[ \t]+chính)?|văn phòng đại diện|nơi cư trú|nơi thường trú|nơi ở hiện (?:tại|nay)"
    r"|chỗ ở hiện (?:tại|nay)|nơi đăng ký hộ khẩu thường trú|hộ khẩu thường trú|quê quán|nguyên quán"
)
_EN_LABEL = (
    r"(?:registered|head|business|office|permanent|home|mailing|contact|delivery|billing|residential|current)?"
    r"[ \t]*address|head office|registered office"
)
_LABEL = re.compile(
    rf"(?<!\w)(?:(?P<vi>{_VI_LABEL})|(?P<en>{_EN_LABEL}))(?!\w)"
    r"[ \t]*(?:\([^)\n]{0,40}\))?[ \t]*(?P<colon>[:：])?[ \t]*",
    re.IGNORECASE,
)
# Không có dấu hai chấm thì phần sau nhãn tiếng Việt phải mở đầu bằng số hoặc từ chỉ đơn vị địa chỉ
# ("địa chỉ 140 Lê Trọng Tấn", "địa chỉ số 5..."), để "theo địa chỉ Facebook" không bị bắt
_UNIT_START = re.compile(
    r"\d|(?:số|đường|phố|thôn|ấp|xóm|khu|tổ|lô|ngõ|ngách|hẻm|kiệt|phường|xã|thị trấn|quận|huyện|thị xã"
    r"|thành phố|tp|tỉnh|tầng|căn hộ|km|quốc lộ|tỉnh lộ|khóm|bản)(?!\w)",
    re.IGNORECASE,
)
# Nhãn đứng trước không phải địa chỉ bưu chính: "Địa chỉ email:", "IP address:", "Wallet address:"
_NOT_POSTAL_BEFORE = re.compile(r"(?:e-?mail|ip|mac|web|wallet|server|url)[ \t]*$", re.IGNORECASE)
_NOT_POSTAL_AFTER = re.compile(r"(?:e-?mail|thư điện tử|ip|mac|web(?:site)?|url|http)(?!\w)", re.IGNORECASE)

_FIELD = (
    r"điện thoại|số điện thoại|sđt|đt|di động|tel|phone|mobile|fax|e-?mail|website|mst|mã số thuế"
    r"|mã số doanh nghiệp|tax code|đại diện|người đại diện|represented by|tài khoản|số tài khoản|stk|account"
    r"|cccd|cmnd|căn cước|ngày sinh|date of birth|chức vụ|position|địa chỉ|address"
)
_END = re.compile(
    r"\n|;"
    rf"|[ \t]*[,\-–|]?[ \t]*(?<!\w)(?:{_FIELD})(?!\w)[ \t]*[:：]"  # nhãn trường khác kèm dấu hai chấm
    rf"|[ \t]*[,\-–|][ \t]*(?:{_FIELD})(?!\w)[ \t]*\+?\d"  # ", Tel 028...": sau dấu ngăn cách, theo sau là số
    r"|\.(?=\s|$)",
    re.IGNORECASE,
)
# Từ viết tắt kết thúc bằng dấu chấm nằm giữa địa chỉ: "TP. Hồ Chí Minh", "Q. 1", "St. Mary"
_ABBR_BEFORE_DOT = frozenset({"tp", "p", "q", "tx", "tt", "h", "x", "st", "no", "rd", "ave", "dist", "apt", "str"})
_MAX_LEN = 200
_TRIM = " \t,.;:-–"


def _value_end(text: str, start: int) -> int:
    pos = start
    limit = min(len(text), start + _MAX_LEN)
    while (m := _END.search(text, pos, limit)) is not None:
        if m.group() == ".":
            word = re.search(r"(\w+)$", text[start:m.start()])
            if word and word.group(1).casefold() in _ABBR_BEFORE_DOT:
                pos = m.end()
                continue
        return m.start()
    if limit < len(text) and text[limit] not in "\n":
        # Quá dài mà chưa gặp điểm kết thúc: cắt ở dấu phẩy cuối cùng để không cắt giữa một cụm
        comma = text.rfind(",", start, limit)
        return comma if comma > start else limit
    return limit


def detect_labeled_addresses(text: str) -> list[Entity]:
    found: list[Entity] = []
    for m in _LABEL.finditer(text):
        start = m.end()
        if start >= len(text) or text[start] in "\n\r":
            continue  # nhãn đứng riêng (tiêu đề cột trong bảng): giá trị ở ô khác, để mô hình xử lý
        if _NOT_POSTAL_BEFORE.search(text[max(0, m.start() - 12):m.start()]) or _NOT_POSTAL_AFTER.match(text, start):
            continue
        if m.group("colon") is None:
            if m.group("en") is not None or not _UNIT_START.match(text, start):
                continue
        elif not (text[start].isupper() or text[start].isdigit()):
            continue
        end = _value_end(text, start)
        while end > start and text[end - 1] in _TRIM:
            end -= 1
        value = text[start:end]
        if len(value) < 5 or not any(ch.isalpha() for ch in value):
            continue
        found.append(Entity(start, end, "DIA_CHI", value, 1.0, EntitySource.REGEX))
    return found
