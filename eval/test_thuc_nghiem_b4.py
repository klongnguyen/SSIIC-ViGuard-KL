"""Test Bảng 4 (eval/thuc_nghiem_b4.py, thuc_nghiem_thay_tam.py): chỉ dữ liệu giả, mô hình giả, không Drive thật."""
from __future__ import annotations

import ast
import base64
import csv
import hashlib
import importlib.util
import io
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

pytest.importorskip("lxml")

import thuc_nghiem as tn
import thuc_nghiem_b2_b7 as tb
import thuc_nghiem_b4 as t4
import thuc_nghiem_b5_b6_b8 as t5
from test_benchmark_drive import FakeDrive
from test_thuc_nghiem import FakeMoHinh, locked  # noqa: F401  (locked: fixture dùng lại từ test Bảng 1)
from test_thuc_nghiem_b2_b7 import ReadDrive, _bi_mat, _chay_b1, _settings_b, cay_drive, fake_fetch
from thuc_nghiem_thay_tam import ThayTam, module_engine
from viguard_engine import detect_hybrid
from viguard_engine.second_detector import WordPred

ROOT = Path(__file__).resolve().parents[1]
RUN_ID = tn.RUN_ID_CHUNG


def _generator():
    spec = importlib.util.spec_from_file_location("tao_nb_tn_b4", ROOT / "scripts/tao_notebook_thuc_nghiem.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# ------------------------------------------------------------------------- mô hình giả cho từng phép tắt

class GlinerGia:
    """GLiNER giả: "Ông <tên>," là họ tên (0,8); "12 Lê Lợi" là địa chỉ (0,9)."""

    name = "gliner-gia"

    def __init__(self):
        self.so_goi = 0

    def predict(self, texts, prompts, threshold):
        self.so_goi += 1
        out = []
        for t in texts:
            preds = []
            if "person name" in prompts:
                preds += [{"start": m.start(1), "end": m.end(1), "label": "person name", "score": 0.8}
                          for m in re.finditer(r"Ông ([^,\n]+),", t) if 0.8 >= threshold]
            if "address" in prompts:
                preds += [{"start": m.start(), "end": m.end(), "label": "address", "score": 0.9} for m in re.finditer(r"12 Lê Lợi", t)]
            out.append(preds)
        return out


class OpenmedGia:
    """OpenMed giả: chỉ những từ có trong `tu` (từ → nhãn B-...) được gán, xác suất 0,9."""

    name = "openmed-gia"
    inside_types = frozenset()

    def __init__(self, tu=None):
        self.tu = dict(tu or {})
        self.so_goi = 0

    def predict_words(self, text):
        self.so_goi += 1
        out = []
        for m in re.finditer(r"\S+", text):
            nhan = self.tu.get(m.group().strip(".,"))
            if nhan:
                out.append(WordPred(m.start(), m.end(), {nhan: 0.9, "O": 0.1}))
        return out


TEN_OM = {"Quang": "B-FIRSTNAME", "Vinh": "I-LASTNAME"}
# (phép tắt, văn bản, từ OpenMed): bản tắt phải KHÁC H′ đầy đủ ở văn bản này
CA_TAC_DUNG = [
    ("K01", "Anh Quang Vinh ký.", TEN_OM),
    ("K02", "Ông Nguyễn Văn An, SĐT 0912345678.", {}),
    ("K04", "Ông Nguyễn Văn An, SĐT 0912345678.", {}),
    ("K05", "mã 0112345678 khác", {}),
    ("K06", "Số tham chiếu 372918465 xong", {}),
    ("K06", "mã đơn hàng 079203004567 xong", {}),
    ("K06b", "Ông nhân viên, ký.", {}),
    ("K07", "Ông Trần Minh Khoa, SĐT 0912345678. Sau đó anh Khoa ký.", {}),
    ("K07b", "Ông Nguyễn Văn An, SĐT 0912345678. NGUYỄN VĂN AN ký.", {}),
    ("K07c", "Ông Trần Minh Khoa, SĐT 0912345678. Sau đó anh Khoa ký.", {}),
    ("K08", "Hộ chiếu: B1234567 hết hạn.", {}),
    ("K08", "Địa chỉ: 99 Hai Bà Trưng, Quận 3.", {}),
    ("K08", "Công ty TNHH Sao Mai Việt Nam ký.", {}),
    ("K08", "Nguyen Van An ky ten.", {}),
    ("K08", "Nhà ở 12 Lê Lợi, Phường Bến Nghé, Thành phố Hồ Chí Minh nhé.", {}),
    ("K08a", "Hộ chiếu: B1234567 hết hạn.", {}),
    ("K08b", "Địa chỉ: 99 Hai Bà Trưng, Quận 3.", {}),
    ("K08c", "Công ty TNHH Sao Mai Việt Nam ký.", {}),
    ("K08d", "Nguyen Van An ky ten.", {}),
    ("K08e", "Nhà ở 12 Lê Lợi, Phường Bến Nghé, Thành phố Hồ Chí Minh nhé.", {}),
    ("K10", "Anh Quang Vinh ký.", TEN_OM),
    ("K10", "Địa chỉ: 12 Lê Lợi, Q1 ĐT 0912345678", {}),
]


def _kq(res):
    return ([(e.start, e.end, e.type, e.source.value, e.flags) for e in res.entities],
            [(s.start, s.end, s.type, s.source) for s in res.suspects])


@pytest.mark.parametrize("ma,text,tu", CA_TAC_DUNG, ids=[f"{m}-{i}" for i, (m, _t, _u) in enumerate(CA_TAC_DUNG)])
def test_each_switch_changes_the_result_on_a_sentence_built_for_it(ma, text, tu):
    gl, om = GlinerGia(), OpenmedGia(tu)
    day_du = _kq(t4.chay_bien_the("Hp", text, {}, gl, om))
    assert _kq(t4.chay_bien_the(ma, text, {}, gl, om)) != day_du


def test_not_turning_anything_off_is_exactly_detect_hybrid():
    for text, tu in (("Ông Nguyễn Văn An, SĐT 0912345678. Anh Quang Vinh ký.", TEN_OM), ("Địa chỉ: 12 Lê Lợi, Q1 ĐT 0912345678", {})):
        gl, om = GlinerGia(), OpenmedGia(tu)
        goc = detect_hybrid(text, {}, gl, om, candidate_floor=0.30, second_min_score=0.5)
        assert _kq(t4.chay_bien_the("Hp", text, {}, gl, om)) == _kq(goc)
        assert _kq(t4.chay_hp(text, {}, gl, om)) == _kq(goc)


def test_hp_matches_the_table_1_runner_and_k02_is_exactly_d():
    mh = FakeMoHinh()
    for text in ("Ông Nguyễn Văn An 3, SĐT 0912345003. Số 3\nAnh An ký tên, ngày 3.", "Ông Lê Hữu Bình, email a@b.vn. Anh Bình ký."):
        gl, om = mh.gliner(), mh.openmed()
        assert _kq(t4.chay_bien_the("Hp", text, {}, gl, om)) == _kq(tn.chay_Hp(text, {}, mh))
        assert _kq(t4.chay_bien_the("K02", text, {}, gl, om)) == _kq(tn.chay_D(text, {}, mh))


def test_k01_removes_openmed_only_and_k02_removes_gliner_only():
    gl, om = GlinerGia(), OpenmedGia(TEN_OM)
    text = "Ông Nguyễn Văn An, SĐT 0912345678. Anh Quang Vinh ký."
    t4.chay_bien_the("K01", text, {}, gl, om)
    assert om.so_goi == 0 and gl.so_goi > 0
    gl2, om2 = GlinerGia(), OpenmedGia(TEN_OM)
    t4.chay_bien_the("K02", text, {}, gl2, om2)
    assert gl2.so_goi == 0 and om2.so_goi > 0


def test_k10_has_no_review_spots_and_uses_longest_first_while_k10b_uses_the_old_resolver():
    text = "Địa chỉ: 12 Lê Lợi, Q1 ĐT 0912345678"
    gl, om = GlinerGia(), OpenmedGia()
    hp = t4.chay_bien_the("Hp", text, {}, gl, om)
    k10 = t4.chay_bien_the("K10", text, {}, gl, om)
    k10b = t4.chay_bien_the("K10b", text, {}, gl, om)
    assert not k10.suspects and not k10b.suspects
    assert [e.type for e in k10.entities] == ["DIA_CHI"] and k10.entities[0].end - k10.entities[0].start == len(text) - len("Địa chỉ: ")
    assert "SDT" in [e.type for e in hp.entities] and "SDT" in [e.type for e in k10b.entities]     # tách số định danh ở luồng cũ
    # K10 gom OpenMed-only thành tự che (Hp để ở cần duyệt)
    gl, om = GlinerGia(), OpenmedGia(TEN_OM)
    text = "Anh Quang Vinh ký."
    assert t4.chay_bien_the("Hp", text, {}, gl, om).suspects and [e.text for e in t4.chay_bien_the("K10", text, {}, gl, om).entities] == ["Quang Vinh"]


def test_k10_drops_ngay_sinh_and_dinh_danh_and_keeps_only_above_threshold_gliner():
    om = OpenmedGia({"1990-01-01": "B-DATEOFBIRTH", "Nam": "B-FIRSTNAME"})
    text = "Sinh 1990-01-01 anh Nam đến."
    res = t4.chay_bien_the("K10", text, {}, GlinerGia(), om)
    assert [e.type for e in res.entities] == ["HO_TEN"]                 # ngày sinh chỉ gợi ý, không tự che
    assert t4.chay_bien_the("K10", text, {}, GlinerGia(), om).suspects == []


# ------------------------------------------------------------------------- trả lại bản gốc

def _tat_ca_thuoc_tinh():
    """Mọi (đối tượng, tên thuộc tính) mà một phép tắt nào có thể thay, cùng bản gốc."""
    out = {}
    for ma in t4.THU_TU_PHEP:
        for obj, ten, _tao in t4.ke_hoach(ma).thay:
            out[(obj.__name__, ten)] = (obj, getattr(obj, ten))
    return out


def test_every_switch_restores_the_originals_even_when_the_model_fails():
    goc = _tat_ca_thuoc_tinh()
    assert len(goc) >= 14

    class GliHong(GlinerGia):
        def predict(self, texts, prompts, threshold):
            raise RuntimeError("hỏng giữa chừng")

    for ma in t4.THU_TU_PHEP:
        assert t4.chay_bien_the(ma, "Ông Nguyễn Văn An, SĐT 0912345678.", {}, GlinerGia(), OpenmedGia(TEN_OM)) is not None
        if ma != "K02":                                             # K02 không gọi GLiNER nên không có gì hỏng
            with pytest.raises(RuntimeError):
                t4.chay_bien_the(ma, "Ông Nguyễn Văn An, SĐT 0912345678.", {}, GliHong(), OpenmedGia())
        for (ten_module, ten), (obj, ban_goc) in goc.items():
            assert getattr(obj, ten) is ban_goc, (ma, ten_module, ten)


def test_thay_tam_restores_in_reverse_order_and_when_an_attribute_is_missing():
    import types

    m = types.SimpleNamespace(a=1, b=2)
    with ThayTam([(m, "a", lambda goc: goc + 10), (m, "b", lambda goc: goc + 20)]):
        assert (m.a, m.b) == (11, 22)
    assert (m.a, m.b) == (1, 2)
    with pytest.raises(AttributeError):
        with ThayTam([(m, "a", lambda goc: 99), (m, "khong_co", lambda goc: 0)]):
            pass
    assert m.a == 1 and not hasattr(m, "khong_co")
    with pytest.raises(ValueError):
        with ThayTam([(m, "a", lambda goc: 5)]):
            assert m.a == 5
            raise ValueError("lỗi trong khối")
    assert m.a == 1
    with ThayTam([(m, "a", lambda goc: goc + 1)]):                 # lồng nhau: mỗi lớp trả lại đúng giá trị của nó
        with ThayTam([(m, "a", lambda goc: goc * 10)]):
            assert m.a == 20
        assert m.a == 2
    assert m.a == 1


def test_module_engine_returns_the_module_not_the_function_of_the_same_name():
    import viguard_engine

    assert callable(viguard_engine.detect) and not hasattr(viguard_engine.detect, "_RULES")      # thuộc tính gói là HÀM detect
    assert hasattr(module_engine("detect"), "_RULES") and hasattr(module_engine("dinh_tuyen"), "bao_dam_chua_cu")


def test_unknown_switch_is_refused():
    with pytest.raises(KeyError):
        t4.ke_hoach("K03")
    with pytest.raises(KeyError):
        t4.chay_bien_the("K09", "x", {}, None, None)
    assert set(t4.KHONG_AP_DUNG) == {"K03", "K09"} and "K03" not in t4.PHEP_TAT and "K09" not in t4.PHEP_TAT


def test_switch_names_follow_the_table_4_directory_names():
    for ma, (ten, cha, mo_ta) in t4.PHEP_TAT.items():
        goc = cha or ma
        assert ten == tn.mo_ta(4, goc) and mo_ta
    assert set(t4.THU_TU_K) == {c for c, _ in tn.BANG[4][1]}


# ------------------------------------------------------------------------- nhớ đệm mô hình

def test_cache_gives_identical_results_and_calls_the_models_once_per_document():
    textos = ["Ông Nguyễn Văn An, SĐT 0912345678. Anh Quang Vinh ký.", "Ông Lê Văn Bình, 12 Lê Lợi, Phường Bến Nghé."]
    gl0, om0 = GlinerGia(), OpenmedGia(TEN_OM)
    truc_tiep = [_kq(t4.chay_hp(t, {}, gl0, om0)) for t in textos]
    gl, om = GlinerGia(), OpenmedGia(TEN_OM)
    nd, no = t4.NhoDemGliner(gl), t4.NhoDemOpenmed(om)
    qua_nho = [_kq(t4.chay_bien_the("Hp", t, {}, nd, no)) for t in textos]
    assert qua_nho == truc_tiep and (gl.so_goi, om.so_goi) == (gl0.so_goi, om0.so_goi)
    for ma in t4.THU_TU_PHEP:                                             # mọi bản tắt: mô hình KHÔNG được gọi thêm
        for t in textos:
            t4.chay_bien_the(ma, t, {}, nd, no)
    assert (gl.so_goi, om.so_goi) == (gl0.so_goi, om0.so_goi)
    assert nd.so_goi == gl0.so_goi and nd.so_trung > 0 and no.so_goi == om0.so_goi and no.so_trung > 0
    # kết quả sau mô hình vẫn đổi dưới phép tắt dù lấy từ nhớ đệm
    assert _kq(t4.chay_bien_the("K02", textos[0], {}, nd, no)) != qua_nho[0]
    assert nd.name == "gliner-gia" and no.inside_types == frozenset()          # thuộc tính khác đi thẳng tới mô hình


def test_cache_returns_copies_so_callers_cannot_change_the_stored_prediction():
    nd = t4.NhoDemGliner(GlinerGia())
    texts, prompts = ["Ông Nguyễn Văn An,"], ["person name"]
    a = nd.predict(texts, prompts, 0.5)
    a[0][0]["score"] = 0.0
    assert nd.predict(texts, prompts, 0.5)[0][0]["score"] == 0.8
    assert nd.predict(texts, prompts, 0.3) is not None and nd.so_goi == 2        # ngưỡng khác: gọi lại mô hình


# ------------------------------------------------------------------------- phân tích và chỉ số

def test_variant_analysis_renames_unmatched_prediction_ids_and_keeps_the_gold_list():
    mh = FakeMoHinh()
    gl, om = mh.gliner(), mh.openmed()
    text = "Ông Nguyễn Văn An 3, SĐT 0912345003. Số 3\nAnh An ký tên, ngày 3."
    a, b = text.index("Nguyễn"), text.index("0912345003")
    gold = [{"start": a, "end": a + len("Nguyễn Văn An 3"), "type": "HO_TEN"}, {"start": b, "end": b + 10, "type": "SDT"}]
    doc = {"id": "d1", "folder": "f", "family": "g", "text": text, "gold": gold}
    ban = {ten: [t4._ban_ghi(doc, t4.chay_bien_the(ten, text, {}, gl, om))] for ten in ("Hp", "K04")}
    an = t5.an_danh([doc])
    kq = {ten: t4.phan_tich_bien_the(ban[ten], ten, an) for ten in ban}
    assert kq["K04"]["fp"] and all("-K04-p" in f["id"] for f in kq["K04"]["fp"])
    assert kq["Hp"]["fp"] and all("-Hp-p" in f["id"] for f in kq["Hp"]["fp"])
    assert t5.kiem_khop("K04", kq["K04"], ban["K04"])["ket_luan"] == "KHỚP"
    t5.can_chinh(kq, ["Hp", "K04"])
    ct = t5.chuyen_doi(kq["K04"], kq["Hp"], t5.fp_gop(kq, ["Hp", "K04"]))
    t = ct["tom_tat"]
    assert t["truoc"] == "K04" and t["sau"] == "Hp"
    assert t["tp_truoc"] < t["tp_sau"] and t["dap_an"]["ADD"] >= 1        # tắt Regex làm mất SĐT: bật lại thì thêm TP


def test_metrics_and_differences_follow_the_definition():
    doc = {"id": "d", "folder": "f", "family": "g", "text": "AAAA BBBB 0912345678 CCCC", "gold": [
        {"start": 0, "end": 4, "type": "HO_TEN"}, {"start": 10, "end": 20, "type": "SDT"}]}
    dd = {**doc, "pred": [{"start": 0, "end": 4, "type": "HO_TEN"}, {"start": 10, "end": 20, "type": "SDT"}], "suspects": [1, 2]}
    tat = {**doc, "pred": [{"start": 10, "end": 20, "type": "SDT"}, {"start": 5, "end": 9, "type": "NGAY_SINH"}], "suspects": []}
    cd, ct = t4.chi_so([dd]), t4.chi_so([tat])
    assert (cd["tp"], cd["fp"], cd["fn"]) == (2, 0, 0) and (ct["tp"], ct["fp"], ct["fn"]) == (1, 0, 1)       # loại ngoài 14 mã bị bỏ
    assert cd["lo_hoan_toan"] == 0 and ct["lo_hoan_toan"] == 0.5 and ct["che_thua"] > 0 and cd["che_thua"] == 0
    assert cd["can_duyet_moi_tai_lieu"] == 2 and ct["can_duyet_moi_tai_lieu"] == 0
    d = t4.chenh(cd, ct)
    assert d["tp"] == 1 and d["lo_hoan_toan"] == -0.5 and d["can_duyet_moi_tai_lieu"] == 2 and d["f2"] == cd["f2"] - ct["f2"]


# ------------------------------------------------------------------------- đầu-cuối trên Word giả

@pytest.fixture
def b1_xong(locked):
    settings, run = locked
    return settings, run, _chay_b1(settings, run)


def _settings_b4(tmp_path, nguon_dir, **override):
    return _settings_b(tmp_path, nguon_dir, 4, ma_list=["D", "Hp"], device="cpu", **override)


def _tinh(b1_xong, tmp_path, **override):
    settings, run, nguon_dir = b1_xong
    s = _settings_b4(tmp_path, nguon_dir, **override)
    mh = FakeMoHinh()
    tong, zip_path = t4.tinh(s, mh=mh)
    return s, run, nguon_dir, tong, zip_path, mh


def test_table_4_end_to_end_files_columns_and_cross_checks(b1_xong, tmp_path, capsys):
    s, run, nguon_dir, tong, zip_path, mh = _tinh(b1_xong, tmp_path)
    out = capsys.readouterr().out
    assert "KHỚP" in out and "PHÉP KIỂM KHỚP QUA" in out and "Nhớ đệm mô hình" in out
    out_dir = Path(s["run_dir"])
    n_docs = len(json.loads((run / "inputs.json").read_text(encoding="utf-8")))
    chinh = [m for m in t4.THU_TU_K if m not in t4.KHONG_AP_DUNG]
    for ma in chinh:
        folder = tn.thu_muc_ket_qua(out_dir, 4, ma)
        ten = sorted(p.name for p in folder.iterdir())
        phu = [p for p in t4.THU_TU_PHEP if t4.PHEP_TAT[p][1] == ma]
        esperado = [tn.ten_tep(4, ma, h) for h in ("_ket-qua.csv", "_ket-qua.json", "_manifest.json")]
        if phu:
            esperado.append(tn.ten_tep(4, ma, "_dong-phu.csv"))
        assert ten == sorted(esperado), ma
        kq = json.loads((folder / f"B4-{ma}_ket-qua.json").read_text(encoding="utf-8"))
        assert kq["n_tai_lieu"] == n_docs and kq["phep_tat"] == t4.PHEP_TAT[ma][2] and kq["dinh_nghia"]["khong_cong_don"]
        t = kq["dap_an"]
        assert kq["tp_sau"] - kq["tp_truoc"] == t["ADD"] + t["CORRECT"] - t["REMOVE"] and kq["fp_sau"] - kq["fp_truoc"] == kq["fp_tang"] - kq["fp_giam"]
        assert kq["kiem_khop"]["ban_tat"]["ket_luan"] == "KHỚP" and kq["kiem_khop"]["day_du"]["ket_luan"] == "KHỚP"
        assert [d["ma"] for d in kq["dong_phu"]] == [f"B4-{p}" for p in phu]
        assert not any("doc_id" in json.dumps(d) for d in kq["dong_phu"])
        with (folder / f"B4-{ma}_ket-qua.csv").open(encoding="utf-8-sig", newline="") as f:
            rows = list(csv.reader(f))
        assert rows[0] == t5.COT_B6_CHUYEN and all(len(r) == len(t5.COT_B6_CHUYEN) for r in rows) and re.fullmatch(r"T\d+-e\d{3}", rows[1][2])
        if phu:
            with (folder / f"B4-{ma}_dong-phu.csv").open(encoding="utf-8-sig", newline="") as f:
                rows = list(csv.reader(f))
            assert rows[0] == t4.COT_CSV_PHU and {r[0] for r in rows[1:]} == {f"B4-{p}" for p in phu}
        manifest = json.loads((folder / f"B4-{ma}_manifest.json").read_text(encoding="utf-8"))
        assert manifest["phep_tat"][ma] == t4.PHEP_TAT[ma][2] and manifest["thiet_bi"]["dung_mo_hinh"] is True
        assert manifest["kiem_tra_nguon"]["ket_luan"] == "QUA" and manifest["nho_dem_mo_hinh"]["gliner"]["so_trung_nho_dem"] > 0
    # K03, K09: không tạo thư mục mã
    for ma in t4.KHONG_AP_DUNG:
        assert not tn.thu_muc_ket_qua(out_dir, 4, ma).exists()
    # K02 so với B1-D và H′ đầy đủ so với B1-Hp: khớp băm
    assert tong["khop_bang_1"]["Hp"]["khop"] and tong["khop_bang_1"]["K02"]["khop"]
    b1d = json.loads((tn.thu_muc_ket_qua(run, 1, "D") / "B1-D_ket-qua.json").read_text(encoding="utf-8"))
    b1hp = json.loads((tn.thu_muc_ket_qua(run, 1, "Hp") / "B1-Hp_ket-qua.json").read_text(encoding="utf-8"))
    k02 = json.loads((tn.thu_muc_ket_qua(out_dir, 4, "K02") / "B4-K02_ket-qua.json").read_text(encoding="utf-8"))
    assert (k02["tp_truoc"], k02["fp_truoc"]) == (b1d["tp"], b1d["fp"]) and (k02["tp_sau"], k02["fp_sau"]) == (b1hp["tp"], b1hp["fp"])
    # bảng tổng hợp: đúng thứ tự, dòng phụ ngay sau dòng chính, K03/K09 N/A, mọi dòng đủ cột
    with (tn.thu_muc_tong_hop(out_dir, 4) / f"B4_tong-hop_{RUN_ID}.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    assert rows[0] == t4.COT_TONG_HOP and all(len(r) == len(t4.COT_TONG_HOP) for r in rows)
    esperado = []
    for ma in t4.THU_TU_K:
        esperado += [f"B4-{ma}"] + [f"B4-{p}" for p in t4.THU_TU_PHEP if t4.PHEP_TAT.get(p, (0, None))[1] == ma]
    assert [r[0] for r in rows[1:]] == esperado
    by = {r[0]: r for r in rows[1:]}
    assert set(by["B4-K03"][4:]) == {"N/A"} and set(by["B4-K09"][4:]) == {"N/A"} and by["B4-K01"][-1] == "đã đo"
    assert by["B4-K06b"][2] == "phụ của K06" and by["B4-K02"][-2] == "có"
    tong_json = json.loads((tn.thu_muc_tong_hop(out_dir, 4) / f"B4_tong-hop_{RUN_ID}.json").read_text(encoding="utf-8"))
    assert tong_json["dinh_nghia"]["khong_cong_don"] and [d["ma"] for d in tong_json["dong"]] == esperado
    assert tong_json["moc_h_phay_day_du"]["tp"] == b1hp["tp"]
    # zip: đúng cây, không PRIVATE
    with zipfile.ZipFile(zip_path) as z:
        names = z.namelist()
    bang_dir = "Bảng 4 - Đóng góp thành phần"
    assert not any("PRIVATE" in n for n in names)
    assert f"{bang_dir}/B4_tong-hop_{RUN_ID}.csv" in names and f"{bang_dir}/{tn.duong_dan(4, 'K08')[1]}/ket-qua/B4-K08_dong-phu.csv" in names
    assert not any("K03" in n or "K09" in n for n in names)
    # nhớ đệm: mô hình chạy một lần mỗi tài liệu cho cả 17 bản tắt
    assert mh.gliner().__class__.__name__ == "FakeNer"
    assert tong_json["nho_dem_mo_hinh"]["gliner"]["so_goi_mo_hinh"] <= n_docs * 2 and tong_json["nho_dem_mo_hinh"]["gliner"]["so_trung_nho_dem"] >= n_docs


def test_table_4_public_files_have_no_document_text_or_original_ids_and_private_file_has_text(b1_xong, tmp_path):
    s, run, nguon_dir, tong, zip_path, _ = _tinh(b1_xong, tmp_path)
    out_dir = Path(s["run_dir"])
    docs = json.loads((run / "inputs.json").read_text(encoding="utf-8"))
    bi_mat = _bi_mat(run, nguon_dir) + [d["id"] for d in docs] + [d["folder"] for d in docs] + [d["family"] for d in docs]
    private = tn.thu_muc_tong_hop(out_dir, 4) / f"B4_bang-chung_{RUN_ID}_PRIVATE.csv"
    assert private.is_file() and list(out_dir.rglob("*PRIVATE*")) == [private]
    for path in out_dir.rglob("*"):
        if path.is_file() and path != private and path.suffix in (".json", ".csv"):
            content = path.read_text(encoding="utf-8-sig")
            assert not any(x in content for x in bi_mat), path.name
    with zipfile.ZipFile(zip_path) as z:
        for name in z.namelist():
            assert not any(x in z.read(name).decode("utf-8-sig", errors="replace") for x in bi_mat), name
    text = private.read_text(encoding="utf-8-sig")
    assert docs[0]["id"] in text and "Nguyễn" in text                         # tệp riêng tư là nơi duy nhất có chữ


def test_table_4_runs_again_with_the_same_numbers(b1_xong, tmp_path):
    s, run, nguon_dir, tong, _, _ = _tinh(b1_xong, tmp_path)
    t4.tinh(s, mh=FakeMoHinh())
    again = json.loads((tn.thu_muc_tong_hop(Path(s["run_dir"]), 4) / f"B4_tong-hop_{RUN_ID}.json").read_text(encoding="utf-8"))
    pick = [{k: d[k] for k in ("ma", "chenh_day_du_tru_ban_tat", "dap_an", "tp_truoc", "fp_truoc", "tp_sau", "fp_sau") if k in d} for d in again["dong"]]
    first = [{k: d[k] for k in ("ma", "chenh_day_du_tru_ban_tat", "dap_an", "tp_truoc", "fp_truoc", "tp_sau", "fp_sau") if k in d} for d in tong["dong"]]
    assert pick == first


def test_table_4_stops_before_running_when_the_source_was_tampered(b1_xong, tmp_path):
    settings, run, nguon_dir = b1_xong
    zip_hp = next(Path(nguon_dir).rglob("B1-Hp_du-doan_PRIVATE.zip"))
    with zipfile.ZipFile(zip_hp) as z:
        records = json.loads(z.read("B1-Hp_du-doan.json").decode("utf-8"))
    records[0]["pred_tho"] = records[0]["pred_tho"][:-1] if records[0]["pred_tho"] else [
        {"start": 0, "end": 2, "type": "HO_TEN", "score": .5, "source": "x", "flags": []}]
    with zipfile.ZipFile(zip_hp, "w") as z:
        z.writestr("B1-Hp_du-doan.json", json.dumps(records, ensure_ascii=False))
    s = _settings_b4(tmp_path, nguon_dir)
    mh = FakeMoHinh()
    with pytest.raises(tb.KiemTraLoi, match="không qua phép kiểm"):
        t4.tinh(s, mh=mh)
    assert mh.nap == {"gliner": 0, "openmed": 0, "presidio": 0}                 # chưa nạp mô hình
    assert not Path(s["run_dir"], "thuc_nghiem").exists()


def test_table_4_stops_when_the_engine_lock_does_not_match(b1_xong, tmp_path, monkeypatch):
    settings, run, nguon_dir = b1_xong
    s = _settings_b4(tmp_path, nguon_dir)
    monkeypatch.setattr(tn, "_khoa_engine", lambda: {"trang_thai": "khong_khop", "khac": ["ma_nguon: x"], "tong": "a"})
    with pytest.raises(tb.KiemTraLoi, match="không khớp"):
        t4.tinh(s, mh=FakeMoHinh())
    monkeypatch.setattr(tn, "_khoa_engine", lambda: {"trang_thai": "khop", "khac": [], "tong": "khac-voi-manifest"})
    with pytest.raises(tb.KiemTraLoi, match="khác khóa trong manifest"):
        t4.tinh(s, mh=FakeMoHinh())


def test_table_4_reports_a_difference_from_table_1_without_stopping(b1_xong, tmp_path, capsys):
    """Bảng 1 chạy OpenMed trên GPU: nếu kết quả hôm nay khác (mô hình giả cho kết quả khác) thì ghi chênh, vẫn tính."""
    settings, run, nguon_dir = b1_xong

    class OpenmedKhac(FakeMoHinh):
        def openmed(self):
            om = super().openmed()
            goc = om.predict_words

            def khac(text):
                return [w for i, w in enumerate(goc(text)) if i % 2 == 0]
            om.predict_words = khac
            return om

    s = _settings_b4(tmp_path, nguon_dir)
    tong, _ = t4.tinh(s, mh=OpenmedKhac())
    out = capsys.readouterr().out
    assert "KHÁC (chênh TP" in out
    assert tong["khop_bang_1"]["Hp"]["khop"] is False and {"chenh_tp", "chenh_fp", "chenh_fn"} <= set(tong["khop_bang_1"]["Hp"])
    assert tong["dong"][0]["ma"] == "B4-K01"            # vẫn có đủ bảng


# ------------------------------------------------------------------------- Drive (giả)

def test_drive_upload_puts_private_evidence_only_in_the_table_folder_and_is_repeatable(b1_xong, tmp_path):
    s, run, nguon_dir, tong, zip_path, _ = _tinh(b1_xong, tmp_path)
    service = FakeDrive()
    r = t4.luu_drive(service, "chosen", RUN_ID, s["run_dir"], media_factory=str)
    bang_dir = tn.thu_muc_bang_ten(4)
    chinh = [m for m in t4.THU_TU_K if m not in t4.KHONG_AP_DUNG]
    assert set(r["ma"]) == set(chinh) and r["bo_qua"] == []
    assert r["ma"]["K08"]["path"] == f"ViGuard-thuc-nghiem/{bang_dir}/{tn.duong_dan(4, 'K08')[1]}/{RUN_ID}"
    assert [f["name"] for f in r["ma"]["K08"]["files"]] == [tn.ten_tep(4, "K08", h) for h in ("_ket-qua.json", "_ket-qua.csv", "_manifest.json", "_dong-phu.csv")]
    assert [f["name"] for f in r["ma"]["K01"]["files"]] == [tn.ten_tep(4, "K01", h) for h in ("_ket-qua.json", "_ket-qua.csv", "_manifest.json")]
    assert r["tong_hop"]["path"] == f"ViGuard-thuc-nghiem/{bang_dir}/{RUN_ID}"
    assert [f["name"] for f in r["tong_hop"]["files"]] == t4.tep_tong_hop(RUN_ID) + [tb.ten_zip(4, RUN_ID), t4.ten_bang_chung(RUN_ID)]
    privado = [row["name"] for row in service.rows.values() if "PRIVATE" in row.get("name", "")]
    assert privado == [t4.ten_bang_chung(RUN_ID)]
    n = len(service.rows)
    t4.luu_drive(service, "chosen", RUN_ID, s["run_dir"], media_factory=str)
    assert len(service.rows) == n
    with pytest.raises(PermissionError):
        t4.luu_drive(FakeDrive(writable=False), "chosen", RUN_ID, s["run_dir"], media_factory=str)
    with pytest.raises(FileNotFoundError, match="tổng hợp"):
        t4.luu_drive(FakeDrive(), "chosen", "phien_khac", s["run_dir"], media_factory=str)


def test_download_of_d_and_hp_from_drive_passes_verification(b1_xong, tmp_path):
    settings, run, _ = b1_xong
    service = ReadDrive(cay_drive(run))
    dich = tmp_path / "tai"
    tb.tai_nguon_tu_drive(service, "root", list(t4.MA_NGUON), RUN_ID, dich, fetch=fake_fetch)
    assert sorted(p.parent.name for p in dich.rglob("*") if p.is_file()) == ["D", "D", "Hp", "Hp"]
    s = _settings_b4(tmp_path, dich)
    tong, _ = t4.tinh(s, mh=FakeMoHinh())
    assert tong["khop_bang_1"]["Hp"]["khop"]


# ------------------------------------------------------------------------- notebook

@pytest.fixture
def dest4(tmp_path):
    root = tmp_path / "ViGuard-thuc-nghiem"
    (root / tn.thu_muc_bang_ten(4)).mkdir(parents=True)
    return root


def test_generator_writes_the_gpu_notebook_for_table_4(dest4):
    gen = _generator()
    assert gen.main(["--bang", "4", "--tat-ca", "--dich", str(dest4)]) == 0
    path = dest4 / tn.thu_muc_bang_ten(4) / "B4.ipynb"
    nb = json.loads(path.read_text(encoding="utf-8"))
    code = [c for c in nb["cells"] if c["cell_type"] == "code"]
    ids = [c["id"] for c in nb["cells"]]
    assert len(ids) == len(set(ids)) and nb["cells"][0]["cell_type"] == "markdown"
    for cell in code:
        ast.parse("".join(cell["source"]))
        assert cell["outputs"] == [] and cell["execution_count"] is None
    order = ["tn-config", "tn-source", "tn-env", "tn-gpu", "tn-models", "tn-drive", "tn-kiem", "tn-tinh", "tn-save"]
    pos = [ids.index(i) for i in order]
    assert pos == sorted(pos) and "tn-presidio" not in ids
    intro = "".join(nb["cells"][0]["source"])
    assert "GPU T4" in intro and "không sửa engine" in intro.lower() and "không cộng dồn" in intro.lower()
    assert not any(line.startswith("    ") for line in intro.splitlines())
    for ma, (ten, cha, mo_ta) in t4.PHEP_TAT.items():
        assert mo_ta[:40] in intro, ma
    for ma in t4.KHONG_AP_DUNG:
        assert ma in intro
    text = "\n".join("".join(c["source"]) for c in code)
    assert "BANG = 4" in text and 'MA_LIST = ["D", "Hp"]' in text and 'NGUON_RUN_ID = "thuc_nghiem_2"' in text
    assert "10nAwUDnwoSxJvzAi2xsaewhoAc0QvkIE" in text and "tai_nguon_tu_drive" in text and "thuc_nghiem_b4.py" in text and "luu_drive" in text
    assert "1yxBkoMUZN-Scvbw1qGKNNAAF8q5b_MIT" not in text and "kd(" not in text         # không tải lại thư mục dữ liệu
    from khoa_cau_hinh_lai import trang_thai
    assert repr(trang_thai()["tong"]) in text
    source = next("".join(c["source"]) for c in code if c["id"] == "tn-source")
    sha = source.split('PAYLOAD_SHA256 = "')[1].split('"')[0]
    raw = base64.b64decode(source.split('PAYLOAD_B64 = "')[1].split('"')[0])
    assert hashlib.sha256(raw).hexdigest() == sha
    archive = zipfile.ZipFile(io.BytesIO(raw))
    for needed in ("eval/thuc_nghiem_b4.py", "eval/thuc_nghiem_thay_tam.py", "eval/thuc_nghiem_b2_b7.py", "eval/thuc_nghiem_b5_b6_b8.py",
                   "eval/thuc_nghiem.py", "eval/khoa_cau_hinh_lai.py", "eval/cau_hinh_lai.khoa.json", "scripts/mo_hinh.sha256"):
        assert needed in archive.namelist()
    mine = (ROOT / "eval/thuc_nghiem_b4.py").read_bytes().replace(b"\r\n", b"\n")
    assert json.loads(archive.read("embedded_manifest.json"))["files_sha256"]["eval/thuc_nghiem_b4.py"] == hashlib.sha256(mine).hexdigest()


def test_generator_does_not_overwrite_a_table_4_notebook_with_outputs(dest4):
    gen = _generator()
    gen.main(["--bang", "4", "--tat-ca", "--dich", str(dest4)])
    path = dest4 / tn.thu_muc_bang_ten(4) / "B4.ipynb"
    nb = json.loads(path.read_text(encoding="utf-8"))
    next(c for c in nb["cells"] if c["cell_type"] == "code")["outputs"] = [{"output_type": "stream", "name": "stdout", "text": ["x"]}]
    path.write_text(json.dumps(nb), encoding="utf-8")
    with pytest.raises(SystemExit, match="ghi-de"):
        gen.main(["--bang", "4", "--tat-ca", "--dich", str(dest4)])
    with pytest.raises(SystemExit, match="Bảng 1 đến 8"):
        gen.main(["--bang", "9", "--tat-ca", "--dich", str(dest4)])
    with pytest.raises(SystemExit, match="Từ chối"):
        gen.main(["--bang", "4", "--ma", "K01", "--dich", str(dest4)])


def test_the_module_imports_with_the_standard_library_only():
    """Kernel Colab (không venv) import mô-đun này để tải nguồn/lưu Drive: engine và thư viện nặng chỉ nạp khi chạy."""
    chan = ("import sys\nfor name in ('numpy','torch','gliner','presidio_analyzer','spacy','lxml','google_re2','re2','transformers',"
            "'pymupdf','viguard_engine'):\n    sys.modules[name] = None\nsys.path.insert(0, %r)\nimport thuc_nghiem_b4 as t4\n"
            "assert t4.PHEP_TAT['K01'] and t4.THU_TU_K[0] == 'K01'\nprint('OK')\n" % str(ROOT / "eval"))
    result = subprocess.run([sys.executable, "-I", "-X", "utf8", "-c", chan], capture_output=True, text=True, encoding="utf-8")
    assert result.returncode == 0 and "OK" in result.stdout, result.stderr[-500:]


def test_existing_notebooks_payloads_are_not_changed_by_adding_tables_3_and_4():
    gen = _generator()
    b1 = zipfile.ZipFile(io.BytesIO(gen.source_payload())).namelist()
    b4 = zipfile.ZipFile(io.BytesIO(gen.source_payload(extra=gen.EXTRA_B4))).namelist()
    assert {"eval/thuc_nghiem_b4.py", "eval/thuc_nghiem_thay_tam.py"}.isdisjoint(b1)
    assert set(b4) - set(b1) == {"eval/" + n for n in gen.EXTRA_B4}
