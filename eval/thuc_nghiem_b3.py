"""Bảng 3 (Hiệu năng, đo trên CPU): thời gian nạp, xử lý lần đầu (cold) và các lần sau (warm), RAM, CPU, thời gian theo bước.

Văn bản và đáp án lấy từ gói dự đoán của Bảng 1 (`B1-<mã>_du-doan_PRIVATE.zip` + manifest, kiểm bằng hàm của Bảng 2, 7); không tải lại dữ
liệu, không đọc lại nhãn. Mỗi mã (R, A, B, C, D, E, G, Hp) chạy đúng runner của Bảng 1 nhưng ÉP CPU, trong MỘT TIẾN TRÌNH CON riêng
(lần lượt, không song song) để thời gian nạp và RAM đỉnh không lẫn nhau. Trước khi đo, bước `lam-nong` đọc qua mọi tệp mô hình một lần để
mọi mã đo khi tệp đã nằm trong bộ nhớ đệm của hệ điều hành. Cố định số luồng như nhau cho mọi mã; chế độ không mạng (HF offline).

Dùng:
    python eval/thuc_nghiem_b3.py chuan-bi --settings s.json    kiểm nguồn, ghi tài liệu và số liệu Bảng 1 (trong thư mục làm việc, PRIVATE)
    python eval/thuc_nghiem_b3.py lam-nong --settings s.json    đọc qua tệp mô hình một lần
    python eval/thuc_nghiem_b3.py do --settings s.json          mỗi mã một tiến trình con (có thể --ma R,A --lam-lai)
    python eval/thuc_nghiem_b3.py tinh --settings s.json        gom kết quả, ghi tệp từng mã, bảng tổng hợp, bảng theo bước, zip
    python eval/thuc_nghiem_b3.py chay-ma --ma R --settings s.json   (tiến trình con, do `do` gọi)
Tệp kết quả không có chữ tài liệu và không có id gốc; không có tệp PRIVATE mới. Mô-đun này chỉ nạp engine khi chạy.
"""
from __future__ import annotations

import argparse
import importlib
import json
import os
import platform
import statistics
import subprocess
import sys
import time
import traceback
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT / "eval"))

import thuc_nghiem as tn  # noqa: E402
import thuc_nghiem_b2_b7 as tb  # noqa: E402
from benchmark_session import write_json  # noqa: E402
from benchmark_stats import aggregate, counts, scores  # noqa: E402
from thuc_nghiem_thay_tam import ThayTam, module_engine  # noqa: E402

KiemTraLoi = tb.KiemTraLoi
BANG = 3
KY_HIEU_KHONG_AP_DUNG = tn.KY_HIEU_KHONG_AP_DUNG
SO_LUOT_WARM_MAC_DINH = 1
THU_MUC_TIEN_TRINH = "b3_tien_trinh"
TEP_TAI_LIEU = "b3_tai_lieu_PRIVATE.json"        # văn bản + đáp án: nằm trong thư mục làm việc của kernel, không bao giờ vào kết quả
TEP_NGUON = "b3_nguon.json"                      # băm và TP/FP/FN của Bảng 1 theo mã (không có chữ)
TEP_LAM_NONG = "b3_lam_nong.json"
_T_NAP_MODULE = time.perf_counter()

# Tài nguyên mỗi mã cần. G suy ra từ A và B ở Bảng 1; ở Bảng 3 G chạy CẢ HAI mô hình rồi hợp (chi phí thật của G).
TAI_NGUYEN = {**tn.CAN_TAI_NGUYEN, "G": ("gliner", "openmed")}
BUOC = ("luat", "gliner", "openmed", "gom_chon_dinh_tuyen", "w1_lan_che")
TEN_BUOC = {"luat": "Luật (_rule_entities)", "gliner": "GLiNER (lời gọi mô hình)", "openmed": "OpenMed (lời gọi mô hình)",
            "gom_chon_dinh_tuyen": "Gom + chọn + định tuyến (gom_cum, chon, dinh_tuyen)",
            "w1_lan_che": "W1 + lan che (_link_and_propagate)", "con_lai": "Phần còn lại (tổng − các bước trên)"}
MA_CO_BUOC = ("R", "D", "E", "Hp")
BUOC_THEO_MA = {"R": ("luat", "w1_lan_che"), "E": ("luat", "gliner", "w1_lan_che"),
                "D": ("luat", "openmed", "gom_chon_dinh_tuyen", "w1_lan_che"), "Hp": BUOC}

DINH_NGHIA_B3 = {
    "pham_vi": ("Mỗi mã chạy đúng runner của Bảng 1 trên CPU (ép CUDA_VISIBLE_DEVICES rỗng, không dùng BocThietBi), trên đúng 49 tài liệu của "
                "Bảng 1 (văn bản lấy từ gói dự đoán Bảng 1). Notebook in cảnh báo nếu runtime có GPU (vẫn đo trên CPU)."),
    "co_lap": ("Mỗi mã một tiến trình con riêng, lần lượt, không song song. Bước làm nóng đĩa đọc qua mọi tệp mô hình một lần trước khi đo, "
               "nên mọi mã đo khi tệp đã ở bộ nhớ đệm của hệ điều hành: thời gian nạp KHÔNG gồm đọc đĩa lạnh. Số luồng cố định bằng nhau cho mọi "
               "mã (torch.set_num_threads, OMP_NUM_THREADS, MKL_NUM_THREADS). Chế độ không mạng (HF_HUB_OFFLINE=1, TRANSFORMERS_OFFLINE=1)."),
    "nap": ("nap_s = từ đầu tiến trình tới khi mô hình của mã đã nạp xong, TRỪ thời gian kiểm toàn vẹn (kiem_toan_ven_s: SHA-256 các tệp "
            "mô hình và mã, lặp ở mỗi tiến trình con theo preflight, không phải việc của người dùng cuối). nap_tho_s = chưa trừ. Tách theo từng "
            "mô hình: import_s (import thư viện nặng; mô hình nạp trước gánh phần import torch/transformers dùng chung) và nap_mo_hinh_s "
            "(tạo mô hình + khởi động bằng một câu tổng hợp, như Bảng 1). R không có mô hình."),
    "cold": ("cold_s = thời gian xử lý tài liệu ĐẦU TIÊN (id nhỏ nhất) ngay sau khi nạp xong. Mô hình đã khởi động bằng câu tổng hợp lúc "
             "nạp, nên cold_s là lần xử lý văn bản thật đầu tiên chứ không gồm khởi tạo lười của mô hình."),
    "warm": ("Sau cold, chạy hết các tài liệu SO_LUOT_WARM lượt (mặc định 1). Trung vị, trung bình, p90 tính trên mọi phép đo từng tài liệu "
             "của mọi lượt; tong_giay_moi_luot = trung bình tổng thời gian một lượt; giay_tren_1000_tu = tong_giay_moi_luot / tổng số từ × 1000 "
             "(số từ = len(text.split()) như Bảng 1); tai_lieu_tren_phut = số tài liệu / tong_giay_moi_luot × 60."),
    "ram": ("Linux: resource.getrusage(RUSAGE_SELF).ru_maxrss (KB chia 1024 ra MB) là RAM ĐỈNH của tiến trình; trên máy không có resource "
            "(Windows, chỉ khi chạy thử) dùng psutil peak_wset. RAM sau nạp = RSS hiện tại ngay sau khi nạp xong mô hình. Cả hai gồm cả "
            "thông dịch Python và thư viện đã import; dòng R (không mô hình) cho biết mức nền."),
    "cpu": ("CPU (%) = process_time (tổng CPU mọi luồng của tiến trình) / thời gian thực của pha warm × 100; có thể > 100% khi đa luồng."),
    "theo_buoc": ("Chỉ R, D, E, Hp. Cộng dồn thời gian các lời gọi bọc tạm thuộc tính module (không sửa engine): luật (_rule_entities), GLiNER "
                  "và OpenMed (chỉ lời gọi mô hình thô predict/predict_words, không gồm tiền/hậu xử lý), gom + chọn + định tuyến, W1 + lan "
                  "che (_link_and_propagate; detect_hybrid gọi hai lần: một lần cho kết quả, một lần để bảo đảm chứa phần cũ, cả hai được tính). "
                  "Phần còn lại = tổng − các bước (gồm tiền/hậu xử lý mô hình, làm sạch, tách số định danh, bảo đảm chứa phần cũ). Số liệu "
                  "là trung bình mỗi lượt warm. Bọc không đổi kết quả (có test)."),
    "kiem_ket_qua": ("Kết quả CPU của lượt warm đầu được chấm như Bảng 1 (TP/FP/FN, F2) và băm dự đoán so với du_doan_sha256 trong manifest "
                     "Bảng 1 của mã: khop_bang_1. Không dừng nếu khác (Bảng 1 chạy OpenMed trên GPU); ghi chênh TP/FP. Dự đoán CPU không lưu."),
    "g": ("G ở Bảng 1 suy ra từ dự đoán đã lưu của A và B nên không có thời gian riêng. Ở Bảng 3, G chạy CẢ OpenMed và GLiNER rồi hợp "
          "(chay_A, chay_B, chay_G): thời gian là tổng A + B + hợp, RAM gồm cả hai mô hình."),
    "c": ("C nạp cả Presidio tiếng Việt và Presidio mặc định như Bảng 1 (RAM gồm cả hai); thời gian xử lý chỉ tính Presidio tiếng Việt "
          "(elapsed_s của runner), thời gian Presidio mặc định ghi riêng."),
}
GHI_CHU_DU_LIEU = ("Dữ liệu đã dùng ở đợt kiểm định 10/12: số chất lượng là thăm dò, không phải CK07g. Hiệu năng phụ thuộc phần cứng "
                   "(xem manifest); chỉ so sánh các mã trong cùng một lần chạy.")


# --------------------------------------------------------------------------------------- môi trường, đo RAM

def so_luong_mac_dinh():
    return os.cpu_count() or 1


def moi_truong_cpu(settings):
    """Biến môi trường cho tiến trình con: ép CPU, cố định số luồng, không mạng."""
    n = str(settings.get("so_luong") or so_luong_mac_dinh())
    env = {"CUDA_VISIBLE_DEVICES": "", "OMP_NUM_THREADS": n, "MKL_NUM_THREADS": n, "HF_HUB_OFFLINE": "1",
           "TRANSFORMERS_OFFLINE": "1", "TOKENIZERS_PARALLELISM": "false"}
    if settings.get("model_root"):
        env["HF_HUB_CACHE"] = str(Path(settings["model_root"]) / "hf-cache")
    return env


def rss_hien_tai_mb():
    try:
        import psutil

        return psutil.Process().memory_info().rss / 1048576
    except Exception:  # noqa: BLE001
        pass
    try:
        for line in Path("/proc/self/status").read_text().splitlines():
            if line.startswith("VmRSS:"):
                return int(line.split()[1]) / 1024
    except OSError:
        pass
    return None


def rss_dinh_mb():
    """(RAM đỉnh MB hoặc None, cách đo)."""
    try:
        import resource
    except ImportError:
        resource = None
    if resource is not None:
        chia = 1048576 if sys.platform == "darwin" else 1024
        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / chia, "resource.getrusage(RUSAGE_SELF).ru_maxrss (KB → MB)"
    try:
        import psutil

        peak = getattr(psutil.Process().memory_info(), "peak_wset", None)
        if peak:
            return peak / 1048576, "psutil memory_info().peak_wset (không có module resource: Windows)"
    except Exception:  # noqa: BLE001
        pass
    return None, "không đo được (không có resource, không có psutil peak_wset)"


def ten_cpu():
    try:
        for line in Path("/proc/cpuinfo").read_text(encoding="utf-8", errors="replace").splitlines():
            if line.lower().startswith("model name"):
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or "không rõ"


def ram_may_mb():
    try:
        import psutil

        return psutil.virtual_memory().total / 1048576
    except Exception:  # noqa: BLE001
        pass
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemTotal:"):
                return int(line.split()[1]) / 1024
    except OSError:
        pass
    return None


def thong_tin_may(so_luong):
    return {"cpu": ten_cpu(), "so_loi_logic": os.cpu_count(), "ram_may_mb": ram_may_mb(), "he_dieu_hanh": platform.platform(),
            "python": platform.python_version(), "so_luong_cau_hinh": so_luong,
            "thu_vien": tn._phien_ban("torch", "transformers", "gliner", "presidio-analyzer", "spacy", "en_core_web_lg", "psutil")}


def giay_tu_dau_tien_trinh():
    try:
        import psutil

        return max(0.0, time.time() - psutil.Process().create_time())
    except Exception:  # noqa: BLE001
        return time.perf_counter() - _T_NAP_MODULE


def _dat_luong_torch(n):
    torch = sys.modules.get("torch")
    if torch is not None:
        torch.set_num_threads(n)


def nhap_that(ten, so_luong):
    """Import thư viện nặng của một tài nguyên (đo riêng khỏi lúc tạo mô hình). Trả về khi đã import xong."""
    if ten == "gliner":
        import torch

        torch.set_num_threads(so_luong)
        from gliner import GLiNER  # noqa: F401
    elif ten == "openmed":
        import torch

        torch.set_num_threads(so_luong)
        from transformers import AutoModelForTokenClassification, AutoTokenizer  # noqa: F401
    elif ten == "presidio":
        import presidio_analyzer  # noqa: F401
        import spacy  # noqa: F401
        _dat_luong_torch(so_luong)


# --------------------------------------------------------------------------------------- làm nóng đĩa

def tep_can_doc(settings, ma_list):
    """Các tệp mô hình mà các mã trong `ma_list` sẽ nạp (chỉ tệp, không đọc nội dung ở đây)."""
    models = Path(settings["model_root"])
    can = {t for ma in ma_list for t in TAI_NGUYEN.get(ma, ())}
    thu_muc = []
    if "gliner" in can:
        thu_muc += [models / "gliner_multi-v2.1", models / "hf-cache"]
    if "openmed" in can:
        thu_muc.append(models / "openmed-pii-vi")
    if "presidio" in can:
        try:
            import importlib.util

            spec = importlib.util.find_spec("en_core_web_lg")
            if spec and spec.submodule_search_locations:
                thu_muc.append(Path(next(iter(spec.submodule_search_locations))))
        except (ImportError, ValueError):
            pass
    files = []
    for folder in thu_muc:
        if folder.is_dir():
            files += sorted(p for p in folder.rglob("*") if p.is_file())
    return files, [str(d.name) for d in thu_muc if d.is_dir()]


def lam_nong(settings, ma_list):
    """Đọc qua mọi tệp mô hình một lần (bỏ dữ liệu đọc). Ghi `b3_lam_nong.json` (không có chữ)."""
    files, thu_muc = tep_can_doc(settings, ma_list)
    start, tong = time.perf_counter(), 0
    for path in files:
        with path.open("rb") as stream:
            while block := stream.read(8 * 1024 * 1024):
                tong += len(block)
    ket = {"so_tep": len(files), "so_byte": tong, "giay": time.perf_counter() - start, "thu_muc": thu_muc,
           "ghi_chu": "đã đọc qua mọi tệp mô hình một lần trước khi đo; các mã đo khi tệp đã ở bộ nhớ đệm của hệ điều hành (không bảo đảm tuyệt đối)."}
    Path(settings["work"]).mkdir(parents=True, exist_ok=True)
    write_json(Path(settings["work"]) / TEP_LAM_NONG, ket)
    print(f"LÀM NÓNG ĐĨA: {ket['so_tep']} tệp, {tong / 1048576:.0f} MB, {ket['giay']:.1f} s.", flush=True)
    return ket


# --------------------------------------------------------------------------------------- chuẩn bị (kiểm nguồn)

def chi_so_chat(records):
    """TP/FP/FN, P, R, F1, F2 khớp chặt, loại ngoài 14 mã bị bỏ (như Bảng 1)."""
    codes = set(tb.NHAN_14)
    nhan = [{**r, "pred": [p for p in r["pred"] if p["type"] in codes]} for r in records]
    s = scores(aggregate([counts(r) for r in nhan]))
    return {"tp": s["tp"], "fp": s["du_doan"] - s["tp"], "fn": s["dap_an"] - s["tp"], "precision": s["precision"], "recall": s["recall"],
            "f1": s["f1"], "f2": s["f2"], "n_du_doan": s["du_doan"]}


def kiem_khoa_engine(nguon, khoa=None):
    khoa = khoa or tn._khoa_engine()
    tong_b1 = {(nguon[m]["manifest"].get("khoa_engine") or {}).get("tong") for m in nguon}
    if khoa.get("trang_thai") != "khop":
        raise KiemTraLoi(f"Khóa cấu hình engine hiện tại không khớp ({khoa.get('trang_thai')}); dừng, chưa đo gì.")
    if tong_b1 != {khoa.get("tong")}:
        raise KiemTraLoi("Khóa engine hiện tại khác khóa trong manifest Bảng 1; dừng, chưa đo gì.")
    return khoa


def chuan_bi(settings):
    """Kiểm nguồn Bảng 1 (hàm của Bảng 2, 7) và khóa engine; ghi tài liệu (PRIVATE, trong thư mục làm việc) và số liệu Bảng 1 theo mã."""
    ma_list = tb.ma_hop_le(settings["ma_list"])
    nguon, bao_cao = tb.kiem({**settings, "bang": BANG, "ma_list": ma_list})
    kiem_khoa_engine(nguon)
    work = Path(settings["work"])
    work.mkdir(parents=True, exist_ok=True)
    tham_chieu = sorted(nguon[ma_list[0]]["records"], key=lambda r: r["id"])
    docs = [{k: r[k] for k in ("id", "folder", "family", "text", "gold")} for r in tham_chieu]
    write_json(work / TEP_TAI_LIEU, docs)
    policy = nguon[ma_list[0]]["manifest"].get("policy") or {}
    theo_ma = {ma: {**chi_so_chat(nguon[ma]["records"]), "du_doan_sha256": nguon[ma]["manifest"].get("du_doan_sha256"),
                    "khoa_engine_tong": (nguon[ma]["manifest"].get("khoa_engine") or {}).get("tong")} for ma in ma_list}
    write_json(work / TEP_NGUON, {"policy": policy, "n_tai_lieu": len(docs), "ma": theo_ma,
                                  "nguon_run_id": settings.get("nguon_run_id"), "khoa_engine_tong": bao_cao["giua_cac_ma"]["khoa_engine_tong"]})
    print(f"KIỂM NGUỒN QUA; KHÓA ENGINE KHỚP. {len(docs)} tài liệu, {sum(len(d['text'].split()) for d in docs)} từ; "
          f"mã: {', '.join(ma_list)}.", flush=True)
    return nguon, bao_cao


# --------------------------------------------------------------------------------------- bấm giờ theo bước

class BoGio:
    """Cộng dồn thời gian và số lời gọi theo bước; không đổi kết quả của hàm được bọc."""

    def __init__(self):
        self.giay = {b: 0.0 for b in BUOC}
        self.so_goi = {b: 0 for b in BUOC}

    def dat_lai(self):
        for b in BUOC:
            self.giay[b], self.so_goi[b] = 0.0, 0

    def boc(self, buoc, ham):
        def bao(*args, **kwargs):
            start = time.perf_counter()
            try:
                return ham(*args, **kwargs)
            finally:
                self.giay[buoc] += time.perf_counter() - start
                self.so_goi[buoc] += 1
        return bao


class _DoGio:
    def __init__(self, model, bo, buoc, ten_ham):
        self._model, self._bo = model, bo
        setattr(self, ten_ham, bo.boc(buoc, getattr(model, ten_ham)))

    def __getattr__(self, name):
        return getattr(self.__dict__["_model"], name)


class MoHinhDoGio:
    """Bọc quanh MoHinh: gliner() và openmed() trả proxy bấm giờ lời gọi mô hình thô; mọi thuộc tính khác đi thẳng tới `mh`."""

    def __init__(self, mh, bo):
        self._mh, self._bo, self._proxy = mh, bo, {}

    def gliner(self):
        if "gliner" not in self._proxy:
            self._proxy["gliner"] = _DoGio(self._mh.gliner(), self._bo, "gliner", "predict")
        return self._proxy["gliner"]

    def openmed(self):
        if "openmed" not in self._proxy:
            self._proxy["openmed"] = _DoGio(self._mh.openmed(), self._bo, "openmed", "predict_words")
        return self._proxy["openmed"]

    def __getattr__(self, name):
        return getattr(self.__dict__["_mh"], name)


def thay_do_gio(bo, ma):
    """Phép thay tạm (cho ThayTam) bọc các bước của engine để bấm giờ; theo mã (R, D, E, Hp)."""
    detect = module_engine("detect")
    thay = [(detect, "_rule_entities", lambda goc: bo.boc("luat", goc)),
            (detect, "_link_and_propagate", lambda goc: bo.boc("w1_lan_che", goc))]
    if ma in ("D", "Hp"):
        for ten_module, ten in (("fusion", "gom_cum"), ("chon_ket_qua", "chon"), ("dinh_tuyen", "dinh_tuyen")):
            thay.append((module_engine(ten_module), ten, lambda goc: bo.boc("gom_chon_dinh_tuyen", goc)))
    return thay


# --------------------------------------------------------------------------------------- tiến trình con

def _chay_mot(ma, text, policy, mh):
    if ma == "G":
        pa = tn.chay_A(text, policy, mh)
        pb = tn.chay_B(text, policy, mh)
        return {"pred": tn.chay_G(pa, pb)}
    return tn._ket_qua_tai_lieu(ma, text, policy, mh)


def do_tai_lieu(ma, text, policy, mh):
    """(giây, kết quả) của một tài liệu; C chỉ tính phần Presidio tiếng Việt (elapsed_s của runner)."""
    mh.dong_bo(ma)
    start = time.perf_counter()
    ket_qua = _chay_mot(ma, text, policy, mh)
    mh.dong_bo(ma)
    giay = time.perf_counter() - start
    return ket_qua.pop("elapsed_s", giay), ket_qua


def tao_mo_hinh_cpu(settings):
    """Mô hình thật chạy CPU. `nha_may_mo_hinh` ("mô_đun:hàm") chỉ dùng cho test để thay mô hình giả; notebook không đặt."""
    nha_may = settings.get("nha_may_mo_hinh")
    if nha_may:
        ten_module, ten_ham = nha_may.split(":")
        return getattr(importlib.import_module(ten_module), ten_ham)(settings)
    return tn.tao_mo_hinh({**settings, "device": "cpu"})


def doc_tai_lieu(settings):
    path = Path(settings["work"]) / TEP_TAI_LIEU
    if not path.is_file():
        raise FileNotFoundError("Chưa có tài liệu của Bảng 1: chạy bước chuan-bi trước.")
    return json.loads(path.read_text(encoding="utf-8"))


def _tu(docs):
    return sum(len(d["text"].split()) for d in docs)


def chay_ma(settings, ma, mh=None, *, nhap=None, dat_env=True, tu_dau_tien_trinh=True):
    """Đo một mã (chạy trong tiến trình con). Ghi `<run_dir>/b3_tien_trinh/<mã>.json` và trả dict kết quả (không có chữ tài liệu)."""
    tn.mo_ta(BANG, ma)
    if ma in tn.CHO_CHOT:
        raise tn.ChuaTrienKhai(f"Mã {ma!r} chờ trưởng nhóm chốt: không đo.")
    t_bat_dau = time.perf_counter()
    giay_tu_dau = (lambda: giay_tu_dau_tien_trinh()) if tu_dau_tien_trinh else (lambda: time.perf_counter() - t_bat_dau)
    so_luong = int(settings.get("so_luong") or so_luong_mac_dinh())
    so_luot = int(settings.get("so_luot_warm") or SO_LUOT_WARM_MAC_DINH)
    if dat_env:
        os.environ.update(moi_truong_cpu(settings))
    docs = sorted(doc_tai_lieu(settings), key=lambda d: d["id"])
    nguon = json.loads((Path(settings["work"]) / TEP_NGUON).read_text(encoding="utf-8"))
    policy = nguon["policy"]
    nhap = nhap or (lambda ten: None if settings.get("nha_may_mo_hinh") else nhap_that(ten, so_luong))
    rss_truoc = rss_hien_tai_mb()
    mh = mh or tao_mo_hinh_cpu(settings)

    # kiểm toàn vẹn (SHA-256) của preflight: tách khỏi thời gian nạp
    start = time.perf_counter()
    if hasattr(mh, "_hf"):
        mh._hf()
    kiem_toan_ven = time.perf_counter() - start
    theo_mo_hinh = {}
    for ten in TAI_NGUYEN.get(ma, ()):
        start = time.perf_counter()
        nhap(ten)
        imp = time.perf_counter() - start
        start = time.perf_counter()
        getattr(mh, ten)()
        theo_mo_hinh[ten] = {"import_s": imp, "nap_mo_hinh_s": time.perf_counter() - start}
    nap_tho = giay_tu_dau()
    nap_s = max(0.0, nap_tho - kiem_toan_ven)
    rss_sau = rss_hien_tai_mb()
    luong_torch = sys.modules["torch"].get_num_threads() if "torch" in sys.modules else None

    bo = BoGio()
    dung = mh
    if ma in MA_CO_BUOC:
        dung = MoHinhDoGio(mh, bo) if ma != "R" else mh
    with ThayTam(thay_do_gio(bo, ma) if ma in MA_CO_BUOC else []):
        cold_s, _ = do_tai_lieu(ma, docs[0]["text"], policy, dung)
        giay_moi_luot, cac_phep_do, buoc_luot = [], [], []
        ban_ghi, giay_mac_dinh = [], 0.0
        cpu0, thuc0 = time.process_time(), time.perf_counter()
        for luot in range(so_luot):
            bo.dat_lai()
            tong_luot = 0.0
            for doc in docs:
                giay, ket = do_tai_lieu(ma, doc["text"], policy, dung)
                cac_phep_do.append(giay)
                tong_luot += giay
                giay_mac_dinh += ket.pop("elapsed_mac_dinh_s", 0.0) if ma == "C" else 0.0
                if luot == 0:
                    pred = ket["pred"]
                    ban_ghi.append({**doc, "pred": pred, "pred_tho": pred,
                                    **({"suspects": ket["suspects"]} if "suspects" in ket else {})})
            giay_moi_luot.append(tong_luot)
            buoc_luot.append({"giay": dict(bo.giay), "so_goi": dict(bo.so_goi)})
        thuc_warm, cpu_warm = time.perf_counter() - thuc0, time.process_time() - cpu0

    tong_tu = _tu(docs)
    tb_luot = statistics.fmean(giay_moi_luot)
    rss_dinh, cach_do = rss_dinh_mb()
    theo_buoc = None
    if ma in MA_CO_BUOC:
        theo_buoc = {}
        ten_buoc = BUOC_THEO_MA[ma]
        for b in ten_buoc:
            g = statistics.fmean(x["giay"][b] for x in buoc_luot)
            theo_buoc[b] = {"giay_moi_luot": g, "ti_le": g / tb_luot if tb_luot else None,
                            "so_goi_moi_luot": statistics.fmean(x["so_goi"][b] for x in buoc_luot)}
        con_lai = tb_luot - sum(v["giay_moi_luot"] for v in theo_buoc.values())
        theo_buoc["con_lai"] = {"giay_moi_luot": con_lai, "ti_le": con_lai / tb_luot if tb_luot else None, "so_goi_moi_luot": None}
    cs = chi_so_chat(ban_ghi)
    b1 = nguon["ma"].get(ma)
    hash_nay = tb.tinh_du_doan_hash(ban_ghi)
    kiem_kq = {**cs, "du_doan_sha256": hash_nay, "du_doan_sha256_bang_1": b1["du_doan_sha256"] if b1 else None,
               "khop_bang_1": (hash_nay == b1["du_doan_sha256"]) if b1 else None,
               "bang_1": {k: b1[k] for k in ("tp", "fp", "fn", "f2", "n_du_doan")} if b1 else None,
               "chenh_tp": cs["tp"] - b1["tp"] if b1 else None, "chenh_fp": cs["fp"] - b1["fp"] if b1 else None,
               "chenh_fn": cs["fn"] - b1["fn"] if b1 else None}
    ghi_chu = []
    if ma == "G":
        ghi_chu.append(DINH_NGHIA_B3["g"])
    if ma == "C":
        ghi_chu.append(DINH_NGHIA_B3["c"])
        ghi_chu.append(f"Presidio mặc định (tham khảo): {giay_mac_dinh / so_luot:.3f} s mỗi lượt.")
    if ma == "R":
        ghi_chu.append("Không mô hình: RAM đỉnh và RAM sau nạp là mức nền (Python + thư viện đã import).")
    ket_qua = {
        "schema": 1, "ma": tn.ma_day_du(BANG, ma), "ma_ngan": ma, "phuong_an": tn.mo_ta(BANG, ma), "bang": BANG, "chay_tren": "cpu",
        "tai_nguyen": list(TAI_NGUYEN.get(ma, ())), "so_luong": so_luong, "so_luot_warm": so_luot, "n_tai_lieu": len(docs), "tong_tu": tong_tu,
        "nap": {"nap_s": nap_s, "nap_tho_s": nap_tho, "kiem_toan_ven_s": kiem_toan_ven, "import_s": sum(v["import_s"] for v in theo_mo_hinh.values()),
                "nap_mo_hinh_s": sum(v["nap_mo_hinh_s"] for v in theo_mo_hinh.values()), "theo_mo_hinh": theo_mo_hinh,
                "thu_tu": list(TAI_NGUYEN.get(ma, ()))},
        "ram": {"rss_truoc_nap_mb": rss_truoc, "rss_sau_nap_mb": rss_sau, "rss_dinh_mb": rss_dinh, "cach_do": cach_do},
        "cold": {"giay": cold_s, "tai_lieu": "đầu tiên theo id (id nhỏ nhất)", "so_tu": len(docs[0]["text"].split())},
        "warm": {"so_luot": so_luot, "n_phep_do": len(cac_phep_do), "trung_vi_s": statistics.median(cac_phep_do),
                 "trung_binh_s": statistics.fmean(cac_phep_do), "p90_s": _p90(cac_phep_do), "tong_giay_moi_luot": tb_luot,
                 "giay_tren_1000_tu": tb_luot / tong_tu * 1000 if tong_tu else None, "tai_lieu_tren_phut": len(docs) / tb_luot * 60 if tb_luot else None,
                 "tong_tu": tong_tu},
        "cpu": {"muc_dung_pct_warm": 100 * cpu_warm / thuc_warm if thuc_warm else None, "cpu_giay_warm": cpu_warm, "thuc_giay_warm": thuc_warm,
                "so_luong_torch": luong_torch, "OMP_NUM_THREADS": os.environ.get("OMP_NUM_THREADS"),
                "MKL_NUM_THREADS": os.environ.get("MKL_NUM_THREADS")},
        "theo_buoc": theo_buoc, "kiem_ket_qua": kiem_kq, "may": thong_tin_may(so_luong),
        "moi_truong": {"CUDA_VISIBLE_DEVICES": os.environ.get("CUDA_VISIBLE_DEVICES"), "HF_HUB_OFFLINE": os.environ.get("HF_HUB_OFFLINE"),
                       "TRANSFORMERS_OFFLINE": os.environ.get("TRANSFORMERS_OFFLINE"), "pid": os.getpid()},
        "ghi_chu": ghi_chu, "do_luc_utc": datetime.now(timezone.utc).isoformat(),
    }
    out = Path(settings["run_dir"]) / THU_MUC_TIEN_TRINH
    out.mkdir(parents=True, exist_ok=True)
    write_json(out / f"{ma}.json", ket_qua)
    print(f"[{tn.ma_day_du(BANG, ma)}] nạp {nap_s:.2f}s (import {ket_qua['nap']['import_s']:.2f}s), cold {cold_s:.3f}s, warm trung vị "
          f"{ket_qua['warm']['trung_vi_s']:.3f}s/tài liệu ({ket_qua['warm']['giay_tren_1000_tu']:.3f}s/1000 từ), RAM đỉnh "
          f"{'N/A' if rss_dinh is None else f'{rss_dinh:.0f} MB'}, CPU {ket_qua['cpu']['muc_dung_pct_warm']:.0f}%, khớp Bảng 1: "
          f"{kiem_kq['khop_bang_1']} (TP {cs['tp']}, FP {cs['fp']}, FN {cs['fn']})", flush=True)
    return ket_qua


def _p90(values):
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    from benchmark_stats import percentile

    return percentile(ordered, 0.9)


# --------------------------------------------------------------------------------------- điều phối tiến trình con

def tep_tien_trinh(settings, ma):
    return Path(settings["run_dir"]) / THU_MUC_TIEN_TRINH / f"{ma}.json"


def chay_tat_ca(settings, settings_path, ma_list, *, lam_lai=False, python=None):
    """Mỗi mã một tiến trình con riêng, lần lượt. Mã đã có kết quả thì bỏ qua (trừ lam_lai). Một mã lỗi không chặn mã sau."""
    ma_list = tb.ma_hop_le(ma_list)
    env = {**os.environ, **moi_truong_cpu(settings)}
    script = str(Path(__file__).resolve())
    loi = []
    for ma in ma_list:
        if tep_tien_trinh(settings, ma).is_file() and not lam_lai:
            print(f"{ma}: đã có kết quả đo, bỏ qua (--lam-lai để đo lại).", flush=True)
            continue
        print(f"--- {tn.ma_day_du(BANG, ma)} · {tn.mo_ta(BANG, ma)}: tiến trình con riêng ---", flush=True)
        ket = subprocess.run([python or sys.executable, "-I", "-X", "utf8", "-u", script, "chay-ma", "--ma", ma, "--settings", str(settings_path)],
                             env=env)
        if ket.returncode != 0:
            loi.append(f"{ma} (mã thoát {ket.returncode})")
    if loi:
        raise RuntimeError("Các mã lỗi: " + ", ".join(loi) + ". Các mã khác đã đo.")
    print("HOÀN TẤT các mã:", ", ".join(ma_list), flush=True)


# --------------------------------------------------------------------------------------- ghi kết quả

COT_TONG_HOP = ["Mã", "Phương án", "Nạp model (s)", "Xử lý cold (s)", "Xử lý warm (s/tài liệu, trung vị)", "Xử lý warm (s/1000 từ)",
                "Xử lý warm (s/tài liệu, trung bình)", "Xử lý warm (s/tài liệu, p90)", "Tài liệu/phút", "RAM sau nạp (MB)", "RAM đỉnh (MB)",
                "CPU (%)", "Số luồng", "Khớp Bảng 1", "TP", "FP", "FN", "F2", "Ghi chú", "Trạng thái"]
COT_THEO_BUOC = ["Mã", "Phương án", "Bước", "Giây mỗi lượt", "Tỉ lệ so với tổng", "Số lời gọi mỗi lượt"]


def _f(x, nd=3):
    return KY_HIEU_KHONG_AP_DUNG if x is None else f"{x:.{nd}f}"


def dong_tong_hop(kq):
    k, w = kq["kiem_ket_qua"], kq["warm"]
    khop = {True: "có", False: "không", None: "—"}[k["khop_bang_1"]]
    ghi = list(kq["ghi_chu"])
    if k["khop_bang_1"] is False:
        ghi.append(f"khác Bảng 1: chênh TP {k['chenh_tp']:+d}, FP {k['chenh_fp']:+d}, FN {k['chenh_fn']:+d}")
    return [kq["ma"], kq["phuong_an"], _f(kq["nap"]["nap_s"]), _f(kq["cold"]["giay"]), _f(w["trung_vi_s"]), _f(w["giay_tren_1000_tu"]),
            _f(w["trung_binh_s"]), _f(w["p90_s"]), _f(w["tai_lieu_tren_phut"], 2), _f(kq["ram"]["rss_sau_nap_mb"], 0),
            _f(kq["ram"]["rss_dinh_mb"], 0), _f(kq["cpu"]["muc_dung_pct_warm"], 0), kq["cpu"]["so_luong_torch"] if kq["cpu"]["so_luong_torch"]
            is not None else KY_HIEU_KHONG_AP_DUNG, khop, k["tp"], k["fp"], k["fn"], _f(k["f2"], 6), " | ".join(ghi), "đã đo"]


def dong_theo_buoc(kq):
    if not kq["theo_buoc"]:
        return []
    rows = []
    for b, v in kq["theo_buoc"].items():
        rows.append([kq["ma"], kq["phuong_an"], TEN_BUOC[b], _f(v["giay_moi_luot"], 4), _f(v["ti_le"], 4), _f(v["so_goi_moi_luot"], 1)])
    rows.append([kq["ma"], kq["phuong_an"], "Tổng mỗi lượt warm", _f(kq["warm"]["tong_giay_moi_luot"], 4), "1.0000", KY_HIEU_KHONG_AP_DUNG])
    return rows


def _manifest(settings, kq, nguon_b3, khoa, lam_nong_ket, payload_sha):
    return {"schema": 1, "ma": kq["ma"], "phuong_an": kq["phuong_an"], "bang": BANG, "run_id": settings.get("run_id", tb.RUN_ID_NGUON),
            "nguon_run_id": settings.get("nguon_run_id", tb.RUN_ID_NGUON), "tao_luc_utc": datetime.now(timezone.utc).isoformat(),
            "payload_sha256": payload_sha, "khoa_engine": khoa, "chay_tren": "cpu", "so_luong": kq["so_luong"], "so_luot_warm": kq["so_luot_warm"],
            "may": kq["may"], "moi_truong": kq["moi_truong"], "lam_nong_dia": lam_nong_ket, "khong_mang": True,
            "nguon": {"du_doan_sha256_bang_1": kq["kiem_ket_qua"]["du_doan_sha256_bang_1"], "bang_1": kq["kiem_ket_qua"]["bang_1"],
                      "khoa_engine_tong_bang_1": nguon_b3.get("khoa_engine_tong")},
            "dinh_nghia": DINH_NGHIA_B3, "ghi_chu": GHI_CHU_DU_LIEU}


def tep_tong_hop(run_id):
    return [tb.ten_tong(BANG, run_id, "tong-hop", ".csv"), tb.ten_tong(BANG, run_id, "tong-hop", ".json"),
            tb.ten_tong(BANG, run_id, "theo-buoc", ".csv")]


def tao_zip(settings):
    run, run_id = Path(settings["run_dir"]), settings.get("run_id", tb.RUN_ID_NGUON)
    folder = tn.thu_muc_tong_hop(run, BANG)
    zip_path = folder / tb.ten_zip(BANG, run_id)
    bang_dir = tn.thu_muc_bang_ten(BANG)
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in tep_tong_hop(run_id):
            archive.write(folder / name, f"{bang_dir}/{name}")
        for ma in tn.THU_TU_BANG1:
            src = tn.thu_muc_ket_qua(run, BANG, ma)
            if ma in tn.CHO_CHOT or not src.is_dir():
                continue
            for path in sorted(src.iterdir()):
                if path.is_file() and "PRIVATE" not in path.name:
                    archive.write(path, f"{bang_dir}/{tn.duong_dan(BANG, ma)[1]}/{tn.THU_MUC_KET_QUA}/{path.name}")
    return zip_path


def tinh(settings):
    """Gom kết quả các tiến trình con: tệp từng mã, bảng tổng hợp (10 dòng), bảng theo bước, zip. Trả (tổng hợp, đường dẫn zip)."""
    run, run_id = Path(settings["run_dir"]), settings.get("run_id", tb.RUN_ID_NGUON)
    work = Path(settings["work"])
    nguon_b3 = json.loads((work / TEP_NGUON).read_text(encoding="utf-8")) if (work / TEP_NGUON).is_file() else {}
    lam_nong_ket = json.loads((work / TEP_LAM_NONG).read_text(encoding="utf-8")) if (work / TEP_LAM_NONG).is_file() else None
    khoa = tn._khoa_engine()
    dong, rows, rows_buoc = [], [], []
    for ma in tn.THU_TU_BANG1:
        if ma in tn.CHO_CHOT:
            dong.append({"ma": tn.ma_day_du(BANG, ma), "phuong_an": tn.mo_ta(BANG, ma), "trang_thai": KY_HIEU_KHONG_AP_DUNG,
                         "ghi_chu": tn.THONG_BAO_CHO_CHOT})
            rows.append([tn.ma_day_du(BANG, ma), tn.mo_ta(BANG, ma)] + [KY_HIEU_KHONG_AP_DUNG] * (len(COT_TONG_HOP) - 2))
            continue
        path = tep_tien_trinh(settings, ma)
        if not path.is_file():
            dong.append({"ma": tn.ma_day_du(BANG, ma), "phuong_an": tn.mo_ta(BANG, ma), "trang_thai": tn.KY_HIEU_CHUA_DO})
            rows.append([tn.ma_day_du(BANG, ma), tn.mo_ta(BANG, ma)] + [tn.KY_HIEU_CHUA_DO] * (len(COT_TONG_HOP) - 2))
            continue
        kq = json.loads(path.read_text(encoding="utf-8"))
        ket_qua = {**kq, "dinh_nghia": DINH_NGHIA_B3, "run_id": run_id, "nguon_run_id": settings.get("nguon_run_id"), "ghi_chu_du_lieu": GHI_CHU_DU_LIEU}
        row = dong_tong_hop(kq)
        tb._ghi_ma(settings, BANG, ma, ket_qua, COT_TONG_HOP[:-1], [row[:-1]],
                   _manifest(settings, kq, nguon_b3, khoa, lam_nong_ket, settings.get("payload_sha256")))
        rows.append(row)
        rows_buoc += dong_theo_buoc(kq)
        dong.append({"ma": kq["ma"], "phuong_an": kq["phuong_an"], "trang_thai": "đã đo", "nap_s": kq["nap"]["nap_s"], "cold_s": kq["cold"]["giay"],
                     "warm": kq["warm"], "rss_sau_nap_mb": kq["ram"]["rss_sau_nap_mb"], "rss_dinh_mb": kq["ram"]["rss_dinh_mb"],
                     "cpu_pct": kq["cpu"]["muc_dung_pct_warm"], "kiem_ket_qua": kq["kiem_ket_qua"], "theo_buoc": kq["theo_buoc"],
                     "ghi_chu": kq["ghi_chu"]})
    folder = tn.thu_muc_tong_hop(run, BANG)
    folder.mkdir(parents=True, exist_ok=True)
    may = next((json.loads(tep_tien_trinh(settings, m).read_text(encoding="utf-8"))["may"] for m in tn.THU_TU_BANG1
                if m not in tn.CHO_CHOT and tep_tien_trinh(settings, m).is_file()), None)
    tong = {"schema": 1, "bang": BANG, "ten_bang": tn.BANG[BANG][0], "run_id": run_id, "nguon_run_id": settings.get("nguon_run_id"),
            "tao_luc_utc": datetime.now(timezone.utc).isoformat(), "cot": COT_TONG_HOP, "chay_tren": "cpu", "may": may,
            "so_luong": settings.get("so_luong") or so_luong_mac_dinh(), "so_luot_warm": settings.get("so_luot_warm") or SO_LUOT_WARM_MAC_DINH,
            "lam_nong_dia": lam_nong_ket, "khoa_engine": khoa, "payload_sha256": settings.get("payload_sha256"),
            "ky_hieu": {KY_HIEU_KHONG_AP_DUNG: "không áp dụng (F, I chờ trưởng nhóm chốt)",
                        tn.KY_HIEU_CHUA_DO: "chưa có kết quả trong phiên này (không phải 0)"},
            "dinh_nghia": DINH_NGHIA_B3, "dong": dong, "ghi_chu": GHI_CHU_DU_LIEU}
    write_json(folder / tb.ten_tong(BANG, run_id, "tong-hop", ".json"), tong)
    tn._ghi_csv(folder / tb.ten_tong(BANG, run_id, "tong-hop", ".csv"), COT_TONG_HOP, rows)
    tn._ghi_csv(folder / tb.ten_tong(BANG, run_id, "theo-buoc", ".csv"), COT_THEO_BUOC, rows_buoc)
    zip_path = tao_zip(settings)
    for r in rows:
        if r[-1] == "đã đo":
            print(f"{r[0]}: nạp {r[2]} s, cold {r[3]} s, warm {r[4]} s/tài liệu ({r[5]} s/1000 từ), RAM đỉnh {r[10]} MB, CPU {r[11]}%, khớp Bảng 1: {r[13]}")
    print("Tổng hợp:", ", ".join(tep_tong_hop(run_id)), flush=True)
    print("Zip kết quả (không có PRIVATE):", zip_path, flush=True)
    return tong, zip_path


# --------------------------------------------------------------------------------------- Drive

def luu_drive(service, parent_id, ma_list, run_id, run_dir, *, media_factory=None):
    """Mỗi mã đã có kết quả: ba tệp lên `<parent>/ViGuard-thuc-nghiem/<bảng>/<B3-mã - mô tả>/<run_id>/`; tệp tổng hợp, bảng theo bước và zip
    lên `.../<bảng>/<run_id>/`. Kiểm MD5. Chỉ thêm/cập nhật tệp cùng tên."""
    from benchmark_drive import ensure_folder

    media_factory = tn._media(media_factory)
    tn._kiem_cha(service, parent_id)
    run = Path(run_dir)
    receipts, bo_qua = {}, []
    for ma in [m for m in tn._thu_tu(ma_list) if m not in tn.CHO_CHOT]:
        src = tn.thu_muc_ket_qua(run, BANG, ma)
        files = [src / tn.ten_tep(BANG, ma, h) for h in ("_ket-qua.json", "_ket-qua.csv", "_manifest.json")]
        if not all(f.is_file() for f in files):
            bo_qua.append(ma)
            print(f"{ma}: chưa có kết quả, không tải.", flush=True)
            continue
        bang_dir, ma_dir = tn.duong_dan(BANG, ma)
        folder = parent_id
        for name in (tn.THU_MUC_GOC, bang_dir, ma_dir, run_id):
            folder = ensure_folder(service, folder, name)
        receipts[ma] = {"folder_id": folder, "url": f"https://drive.google.com/drive/folders/{folder}",
                        "path": "/".join((tn.THU_MUC_GOC, bang_dir, ma_dir, run_id)),
                        "files": tn._tai_len(service, folder, files, media_factory)}
    folder_bang = tn.thu_muc_tong_hop(run, BANG)
    files = [folder_bang / n for n in tep_tong_hop(run_id)] + [folder_bang / tb.ten_zip(BANG, run_id)]
    absent = [f.name for f in files if not f.is_file()]
    if absent:
        raise FileNotFoundError("Chưa có tệp tổng hợp: " + ", ".join(absent) + ". Chạy bước tính trước.")
    bang_dir = tn.thu_muc_bang_ten(BANG)
    folder = parent_id
    for name in (tn.THU_MUC_GOC, bang_dir, run_id):
        folder = ensure_folder(service, folder, name)
    tong = {"folder_id": folder, "url": f"https://drive.google.com/drive/folders/{folder}",
            "path": "/".join((tn.THU_MUC_GOC, bang_dir, run_id)), "files": tn._tai_len(service, folder, files, media_factory)}
    return {"ma": receipts, "bo_qua": bo_qua, "tong_hop": tong}


# --------------------------------------------------------------------------------------- CLI

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("step", choices=["chuan-bi", "lam-nong", "do", "chay-ma", "tinh"])
    ap.add_argument("--settings", type=Path, required=True)
    ap.add_argument("--ma", help='một mã hoặc danh sách ("R,A"); mặc định: ma_list trong settings')
    ap.add_argument("--lam-lai", action="store_true", help="đo lại mã đã có kết quả")
    args = ap.parse_args(argv)
    settings = json.loads(args.settings.read_text(encoding="utf-8"))
    try:
        ma_list = [m.strip() for m in args.ma.split(",") if m.strip()] if args.ma else list(settings["ma_list"])
        if args.step == "chuan-bi":
            chuan_bi({**settings, "ma_list": ma_list})
        elif args.step == "lam-nong":
            lam_nong(settings, tb.ma_hop_le(ma_list))
        elif args.step == "do":
            chay_tat_ca(settings, args.settings, ma_list, lam_lai=args.lam_lai)
        elif args.step == "chay-ma":
            if len(ma_list) != 1:
                raise ValueError("chay-ma cần đúng một mã (--ma X).")
            chay_ma(settings, ma_list[0])
        else:
            tinh(settings)
    except Exception as error:  # noqa: BLE001
        log = Path(settings.get("work", ".")) / "private_last_error.txt"
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text(traceback.format_exc(), encoding="utf-8")
        shown = isinstance(error, (KiemTraLoi, ValueError, FileNotFoundError, KeyError, RuntimeError, tn.ChuaTrienKhai))
        print("DỪNG:", type(error).__name__, "·", error if shown else "", flush=True)
        print("Chi tiết kỹ thuật ở", log, "(không gửi log dữ liệu cho agent; chỉ báo tên bước và loại lỗi).", flush=True)
        return 1
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
