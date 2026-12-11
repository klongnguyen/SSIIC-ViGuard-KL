"""Fusion của kiến trúc nhận diện lai (Q17, CK07c): chỉ GOM, không chọn, không loại.

Nhận danh sách ứng viên từ ba nguồn (luật, GLiNER kể cả ứng viên dưới ngưỡng, OpenMed) rồi:
  - bỏ trùng y hệt (cùng vị trí, cùng loại): gộp thành một UngVien, ghi lại mọi nguồn và điểm cao nhất của từng nguồn;
  - gom các UngVien chồng lấn (chung ít nhất một ký tự, bắc cầu) thành Cum;
  - đặt cờ "đồng thuận" cho cụm có cả GLiNER (kể cả dưới ngưỡng) và OpenMed cùng thấy một loại ViGuard che.
Việc chọn khoảng nào là của chon_ket_qua, việc tự che hay cần duyệt là của dinh_tuyen.
Module này không import detect hay second_detector (tránh vòng import, Q12).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .entities import Entity, EntitySource
from .ner import BELOW_THRESHOLD_FLAG

FLAG_DONG_THUAN = "dong_thuan"   # hai mô hình cùng thấy một chỗ
FLAG_XUNG_DOT = "xung_dot"       # không quyết được ranh giới hoặc loại: che phủ cả hai và chờ người duyệt

NGUON_LUAT = frozenset({EntitySource.REGEX, EntitySource.DICTIONARY})
LOAI_GOI_Y = frozenset({"NGAY_SINH", "DINH_DANH"})   # ViGuard chưa có loại che này: OpenMed chỉ gợi ý, không bao giờ tự che


@dataclass
class UngVien:
    """Một khoảng (start, end, type) duy nhất cùng các Entity gốc trùng y hệt."""

    start: int
    end: int
    type: str
    thanh_vien: list[Entity] = field(default_factory=list)

    @property
    def nguon(self) -> frozenset[EntitySource]:
        return frozenset(e.source for e in self.thanh_vien)

    @property
    def co_luat(self) -> bool:
        return bool(self.nguon & NGUON_LUAT)

    @property
    def diem(self) -> dict[EntitySource, float]:
        """Điểm cao nhất theo từng nguồn. Điểm của các mô hình không so sánh chéo được (Q17)."""
        best: dict[EntitySource, float] = {}
        for e in self.thanh_vien:
            best[e.source] = max(best.get(e.source, 0.0), e.score)
        return best

    @property
    def diem_cao(self) -> float:
        return max(e.score for e in self.thanh_vien)

    @property
    def co_gliner_dat_nguong(self) -> bool:
        return any(e.source == EntitySource.GLINER and BELOW_THRESHOLD_FLAG not in e.flags for e in self.thanh_vien)

    @property
    def duoi_nguong(self) -> bool:
        """Mọi đóng góp đều từ GLiNER và đều dưới ngưỡng của nhãn: đứng một mình thì không tự che."""
        return all(e.source == EntitySource.GLINER and BELOW_THRESHOLD_FLAG in e.flags for e in self.thanh_vien)


@dataclass
class Cum:
    """Các UngVien liên thông theo chồng lấn."""

    start: int
    end: int
    ung_vien: list[UngVien]
    dong_thuan: bool


def _la_loai_che(vtype: str) -> bool:
    return vtype not in LOAI_GOI_Y


def _dong_thuan(ung_vien: list[UngVien]) -> bool:
    gliner = any(EntitySource.GLINER in u.nguon and _la_loai_che(u.type) for u in ung_vien)
    openmed = any(EntitySource.OPENMED in u.nguon and _la_loai_che(u.type) for u in ung_vien)
    return gliner and openmed


def ung_vien_tu_entity(entities: list[Entity]) -> list[UngVien]:
    """Bỏ trùng y hệt: cùng (start, end, type) thành một UngVien."""
    by_key: dict[tuple[int, int, str], UngVien] = {}
    for e in entities:
        key = (e.start, e.end, e.type)
        if key not in by_key:
            by_key[key] = UngVien(e.start, e.end, e.type)
        by_key[key].thanh_vien.append(e)
    return sorted(by_key.values(), key=lambda u: (u.start, u.end, u.type))


def gom_ung_vien(ung_vien: list[UngVien]) -> list[Cum]:
    """Gom UngVien thành cụm liên thông (hai khoảng chung ít nhất một ký tự), sắp theo vị trí."""
    cums: list[Cum] = []
    for u in sorted(ung_vien, key=lambda x: (x.start, x.end, x.type)):
        if cums and u.start < cums[-1].end:
            cums[-1].ung_vien.append(u)
            cums[-1].end = max(cums[-1].end, u.end)
        else:
            cums.append(Cum(u.start, u.end, [u], False))
    for c in cums:
        c.dong_thuan = _dong_thuan(c.ung_vien)
    return cums


def gom_cum(entities: list[Entity]) -> list[Cum]:
    """Gom ứng viên của mọi nguồn thành cụm. Không chọn, không loại."""
    return gom_ung_vien(ung_vien_tu_entity(entities))
