"""Test khung thực nghiệm benchmark (eval/thuc_nghiem.py) và trình dựng notebook; chỉ dữ liệu giả, mô hình giả, không Drive."""
from __future__ import annotations

import ast
import base64
import csv
import hashlib
import importlib.util
import io
import json
import re
import unicodedata
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip("lxml")

import kiem_dinh_b as kd
import thuc_nghiem as tn
from test_benchmark_drive import FakeDrive
from test_comment_sang_nhan import docx, para, run_
from test_kiem_dinh_b import EMPTY, SOURCES, person_labeled, settings_for
from viguard_engine import Entity, EntitySource, detect, detect_hybrid, gliner_candidates, openmed_candidates
from viguard_engine.second_detector import WordPred, accept_suspects

ROOT = Path(__file__).resolve().parents[1]
CAY_THAT = ROOT.parent / "ViGuard-thuc-nghiem"


def _generator():
    spec = importlib.util.spec_from_file_location("tao_nb_thuc_nghiem", ROOT / "scripts/tao_notebook_thuc_nghiem.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# ------------------------------------------------------------------------- mô hình giả

class FakeNer:
    """GLiNER giả (giao diện GlinerModel.predict): "Ông <tên>," là họ tên điểm 0,8; "Anh <tên> ký" điểm 0,35 (dưới ngưỡng)."""

    name = "fake-gliner"

    def predict(self, texts, prompts, threshold):
        out = []
        for t in texts:
            preds = []
            if "person name" in prompts:
                for pattern, score in ((r"Ông ([^,\n]+),", 0.80), (r"Anh (\w+) ký", 0.35)):
                    if score >= threshold:
                        preds += [{"start": m.start(1), "end": m.end(1), "label": "person name", "score": score}
                                  for m in re.finditer(pattern, t)]
            out.append(preds)
        return out


class FakeWords:
    """OpenMed giả (giao diện WordModel): từ chữ viết hoa đầu là tên (có nhiễu "Ông", "Anh"); dãy ≥ 9 chữ số là DINH_DANH (ngoài bộ nhãn)."""

    name = "fake-openmed"
    inside_types = frozenset({"FIRSTNAME"})

    def predict_words(self, text):
        out = []
        for m in re.finditer(r"\S+", text):
            w = m.group()
            if w.isalpha() and w[0].isupper() and w not in ("SĐT", "Số"):
                probs = {"B-FIRSTNAME": 0.9, "O": 0.1}
            elif w.rstrip(".").isdigit() and len(w.rstrip(".")) >= 9:
                probs = {"B-SSN": 0.9, "O": 0.1}
            else:
                probs = {"O": 1.0}
            out.append(WordPred(m.start(), m.end(), probs))
        return out


class FakeAnalyzer:
    """Presidio giả: trả kết quả theo mẫu, có khoảng chồng lấn và loại không ánh xạ."""

    def __init__(self, rules):
        self.rules = rules

    def analyze(self, text, language, score_threshold=None):
        out = []
        for pattern, kind, score in self.rules:
            for m in re.finditer(pattern, text):
                if score_threshold is None or score >= score_threshold:
                    out.append(SimpleNamespace(start=m.start(1), end=m.end(1), entity_type=kind, score=score))
        return out


def fake_presidio():
    vn = FakeAnalyzer([(r"SĐT (\d+)", "SDT", 0.9), (r"SĐT (\d{4})", "CCCD", 0.5),          # chồng lấn: điểm cao thắng
                       (r"Ông ([^,\n]+),", "PERSON", 0.85), (r"Số (\d+)", "CMND", 0.2)])     # dưới ngưỡng 0,4: bị bỏ
    mac_dinh = FakeAnalyzer([(r"SĐT (\d+)", "PHONE_NUMBER", 0.75), (r"ngày (\d+)", "DATE_TIME", 0.85),
                             (r"Ông ([^,\n]+),", "PERSON", 0.85)])
    return vn, mac_dinh


class FakeMoHinh:
    """Thay MoHinh: đếm số lần nạp để kiểm "nạp lười, một lần"."""

    device = "cpu"

    def __init__(self, presidio_ok=True):
        self.nap = {"gliner": 0, "openmed": 0, "presidio": 0}
        self._gl = self._om = self._pr = None
        self.presidio_ok = presidio_ok

    def gliner(self):
        if self._gl is None:
            self.nap["gliner"] += 1
            self._gl = FakeNer()
        return self._gl

    def openmed(self):
        if self._om is None:
            self.nap["openmed"] += 1
            self._om = FakeWords()
        return self._om

    def presidio(self):
        if not self.presidio_ok:
            raise ImportError("presidio chưa cài")
        if self._pr is None:
            self.nap["presidio"] += 1
            self._pr = fake_presidio()
        return self._pr

    def chuan_bi(self, ma):
        for name in tn.CAN_TAI_NGUYEN.get(ma, ()):
            getattr(self, name)()

    def dong_bo(self, ma):
        pass

    def thiet_bi(self, ma):
        return {"chay_tren": "suy_ra_tu_A_B" if ma == "G" else "cpu", "gpu": None}

    def thong_tin_cho(self, ma):
        return {name: {"gia": True} for name in tn.CAN_TAI_NGUYEN.get(ma, ())}


T1 = "Ông Nguyễn Văn An 3, SĐT 0912345003. Số 3\nAnh An ký tên, ngày 3."


# ------------------------------------------------------------------------- tên thư mục

def test_folder_names_are_nfc_and_follow_the_convention():
    for n, (name, codes) in tn.BANG.items():
        assert tn.thu_muc_bang()[n - 1] == f"Bảng {n} - {name}" == tn.thu_muc_bang_ten(n)
        for code, desc in codes:
            bang_dir, ma_dir = tn.duong_dan(n, code)
            assert unicodedata.is_normalized("NFC", bang_dir) and unicodedata.is_normalized("NFC", ma_dir)
            assert re.fullmatch(r"B%d-%s - .+" % (n, re.escape(code)), ma_dir)
            assert ma_dir == f"B{n}-{code} - {desc}"
    assert tn.duong_dan(1, "R") == ("Bảng 1 - Chất lượng nhận diện", "B1-R - Chỉ dùng luật")
    assert tn.ten_tep(1, "R", ".ipynb") == "B1-R.ipynb"
    assert tn.ten_tep(1, "R", "_ket-qua.json") == "B1-R_ket-qua.json"
    assert tn.ten_tep(6, "A-D", "_manifest.json") == "B6-A-D_manifest.json"
    with pytest.raises(KeyError):
        tn.duong_dan(1, "Z")
    with pytest.raises(KeyError):
        tn.duong_dan(9, "R")


@pytest.mark.skipif(not CAY_THAT.is_dir(), reason="Cây thư mục thực nghiệm (ngoài repo) không có trên máy này")
def test_bang_matches_the_real_directory_tree_character_by_character():
    # Chỉ so thư mục bảng; thư mục phụ ở gốc (ví dụ danh-gia/ chứa hình của bản đánh giá) bỏ qua.
    real = {p.name for p in CAY_THAT.iterdir() if p.is_dir() and p.name.startswith("Bảng ")}
    assert real == set(tn.thu_muc_bang())
    for n in tn.BANG:
        bang_dir = tn.thu_muc_bang()[n - 1]
        # Chỉ so thư mục mã ("B<n>-<mã> - <mô tả>"); thư mục khác trưởng nhóm tự đặt (ví dụ B1-KetQua chứa zip đã giải nén) bỏ qua.
        ma_dir = re.compile(rf"^B{n}-[^ ]+ - .+$")
        sub = {p.name for p in (CAY_THAT / bang_dir).iterdir() if p.is_dir() and ma_dir.match(p.name)}
        assert sub == {tn.duong_dan(n, code)[1] for code, _ in tn.BANG[n][1]}
        for name in sub:
            assert (CAY_THAT / bang_dir / name / "ket-qua").is_dir()


def test_runners_for_table_1_and_f_i_wait_for_decision():
    for ma in tn.MA_BANG1:
        assert callable(tn.lay_runner(ma))
    assert tn.lay_runner("R") is tn.chay_R and tn.lay_runner("G") is tn.chay_G
    for ma in ("F", "I"):
        with pytest.raises(tn.ChuaTrienKhai, match="chưa triển khai: chờ trưởng nhóm chốt"):
            tn.lay_runner(ma)
    assert tn.MA_BANG1 == ("R", "A", "B", "C", "D", "E", "G", "Hp")
    assert tn.THU_TU_BANG1 == ("R", "A", "B", "C", "D", "E", "F", "G", "Hp", "I")
    assert set(tn.DINH_NGHIA) == set(tn.THU_TU_BANG1)
    assert tn.doc_ma_list("all") == list(tn.MA_BANG1) and tn.doc_ma_list("R, Hp") == ["R", "Hp"]


# ------------------------------------------------------------------------- runner trên văn bản giả

def test_runner_r_is_detect_without_model():
    text = "Liên hệ số điện thoại 0912345678 hoặc email an@example.com để biết thêm."
    got = tn.chay_R(text, {})
    assert [(e.start, e.end, e.type) for e in got] == [(e.start, e.end, e.type) for e in detect(text, {}, None)]
    assert {"SDT", "EMAIL"} <= {e.type for e in got}


def test_bo_chong_lan_longer_then_higher_score_then_earlier():
    s = lambda a, b, t, sc: {"start": a, "end": b, "type": t, "score": sc}  # noqa: E731
    spans = [s(0, 5, "HO_TEN", 0.9), s(0, 8, "TO_CHUC", 0.3),       # dài hơn thắng dù điểm thấp
             s(10, 14, "HO_TEN", 0.4), s(12, 16, "DIA_CHI", 0.7),   # cùng dài: điểm cao thắng
             s(20, 24, "SDT", 0.5), s(22, 26, "EMAIL", 0.5),        # cùng dài, cùng điểm: vị trí trước thắng
             s(30, 33, "HO_TEN", 0.5), s(33, 36, "HO_TEN", 0.5)]    # chạm mép không phải chồng lấn
    got = [(x["start"], x["end"], x["type"]) for x in tn.bo_chong_lan(spans)]
    assert got == [(0, 8, "TO_CHUC"), (12, 16, "DIA_CHI"), (20, 24, "SDT"), (30, 33, "HO_TEN"), (33, 36, "HO_TEN")]
    assert tn.bo_chong_lan([]) == []


def test_runner_a_is_openmed_source_without_rules():
    mh = FakeMoHinh()
    got = tn.chay_A(T1, {}, mh)
    direct = openmed_candidates(T1, FakeWords(), min_score=0.5)
    assert [(p["start"], p["end"], p["type"]) for p in got] == [(e.start, e.end, e.type) for e in direct]
    assert all(p["source"] == "openmed" for p in got)
    assert "DINH_DANH" in {p["type"] for p in got}          # ngoài bộ nhãn vẫn được lưu thô
    assert "SDT" not in {p["type"] for p in got}            # không có luật
    assert mh.nap["openmed"] == 1 and mh.nap["gliner"] == 0


def test_runner_b_keeps_only_candidates_above_label_threshold():
    got = tn.chay_B(T1, {}, FakeMoHinh())
    all_cand = gliner_candidates(T1, FakeNer(), floor=0.30)
    assert any(e.flags for e in all_cand)                     # "An" dưới ngưỡng có trong ứng viên
    assert [(p["start"], p["end"], p["type"], p["flags"]) for p in got] == \
        [(e.start, e.end, e.type, []) for e in all_cand if not e.flags]
    assert [T1[p["start"]:p["end"]] for p in got] == ["Nguyễn Văn An 3"]


def test_runners_d_e_hp_match_the_engine_calls():
    mh = FakeMoHinh()
    d = tn._ket_qua_tai_lieu("D", T1, {}, mh)
    want = detect_hybrid(T1, {}, None, FakeWords(), candidate_floor=0.30, second_min_score=0.5)
    assert [(p["start"], p["end"], p["type"]) for p in d["pred"]] == [(e.start, e.end, e.type) for e in want.entities]
    assert [(s["start"], s["end"], s["type"]) for s in d["suspects"]] == [(s.start, s.end, s.type) for s in want.suspects]
    e = tn._ket_qua_tai_lieu("E", T1, {}, mh)
    assert [(p["start"], p["end"], p["type"]) for p in e["pred"]] == [(x.start, x.end, x.type) for x in detect(T1, {}, FakeNer())]
    h = tn._ket_qua_tai_lieu("Hp", T1, {}, mh)
    want = detect_hybrid(T1, {}, FakeNer(), FakeWords(), candidate_floor=0.30, second_min_score=0.5)
    assert [(p["start"], p["end"], p["type"], tuple(p["flags"])) for p in h["pred"]] == \
        [(x.start, x.end, x.type, x.flags) for x in want.entities]
    assert all({"reason", "covered", "source"} <= set(s) for s in h["suspects"])
    assert mh.nap == {"gliner": 1, "openmed": 1, "presidio": 0}   # mỗi mô hình nạp một lần


def test_runner_c_maps_resolves_and_keeps_unmapped_types_raw():
    out = tn._ket_qua_tai_lieu("C", T1, {}, FakeMoHinh())
    pred = {(T1[p["start"]:p["end"]], p["type"]) for p in out["pred"]}
    assert pred == {("0912345003", "SDT"), ("Nguyễn Văn An 3", "HO_TEN")}   # CCCD chồng lấn điểm thấp bị bỏ; CMND dưới ngưỡng
    md = {(T1[p["start"]:p["end"]], p["type"]) for p in out["pred_mac_dinh"]}
    assert md == {("0912345003", "SDT"), ("Nguyễn Văn An 3", "HO_TEN"), ("3", "DATE_TIME")}   # loại không ánh xạ giữ thô
    assert out["elapsed_s"] >= 0 and out["elapsed_mac_dinh_s"] >= 0


@pytest.mark.skipif(importlib.util.find_spec("presidio_analyzer") is None, reason="Chưa cài presidio-analyzer")
def test_presidio_c_engine_has_no_model_recognizers():
    pytest.importorskip("spacy")
    if importlib.util.find_spec("en_core_web_lg") is None:
        pytest.skip("Chưa cài en_core_web_lg")
    engine = tn.tao_presidio_C()
    names = {r.name for r in engine.registry.recognizers}
    assert not any("Gliner" in n for n in names) and "SpacyRecognizer" in names
    found = engine.analyze(text="Ông Nguyễn Văn An, số điện thoại 0912345678, email an@vidu.vn.", language="vi",
                           score_threshold=tn.NGUONG_PRESIDIO)
    assert {"SDT", "EMAIL_ADDRESS"} <= {r.entity_type for r in found}


# ------------------------------------------------------------------------- lớp bọc GPU

class FakeTensor:
    def __init__(self, values, device="cpu", dtype="float32"):
        self.values, self.device, self.dtype = list(values), device, dtype

    def to(self, device):
        return FakeTensor(self.values, device, self.dtype)

    def detach(self):
        return self

    def float(self):
        return FakeTensor([float(v) for v in self.values], self.device, "float32")

    def cpu(self):
        return FakeTensor(self.values, "cpu", self.dtype)


class FakeTokenModel:
    config = SimpleNamespace(id2label={0: "O"})

    def __init__(self):
        self.device = "cpu"

    def to(self, device):
        self.device = device
        return self

    def __call__(self, input_ids, attention_mask):
        assert input_ids.device == self.device and attention_mask.device == self.device
        return SimpleNamespace(logits=FakeTensor([v * 2 for v in input_ids.values], self.device, "float16"))


def test_device_wrapper_moves_inputs_and_returns_cpu_float32_logits():
    plain = FakeTokenModel()
    ref = plain(input_ids=FakeTensor([1, 2, 3]), attention_mask=FakeTensor([1, 1, 1])).logits
    on_cpu = tn.BocThietBi(FakeTokenModel(), "cpu")
    got = on_cpu(input_ids=FakeTensor([1, 2, 3]), attention_mask=FakeTensor([1, 1, 1])).logits
    assert got.values == [float(v) for v in ref.values] and got.device == "cpu" and got.dtype == "float32"
    on_gpu = tn.BocThietBi(FakeTokenModel(), "cuda")    # thiết bị giả: mô hình và đầu vào phải cùng thiết bị
    out = on_gpu(input_ids=FakeTensor([1, 2, 3]), attention_mask=FakeTensor([1, 1, 1])).logits
    assert out.values == got.values and out.device == "cpu" and out.dtype == "float32"
    assert on_gpu.config is FakeTokenModel.config      # thuộc tính khác đi thẳng tới mô hình gốc


def test_device_wrapper_gives_identical_openmed_words_on_cpu():
    torch = pytest.importorskip("torch")
    import threading

    from viguard_engine import TokenClassifierModel

    class Tok:
        is_fast = True
        cls_token_id, sep_token_id, pad_token_id = 1, 2, 0

        def __call__(self, text, return_offsets_mapping, add_special_tokens):
            spans = [(m.start(), m.end()) for m in re.finditer(r"\S+", text)]
            return {"input_ids": [3 + (sum(map(ord, text[a:b])) % 40) for a, b in spans], "offset_mapping": spans}

    class Net(torch.nn.Module):
        def __init__(self):
            super().__init__()
            torch.manual_seed(7)
            self.emb = torch.nn.Embedding(64, 3)
            self.config = SimpleNamespace(id2label={0: "O", 1: "B-FIRSTNAME", 2: "I-FIRSTNAME"})

        def forward(self, input_ids, attention_mask):
            return SimpleNamespace(logits=self.emb(input_ids) * attention_mask.unsqueeze(-1))

    def make(wrap):
        m = object.__new__(TokenClassifierModel)
        m._torch, m.name, m.batch_size, m.window, m.overlap, m.word_mode = torch, "gia", 2, 4, 1, "first"
        m._tok, m._model = Tok(), Net().eval()
        m._id2label, m.inside_types, m._lock = {0: "O", 1: "B-FIRSTNAME", 2: "I-FIRSTNAME"}, frozenset({"FIRSTNAME"}), threading.Lock()
        if wrap:
            m._model = tn.BocThietBi(m._model, "cpu")
        return m

    text = "Ông Nguyễn Văn An gọi 0912345678 cho bà Trần Thị Bình tại Hà Nội hôm nay."
    assert make(True).predict_words(text) == make(False).predict_words(text)


def test_mo_hinh_loads_each_resource_once(monkeypatch, tmp_path):
    import benchmark_session
    import notebook_worker
    import viguard_engine

    calls = {"ready": 0, "gliner": 0, "openmed": 0}
    monkeypatch.setattr(notebook_worker, "require_ready", lambda s: calls.__setitem__("ready", calls["ready"] + 1))
    monkeypatch.setattr(notebook_worker, "offline", lambda s: None)

    def open_model(path, device, seed):
        calls["gliner"] += 1
        return FakeNer(), {"name": Path(path).name}

    class FakeTCM(FakeWords):
        word_mode, window, overlap = "first", 510, 64

        def __init__(self, path):
            calls["openmed"] += 1
            self.name = Path(path).name

    monkeypatch.setattr(benchmark_session, "open_model", open_model)
    monkeypatch.setattr(viguard_engine, "TokenClassifierModel", FakeTCM)
    mh = tn.MoHinh({"device": "cpu", "model_root": str(tmp_path), "seed": 1})
    for ma in ("A", "B", "D", "E", "Hp", "R", "G"):
        mh.chuan_bi(ma)
    assert calls == {"ready": 1, "gliner": 1, "openmed": 1}
    assert mh.thiet_bi("R") == {"chay_tren": "cpu", "gpu": None} and mh.thiet_bi("G")["chay_tren"] == "suy_ra_tu_A_B"
    assert set(mh.thong_tin_cho("Hp")) == {"gliner", "openmed"}


# ------------------------------------------------------------------------- Bảng 1 (hàm thuần)

def rec(i, folder, hit, extra=0):
    gold = [{"start": 0, "end": 3, "type": "HO_TEN"}, {"start": 4, "end": 7, "type": "SDT"}]
    pred = [dict(g) for g in gold[:hit]] + [{"start": 8, "end": 9, "type": "EMAIL"}] * extra
    return {"id": f"{folder}-{i:02d}", "folder": folder, "text": "abc def ghi", "gold": gold, "pred": pred,
            "elapsed_s": .1, "n_words": 3}


def test_bang1_matches_hand_computation():
    records = [rec(0, "a", 2, extra=1), rec(1, "a", 1), rec(2, "b", 0), rec(3, "b", 2)]
    out = tn.tinh_bang1(records, 200, 1)
    assert (out["tp"], out["fp"], out["fn"]) == (5, 1, 3)
    assert out["precision"] == pytest.approx(5 / 6) and out["recall"] == pytest.approx(5 / 8)
    assert out["f1"] == pytest.approx(10 / 14) and out["f2"] == pytest.approx(25 / 38)
    assert out["n_tai_lieu"] == 4 and out["n_ho_mau"] == 4 and out["n_dap_an"] == 8
    for key in ("precision", "recall", "f1", "f2"):
        ci = out["ktc95"][key]
        assert ci["thap"] <= out[key] + 1e-9 and out[key] - 1e-9 <= ci["cao"] and ci["so_luot_hop_le"] > 0
    row = tn.dong_csv(1, "R", out)
    assert row[:5] == ["B1-R", "Chỉ dùng luật", 5, 1, 3] and len(row) == len(tn.COT_CSV)
    assert row[5] == f"{5 / 6:.6f}"


def test_zero_denominators_are_null_and_csv_says_not_applicable():
    none = [rec(i, "a" if i < 2 else "b", 0) for i in range(4)]
    out = tn.tinh_bang1([{**r, "gold": [], "pred": []} for r in none], 200, 1)
    assert (out["tp"], out["fp"], out["fn"]) == (0, 0, 0)
    assert out["precision"] is None and out["recall"] is None and out["f1"] is None and out["f2"] is None
    assert out["ktc95"]["f2"]["thap"] is None and out["ktc95"]["f2"]["so_luot_hop_le"] == 0
    assert set(tn.dong_csv(1, "R", out)[5:]) == {"N/A"}
    # không dự đoán gì nhưng có đáp án: Precision quy ước 0,0, Recall 0
    miss = tn.tinh_bang1(none, 200, 1)
    assert miss["precision"] == 0.0 and miss["recall"] == 0.0 and miss["fn"] == 8 and miss["f2"] == 0.0


def test_out_of_label_types_are_dropped_at_scoring_not_counted_as_fp():
    records = [rec(i, "a" if i < 2 else "b", 2) for i in range(4)]
    for r in records:
        r["pred"] = r["pred"] + [{"start": 8, "end": 11, "type": "NGAY_SINH"}, {"start": 8, "end": 9, "type": "DATE_TIME"}]
    entry = {"bootstrap": 200, "seed": 1}
    out, bo = tn._cham_mot(records, "pred", set(tn.nhan_danh_gia()), entry)
    assert out["fp"] == 0 and out["tp"] == 8 and out["precision"] == 1.0
    assert bo == {"NGAY_SINH": 4, "DATE_TIME": 4}
    assert set(tn.nhan_danh_gia()) == {"HO_TEN", "TO_CHUC", "DIA_CHI", "EMAIL", "SDT", "CCCD", "CMND", "MST", "STK", "SO_THE",
                                       "HO_CHIEU", "BHXH", "BHYT", "MA_DU_AN"}


def test_review_modes_b_contains_a_and_c_lies_between():
    import do_lai
    from metrics import Span

    text = "Ông Nguyễn Văn An gọi số 0912345678 tại Hà Nội và ông Lê Bình."
    g = lambda piece, t: {"start": text.index(piece), "end": text.index(piece) + len(piece), "type": t}  # noqa: E731
    gold = [g("Nguyễn Văn An", "HO_TEN"), g("0912345678", "SDT"), g("Lê Bình", "HO_TEN")]
    pred = [{**g("0912345678", "SDT"), "score": 1.0, "source": "regex", "flags": []}]
    sus = [{**g("Lê Bình", "HO_TEN"), "score": 0.6, "source": "openmed", "reason": "sot", "covered": 0.0},   # chạm đáp án
           {**g("Hà Nội", "DIA_CHI"), "score": 0.6, "source": "openmed", "reason": "sot", "covered": 0.0}]   # không chạm
    a, b = pred, tn.chap_nhan(pred, sus)
    hits = tn.cham_dap_an(text, gold, sus)
    c = tn.chap_nhan(pred, hits)
    chars = lambda xs: {i for x in xs for i in range(x["start"], x["end"])}  # noqa: E731
    assert chars(a) <= chars(c) <= chars(b) and chars(a) < chars(b)
    assert [s["start"] for s in hits] == [text.index("Lê Bình")]
    # cùng định nghĩa với engine (accept_suspects) và với do_lai.hits_of
    ents = [Entity(p["start"], p["end"], p["type"], text[p["start"]:p["end"]], 1.0, EntitySource.REGEX) for p in pred]
    sus_obj = [SimpleNamespace(start=s["start"], end=s["end"], type=s["type"], text=text[s["start"]:s["end"]], score=s["score"])
               for s in sus]
    assert [(x["start"], x["end"], x["type"]) for x in b] == [(e.start, e.end, e.type) for e in accept_suspects(ents, sus_obj)]
    gold_spans = [Span(x["start"], x["end"], x["type"]) for x in gold]
    assert [(s.start, s.end) for s in do_lai.hits_of(text, gold_spans, sus_obj)] == [(s["start"], s["end"]) for s in hits]
    # chấp nhận thay thực thể bị chỗ cần duyệt phủ lên (như accept_suspects)
    over = [{**g("0912345678", "SDT"), "start": text.index("0912345678") - 4, "score": .5, "source": "openmed",
             "reason": "che_mot_phan", "covered": .7}]
    assert [(x["start"], x["end"]) for x in tn.chap_nhan(pred, over)] == [(over[0]["start"], over[0]["end"])]


# ------------------------------------------------------------------------- đầu-cuối trên dữ liệu giả

@pytest.fixture
def locked(tmp_path):
    raw, labeled = tmp_path / "raw", tmp_path / "labeled"
    labeled.mkdir()
    n = 0
    for source, count in SOURCES.items():
        (raw / source).mkdir(parents=True)
        for k in range(count):
            (labeled / f"{source}-tl{k:02d}.docx").write_bytes(person_labeled(n))
            (raw / source / f"tl{k:02d}.docx").write_bytes(person_labeled(n))
            n += 1
    (raw / "thong-tin-hoa-don" / "trong.docx").write_bytes(docx(para(run_(EMPTY))))
    settings = settings_for(tmp_path, plan="A", dev_sources=[], gold_reviewed=True, labeled_dir=str(raw),
                            run_id=tn.RUN_ID_CHUNG, bang=1, ma_list=list(tn.MA_BANG1))
    kd.corpus(settings)
    kd.build_gold(settings)
    kd.lock(settings)
    return settings, tmp_path / "run"


def _du_doan_files(run, ma="R"):
    return sorted(p for p in tn.thu_muc_du_doan(run, 1, ma).glob("*.json") if not p.name.startswith("_"))


def _n_docs(run):
    return len(json.loads((run / "inputs.json").read_text(encoding="utf-8")))


def _settings_file(settings):
    path = Path(settings["work"]) / "s.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(settings), encoding="utf-8")
    return str(path)


def test_predictions_are_stored_by_code_not_by_table(locked):
    settings, run = locked
    tn.du_doan(settings, "R")
    assert tn.thu_muc_du_doan(run, 1, "R") == run / "thuc_nghiem" / "du-doan" / "R"
    assert tn.thu_muc_du_doan(run, 2, "R") == tn.thu_muc_du_doan(run, 1, "R")   # Bảng 2, 7 dùng lại
    assert len(_du_doan_files(run)) == _n_docs(run)


def test_predict_once_resume_and_block(locked, capsys):
    settings, run = locked
    n_docs = _n_docs(run)
    tn.du_doan(settings, "R")
    files = _du_doan_files(run)
    assert len(files) == n_docs
    first = json.loads(files[0].read_text(encoding="utf-8"))
    assert first["lock_sha256"] == kd.file_sha256(run / "lock.json") and first["elapsed_s"] >= 0
    assert first["ma"] == "R" and first["thiet_bi"]["chay_tren"] == "cpu"
    assert all({"start", "end", "type", "score", "source", "flags"} <= set(p) for p in first["pred"])
    assert any(json.loads(f.read_text(encoding="utf-8"))["pred"] for f in files)  # SĐT trong tài liệu giả được bắt
    with pytest.raises(FileExistsError, match="không chạy lại"):
        tn.du_doan(settings, "R")
    before = {f.name: f.stat().st_mtime_ns for f in files}
    files[1].unlink()
    capsys.readouterr()
    tn.du_doan(settings, "R")
    out = capsys.readouterr().out
    assert f"chạy 1/{n_docs}" in out
    after = {f.name: f.stat().st_mtime_ns for f in _du_doan_files(run)}
    assert len(after) == n_docs and all(after[k] == v for k, v in before.items() if k != files[1].name)


def test_prediction_from_another_lock_is_rejected(locked):
    settings, run = locked
    tn.du_doan(settings, "R")
    f = _du_doan_files(run)[0]
    value = json.loads(f.read_text(encoding="utf-8"))
    value["lock_sha256"] = "0" * 64
    f.write_text(json.dumps(value), encoding="utf-8")
    with pytest.raises(ValueError, match="lần khóa khác"):
        tn.du_doan(settings, "R")
    with pytest.raises(ValueError, match="lần khóa khác"):
        tn.bang1(settings, "R")
    with pytest.raises(ValueError, match="lần khóa khác"):   # nhiều mã: khóa sai thì dừng trước khi chạy gì
        tn.du_doan_nhieu(settings, ["A", "R"], mh=FakeMoHinh())
    assert not tn.thu_muc_du_doan(run, 1, "A").exists()


def test_pending_codes_do_nothing(locked, capsys):
    settings, run = locked
    for ma in ("F", "I"):
        with pytest.raises(tn.ChuaTrienKhai):
            tn.du_doan(settings, ma)
        with pytest.raises(tn.ChuaTrienKhai):
            tn.bang1(settings, ma)
    assert not (run / tn.THU_MUC_PHIEN).exists()
    path = _settings_file(settings)
    assert tn.main(["du-doan", "--settings", path, "--ma", "F"]) == 1
    assert not (run / tn.THU_MUC_PHIEN).exists()
    capsys.readouterr()
    tn.du_doan_nhieu(settings, ["F", "R", "I"], mh=FakeMoHinh())
    assert tn.THONG_BAO_CHO_CHOT in capsys.readouterr().out
    assert not tn.thu_muc_du_doan(run, 1, "F").exists() and not tn.thu_muc_du_doan(run, 1, "I").exists()


def test_bang1_needs_complete_predictions(locked):
    settings, run = locked
    with pytest.raises(ValueError, match="Chưa đủ dự đoán"):
        tn.bang1(settings, "R")


def test_multi_codes_skip_complete_resume_partial_and_load_lazily(locked, capsys):
    settings, run = locked
    n_docs = _n_docs(run)
    mh = FakeMoHinh()
    tn.du_doan_nhieu(settings, ["R", "B"], mh=mh)
    assert mh.nap == {"gliner": 1, "openmed": 0, "presidio": 0}     # chỉ nạp cái mã cần
    _du_doan_files(run, "B")[0].unlink()
    capsys.readouterr()
    tn.du_doan_nhieu(settings, ["B", "R", "A"], mh=mh)   # thứ tự chạy luôn R → A → B
    out = capsys.readouterr().out
    assert f"R: đã có đủ {n_docs} tài liệu, bỏ qua." in out
    assert f"B: {n_docs - 1} tài liệu đã có, chạy 1/{n_docs}." in out
    assert out.index("R: đã có") < out.index("A: 0 tài liệu") < out.index("B: ")
    assert mh.nap == {"gliner": 1, "openmed": 1, "presidio": 0}
    assert all(len(_du_doan_files(run, m)) == n_docs for m in ("R", "A", "B"))
    nap = json.loads((tn.thu_muc_du_doan(run, 1, "B") / "_nap.json").read_text(encoding="utf-8"))
    assert [x["so_tai_lieu_chay"] for x in nap] == [n_docs, 1]


def test_one_failing_code_does_not_block_the_others(locked, capsys):
    settings, run = locked
    with pytest.raises(RuntimeError, match=r"C \(ImportError\)"):
        tn.du_doan_nhieu(settings, ["C", "R", "E"], mh=FakeMoHinh(presidio_ok=False))
    assert "LỖI mã C: ImportError" in capsys.readouterr().out
    n_docs = _n_docs(run)
    assert len(_du_doan_files(run, "R")) == n_docs and len(_du_doan_files(run, "E")) == n_docs
    assert not _du_doan_files(run, "C")


def test_g_is_union_of_saved_a_and_b_and_needs_both(locked):
    settings, run = locked
    mh = FakeMoHinh()
    with pytest.raises(RuntimeError, match=r"G \(ValueError\)"):
        tn.du_doan_nhieu(settings, ["G"], mh=mh)
    assert not _du_doan_files(run, "G")
    tn.du_doan_nhieu(settings, ["A"], mh=mh)
    with pytest.raises(RuntimeError, match="G"):
        tn.du_doan_nhieu(settings, ["G"], mh=mh)
    tn.du_doan_nhieu(settings, ["B", "G"], mh=mh)
    assert mh.nap == {"gliner": 1, "openmed": 1, "presidio": 0}     # G không nạp lại mô hình
    for f in _du_doan_files(run, "G"):
        g = json.loads(f.read_text(encoding="utf-8"))
        a = json.loads((tn.thu_muc_du_doan(run, 1, "A") / f.name).read_text(encoding="utf-8"))
        b = json.loads((tn.thu_muc_du_doan(run, 1, "B") / f.name).read_text(encoding="utf-8"))
        assert g["pred"] == tn.bo_chong_lan(a["pred"] + b["pred"])
        assert g["thiet_bi"]["chay_tren"] == "suy_ra_tu_A_B" and set(g["tu_du_doan"]) == {"A", "B"}
        spans = [(p["start"], p["end"]) for p in g["pred"]]
        assert all(e1 <= s2 for (s1, e1), (s2, e2) in zip(spans, spans[1:]))   # không chồng lấn


def test_end_to_end_all_codes_on_fake_word_documents(locked, monkeypatch):
    settings, run = locked
    mh = FakeMoHinh()
    monkeypatch.setattr(tn, "tao_mo_hinh", lambda s: mh)
    path = _settings_file(settings)
    assert tn.main(["du-doan", "--settings", path, "--ma", "all"]) == 0
    assert mh.nap == {"gliner": 1, "openmed": 1, "presidio": 1}
    assert tn.main(["du-doan", "--settings", path, "--ma", "all"]) == 0          # tất cả đã có: bỏ qua, không lỗi
    assert tn.main(["bang1", "--settings", path, "--ma", "all"]) == 0
    n_docs = _n_docs(run)
    docs = json.loads((run / "inputs.json").read_text(encoding="utf-8"))
    secrets = [d["text"][:25] for d in docs] + re.findall(r"09\d{8}", " ".join(d["text"] for d in docs))
    for ma in tn.MA_BANG1:
        out = tn.thu_muc_ket_qua(run, 1, ma)
        names = sorted(p.name for p in out.iterdir())
        assert names == sorted(tn.ten_tep(1, ma, h) for h in ("_du-doan_PRIVATE.zip", "_ket-qua.csv", "_ket-qua.json",
                                                               "_manifest.json"))
        result = json.loads((out / tn.ten_tep(1, ma, "_ket-qua.json")).read_text(encoding="utf-8"))
        assert result["n_tai_lieu"] == n_docs and result["dinh_nghia"] == tn.DINH_NGHIA[ma]
        assert result["tp"] + result["fn"] == result["n_thuc_the_dap_an"] and result["tp"] + result["fp"] == result["n_du_doan"]
        with (out / tn.ten_tep(1, ma, "_ket-qua.csv")).open(encoding="utf-8-sig", newline="") as f:
            rows = list(csv.reader(f))
        assert rows[0] == tn.COT_CSV and rows[1][0] == f"B1-{ma}"
        extra = {"C": ["B1-C_mac_dinh"], "D": ["B1-D (b)", "B1-D (c)"], "Hp": ["B1-Hp (b)", "B1-Hp (c)"]}.get(ma, [])
        assert [r[0] for r in rows[2:]] == extra and [d["ma"] for d in result["dong_phu"]] == extra
        manifest = json.loads((out / tn.ten_tep(1, ma, "_manifest.json")).read_text(encoding="utf-8"))
        assert manifest["dinh_nghia"] == tn.DINH_NGHIA[ma] and manifest["ghi_chu_thoi_gian"] == tn.GHI_CHU_THOI_GIAN
        assert "bo_ngoai_bo_nhan" in manifest and manifest["thiet_bi_du_doan"] and manifest["khoa_engine"]["trang_thai"]
        for name in (tn.ten_tep(1, ma, "_ket-qua.json"), tn.ten_tep(1, ma, "_ket-qua.csv"), tn.ten_tep(1, ma, "_manifest.json")):
            content = (out / name).read_text(encoding="utf-8-sig")
            assert not any(s in content for s in secrets), name
        if ma in ("D", "Hp"):
            cd = result["can_duyet"]
            assert cd["cach_tinh"].startswith("lỏng") and cd["tb_moi_tai_lieu"] == pytest.approx(cd["so_cho_can_duyet"] / n_docs)
            b, c = result["dong_phu"]
            assert c["n_du_doan"] <= b["n_du_doan"] or cd["so_cho_can_duyet"] == 0   # (c) chỉ nhận phần chạm đáp án của (b)
        if ma == "A":   # DINH_DANH của OpenMed giả bị bỏ khi chấm, không tính FP
            assert result["bo_ngoai_bo_nhan"]["theo_loai"].get("DINH_DANH", 0) > 0
    # PRIVATE có chữ và dự đoán thô
    with zipfile.ZipFile(tn.thu_muc_ket_qua(run, 1, "Hp") / "B1-Hp_du-doan_PRIVATE.zip") as z:
        inner = json.loads(z.read("B1-Hp_du-doan.json").decode("utf-8"))
    assert len(inner) == n_docs and all({"text", "gold", "pred", "suspects", "pred_b", "pred_c"} <= set(r) for r in inner)
    # bảng tổng hợp và zip
    folder = tn.thu_muc_tong_hop(run, 1)
    tong = json.loads((folder / f"B1_tong-hop_{tn.RUN_ID_CHUNG}.json").read_text(encoding="utf-8"))
    assert [d["ma"] for d in tong["dong"]] == [f"B1-{m}" for m in tn.THU_TU_BANG1]
    assert {d["ma"]: d["trang_thai"] for d in tong["dong"]}["B1-F"] == "N/A"
    assert all(d["trang_thai"] == "đã đo" for d in tong["dong"] if d["ma"] not in ("B1-F", "B1-I"))
    with zipfile.ZipFile(folder / f"B1_ket-qua_{tn.RUN_ID_CHUNG}.zip") as z:
        names = z.namelist()
    assert not any("PRIVATE" in n for n in names)
    bang_dir = "Bảng 1 - Chất lượng nhận diện"
    assert f"{bang_dir}/B1_tong-hop_{tn.RUN_ID_CHUNG}.csv" in names and f"{bang_dir}/B1_tong-hop_{tn.RUN_ID_CHUNG}.json" in names
    for ma in tn.MA_BANG1:
        ma_dir = tn.duong_dan(1, ma)[1]
        for h in ("_ket-qua.json", "_ket-qua.csv", "_manifest.json"):
            assert f"{bang_dir}/{ma_dir}/ket-qua/{tn.ten_tep(1, ma, h)}" in names
    assert not any("B1-F" in n or "B1-I" in n for n in names)
    assert len(names) == 2 + 3 * len(tn.MA_BANG1)
    # chạy lại bang1 cho cùng số (xác định)
    first = json.loads((tn.thu_muc_ket_qua(run, 1, "D") / "B1-D_ket-qua.json").read_text(encoding="utf-8"))
    assert tn.main(["bang1", "--settings", path, "--ma", "D,Hp"]) == 0
    again = json.loads((tn.thu_muc_ket_qua(run, 1, "D") / "B1-D_ket-qua.json").read_text(encoding="utf-8"))
    assert {k: v for k, v in again.items() if k != "thoi_gian"} == {k: v for k, v in first.items() if k != "thoi_gian"}


def test_summary_has_ten_rows_with_na_and_not_measured(locked):
    settings, run = locked
    tn.du_doan(settings, "R")
    tn.bang1(settings, "R")
    folder = tn.thu_muc_tong_hop(run, 1)
    with (folder / f"B1_tong-hop_{tn.RUN_ID_CHUNG}.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    assert rows[0] == tn.COT_CSV + ["Trạng thái"] and len(rows) == 11
    by = {r[0]: r for r in rows[1:]}
    assert [r[0] for r in rows[1:]] == [f"B1-{m}" for m in tn.THU_TU_BANG1]
    assert set(by["B1-F"][2:]) == {"N/A"} and set(by["B1-I"][2:]) == {"N/A"}
    assert set(by["B1-A"][2:]) == {"CHƯA ĐO"} and by["B1-R"][-1] == "đã đo" and by["B1-R"][2].isdigit()
    with zipfile.ZipFile(folder / f"B1_ket-qua_{tn.RUN_ID_CHUNG}.zip") as z:
        names = z.namelist()
    assert len(names) == 5 and not any("PRIVATE" in n for n in names)


def test_bang1_outputs_have_no_document_text_and_private_zip_has(locked):
    settings, run = locked
    path = _settings_file(settings)
    assert tn.main(["du-doan", "--settings", path, "--ma", "R"]) == 0
    assert tn.main(["du-doan", "--settings", path, "--ma", "R"]) == 1            # một mã: đủ rồi thì chặn như cũ
    assert tn.main(["bang1", "--settings", path, "--ma", "R"]) == 0
    out = tn.thu_muc_ket_qua(run, 1, "R")
    names = sorted(p.name for p in out.iterdir())
    assert names == ["B1-R_du-doan_PRIVATE.zip", "B1-R_ket-qua.csv", "B1-R_ket-qua.json", "B1-R_manifest.json"]
    result = json.loads((out / "B1-R_ket-qua.json").read_text(encoding="utf-8"))
    n_docs = _n_docs(run)
    assert result["n_tai_lieu"] == n_docs and result["n_thuc_the_dap_an"] > 0 and result["n_tai_lieu_bo_thieu_nhan"] == 0
    assert result["tp"] + result["fn"] == result["n_thuc_the_dap_an"] and result["tp"] + result["fp"] == result["n_du_doan"]
    assert result["quy_uoc_mau_so_0"] and "ktc95_cach_tinh" in result and result["dong_phu"] == []
    with (out / "B1-R_ket-qua.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    assert rows[0] == tn.COT_CSV and len(rows) == 2 and rows[1][0] == "B1-R" and rows[1][1] == "Chỉ dùng luật"
    assert int(rows[1][2]) == result["tp"] and int(rows[1][3]) == result["fp"] and int(rows[1][4]) == result["fn"]
    manifest = json.loads((out / "B1-R_manifest.json").read_text(encoding="utf-8"))
    for key in ("payload_sha256", "khoa_engine", "lock", "nhan_sha256", "kiem_ke", "policy", "thiet_bi", "run_id", "tao_luc_utc",
                "du_doan_sha256", "dinh_nghia", "chuan_hoa_chung", "tham_so"):
        assert key in manifest
    assert manifest["payload_sha256"] == "a" * 64 and manifest["run_id"] == tn.RUN_ID_CHUNG and manifest["policy"] == {}
    assert manifest["lock"]["sha256"] == kd.file_sha256(run / "lock.json")
    assert manifest["khoa_engine"]["trang_thai"] in ("khop", "khong_khop", "chua_khoa")
    assert manifest["thiet_bi"]["python"] and "google-re2" in manifest["thiet_bi"]["thu_vien"]
    docs = json.loads((run / "inputs.json").read_text(encoding="utf-8"))
    secrets = [d["text"][:25] for d in docs] + re.findall(r"09\d{8}", " ".join(d["text"] for d in docs))
    for name in ("B1-R_ket-qua.json", "B1-R_ket-qua.csv", "B1-R_manifest.json"):
        content = (out / name).read_text(encoding="utf-8-sig")
        assert not any(s in content for s in secrets), name
    with zipfile.ZipFile(out / "B1-R_du-doan_PRIVATE.zip") as z:
        inner = json.loads(z.read("B1-R_du-doan.json").decode("utf-8"))
    assert len(inner) == n_docs and all({"text", "gold", "pred"} <= set(r) for r in inner)
    assert tn.main(["bang1", "--settings", path, "--ma", "R"]) == 0
    again = json.loads((out / "B1-R_ket-qua.json").read_text(encoding="utf-8"))
    assert {k: v for k, v in again.items() if k != "thoi_gian"} == {k: v for k, v in result.items() if k != "thoi_gian"}


# ------------------------------------------------------------------------- Drive

def test_drive_upload_uses_the_tree_path_and_is_repeatable(tmp_path):
    out = tmp_path / "ket-qua"
    out.mkdir()
    for suffix in ("_ket-qua.json", "_ket-qua.csv", "_manifest.json", "_du-doan_PRIVATE.zip"):
        (out / tn.ten_tep(1, "R", suffix)).write_bytes(b"x" + suffix.encode())
    service = FakeDrive()
    first = tn.luu_drive(service, "chosen", 1, "R", "thuc_nghiem_1", out, media_factory=str)
    assert first["path"] == "ViGuard-thuc-nghiem/Bảng 1 - Chất lượng nhận diện/B1-R - Chỉ dùng luật/thuc_nghiem_1"
    assert [f["name"] for f in first["files"]] == [tn.ten_tep(1, "R", s) for s in
                                                    ("_ket-qua.json", "_ket-qua.csv", "_manifest.json", "_du-doan_PRIVATE.zip")]
    ids = set(service.rows)
    (out / "B1-R_ket-qua.json").write_bytes(b"doi")
    second = tn.luu_drive(service, "chosen", 1, "R", "thuc_nghiem_1", out, media_factory=str)
    assert ids == set(service.rows) and first["folder_id"] == second["folder_id"]
    assert service.rows[first["folder_id"]]["parents"]  # nằm trong chuỗi thư mục, không ở gốc thư mục cha
    (out / "B1-R_manifest.json").unlink()
    with pytest.raises(FileNotFoundError, match="bang1"):
        tn.luu_drive(service, "chosen", 1, "R", "thuc_nghiem_2", out, media_factory=str)
    with pytest.raises(PermissionError):
        tn.luu_drive(FakeDrive(writable=False), "chosen", 1, "R", "x", out, media_factory=str)


def test_drive_upload_for_the_whole_table(locked):
    settings, run = locked
    mh = FakeMoHinh()
    tn.du_doan_nhieu(settings, ["R", "B"], mh=mh)
    tn.bang1_nhieu(settings, ["R", "B", "E"])           # E chưa đo: CHƯA ĐO, không lỗi
    service = FakeDrive()
    receipt = tn.luu_drive_bang(service, "chosen", 1, ["R", "B", "E", "F"], tn.RUN_ID_CHUNG, run, media_factory=str)
    assert set(receipt["ma"]) == {"R", "B"} and receipt["bo_qua"] == ["E"]
    assert receipt["ma"]["B"]["path"] == f"ViGuard-thuc-nghiem/Bảng 1 - Chất lượng nhận diện/B1-B - GLiNER/{tn.RUN_ID_CHUNG}"
    assert receipt["tong_hop"]["path"] == f"ViGuard-thuc-nghiem/Bảng 1 - Chất lượng nhận diện/{tn.RUN_ID_CHUNG}"
    assert [f["name"] for f in receipt["tong_hop"]["files"]] == [f"B1_tong-hop_{tn.RUN_ID_CHUNG}.csv",
                                                                 f"B1_tong-hop_{tn.RUN_ID_CHUNG}.json",
                                                                 f"B1_ket-qua_{tn.RUN_ID_CHUNG}.zip"]
    n_rows = len(service.rows)
    tn.luu_drive_bang(service, "chosen", 1, ["R", "B"], tn.RUN_ID_CHUNG, run, media_factory=str)
    assert len(service.rows) == n_rows          # chạy lại không nhân bản


# ------------------------------------------------------------------------- trình dựng notebook

@pytest.fixture
def dest(tmp_path):
    folder = tmp_path / "ViGuard-thuc-nghiem" / Path(*tn.duong_dan(1, "R"))
    folder.mkdir(parents=True)
    return tmp_path / "ViGuard-thuc-nghiem", folder


def _code_cells(path):
    nb = json.loads(path.read_text(encoding="utf-8"))
    return nb, [c for c in nb["cells"] if c["cell_type"] == "code"]


def test_generator_writes_the_whole_table_notebook(dest):
    gen = _generator()
    root, _ = dest
    assert gen.main(["--bang", "1", "--tat-ca", "--dich", str(root)]) == 0
    path = root / "Bảng 1 - Chất lượng nhận diện" / "B1.ipynb"
    nb, code = _code_cells(path)
    ids = [c["id"] for c in nb["cells"]]
    assert len(ids) == len(set(ids)) and nb["cells"][0]["cell_type"] == "markdown"
    intro = "".join(nb["cells"][0]["source"])
    assert "F, I: chờ trưởng nhóm chốt" in intro and all(tn.DINH_NGHIA[m][:40] in intro for m in tn.THU_TU_BANG1)
    assert not any(line.startswith("    ") for line in intro.splitlines())    # không thành khối mã trong markdown
    for cell in code:
        ast.parse("".join(cell["source"]))
        assert cell["outputs"] == [] and cell["execution_count"] is None
    order = ["tn-config", "tn-source", "tn-env", "tn-gpu", "tn-presidio", "tn-models", "tn-drive", "tn-corpus", "tn-gold",
             "tn-lock", "tn-du-doan", "tn-bang1", "tn-save"]
    positions = [ids.index(i) for i in order]
    assert positions == sorted(positions)
    text = "\n".join("".join(c["source"]) for c in code)
    assert 'MA_LIST = ["R", "A", "B", "C", "D", "E", "G", "Hp"]' in text and "BANG = 1" in text
    assert 'RUN_ID = "thuc_nghiem_2"' in text and "POLICY = {}" in text and '"--nhieu"' in text
    assert "1yxBkoMUZN-Scvbw1qGKNNAAF8q5b_MIT" in text and "10nAwUDnwoSxJvzAi2xsaewhoAc0QvkIE" in text
    assert 'step("models")' in text and "luu_drive_bang" in text and "nvidia-smi" in text
    assert "en_core_web_lg-3.8.0-py3-none-any.whl#sha256=293e9547a655b25499198ab15a525b05b9407a75f10255e405e8c3854329ab63" in text
    assert '"presidio-analyzer"' in text and 'if "C" in MA_LIST' in text
    for flag in ("DROP_CUSTOM_XML", "SKIP_UNLABELED", "GOLD_REVIEWED", "OTHER_COMMENTS", "EXCLUDE"):
        assert flag in text
    from khoa_cau_hinh_lai import trang_thai
    assert repr(trang_thai()["tong"]) in text
    source = next("".join(c["source"]) for c in code if c["id"] == "tn-source")
    sha = source.split('PAYLOAD_SHA256 = "')[1].split('"')[0]
    raw = base64.b64decode(source.split('PAYLOAD_B64 = "')[1].split('"')[0])
    assert hashlib.sha256(raw).hexdigest() == sha
    archive = zipfile.ZipFile(io.BytesIO(raw))
    for needed in ("eval/thuc_nghiem.py", "eval/kiem_dinh_b.py", "eval/khoa_cau_hinh_lai.py", "eval/cau_hinh_lai.khoa.json",
                   "eval/comment_sang_nhan.py", "eval/benchmark_drive.py", "eval/do_presidio.py", "eval/chay_danh_gia.py",
                   "eval/metrics.py", "eval/notebook_worker.py", "scripts/mo_hinh.sha256", "scripts/tai_mo_hinh.py",
                   "constraints.txt"):
        assert needed in archive.namelist()
    manifest = json.loads(archive.read("embedded_manifest.json"))
    mine = (ROOT / "eval/thuc_nghiem.py").read_bytes().replace(b"\r\n", b"\n")
    assert manifest["files_sha256"]["eval/thuc_nghiem.py"] == hashlib.sha256(mine).hexdigest()


def test_generator_single_code_mode_still_works(dest):
    gen = _generator()
    root, folder = dest
    assert gen.main(["--bang", "1", "--ma", "R", "--dich", str(root)]) == 0
    _, code = _code_cells(folder / "B1-R.ipynb")
    text = "\n".join("".join(c["source"]) for c in code)
    assert 'MA_LIST = ["R"]' in text and 'NOTEBOOK_ID = "B1-R"' in text


def test_generator_refuses_bad_requests(dest, tmp_path):
    gen = _generator()
    root, folder = dest
    with pytest.raises(SystemExit, match="chờ trưởng nhóm chốt"):
        gen.main(["--bang", "1", "--ma", "F", "--dich", str(root)])
    with pytest.raises(SystemExit, match="Từ chối"):
        gen.main(["--bang", "1", "--ma", "Z", "--dich", str(root)])
    with pytest.raises(SystemExit, match="không tồn tại"):
        gen.main(["--bang", "1", "--ma", "R", "--dich", str(tmp_path / "go-sai")])
    with pytest.raises(SystemExit, match="không tồn tại"):
        gen.main(["--bang", "1", "--tat-ca", "--dich", str(tmp_path / "go-sai")])
    with pytest.raises(SystemExit, match="Bảng 1 đến 8"):    # mọi Bảng 1 đến 8 đã có notebook (b2_b7, b5_b6_b8, b3, b4 có test riêng); Bảng 9 không có
        gen.main(["--bang", "9", "--tat-ca", "--dich", str(root)])
    assert not (tmp_path / "go-sai").exists() and not (folder / "B1-F.ipynb").exists()


def test_generator_refuses_mismatched_engine_lock(dest, monkeypatch):
    gen = _generator()
    root, folder = dest
    monkeypatch.setattr(gen.khoa_cau_hinh_lai, "trang_thai", lambda: {"trang_thai": "khong_khop", "khac": ["ma_nguon: x (đã sửa)"], "tong": "a"})
    with pytest.raises(SystemExit, match="KHÔNG KHỚP"):
        gen.main(["--bang", "1", "--tat-ca", "--dich", str(root)])
    assert not (root / "Bảng 1 - Chất lượng nhận diện" / "B1.ipynb").exists()


def test_generator_does_not_overwrite_a_notebook_with_outputs(dest):
    gen = _generator()
    root, folder = dest
    gen.main(["--bang", "1", "--tat-ca", "--dich", str(root)])
    path = root / "Bảng 1 - Chất lượng nhận diện" / "B1.ipynb"
    nb = json.loads(path.read_text(encoding="utf-8"))
    code_cell = next(c for c in nb["cells"] if c["cell_type"] == "code")
    code_cell["outputs"] = [{"output_type": "stream", "name": "stdout", "text": ["x"]}]
    path.write_text(json.dumps(nb), encoding="utf-8")
    assert gen._co_ket_qua(path)
    with pytest.raises(SystemExit, match="ghi-de"):
        gen.main(["--bang", "1", "--tat-ca", "--dich", str(root)])
    assert gen.main(["--bang", "1", "--tat-ca", "--dich", str(root), "--ghi-de"]) == 0
    assert not gen._co_ket_qua(path)
