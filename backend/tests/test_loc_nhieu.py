"""Bộ lọc nhiễu hiển thị (app/loc_nhieu.py): ba quy tắc, dữ liệu giả. Không cần mô hình."""

from __future__ import annotations

from dataclasses import dataclass

from app.loc_nhieu import loc_goi_y, loc_thuc_the


@dataclass
class Item:
    start: int
    end: int
    type: str
    text: str


def at(text: str, sub: str, type_: str, nth: int = 0) -> Item:
    pos = -1
    for _ in range(nth + 1):
        pos = text.index(sub, pos + 1)
    return Item(pos, pos + len(sub), type_, sub)


def giu(items, text, ham):
    return [i.text for i in ham(items, text)]


# --- Quy tắc 1: mã trường Word ---

def test_ma_truong_word_bi_bo_khoi_ca_hai_danh_sach():
    text = "MERGEFIELD HO_VA_TEN Nguyễn Văn An NƠI_Ở_HIỆN_NAY"
    items = [at(text, "MERGEFIELD", "TO_CHUC"), at(text, "HO_VA_TEN", "HO_TEN"), at(text, "NƠI_Ở_HIỆN_NAY", "DIA_CHI"),
             at(text, "Nguyễn Văn An", "HO_TEN")]
    assert giu(items, text, loc_thuc_the) == ["Nguyễn Văn An"]
    assert giu(items, text, loc_goi_y) == ["Nguyễn Văn An"]


def test_email_co_gach_duoi_va_loai_co_kiem_tra_khong_bi_dung_toi():
    text = "nguyen_van_an@mail.vn 0912345678 MERGEFIELD"
    items = [at(text, "nguyen_van_an@mail.vn", "EMAIL"), at(text, "0912345678", "SDT")]
    assert giu(items, text, loc_thuc_the) == ["nguyen_van_an@mail.vn", "0912345678"]
    assert giu([at(text, "nguyen_van_an@mail.vn", "TO_CHUC")], text, loc_thuc_the) == ["nguyen_van_an@mail.vn"]  # có @ thì giữ


# --- Quy tắc 2: cụm cố định ---

def test_quoc_hieu_tieu_ngu_va_tieu_de_bien_ban_bi_bo():
    text = ("CỘNG HOÀ XÃ HỘI CHỦ NGHĨA VIỆT NAM Độc lập – Tự do – Hạnh phúc ------o0o------ "
            "Biên bản Nghiệm thu và Thanh lý Hợp đồng dịch vụ")
    items = [at(text, "XÃ HỘI CHỦ", "HO_TEN"), at(text, "Tự do", "DIA_CHI"), at(text, "Hạnh", "DIA_CHI"),
             at(text, "Biên bản Nghiệm", "TO_CHUC"), at(text, "Thanh", "HO_TEN")]
    assert giu(items, text, loc_thuc_the) == []
    assert giu(items, text, loc_goi_y) == []


def test_dai_dien_ben_va_ky_ten_bi_bo():
    text = "ĐẠI DIỆN BÊN SỬ DỤNG DỊCH VỤ (BÊN A) [Ký và ghi rõ họ tên]"
    items = [at(text, "BÊN", "HO_TEN"), at(text, "họ tên", "HO_TEN")]
    assert giu(items, text, loc_thuc_the) == []


def test_ten_cong_ty_that_khong_bi_cum_co_dinh_nuot():
    text = "Hợp đồng dịch vụ giữa CÔNG TY TNHH GIẢI PHÁP NHÀ MÁY THÔNG MINH VIỆT NAM và ông Trần Văn Bình"
    items = [at(text, "CÔNG TY TNHH GIẢI PHÁP NHÀ MÁY THÔNG MINH VIỆT NAM", "TO_CHUC"), at(text, "Trần Văn Bình", "HO_TEN")]
    assert len(loc_thuc_the(items, text)) == 2
    assert len(loc_goi_y(items, text)) == 2


# --- Quy tắc 3: họ tên chỉ ở danh sách cần xem lại ---

def test_ho_ten_khong_co_ho_viet_bi_bo_o_goi_y_nhung_giu_o_tu_che():
    text = "Cảm ơn Hạnh và Thanh đã hỗ trợ."
    items = [at(text, "Hạnh", "HO_TEN"), at(text, "Thanh", "HO_TEN")]
    assert giu(items, text, loc_goi_y) == []
    assert giu(items, text, loc_thuc_the) == ["Hạnh", "Thanh"]  # danh sách tự che không bị lọc: không làm lộ thêm


def test_ho_ten_co_ho_viet_duoc_giu_ke_ca_khong_dau_va_in_hoa():
    text = "Nguyễn Thị Hoa; NGUYỄN VĂN AN; Tran Van Binh; Lê Minh"
    items = [at(text, s, "HO_TEN") for s in ("Nguyễn Thị Hoa", "NGUYỄN VĂN AN", "Tran Van Binh", "Lê Minh")]
    assert len(loc_goi_y(items, text)) == 4


def test_ten_don_co_danh_xung_hoac_nhan_truoc_duoc_giu():
    text = "ông Hạnh; Họ và tên: Thanh; anh Tuấn; Giám đốc: Sơn; chị Mai và Lan"
    items = [at(text, "Hạnh", "HO_TEN"), at(text, "Thanh", "HO_TEN"), at(text, "Tuấn", "HO_TEN"), at(text, "Sơn", "HO_TEN"),
             at(text, "Lan", "HO_TEN")]
    assert giu(items, text, loc_goi_y) == ["Hạnh", "Thanh", "Tuấn", "Sơn"]  # "Lan" không có danh xưng liền trước


def test_loai_khac_cua_goi_y_khong_bi_quy_tac_ho_ten_lam_roi():
    text = "Số 12 Hạnh Phúc, 0912345678"
    items = [at(text, "Số 12 Hạnh Phúc", "DIA_CHI"), at(text, "0912345678", "SDT")]
    assert len(loc_goi_y(items, text)) == 2


def test_danh_sach_rong():
    assert loc_goi_y([], "abc") == []
    assert loc_thuc_the([], "abc") == []


# --- Qua API (bộ lọc bật mặc định) ---

def test_scan_qua_api_loc_ma_truong_va_goi_y_khong_ho(monkeypatch):
    import re

    from fastapi.testclient import TestClient

    from app.main import app
    from viguard_engine.second_detector import WordPred

    class Gliner:
        name = "fake-gliner"

        def predict(self, texts, prompts, threshold):
            return [[{"start": m.start(), "end": m.end(), "label": "organization", "score": 0.9}
                     for m in re.finditer("MERGEFIELD", t)] if "organization" in prompts else [] for t in texts]

    class OpenMed:
        name = "fake-openmed"
        inside_types = frozenset()

        def predict_words(self, text):
            tab = {"Hanh": {"B-FIRSTNAME": 0.9}, "Nguyen": {"B-FIRSTNAME": 0.9}}
            return [WordPred(m.start(), m.end(), tab.get(m.group(), {"O": 1.0})) for m in re.finditer(r"\S+", text)]

    monkeypatch.setattr(app.state, "model", Gliner(), raising=False)
    monkeypatch.setattr(app.state, "second", OpenMed(), raising=False)
    monkeypatch.setattr(app.state, "second_min_score", 0.5, raising=False)
    monkeypatch.setattr(app.state, "hybrid", True, raising=False)
    monkeypatch.delenv("VIGUARD_LOC_NHIEU", raising=False)
    body = TestClient(app).post("/api/scan", json={"text": "MERGEFIELD HO_VA_TEN. Cam on Hanh va Nguyen ."}).json()
    assert all("MERGEFIELD" not in e["text"] for e in body["entities"])
    assert {s["text"] for s in body["suspects"]} == {"Nguyen"}   # "Hanh" không phải họ, "Nguyen" là họ
