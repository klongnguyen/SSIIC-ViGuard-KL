"""Số định danh không có quy tắc kiểm tra riêng, nhận theo nhãn trường (quyết định Q16 = b).

Số hộ chiếu, mã số BHXH, số thẻ BHYT không có chữ số kiểm tra như MST hay số thẻ ngân hàng. Trong biểu mẫu,
hợp đồng, hồ sơ nhân sự, chúng gần như luôn đứng sau một nhãn ("Số hộ chiếu:", "Mã số BHXH:", "Mã thẻ BHYT:")
hoặc nằm trong cột bảng có tiêu đề như vậy. Module này nhận số theo ba cách:

1. Nhãn đứng trước trên cùng dòng, giữa nhãn và số không có chữ số nào khác (để "BHXH 8%: 1.029.000" không bị
   gán nhầm), trong vòng _GAP ký tự.
2. Nhãn chiếm trọn dòng ngay trước (ô nhãn và ô giá trị của bảng Word nằm trên hai dòng liền nhau).
3. Cột của bảng chữ (ngăn bằng "|" hoặc tab) có tiêu đề là nhãn. Áp dụng cả cho STK, CMND: hai loại này cần từ
   khóa ngữ cảnh, mà trong bảng thì từ khóa nằm ở dòng tiêu đề, cách xa giá trị.

Mã số thuế cũng được nhận theo nhãn ("MST:", "Mã số thuế:", "Tax code:", hoặc cột MST), bổ sung cho luật có chữ
số kiểm tra ở detect.py: (a) số viết tách tùy ý ("0 3 1 2 3 4 5 6 7 8" trong ô biểu mẫu, "031 234 5678"), (b) số có
chữ số kiểm tra sai (gõ nhầm, số mẫu) khi nhãn đứng sát số, (c) MST cá nhân 12 chữ số: từ 01/7/2025 số định danh cá
nhân thay mã số thuế của cá nhân (Thông tư 86/2024/TT-BTC), nên số 12 chữ số đúng cấu trúc CCCD đứng sau nhãn MST
mang loại MST.

Mỗi loại có hình dạng giá trị riêng. Riêng mã BHXH: số 10 chữ số là dạng chuẩn; nếu nhãn đứng sát số (chỉ cách
bởi dấu hai chấm, "số", "mã số") thì nhận dãy 6–15 chữ số, vì người dùng hay ghi tắt. Số kèm "%", "đồng" hoặc có
dấu ngăn hàng nghìn là số tiền, tỉ lệ, không nhận. Số 12 chữ số là CCCD hợp lệ thì để luật CCCD xử lý (từ
01/7/2025 mã số BHXH của công dân là số định danh cá nhân).
"""

from __future__ import annotations

import re

from . import validators as v
from .entities import Entity, EntitySource

_GAP = 40  # số ký tự tối đa từ cuối nhãn tới đầu số, trên cùng dòng

# Nhãn (so trên chữ đã casefold)
_LABELS: dict[str, str] = {
    "HO_CHIEU": r"hộ\s+chiếu|ho\s+chieu|passport",
    "BHXH": r"bhxh|bảo\s+hiểm\s+xã\s+hội|bao\s+hiem\s+xa\s+hoi|sổ\s+bảo\s+hiểm|social\s+insurance",
    "BHYT": r"bhyt|bảo\s+hiểm\s+y\s+tế|bao\s+hiem\s+y\s+te|health\s+insurance",
    "MST": r"mst|mã\s+số\s+thuế|ma\s+so\s+thue|mã\s+số\s+doanh\s+nghiệp|mã\s+doanh\s+nghiệp|tax\s+code|tax\s+id"
           r"|tax\s+identification\s+number",
}
# Tiêu đề cột cho các loại cần từ khóa ngữ cảnh (chỉ dùng ở cách 3)
_COLUMN_ONLY: dict[str, str] = {
    "STK": r"số\s+tài\s+khoản|tài\s+khoản|so\s+tai\s+khoan|stk|account",
    "CMND": r"cmnd|cmtnd|chứng\s+minh",
}
# Tiêu đề cột nói về tiền, tỉ lệ ("Khấu trừ BHXH", "Mức đóng BHYT"): không phải cột số định danh
_MONEY_HEADER = re.compile(r"tiền|khấu\s+trừ|mức|đóng|lương|tỷ\s+lệ|tỉ\s+lệ|%|phí|thực\s+lĩnh|số\s+dư|amount")

_LABEL_RE = {t: re.compile(rf"(?<!\w)(?:{p})(?!\w)") for t, p in _LABELS.items()}
_COLUMN_RE = {t: re.compile(rf"(?<!\w)(?:{p})(?!\w)") for t, p in {**_LABELS, **_COLUMN_ONLY}.items()}

# Hình dạng giá trị
_VALUE = {
    # Hộ chiếu Việt Nam: 1 chữ cái + 7 chữ số; nhiều nước khác: 1–2 chữ cái + 6–8 chữ số
    "HO_CHIEU": re.compile(r"(?<![\w-])[A-Z]{1,2}\d{6,8}(?![\w-])"),
    # Dãy chữ số liền; không dính số khác, không phải số tiền "1.029.000", tỉ lệ "8%"
    "BHXH": re.compile(r"(?<![\w.,/-])\d{6,15}(?![\w%/-])(?![.,]\d)"),
    # Thẻ BHYT: 2 chữ cái mã đối tượng + 1 số mức hưởng + 2 số mã tỉnh + 10 số BHXH
    "BHYT": re.compile(r"(?<![\w-])[A-Z]{2}\d{13}(?![\w-])"),
    # MST: 10 chữ số có thể ngăn bằng cách/chấm giữa bất kỳ chữ số nào, kèm mã chi nhánh 3 số; hoặc 12 chữ số (MST cá nhân)
    "MST": re.compile(r"(?<![\w.,/-])\d(?:[ .]?\d){9}(?:[ \t]*[-–][ \t]*\d{3}|\d{3}|(?:[ .]?\d){2})?(?![\w%/-])(?![.,]?\d)"),
}
_CELL_VALUE = {
    **_VALUE,
    "STK": re.compile(r"\d(?:[ .-]?\d){7,18}"),
    "CMND": re.compile(r"\d{9}|\d{3}([ .-])\d{3}\1\d{3}"),
}
_CELL_CHECK = {"STK": v.is_valid_bank_account, "CMND": v.is_valid_cmnd}
_THOUSANDS = re.compile(r"\d{1,3}(?:\.\d{3})+")

# Nhãn đứng sát số: chỉ có dấu câu, "số", "mã số", "no." ở giữa
_TIGHT_GAP = re.compile(r"[\s:：.()\-–]*(?:(?:mã\s+)?số|mã|no|number|code)?[\s:：.\-–]*")
_MONEY_AFTER = re.compile(r"\s*(?:%|đồng|đ\b|vnđ|vnd|triệu|nghìn|ngàn)", re.IGNORECASE)
_STRICT_BHXH_LEN = 10


def _bhxh_ok(text: str, m: re.Match[str], tight: bool) -> bool:
    digits = m.group()
    if _MONEY_AFTER.match(text, m.end()):
        return False
    if len(digits) == 12 and v.is_valid_cccd(digits):
        return False  # mã BHXH là số định danh: luật CCCD bắt
    if v.is_dummy_number(digits):
        return False
    return len(digits) == _STRICT_BHXH_LEN or tight


def _mst_ok(text: str, m: re.Match[str], tight: bool) -> bool:
    value = m.group()
    if _MONEY_AFTER.match(text, m.end()) or _THOUSANDS.fullmatch(value):
        return False  # số tiền "1.029.000.000 đồng", không phải mã số thuế
    digits = v.only_digits(value)
    if v.is_dummy_number(digits):
        return False
    if len(digits) == 12:
        return v.is_valid_cccd(digits)  # MST cá nhân là số định danh
    if len(digits) not in (10, 13) or (len(digits) == 13 and digits[10:] == "000"):
        return False
    # Chữ số kiểm tra sai vẫn nhận khi nhãn đứng sát số: bỏ sót một MST đắt hơn che thừa một dãy số
    return v.is_valid_mst(digits) or tight


def _label_before(text: str, start: int, label: re.Pattern[str]) -> tuple[bool, bool]:
    """(có nhãn, nhãn đứng sát) cho số bắt đầu ở start."""
    line_start = text.rfind("\n", 0, start) + 1
    before = text[max(line_start, start - _GAP - 30):start].casefold()  # 30: chỗ cho chính nhãn
    last = None
    for m in label.finditer(before):
        if len(before) - m.end() <= _GAP and not any(ch.isdigit() for ch in before[m.end():]):
            last = m
    if last is not None:
        return True, _TIGHT_GAP.fullmatch(before[last.end():]) is not None
    # Cách 2: số đứng đầu dòng, dòng trước chỉ là nhãn
    if text[line_start:start].strip() == "" and line_start > 0:
        prev_start = text.rfind("\n", 0, line_start - 1) + 1
        prev = text[prev_start:line_start - 1].strip().casefold()
        m = None
        for m in label.finditer(prev):
            pass
        if m is not None and not any(ch.isdigit() for ch in prev[m.end():]) and len(prev) <= _GAP + 20:
            return True, _TIGHT_GAP.fullmatch(prev[m.end():]) is not None
    return False, False


def _by_label(text: str) -> list[Entity]:
    found = []
    for t, value in _VALUE.items():
        for m in value.finditer(text):
            has, tight = _label_before(text, m.start(), _LABEL_RE[t])
            if not has or (t == "BHXH" and not _bhxh_ok(text, m, tight)) or (t == "MST" and not _mst_ok(text, m, tight)):
                continue
            found.append(Entity(m.start(), m.end(), t, m.group(), 1.0, EntitySource.REGEX))
    return found


_CELL = re.compile(r"[^|\t\n]+")


def _cells(text: str, start: int, end: int) -> list[tuple[int, int]]:
    """Vị trí (đầu, cuối) của từng ô trên dòng [start, end), đã bỏ khoảng trắng hai bên."""
    out = []
    for m in _CELL.finditer(text, start, end):
        a, b = m.start(), m.end()
        while a < b and text[a].isspace():
            a += 1
        while b > a and text[b - 1].isspace():
            b -= 1
        out.append((a, b))
    return out


def _by_column(text: str) -> list[Entity]:
    found = []
    lines, pos = [], 0
    for line in text.split("\n"):
        lines.append((pos, pos + len(line)))
        pos += len(line) + 1
    columns: dict[int, str] = {}
    width = 0
    for start, end in lines:
        row = text[start:end]
        if "|" not in row and "\t" not in row:
            columns, width = {}, 0  # hết bảng
            continue
        cells = _cells(text, start, end)
        header = {}
        for i, (a, b) in enumerate(cells):
            name = text[a:b].casefold()
            for t, label in _COLUMN_RE.items():
                if label.search(name) and not _CELL_VALUE[t].search(text[a:b]):
                    if t not in ("BHXH", "BHYT") or not _MONEY_HEADER.search(name):
                        header[i] = t
                    break
        if header:
            columns, width = header, len(cells)
            continue
        if not columns or len(cells) != width:
            continue
        for i, t in columns.items():
            a, b = cells[i]
            m = _CELL_VALUE[t].fullmatch(text, a, b)
            if m is None:
                continue
            check = _CELL_CHECK.get(t)
            if check is not None and not check(m.group()):
                continue
            if t == "BHXH" and not _bhxh_ok(text, m, tight=True):
                continue
            if t == "MST" and not _mst_ok(text, m, tight=True):
                continue
            found.append(Entity(a, b, t, m.group(), 1.0, EntitySource.REGEX))
    return found


def detect_labeled_ids(text: str) -> list[Entity]:
    """Số hộ chiếu, mã số BHXH, số thẻ BHYT, mã số thuế theo nhãn; STK, CMND, và các loại trên theo tiêu đề cột bảng."""
    return _by_label(text) + _by_column(text)
