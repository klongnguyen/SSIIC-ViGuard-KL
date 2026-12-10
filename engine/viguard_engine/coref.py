"""W1: liên kết tên gọi ngắn với họ tên đầy đủ trong cùng một tài liệu.

Mô hình chỉ bắt tốt họ tên đầy đủ; những lần nhắc lại bằng tên gọi một chữ ("anh Khoa", "Ms Mitchell")
thường bị sót. Khi tài liệu đã có "Trần Minh Khoa", mọi chỗ "anh/chị/ông/bà/... + Khoa" cũng là người đó.

Quy tắc cố ý hẹp để không bắt nhầm từ thường trùng tên (Mai, Hoa, Lan):
  - tên gọi phải đứng ngay sau một danh xưng (anh, chị, ông, bà, cô, chú, bác, em, cậu, dì, Mr, Mrs, Ms, Miss, Dr);
  - tên gọi là một, hoặc hai, từ CUỐI của họ tên đầy đủ đã được nhận diện trong chính tài liệu này;
  - chữ cái đầu của tên gọi phải viết hoa ("anh khoa" không bắt).
Hai người cùng tên gọi trong một tài liệu sẽ cùng bị che (che thừa, chấp nhận vì ưu tiên giảm bỏ sót).
Chỉ thêm phần tên, không thêm danh xưng. Không đụng thực thể nào đã có.
"""

from __future__ import annotations

import re

from .entities import Entity, EntitySource

HONORIFICS = ("anh", "chị", "ông", "bà", "cô", "chú", "bác", "em", "cậu", "dì",
              "mrs", "mr", "ms", "miss", "dr")
MAX_PERSONS = 500  # số họ tên đầy đủ tối đa dùng làm nguồn; mỗi người cho tối đa 2 dạng tên gọi
_TOKEN = re.compile(r"[^\W\d_]+(?:['’-][^\W\d_]+)*")  # một từ chữ cái; cho phép nối bằng - hoặc '
_GAP = r"[ \t ]+"


def _suffixes(name: str) -> set[str]:
    """Một và hai từ cuối của họ tên đầy đủ (từ hai từ trở lên), hợp lệ làm tên gọi."""
    words = _TOKEN.findall(name)
    if len(words) < 2:
        return set()
    out = {words[-1]}
    if len(words) >= 3:
        out.add(" ".join(words[-2:]))
    return {s for s in out if len(s.replace(" ", "")) >= 2}


def link_short_names(text: str, entities: list[Entity]) -> list[Entity]:
    """Thực thể HO_TEN mới cho các tên gọi ngắn. `entities` là kết quả đã giải quyết chồng lấn của `text` (NFC)."""
    names: set[str] = set()
    persons = 0
    for e in entities:
        if e.type == "HO_TEN" and persons < MAX_PERSONS:
            found = _suffixes(e.text)
            if found:
                names |= found
                persons += 1
    if not names:
        return []
    ordered = sorted(names, key=lambda s: (-len(s), s))  # dạng dài trước để "Minh Khoa" thắng "Khoa"
    # khoảng trắng trong tên hai từ khớp mọi dạng khoảng trắng ngang
    alt = "|".join(re.escape(n).replace(r"\ ", _GAP) for n in ordered)
    honor = "|".join(sorted(HONORIFICS, key=len, reverse=True))
    pattern = re.compile(rf"(?<!\w)(?:{honor})\.?{_GAP}({alt})(?!\w)", re.IGNORECASE)
    wanted = {" ".join(n.split()).casefold() for n in ordered}

    taken = sorted((e.start, e.end) for e in entities)
    found: list[Entity] = []
    for m in pattern.finditer(text):
        start, end = m.span(1)
        if not text[start].isupper():
            continue
        if " ".join(m.group(1).split()).casefold() not in wanted:
            continue
        if any(start < b and a < end for a, b in taken):
            continue
        found.append(Entity(start, end, "HO_TEN", text[start:end], 0.9, EntitySource.DICTIONARY))
    return found
