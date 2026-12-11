"""Test công cụ đo kiến trúc lai (do_lai.py): mô hình giả, tài liệu giả tạo ngay trong test (không dùng eval/data)."""
from __future__ import annotations

import itertools
import json
import re

import pytest

import do_lai as dl
from metrics import Span
from viguard_engine import Entity, EntitySource
from viguard_engine.second_detector import WordPred

T1 = "Ông Nguyễn Văn An gọi 0912345678 cho bà Trần Thị Bình."
T2 = "Liên hệ email an@vidu.vn hoặc 0987654321."
T3 = "Ký tên: LÊ VĂN CƯỜNG."


class FakeNer:
    """Trả cụm đã cho với điểm cố định cho nhãn "person name" (giống GlinerModel.predict)."""

    name = "fake"

    def __init__(self, phrases):
        self.phrases = phrases

    def predict(self, texts, prompts, threshold):
        out = []
        for t in texts:
            preds = []
            for phrase, score in self.phrases.items():
                if "person name" in prompts and score >= threshold:
                    preds += [{"start": m.start(), "end": m.end(), "label": "person name", "score": score}
                              for m in re.finditer(re.escape(phrase), t)]
            out.append(preds)
        return out


class FakeWords:
    name = "fake"
    inside_types = frozenset({"PHONE"})

    def __init__(self, table):
        self.table = table

    def predict_words(self, text):
        return [WordPred(m.start(), m.end(), self.table.get(m.group(), {"O": 1.0})) for m in re.finditer(r"\S+", text)]


def doc(ten: str, text: str, *pieces: tuple[str, str]) -> dict:
    gold = []
    for piece, typ in pieces:
        i = text.index(piece)
        gold.append(Span(i, i + len(piece), typ))
    return {"ten": ten, "text": text, "gold": gold}


@pytest.fixture
def docs():
    return [
        doc("d1", T1, ("Nguyễn Văn An", "HO_TEN"), ("0912345678", "SDT"), ("Trần Thị Bình", "HO_TEN")),
        doc("d2", T2, ("an@vidu.vn", "EMAIL"), ("0987654321", "SDT")),
        doc("d3", T3, ("LÊ VĂN CƯỜNG", "HO_TEN")),
    ]


@pytest.fixture
def models():
    ner = FakeNer({"Nguyễn Văn An": 0.80, "Trần Thị Bình": 0.35})   # An đạt ngưỡng, Bình dưới ngưỡng 0,5 nhưng >= sàn 0,30
    words = FakeWords({
        "Trần": {"B-LASTNAME": 0.9, "O": 0.1}, "Thị": {"B-MIDDLENAME": 0.9, "O": 0.1}, "Bình": {"B-FIRSTNAME": 0.9, "O": 0.1},
        "LÊ": {"B-LASTNAME": 0.9, "O": 0.1}, "VĂN": {"B-MIDDLENAME": 0.9, "O": 0.1}, "CƯỜNG": {"B-FIRSTNAME": 0.9, "O": 0.1},
    })
    return ner, words


def ent(text, piece, typ, source=EntitySource.REGEX, flags=()):
    i = text.index(piece)
    return Entity(i, i + len(piece), typ, piece, 0.9, source, tuple(flags))


# --- Bảng bổ trợ ---

def test_phan_nhom_covers_all_sixteen_combinations_exactly():
    seen = set()
    for dat, duoi, om in itertools.product([False, True], repeat=3):
        row = {"g_dat": dat, "g_duoi": duoi, "om": om}
        nhom = dl.phan_nhom(row)
        assert nhom in dl.NHOM
        seen.add(nhom)
    assert seen == set(dl.NHOM)
    # GLiNER đạt ngưỡng ưu tiên hơn dưới ngưỡng; dưới ngưỡng + OpenMed là nhóm riêng
    assert dl.phan_nhom({"g_dat": True, "g_duoi": True, "om": False}) == "chi_gliner_dat"
    assert dl.phan_nhom({"g_dat": False, "g_duoi": True, "om": True}) == "gliner_duoi_va_openmed"
    assert dl.phan_nhom({"g_dat": False, "g_duoi": False, "om": True}) == "chi_openmed"


def test_danh_dau_dap_an_touch_and_same_type_and_ignored_openmed_types():
    text = "Ông Nguyễn Văn An sinh ngày 01/01/1990."
    gold = [Span(text.index("Nguyễn"), text.index("Nguyễn") + len("Nguyễn Văn An"), "HO_TEN")]
    om_ngay_sinh = ent(text, "Nguyễn Văn", "NGAY_SINH", EntitySource.OPENMED)   # loại ViGuard không che: bỏ qua
    om_dia_chi = ent(text, "Văn An", "DIA_CHI", EntitySource.OPENMED)          # chạm nhưng khác loại
    row = dl.danh_dau_dap_an(text, gold, [], [], [], [om_ngay_sinh, om_dia_chi])[0]
    assert row["om"] is True and row["om_cl"] is False
    row2 = dl.danh_dau_dap_an(text, gold, [], [], [], [om_ngay_sinh])[0]
    assert row2["om"] is False
    # Chỉ chạm khoảng trắng không tính
    gap = Entity(text.index("Nguyễn") + len("Nguyễn Văn An"), text.index("Nguyễn") + len("Nguyễn Văn An") + 1, "HO_TEN", " ", 0.9)
    assert dl.danh_dau_dap_an(text, gold, [gap], [], [], [])[0]["luat"] is False


def test_tong_hop_bo_tro_counts_split_and_small_flag():
    def row(loai, luat, dat, duoi, om):
        return {"loai": loai, "luat": luat, "g_dat": dat, "g_duoi": duoi, "om": om,
                "luat_cl": luat, "g_dat_cl": dat, "g_duoi_cl": duoi, "om_cl": om}
    rows = ([row("SDT", True, False, False, False)] * 60 + [row("HO_TEN", False, True, False, False)] * 30
            + [row("HO_TEN", False, False, False, True)] * 1 + [row("HO_TEN", False, False, False, False)] * 9)
    b = dl.tong_hop_bo_tro(rows)
    assert b["tong_dap_an"] == 100
    n = b["nhom"]
    assert n["chi_openmed"]["tong"] == 1 and n["chi_openmed"]["luat_khong_bat"] == 1 and n["chi_openmed"]["nho_tong"] is True
    assert n["chi_gliner_dat"]["tong"] == 30 and n["chi_gliner_dat"]["nho_tong"] is False
    assert n["khong_mo_hinh"]["luat_bat"] == 60 and n["khong_mo_hinh"]["luat_khong_bat"] == 9
    assert n["khong_mo_hinh"]["ti_le_luat_khong_bat"] == pytest.approx(0.09)
    assert sum(x["tong"] for x in n.values()) == 100
    assert b["theo_loai"]["HO_TEN"]["chi_openmed"] == 1


# --- Kiểm chứa phần cũ ---

def test_kiem_chua_detects_violation():
    text = "abcdefghij klm"
    cu = [Entity(0, 5, "HO_TEN", text[:5], 1.0)]
    assert dl.kiem_chua(text, cu, [Entity(0, 6, "HO_TEN", text[:6], 1.0)]) == {"thieu": 0, "thieu_khong_khoang_trang": 0}
    r = dl.kiem_chua(text, cu, [Entity(0, 3, "HO_TEN", text[:3], 1.0)])
    assert r == {"thieu": 2, "thieu_khong_khoang_trang": 2}
    # Phần thiếu chỉ là khoảng trắng: ghi riêng
    t2 = "ab cd"
    r2 = dl.kiem_chua(t2, [Entity(0, 5, "HO_TEN", t2, 1.0)], [Entity(0, 2, "HO_TEN", "ab", 1.0), Entity(3, 5, "HO_TEN", "cd", 1.0)])
    assert r2 == {"thieu": 1, "thieu_khong_khoang_trang": 0}


# --- Chỉ số ---

def test_chi_so_perfect_and_empty(docs):
    texts = [d["text"] for d in docs]
    perfect = dl.chi_so(docs, texts, [list(d["gold"]) for d in docs])
    assert perfect["f2_chat"] == 1.0 and perfect["lo_hoan_toan"] == 0 and perfect["ti_le_che_kin"] == 1.0
    assert perfect["so_thuc_the"] == 6 and perfect["theo_loai"]["HO_TEN"]["dap_an"] == 3
    empty = dl.chi_so(docs, texts, [[] for _ in docs])
    assert empty["f2_chat"] == 0.0 and empty["lo_hoan_toan"] == 6 and empty["ti_le_lo_hoan_toan"] == 1.0
    assert empty["theo_loai"]["SDT"]["lo"] == 2


def test_thong_ke_duyet(docs):
    texts = [d["text"] for d in docs]
    sus = [[ent(T1, "Trần Thị Bình", "HO_TEN"), ent(T1, "Ông", "HO_TEN")], [], []]
    r = dl.thong_ke_duyet(docs, texts, sus)
    assert r["so_cho"] == 2 and r["cham_dap_an"] == 1 and r["do_chinh_xac"] == 0.5
    assert dl.thong_ke_duyet(docs, texts, [[], [], []])["do_chinh_xac"] is None


# --- Chạy cả luồng với mô hình giả ---

def test_chay_bien_the_end_to_end(docs, models):
    ner, words = models
    res, chi_tiet = dl.chay_bien_the(docs, lambda d: d["text"], ner, words, [0.30, 0.50])
    cfg = res["cau_hinh"]
    for key in ("R", "E", "A", "E_lop2_chap_nhan_het", "H_lai@0.30", "H_lai@0.30_chap_nhan_het", "H_lai@0.30_ly_tuong",
                "H_lai@0.50", "H_lai@0.50_chap_nhan_het", "H_lai@0.50_ly_tuong"):
        assert key in cfg and 0.0 <= cfg[key]["f2_chat"] <= 1.0
    # Luồng cũ che An, SĐT, email (luật + GLiNER đạt ngưỡng); không che Bình (0,35) và LÊ VĂN CƯỜNG
    assert cfg["E"]["lo_hoan_toan"] == 2
    # Kiến trúc lai chỉ thêm: lộ không tăng, tự che của E được chứa (vi phạm 0)
    assert cfg["H_lai@0.30"]["lo_hoan_toan"] <= cfg["E"]["lo_hoan_toan"]
    assert cfg["H_lai@0.30_chap_nhan_het"]["lo_hoan_toan"] <= cfg["H_lai@0.30"]["lo_hoan_toan"]
    assert cfg["H_lai@0.30_ly_tuong"]["lo_hoan_toan"] <= cfg["H_lai@0.30"]["lo_hoan_toan"]
    for key in ("0.30", "0.50"):
        assert res["kiem_chua_phan_cu"][key]["so_tai_lieu_vi_pham"] == 0
    # Cùng dữ liệu, sàn ứng viên 0,30 thấy Bình dưới ngưỡng, sàn 0,50 thì không
    n30 = res["bang_bo_tro"]["0.30"]["cham"]["nhom"]
    n50 = res["bang_bo_tro"]["0.50"]["cham"]["nhom"]
    assert n30["gliner_duoi_va_openmed"]["tong"] == 1 and n50["gliner_duoi_va_openmed"]["tong"] == 0
    assert n50["chi_openmed"]["tong"] == n30["chi_openmed"]["tong"] + 1   # Bình rơi sang nhóm "chỉ OpenMed"
    assert n30["chi_openmed"]["tong"] == 1 and n30["chi_openmed"]["luat_khong_bat"] == 1   # LÊ VĂN CƯỜNG
    assert n30["chi_gliner_dat"]["tong"] == 1 and n30["ca_hai"]["tong"] == 0               # Nguyễn Văn An (OpenMed giả không thấy)
    assert n30["khong_mo_hinh"]["luat_bat"] == 3                                           # SĐT x2, email
    assert sum(x["tong"] for x in n30.values()) == 6
    assert len(chi_tiet["0.30"]) == 6
    # Có số chỗ cần duyệt của H
    assert cfg["H_lai@0.30"]["can_duyet"]["so_cho"] >= 0 and "dong_thuan" in cfg["H_lai@0.30"]["can_duyet"]


def test_output_contains_no_document_text(docs, models):
    ner, words = models
    res, chi_tiet = dl.chay_bien_the(docs, lambda d: d["text"], ner, words, [0.30])
    texts = [d["text"] for d in docs]
    g = dl.do_gio(texts, lambda t: len(t), lambda t: len(t))
    rep = {"moi_truong": {"cpu": "cpu giả", "so_luong": 1, "torch_threads": 1},
           "du_lieu": {"so_tai_lieu": 3, "so_thuc_the": 6}, "giao_thuc": {"san": ["0.30"], "openmed_min": 0.5},
           "bien_the": {"goc": res}, "thoi_gian_ram": {**g, "rss_truoc_nap_mb": 1.0, "rss_sau_nap_mb": 2.0, "rss_dinh_mb": 3.0}}
    out = json.dumps(rep, ensure_ascii=False) + json.dumps(chi_tiet, ensure_ascii=False) + dl.viet_bao_cao(rep)
    for piece in ("Nguyễn Văn An", "Trần Thị Bình", "0912345678", "0987654321", "an@vidu.vn", "LÊ VĂN CƯỜNG", "Liên hệ", "Ký tên"):
        assert piece not in out, piece
    assert "Bảng bổ trợ" in out and "tự che của H chứa tự che của E" in out and "Thời gian đầu-cuối" in out


def test_do_gio_runs_each_pass_separately_and_reports_rss(docs):
    calls = []
    g = dl.do_gio([d["text"] for d in docs], lambda t: calls.append("E"), lambda t: calls.append("H"))
    assert calls == ["E", "E", "E", "H", "H", "H"]
    assert g["E"]["s_moi_tai_lieu"] >= 0 and g["H"]["rss_max_mb"] > 0 and len(g["H"]["tung_tai_lieu"]) == 3
