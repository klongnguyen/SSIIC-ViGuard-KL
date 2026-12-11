"""Test khóa cấu hình kiến trúc lai: dùng thư mục gốc giả trong tmp_path, không phụ thuộc engine/mô hình hiện tại có khớp khóa hay không."""
from __future__ import annotations

import json

import pytest

import khoa_cau_hinh_lai as k

SHA_A, SHA_B = "a" * 64, "b" * 64


def dung_goc(tmp_path, ma="x = 1\n"):
    (tmp_path / "engine" / "viguard_engine").mkdir(parents=True)
    (tmp_path / "engine" / "viguard_engine" / "a.py").write_text(ma, encoding="utf-8", newline="")
    (tmp_path / "engine" / "viguard_engine" / "__pycache__").mkdir()
    (tmp_path / "engine" / "viguard_engine" / "__pycache__" / "a.pyc.py").write_text("bo qua", encoding="utf-8")
    (tmp_path / "constraints.txt").write_text("pkg==1\n", encoding="utf-8", newline="")
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "mo_hinh.sha256").write_text(
        f"{SHA_A}  gliner_multi-v2.1/model.safetensors\n{SHA_B}  openmed-pii-vi/model.safetensors\n{SHA_A}  khac/x.bin\n",
        encoding="utf-8")
    (tmp_path / "scripts" / "tai_mo_hinh.py").write_text(
        'MODELS = [\n ("gliner_multi-v2.1", "u/g", "' + "1" * 40 + '", [], ""),\n ("openmed-pii-vi", "o/p", "' + "2" * 40 + '", [], ""),\n]\n',
        encoding="utf-8")
    return tmp_path


def test_crlf_and_lf_give_the_same_hash(tmp_path):
    lf = k.tinh_khoa(dung_goc(tmp_path / "lf", "a = 1\nb = 2\n"))
    crlf = k.tinh_khoa(dung_goc(tmp_path / "crlf", "a = 1\r\nb = 2\r\n"))
    assert lf["ma_nguon"] == crlf["ma_nguon"] and lf["tong"] == crlf["tong"]


def test_kiem_reports_the_changed_file_and_exit_code(tmp_path, capsys):
    goc, tep = dung_goc(tmp_path), tmp_path / "khoa.json"
    assert k.main(["--ghi", "--tep", str(tep), "--goc", str(goc)]) == 0
    assert k.main(["--kiem", "--tep", str(tep), "--goc", str(goc)]) == 0
    (goc / "engine" / "viguard_engine" / "a.py").write_text("x = 2\n", encoding="utf-8")
    (goc / "engine" / "viguard_engine" / "moi.py").write_text("y = 1\n", encoding="utf-8")
    capsys.readouterr()
    assert k.main(["--kiem", "--tep", str(tep), "--goc", str(goc)]) == 1
    out = capsys.readouterr().out
    assert "engine/viguard_engine/a.py (đã sửa)" in out and "engine/viguard_engine/moi.py (tệp mới)" in out
    assert "a.pyc.py" not in out


def test_model_hash_change_is_reported(tmp_path):
    goc, tep = dung_goc(tmp_path), tmp_path / "khoa.json"
    k.main(["--ghi", "--tep", str(tep), "--goc", str(goc)])
    sha = goc / "scripts" / "mo_hinh.sha256"
    sha.write_text(sha.read_text(encoding="utf-8").replace(SHA_B, "c" * 64), encoding="utf-8")
    tt = k.trang_thai(tep, goc)
    assert tt["trang_thai"] == "khong_khop" and tt["khac"] == ["mo_hinh.tep: openmed-pii-vi/model.safetensors"]


def test_hashed_part_has_no_time_and_missing_lock_is_reported(tmp_path):
    goc, tep = dung_goc(tmp_path), tmp_path / "khoa.json"
    assert k.trang_thai(tep, goc)["trang_thai"] == "chua_khoa" and k.main(["--kiem", "--tep", str(tep), "--goc", str(goc)]) == 1
    khoa = k.tinh_khoa(goc)
    assert set(khoa) == {"tham_so", "mo_hinh", "ma_nguon", "tong"}
    assert "ngay" not in json.dumps(khoa)
    assert k.tinh_khoa(goc) == khoa                     # xác định: chạy hai lần cho cùng kết quả
    k.main(["--ghi", "--tep", str(tep), "--goc", str(goc)])
    doc = json.loads(tep.read_text(encoding="utf-8"))
    assert doc["khoa"] == khoa and "ngay_khoa" in doc and "ghi_chu" in doc


def test_tham_so_come_from_engine_constants():
    ts = k.doc_tham_so()
    assert ts["san_ung_vien_gliner"] == 0.30 and ts["nguong_openmed"] == 0.5 and ts["che_do_gop_token_openmed"] == "first"
    assert ts["bang_nhan_openmed"]["FIRSTNAME"] == "HO_TEN"


def test_missing_model_lines_stop_with_a_message(tmp_path):
    goc = dung_goc(tmp_path)
    (goc / "scripts" / "mo_hinh.sha256").write_text(f"{SHA_A}  gliner_multi-v2.1/model.safetensors\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="openmed-pii-vi"):
        k.tinh_khoa(goc)


def test_do_lai_report_line_states_the_lock_status():
    import do_lai
    assert "khop" in do_lai.khoa_dong({"trang_thai": "khop", "tong": "ab" * 32, "khac": []})
    assert "chua_khoa" in do_lai.khoa_dong({"trang_thai": "chua_khoa", "tong": None, "khac": []})
    assert "a.py" in do_lai.khoa_dong({"trang_thai": "khong_khop", "tong": "x", "khac": ["ma_nguon: a.py (đã sửa)"]})
