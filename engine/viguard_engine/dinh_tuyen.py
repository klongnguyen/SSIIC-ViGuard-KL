"""Định tuyến của kiến trúc nhận diện lai (Q17, CK07d): kết quả chọn thành "tự che" hoặc "cần duyệt".

Bảng áp dụng theo thứ tự cho từng kết quả chọn:
  0. phần thừa của ứng viên mô hình bị loại (phan_thua)                       -> cần duyệt, không bao giờ tự che
  1. quyết bởi tiêu chí 1 (nguồn luật, hoặc OpenMed loại số qua kiểm)         -> tự che
  2. có ứng viên GLiNER đạt ngưỡng đỡ khoảng                                   -> tự che
  3. loại NGAY_SINH, DINH_DANH (ViGuard chưa có loại che này)                  -> cần duyệt
  4. cụm đồng thuận (hai mô hình cùng thấy)                                    -> tự che, cờ dong_thuan
  5. cờ xung_dot                                                               -> tự che (che hợp), giữ cờ
  6. còn lại                                                                   -> cần duyệt

Cũng có bao_dam_chua_cu: phần tự che mới luôn chứa phần tự che của luồng cũ (xét theo ký tự).
Module này không import detect hay second_detector (Q12).
"""

from __future__ import annotations

import dataclasses

from .chon_ket_qua import KetQuaChon
from .entities import Entity, EntitySource, Suspect
from .fusion import FLAG_DONG_THUAN, FLAG_XUNG_DOT, LOAI_GOI_Y


def _nguon_suspect(source: EntitySource) -> str:
    return "gliner" if source == EntitySource.GLINER else "openmed"


def dinh_tuyen(text: str, ket_qua: list[KetQuaChon]) -> tuple[list[Entity], list[Suspect]]:
    """Trả (thực thể tự che, chỗ cần duyệt). `reason` và `covered` của Suspect do người gọi tính lại theo tập cuối."""
    auto: list[Entity] = []
    can_duyet: list[Suspect] = []
    for k in ket_qua:
        e = k.entity
        if k.phan_thua:
            can_duyet.append(_suspect(e))   # phần thừa của ứng viên bị loại: chỉ để duyệt, không bao giờ tự che
        elif k.tieu_chi_ranh_gioi == 1:
            auto.append(e)
        elif any(u.co_gliner_dat_nguong for u in k.ung_vien):
            auto.append(e)
        elif e.type in LOAI_GOI_Y:
            can_duyet.append(_suspect(e))
        elif FLAG_DONG_THUAN in e.flags or FLAG_XUNG_DOT in e.flags:
            auto.append(e)
        else:
            can_duyet.append(_suspect(e))
    return auto, can_duyet


def _suspect(e: Entity) -> Suspect:
    return Suspect(e.start, e.end, e.type, e.text, round(e.score, 4), "sot", 0.0, (), _nguon_suspect(e.source))


def bao_dam_chua_cu(text: str, cu: list[Entity], moi: list[Entity]) -> list[Entity]:
    """Hợp tập tự che cũ và mới sao cho mọi ký tự của `cu` vẫn được che, kết quả không chồng lấn.

    Thành phần liên thông (theo chồng lấn) một phần tử: giữ nguyên. Có một phần tử chứa mọi phần tử khác: giữ phần tử đó
    (ưu tiên phần tử cũ khi trùng khoảng), cờ hợp lại. Còn lại: hợp thành một khoảng mang loại và nguồn của phần tử cũ dài nhất,
    cờ thêm xung_dot.
    """
    items = [(e, True) for e in cu] + [(e, False) for e in moi]
    items.sort(key=lambda it: (it[0].start, it[0].end, not it[1]))
    comps: list[list[tuple[Entity, bool]]] = []
    end = -1
    for it in items:
        if comps and it[0].start < end:
            comps[-1].append(it)
            end = max(end, it[0].end)
        else:
            comps.append([it])
            end = it[0].end
    out: list[Entity] = []
    for comp in comps:
        if len(comp) == 1:
            out.append(comp[0][0])
            continue
        lo = min(e.start for e, _ in comp)
        hi = max(e.end for e, _ in comp)
        flags: list[str] = []
        for e, _ in comp:
            flags += [f for f in e.flags if f not in flags]
        containers = [it for it in comp if it[0].start == lo and it[0].end == hi]
        if containers:
            base = containers[0][0]   # đã sắp: phần tử cũ đứng trước khi trùng khoảng
            out.append(dataclasses.replace(base, flags=tuple(flags)))
            continue
        old = [e for e, is_old in comp if is_old] or [e for e, _ in comp]
        lead = max(old, key=lambda e: (e.end - e.start, e.score))
        if FLAG_XUNG_DOT not in flags:
            flags.append(FLAG_XUNG_DOT)
        out.append(Entity(lo, hi, lead.type, text[lo:hi], max(e.score for e, _ in comp), lead.source, tuple(flags)))
    return sorted(out, key=lambda e: (e.start, e.end))
