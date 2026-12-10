"""W2: họ tên tiếng Việt viết không dấu ("Nguyen Van An", "TRAN THI HOA").

Mô hình đa ngôn ngữ nhận tên có dấu tốt hơn nhiều so với tên bỏ dấu (che kín chỉ còn 75% khi cả văn bản bỏ dấu).
Tên Việt có cấu trúc rất đều: HỌ + (đệm)* + TÊN. Quy tắc dưới đây bắt chuỗi đó khi toàn chuỗi là chữ ASCII.

Cố ý hẹp để hạn chế báo nhầm:
  - họ "không nhập nhằng" (Nguyen, Tran, Pham, Hoang...) được bắt ở mọi vị trí;
  - họ trùng từ thường (Le, Do, Ho, Mai, Ly, Ha, Cao...) chỉ bắt khi có danh xưng hoặc nhãn trường đứng ngay trước
    ("ong", "ba", "Ho ten:", "Nguoi dai dien"...);
  - sau họ là các tên đệm quen thuộc (Van, Thi, Huu, Minh...) rồi đúng MỘT từ làm tên; từ viết hoa nhưng là chức danh
    hay nhãn trường (Giam, Ngay, Email...) không được tính làm tên;
  - chuỗi đứng sau "Duong", "Pho", "Street", "Quan"... là tên đường/địa danh, không bắt.
Chuỗi có dấu không thuộc phạm vi này (mô hình đã bắt, hoặc không phải tên không dấu).
"""

from __future__ import annotations

import re

from .entities import Entity, EntitySource
from .signature_anchors import fold

# Họ ít bị nhầm với từ thường: bắt ở mọi nơi
SURNAMES = frozenset("""nguyen tran pham hoang huynh phan bui dang duong truong luong trinh quach nghiem
""".split())
# Họ trùng từ thường (tiếng Việt không dấu, tiếng Anh, tiếng Pháp): cần danh xưng hoặc nhãn đứng trước
AMBIGUOUS_SURNAMES = frozenset("""le vu vo do ho ly mai ha cao dao lam ta ngo tong dinh doan thai chu kieu la
""".split())
MIDDLE_NAMES = frozenset("""van thi huu duc ngoc minh quoc thanh thu hong kim bao gia xuan tuan trong cong dinh
manh hoai thuy phuong khanh nhat anh viet dang nam trung tien thien nhu diem le kieu lan""".split())
# Tên đệm không bao giờ đứng cuối họ tên; các từ còn lại trong MIDDLE_NAMES cũng là tên gọi phổ biến (Minh, Anh, Nam...)
ONLY_MIDDLE = frozenset("van thi huu quoc gia cong trong".split())
# Từ viết hoa thường đứng sau họ tên trong hợp đồng, phiếu: không được coi là tên
NOT_A_NAME = frozenset("""giam doc ngay sinh so cccd cmnd email sdt dt tel phone dia cong ty tnhh bao hiem xa huyen street st road
ward district city va la cua tai o ben bo phong ban chuc vu quoc tich dai dien ky ten ma thue mst stk tai khoan ngan hang
nguoi lao dong khach nhan vien ke toan hop dong""".split())
STREET_WORDS = frozenset("duong pho street st road rd lane ward district quan phuong ngo hem ngach thon xom ap".split())
# Danh xưng, nhãn trường đứng ngay trước tên (so trên chữ đã bỏ dấu, hạ chữ thường)
_CONTEXT = re.compile(
    r"(?:^|[\s(\[,;:])"
    r"(?:ong|ba|anh|chi|em|co|chu|bac|mr|mrs|ms|miss|dr|ho va ten|ho ten|ho & ten|full name|name|ten|khach hang|"
    r"nguoi lao dong|nguoi dai dien|dai dien|nguoi nhan|nguoi gui|nguoi mua|nguoi ban|nhan vien|giam doc|ke toan|"
    r"nguoi ky|ben [a-e]|party [a-e])"
    r"\.?\s*(?:la\b|:|-|–)?\s*$"
)
_WORD = re.compile(r"[A-Za-z]+")
_NAME_TOKEN = re.compile(r"[A-Z][a-z]{1,9}|[A-Z]{2,10}")
MAX_MIDDLE = 3
CONTEXT_WINDOW = 40


def _tokens(text: str):
    """(từ, vị trí đầu, vị trí cuối) của các cụm chữ; chỉ chấp nhận từ ASCII nguyên vẹn, ngăn cách bằng khoảng trắng đơn."""
    for m in re.finditer(r"(?<![^\W\d_])([A-Za-z]+)(?![^\W\d_])", text):
        yield m.group(1), m.start(), m.end()


def _has_context(text: str, start: int) -> bool:
    before = fold(text[max(0, start - CONTEXT_WINDOW):start])
    return bool(_CONTEXT.search(before))


_HOUSE_NUMBER = re.compile(r"\d[A-Za-z]?[,/]?[ \t]+$")


def _after_street_word(text: str, start: int) -> bool:
    """Tên đứng sau "Duong", "Pho", "Street"... hoặc sau số nhà ("12 Tran Hung Dao") là tên đường."""
    head = text[max(0, start - 18):start]
    before = fold(head).split()
    return (bool(before) and before[-1].strip(".,:;()") in STREET_WORDS) or bool(_HOUSE_NUMBER.search(head))


def detect_unaccented_names(text: str) -> list[Entity]:
    """Thực thể HO_TEN cho họ tên không dấu: HỌ + (đệm)* + TÊN, toàn chữ ASCII."""
    toks = list(_tokens(text))
    found: list[Entity] = []
    i = 0
    while i < len(toks):
        word, start, end = toks[i]
        key = word.casefold()
        surname = key in SURNAMES
        ambiguous = key in AMBIGUOUS_SURNAMES
        if not (surname or ambiguous) or not _NAME_TOKEN.fullmatch(word):
            i += 1
            continue
        j, last_end = i + 1, end
        middles, last_middle = 0, None
        # đệm quen thuộc, mỗi từ cách nhau đúng một khoảng trắng ngang
        # "Pham Hoang Nam": một họ ở vị trí đệm đầu tiên (trừ "Duong Nguyen Hue", tên đường)
        while (j < len(toks) and middles < MAX_MIDDLE
               and (toks[j][0].casefold() in MIDDLE_NAMES
                    or (middles == 0 and key != "duong" and toks[j][0].casefold() in SURNAMES))
               and _NAME_TOKEN.fullmatch(toks[j][0]) and re.fullmatch(r"[ \t ]", text[last_end:toks[j][1]])):
            last_end = toks[j][2]
            last_middle = toks[j][0].casefold()
            middles += 1
            j += 1
        if (j < len(toks) and _NAME_TOKEN.fullmatch(toks[j][0]) and toks[j][0].casefold() not in NOT_A_NAME
                and toks[j][0].casefold() not in SURNAMES  # "Duong Nguyen Hue": hai họ liền nhau là tên đường
                and re.fullmatch(r"[ \t ]", text[last_end:toks[j][1]])):
            name_end = toks[j][2]
            ok = (surname or _has_context(text, start)) and not _after_street_word(text, start)
            # cùng kiểu chữ trong cả chuỗi: "Nguyen Van An" hoặc "NGUYEN VAN AN", không trộn
            span = text[start:name_end]
            uniform = span.isupper() or all(t[0].isupper() and t[1:].islower() for t in span.split())
            if ok and uniform:
                found.append(Entity(start, name_end, "HO_TEN", span, 0.7, EntitySource.DICTIONARY))
                i = j + 1
                continue
        elif middles and last_middle not in ONLY_MIDDLE:
            # "Le Van Minh": Minh vừa là tên đệm quen thuộc vừa là tên gọi; không còn từ nào sau nó thì nó là tên
            span = text[start:last_end]
            uniform = span.isupper() or all(t[0].isupper() and t[1:].islower() for t in span.split())
            if (surname or _has_context(text, start)) and not _after_street_word(text, start) and uniform:
                found.append(Entity(start, last_end, "HO_TEN", span, 0.7, EntitySource.DICTIONARY))
                i = j
                continue
        i += 1
    return found
