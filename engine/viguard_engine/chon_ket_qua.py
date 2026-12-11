"""Bộ luật chọn của kiến trúc nhận diện lai (Q17, CK07d): trong một cụm của Fusion, chọn khoảng và loại cuối cùng.

Sáu tiêu chí, xét lần lượt, tiêu chí đầu tiên quyết được thì dừng (điểm tin cậy chỉ so trong cùng một mô hình,
nên không dùng để so GLiNER với OpenMed):
  1. khoảng qua kiểm tra hợp lệ (nguồn luật, hoặc OpenMed loại số qua kiểm hình thức);
  2. khoảng cả GLiNER lẫn OpenMed cùng chọn (cùng ranh giới);
  3. ranh giới sạch (đúng đầu cuối từ, không dính danh xưng/vai trò, không vắt dòng);
  4. nhãn trường đứng trước ("Họ và tên:", "Địa chỉ:"...) quyết định LOẠI;
  5. ưu tiên nguồn theo loại (Q14);
  6. không quyết được: hợp các khoảng còn lại thành một, gắn cờ xung_dot.
Mã số nội bộ: tieu_chi_ranh_gioi = 0 khi chỉ có một khoảng (không tranh chấp). tieu_chi_loai = 0 khi chỉ có một loại.

Module này không import detect hay second_detector ở mức module (Q12); _TYPE_RANK nạp muộn trong thân hàm.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from . import validators as v
from .entities import Entity, EntitySource
from .fusion import (
    FLAG_DONG_THUAN,
    FLAG_XUNG_DOT,
    LOAI_GOI_Y,
    NGUON_LUAT,
    Cum,
    UngVien,
    gom_ung_vien,
)
from .custom import fold
from .ner import BELOW_THRESHOLD_FLAG, _clean

LOAI_SO_OPENMED = frozenset({"SDT", "EMAIL", "STK", "SO_THE"})   # OpenMed có thể tự che khi qua kiểm hình thức (Q4)
LOAI_CHU = frozenset({"HO_TEN", "TO_CHUC", "DIA_CHI"})

# Q14: nguồn ưu tiên theo loại, chốt trên tập phát triển trước khi đo (CK07f)
def nguon_uu_tien(vtype: str) -> EntitySource:
    return EntitySource.OPENMED if vtype in LOAI_SO_OPENMED else EntitySource.GLINER


# Q7: nhãn trường đứng ngay trước khoảng trên cùng dòng (tối đa 40 ký tự), so khớp không phân biệt hoa thường, có dấu
_NHAN_TRUONG: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"(?<!\w)(?:họ và tên|họ tên|ông|bà|người đại diện)\s*[:\-]?\s*$"), "HO_TEN"),
    (re.compile(r"(?<!\w)(?:địa chỉ|trụ sở|thường trú|nơi ở)\s*[:\-]?\s*$"), "DIA_CHI"),
    (re.compile(r"(?<!\w)(?:công ty|tên doanh nghiệp|đơn vị)\s*[:\-]?\s*$"), "TO_CHUC"),
)
# Cùng bảng trên nhưng viết không dấu, so khớp trên bản bỏ dấu của đoạn trước (văn bản không dấu: "Dia chi:", "Ong").
# Không có "ba" không dấu vì trùng số "ba"; "bà" có dấu vẫn nằm ở bảng trên.
_NHAN_TRUONG_KHONG_DAU: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"(?<!\w)(?:ho va ten|ho ten|ong|nguoi dai dien)\s*[:\-]?\s*$"), "HO_TEN"),
    (re.compile(r"(?<!\w)(?:dia chi|tru so|thuong tru|noi o)\s*[:\-]?\s*$"), "DIA_CHI"),
    (re.compile(r"(?<!\w)(?:cong ty|ten doanh nghiep|don vi)\s*[:\-]?\s*$"), "TO_CHUC"),
)
_NHAN_RONG = 40
_BIEN_CAT = " \t\r\n.,;:!?()[]{}<>\"'“”‘’«»-–—/\\|"


@dataclass(frozen=True)
class KetQuaChon:
    """Một khoảng đã chọn. `ung_vien` là các ứng viên đỡ khoảng đó (cùng ranh giới), để định tuyến.

    phan_thua=True: không phải khoảng được chọn mà là khoảng GỐC của một ứng viên mô hình bị loại, còn phần thừa ngoài
    các khoảng đã chọn. dinh_tuyen luôn đưa vào "cần duyệt", không bao giờ tự che."""

    entity: Entity
    tieu_chi_ranh_gioi: int
    tieu_chi_loai: int
    ung_vien: tuple[UngVien, ...]
    phan_thua: bool = False   # ứng viên mô hình bị loại vì chồng lên khoảng đã chọn nhưng còn phần nằm ngoài: chỉ để duyệt


def hop_le(vtype: str, value: str) -> bool:
    """Khoảng thuộc loại số mà OpenMed được phép tự che và qua kiểm hình thức (Q4: MST, CCCD chỉ do luật bắt)."""
    return vtype in LOAI_SO_OPENMED and v.form_ok(vtype, value)


def _cat(text: str, start: int, end: int) -> tuple[int, int]:
    while start < end and text[start] in _BIEN_CAT:
        start += 1
    while end > start and text[end - 1] in _BIEN_CAT:
        end -= 1
    return start, end


def _roi(a: UngVien, start: int, end: int) -> bool:
    return a.start < end and start < a.end


def _nhan_truong(text: str, start: int) -> str | None:
    chunk = text[max(0, start - _NHAN_RONG):start].rsplit("\n", 1)[-1]
    for table, line in ((_NHAN_TRUONG, chunk.casefold()), (_NHAN_TRUONG_KHONG_DAU, fold(chunk))):
        for pattern, vtype in table:
            if pattern.search(line):
                return vtype
    return None


def _sach(text: str, start: int, end: int, types: set[str]) -> bool:
    if start > 0 and text[start - 1].isalnum():
        return False
    if end < len(text) and text[end].isalnum():
        return False
    if "\n" in text[start:end]:
        return False
    return all(_clean(text, start, end, t) == (start, end) for t in types)


def _nguon_tot_nhat(members: list[UngVien]) -> EntitySource:
    """Luật > GLiNER > OpenMed."""
    sources = {s for u in members for s in u.nguon}
    for s in (EntitySource.REGEX, EntitySource.DICTIONARY):
        if s in sources & NGUON_LUAT:
            return s
    if EntitySource.GLINER in sources:
        return EntitySource.GLINER
    if EntitySource.OPENMED in sources:
        return EntitySource.OPENMED
    return next(iter(sources))


def _hang_loai(vtype: str, ung_vien: list[UngVien]) -> tuple[float, int, str]:
    from .detect import _TYPE_RANK   # nạp muộn: detect nạp module này trong thân hàm, nhưng tránh phụ thuộc ở mức module

    longest = max((u.end - u.start for u in ung_vien if u.type == vtype), default=0)
    return (_TYPE_RANK.get(vtype, 0), longest, vtype)


def _chon_loai(text: str, start: int, end: int, ung_vien: list[UngVien]) -> tuple[str, int, bool]:
    """Loại của khoảng đã chọn, từ các ứng viên chồng lên khoảng đó. Trả (loại, tiêu chí, có xung đột)."""
    near = [u for u in ung_vien if _roi(u, start, end)]
    types = {u.type for u in near}
    if len(types) == 1:
        return next(iter(types)), 0, False
    label = _nhan_truong(text, start)
    if label is not None and label in types:
        return label, 4, False
    preferred = {u.type for u in near if nguon_uu_tien(u.type) in u.nguon}
    if len(preferred) == 1:
        return next(iter(preferred)), 5, False
    return max(types, key=lambda t: _hang_loai(t, near)), 6, True


def _chong_truc_tiep(a: UngVien, b: UngVien) -> bool:
    """Hai khoảng chồng trực tiếp: phần giao >= 50% độ dài của khoảng ngắn hơn."""
    giao = min(a.end, b.end) - max(a.start, b.start)
    return giao > 0 and giao * 2 >= min(a.end - a.start, b.end - b.start)


def _dong_thuan(start: int, end: int, group: list[UngVien]) -> bool:
    """Đồng thuận của MỘT khoảng đã chọn: trong các ứng viên chồng lên khoảng đó có một ứng viên GLiNER (kể cả dưới
    ngưỡng) và một ứng viên OpenMed, cả hai thuộc loại che và chồng trực tiếp lên nhau. Không bắc cầu qua cả cụm."""
    near = [u for u in group if _roi(u, start, end) and u.type not in LOAI_GOI_Y]
    gliner = [u for u in near if EntitySource.GLINER in u.nguon]
    openmed = [u for u in near if EntitySource.OPENMED in u.nguon]
    return any(_chong_truc_tiep(g, o) for g in gliner for o in openmed)


def _ket_qua(text: str, start: int, end: int, members: list[UngVien], group: list[UngVien],
             tc_ranh_gioi: int, ep_xung_dot: bool = False, loai: tuple[str, int, bool] | None = None) -> KetQuaChon:
    vtype, tc_loai, loai_xung_dot = loai if loai is not None else _chon_loai(text, start, end, group)
    same_type = [u for u in members if u.type == vtype] or members
    best = max(same_type, key=lambda u: (u.end - u.start, u.diem_cao))   # khoảng hợp: nguồn của ứng viên dài nhất
    source = _nguon_tot_nhat(same_type if len({(u.start, u.end) for u in same_type}) == 1 else [best])
    score = max(u.diem_cao for u in same_type)
    xung_dot = ep_xung_dot or loai_xung_dot
    flags = tuple(f for f, on in ((FLAG_DONG_THUAN, _dong_thuan(start, end, group)), (FLAG_XUNG_DOT, xung_dot)) if on)
    entity = Entity(start, end, vtype, text[start:end], score, source, flags)
    return KetQuaChon(entity, tc_ranh_gioi, tc_loai, tuple(members))


def _phan_thua(text: str, u: UngVien, da_chon: list[tuple[int, int]], ra: list[KetQuaChon]) -> None:
    """Ứng viên mô hình bị loại vì chồng lên khoảng đã chọn: phần nằm ngoài các khoảng đã chọn còn >= 2 ký tự chữ/số
    thì phát thành kết quả "cần duyệt" với khoảng gốc, một lần duy nhất cho mỗi ứng viên. Ứng viên nguồn luật không phát."""
    if u.co_luat or not (u.nguon & {EntitySource.GLINER, EntitySource.OPENMED}):
        return
    thua = "".join(text[i] for i in range(u.start, u.end) if not any(a <= i < b for a, b in da_chon))
    if sum(ch.isalnum() for ch in thua) < 2:
        return
    source = EntitySource.GLINER if EntitySource.GLINER in u.nguon else EntitySource.OPENMED
    flags = (BELOW_THRESHOLD_FLAG,) if u.duoi_nguong else ()
    entity = Entity(u.start, u.end, u.type, text[u.start:u.end], u.diem_cao, source, flags)
    ra.append(KetQuaChon(entity, 0, 0, (u,), phan_thua=True))


def _chon_nhom(text: str, nhom: Cum, ra: list[KetQuaChon]) -> None:
    uvs = nhom.ung_vien

    def tiep(da_chon: list[tuple[int, int]]) -> None:
        con_lai = [u for u in uvs if not any(_roi(u, a, b) for a, b in da_chon)]
        for u in uvs:
            if u not in con_lai:
                _phan_thua(text, u, da_chon, ra)
        for sub in gom_ung_vien(con_lai):
            _chon_nhom(text, sub, ra)

    # 1. Khoảng qua kiểm tra hợp lệ
    tier1 = [u for u in uvs if u.co_luat or (EntitySource.OPENMED in u.nguon and hop_le(u.type, text[u.start:u.end]))]
    if tier1:
        chosen: list[UngVien] = []
        for u in sorted(tier1, key=lambda u: (not u.co_luat, -(u.end - u.start), -u.diem_cao)):
            if all(not _roi(c, u.start, u.end) for c in chosen):
                chosen.append(u)
        for u in chosen:
            ra.append(_ket_qua(text, u.start, u.end, [u], uvs, 1, loai=(u.type, 1, False)))
        tiep([(u.start, u.end) for u in chosen])
        return

    # 2. Khoảng cả GLiNER và OpenMed cùng chọn (cùng ranh giới sau khi cắt khoảng trắng và dấu câu hai đầu)
    by_core: dict[tuple[int, int], list[UngVien]] = {}
    for u in uvs:
        by_core.setdefault(_cat(text, u.start, u.end), []).append(u)
    agreed = [
        key for key, group in by_core.items()
        if any(EntitySource.GLINER in u.nguon and u.type not in LOAI_GOI_Y for u in group)
        and any(EntitySource.OPENMED in u.nguon and u.type not in LOAI_GOI_Y for u in group)
        and key[0] < key[1]
    ]
    if agreed:
        start, end = max(agreed, key=lambda k: (k[1] - k[0], -k[0]))
        ra.append(_ket_qua(text, start, end, by_core[(start, end)], uvs, 2))
        tiep([(start, end)])
        return

    spans: dict[tuple[int, int], list[UngVien]] = {}
    for u in uvs:
        spans.setdefault((u.start, u.end), []).append(u)

    def chon_mot(key: tuple[int, int], tieu_chi: int) -> None:
        ra.append(_ket_qua(text, key[0], key[1], spans[key], uvs, tieu_chi))
        tiep([key])

    if len(spans) == 1:   # không tranh chấp về ranh giới
        chon_mot(next(iter(spans)), 0)
        return

    # 3. Ranh giới sạch
    sach = [k for k, g in spans.items() if _sach(text, k[0], k[1], {u.type for u in g})]
    if len(sach) == 1:
        chon_mot(sach[0], 3)
        return
    con_lai = sach or list(spans)

    # 5. Ưu tiên nguồn theo loại
    uu_tien = [k for k in con_lai if any(nguon_uu_tien(u.type) in u.nguon for u in spans[k])]
    if len(uu_tien) == 1:
        chon_mot(uu_tien[0], 5)
        return

    # 6. Không quyết được: hợp các khoảng còn lại, gắn cờ xung_dot
    start, end = min(k[0] for k in con_lai), max(k[1] for k in con_lai)
    members = [u for k in con_lai for u in spans[k]]
    ra.append(_ket_qua(text, start, end, members, uvs, 6, ep_xung_dot=True))
    tiep([(start, end)])


def chon(text: str, cum: Cum) -> list[KetQuaChon]:
    """Chọn khoảng và loại trong một cụm. Một cụm có thể cho nhiều kết quả (khoảng không chồng nhau)."""
    ra: list[KetQuaChon] = []
    _chon_nhom(text, cum, ra)
    return sorted(ra, key=lambda k: (k.entity.start, k.entity.end))
