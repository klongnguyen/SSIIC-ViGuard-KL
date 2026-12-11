"""Test Bảng 3 (eval/thuc_nghiem_b3.py): chỉ dữ liệu giả, mô hình giả, không Drive thật, không phép đo thật."""
from __future__ import annotations

import ast
import base64
import csv
import hashlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import types
import zipfile
from pathlib import Path

import pytest

pytest.importorskip("lxml")

import thuc_nghiem as tn
import thuc_nghiem_b2_b7 as tb
import thuc_nghiem_b3 as t3
from test_benchmark_drive import FakeDrive
from test_thuc_nghiem import FakeMoHinh, locked  # noqa: F401  (locked: fixture dùng lại từ test Bảng 1)
from test_thuc_nghiem_b2_b7 import ReadDrive, _bi_mat, _chay_b1, _settings_b, cay_drive, fake_fetch  # noqa: F401
from thuc_nghiem_thay_tam import ThayTam, module_engine
from viguard_engine import detect, detect_hybrid

ROOT = Path(__file__).resolve().parents[1]
RUN_ID = tn.RUN_ID_CHUNG
MA_DO = list(tn.MA_BANG1)


def tao_mo_hinh_gia(settings):
    """Nhà máy mô hình giả cho tiến trình con của test (settings["nha_may_mo_hinh"] = "test_thuc_nghiem_b3:tao_mo_hinh_gia")."""
    return FakeMoHinh()


class MoHinhHong(FakeMoHinh):
    def gliner(self):
        raise RuntimeError("không nạp được GLiNER")


def tao_mo_hinh_hong(settings):
    return MoHinhHong()


def _generator():
    spec = importlib.util.spec_from_file_location("tao_nb_tn_b3", ROOT / "scripts/tao_notebook_thuc_nghiem.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def b1_xong(locked):
    settings, run = locked
    return settings, run, _chay_b1(settings, run)


def _settings_b3(tmp_path, nguon_dir, **override):
    s = _settings_b(tmp_path, nguon_dir, 3, model_root=str(tmp_path / "models"), so_luong=2, so_luot_warm=2, device="cpu")
    s.update(override)
    return s


def _chuan_bi(b1_xong, tmp_path, **override):
    settings, run, nguon_dir = b1_xong
    s = _settings_b3(tmp_path, nguon_dir, **override)
    t3.chuan_bi(s)
    return s, run, nguon_dir


def _do(s, ma, mh=None, **kw):
    return t3.chay_ma(s, ma, mh or FakeMoHinh(), nhap=lambda ten: None, dat_env=False, tu_dau_tien_trinh=False, **kw)


# ------------------------------------------------------------------------- môi trường và đo RAM

def test_cpu_environment_hides_the_gpu_pins_threads_and_goes_offline():
    env = t3.moi_truong_cpu({"so_luong": 3, "model_root": "/m"})
    assert env["CUDA_VISIBLE_DEVICES"] == "" and env["OMP_NUM_THREADS"] == "3" and env["MKL_NUM_THREADS"] == "3"
    assert env["HF_HUB_OFFLINE"] == "1" and env["TRANSFORMERS_OFFLINE"] == "1" and env["HF_HUB_CACHE"].replace("\\", "/") == "/m/hf-cache"
    assert t3.moi_truong_cpu({})["OMP_NUM_THREADS"] == str(os.cpu_count() or 1)


def test_peak_ram_reads_ru_maxrss_in_kilobytes_when_resource_exists(monkeypatch):
    fake = types.SimpleNamespace(RUSAGE_SELF=0, getrusage=lambda who: types.SimpleNamespace(ru_maxrss=204800))
    monkeypatch.setitem(sys.modules, "resource", fake)
    monkeypatch.setattr(sys, "platform", "linux")
    mb, cach = t3.rss_dinh_mb()
    assert mb == 200.0 and "ru_maxrss" in cach and "KB" in cach


def test_peak_ram_falls_back_to_psutil_where_resource_is_missing(monkeypatch):
    monkeypatch.setitem(sys.modules, "resource", None)              # import resource -> ImportError
    mb, cach = t3.rss_dinh_mb()
    assert (mb is None and "không đo được" in cach) or (mb > 10 and "peak_wset" in cach)
    assert t3.rss_hien_tai_mb() is None or t3.rss_hien_tai_mb() > 10


def test_machine_info_has_cpu_cores_memory_and_versions():
    may = t3.thong_tin_may(4)
    assert may["so_loi_logic"] == os.cpu_count() and may["so_luong_cau_hinh"] == 4 and may["cpu"] and may["python"]
    assert {"torch", "transformers", "gliner", "presidio-analyzer", "spacy"} <= set(may["thu_vien"])


# ------------------------------------------------------------------------- bấm giờ theo bước

TEXTS = ["Ông Nguyễn Văn An 3, SĐT 0912345003. Số 3\nAnh An ký tên, ngày 3.", "Ông Lê Hữu Bình, email a@b.vn. Anh Bình ký."]


def _kq(entities):
    return [(e.start, e.end, e.type, e.source.value, e.flags) for e in entities]


def test_timing_wrappers_do_not_change_the_results_and_are_restored():
    mh = FakeMoHinh()
    for ma in ("R", "D", "E", "Hp"):
        bo = t3.BoGio()
        goc = {(m, n): getattr(module_engine(m), n) for m, n in (("detect", "_rule_entities"), ("detect", "_link_and_propagate"),
                                                                  ("fusion", "gom_cum"), ("chon_ket_qua", "chon"), ("dinh_tuyen", "dinh_tuyen"))}
        truoc = [tn._ket_qua_tai_lieu(ma, t, {}, mh) for t in TEXTS]
        with ThayTam(t3.thay_do_gio(bo, ma)):
            dung = t3.MoHinhDoGio(mh, bo) if ma != "R" else mh
            sau = [tn._ket_qua_tai_lieu(ma, t, {}, dung) for t in TEXTS]
            assert getattr(module_engine("detect"), "_rule_entities") is not goc[("detect", "_rule_entities")]
        assert [r["pred"] for r in sau] == [r["pred"] for r in truoc] and [r.get("suspects") for r in sau] == [r.get("suspects") for r in truoc]
        for (m, n), ban_goc in goc.items():
            assert getattr(module_engine(m), n) is ban_goc
        assert bo.so_goi["luat"] == len(TEXTS) and bo.so_goi["w1_lan_che"] >= len(TEXTS)
        assert (bo.so_goi["gliner"] > 0) == (ma in ("E", "Hp")) and (bo.so_goi["openmed"] > 0) == (ma in ("D", "Hp"))
        assert (bo.so_goi["gom_chon_dinh_tuyen"] > 0) == (ma in ("D", "Hp"))
        assert all(v >= 0 for v in bo.giay.values())


def test_wrapped_calls_equal_the_engine_entry_points():
    mh = FakeMoHinh()
    bo = t3.BoGio()
    with ThayTam(t3.thay_do_gio(bo, "Hp")):
        dung = t3.MoHinhDoGio(mh, bo)
        a = detect_hybrid(TEXTS[0], {}, dung.gliner(), dung.openmed(), candidate_floor=0.30, second_min_score=0.5)
        b = detect(TEXTS[1], {}, dung.gliner())
    c = detect_hybrid(TEXTS[0], {}, mh.gliner(), mh.openmed(), candidate_floor=0.30, second_min_score=0.5)
    d = detect(TEXTS[1], {}, mh.gliner())
    assert _kq(a.entities) == _kq(c.entities) and _kq(b) == _kq(d)


# ------------------------------------------------------------------------- một tiến trình con (chạy trong tiến trình test)

def test_prepare_stops_when_a_source_was_tampered_or_the_lock_differs(b1_xong, tmp_path, monkeypatch):
    settings, run, nguon_dir = b1_xong
    s = _settings_b3(tmp_path, nguon_dir)
    monkeypatch.setattr(tn, "_khoa_engine", lambda: {"trang_thai": "khop", "khac": [], "tong": "khac-voi-manifest"})
    with pytest.raises(tb.KiemTraLoi, match="khác khóa trong manifest"):
        t3.chuan_bi(s)
    monkeypatch.setattr(tn, "_khoa_engine", lambda: {"trang_thai": "khong_khop", "khac": ["x"], "tong": "a"})
    with pytest.raises(tb.KiemTraLoi, match="không khớp"):
        t3.chuan_bi(s)
    assert not (Path(s["work"]) / t3.TEP_TAI_LIEU).exists()
    monkeypatch.undo()
    zip_hp = next(Path(nguon_dir).rglob("B1-Hp_du-doan_PRIVATE.zip"))
    with zipfile.ZipFile(zip_hp) as z:
        records = json.loads(z.read("B1-Hp_du-doan.json").decode("utf-8"))
    records[0]["pred_tho"] = []
    with zipfile.ZipFile(zip_hp, "w") as z:
        z.writestr("B1-Hp_du-doan.json", json.dumps(records, ensure_ascii=False))
    with pytest.raises(tb.KiemTraLoi, match="không qua phép kiểm"):
        t3.chuan_bi(s)
    assert not (Path(s["work"]) / t3.TEP_TAI_LIEU).exists()


def test_prepare_writes_documents_only_to_the_work_folder_and_hashes_without_text(b1_xong, tmp_path):
    s, run, nguon_dir = _chuan_bi(b1_xong, tmp_path)
    work = Path(s["work"])
    docs = json.loads((work / t3.TEP_TAI_LIEU).read_text(encoding="utf-8"))
    assert "PRIVATE" in t3.TEP_TAI_LIEU and docs and {"id", "folder", "family", "text", "gold"} <= set(docs[0])
    nguon = json.loads((work / t3.TEP_NGUON).read_text(encoding="utf-8"))
    assert set(nguon["ma"]) == set(MA_DO) and nguon["n_tai_lieu"] == len(docs) and nguon["policy"] == {}
    assert not any(x in json.dumps(nguon, ensure_ascii=False) for x in _bi_mat(run, nguon_dir))
    b1hp = json.loads((tn.thu_muc_ket_qua(run, 1, "Hp") / "B1-Hp_ket-qua.json").read_text(encoding="utf-8"))
    assert nguon["ma"]["Hp"]["tp"] == b1hp["tp"] and nguon["ma"]["Hp"]["fp"] == b1hp["fp"] and len(nguon["ma"]["Hp"]["du_doan_sha256"]) == 64


@pytest.mark.parametrize("ma", MA_DO)
def test_one_code_records_every_field_and_matches_table_1(b1_xong, tmp_path, ma):
    s, run, _ = _chuan_bi(b1_xong, tmp_path)
    mh = FakeMoHinh()
    kq = _do(s, ma, mh)
    n_docs = len(json.loads((run / "inputs.json").read_text(encoding="utf-8")))
    assert kq["ma"] == f"B3-{ma}" and kq["chay_tren"] == "cpu" and kq["n_tai_lieu"] == n_docs and kq["so_luong"] == 2
    assert set(kq["nap"]["theo_mo_hinh"]) == set(t3.TAI_NGUYEN.get(ma, ())) and kq["nap"]["nap_s"] >= 0
    for v in kq["nap"]["theo_mo_hinh"].values():
        assert v["import_s"] >= 0 and v["nap_mo_hinh_s"] >= 0
    assert kq["cold"]["giay"] >= 0 and "id nhỏ nhất" in kq["cold"]["tai_lieu"]
    w = kq["warm"]
    assert w["so_luot"] == 2 and w["n_phep_do"] == 2 * n_docs and w["trung_vi_s"] >= 0 and w["p90_s"] >= w["trung_vi_s"] - 1e-9
    assert w["tong_tu"] == sum(len(d["text"].split()) for d in json.loads((Path(s["work"]) / t3.TEP_TAI_LIEU).read_text(encoding="utf-8")))
    assert w["giay_tren_1000_tu"] == pytest.approx(w["tong_giay_moi_luot"] / w["tong_tu"] * 1000)
    assert w["tai_lieu_tren_phut"] == pytest.approx(n_docs / w["tong_giay_moi_luot"] * 60)
    assert kq["ram"]["rss_dinh_mb"] is None or kq["ram"]["rss_dinh_mb"] > 5
    assert kq["ram"]["rss_sau_nap_mb"] is None or kq["ram"]["rss_sau_nap_mb"] > 5
    assert kq["cpu"]["muc_dung_pct_warm"] is None or kq["cpu"]["muc_dung_pct_warm"] >= 0
    k = kq["kiem_ket_qua"]
    assert k["khop_bang_1"] is True and (k["chenh_tp"], k["chenh_fp"], k["chenh_fn"]) == (0, 0, 0)       # cùng mô hình giả: khớp Bảng 1
    b1 = json.loads((tn.thu_muc_ket_qua(run, 1, ma) / f"B1-{ma}_ket-qua.json").read_text(encoding="utf-8"))
    assert (k["tp"], k["fp"], k["fn"]) == (b1["tp"], b1["fp"], b1["fn"])
    assert (Path(s["run_dir"]) / t3.THU_MUC_TIEN_TRINH / f"{ma}.json").is_file()
    assert (kq["theo_buoc"] is not None) == (ma in t3.MA_CO_BUOC)
    assert "do_luc_utc" in kq and json.dumps(kq, allow_nan=False)


@pytest.mark.parametrize("ma", ["R", "D", "E", "Hp"])
def test_step_times_are_part_of_the_total_and_the_rest_is_the_difference(b1_xong, tmp_path, ma):
    s, _, _ = _chuan_bi(b1_xong, tmp_path)
    kq = _do(s, ma)
    buoc = kq["theo_buoc"]
    assert set(buoc) == set(t3.BUOC_THEO_MA[ma]) | {"con_lai"}
    tong = kq["warm"]["tong_giay_moi_luot"]
    cac_buoc = sum(v["giay_moi_luot"] for k, v in buoc.items() if k != "con_lai")
    assert cac_buoc <= tong + 1e-9 and buoc["con_lai"]["giay_moi_luot"] == pytest.approx(tong - cac_buoc)
    assert sum(v["ti_le"] for v in buoc.values()) == pytest.approx(1.0)
    assert all(v["so_goi_moi_luot"] > 0 for k, v in buoc.items() if k != "con_lai")


def test_g_runs_both_models_and_c_reports_the_default_presidio_separately(b1_xong, tmp_path):
    s, run, _ = _chuan_bi(b1_xong, tmp_path)
    mh = FakeMoHinh()
    kq = _do(s, "G", mh)
    assert mh.nap == {"gliner": 1, "openmed": 1, "presidio": 0} and kq["nap"]["thu_tu"] == ["gliner", "openmed"]
    assert any("CẢ OpenMed và GLiNER" in x for x in kq["ghi_chu"]) and kq["kiem_ket_qua"]["khop_bang_1"]
    kc = _do(s, "C", FakeMoHinh())
    assert any("Presidio mặc định" in x and "s mỗi lượt" in x for x in kc["ghi_chu"]) and set(kc["nap"]["theo_mo_hinh"]) == {"presidio"}
    kr = _do(s, "R", FakeMoHinh())
    assert kr["nap"]["theo_mo_hinh"] == {} and any("Không mô hình" in x for x in kr["ghi_chu"])


def test_a_pending_code_is_refused_and_a_difference_from_table_1_is_reported_not_fatal(b1_xong, tmp_path):
    s, _, _ = _chuan_bi(b1_xong, tmp_path)
    with pytest.raises(tn.ChuaTrienKhai):
        _do(s, "F")
    with pytest.raises(KeyError):
        _do(s, "Z")

    class OpenmedKhac(FakeMoHinh):
        def openmed(self):
            om = super().openmed()
            goc = om.predict_words
            om.predict_words = lambda text: [w for i, w in enumerate(goc(text)) if i % 2 == 0]
            return om

    kq = _do(s, "D", OpenmedKhac())
    k = kq["kiem_ket_qua"]
    assert k["khop_bang_1"] is False and k["chenh_tp"] is not None and k["bang_1"]["tp"] is not None
    assert "khác Bảng 1" in t3.dong_tong_hop(kq)[-2]


def test_warm_disk_reads_every_model_file_once(tmp_path):
    models = tmp_path / "models"
    for rel, n in (("gliner_multi-v2.1/model.safetensors", 1000), ("gliner_multi-v2.1/config.json", 10), ("hf-cache/a/spm.model", 50),
                   ("openmed-pii-vi/model.safetensors", 700)):
        p = models / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"x" * n)
    s = {"model_root": str(models), "work": str(tmp_path / "work")}
    ket = t3.lam_nong(s, ["R", "Hp"])
    assert ket["so_tep"] == 4 and ket["so_byte"] == 1760 and sorted(ket["thu_muc"]) == ["gliner_multi-v2.1", "hf-cache", "openmed-pii-vi"]
    assert t3.lam_nong(s, ["R"])["so_tep"] == 0                                  # R không cần mô hình
    assert t3.lam_nong(s, ["B"])["so_tep"] == 3                                  # GLiNER không cần OpenMed
    assert (Path(s["work"]) / t3.TEP_LAM_NONG).is_file()


# ------------------------------------------------------------------------- tiến trình con thật

def test_every_code_runs_in_its_own_process_on_cpu_and_the_tables_are_written(b1_xong, tmp_path, capsys):
    s, run, nguon_dir = _chuan_bi(b1_xong, tmp_path, nha_may_mo_hinh="test_thuc_nghiem_b3:tao_mo_hinh_gia", so_luot_warm=1)
    path = Path(s["work"]) / "settings.json"
    path.write_text(json.dumps(s), encoding="utf-8")
    t3.chay_tat_ca(s, path, ["R", "E", "Hp", "F"])
    out = capsys.readouterr().out
    assert "F, I: chờ trưởng nhóm chốt" in out and "tiến trình con riêng" in out
    pids = set()
    for ma in ("R", "E", "Hp"):
        kq = json.loads(t3.tep_tien_trinh(s, ma).read_text(encoding="utf-8"))
        assert kq["moi_truong"]["CUDA_VISIBLE_DEVICES"] == "" and kq["moi_truong"]["HF_HUB_OFFLINE"] == "1"
        assert kq["cpu"]["OMP_NUM_THREADS"] == "2" and kq["cpu"]["MKL_NUM_THREADS"] == "2" and kq["so_luong"] == 2
        assert kq["ram"]["rss_dinh_mb"] and kq["ram"]["rss_dinh_mb"] > 5 and kq["ram"]["cach_do"]
        assert kq["nap"]["nap_tho_s"] > 0 and kq["nap"]["nap_s"] <= kq["nap"]["nap_tho_s"]       # từ đầu tiến trình (có khởi động Python)
        assert kq["kiem_ket_qua"]["khop_bang_1"] is True and kq["warm"]["so_luot"] == 1
        pids.add(kq["moi_truong"]["pid"])
    assert len(pids) == 3 and os.getpid() not in pids
    capsys.readouterr()
    t3.chay_tat_ca(s, path, ["R", "E"])                                           # chạy lại: bỏ qua mã đã đo
    assert "đã có kết quả đo, bỏ qua" in capsys.readouterr().out
    antes = json.loads(t3.tep_tien_trinh(s, "R").read_text(encoding="utf-8"))["moi_truong"]["pid"]
    t3.chay_tat_ca(s, path, ["R"], lam_lai=True)
    assert json.loads(t3.tep_tien_trinh(s, "R").read_text(encoding="utf-8"))["moi_truong"]["pid"] != antes
    # một mã lỗi không chặn mã khác, cuối bước báo lỗi
    xau = {**s, "nha_may_mo_hinh": "test_thuc_nghiem_b3:tao_mo_hinh_hong"}
    path2 = Path(s["work"]) / "settings_xau.json"
    path2.write_text(json.dumps(xau), encoding="utf-8")
    pid_r = json.loads(t3.tep_tien_trinh(s, "R").read_text(encoding="utf-8"))["moi_truong"]["pid"]
    with pytest.raises(RuntimeError, match=r"Các mã lỗi: E \(mã thoát 1\)\. Các mã khác đã đo"):
        t3.chay_tat_ca(xau, path2, ["R", "E", "D"], lam_lai=True)
    assert json.loads(t3.tep_tien_trinh(s, "R").read_text(encoding="utf-8"))["moi_truong"]["pid"] != pid_r      # R vẫn đo lại xong dù E lỗi
    assert t3.tep_tien_trinh(s, "D").is_file()                                                              # D (sau E) cũng đo xong
    # bảng tổng hợp
    tong, zip_path = t3.tinh({**s, "ma_list": MA_DO})
    dong = {d["ma"]: d for d in tong["dong"]}
    assert [d["ma"] for d in tong["dong"]] == [f"B3-{m}" for m in tn.THU_TU_BANG1]
    assert dong["B3-R"]["trang_thai"] == dong["B3-E"]["trang_thai"] == dong["B3-Hp"]["trang_thai"] == "đã đo"
    assert dong["B3-A"]["trang_thai"] == "CHƯA ĐO" and dong["B3-F"]["trang_thai"] == "N/A" and dong["B3-I"]["trang_thai"] == "N/A"
    assert tong["lam_nong_dia"] is None or "so_tep" in tong["lam_nong_dia"]


def _chay_het_va_tinh(b1_xong, tmp_path, **override):
    s, run, nguon_dir = _chuan_bi(b1_xong, tmp_path, **override)
    for ma in MA_DO:
        _do(s, ma)
    return (s, run, nguon_dir) + t3.tinh(s)


def test_tables_have_ten_rows_the_requested_columns_and_the_step_table(b1_xong, tmp_path):
    s, run, nguon_dir, tong, zip_path = _chay_het_va_tinh(b1_xong, tmp_path)
    out = Path(s["run_dir"])
    with (tn.thu_muc_tong_hop(out, 3) / f"B3_tong-hop_{RUN_ID}.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    assert rows[0] == t3.COT_TONG_HOP and [r[0] for r in rows[1:]] == [f"B3-{m}" for m in tn.THU_TU_BANG1] and all(len(r) == len(rows[0]) for r in rows)
    by = {r[0]: r for r in rows[1:]}
    assert set(by["B3-F"][2:]) == {"N/A"} and set(by["B3-I"][2:]) == {"N/A"} and by["B3-Hp"][-1] == "đã đo"
    for need in ("Nạp model (s)", "Xử lý cold (s)", "Xử lý warm (s/tài liệu, trung vị)", "Xử lý warm (s/1000 từ)", "RAM đỉnh (MB)", "CPU (%)", "Ghi chú"):
        assert need in rows[0]
    with (tn.thu_muc_tong_hop(out, 3) / f"B3_theo-buoc_{RUN_ID}.csv").open(encoding="utf-8-sig", newline="") as f:
        buoc = list(csv.reader(f))
    assert buoc[0] == t3.COT_THEO_BUOC and {r[0] for r in buoc[1:]} == {"B3-R", "B3-D", "B3-E", "B3-Hp"}
    assert [r[2] for r in buoc[1:] if r[0] == "B3-Hp"][-1] == "Tổng mỗi lượt warm"
    # tệp từng mã
    for ma in MA_DO:
        folder = tn.thu_muc_ket_qua(out, 3, ma)
        assert sorted(p.name for p in folder.iterdir()) == sorted(tn.ten_tep(3, ma, h) for h in ("_ket-qua.csv", "_ket-qua.json", "_manifest.json"))
        manifest = json.loads((folder / f"B3-{ma}_manifest.json").read_text(encoding="utf-8"))
        assert manifest["chay_tren"] == "cpu" and manifest["khong_mang"] is True and manifest["so_luot_warm"] == 2 and manifest["so_luong"] == 2
        assert manifest["may"]["so_loi_logic"] == os.cpu_count() and manifest["khoa_engine"]["trang_thai"] == "khop"
        assert manifest["dinh_nghia"]["co_lap"] and manifest["nguon"]["du_doan_sha256_bang_1"]
    assert not any(tn.thu_muc_ket_qua(out, 3, m).exists() for m in tn.CHO_CHOT)
    assert tong["may"]["so_loi_logic"] == os.cpu_count() and tong["dinh_nghia"]["theo_buoc"]
    # zip không PRIVATE, đúng cây
    with zipfile.ZipFile(zip_path) as z:
        names = z.namelist()
    bang_dir = "Bảng 3 - Hiệu năng"
    assert not any("PRIVATE" in n for n in names) and len(names) == 3 + 3 * len(MA_DO)
    assert f"{bang_dir}/B3_theo-buoc_{RUN_ID}.csv" in names and f"{bang_dir}/{tn.duong_dan(3, 'Hp')[1]}/ket-qua/B3-Hp_ket-qua.json" in names


def test_public_files_have_no_document_text_or_original_ids_and_no_new_private_file(b1_xong, tmp_path):
    s, run, nguon_dir, tong, zip_path = _chay_het_va_tinh(b1_xong, tmp_path)
    out = Path(s["run_dir"])
    docs = json.loads((run / "inputs.json").read_text(encoding="utf-8"))
    bi_mat = _bi_mat(run, nguon_dir) + [d["id"] for d in docs] + [d["folder"] for d in docs] + [d["family"] for d in docs]
    assert not list(out.rglob("*PRIVATE*"))                                        # tài liệu PRIVATE nằm ở thư mục làm việc, không ở kết quả
    for path in out.rglob("*"):
        if path.is_file() and path.suffix in (".json", ".csv"):
            content = path.read_text(encoding="utf-8-sig")
            assert not any(x in content for x in bi_mat), path.name
    with zipfile.ZipFile(zip_path) as z:
        for name in z.namelist():
            assert not any(x in z.read(name).decode("utf-8-sig", errors="replace") for x in bi_mat), name
    assert (Path(s["work"]) / t3.TEP_TAI_LIEU).is_file() and str(out) not in str(Path(s["work"]))


def test_codes_not_measured_say_so_and_missing_source_files_stop_the_run(b1_xong, tmp_path):
    s, run, _ = _chuan_bi(b1_xong, tmp_path)
    _do(s, "R")
    tong, _ = t3.tinh(s)
    dong = {d["ma"]: d["trang_thai"] for d in tong["dong"]}
    assert dong["B3-R"] == "đã đo" and all(dong[f"B3-{m}"] == "CHƯA ĐO" for m in ("A", "B", "C", "D", "E", "G", "Hp"))
    with (tn.thu_muc_tong_hop(Path(s["run_dir"]), 3) / f"B3_tong-hop_{RUN_ID}.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    assert set(rows[2][2:]) == {"CHƯA ĐO"}
    s2 = _settings_b3(tmp_path / "khac", s["nguon_dir"])
    with pytest.raises(FileNotFoundError, match="chuan-bi"):
        t3.chay_ma(s2, "R", FakeMoHinh(), nhap=lambda t: None, dat_env=False, tu_dau_tien_trinh=False)


# ------------------------------------------------------------------------- Drive (giả)

def test_drive_upload_uses_the_tree_path_has_no_private_file_and_is_repeatable(b1_xong, tmp_path):
    s, run, nguon_dir, tong, zip_path = _chay_het_va_tinh(b1_xong, tmp_path)
    service = FakeDrive()
    r = t3.luu_drive(service, "chosen", MA_DO + ["F", "I"], RUN_ID, s["run_dir"], media_factory=str)
    bang_dir = tn.thu_muc_bang_ten(3)
    assert set(r["ma"]) == set(MA_DO) and r["bo_qua"] == []
    assert r["ma"]["Hp"]["path"] == f"ViGuard-thuc-nghiem/{bang_dir}/{tn.duong_dan(3, 'Hp')[1]}/{RUN_ID}"
    assert [f["name"] for f in r["ma"]["R"]["files"]] == [tn.ten_tep(3, "R", h) for h in ("_ket-qua.json", "_ket-qua.csv", "_manifest.json")]
    assert [f["name"] for f in r["tong_hop"]["files"]] == t3.tep_tong_hop(RUN_ID) + [tb.ten_zip(3, RUN_ID)]
    assert not any("PRIVATE" in row.get("name", "") for row in service.rows.values())
    n = len(service.rows)
    t3.luu_drive(service, "chosen", MA_DO, RUN_ID, s["run_dir"], media_factory=str)
    assert len(service.rows) == n
    with pytest.raises(PermissionError):
        t3.luu_drive(FakeDrive(writable=False), "chosen", ["R"], RUN_ID, s["run_dir"], media_factory=str)
    with pytest.raises(FileNotFoundError, match="tổng hợp"):
        t3.luu_drive(FakeDrive(), "chosen", ["R"], "phien_khac", s["run_dir"], media_factory=str)


def test_download_of_all_eight_codes_from_drive_passes_verification(b1_xong, tmp_path):
    settings, run, _ = b1_xong
    service = ReadDrive(cay_drive(run))
    dich = tmp_path / "tai"
    tb.tai_nguon_tu_drive(service, "root", MA_DO, RUN_ID, dich, fetch=fake_fetch)
    s = _settings_b3(tmp_path, dich)
    t3.chuan_bi(s)
    assert (Path(s["work"]) / t3.TEP_NGUON).is_file()


# ------------------------------------------------------------------------- notebook

@pytest.fixture
def dest3(tmp_path):
    root = tmp_path / "ViGuard-thuc-nghiem"
    (root / tn.thu_muc_bang_ten(3)).mkdir(parents=True)
    return root


def test_generator_writes_the_cpu_notebook_for_table_3(dest3):
    gen = _generator()
    assert gen.main(["--bang", "3", "--tat-ca", "--dich", str(dest3)]) == 0
    path = dest3 / tn.thu_muc_bang_ten(3) / "B3.ipynb"
    nb = json.loads(path.read_text(encoding="utf-8"))
    code = [c for c in nb["cells"] if c["cell_type"] == "code"]
    ids = [c["id"] for c in nb["cells"]]
    assert len(ids) == len(set(ids)) and nb["cells"][0]["cell_type"] == "markdown"
    for cell in code:
        ast.parse("".join(cell["source"]))
        assert cell["outputs"] == [] and cell["execution_count"] is None
    order = ["tn-config", "tn-source", "tn-env", "tn-gpu", "tn-presidio", "tn-models", "tn-drive", "tn-chuan-bi", "tn-lam-nong", "tn-do",
             "tn-tinh", "tn-save"]
    pos = [ids.index(i) for i in order]
    assert pos == sorted(pos)
    intro = "".join(nb["cells"][0]["source"])
    assert "runtime CPU" in intro and "tiến trình con riêng" in intro and "1,5 đến 3 giờ" in intro and "F, I: chờ trưởng nhóm chốt" in intro
    assert not any(line.startswith("    ") for line in intro.splitlines())
    for k in t3.DINH_NGHIA_B3:
        assert t3.DINH_NGHIA_B3[k][:30] in intro, k
    text = "\n".join("".join(c["source"]) for c in code)
    assert 'DEVICE = "cpu"' in text and "SO_LUONG = os.cpu_count()" in text and "SO_LUOT_WARM = 1" in text and "BANG = 3" in text
    assert 'MA_LIST = ["R", "A", "B", "C", "D", "E", "G", "Hp"]' in text and 'NGUON_RUN_ID = "thuc_nghiem_2"' in text
    assert "10nAwUDnwoSxJvzAi2xsaewhoAc0QvkIE" in text and "tai_nguon_tu_drive" in text and "thuc_nghiem_b3.py" in text
    assert '"chuan-bi"' in text and '"lam-nong"' in text and '"do"' in text and '"tinh"' in text and "luu_drive" in text
    assert "1yxBkoMUZN-Scvbw1qGKNNAAF8q5b_MIT" not in text and "kd(" not in text         # không tải lại thư mục dữ liệu, không đọc lại nhãn
    assert "nvidia-smi" in text and "CẢNH BÁO: runtime này có GPU" in text
    from khoa_cau_hinh_lai import trang_thai
    assert repr(trang_thai()["tong"]) in text
    source = next("".join(c["source"]) for c in code if c["id"] == "tn-source")
    sha = source.split('PAYLOAD_SHA256 = "')[1].split('"')[0]
    raw = base64.b64decode(source.split('PAYLOAD_B64 = "')[1].split('"')[0])
    assert hashlib.sha256(raw).hexdigest() == sha
    archive = zipfile.ZipFile(io.BytesIO(raw))
    for needed in ("eval/thuc_nghiem_b3.py", "eval/thuc_nghiem_thay_tam.py", "eval/thuc_nghiem_b2_b7.py", "eval/thuc_nghiem.py", "eval/do_presidio.py",
                   "eval/khoa_cau_hinh_lai.py", "scripts/mo_hinh.sha256"):
        assert needed in archive.namelist()
    mine = (ROOT / "eval/thuc_nghiem_b3.py").read_bytes().replace(b"\r\n", b"\n")
    assert json.loads(archive.read("embedded_manifest.json"))["files_sha256"]["eval/thuc_nghiem_b3.py"] == hashlib.sha256(mine).hexdigest()


def test_generator_does_not_overwrite_a_table_3_notebook_with_outputs(dest3):
    gen = _generator()
    gen.main(["--bang", "3", "--tat-ca", "--dich", str(dest3)])
    path = dest3 / tn.thu_muc_bang_ten(3) / "B3.ipynb"
    nb = json.loads(path.read_text(encoding="utf-8"))
    next(c for c in nb["cells"] if c["cell_type"] == "code")["outputs"] = [{"output_type": "stream", "name": "stdout", "text": ["x"]}]
    path.write_text(json.dumps(nb), encoding="utf-8")
    with pytest.raises(SystemExit, match="ghi-de"):
        gen.main(["--bang", "3", "--tat-ca", "--dich", str(dest3)])
    with pytest.raises(SystemExit, match="Từ chối"):
        gen.main(["--bang", "3", "--ma", "R", "--dich", str(dest3)])


def test_the_module_imports_with_the_standard_library_only():
    """Kernel Colab import mô-đun để lưu Drive: engine và thư viện nặng chỉ nạp khi chạy."""
    chan = ("import sys\nfor name in ('numpy','torch','gliner','presidio_analyzer','spacy','lxml','google_re2','re2','transformers',"
            "'pymupdf','viguard_engine'):\n    sys.modules[name] = None\nsys.path.insert(0, %r)\nimport thuc_nghiem_b3 as t3\n"
            "assert t3.BANG == 3 and t3.TAI_NGUYEN['G'] == ('gliner', 'openmed')\nprint('OK')\n" % str(ROOT / "eval"))
    result = subprocess.run([sys.executable, "-I", "-X", "utf8", "-c", chan], capture_output=True, text=True, encoding="utf-8")
    assert result.returncode == 0 and "OK" in result.stdout, result.stderr[-500:]
