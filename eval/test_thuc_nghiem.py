"""Test khung thực nghiệm benchmark (eval/thuc_nghiem.py) và trình dựng notebook; chỉ dữ liệu giả, không Drive, không mô hình."""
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

import pytest

pytest.importorskip("lxml")

import kiem_dinh_b as kd
import thuc_nghiem as tn
from test_benchmark_drive import FakeDrive
from test_comment_sang_nhan import docx, para, run_
from test_kiem_dinh_b import EMPTY, SOURCES, person_labeled, settings_for

ROOT = Path(__file__).resolve().parents[1]
CAY_THAT = ROOT.parent / "ViGuard-thuc-nghiem"


def _generator():
    spec = importlib.util.spec_from_file_location("tao_nb_thuc_nghiem", ROOT / "scripts/tao_notebook_thuc_nghiem.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# ------------------------------------------------------------------------- tên thư mục

def test_folder_names_are_nfc_and_follow_the_convention():
    for n, (name, codes) in tn.BANG.items():
        assert tn.thu_muc_bang()[n - 1] == f"Bảng {n} - {name}"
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
    real = {p.name for p in CAY_THAT.iterdir() if p.is_dir()}
    assert real == set(tn.thu_muc_bang())
    for n in tn.BANG:
        bang_dir = tn.thu_muc_bang()[n - 1]
        sub = {p.name for p in (CAY_THAT / bang_dir).iterdir() if p.is_dir()}
        assert sub == {tn.duong_dan(n, code)[1] for code, _ in tn.BANG[n][1]}
        for p in (CAY_THAT / bang_dir).iterdir():
            assert (p / "ket-qua").is_dir()


def test_only_r_has_a_runner():
    assert tn.lay_runner("R") is tn.chay_R
    for ma in ("A", "B", "C", "D", "E", "F", "G", "Hp", "I"):
        with pytest.raises(tn.ChuaTrienKhai, match="chưa triển khai"):
            tn.lay_runner(ma)


def test_runner_r_is_detect_without_model():
    from viguard_engine import detect

    text = "Liên hệ số điện thoại 0912345678 hoặc email an@example.com để biết thêm."
    got = tn.chay_R(text, {})
    assert [(e.start, e.end, e.type) for e in got] == [(e.start, e.end, e.type) for e in detect(text, {}, None)]
    assert {"SDT", "EMAIL"} <= {e.type for e in got}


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
                            run_id=tn.RUN_ID_CHUNG, bang=1, ma="R")
    kd.corpus(settings)
    kd.build_gold(settings)
    kd.lock(settings)
    return settings, tmp_path / "run"


def _du_doan_files(run):
    return sorted(tn.thu_muc_du_doan(run, 1, "R").glob("*.json"))


def test_predict_once_resume_and_block(locked, capsys):
    settings, run = locked
    n_docs = len(json.loads((run / "inputs.json").read_text(encoding="utf-8")))
    tn.du_doan(settings, "R")
    files = _du_doan_files(run)
    assert len(files) == n_docs
    first = json.loads(files[0].read_text(encoding="utf-8"))
    assert first["lock_sha256"] == kd.file_sha256(run / "lock.json") and first["elapsed_s"] >= 0
    assert all({"start", "end", "type", "source"} <= set(p) for p in first["pred"])
    assert any(json.loads(f.read_text(encoding="utf-8"))["pred"] for f in files)  # SĐT trong tài liệu giả được bắt
    with pytest.raises(FileExistsError, match="không chạy lại"):
        tn.du_doan(settings, "R")
    # dở dang: xóa một dự đoán thì chạy tiếp đúng một tài liệu, các tệp khác giữ nguyên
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


def test_unimplemented_code_does_nothing(locked):
    settings, run = locked
    with pytest.raises(tn.ChuaTrienKhai):
        tn.du_doan(settings, "A")
    with pytest.raises(tn.ChuaTrienKhai):
        tn.bang1(settings, "A")
    assert not (run / tn.THU_MUC_PHIEN).exists()
    path = Path(settings["work"]) / "s.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(settings), encoding="utf-8")
    assert tn.main(["du-doan", "--settings", str(path), "--ma", "A"]) == 1
    assert not (run / tn.THU_MUC_PHIEN).exists()


def test_bang1_needs_complete_predictions(locked):
    settings, run = locked
    with pytest.raises(ValueError, match="Chưa đủ dự đoán"):
        tn.bang1(settings, "R")


def test_bang1_outputs_have_no_document_text_and_private_zip_has(locked):
    settings, run = locked
    path = Path(settings["work"]) / "s.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(settings), encoding="utf-8")
    assert tn.main(["du-doan", "--settings", str(path), "--ma", "R"]) == 0
    assert tn.main(["bang1", "--settings", str(path), "--ma", "R"]) == 0
    out = tn.thu_muc_ket_qua(run, 1, "R")
    names = sorted(p.name for p in out.iterdir())
    assert names == ["B1-R_du-doan_PRIVATE.zip", "B1-R_ket-qua.csv", "B1-R_ket-qua.json", "B1-R_manifest.json"]
    result = json.loads((out / "B1-R_ket-qua.json").read_text(encoding="utf-8"))
    n_docs = len(json.loads((run / "inputs.json").read_text(encoding="utf-8")))
    assert result["n_tai_lieu"] == n_docs and result["n_thuc_the_dap_an"] > 0 and result["n_tai_lieu_bo_thieu_nhan"] == 0
    assert result["tp"] + result["fn"] == result["n_thuc_the_dap_an"] and result["tp"] + result["fp"] == result["n_du_doan"]
    assert result["quy_uoc_mau_so_0"] and "ktc95_cach_tinh" in result
    with (out / "B1-R_ket-qua.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    assert rows[0] == tn.COT_CSV and len(rows) == 2 and rows[1][0] == "B1-R" and rows[1][1] == "Chỉ dùng luật"
    assert int(rows[1][2]) == result["tp"] and int(rows[1][3]) == result["fp"] and int(rows[1][4]) == result["fn"]
    manifest = json.loads((out / "B1-R_manifest.json").read_text(encoding="utf-8"))
    for key in ("payload_sha256", "khoa_engine", "lock", "nhan_sha256", "kiem_ke", "policy", "thiet_bi", "run_id", "tao_luc_utc",
                "du_doan_sha256"):
        assert key in manifest
    assert manifest["payload_sha256"] == "a" * 64 and manifest["run_id"] == tn.RUN_ID_CHUNG and manifest["policy"] == {}
    assert manifest["lock"]["sha256"] == kd.file_sha256(run / "lock.json")
    assert manifest["khoa_engine"]["trang_thai"] in ("khop", "khong_khop", "chua_khoa")
    assert manifest["thiet_bi"]["python"] and "google-re2" in manifest["thiet_bi"]["thu_vien"]
    # ba tệp kết quả không có chữ tài liệu; gói riêng tư có
    docs = json.loads((run / "inputs.json").read_text(encoding="utf-8"))
    secrets = [d["text"][:25] for d in docs] + re.findall(r"09\d{8}", " ".join(d["text"] for d in docs))
    for name in ("B1-R_ket-qua.json", "B1-R_ket-qua.csv", "B1-R_manifest.json"):
        content = (out / name).read_text(encoding="utf-8-sig")
        assert not any(s in content for s in secrets), name
    with zipfile.ZipFile(out / "B1-R_du-doan_PRIVATE.zip") as z:
        inner = json.loads(z.read("B1-R_du-doan.json").decode("utf-8"))
    assert len(inner) == n_docs and all({"text", "gold", "pred"} <= set(r) for r in inner)
    # chạy lại bang1 cho cùng số (xác định)
    assert tn.main(["bang1", "--settings", str(path), "--ma", "R"]) == 0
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


# ------------------------------------------------------------------------- trình dựng notebook

@pytest.fixture
def dest(tmp_path):
    folder = tmp_path / "ViGuard-thuc-nghiem" / Path(*tn.duong_dan(1, "R"))
    folder.mkdir(parents=True)
    return tmp_path / "ViGuard-thuc-nghiem", folder


def test_generator_writes_a_valid_notebook(dest):
    gen = _generator()
    root, folder = dest
    assert gen.main(["--bang", "1", "--ma", "R", "--dich", str(root)]) == 0
    path = folder / "B1-R.ipynb"
    nb = json.loads(path.read_text(encoding="utf-8"))
    ids = [c["id"] for c in nb["cells"]]
    assert len(ids) == len(set(ids)) and nb["cells"][0]["cell_type"] == "markdown" and "B1-R" in "".join(nb["cells"][0]["source"])
    code = [c for c in nb["cells"] if c["cell_type"] == "code"]
    for cell in code:
        ast.parse("".join(cell["source"]))
        assert cell["outputs"] == []
    order = ["tn-config", "tn-source", "tn-env", "tn-gpu", "tn-drive", "tn-corpus", "tn-gold", "tn-lock", "tn-du-doan", "tn-bang1", "tn-save"]
    positions = [ids.index(i) for i in order]
    assert positions == sorted(positions)
    text = "\n".join("".join(c["source"]) for c in code)
    assert 'RUN_ID = "thuc_nghiem_1"' in text and 'MA = "R"' in text and "BANG = 1" in text and "POLICY = {}" in text
    assert "1yxBkoMUZN-Scvbw1qGKNNAAF8q5b_MIT" in text and "10nAwUDnwoSxJvzAi2xsaewhoAc0QvkIE" in text
    assert "viguard-thuc-nghiem" in text and "preflight_ok" not in text and 'step("models")' not in text
    assert "nvidia-smi" in text and "torch.cuda.is_available" in text
    for flag in ("DROP_CUSTOM_XML", "SKIP_UNLABELED", "GOLD_REVIEWED", "OTHER_COMMENTS", "EXCLUDE"):
        assert flag in text
    from khoa_cau_hinh_lai import trang_thai
    assert repr(trang_thai()["tong"]) in text   # ghi tong của khóa engine
    source = next("".join(c["source"]) for c in code if c["id"] == "tn-source")
    sha = source.split('PAYLOAD_SHA256 = "')[1].split('"')[0]
    raw = base64.b64decode(source.split('PAYLOAD_B64 = "')[1].split('"')[0])
    assert hashlib.sha256(raw).hexdigest() == sha
    archive = zipfile.ZipFile(io.BytesIO(raw))
    for needed in ("eval/thuc_nghiem.py", "eval/kiem_dinh_b.py", "eval/khoa_cau_hinh_lai.py", "eval/cau_hinh_lai.khoa.json",
                   "eval/comment_sang_nhan.py", "eval/benchmark_drive.py", "scripts/mo_hinh.sha256", "scripts/tai_mo_hinh.py",
                   "constraints.txt"):
        assert needed in archive.namelist()
    manifest = json.loads(archive.read("embedded_manifest.json"))
    mine = (ROOT / "eval/thuc_nghiem.py").read_bytes().replace(b"\r\n", b"\n")
    assert manifest["files_sha256"]["eval/thuc_nghiem.py"] == hashlib.sha256(mine).hexdigest()


def test_generator_refuses_bad_requests(dest, tmp_path):
    gen = _generator()
    root, folder = dest
    with pytest.raises(SystemExit, match="chưa triển khai"):
        gen.main(["--bang", "1", "--ma", "A", "--dich", str(root)])
    with pytest.raises(SystemExit, match="Từ chối"):
        gen.main(["--bang", "1", "--ma", "Z", "--dich", str(root)])
    with pytest.raises(SystemExit, match="không tồn tại"):
        gen.main(["--bang", "1", "--ma", "R", "--dich", str(tmp_path / "go-sai")])
    assert not (tmp_path / "go-sai").exists() and not (folder / "B1-A.ipynb").exists()


def test_generator_refuses_mismatched_engine_lock(dest, monkeypatch):
    gen = _generator()
    root, folder = dest
    monkeypatch.setattr(gen.khoa_cau_hinh_lai, "trang_thai", lambda: {"trang_thai": "khong_khop", "khac": ["ma_nguon: x (đã sửa)"], "tong": "a"})
    with pytest.raises(SystemExit, match="KHÔNG KHỚP"):
        gen.main(["--bang", "1", "--ma", "R", "--dich", str(root)])
    assert not (folder / "B1-R.ipynb").exists()


def test_generator_does_not_overwrite_a_notebook_with_outputs(dest):
    gen = _generator()
    root, folder = dest
    gen.main(["--bang", "1", "--ma", "R", "--dich", str(root)])
    path = folder / "B1-R.ipynb"
    nb = json.loads(path.read_text(encoding="utf-8"))
    code_cell = next(c for c in nb["cells"] if c["cell_type"] == "code")
    code_cell["outputs"] = [{"output_type": "stream", "name": "stdout", "text": ["x"]}]
    path.write_text(json.dumps(nb), encoding="utf-8")
    with pytest.raises(SystemExit, match="ghi-de"):
        gen.main(["--bang", "1", "--ma", "R", "--dich", str(root)])
    assert gen.main(["--bang", "1", "--ma", "R", "--dich", str(root), "--ghi-de"]) == 0
