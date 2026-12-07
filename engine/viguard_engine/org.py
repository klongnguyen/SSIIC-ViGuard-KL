"""Bắt tên doanh nghiệp theo loại hình pháp lý ("Công ty TNHH ...", "... CO., LTD"), không cần mô hình.

Chạy thử trên một hợp đồng song ngữ: cùng một dòng "CÔNG TY TNHH ... VI NA", chạy riêng thì mô hình cho 0,85,
chạy trong cả văn bản thì chỉ còn 0,37 (dưới ngưỡng 0,50), nên tên bên ký hợp đồng bị lọt. Tên có loại hình
pháp lý là tổ chức chắc chắn, bắt bằng quy tắc thì không phụ thuộc điểm của mô hình.

Tên tiếng Việt: sau "Công ty <loại hình>" lấy các từ viết hoa chữ đầu, số, hoặc từ chỉ ngành nghề hay gặp
("thương mại", "dịch vụ"...). Gặp từ khác ("đã", "có", "mã số thuế"...) hoặc dấu câu thì dừng, để không nuốt câu.
"""

from __future__ import annotations

import re

from .entities import Entity, EntitySource

_FORM = (
    r"trách nhiệm hữu hạn(?:[ \t]+(?:một|hai)[ \t]+thành viên(?:[ \t]+trở lên)?)?|tnhh(?:[ \t]+(?:mtv|một thành viên|hai thành viên(?: trở lên)?))?"
    r"|cổ phần|cp|hợp danh|liên doanh"
)
_VI_HEAD = re.compile(rf"(?<!\w)(?:công[ \t]+ty|cty)[ \t]+(?:{_FORM})(?!\w)", re.IGNORECASE)
# Từ viết thường được phép nằm trong tên ("Công ty TNHH Thương mại và Dịch vụ Sao Việt")
_LOWER_OK = frozenset(
    "thương mại dịch vụ xây dựng sản xuất đầu tư phát triển công nghệ kỹ thuật kĩ xuất nhập khẩu và vận tải du lịch "
    "tư vấn giải pháp phần mềm thiết bị vật tư kinh doanh tổng hợp quốc tế thực phẩm hóa hoá chất điện tử viễn thông "
    "truyền thông quảng cáo bất động sản năng lượng môi trường may mặc nông nghiệp giáo dục y tế dược in ấn bao bì "
    "logistics cơ khí nhựa gas khí đốt xăng dầu tài chính bảo hiểm chứng khoán an ninh bảo vệ".split()
)
_NAME_WORD = re.compile(r"[\w&'’.-]+")
_EN = re.compile(
    r"(?<![\w&])((?:[A-Z0-9][\w&'’.-]*[ \t]+){0,6}?[A-Z0-9][\w&'’.-]*),?[ \t]+"
    r"(?:CO\.?,?[ \t]*LTD\.?|COMPANY[ \t]+LIMITED|JOINT[ \t]+STOCK[ \t]+COMPANY|CORPORATION|CORP\.|JSC|LTD\.?|LLC|INC\.?"
    r"|Co\.?,?[ \t]*Ltd\.?|Company[ \t]+Limited|Joint[ \t]+Stock[ \t]+Company|Corporation|Ltd\.?)(?![\w])",
)
# Từ đứng đầu câu tiếng Anh hay bị cuốn vào phần tên ("The ABC Co., Ltd", "Between XYZ JSC")
_EN_LEAD = frozenset({"the", "between", "and", "of", "by", "with", "to", "from", "for", "a", "an"})


def _vi_names(text: str) -> list[Entity]:
    found = []
    for m in _VI_HEAD.finditer(text):
        end = m.end()
        pos = m.end()
        words = 0
        while (sp := re.match(r"[ \t]+", text[pos:])) and (w := _NAME_WORD.match(text, pos + sp.end())):
            word = w.group().rstrip(".")
            if not word:
                break
            if not (word[0].isupper() or word[0].isdigit() or word.casefold() in _LOWER_OK):
                break
            pos = w.start() + len(word)
            end = pos
            words += 1
            if words >= 12:
                break
        # Lùi bỏ các từ ngành nghề viết thường ở cuối ("Công ty TNHH Sao Việt và" -> bỏ "và")
        while words and (tail := re.search(r"[ \t]+([\w&'’.-]+)$", text[m.start():end])) and tail.group(1).casefold() in _LOWER_OK \
                and not tail.group(1)[0].isupper():
            end -= len(tail.group())
            words -= 1
        if words:  # phải có ít nhất một từ tên sau loại hình
            found.append(Entity(m.start(), end, "TO_CHUC", text[m.start():end], 1.0, EntitySource.REGEX))
    return found


def _en_names(text: str) -> list[Entity]:
    found = []
    for m in _EN.finditer(text):
        start = m.start(1)
        name = m.group(1)
        while (first := name.split(None, 1)) and first[0].casefold() in _EN_LEAD and len(first) > 1:
            start += len(name) - len(first[1])
            name = first[1]
        if name.casefold() in _EN_LEAD:
            continue
        end = m.end()
        found.append(Entity(start, end, "TO_CHUC", text[start:end], 1.0, EntitySource.REGEX))
    return found


def detect_company_names(text: str) -> list[Entity]:
    return _vi_names(text) + _en_names(text)
