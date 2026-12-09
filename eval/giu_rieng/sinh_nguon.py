"""Sinh 20 tài liệu nguồn cho tập giữ riêng (holdout), theo docs/khung-tap-giu-rieng.md.

Bố cục mỗi tài liệu theo biểu mẫu chính thức ghi trong khung; mọi giá trị điền vào là GIẢ:
- họ tên, tên doanh nghiệp, email, số nhà: ghép ngẫu nhiên từ danh sách trong tệp này;
- xã/phường, tỉnh sau sắp xếp 2025: lấy từ ViGuard-tai-nguyen/du-lieu/don-vi-hanh-chinh-2025 (giấy phép MIT);
- số định danh (CCCD, CMND, MST, SĐT, STK, số thẻ): để dạng ⟦$LOAI#khoa⟧, eval/xay_du_lieu.py sinh số hợp lệ.

Kết quả là eval/giu_rieng/nguon/*.txt cùng cú pháp đánh dấu với eval/nguon. Người duyệt sửa thẳng các tệp nguồn;
vì vậy script KHÔNG ghi đè tệp đã có, trừ khi chạy với --ghi-de.

    python eval/giu_rieng/sinh_nguon.py [--dvhc <thư mục don-vi-hanh-chinh-2025>] [--ghi-de]
"""

from __future__ import annotations

import argparse
import json
import random
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
SEED = 20261209

# ---------------------------------------------------------------- dữ liệu giả

HO = ["Nguyễn"] * 8 + ["Trần"] * 4 + ["Lê"] * 3 + ["Phạm"] * 2 + [
    "Hoàng", "Huỳnh", "Phan", "Vũ", "Võ", "Đặng", "Bùi", "Đỗ", "Hồ", "Ngô", "Dương", "Lý", "Đinh", "Đoàn",
    "Lâm", "Trịnh", "Mai", "Tô", "Hà", "Tạ", "Lương", "Kiều", "Quách", "Thái", "Châu", "La", "Văn", "Triệu"]
DEM_NAM = ["Văn", "Văn", "Hữu", "Đức", "Minh", "Quang", "Thành", "Công", "Gia", "Tuấn", "Xuân", "Trọng", "Đình",
           "Ngọc", "Hoàng", "Bảo", "Anh", "Thế", "Duy", "Khắc"]
DEM_NU = ["Thị", "Thị", "Thị", "Ngọc", "Thu", "Thanh", "Minh", "Phương", "Hồng", "Mỹ", "Bảo", "Kim", "Diệu",
          "Hoài", "Khánh", "Quỳnh", "Tường", "Lan"]
TEN_NAM = ["Hùng", "Dũng", "Khoa", "Tuấn", "Phong", "Long", "Nam", "Quân", "Hiếu", "Thắng", "Toàn", "Lộc", "Vinh",
           "Khải", "Hòa", "Nhân", "Trung", "Sơn", "Bình", "Tài", "Cường", "Đạt", "Kiên", "Tú", "Huy", "Thịnh",
           "Phúc", "Hải", "Lâm", "Tín", "Duy", "Khang", "Định", "Quyết", "Thuận", "Tiến", "Hưng", "Vĩnh"]
TEN_NU = ["Lan", "Hoa", "Mai", "Hương", "Thảo", "Trang", "Linh", "Ngân", "Vy", "Yến", "Nhung", "Hạnh", "Uyên",
          "Phượng", "Diệp", "Châu", "Nga", "Oanh", "Thùy", "Hằng", "Quyên", "Loan", "Tâm", "Xuân", "Hiền", "My",
          "Giang", "Huyền", "Thư", "Trâm", "Ánh", "Duyên", "Liên", "Ngọc", "Thoa"]

# Tên riêng doanh nghiệp: ghép hiếm gặp; vẫn phải tra Cổng thông tin quốc gia về đăng ký doanh nghiệp trước khi duyệt.
TEN_DN = ["Lam Kiều", "Phú Diên", "Hạc Sơn", "Bích Diệp", "Quế Lâm Phát", "Tảo Nguyên", "Vân Khê Lộc",
          "Tùng Hải Minh", "Ngân Hà Việt Tiến", "Đông Lũy", "Hưng Mộc Thạch", "Kim Quỳ", "Thanh Bạch Long Giang",
          "Minh Triều Phát", "Lộc Điền An", "Sơn Trà Vĩnh Phúc", "Hải Yến Đông", "Trúc Lâm Thịnh", "Phong Đỉnh",
          "An Lạc Hưng", "Bảo Khê", "Nam Thiên Lộc", "Cát Tường Vân", "Thịnh Phúc Điền", "Đại Mộc Lâm",
          "Gia Khang Phát", "Vĩnh Hòa Tân", "Hồng Lĩnh Sơn"]
AM_1 = ["Lam", "Diên", "Hạc", "Tảo", "Quỳ", "Khê", "Lũy", "Triều", "Điền", "Mộc", "Bạch", "Thạch", "Vân", "Cát", "Trúc"]
AM_2 = ["Phát Lộc", "Hưng Thịnh", "Nguyên Khang", "An Điền", "Tiến Phong", "Minh Hà", "Sơn Lâm", "Việt Đức", "Gia Hòa",
        "Phúc Vinh", "Đông Hải", "Kim Lợi"]
NGANH = ["Thương mại Dịch vụ", "Công nghệ Thông tin", "Xây dựng và Thương mại", "Logistics", "Thiết bị Y tế",
         "Giải pháp Phần mềm", "Sản xuất Bao bì", "Tư vấn Đầu tư", "Thực phẩm", "Vật liệu Xây dựng",
         "Điện tử Viễn thông", "Dược phẩm", "In ấn Quảng cáo", "Kỹ thuật Cơ điện"]
NGANH_EN = {"Thương mại Dịch vụ": "Trading and Services", "Công nghệ Thông tin": "Information Technology",
            "Xây dựng và Thương mại": "Construction and Trading", "Logistics": "Logistics",
            "Thiết bị Y tế": "Medical Equipment", "Giải pháp Phần mềm": "Software Solutions",
            "Sản xuất Bao bì": "Packaging", "Tư vấn Đầu tư": "Investment Consulting", "Thực phẩm": "Food",
            "Vật liệu Xây dựng": "Building Materials", "Điện tử Viễn thông": "Electronics and Telecommunications",
            "Dược phẩm": "Pharmaceutical", "In ấn Quảng cáo": "Printing and Advertising",
            "Kỹ thuật Cơ điện": "M&E Engineering"}
TRUONG = ["Trường Đại học Kinh tế Quốc dân", "Trường Đại học Bách khoa Hà Nội", "Học viện Hành chính Quốc gia",
          "Trường Trung học phổ thông Chu Văn An", "Trường Đại học Luật Hà Nội", "Trường Cao đẳng Kinh tế Kỹ thuật"]
DUONG = ["Lê Lợi", "Trần Phú", "Nguyễn Trãi", "Hai Bà Trưng", "Lý Thường Kiệt", "Quang Trung", "Nguyễn Huệ",
         "Phan Chu Trinh", "Trần Hưng Đạo", "Lê Duẩn", "Hùng Vương", "Nguyễn Du", "Bà Triệu", "Điện Biên Phủ",
         "Ngô Quyền", "Phạm Văn Đồng", "Võ Văn Kiệt", "Nguyễn Văn Linh", "Lê Hồng Phong", "Trường Chinh"]
# Địa chỉ trước 01/7/2025 (còn cấp huyện), cho tài liệu lập trước thời điểm đó
CU = [("phường Trung Hòa", "quận Cầu Giấy", "Hà Nội", ["Trần Duy Hưng", "Hoàng Minh Giám", "Nguyễn Thị Định"]),
      ("phường Khương Mai", "quận Thanh Xuân", "Hà Nội", ["Nguyễn Trãi", "Vương Thừa Vũ", "Khương Đình"]),
      ("phường Láng Hạ", "quận Đống Đa", "Hà Nội", ["Láng Hạ", "Thái Hà", "Huỳnh Thúc Kháng"]),
      ("phường 7", "quận 3", "TP. Hồ Chí Minh", ["Võ Văn Tần", "Lê Quý Đôn", "Nam Kỳ Khởi Nghĩa"]),
      ("phường Tân Định", "Quận 1", "TP. Hồ Chí Minh", ["Hai Bà Trưng", "Trần Quang Khải", "Đinh Công Tráng"]),
      ("phường 12", "quận Gò Vấp", "TP. Hồ Chí Minh", ["Phan Huy Ích", "Quang Trung", "Lê Văn Thọ"]),
      ("phường Thạc Gián", "quận Thanh Khê", "Đà Nẵng", ["Lê Duẩn", "Hàm Nghi", "Nguyễn Văn Linh"]),
      ("phường Lê Lợi", "thành phố Vinh", "tỉnh Nghệ An", ["Lê Lợi", "Nguyễn Văn Cừ", "Phan Bội Châu"]),
      ("xã Tân Lập", "huyện Đan Phượng", "Hà Nội", None),
      ("xã Hòa Phú", "huyện Củ Chi", "TP. Hồ Chí Minh", None),
      ("phường An Hòa", "quận Ninh Kiều", "TP. Cần Thơ", ["Mậu Thân", "Cách Mạng Tháng Tám", "Trần Văn Khéo"]),
      ("phường Đông Hải 1", "quận Hải An", "TP. Hải Phòng", ["Lê Hồng Phong", "Văn Cao", "Ngô Gia Tự"])]
BANK = ["Ngân hàng TMCP Ngoại thương Việt Nam (Vietcombank) – Chi nhánh Thành Công",
        "Ngân hàng TMCP Công Thương Việt Nam – Chi nhánh Đống Đa", "Ngân hàng TMCP Kỹ thương Việt Nam (Techcombank)",
        "Ngân hàng Nông nghiệp và Phát triển Nông thôn Việt Nam – Chi nhánh Sài Gòn",
        "Ngân hàng TMCP Đầu tư và Phát triển Việt Nam (BIDV) – Chi nhánh Hà Thành", "Ngân hàng TMCP Quân đội (MB)",
        "Ngân hàng TMCP Á Châu (ACB) – Chi nhánh Đà Nẵng", "Ngân hàng TMCP Việt Nam Thịnh Vượng (VPBank)"]


def bo_dau(s: str) -> str:
    s = s.replace("Đ", "D").replace("đ", "d")
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


class Gia:
    """Nguồn dữ liệu giả cho cả tập: tên không trùng giữa các tài liệu."""

    def __init__(self, rng: random.Random, dvhc: list[dict]) -> None:
        self.r = rng
        self.dvhc = dvhc
        self.da_dung: set[str] = set()
        self.dn_da_dung: set[str] = set()

    def nguoi(self, gioi: str | None = None, ho: str | None = None, nam: int | None = None) -> dict:
        r = self.r
        cho_ho = ho
        while True:
            g = gioi or r.choice("MF")
            ho = cho_ho or r.choice(HO)
            dem = r.choice(DEM_NAM if g == "M" else DEM_NU)
            ten = r.choice(TEN_NAM if g == "M" else TEN_NU)
            if dem == ten:
                continue
            full = f"{ho} {dem} {ten}"
            if full not in self.da_dung:
                self.da_dung.add(full)
                break
        nam = nam or r.randint(1962, 2001)
        return {"ten": full, "goi": ten, "ho": ho, "dem": dem, "gioi": g, "nam": nam,
                "sinh": f"{r.randint(1, 28):02d}/{r.randint(1, 12):02d}/{nam}",
                "xung": "Ông" if g == "M" else "Bà", "anhchi": "anh" if g == "M" else "chị"}

    def email_cn(self, p: dict) -> str:
        r = self.r
        ten, ho, dem = (bo_dau(x).lower() for x in (p["goi"], p["ho"], p["dem"]))
        local = r.choice([f"{ten}.{ho}{r.randint(80, 99)}", f"{ho}{dem[0]}{ten}{r.randint(1, 999)}",
                          f"{ten}{ho[0]}{dem[0]}.{r.randint(1990, 2003)}", f"{dem}{ten}.{r.randint(11, 99)}"])
        return f"{local}@{r.choice(['gmail.com', 'gmail.com', 'yahoo.com.vn', 'outlook.com'])}"

    def email_cty(self, p: dict, cty: dict) -> str:
        ten, ho, dem = (bo_dau(x).lower() for x in (p["goi"], p["ho"], p["dem"]))
        local = self.r.choice([f"{ten}.{ho[0]}{dem[0]}", f"{ten}{ho[0]}{dem[0]}", f"{ho}.{ten}"])
        return f"{local}@{cty['mien']}"

    def cong_ty(self, loai: str = "TNHH") -> dict:
        r = self.r
        for _ in range(10_000):
            rieng = r.choice(TEN_DN) if r.random() < 0.5 else f"{r.choice(AM_1)} {r.choice(AM_2)}"
            if rieng not in self.dn_da_dung:
                self.dn_da_dung.add(rieng)
                break
        else:
            raise RuntimeError("hết tên doanh nghiệp giả, thêm âm tiết vào AM_1/AM_2")
        nganh = r.choice(NGANH)
        dang = {"TNHH": "Công ty TNHH", "CP": "Công ty Cổ phần"}[loai]
        slug = bo_dau(rieng).lower().replace(" ", "")
        en_tail = "Company Limited" if loai == "TNHH" else "Joint Stock Company"
        return {"ten": f"{dang} {nganh} {rieng}", "hoa": f"{dang} {nganh} {rieng}".upper(), "rieng": rieng,
                "en": f"{bo_dau(rieng)} {NGANH_EN[nganh]} {en_tail}", "viet_tat": bo_dau(rieng).upper().replace(" ", "") + (" CO., LTD" if loai == "TNHH" else " JSC"),
                "mien": r.choice([f"{slug}.vn", f"{slug}.com.vn", f"{slug}-group.vn"]),
                "ban": f"0{r.choice(['24', '28', '236', '292'])} {r.randint(3500, 3999)} {r.randint(1000, 9999)}"}

    def dc_moi(self, kieu: str = "pho", vn: bool = False) -> tuple[str, str, str]:
        """Địa chỉ sau 01/7/2025: (phần chi tiết, xã/phường, tỉnh)."""
        r = self.r
        tinh = r.choice(self.dvhc[:1] * 3 + self.dvhc)  # Hà Nội, TP.HCM nhiều hơn
        if r.random() < 0.25:
            tinh = next(t for t in self.dvhc if t["Code"] == "79")
        xa = r.choice(tinh["Wards"])
        if xa["AdministrativeUnitShortName"] == "Xã" or kieu == "thon":
            chi_tiet = r.choice([f"Thôn {r.randint(1, 12)}", f"Ấp {r.choice(['Mỹ Lợi', 'Tân Hòa', 'Phú Thạnh', 'Bình An'])}",
                                 f"Tổ {r.randint(1, 20)}, thôn {r.choice(['Đông', 'Trung', 'Thượng', 'Hạ'])}"])
        else:
            chi_tiet = r.choice([f"Số {r.randint(1, 299)} đường {r.choice(DUONG)}",
                                 f"Số {r.randint(2, 120)} ngõ {r.randint(10, 300)} phố {r.choice(DUONG)}",
                                 f"{r.randint(10, 999)}/{r.randint(2, 60)} {r.choice(DUONG)}",
                                 f"Tầng {r.randint(2, 15)}, tòa nhà số {r.randint(10, 200)} {r.choice(DUONG)}"])
        return chi_tiet, xa["FullName"], tinh["FullName"] + (", Việt Nam" if vn else "")

    def dc_moi_1dong(self, **kw) -> str:
        return ", ".join(self.dc_moi(**kw))

    def dc_cu(self, noi: str | None = None) -> str:
        r = self.r
        xa, huyen, tinh, duong = r.choice([c for c in CU if noi is None or noi in c[2]])
        if duong is None:
            return f"Thôn {r.choice(['Thượng', 'Hạ', 'Đoài', 'Ấp 3', 'Bàu Tre'])}, {xa}, {huyen}, {tinh}"
        so = r.choice([f"Số {r.randint(1, 250)} {r.choice(duong)}", f"Số {r.randint(2, 99)} ngõ {r.randint(12, 200)} {r.choice(duong)}",
                       f"{r.randint(10, 600)}/{r.randint(1, 40)} {r.choice(duong)}"])
        return f"{so}, {xa}, {huyen}, {tinh}"


# ---------------------------------------------------------------- đánh dấu

def HT(x: str) -> str: return f"⟦HO_TEN|{x}⟧"
def TC(x: str) -> str: return f"⟦TO_CHUC|{x}⟧"
def DC(x: str) -> str: return f"⟦DIA_CHI|{x}⟧"
def EM(x: str) -> str: return f"⟦EMAIL|{x}⟧"
def DA(x: str) -> str: return f"⟦MA_DU_AN|{x}⟧"


def SO(loai: str, khoa: str, kieu: str | None = None) -> str:
    return f"⟦${loai}#{khoa}" + (f":{kieu}⟧" if kieu else "⟧")


def tieu_de_nd30(cq_chu_quan: str | None, cq: str, so: str, dia_danh_ngay: str) -> list[str]:
    """Phần đầu văn bản theo Phụ lục III Nghị định 30/2020 (các mẫu 1.4, 1.5, 1.8, 1.9)."""
    out = []
    if cq_chu_quan:
        out.append(f"{cq_chu_quan}\tCỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM")
        out.append(f"{cq}\tĐộc lập - Tự do - Hạnh phúc")
    else:
        out.append(f"{cq}\tCỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM")
        out.append("\tĐộc lập - Tự do - Hạnh phúc")
    out.append(f"Số: {so}\t{dia_danh_ngay}")
    return out


# ---------------------------------------------------------------- 20 tài liệu

def a1(g: Gia) -> str:
    chu = g.nguoi("M", nam=1984); vo = g.nguoi("F", nam=1987); con1 = g.nguoi(ho=chu['ho']); con2 = g.nguoi(ho=chu['ho'])
    con1["nam"], con2["nam"] = 2012, 2016
    dc_moi = "Số 45 ngõ 120 Trần Duy Hưng, phường Trung Hòa, quận Cầu Giấy, Hà Nội"; dc_cu = g.dc_cu()
    return "\n".join([
        "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM", "Độc lập - Tự do - Hạnh phúc", "",
        "TỜ KHAI THAY ĐỔI THÔNG TIN CƯ TRÚ", "(Mẫu CT01 ban hành kèm theo Thông tư số 66/2023/TT-BCA)", "",
        "Kính gửi: Công an phường Trung Hòa", "",
        f"1. Họ, chữ đệm và tên: {HT(chu['ten'].upper())}",
        f"2. Ngày, tháng, năm sinh: {chu['sinh']}\t3. Giới tính: Nam",
        f"4. Số định danh cá nhân: {SO('CCCD', 'chu')}",
        f"5. Số điện thoại liên hệ: {SO('SDT', 'chu')}\t6. Email: {EM(g.email_cn(chu))}",
        f"7. Họ, chữ đệm và tên chủ hộ: {HT(chu['ten'].upper())}\t8. Mối quan hệ với chủ hộ: Chủ hộ",
        f"9. Số định danh cá nhân của chủ hộ: {SO('CCCD', 'chu')}",
        f"10. Nội dung đề nghị: Đăng ký thường trú cho cả hộ gia đình tại địa chỉ {DC(dc_moi)} "
        f"(chuyển đến từ {DC(dc_cu)}).",
        "11. Những thành viên trong hộ gia đình cùng thay đổi:",
        "TT | Họ, chữ đệm và tên | Ngày, tháng, năm sinh | Giới tính | Số định danh cá nhân | Mối quan hệ với chủ hộ",
        f"1 | {HT(vo['ten'])} | {vo['sinh']} | Nữ | {SO('CCCD', 'vo')} | Vợ",
        f"2 | {HT(con1['ten'])} | 14/03/2012 | {'Nam' if con1['gioi'] == 'M' else 'Nữ'} | {SO('CCCD', 'con1')} | Con",
        f"3 | {HT(con2['ten'])} | 02/09/2016 | {'Nam' if con2['gioi'] == 'M' else 'Nữ'} | {SO('CCCD', 'con2')} | Con",
        "",
        "Ý KIẾN CỦA CHỦ HỘ\tÝ KIẾN CỦA CHỦ SỞ HỮU CHỖ Ở HỢP PHÁP\tNGƯỜI KÊ KHAI",
        "(Ghi rõ nội dung, ký, ghi rõ họ tên)\t(Ghi rõ nội dung, ký, ghi rõ họ tên)\t(Ký, ghi rõ họ tên)",
        f"Đồng ý\tĐồng ý cho đăng ký thường trú\t",
        f"{HT(chu['ten'])}\t{HT(chu['ten'])}\t{HT(chu['ten'])}",
        "Hà Nội, ngày 18 tháng 4 năm 2024",
    ])


def a2(g: Gia) -> str:
    p = g.nguoi("F"); cha = g.nguoi("M"); me = g.nguoi("F"); chong = g.nguoi("M")
    cty = g.cong_ty("CP")
    return "\n".join([
        "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM", "Độc lập - Tự do - Hạnh phúc", "",
        "TỜ KHAI ĐỀ NGHỊ CẤP HỘ CHIẾU PHỔ THÔNG Ở TRONG NƯỚC", "(Mẫu TK01, dùng cho công dân Việt Nam)", "",
        f"1. Họ, chữ đệm và tên Việt Nam: {HT(p['ten'].upper())}",
        f"2. Giới tính: Nữ\t3. Sinh ngày {p['sinh']}\tNơi sinh (tỉnh, thành phố): Nam Định",
        f"4. Số định danh cá nhân/CCCD: {SO('CCCD', 'p', 'cach')}\tNgày cấp: 21/06/2021",
        f"   Số CMND đã được cấp (nếu có): {SO('CMND', 'p')}",
        "5. Dân tộc: Kinh\t6. Tôn giáo: Không",
        f"7. Số điện thoại: {SO('SDT', 'p', 'cham')}\tEmail: {EM(g.email_cn(p))}",
        f"8. Địa chỉ đăng ký thường trú: {DC(g.dc_cu())}",
        f"9. Địa chỉ đăng ký tạm trú: {DC(g.dc_cu())}",
        "10. Nghề nghiệp: Nhân viên kinh doanh",
        f"11. Tên và địa chỉ cơ quan (nếu có): {TC(cty['ten'])}, {DC(g.dc_cu())}",
        f"12. Cha: họ, chữ đệm và tên: {HT(cha['ten'])}\tsinh ngày: {cha['sinh']}",
        f"    Mẹ: họ, chữ đệm và tên: {HT(me['ten'])}\tsinh ngày: {me['sinh']}",
        f"    Vợ/chồng: họ, chữ đệm và tên: {HT(chong['ten'])}\tsinh ngày: {chong['sinh']}",
        f"13. Hộ chiếu phổ thông lần gần nhất (nếu có) số: {SO('HO_CHIEU', 'p')}\tcấp ngày: 05/08/2014",
        "14. Nội dung đề nghị: Cấp hộ chiếu lần đầu do hộ chiếu cũ đã hết hạn.",
        "Tôi xin cam đoan những thông tin trên là đúng sự thật.",
        "", "\tHải Phòng, ngày 09 tháng 10 năm 2024", "\tNgười đề nghị", "\t(Ký, ghi rõ họ tên)",
        f"\t{HT(p['ten'])}",
    ])


def a3(g: Gia) -> str:
    p = g.nguoi(); cty = g.cong_ty()
    tt, tx, tp = g.dc_moi()
    return "\n".join([
        "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM", "Độc lập - Tự do - Hạnh phúc", "",
        "TỜ KHAI ĐĂNG KÝ THUẾ", "Mẫu số: 05-ĐK-TCT (Ban hành kèm theo Thông tư số 86/2024/TT-BTC)",
        "Dùng cho cá nhân không kinh doanh", "Kính gửi: Thuế cơ sở 3 Thành phố Hà Nội", "",
        f"1. Tên người nộp thuế: {HT(p['ten'].upper())}",
        f"2. Ngày sinh: {p['sinh']}\t3. Giới tính: {'Nam' if p['gioi'] == 'M' else 'Nữ'}\t4. Quốc tịch: Việt Nam",
        f"5. Số định danh cá nhân: {SO('CCCD', 'p')}",
        f"6. Địa chỉ nơi đăng ký thường trú: {DC(g.dc_moi_1dong())}",
        f"7. Địa chỉ nơi ở hiện tại: Số nhà, đường phố, thôn, xóm: {DC(tt)}; Phường/Xã: {tx}; Tỉnh/Thành phố: {tp}",
        f"8. Điện thoại liên hệ: {SO('SDT', 'p')}\tEmail: {EM(g.email_cn(p))}",
        "9. Thông tin về cơ quan chi trả thu nhập:",
        f"   Tên cơ quan: {TC(cty['ten'])}\tMã số thuế: {SO('MST', 'cty')}",
        f"   Địa chỉ cơ quan chi trả thu nhập: {DC(g.dc_moi_1dong())}",
        "10. Giấy tờ kèm theo: bản sao thẻ căn cước.",
        "Tôi cam đoan những nội dung kê khai là đúng và chịu trách nhiệm trước pháp luật về những nội dung đã khai.",
        "", "\tNgày 12 tháng 8 năm 2025", "\tNGƯỜI NỘP THUẾ", f"\t{HT(p['ten'])}",
    ])


def a4(g: Gia) -> str:
    p = g.nguoi(); cty1 = g.cong_ty("CP"); cty2 = g.cong_ty(); dl = g.cong_ty()
    return "\n".join([
        "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM", "Độc lập - Tự do - Hạnh phúc", "",
        "TỜ KHAI QUYẾT TOÁN THUẾ THU NHẬP CÁ NHÂN", "Mẫu số: 02/QTT-TNCN",
        "(Áp dụng cho cá nhân cư trú có thu nhập từ tiền lương, tiền công)",
        "[01] Kỳ tính thuế: Năm 2025\t[02] Lần đầu: [X]\t[03] Bổ sung lần thứ: ...", "",
        f"[04] Tên người nộp thuế: {HT(p['ten'].upper())}",
        f"[05] Mã số thuế: {SO('MST', 'p')}\t[05a] Số định danh cá nhân: {SO('CCCD', 'p')}",
        f"[06] Địa chỉ: {DC(g.dc_moi_1dong())}",
        f"[09] Điện thoại: {SO('SDT', 'p', 'cach')}\t[10] Email: {EM(g.email_cn(p))}",
        f"[11] Tên tổ chức, cá nhân trả thu nhập: {TC(cty1['ten'])}\t[12] Mã số thuế: {SO('MST', 'c1')}",
        f"     Tổ chức trả thu nhập thứ hai trong năm: {TC(cty2['ten'])}, mã số thuế {SO('MST', 'c2')}",
        f"[13] Tên đại lý thuế (nếu có): {TC(dl['ten'])}\t[14] Mã số thuế: {SO('MST', 'dl')}",
        "[15] Hợp đồng đại lý thuế: Số 118/2026/HĐĐL ngày 05/01/2026",
        "Chỉ tiêu | Mã chỉ tiêu | Số tiền (đồng)",
        "Tổng thu nhập chịu thuế phát sinh trong kỳ | [22] | 412.650.000",
        "Tổng số thuế đã khấu trừ | [37] | 31.850.000",
        "Tổng số thuế đề nghị hoàn | [45] | 4.320.000",
        f"[47] Số tiền thuế đề nghị hoàn vào tài khoản người nộp thuế: 4.320.000; Số tài khoản: {SO('STK', 'p')}; "
        f"mở tại: {g.r.choice(BANK)}",
        "Tôi cam đoan số liệu khai trên là đúng và chịu trách nhiệm trước pháp luật về số liệu đã khai./.", "",
        "\tNgày 20 tháng 3 năm 2026", "\tNGƯỜI NỘP THUẾ hoặc ĐẠI DIỆN HỢP PHÁP CỦA NGƯỜI NỘP THUẾ", f"\t{HT(p['ten'])}",
    ])


def a5(g: Gia) -> str:
    p = g.nguoi("M", nam=1986); vo = g.nguoi("F", nam=1989); con = g.nguoi(ho=p['ho']); me = g.nguoi("F", nam=1962); ba = g.nguoi("F", nam=1940)
    cty = g.cong_ty()
    return "\n".join([
        "BẢO HIỂM XÃ HỘI VIỆT NAM\tCỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM", "\tĐộc lập - Tự do - Hạnh phúc", "",
        "TỜ KHAI THAM GIA, ĐIỀU CHỈNH THÔNG TIN BẢO HIỂM XÃ HỘI, BẢO HIỂM Y TẾ", "Mẫu TK1-TS", "",
        "I. Áp dụng đối với người tham gia chưa được cấp mã số BHXH:",
        f"[01]. Họ và tên (viết chữ in hoa): {HT(p['ten'].upper())}",
        f"[02]. Ngày, tháng, năm sinh: {p['sinh']}\t[03]. Giới tính: Nam",
        "[04]. Quốc tịch: Việt Nam\t[05]. Dân tộc: Kinh",
        "[06]. Nơi đăng ký giấy khai sinh: xã Nghĩa Hưng, huyện Lạng Giang, tỉnh Bắc Giang",
        f"[08]. Số CMND/Hộ chiếu/Thẻ căn cước: {SO('CCCD', 'p')}",
        f"[09]. Số điện thoại liên hệ: {SO('SDT', 'p')}",
        f"[10]. Địa chỉ nhận kết quả: {DC(g.dc_cu())}",
        "[11]. Kê khai Phụ lục Thành viên hộ gia đình:",
        f"Họ và tên chủ hộ: {HT(p['ten'])}\tĐiện thoại: {SO('SDT', 'p')}",
        f"Địa chỉ: {DC(g.dc_cu())}",
        "STT | Họ và tên | Mã số BHXH | Ngày sinh | Giới tính | Mối quan hệ với chủ hộ | Số CMND/Thẻ căn cước",
        f"1 | {HT(p['ten'])} | | {p['sinh']} | Nam | Chủ hộ | {SO('CCCD', 'p')}",
        f"2 | {HT(vo['ten'])} | | {vo['sinh']} | Nữ | Vợ | {SO('CMND', 'vo')}",
        f"3 | {HT(con['ten'])} | | 11/11/2015 | {'Nam' if con['gioi'] == 'M' else 'Nữ'} | Con | {SO('CCCD', 'con')}",
        f"4 | {HT(me['ten'])} | {SO('BHXH', 'me')} | {me['sinh']} | Nữ | Mẹ | {SO('CMND', 'me')}",
        f"5 | {HT(ba['ten'])} | {SO('BHXH', 'ba')} | {ba['sinh']} | Nữ | Bà nội | {SO('CMND', 'ba')}",
        "II. Áp dụng đối với người tham gia đã được cấp mã số BHXH thay đổi thông tin: (không kê khai)",
        f"III. Đơn vị làm việc: {TC(cty['ten'])}; mức tiền lương đóng: 9.800.000 đồng/tháng",
        "Tôi cam đoan những nội dung kê khai là đúng và chịu trách nhiệm trước pháp luật về những nội dung đã kê khai.", "",
        "\tBắc Giang, ngày 06 tháng 5 năm 2024", "\tNgười kê khai", f"\t{HT(p['ten'])}",
    ])


def a6(g: Gia) -> str:
    p = g.nguoi("F", nam=1989); cha = g.nguoi("M", ho=p['ho'], nam=1961); me = g.nguoi("F", nam=1964); chong = g.nguoi("M", nam=1987)
    con1 = g.nguoi(ho=chong['ho']); con2 = g.nguoi(ho=chong['ho'])
    cty = g.cong_ty("CP")
    tr1, tr2 = g.r.sample(TRUONG, 2)
    return "\n".join([
        "Mẫu 2C-BNV/2008", "Cơ quan, đơn vị có thẩm quyền quản lý CBCC: Ủy ban nhân dân tỉnh Nghệ An",
        "Cơ quan, đơn vị sử dụng CBCC: Sở Nội vụ tỉnh Nghệ An", "Số hiệu cán bộ, công chức: 0812-245", "",
        "SƠ YẾU LÝ LỊCH CÁN BỘ, CÔNG CHỨC", "",
        f"1) Họ và tên khai sinh (viết chữ in hoa): {HT(p['ten'].upper())}",
        f"2) Tên gọi khác: {HT(p['goi'])}\t3) Sinh ngày: {p['sinh']}, Giới tính: Nữ",
        "4) Nơi sinh: xã Nghi Phú, thành phố Vinh, tỉnh Nghệ An",
        "5) Quê quán: xã Thanh Lương, huyện Thanh Chương, tỉnh Nghệ An",
        "6) Dân tộc: Kinh\t7) Tôn giáo: Không",
        f"8) Nơi đăng ký hộ khẩu thường trú: {DC(g.dc_cu('Nghệ An'))}",
        f"9) Nơi ở hiện nay: {DC(g.dc_cu('Nghệ An'))}",
        "10) Nghề nghiệp khi được tuyển dụng: Chuyên viên",
        "11) Ngày tuyển dụng: 01/09/2012, Cơ quan tuyển dụng: Sở Nội vụ tỉnh Nghệ An",
        "15.1- Trình độ giáo dục phổ thông: 12/12\t15.2- Trình độ chuyên môn cao nhất: Thạc sĩ",
        f"24) Số CMND: {SO('CMND', 'p')}\tNgày cấp: 15/07/2009\t25) Số sổ BHXH: {SO('BHXH', 'p')}",
        "26) ĐÀO TẠO, BỒI DƯỠNG VỀ CHUYÊN MÔN, NGHIỆP VỤ, LÝ LUẬN CHÍNH TRỊ, NGOẠI NGỮ, TIN HỌC",
        "Tên trường | Chuyên ngành đào tạo, bồi dưỡng | Từ tháng, năm - đến tháng, năm | Hình thức đào tạo | Văn bằng, chứng chỉ",
        f"{TC(tr1)} | Quản lý công | 09/2007 - 06/2011 | Chính quy | Cử nhân",
        f"{TC(tr2)} | Quản lý công | 10/2016 - 12/2018 | Vừa làm vừa học | Thạc sĩ",
        "29) QUAN HỆ GIA ĐÌNH",
        "Mối quan hệ | Họ và tên | Năm sinh | Quê quán, nghề nghiệp, chức danh, chức vụ, đơn vị công tác, học tập, nơi ở",
        f"Cha | {HT(cha['ten'])} | {cha['nam']} | Nghỉ hưu, CMND {SO('CMND', 'cha')}, ở tại {DC(g.dc_cu('Nghệ An'))}",
        f"Mẹ | {HT(me['ten'])} | {me['nam']} | Nội trợ, CMND {SO('CMND', 'me')}, ở cùng cha",
        f"Chồng | {HT(chong['ten'])} | {chong['nam']} | Kỹ sư, {TC(cty['ten'])}; CMND số {SO('CMND', 'chong')}; ĐT {SO('SDT', 'chong')}",
        f"Con | {HT(con1['ten'])} | 2014 | Học sinh",
        f"Con | {HT(con2['ten'])} | 2018 | Học sinh; CCCD số {SO('CCCD', 'con2')}",
        f"Nơi ở của chồng và các con: {DC(g.dc_cu('Nghệ An'))}",
        "", "\tNgười khai", "\tTôi xin cam đoan những lời khai trên đây là đúng sự thật",
        f"\t{HT(p['ten'])}", "\tNghệ An, ngày 22 tháng 11 năm 2023",
    ])


def a7(g: Gia) -> str:
    p = g.nguoi("M"); lc = g.nguoi("F"); dd = g.nguoi("M")
    nh = {"ten": "Ngân hàng TMCP Đông Lâm", "dc": g.dc_moi_1dong()}
    shop = g.cong_ty()
    return "\n".join([
        "Mẫu số 23-DS (Ban hành kèm theo Nghị quyết số 01/2017/NQ-HĐTP ngày 13 tháng 01 năm 2017 của Hội đồng Thẩm phán Tòa án nhân dân tối cao)",
        "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM", "Độc lập - Tự do - Hạnh phúc", "",
        "\tThành phố Hồ Chí Minh, ngày 03 tháng 11 năm 2025", "", "ĐƠN KHỞI KIỆN",
        "Kính gửi: Tòa án nhân dân khu vực 1 - Thành phố Hồ Chí Minh", "",
        f"Người khởi kiện: {HT(p['ten'])}, sinh năm {p['nam']}; số định danh cá nhân: {SO('CCCD', 'p')}",
        f"Địa chỉ: {DC(g.dc_moi_1dong())}",
        f"Số điện thoại: {SO('SDT', 'p', 'quocte')}; Địa chỉ thư điện tử: {EM(g.email_cn(p))}",
        f"Người bị kiện: {TC(nh['ten'])}; mã số doanh nghiệp: {SO('MST', 'nh')}",
        f"Địa chỉ: {DC(nh['dc'])}",
        "Số điện thoại: 1900 6868 (tổng đài)",
        f"Người có quyền, lợi ích được bảo vệ (nếu có): Không",
        f"Người có quyền lợi, nghĩa vụ liên quan: {TC(shop['ten'])}, mã số thuế {SO('MST', 'shop')}, địa chỉ {DC(g.dc_moi_1dong())}; "
        f"người đại diện: {HT(dd['ten'])}, số điện thoại {SO('SDT', 'dd')}, email {EM(g.email_cty(dd, shop))}",
        "Yêu cầu Tòa án giải quyết những vấn đề sau đây đối với người bị kiện:",
        f"1. Buộc {TC(nh['ten'])} hoàn trả 86.400.000 đồng bị trừ trái phép từ thẻ tín dụng số {SO('SO_THE', 't1')} "
        f"trong các ngày 14 và 15/7/2025.",
        f"2. Hủy các giao dịch ghi nợ phát sinh từ thẻ phụ số {SO('SO_THE', 't2')} mà tôi không thực hiện.",
        f"3. Hoàn lại phí, lãi chậm trả đã thu từ tài khoản thanh toán số {SO('STK', 'tk1')} của tôi; "
        f"khoản bồi thường chuyển vào tài khoản số {SO('STK', 'tk2')} mở tại {g.r.choice(BANK)}.",
        f"Ngày 16/7/2025 tôi đã báo khóa thẻ số {SO('SO_THE', 't1')} và yêu cầu tra soát nhưng ngân hàng không giải quyết.",
        f"Người làm chứng: {HT(lc['ten'])}, CCCD {SO('CCCD', 'lc')}, cư trú tại {DC(g.dc_moi_1dong())}, "
        f"điện thoại {SO('SDT', 'lc')}, email {EM(g.email_cn(lc))}.",
        "Danh sách tài liệu, chứng cứ kèm theo đơn khởi kiện gồm có:",
        "1. Bản sao sao kê thẻ tháng 7/2025; 2. Biên nhận yêu cầu tra soát ngày 16/7/2025; 3. Bản sao căn cước.",
        "\tNgười khởi kiện", "\t(Ký và ghi rõ họ tên)", f"\t{HT(p['ten'])}",
    ])


def b1(g: Gia) -> str:
    gd = g.nguoi("M"); kt = g.nguoi("F"); cty = g.cong_ty(); me = g.cong_ty()
    tt, tx, tp = g.dc_moi()
    return "\n".join([
        "Mẫu số 3 (Phụ lục I, Thông tư số 68/2025/TT-BTC)",
        "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM", "Độc lập - Tự do - Hạnh phúc", "",
        "GIẤY ĐỀ NGHỊ ĐĂNG KÝ DOANH NGHIỆP", "CÔNG TY TRÁCH NHIỆM HỮU HẠN HAI THÀNH VIÊN TRỞ LÊN",
        "Kính gửi: Phòng Đăng ký kinh doanh, Sở Tài chính " + tp.replace("Thành phố ", "thành phố ").replace("Tỉnh ", "tỉnh "), "",
        f"Tôi là (ghi họ tên bằng chữ in hoa): {HT(gd['ten'].upper())}",
        "Đăng ký công ty trách nhiệm hữu hạn hai thành viên trở lên do tôi là người đại diện theo pháp luật với các nội dung sau:",
        "1. Tình trạng thành lập: Thành lập trên cơ sở tách doanh nghiệp",
        f"   Tên doanh nghiệp bị tách: {TC(me['hoa'])}; Mã số doanh nghiệp/Mã số thuế: {SO('MST', 'me')}",
        "2. Tên công ty:",
        f"   Tên công ty viết bằng tiếng Việt (ghi bằng chữ in hoa): {TC(cty['hoa'])}",
        f"   Tên công ty viết bằng tiếng nước ngoài (nếu có): {TC(cty['en'].upper())}",
        f"   Tên công ty viết tắt (nếu có): {TC(cty['viet_tat'])}",
        "3. Địa chỉ trụ sở chính:",
        f"   Số nhà, ngách, hẻm, ngõ, đường phố/tổ/xóm/ấp/thôn: {DC(tt)}",
        f"   Xã/Phường/Đặc khu: {tx}", f"   Tỉnh/Thành phố: {tp}",
        f"   Điện thoại: {cty['ban']}\tSố fax (nếu có): ...",
        f"   Thư điện tử (nếu có): {EM('info@' + cty['mien'])}\tWebsite (nếu có): www.{cty['mien']}",
        "4. Ngành, nghề kinh doanh: Bán buôn máy móc, thiết bị và phụ tùng máy khác (mã 4659)",
        "5. Vốn điều lệ: 5.000.000.000 đồng (Năm tỷ đồng)",
        "8. Thông tin về người đại diện theo pháp luật:",
        f"   Họ, chữ đệm và tên: {HT(gd['ten'].upper())}\tGiới tính: Nam",
        f"   Sinh ngày: {gd['sinh']}\tDân tộc: Kinh\tQuốc tịch: Việt Nam",
        f"   Số định danh cá nhân: {SO('CCCD', 'gd')}",
        f"   Địa chỉ liên lạc: {DC(g.dc_moi_1dong())}",
        f"   Điện thoại (nếu có): {SO('SDT', 'gd')}\tThư điện tử (nếu có): {EM(g.email_cty(gd, cty))}",
        "9. Thông tin đăng ký thuế:",
        f"   9.2. Thông tin về Kế toán trưởng/Phụ trách kế toán: Họ và tên: {HT(kt['ten'])}; "
        f"Điện thoại: {SO('SDT', 'kt', 'cach')}; số định danh cá nhân: {SO('CCCD', 'kt')}",
        f"   9.3. Địa chỉ nhận thông báo thuế: {DC(g.dc_moi_1dong())}",
        "Tôi cam kết trụ sở chính thuộc quyền sử dụng hợp pháp của công ty và được sử dụng đúng mục đích theo quy định của pháp luật.",
        "", "\t" + (tp.split(' ', 1)[1] if tp.startswith('Tỉnh') else tp.replace('Thành phố ', '')) + ", ngày 25 tháng 8 năm 2025", "\tNGƯỜI ĐẠI DIỆN THEO PHÁP LUẬT CỦA CÔNG TY", f"\t{HT(gd['ten'])}",
    ])


def b2(g: Gia) -> str:
    cty = g.cong_ty()
    dong = []
    for i in range(1, 10):
        if i in (3, 5, 7, 9):
            org = g.cong_ty("CP"); dd = g.nguoi()
            dong.append(f"{i} | {TC(org['hoa'])} (người đại diện phần vốn góp: {HT(dd['ten'])}) | | | Việt Nam | | "
                        f"{DC(g.dc_moi_1dong())} | MST {SO('MST', f'tv{i}')} | 900.000.000 | 18%")
            continue
        p = g.nguoi()
        ten = p["ten"].upper() if i % 3 == 0 else p["ten"]
        dong.append(f"{i} | {HT(ten)} | {p['sinh']} | {'Nam' if p['gioi'] == 'M' else 'Nữ'} | Việt Nam | Kinh | "
                    f"{DC(g.dc_moi_1dong())} | {SO('CCCD', f'tv{i}', 'cach' if i % 4 == 0 else None)} | "
                    f"{g.r.choice(['250.000.000', '400.000.000', '500.000.000', '600.000.000'])} | {g.r.choice(['5%', '8%', '10%', '12%'])}")
    return "\n".join([
        "Mẫu số 6 (Phụ lục I, Thông tư số 68/2025/TT-BTC)", "",
        "DANH SÁCH THÀNH VIÊN CÔNG TY TRÁCH NHIỆM HỮU HẠN HAI THÀNH VIÊN TRỞ LÊN",
        f"(Kèm theo Giấy đề nghị đăng ký doanh nghiệp của {TC(cty['hoa'])})", "",
        "STT | Tên thành viên | Ngày, tháng, năm sinh đối với thành viên là cá nhân | Giới tính | Quốc tịch | Dân tộc | "
        "Địa chỉ liên lạc | Số định danh cá nhân/Mã số doanh nghiệp | Phần vốn góp (VNĐ) | Tỷ lệ (%)",
        *dong, "", "\tTP. Hồ Chí Minh, ngày 02 tháng 9 năm 2025",
        "\tNGƯỜI ĐẠI DIỆN THEO PHÁP LUẬT CỦA CÔNG TY", f"\t{HT(g.nguoi()['ten'])}",
    ])


def b3(g: Gia) -> str:
    cty = g.cong_ty("CP"); gd = g.nguoi("M"); nld = g.nguoi("F")
    return "\n".join([
        f"{TC(cty['hoa'])}\tCỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM", "Số: 37/2024/HĐLĐ\tĐộc lập - Tự do - Hạnh phúc", "",
        "HỢP ĐỒNG LAO ĐỘNG", "Căn cứ Bộ luật Lao động số 45/2019/QH14 ngày 20/11/2019;",
        "Hôm nay, ngày 02 tháng 01 năm 2024, tại trụ sở công ty, chúng tôi gồm:", "",
        f"BÊN A (NGƯỜI SỬ DỤNG LAO ĐỘNG): {TC(cty['ten'])}",
        f"Mã số thuế: {SO('MST', 'cty')}", f"Địa chỉ: {DC(g.dc_cu())}",
        f"Điện thoại: {cty['ban']}\tEmail: {EM('nhansu@' + cty['mien'])}",
        f"Đại diện: {gd['xung']} {HT(gd['ten'])}\tChức vụ: Tổng Giám đốc\tCCCD số: {SO('CCCD', 'gd')} (CMND cũ: {SO('CMND', 'gd')})",
        f"Email người đại diện: {EM(g.email_cty(gd, cty))}", "",
        f"BÊN B (NGƯỜI LAO ĐỘNG): {nld['xung']} {HT(nld['ten'].upper())}",
        f"Sinh ngày: {nld['sinh']}\tQuốc tịch: Việt Nam",
        f"Số CMND: {SO('CMND', 'nld')} cấp ngày 12/05/2010 tại Công an tỉnh Thái Bình",
        f"Địa chỉ thường trú: {DC(g.dc_cu())}",
        f"Điện thoại: {SO('SDT', 'nld', 'cham')}\tEmail: {EM(g.email_cn(nld))}", "",
        "Điều 1. Công việc, địa điểm làm việc và thời hạn hợp đồng",
        "- Chức danh chuyên môn: Chuyên viên kế toán tổng hợp.",
        "- Loại hợp đồng: xác định thời hạn 24 tháng, từ ngày 02/01/2024 đến ngày 01/01/2026.",
        "Điều 2. Tiền lương và hình thức trả lương",
        f"- Mức lương: 18.500.000 đồng/tháng. Trả bằng chuyển khoản vào tài khoản số {SO('STK', 'nld')} "
        f"của {nld['anhchi']} {HT(nld['goi'])} mở tại {g.r.choice(BANK)}, vào ngày 05 hằng tháng.",
        "Điều 3. Thời giờ làm việc, nghỉ ngơi: 8 giờ/ngày, 5 ngày/tuần.",
        "Điều 4. Bảo hiểm xã hội, bảo hiểm y tế, bảo hiểm thất nghiệp theo quy định của pháp luật.",
        "Điều 5. Hợp đồng được lập thành 02 bản có giá trị như nhau, mỗi bên giữ 01 bản.", "",
        "NGƯỜI LAO ĐỘNG\tNGƯỜI SỬ DỤNG LAO ĐỘNG", f"{HT(nld['ten'])}\t{HT(gd['ten'])}",
    ])


def b4(g: Gia) -> str:
    a = g.cong_ty("CP"); b = g.cong_ty(); da = g.nguoi("M"); db = g.nguoi("F"); lh = g.nguoi("M")
    return "\n".join([
        "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM", "Độc lập - Tự do - Hạnh phúc", "",
        "HỢP ĐỒNG DỊCH VỤ", "Số: 0912/2024/HĐDV", "(V/v Phát triển phân hệ quản lý kho cho dự án Sao Mai)", "",
        "Căn cứ Bộ luật Dân sự số 91/2015/QH13 ngày 24/11/2015;", "Hôm nay, ngày 09 tháng 12 năm 2024, chúng tôi gồm:", "",
        f"BÊN SỬ DỤNG DỊCH VỤ (Bên A): {TC(a['hoa'])}",
        f"Mã số thuế: {SO('MST', 'a')}\tĐịa chỉ: {DC(g.dc_cu())}",
        f"Tài khoản: {SO('STK', 'a')} tại {g.r.choice(BANK)}",
        f"Đại diện: {da['xung']} {HT(da['ten'])}, Giám đốc; CMND số {SO('CMND', 'da')}",
        f"Điện thoại: {SO('SDT', 'da')}\tEmail: {EM(g.email_cty(da, a))}", "",
        f"BÊN CUNG ỨNG DỊCH VỤ (Bên B): {TC(b['ten'])}",
        f"Mã số thuế: {SO('MST', 'b', 'chinhanh')}\tĐịa chỉ: {DC(g.dc_cu())}",
        f"Tài khoản: {SO('STK', 'b')} tại {g.r.choice(BANK)}",
        f"Đại diện: {db['xung']} {HT(db['ten'])}, Phó Giám đốc; CMND số {SO('CMND', 'db')}",
        f"Điện thoại: {SO('SDT', 'db', 'cach')}\tEmail: {EM(g.email_cty(db, b))}", "",
        "Điều 1. Nội dung dịch vụ",
        f"Bên B phát triển phân hệ quản lý kho thuộc dự án {DA('Sao Mai')} (mã nội bộ {DA('SM24-KHO')}) theo đặc tả kỹ thuật đính kèm.",
        f"Điều 2. Giá dịch vụ và thanh toán: 640.000.000 đồng (đã gồm VAT), thanh toán 3 đợt bằng chuyển khoản; riêng đợt 1 Bên A thanh toán bằng thẻ doanh nghiệp số {SO('SO_THE', 'a')}.",
        "Điều 3. Quyền và nghĩa vụ của các bên (theo Điều 515 đến Điều 520 Bộ luật Dân sự 2015).",
        "Điều 4. Bảo mật",
        f"Bên B không tiết lộ tên mã, mã số, tài liệu của dự án {DA('Sao Mai')} cho bên thứ ba khi chưa có văn bản đồng ý của Bên A.",
        f"Đầu mối liên hệ kỹ thuật của Bên B: {lh['xung']} {HT(lh['ten'])}, CMND số {SO('CMND', 'lh')}, điện thoại {SO('SDT', 'lh', 'quocte')}.",
        f"Mọi tài liệu gửi cho {lh['anhchi']} {HT(lh['goi'])} phải ghi nhãn \"MẬT - {DA('SM24-KHO')}\"; biên bản nghiệm thu ghi rõ mã {DA('SM24-KHO')}.",
        "Điều 5. Hiệu lực: hợp đồng có hiệu lực từ ngày ký đến khi các bên hoàn thành nghĩa vụ.", "",
        "ĐẠI DIỆN BÊN A\tĐẠI DIỆN BÊN B", f"{HT(da['ten'])}\t{HT(db['ten'])}",
    ])


def b5(g: Gia) -> str:
    ban = g.cong_ty("CP"); mua = g.cong_ty(); ng = g.nguoi()
    return "\n".join([
        "HÓA ĐƠN GIÁ TRỊ GIA TĂNG", "(Bản thể hiện của hóa đơn điện tử)",
        "Ký hiệu: 1C25TKV\tSố: 00004127", "Ngày 18 tháng 9 năm 2025",
        "Mã của cơ quan thuế: 00A7F3C51B2E9D4C8A1F0E6B3D2C9A7E51", "",
        f"Tên người bán: {TC(ban['hoa'])}", f"Mã số thuế: {SO('MST', 'ban')}	Đơn vị xuất hóa đơn: chi nhánh {SO('MST', 'ban', 'chinhanh')}",
        f"Địa chỉ: {DC(g.dc_moi_1dong())}", f"Điện thoại: {ban['ban']}\tEmail: {EM('hoadon@' + ban['mien'])}",
        f"Số tài khoản: {SO('STK', 'ban')} tại {g.r.choice(BANK)}", "",
        f"Họ tên người mua hàng: {HT(ng['ten'])}", f"Tên đơn vị: {TC(mua['ten'])}",
        f"Mã số thuế: {SO('MST', 'mua')}", f"Địa chỉ: {DC(g.dc_moi_1dong())}",
        f"Số điện thoại người mua: {SO('SDT', 'ng')}\tEmail nhận hóa đơn: {EM(g.email_cty(ng, mua))}",
        f"Hình thức thanh toán: TM/CK\tSố tài khoản: {SO('STK', 'mua')}\tĐặt cọc bằng thẻ số: {SO('SO_THE', 'coc')}",
        "STT | Tên hàng hóa, dịch vụ | Đơn vị tính | Số lượng | Đơn giá | Thành tiền",
        "1 | Máy in nhiệt mã vạch | Cái | 4 | 6.250.000 | 25.000.000",
        "2 | Giấy in nhãn decal 100x150 | Cuộn | 120 | 85.000 | 10.200.000",
        "Cộng tiền hàng: 35.200.000\tThuế suất GTGT: 8%\tTiền thuế GTGT: 2.816.000",
        "Tổng tiền thanh toán: 38.016.000", "Số tiền viết bằng chữ: Ba mươi tám triệu không trăm mười sáu nghìn đồng.",
        "NGƯỜI MUA HÀNG\tNGƯỜI BÁN HÀNG", "\tKý bởi: " + TC(ban['hoa']),
    ])


def c1(g: Gia) -> str:
    gui = g.cong_ty("CP"); nhan = g.cong_ty(); gd = g.nguoi("M"); lh = g.nguoi("F"); dt = g.nguoi("M")
    return "\n".join(tieu_de_nd30(None, TC(gui["hoa"]), "86/CV-KHDA", "Hà Nội, ngày 12 tháng 01 năm 2026") + [
        "V/v cập nhật tiến độ giai đoạn 2", f"dự án {DA('Hải Đăng')}", "",
        f"Kính gửi: {TC(nhan['ten'])}", "",
        f"Thực hiện hợp đồng hợp tác số 15/2025/HĐHT, {TC(gui['ten'])} xin thông báo tiến độ giai đoạn 2 của dự án "
        f"{DA('Hải Đăng')} (mã {DA('HD25-HQ')}) như sau:",
        "1. Hoàn thành tích hợp hệ thống kho với cổng hải quan điện tử: 85%.",
        f"2. Dự kiến bàn giao bản thử nghiệm ngày 27/02/2026. Hồ sơ kỹ thuật lưu tại thư mục {DA('HD25-HQ')}/GD2.",
        f"Đầu mối của chúng tôi: {lh['xung']} {HT(lh['ten'])}, Trưởng nhóm dự án, điện thoại {SO('SDT', 'lh')}, "
        f"email {EM(g.email_cty(lh, gui))}.",
        f"Đề nghị Quý Công ty cử {dt['xung'].lower()} {HT(dt['ten'])} (điện thoại {SO('SDT', 'dt', 'cach')}, email {EM(g.email_cty(dt, nhan))}) "
        f"phối hợp nghiệm thu. Thông tin về dự án hai dang chỉ trao đổi qua kênh bảo mật đã thống nhất.",
        "Trân trọng./.", "",
        "Nơi nhận:\tTỔNG GIÁM ĐỐC", "- Như trên;\t(Đã ký)", "- Lưu: VT, KHDA.\t" + HT(gd['ten']),
        f"Địa chỉ: {DC(g.dc_moi_1dong())}; Điện thoại: {gui['ban']}; Mã số thuế: {SO('MST', 'gui')}",
        f"(Mã số thuế bên nhận theo hợp đồng: {SO('MST', 'nhan', 'chinhanh')})",
    ])


def c2(g: Gia) -> str:
    cty = g.cong_ty(); den = g.cong_ty("CP"); nv = g.nguoi("M"); nv2 = g.nguoi("F"); gd = g.nguoi("F")
    return "\n".join(tieu_de_nd30(None, TC(cty["hoa"]), "41/GGT-HCNS", "Đà Nẵng, ngày 21 tháng 10 năm 2024") + [
        "", "GIẤY GIỚI THIỆU", "",
        f"{TC(cty['ten'])} trân trọng giới thiệu:",
        f"Ông (bà): {HT(nv['ten'])}\tSố CCCD: {SO('CCCD', 'nv')}\t(CMND cũ: {SO('CMND', 'nv')})",
        f"Liên hệ: {SO('SDT', 'nv')}; {EM(g.email_cty(nv, cty))}",
        "Chức vụ: Kỹ sư triển khai",
        f"Cùng bà: {HT(nv2['ten'])}\tSố CMND: {SO('CMND', 'nv2')}\tSố CCCD: {SO('CCCD', 'nv2')}",
        f"Được cử đến: {TC(den['ten'])}",
        f"Về việc: Khảo sát hiện trạng hạ tầng phục vụ dự án {DA('Sao Mai')} (mã {DA('SM24-KHO')}).",
        f"Đề nghị Quý cơ quan tạo điều kiện để ông (bà) có tên ở trên hoàn thành nhiệm vụ.",
        f"Giấy này có giá trị đến hết ngày 31/10/2024. Mọi trao đổi ghi rõ mã {DA('SM24-KHO')}./.", "",
        f"Mã số thuế đơn vị: {SO('MST', 'cty')}",
        "Nơi nhận:\tGIÁM ĐỐC", "- Như trên;\t(Ký, đóng dấu)", "- Lưu: VT.\t" + HT(gd['ten']),
    ])


def c3(g: Gia) -> str:
    cty = g.cong_ty("CP"); ct = g.nguoi("M"); tk = g.nguoi("F")
    dong = []
    for i in range(1, 9):
        p = g.nguoi()
        dong.append(f"{i} | {HT(p['ten'])} | {SO('SDT', f'n{i}', 'cach' if i % 2 else None)} | {SO('SO_THE', f'n{i}')} | 50.000.000")
    return "\n".join(tieu_de_nd30(None, TC(cty["hoa"]), "07/BB-TCKT", "TP. Hồ Chí Minh, ngày 05 tháng 3 năm 2026") + [
        "", "BIÊN BẢN", f"Bàn giao thẻ thanh toán công ty cho nhân sự dự án {DA('Hải Đăng')}", "",
        "Thời gian bắt đầu: 9 giờ 00 phút, ngày 05/3/2026", "Địa điểm: Phòng họp tầng 6, trụ sở công ty",
        "Thành phần tham dự: Phòng Tài chính - Kế toán và các thành viên dự án có tên dưới đây",
        f"Chủ trì (chủ tọa): {ct['xung']} {HT(ct['ten'])}, Kế toán trưởng",
        f"Thư ký (người ghi biên bản): {tk['xung']} {HT(tk['ten'])}",
        f"Nội dung: Bàn giao thẻ ghi nợ mang tên công ty để chi phí công tác dự án {DA('HD25-HQ')}:",
        "STT | Họ và tên người nhận | Số điện thoại | Số thẻ | Hạn mức (đồng/tháng)", *dong,
        f"Người nhận thẻ chịu trách nhiệm bảo mật số thẻ, mã PIN và chỉ dùng cho chi phí dự án {DA('Hải Đăng')}.",
        f"Thẻ đăng ký theo mã số thuế công ty {SO('MST', 'cty')}.",
        "Cuộc họp kết thúc vào 9 giờ 40 phút, ngày 05/3/2026./.", "",
        "THƯ KÝ\tCHỦ TỌA", f"{HT(tk['ten'])}\t{HT(ct['ten'])}",
    ])


def c4(g: Gia) -> str:
    cty = g.cong_ty("CP"); tp = g.nguoi("F"); gd = g.nguoi("M")
    dong = []
    for i in range(1, 9):
        p = g.nguoi()
        dong.append(f"{i} | {HT(p['ten'])} | {SO('SDT', f'n{i}', 'cham' if i == 3 else None)} | "
                    f"{EM(g.email_cty(p, cty))} | {SO('SO_THE', f'n{i}')} | {SO('STK', f'n{i}')}")
    return "\n".join(tieu_de_nd30(TC(cty["hoa"]), "PHÒNG TÀI CHÍNH - KẾ TOÁN", "19/TTr-TCKT", "Hà Nội, ngày 14 tháng 4 năm 2026") + [
        "", "TỜ TRÌNH", "Về việc đề nghị nâng hạn mức thẻ tín dụng doanh nghiệp cho nhóm dự án", "",
        "Kính gửi: Tổng Giám đốc", f"(Đơn vị: mã số thuế {SO('MST', 'cty')})", "",
        f"Căn cứ kế hoạch triển khai dự án {DA('Sao Mai')} năm 2026; căn cứ Quy chế chi tiêu nội bộ,",
        f"Phòng Tài chính - Kế toán kính trình Tổng Giám đốc xem xét nâng hạn mức thẻ tín dụng doanh nghiệp "
        f"lên 80.000.000 đồng/tháng cho các nhân sự dự án {DA('Sao Mai')} (mã {DA('SM26-TT')}) sau:",
        "STT | Họ và tên | Số điện thoại | Email | Số thẻ hiện dùng | Tài khoản lương", *dong,
        f"Hạn mức mới áp dụng đến khi kết thúc giai đoạn 1 dự án {DA('SM26-TT')}. Kính trình Tổng Giám đốc xem xét, phê duyệt./.", "",
        "Nơi nhận:\tTRƯỞNG PHÒNG", "- Như trên;", "- Lưu: VT, TCKT.\t" + HT(tp['ten']),
        f"Ý kiến phê duyệt của Tổng Giám đốc: Đồng ý. {HT(gd['ten'])}",
    ])


def c5(g: Gia) -> str:
    cty = g.cong_ty(); cu = g.nguoi("M"); moi = g.nguoi("F"); pm = g.nguoi("M"); qa = g.nguoi("F"); gd = g.nguoi("M")
    return "\n".join(tieu_de_nd30(None, TC(cty["hoa"]), "23/TB-HCNS", "Cần Thơ, ngày 02 tháng 6 năm 2026") + [
        "", "THÔNG BÁO", f"Về việc thay đổi nhân sự dự án {DA('Hải Đăng')}", "",
        f"Kể từ ngày 08/6/2026, {TC(cty['ten'])} điều chỉnh nhân sự dự án {DA('Hải Đăng')} (mã {DA('HD26-CT')}) như sau:",
        f"1. {cu['xung']} {HT(cu['ten'])} ({EM(g.email_cty(cu, cty))}) thôi giữ vị trí Trưởng nhóm phát triển để "
        f"nhận nhiệm vụ mới. {cu['anhchi'].capitalize()} {HT(cu['goi'])} bàn giao toàn bộ tài liệu trước ngày 07/6/2026.",
        f"2. {moi['xung']} {HT(moi['ten'])} ({EM(g.email_cty(moi, cty))}, điện thoại {SO('SDT', 'moi')}) giữ vị trí "
        f"Trưởng nhóm phát triển. Mọi yêu cầu kỹ thuật gửi trực tiếp cho {moi['anhchi']} {HT(moi['goi'])}. Thẻ công ty số {SO('SO_THE', 'moi')} chuyển cho {moi['anhchi']} {HT(moi['goi'])} quản lý.",
        f"3. {pm['xung']} {HT(pm['ten'])} ({EM(g.email_cty(pm, cty))}, điện thoại {SO('SDT', 'pm', 'quocte')}) tiếp tục "
        f"làm quản lý dự án; {qa['xung'].lower()} {HT(qa['ten'])} ({EM(g.email_cty(qa, cty))}) phụ trách kiểm thử.",
        f"Tài liệu dự án {DA('HD26-CT')} chỉ chia sẻ trong nhóm, không gửi ra ngoài công ty; tên mã {DA('Hải Đăng')} không dùng trong email gửi đối tác.",
        f"Mã số thuế: {SO('MST', 'cty')}",
        "", "Nơi nhận:\tGIÁM ĐỐC", "- Các thành viên dự án;", "- Lưu: VT, HCNS.\t" + HT(gd['ten']),
    ])


def d1(g: Gia) -> str:
    cty = g.cong_ty(); nn = g.nguoi("M"); gd = g.nguoi("F"); ktt = g.nguoi("M"); tq = g.nguoi("F")
    return "\n".join([
        f"Đơn vị: {TC(cty['hoa'])}\tMẫu số 02 - TT", f"Địa chỉ: {DC(g.dc_moi_1dong())}", f"Mã số thuế: {SO('MST', 'cty')}",
        "\t(Kèm theo Thông tư số 99/2025/TT-BTC)", "",
        "PHIẾU CHI", "Ngày 15 tháng 01 năm 2026\tQuyển số: 01\tSố: PC026", "\tNợ: 141\tCó: 1121", "",
        f"Họ và tên người nhận tiền: {HT(nn['ten'])}",
        f"Địa chỉ: {DC(g.dc_moi_1dong(kieu='thon'))}",
        f"Lý do chi: Tạm ứng công tác phí khảo sát kho tại Bắc Ninh, dự án {DA('SM26-TT')}",
        "Số tiền: 15.000.000 đồng\tViết bằng chữ: Mười lăm triệu đồng chẵn.",
        f"Hình thức: chuyển khoản vào tài khoản số {SO('STK', 'nn')}; chi phí khách sạn thanh toán bằng thẻ công ty "
        f"số {SO('SO_THE', 't1')}, chi phí đi lại bằng thẻ số {SO('SO_THE', 't2')}, tiếp khách bằng thẻ số {SO('SO_THE', 't3')}.",
        f"Hạch toán vào chi phí dự án {DA('Sao Mai')}.",
        "Kèm theo: 01 chứng từ gốc (Giấy đề nghị tạm ứng).", "",
        "Giám đốc\tKế toán trưởng\tThủ quỹ\tNgười lập phiếu\tNgười nhận tiền",
        f"{HT(gd['ten'])}\t{HT(ktt['ten'])}\t{HT(tq['ten'])}\t{HT(tq['ten'])}\t{HT(nn['ten'])}",
        "Đã nhận đủ số tiền (viết bằng chữ): Mười lăm triệu đồng chẵn.",
    ])


def d2(g: Gia) -> str:
    cty = g.cong_ty("CP"); ncc = g.cong_ty(); dn = g.nguoi("F"); ktt = g.nguoi("M"); duyet = g.nguoi("M")
    return "\n".join([
        f"Đơn vị: {TC(cty['hoa'])}\tMẫu số 05 - TT", f"Mã số thuế: {SO('MST', 'cty')}", "Bộ phận: Ban dự án\t(Kèm theo Thông tư số 99/2025/TT-BTC)", "",
        "GIẤY ĐỀ NGHỊ THANH TOÁN", "Ngày 26 tháng 02 năm 2026", "Kính gửi: Giám đốc", "",
        f"Họ và tên người đề nghị thanh toán: {HT(dn['ten'])}",
        f"Bộ phận (hoặc địa chỉ): Ban dự án {DA('Hải Đăng')}",
        f"Nội dung thanh toán: Thanh toán chi phí thuê máy chủ tháng 01-02/2026 cho dự án {DA('HD26-CT')} "
        f"của nhà cung cấp {TC(ncc['ten'])} (mã số thuế {SO('MST', 'ncc')}).",
        f"Email người đề nghị: {EM(g.email_cty(dn, cty))}. Chi phí phân bổ 100% cho dự án {DA('Hải Đăng')}.",
        "Số tiền: 47.520.000 đồng\tViết bằng chữ: Bốn mươi bảy triệu năm trăm hai mươi nghìn đồng.",
        f"Thanh toán vào tài khoản nhà cung cấp số {SO('STK', 'ncc')} tại {g.r.choice(BANK)}; "
        f"hoàn ứng cho người đề nghị vào tài khoản {SO('STK', 'dn')}.",
        f"Các khoản đã trả trước bằng thẻ công ty: thẻ {SO('SO_THE', 't1')} (12.000.000 đồng), "
        f"thẻ {SO('SO_THE', 't2')} (8.400.000 đồng), thẻ {SO('SO_THE', 't3')} (3.150.000 đồng).",
        "(Kèm theo 03 chứng từ gốc.)", "",
        "Người đề nghị thanh toán\tKế toán trưởng\tNgười duyệt",
        f"{HT(dn['ten'])}\t{HT(ktt['ten'])}\t{HT(duyet['ten'])}",
    ])


def d3(g: Gia) -> str:
    cty = g.cong_ty(); lap = g.nguoi("F"); ktt = g.nguoi("M"); gd = g.nguoi("M")
    dong = []
    for i in range(1, 13):
        p = g.nguoi()
        ten = p["ten"].upper() if i in (4, 9) else p["ten"]
        luong = g.r.choice([9_200_000, 11_500_000, 14_800_000, 17_300_000, 22_000_000])
        so = lambda x: f"{x:,}".replace(",", ".")
        dong.append(f"{i} | {HT(ten)} | {SO('CCCD', f'n{i}')} | {so(luong)} | {so(round(luong * 0.105))} | "
                    f"{so(luong - round(luong * 0.105))} | {SO('STK', f'n{i}')}")
    return "\n".join([
        f"Đơn vị: {TC(cty['hoa'])}", f"Mã số thuế: {SO('MST', 'cty')}", f"Bộ phận: Kỹ thuật - nhóm dự án {DA('Sao Mai')}", "(Mẫu tham khảo, Thông tư số 99/2025/TT-BTC)", "",
        "BẢNG THANH TOÁN TIỀN LƯƠNG", "Tháng 02 năm 2026\tSố: BL-02/2026", "",
        "STT | Họ và tên | Số định danh cá nhân | Lương thực tế | Các khoản khấu trừ (BHXH, BHYT, BHTN) | Thực lĩnh | Số tài khoản nhận lương",
        *dong, "Tổng cộng số tiền (viết bằng chữ): theo bảng kê chi tiết đính kèm.", "",
        "\tNgày 28 tháng 02 năm 2026", "Người lập biểu\tKế toán trưởng\tGiám đốc",
        f"{HT(lap['ten'])}\t{HT(ktt['ten'])}\t{HT(gd['ten'])}",
    ])


TAI_LIEU = [
    ("A1_to_khai_cu_tru_CT01", a1), ("A2_to_khai_ho_chieu_TK01", a2), ("A3_dang_ky_thue_05DK", a3),
    ("A4_quyet_toan_TNCN", a4), ("A5_to_khai_BHXH_TK1TS", a5), ("A6_so_yeu_ly_lich_2C", a6),
    ("A7_don_khoi_kien_23DS", a7), ("B1_de_nghi_dang_ky_DN", b1), ("B2_danh_sach_thanh_vien", b2),
    ("B3_hop_dong_lao_dong", b3), ("B4_hop_dong_dich_vu_bao_mat", b4), ("B5_hoa_don_GTGT", b5),
    ("C1_cong_van_tien_do", c1), ("C2_giay_gioi_thieu", c2), ("C3_bien_ban_ban_giao_the", c3),
    ("C4_to_trinh_the_tin_dung", c4), ("C5_thong_bao_nhan_su", c5), ("D1_phieu_chi", d1),
    ("D2_de_nghi_thanh_toan", d2), ("D3_bang_luong", d3),
]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dvhc", default=str(HERE.parents[2] / "ViGuard-tai-nguyen" / "du-lieu" / "don-vi-hanh-chinh-2025"))
    ap.add_argument("--ghi-de", action="store_true", help="ghi đè tệp nguồn đã có (mất phần người duyệt đã sửa)")
    a = ap.parse_args()
    dvhc = json.loads((Path(a.dvhc) / "full_json_generated_data_vn_units.json").read_text(encoding="utf-8"))
    g = Gia(random.Random(SEED), dvhc)
    out = HERE / "nguon"
    out.mkdir(exist_ok=True)
    for ten, f in TAI_LIEU:
        text = unicodedata.normalize("NFC", f(g)).replace("\t", "    ") + "\n"
        p = out / f"{ten}.txt"
        if p.exists() and not a.ghi_de:
            print("giữ nguyên", p.name)
            continue
        p.write_text(text, encoding="utf-8", newline="\n")
        print("đã ghi", p.name)


if __name__ == "__main__":
    main()
