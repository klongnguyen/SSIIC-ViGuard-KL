"""Khung thực nghiệm benchmark 8 bảng (mục VII, X của ViGuard_Prompt_Claude_Pro_v3_Benchmark.md).

Mỗi thực nghiệm có một thư mục riêng ngoài repo (`ViGuard-thuc-nghiem/<Bảng n - tên>/<Bn-mã - mô tả>/`) và một notebook
mang đúng mã. Mô-đun này gồm:
  1. BANG: nguồn duy nhất cho tên thư mục, tên tệp theo mã (trùng từng ký tự với cây thư mục đã tạo, chuẩn NFC).
  2. CAU_HINH: runner cho từng mã cấu hình. Hiện chỉ `R` (bộ luật ViGuard, không mô hình) có runner.
  3. CLI cho notebook, dùng lại nguyên các bước corpus, gold, lock của kiem_dinh_b.py:
       du-doan --ma R   chạy runner trên mọi tài liệu đã khóa, lưu dự đoán từng tài liệu (một lần mỗi mã, chạy tiếp được)
       bang1   --ma R   tính dòng Bảng 1 (khớp chặt, micro) kèm KTC 95%, ghi json/csv/manifest và gói dự đoán riêng tư
  4. luu_drive: đưa các tệp kết quả lên Drive đúng đường dẫn như cây cục bộ.

In ra chỉ có số đếm và chỉ số; ba tệp kết quả không chứa chữ tài liệu. Chữ nằm trong `_PRIVATE.zip` (không chia sẻ).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.metadata
import json
import platform
import sys
import time
import traceback
import unicodedata
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT / "eval"))

from benchmark_session import file_sha256, write_json  # noqa: E402

THU_MUC_GOC = "ViGuard-thuc-nghiem"
RUN_ID_CHUNG = "thuc_nghiem_1"
THU_MUC_PHIEN = "thuc_nghiem"          # thư mục con của run_dir chứa dự đoán và kết quả của các mã
THU_MUC_KET_QUA = "ket-qua"
KY_HIEU_KHONG_AP_DUNG = "N/A"


class ChuaTrienKhai(NotImplementedError):
    """Mã cấu hình đã khai báo nhưng chưa có runner."""


# --------------------------------------------------------------------------------------- tên thư mục

_CAU_HINH_1 = [
    ("A", "OpenMed"), ("B", "GLiNER"), ("C", "Presidio"), ("D", "OpenMed + Luật"), ("E", "GLiNER + Luật"),
    ("F", "Presidio + Luật (chờ chốt)"), ("G", "OpenMed + GLiNER"), ("Hp", "Kiến trúc lai OpenMed + GLiNER + Luật"),
    ("I", "OpenMed + GLiNER + Presidio + Luật (chờ chốt)"), ("R", "Chỉ dùng luật"),
]

BANG: dict[int, tuple[str, list[tuple[str, str]]]] = {
    1: ("Chất lượng nhận diện", _CAU_HINH_1),
    2: ("Bảo mật", _CAU_HINH_1),
    3: ("Hiệu năng", _CAU_HINH_1),
    4: ("Đóng góp thành phần", [
        ("K01", "OpenMed"), ("K02", "GLiNER"), ("K03", "Presidio"), ("K04", "Regex"), ("K05", "Kiểm tra hợp lệ"),
        ("K06", "Lọc ngữ cảnh"), ("K07", "Liên kết tên gọi"), ("K08", "Luật tiếng Việt"),
        ("K09", "Chính sách phòng ban"), ("K10", "Xử lý xung đột")]),
    5: ("Ma trận từng thực thể", [("A", "OpenMed"), ("B", "GLiNER"), ("C", "Presidio")]),
    6: ("Trước và sau luật", [
        ("A-D", "OpenMed sang OpenMed + Luật"), ("B-E", "GLiNER sang GLiNER + Luật"),
        ("C-F", "Presidio sang Presidio + Luật (chờ chốt)"), ("G-Hp", "Hai AI sang kiến trúc lai"),
        ("Hp-I", "Kiến trúc lai sang thêm Presidio (chờ chốt)")]),
    7: ("Năng lực theo loại thực thể", _CAU_HINH_1),
    8: ("Bổ trợ và phần còn thiếu", [
        ("AB", "Bổ trợ giữa OpenMed và GLiNER"), ("G-Hp", "Luật thay đổi gì từ G sang Hp"),
        ("Hp-I", "Giá trị thêm của Presidio (chờ chốt)"), ("Hp-sot", "Kiến trúc lai vẫn bỏ sót")]),
}


def _nfc(text):
    return unicodedata.normalize("NFC", text)


def mo_ta(bang, ma):
    if bang not in BANG:
        raise KeyError(f"Không có Bảng {bang}.")
    for code, desc in BANG[bang][1]:
        if code == ma:
            return desc
    raise KeyError(f"Bảng {bang} không có mã {ma!r}.")


def ma_day_du(bang, ma):
    """`B1-R` (dùng trong tên tệp và để gắn với dự đoán)."""
    mo_ta(bang, ma)
    return f"B{bang}-{ma}"


def duong_dan(bang, ma):
    """Đường dẫn tương đối của thư mục mã: ("Bảng 1 - Chất lượng nhận diện", "B1-R - Chỉ dùng luật")."""
    return (_nfc(f"Bảng {bang} - {BANG[bang][0]}"), _nfc(f"B{bang}-{ma} - {mo_ta(bang, ma)}"))


def ten_tep(bang, ma, hau_to):
    """Tên tệp theo mã, ví dụ ten_tep(1, "R", ".ipynb") = "B1-R.ipynb"; hau_to = "_ket-qua.json"..."""
    return ma_day_du(bang, ma) + hau_to


def thu_muc_bang():
    return [_nfc(f"Bảng {n} - {ten}") for n, (ten, _) in BANG.items()]


# --------------------------------------------------------------------------------------- cấu hình

def chay_R(text, policy):
    """R: bộ luật ViGuard đầy đủ, không mô hình (cùng phiên bản luật với E và Hp)."""
    from viguard_engine import detect

    return detect(text, dict(policy or {}), None)


CAU_HINH: dict[str, dict] = {code: {"mo_ta": desc, "runner": None} for code, desc in _CAU_HINH_1}
CAU_HINH["R"]["runner"] = chay_R


def lay_runner(ma):
    cfg = CAU_HINH.get(ma)
    if cfg is None or cfg["runner"] is None:
        raise ChuaTrienKhai(f"Mã {ma!r} chưa triển khai: chưa có runner nên không chạy gì.")
    return cfg["runner"]


# --------------------------------------------------------------------------------------- đọc/ghi

def _read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _kd():
    import kiem_dinh_b

    return kiem_dinh_b


def thu_muc_ma(run_dir, bang, ma):
    return Path(run_dir) / THU_MUC_PHIEN / ma_day_du(bang, ma)


def thu_muc_du_doan(run_dir, bang, ma):
    return thu_muc_ma(run_dir, bang, ma) / "du-doan"


def thu_muc_ket_qua(run_dir, bang, ma):
    return thu_muc_ma(run_dir, bang, ma) / THU_MUC_KET_QUA


def _doc_du_doan(folder, lock_sha256):
    """{id: bản ghi} của các dự đoán đã có; sai khóa thì dừng."""
    out = {}
    for path in sorted(Path(folder).glob("*.json")):
        record = _read(path)
        if record.get("lock_sha256") != lock_sha256:
            raise ValueError("Dự đoán đã có thuộc lần khóa khác (lock.json đã đổi). Muốn đo lại phải tạo RUN_ID mới.")
        out[record["id"]] = record
    return out


def _bam_nhan(entities, text):
    out = []
    for e in entities:
        if not 0 <= e.start < e.end <= len(text):
            raise ValueError("Dự đoán sai vị trí ký tự.")
        source = getattr(e, "source", None)
        out.append({"start": e.start, "end": e.end, "type": e.type, "score": float(e.score),
                    "source": getattr(source, "value", str(source) if source is not None else None)})
    return out


# --------------------------------------------------------------------------------------- dự đoán

def du_doan(settings, ma, bang=1):
    """Chạy runner của mã `ma` trên mọi tài liệu đã khóa (phương án A, văn bản gốc có dấu).

    Mỗi mã chỉ đo một lần trong một phiên: đủ dự đoán rồi thì bị chặn (đo lại = RUN_ID mới);
    dở dang thì chạy tiếp các tài liệu còn thiếu.
    """
    runner = lay_runner(ma)
    kd = _kd()
    run = Path(settings["run_dir"])
    entry = kd.read_lock(settings)
    docs = kd.read(run / "inputs.json")
    gold, hashes = kd.load_gold(run, docs)
    if hashes != entry["gold_sha256"]:
        raise ValueError("Nhãn đã đổi sau khi khóa.")
    lock_sha = file_sha256(run / "lock.json")
    folder = thu_muc_du_doan(run, bang, ma)
    folder.mkdir(parents=True, exist_ok=True)
    done = _doc_du_doan(folder, lock_sha)
    missing = [d for d in docs if d["id"] not in done]
    if not missing:
        raise FileExistsError(f"{ma_day_du(bang, ma)} đã đo đủ {len(docs)} tài liệu trong phiên này; không chạy lại. "
                              "Đo lại cần RUN_ID mới (và coi tập là đã lộ).")
    print(f"{ma_day_du(bang, ma)}: {len(done)} tài liệu đã có, chạy {len(missing)}/{len(docs)}.", flush=True)
    policy = entry["policy"]
    for i, d in enumerate(missing, 1):
        text = d["text"]
        start = time.perf_counter()
        entities = runner(text, policy)
        elapsed = time.perf_counter() - start
        pred = _bam_nhan(entities, text)
        write_json(folder / (d["id"] + ".json"), {
            "schema": 1, "ma": ma_day_du(bang, ma), "id": d["id"], "lock_sha256": lock_sha, "pred": pred,
            "elapsed_s": elapsed, "n_words": len(text.split())})
        print(f"[{ma_day_du(bang, ma)}] {len(done) + i}/{len(docs)} {d['id']}: {len(pred)} dự đoán, {elapsed:.3f}s", flush=True)
    print("HOÀN TẤT", ma_day_du(bang, ma), flush=True)


# --------------------------------------------------------------------------------------- Bảng 1

def tinh_bang1(records, repetitions=2000, seed=2026):
    """Dòng Bảng 1: khớp chặt (đúng đầu, cuối, loại; ghép một-một), micro trên mọi tài liệu.

    KTC 95%: bootstrap phân tầng theo nguồn, lấy mẫu theo họ mẫu (kiem_dinh_b.strat_bootstrap).
    Quy ước mẫu số 0 (như benchmark_stats.scores): Recall = null khi không có đáp án; Precision = null khi không có cả dự đoán
    lẫn đáp án, và 0,0 khi không có dự đoán nào nhưng có đáp án; F1, F2 = null khi không có cả dự đoán lẫn đáp án.
    """
    from benchmark_stats import aggregate, counts, scores

    kd = _kd()
    rows = [counts(r) for r in records]
    s = scores(aggregate(rows))
    ci = kd.strat_bootstrap(rows, [r["folder"] for r in records], repetitions, seed,
                            [r.get("family", r["id"]) for r in records], keys=("precision", "recall", "f1", "f2"))
    return {"tp": s["tp"], "fp": s["du_doan"] - s["tp"], "fn": s["dap_an"] - s["tp"],
            "precision": s["precision"], "recall": s["recall"], "f1": s["f1"], "f2": s["f2"],
            "n_du_doan": s["du_doan"], "n_dap_an": s["dap_an"],
            "ktc95": {k: {"thap": ci[k]["low"], "cao": ci[k]["high"], "so_luot_hop_le": ci[k]["valid_draws"]} for k in ci},
            "n_tai_lieu": len(records), "n_ho_mau": len({r.get("family", r["id"]) for r in records})}


def _so(value):
    return KY_HIEU_KHONG_AP_DUNG if value is None else f"{value:.6f}"


COT_CSV = ["Mã", "Phương án", "TP", "FP", "FN", "Precision", "Recall", "F1", "F2",
           "Precision KTC95 thấp", "Precision KTC95 cao", "Recall KTC95 thấp", "Recall KTC95 cao",
           "F1 KTC95 thấp", "F1 KTC95 cao", "F2 KTC95 thấp", "F2 KTC95 cao"]


def dong_csv(bang, ma, ket_qua):
    ci = ket_qua["ktc95"]
    row = [ma_day_du(bang, ma), mo_ta(bang, ma), ket_qua["tp"], ket_qua["fp"], ket_qua["fn"],
           _so(ket_qua["precision"]), _so(ket_qua["recall"]), _so(ket_qua["f1"]), _so(ket_qua["f2"])]
    for k in ("precision", "recall", "f1", "f2"):
        row += [_so(ci[k]["thap"]), _so(ci[k]["cao"])]
    return row


def _goi_thu_vien():
    out = {}
    for name in ("google-re2", "lxml", "pymupdf", "numpy", "scipy", "torch", "transformers", "gliner"):
        try:
            out[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            out[name] = "khong_cai"
    return out


def _gpu():
    try:
        import torch

        return torch.cuda.get_device_name(0) if torch.cuda.is_available() else None
    except Exception:  # noqa: BLE001  (không có torch hoặc CUDA: chỉ ghi None)
        return None


def _khoa_engine():
    import khoa_cau_hinh_lai as khoa

    try:
        return khoa.trang_thai()
    except Exception as exc:  # noqa: BLE001
        return {"trang_thai": "khong_doc_duoc", "khac": [], "tong": None, "loi": type(exc).__name__}


def tao_manifest(settings, entry, bang, ma, du_doan_hash, n_bo):
    kd = _kd()
    run = Path(settings["run_dir"])
    inventory = _read(run / "inventory.json")
    return {
        "schema": 1, "ma": ma_day_du(bang, ma), "phuong_an": mo_ta(bang, ma), "run_id": settings.get("run_id", RUN_ID_CHUNG),
        "tao_luc_utc": datetime.now(timezone.utc).isoformat(),
        "payload_sha256": settings["payload_sha256"],
        "khoa_engine": _khoa_engine(),
        "lock": {"sha256": file_sha256(run / "lock.json"), "epoch": entry["epoch"], "created_utc": entry["created_utc"],
                 "criteria_sha256": entry["criteria_sha256"], "split_sha256": entry["split_sha256"]},
        "nhan_sha256": kd.canonical_hash(entry["gold_sha256"]),
        "kiem_ke": {"sha256": file_sha256(run / "inventory.json"), "split_sha256": inventory.get("split_sha256"),
                    "n_tai_lieu": inventory.get("n_test", 0) + inventory.get("n_dev", 0),
                    "n_ho_mau": inventory.get("n_test_families", 0) + inventory.get("n_dev_families", 0),
                    "n_bo_thieu_nhan": n_bo},
        "du_doan_sha256": du_doan_hash, "policy": entry["policy"],
        "cau_hinh": {"seed": entry["seed"], "bootstrap": entry["bootstrap"], "plan": entry["plan"],
                     "drop_custom_xml": settings.get("drop_custom_xml"), "skip_unlabeled": settings.get("skip_unlabeled"),
                     "gold_reviewed": settings.get("gold_reviewed"), "other_comments": settings.get("other_comments"),
                     "n_exclude": len(settings.get("exclude", [])), "n_negatives": len(settings.get("negatives", []))},
        "thiet_bi": {"device_khai_bao": settings.get("device"), "gpu": _gpu(), "python": platform.python_version(),
                     "he_dieu_hanh": platform.system(), "thu_vien": _goi_thu_vien()},
    }


def _ghi_csv(path, header, row):
    with Path(path).open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerow(row)


def bang1(settings, ma, bang=1):
    """Đọc dự đoán đã lưu, tính dòng Bảng 1 và ghi ba tệp kết quả + gói dự đoán riêng tư. Chạy lại cho cùng kết quả."""
    lay_runner(ma)
    kd = _kd()
    run = Path(settings["run_dir"])
    entry = kd.read_lock(settings)
    docs = kd.read(run / "inputs.json")
    gold, hashes = kd.load_gold(run, docs)
    if hashes != entry["gold_sha256"]:
        raise ValueError("Nhãn đã đổi sau khi khóa.")
    saved = _doc_du_doan(thu_muc_du_doan(run, bang, ma), file_sha256(run / "lock.json"))
    thieu = [d["id"] for d in docs if d["id"] not in saved]
    if thieu:
        raise ValueError(f"Chưa đủ dự đoán ({len(thieu)}/{len(docs)} tài liệu thiếu). Chạy du-doan trước.")
    records = [{"id": d["id"], "folder": d["folder"], "family": d["family"], "text": d["text"], "gold": gold[d["id"]],
                "pred": saved[d["id"]]["pred"], "elapsed_s": saved[d["id"]]["elapsed_s"], "n_words": saved[d["id"]]["n_words"]}
               for d in sorted(docs, key=lambda x: x["id"])]
    ket_qua = tinh_bang1(records, entry["bootstrap"], entry["seed"])
    bo = run / "bo_qua_thieu_nhan.json"
    n_bo = len(_read(bo)) if bo.exists() else 0
    giay = sum(r["elapsed_s"] for r in records)
    tu = max(1, sum(r["n_words"] for r in records))
    du_doan_hash = kd.canonical_hash([[r["id"], [(p["start"], p["end"], p["type"]) for p in r["pred"]]] for r in records])
    ket_qua_json = {
        "schema": 1, "ma": ma_day_du(bang, ma), "phuong_an": mo_ta(bang, ma), "bang": bang,
        "so_khop": "chặt: đúng đầu, cuối, loại; ghép một-một; micro trên mọi tài liệu",
        "n_tai_lieu": ket_qua["n_tai_lieu"], "n_thuc_the_dap_an": ket_qua["n_dap_an"], "n_ho_mau": ket_qua["n_ho_mau"],
        "n_tai_lieu_bo_thieu_nhan": n_bo, "n_du_doan": ket_qua["n_du_doan"],
        "tp": ket_qua["tp"], "fp": ket_qua["fp"], "fn": ket_qua["fn"],
        "precision": ket_qua["precision"], "recall": ket_qua["recall"], "f1": ket_qua["f1"], "f2": ket_qua["f2"],
        "ktc95": ket_qua["ktc95"],
        "ktc95_cach_tinh": f"bootstrap phân tầng theo nguồn, lấy mẫu theo họ mẫu, {entry['bootstrap']} lượt, seed {entry['seed']}",
        "quy_uoc_mau_so_0": ("Recall null khi không có đáp án; Precision null khi không có cả dự đoán lẫn đáp án, "
                             "0,0 khi không có dự đoán nào nhưng có đáp án; F1, F2 null khi không có cả dự đoán lẫn đáp án. "
                             "Trong CSV null ghi là N/A."),
        "thoi_gian": {"tong_giay": giay, "ms_tren_tu": 1000 * giay / tu},
        "ghi_chu": "Dữ liệu đã dùng ở đợt kiểm định 10/12: số này là thăm dò, không phải CK07g.",
    }
    out = thu_muc_ket_qua(run, bang, ma)
    out.mkdir(parents=True, exist_ok=True)
    write_json(out / ten_tep(bang, ma, "_ket-qua.json"), ket_qua_json)
    _ghi_csv(out / ten_tep(bang, ma, "_ket-qua.csv"), COT_CSV, dong_csv(bang, ma, ket_qua))
    write_json(out / ten_tep(bang, ma, "_manifest.json"), tao_manifest(settings, entry, bang, ma, du_doan_hash, n_bo))
    private = out / ten_tep(bang, ma, "_du-doan_PRIVATE.zip")
    with zipfile.ZipFile(private, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(ten_tep(bang, ma, "_du-doan.json"), json.dumps(records, ensure_ascii=False))
    print(f"\nBảng 1 · {ma_day_du(bang, ma)} · {mo_ta(bang, ma)} · {ket_qua['n_tai_lieu']} tài liệu, "
          f"{ket_qua['n_dap_an']} thực thể đáp án, {ket_qua['n_ho_mau']} họ mẫu, bỏ thiếu nhãn {n_bo}")
    print("  ".join(COT_CSV[:9]))
    print("  ".join(str(x) for x in dong_csv(bang, ma, ket_qua)[:9]))
    ci = ket_qua["ktc95"]
    print("KTC 95%: " + "; ".join(f"{k} {_so(ci[k]['thap'])}–{_so(ci[k]['cao'])}" for k in ("precision", "recall", "f1", "f2")))
    print("Đã ghi:", out, flush=True)
    return ket_qua_json


# --------------------------------------------------------------------------------------- Drive

def luu_drive(service, parent_id, bang, ma, run_id, thu_muc_nguon, *, media_factory=None):
    """Tải bốn tệp kết quả của mã lên `<parent>/ViGuard-thuc-nghiem/<bảng>/<mã>/<run_id>/`, kiểm MD5.

    Chỉ thêm hoặc cập nhật tệp cùng tên trong thư mục của phiên; không đổi quyền, không di chuyển hay xóa. Chạy lại không nhân bản.
    """
    from benchmark_drive import FOLDER, _find, ensure_folder

    if media_factory is None:
        from googleapiclient.http import MediaFileUpload
        media_factory = lambda p: MediaFileUpload(str(p), resumable=True)  # noqa: E731
    parent = service.files().get(fileId=parent_id, fields="id,name,mimeType,capabilities(canAddChildren)",
                                 supportsAllDrives=True).execute()
    if parent["mimeType"] != FOLDER or not parent.get("capabilities", {}).get("canAddChildren"):
        raise PermissionError("Tài khoản Colab cần quyền thêm tệp vào thư mục Drive được chỉ định.")
    thu_muc_nguon = Path(thu_muc_nguon)
    files = [thu_muc_nguon / ten_tep(bang, ma, h) for h in ("_ket-qua.json", "_ket-qua.csv", "_manifest.json", "_du-doan_PRIVATE.zip")]
    absent = [f.name for f in files if not f.is_file()]
    if absent:
        raise FileNotFoundError("Chưa có tệp kết quả: " + ", ".join(absent) + ". Chạy bước bang1 trước.")
    bang_dir, ma_dir = duong_dan(bang, ma)
    folder = parent_id
    for name in (THU_MUC_GOC, bang_dir, ma_dir, run_id):
        folder = ensure_folder(service, folder, name)
    uploaded = []
    for path in files:
        existing = _find(service, folder, path.name)
        if existing and existing["mimeType"] == FOLDER:
            raise ValueError(f"Tên tệp trùng thư mục trên Drive: {path.name}")
        params = {"media_body": media_factory(path), "fields": "id,md5Checksum", "supportsAllDrives": True}
        if existing:
            response = service.files().update(fileId=existing["id"], **params).execute()
        else:
            response = service.files().create(body={"name": path.name, "parents": [folder]}, **params).execute()
        digest = hashlib.md5(path.read_bytes()).hexdigest()
        if response.get("md5Checksum") != digest:
            raise IOError(f"Chưa xác nhận được checksum sau khi tải: {path.name}")
        uploaded.append({"name": path.name, "id": response["id"], "md5": digest})
        print(f"Drive: {path.name} ✓", flush=True)
    return {"folder_id": folder, "url": f"https://drive.google.com/drive/folders/{folder}",
            "path": "/".join((THU_MUC_GOC, bang_dir, ma_dir, run_id)), "files": uploaded}


# --------------------------------------------------------------------------------------- CLI

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("step", choices=["du-doan", "bang1"])
    ap.add_argument("--settings", type=Path, required=True)
    ap.add_argument("--ma", required=True)
    ap.add_argument("--bang", type=int)
    args = ap.parse_args(argv)
    settings = _read(args.settings)
    bang = args.bang or settings.get("bang", 1)
    try:
        if args.step == "du-doan":
            du_doan(settings, args.ma, bang)
        else:
            bang1(settings, args.ma, bang)
    except Exception as error:  # noqa: BLE001
        log = Path(settings["work"]) / "private_last_error.txt"
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text(traceback.format_exc(), encoding="utf-8")
        shown = isinstance(error, (ChuaTrienKhai, ValueError, FileExistsError, FileNotFoundError, KeyError))
        print("DỪNG:", type(error).__name__, "·", error if shown else "", flush=True)
        print("Chi tiết kỹ thuật ở", log, "(không gửi log dữ liệu cho agent; chỉ báo tên bước và loại lỗi).", flush=True)
        return 1
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
