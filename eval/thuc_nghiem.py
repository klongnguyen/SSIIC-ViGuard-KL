"""Khung thực nghiệm benchmark 8 bảng (mục VII, X của ViGuard_Prompt_Claude_Pro_v3_Benchmark.md).

Mỗi thực nghiệm có một thư mục riêng ngoài repo (`ViGuard-thuc-nghiem/<Bảng n - tên>/<Bn-mã - mô tả>/`). Mô-đun này gồm:
  1. BANG: nguồn duy nhất cho tên thư mục, tên tệp theo mã (trùng từng ký tự với cây thư mục đã tạo, chuẩn NFC).
  2. CAU_HINH: runner cho từng mã của Bảng 1: R, A, B, C, D, E, G, Hp (F, I chờ trưởng nhóm chốt, không chạy).
  3. CLI cho notebook, dùng lại nguyên các bước corpus, gold, lock của kiem_dinh_b.py:
       du-doan --ma R            một mã: chạy runner trên mọi tài liệu đã khóa (một lần mỗi mã, chạy tiếp được)
       du-doan --ma all --nhieu  nhiều mã theo thứ tự R → A → B → C → D → E → G → Hp; mã đã đủ thì bỏ qua, mô hình nạp
                                 lười (mã nào cần mới nạp) và nạp một lần trong tiến trình
       bang1   --ma ...          dòng Bảng 1 (khớp chặt, micro) kèm KTC 95% cho từng mã, tệp tổng hợp 10 dòng và zip kết quả
  4. luu_drive, luu_drive_bang: đưa các tệp kết quả lên Drive đúng đường dẫn như cây cục bộ.

Dự đoán lưu theo MÃ (không theo bảng) ở `run_dir/thuc_nghiem/du-doan/<mã>/<id>.json` để các bảng sau dùng lại.
In ra chỉ có số đếm và chỉ số; tệp kết quả không chứa chữ tài liệu. Chữ nằm trong `_PRIVATE.zip` (không chia sẻ).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.metadata
import io
import json
import platform
import sys
import time
import traceback
import unicodedata
import zipfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT / "eval"))

from benchmark_session import file_sha256, write_json  # noqa: E402

THU_MUC_GOC = "ViGuard-thuc-nghiem"
RUN_ID_CHUNG = "thuc_nghiem_2"   # thuc_nghiem_1 = lần chạy thử B1-R (TN01, gói mã cũ) đã khóa và đã đo trên Colab
THU_MUC_PHIEN = "thuc_nghiem"          # thư mục con của run_dir chứa dự đoán và kết quả của các mã
THU_MUC_DU_DOAN = "du-doan"            # run_dir/thuc_nghiem/du-doan/<mã>/<id>.json
THU_MUC_KET_QUA = "ket-qua"
KY_HIEU_KHONG_AP_DUNG = "N/A"
KY_HIEU_CHUA_DO = "CHƯA ĐO"


class ChuaTrienKhai(NotImplementedError):
    """Mã cấu hình đã khai báo nhưng không có runner (F, I chờ chốt)."""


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

MA_BANG1 = ("R", "A", "B", "C", "D", "E", "G", "Hp")                 # thứ tự chạy (`all`)
THU_TU_BANG1 = ("R", "A", "B", "C", "D", "E", "F", "G", "Hp", "I")   # thứ tự dòng của bảng tổng hợp
CHO_CHOT = ("F", "I")
THONG_BAO_CHO_CHOT = "F, I: chờ trưởng nhóm chốt"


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
    """`B1-R` (dùng trong tên tệp và để gắn với kết quả)."""
    mo_ta(bang, ma)
    return f"B{bang}-{ma}"


def duong_dan(bang, ma):
    """Đường dẫn tương đối của thư mục mã: ("Bảng 1 - Chất lượng nhận diện", "B1-R - Chỉ dùng luật")."""
    return (_nfc(f"Bảng {bang} - {BANG[bang][0]}"), _nfc(f"B{bang}-{ma} - {mo_ta(bang, ma)}"))


def thu_muc_bang_ten(bang):
    return _nfc(f"Bảng {bang} - {BANG[bang][0]}")


def ten_tep(bang, ma, hau_to):
    """Tên tệp theo mã, ví dụ ten_tep(1, "R", ".ipynb") = "B1-R.ipynb"; hau_to = "_ket-qua.json"..."""
    return ma_day_du(bang, ma) + hau_to


def thu_muc_bang():
    return [_nfc(f"Bảng {n} - {ten}") for n, (ten, _) in BANG.items()]


# --------------------------------------------------------------------------------------- định nghĩa (ghi nguyên văn)

SAN_UNG_VIEN = 0.30        # candidate_floor của detect_hybrid (D, Hp) — giá trị đã chốt ở CK07f
NGUONG_OPENMED = 0.5       # min_score của OpenMed (A, D, Hp)
NGUONG_PRESIDIO = 0.4      # score_threshold của Presidio tiếng Việt (C)

CHUAN_HOA_CHUNG = [
    "Chuẩn bị chung cho mọi mã: văn bản NFC (normalize), POLICY = {}, cùng tài liệu và nhãn đã khóa.",
    "Loại ngoài bộ nhãn đánh giá (khác 14 mã comment_sang_nhan.CODES, ví dụ NGAY_SINH, DINH_DANH của OpenMed, loại Presidio "
    "không ánh xạ): lưu trong dự đoán thô nhưng bỏ khi chấm Bảng 1, không tính FP. Ghi số dự đoán bị bỏ theo loại vào kết quả.",
    "Bỏ chồng lấn kỹ thuật bo_chong_lan(spans) cho A, B, G: sắp theo (dài hơn trước, điểm cao hơn trước, vị trí trước), giữ "
    "khoảng không chồng với khoảng đã giữ. Không dùng _resolve_overlaps của engine (có ưu tiên nguồn luật).",
]

DINH_NGHIA = {
    "R": "detect(text, policy, None). Giữ như TN01: bộ luật ViGuard đầy đủ, không mô hình.",
    "A": "openmed_candidates(text, om, min_score=0.5) → bo_chong_lan. Nguồn OpenMed đúng như đi vào Fusion; không luật, "
         "không exclude.",
    "B": "gliner_candidates(text, gl, labels_from_policy(policy), floor=CANDIDATE_FLOOR), chỉ giữ ứng viên đạt ngưỡng nhãn "
         "(không có cờ duoi_nguong) → bo_chong_lan. Nguồn GLiNER đúng như đi vào Fusion, cùng nhãn và ngưỡng với E/Hp. Phần "
         "làm sạch có sẵn trong _model_entities (mở rộng viết tắt, cắt đoạn gối đầu, bỏ khoảng trắng hai đầu, _clean bỏ danh "
         "xưng/vai trò/cơ quan, giữ điểm cao hơn ở vùng gối đầu, nối địa chỉ) là hậu xử lý của bộ chuyển GLiNER. Khác cấu hình "
         "\"GLiNER thuần 10 nhãn\" cũ (F2 0,387), không so trực tiếp.",
    "C": "Presidio tiếng Việt không có GLiNER/OpenMed: như vn_engine của do_presidio.py nhưng bỏ GlinerChunks, bật bộ nhận "
         "diện spaCy của chính Presidio (en_core_web_lg): PERSON→HO_TEN, ORGANIZATION/ORG→TO_CHUC, LOCATION/GPE/LOC/FAC→DIA_CHI; "
         "giữ mẫu VN_PATTERNS + từ ngữ cảnh, email, thẻ (Luhn); ngưỡng 0,4; chồng lấn bằng resolve. Thêm biến thể tham khảo "
         "C_mac_dinh = AnalyzerEngine() mặc định như run_default (dòng phụ trong kết quả B1-C, không phải dòng chính).",
    "D": "detect_hybrid(text, policy, None, om, candidate_floor=0.30, second_min_score=0.5): luật + OpenMed qua Fusion → chọn "
         "→ định tuyến. Dòng chính = phần tự che. Dòng phụ: (b) tự che + chấp nhận hết chỗ cần duyệt (accept_suspects); "
         "(c) tự che + người duyệt lý tưởng (chỉ chấp nhận chỗ cần duyệt chạm đáp án, như hits_of của do_lai.py; cận trên "
         "dùng đáp án).",
    "E": "detect(text, policy, gl). ViGuard luồng cũ.",
    "G": "Suy ra từ dự đoán đã lưu của A và B (không chạy lại mô hình): hợp hai tập → bo_chong_lan. Prompt v3 cho phép tái "
         "dùng dự đoán thô giống hệt để tạo ensemble. Cần A và B đủ trước.",
    "Hp": "detect_hybrid(text, policy, gl, om, candidate_floor=0.30, second_min_score=0.5). Dòng chính = phần tự che. Dòng "
          "phụ (b), (c) như D.",
    "F": "Không chạy: trưởng nhóm chưa chốt giữ hay bỏ.",
    "I": "Không chạy: trưởng nhóm chưa chốt giữ hay bỏ.",
}

GHI_CHU_THOI_GIAN = ("Thời gian trong dự đoán (elapsed_s) đo trên GPU Colab cho mã dùng mô hình, mô hình nạp lười (nạp khi "
                     "bắt đầu mã đầu tiên cần nó, không tính vào thời gian từng tài liệu). KHÔNG dùng cho Bảng 3: Bảng 3 đo "
                     "riêng trên CPU.")

CAN_TAI_NGUYEN = {"R": (), "A": ("openmed",), "B": ("gliner",), "C": ("presidio",), "D": ("openmed",),
                  "E": ("gliner",), "G": (), "Hp": ("gliner", "openmed")}


def can_mo_hinh_hf(ma_list):
    """Có mã nào cần GLiNER/OpenMed (bước tải và kiểm SHA mô hình) không."""
    return any(set(CAN_TAI_NGUYEN.get(m, ())) & {"gliner", "openmed"} for m in ma_list)


def can_openmed(ma_list):
    return any("openmed" in CAN_TAI_NGUYEN.get(m, ()) for m in ma_list)


# --------------------------------------------------------------------------------------- tiện ích khoảng

def _bam_nhan(entities, text):
    out = []
    for e in entities:
        if not 0 <= e.start < e.end <= len(text):
            raise ValueError("Dự đoán sai vị trí ký tự.")
        source = getattr(e, "source", None)
        out.append({"start": e.start, "end": e.end, "type": e.type, "score": float(e.score),
                    "source": getattr(source, "value", str(source) if source is not None else None),
                    "flags": list(getattr(e, "flags", ()) or ())})
    return out


def _bam_nghi_ngo(suspects, text):
    out = []
    for s in suspects:
        if not 0 <= s.start < s.end <= len(text):
            raise ValueError("Chỗ cần duyệt sai vị trí ký tự.")
        out.append({"start": s.start, "end": s.end, "type": s.type, "score": float(s.score), "reason": s.reason,
                    "covered": float(s.covered), "source": s.source, "source_labels": list(s.source_labels)})
    return out


def bo_chong_lan(spans):
    """Bỏ chồng lấn kỹ thuật (A, B, G): dài hơn trước, điểm cao hơn trước, vị trí trước (cuối cùng theo tên loại để xác
    định); giữ khoảng không chồng với khoảng đã giữ. Trả theo vị trí. Không phải _resolve_overlaps của engine."""
    kept = []
    for s in sorted(spans, key=lambda x: (-(x["end"] - x["start"]), -float(x.get("score") or 0.0), x["start"], x["type"])):
        if all(s["end"] <= k["start"] or s["start"] >= k["end"] for k in kept):
            kept.append(s)
    return sorted(kept, key=lambda x: (x["start"], x["end"], x["type"]))


def cham(text, s_start, s_end, g):
    """Khoảng s chạm đáp án g ở ít nhất một ký tự không phải khoảng trắng (như do_bo_do_thu_hai.touches)."""
    return any(not text[i].isspace() for i in range(max(s_start, g["start"]), min(s_end, g["end"])))


def chap_nhan(pred, suspects):
    """Kết quả khi người duyệt chấp nhận `suspects` (như second_detector.accept_suspects, trên dict): dự đoán bị một chỗ
    cần duyệt phủ lên thì được thay bằng chỗ đó."""
    keep = [p for p in pred if not any(p["start"] < s["end"] and s["start"] < p["end"] for s in suspects)]
    added = [{"start": s["start"], "end": s["end"], "type": s["type"], "score": float(s["score"]),
              "source": "can_duyet:" + str(s.get("source")), "flags": ["chap_nhan"]} for s in suspects]
    return sorted(keep + added, key=lambda x: (x["start"], x["end"]))


def cham_dap_an(text, gold, suspects):
    """Chỗ cần duyệt chạm ít nhất một đáp án (như do_lai.hits_of): người duyệt lý tưởng chỉ chấp nhận các chỗ này."""
    return [s for s in suspects if any(cham(text, s["start"], s["end"], g) for g in gold)]


def nhan_danh_gia():
    from comment_sang_nhan import CODES

    return tuple(CODES)


def loc_nhan(pred, codes):
    """(dự đoán thuộc bộ nhãn đánh giá, Counter loại bị bỏ)."""
    kept = [p for p in pred if p["type"] in codes]
    return kept, Counter(p["type"] for p in pred if p["type"] not in codes)


# --------------------------------------------------------------------------------------- mô hình (nạp lười)

class _KetQuaLogits:
    def __init__(self, logits):
        self.logits = logits


class BocThietBi:
    """Bọc `TokenClassifierModel._model` để chạy trên GPU mà không sửa engine.

    Chuyển các tensor vào thiết bị, chạy mô hình, trả đối tượng có `.logits` đã về CPU dạng float32. Mọi thuộc tính khác
    (config...) đi thẳng tới mô hình gốc. Trên CPU kết quả giống hệt mô hình gốc.
    """

    def __init__(self, model, device):
        self._inner = model.to(device) if hasattr(model, "to") else model
        self.device = device

    def __call__(self, **kwargs):
        moved = {k: (v.to(self.device) if hasattr(v, "to") else v) for k, v in kwargs.items()}
        out = self._inner(**moved)
        return _KetQuaLogits(out.logits.detach().float().cpu())

    def __getattr__(self, name):
        return getattr(self.__dict__["_inner"], name)


MAP_C = {"PERSON": "HO_TEN", "ORGANIZATION": "TO_CHUC", "LOCATION": "DIA_CHI", "EMAIL_ADDRESS": "EMAIL",
         "CREDIT_CARD": "SO_THE"}
SPACY_SANG_PRESIDIO = {"PER": "PERSON", "PERSON": "PERSON", "ORG": "ORGANIZATION", "ORGANIZATION": "ORGANIZATION",
                       "LOC": "LOCATION", "GPE": "LOCATION", "LOCATION": "LOCATION", "FAC": "LOCATION"}
SPACY_BO_QUA = ["NORP", "DATE", "TIME", "CARDINAL", "EVENT", "LANGUAGE", "LAW", "MONEY", "ORDINAL", "PERCENT", "PRODUCT",
                "QUANTITY", "WORK_OF_ART"]


def tao_presidio_C():
    """Presidio tiếng Việt cho mã C: VN_PATTERNS + email + thẻ (Luhn) + spaCy của Presidio; không GLiNER, không OpenMed.

    ORGANIZATION không bị bỏ (cấu hình mặc định của Presidio bỏ nhãn này) và không hạ điểm, vì định nghĩa C ánh xạ
    ORGANIZATION/ORG → TO_CHUC.
    """
    from presidio_analyzer import AnalyzerEngine, Pattern, PatternRecognizer, RecognizerRegistry
    from presidio_analyzer.nlp_engine import NlpEngineProvider
    from presidio_analyzer.predefined_recognizers import CreditCardRecognizer, EmailRecognizer, SpacyRecognizer

    from do_presidio import VN_PATTERNS

    provider = NlpEngineProvider(nlp_configuration={
        "nlp_engine_name": "spacy", "models": [{"lang_code": "vi", "model_name": "en_core_web_lg"}],
        "ner_model_configuration": {"model_to_presidio_entity_mapping": dict(SPACY_SANG_PRESIDIO),
                                    "labels_to_ignore": list(SPACY_BO_QUA), "low_score_entity_names": []}})
    registry = RecognizerRegistry(supported_languages=["vi"])
    for i, (code, regex, score, context) in enumerate(VN_PATTERNS):
        registry.add_recognizer(PatternRecognizer(supported_entity=code, name=f"vn_{code}_{i}", supported_language="vi",
                                                  patterns=[Pattern(f"{code}_{i}", regex, score)], context=context))
    registry.add_recognizer(EmailRecognizer(supported_language="vi"))
    registry.add_recognizer(CreditCardRecognizer(supported_language="vi", context=["thẻ", "visa", "mastercard", "card"]))
    registry.add_recognizer(SpacyRecognizer(supported_language="vi", supported_entities=["PERSON", "ORGANIZATION", "LOCATION"]))
    return AnalyzerEngine(nlp_engine=provider.create_engine(), registry=registry, supported_languages=["vi"])


def tao_presidio_mac_dinh():
    from presidio_analyzer import AnalyzerEngine

    return AnalyzerEngine()


def _phien_ban(*names):
    out = {}
    for name in names:
        try:
            out[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            out[name] = "khong_cai"
    return out


class MoHinh:
    """Tài nguyên của các mã, nạp lười và một lần trong tiến trình: GLiNER, OpenMed (bọc GPU nếu cần), Presidio."""

    def __init__(self, settings):
        self.settings = settings
        self.device = settings.get("device", "cpu")
        self.root = Path(settings["model_root"])
        self._gl = self._om = self._pr = None
        self._hf_san_sang = False
        self._ten_gpu = None
        self.thong_tin = {}

    def _hf(self):
        if not self._hf_san_sang:
            import notebook_worker as worker

            worker.require_ready(self.settings)   # SHA mô hình, mã và thư viện như lúc preflight
            worker.offline(self.settings)
            self._hf_san_sang = True

    def gliner(self):
        if self._gl is None:
            self._hf()
            from benchmark_session import open_model

            self._gl, info = open_model(self.root / "gliner_multi-v2.1", self.device, self.settings.get("seed", 2026))
            self.thong_tin["gliner"] = info
        return self._gl

    def openmed(self):
        if self._om is None:
            self._hf()
            from viguard_engine import TokenClassifierModel

            start = time.perf_counter()
            om = TokenClassifierModel(self.root / "openmed-pii-vi")
            if self.device != "cpu":
                om._model = BocThietBi(om._model, self.device)
            om.predict_words("Số điện thoại 0912345678, email an.nguyen@abc.vn.")   # khởi động bằng câu tổng hợp
            self._om = om
            self.thong_tin["openmed"] = {"name": om.name, "device": self.device, "boc_thiet_bi": self.device != "cpu",
                                         "word_mode": om.word_mode, "window": om.window, "overlap": om.overlap,
                                         "load_and_warmup_s": time.perf_counter() - start}
        return self._om

    def presidio(self):
        if self._pr is None:
            start = time.perf_counter()
            vn, mac_dinh = tao_presidio_C(), tao_presidio_mac_dinh()
            vn.analyze(text="Ông Nguyễn Văn An, SĐT 0912345678.", language="vi", score_threshold=NGUONG_PRESIDIO)
            mac_dinh.analyze(text="Contact John Smith at 0912345678.", language="en")
            self._pr = (vn, mac_dinh)
            self.thong_tin["presidio"] = {"phien_ban": _phien_ban("presidio-analyzer", "spacy", "en_core_web_lg"),
                                          "load_and_warmup_s": time.perf_counter() - start}
        return self._pr

    def chuan_bi(self, ma):
        for name in CAN_TAI_NGUYEN.get(ma, ()):
            getattr(self, name)()

    def _dung_gpu(self, ma):
        return self.device == "cuda" and bool(set(CAN_TAI_NGUYEN.get(ma, ())) & {"gliner", "openmed"})

    def dong_bo(self, ma):
        if self._dung_gpu(ma):
            import torch

            torch.cuda.synchronize()

    def thiet_bi(self, ma):
        if ma == "G":
            return {"chay_tren": "suy_ra_tu_A_B", "gpu": None}
        if not self._dung_gpu(ma):
            return {"chay_tren": "cpu", "gpu": None}
        if self._ten_gpu is None:
            import torch

            self._ten_gpu = torch.cuda.get_device_name(0)
        return {"chay_tren": self.device, "gpu": self._ten_gpu}

    def thong_tin_cho(self, ma):
        return {name: self.thong_tin.get(name) for name in CAN_TAI_NGUYEN.get(ma, ())}


def tao_mo_hinh(settings):
    """Điểm thay cho test (mô hình giả)."""
    return MoHinh(settings)


# --------------------------------------------------------------------------------------- runner

def chay_R(text, policy, mh=None):
    """R: bộ luật ViGuard đầy đủ, không mô hình (cùng phiên bản luật với E và Hp)."""
    from viguard_engine import detect

    return detect(text, dict(policy or {}), None)


def chay_A(text, policy, mh):
    """A: nguồn OpenMed như đi vào Fusion (không luật, không exclude) → bo_chong_lan."""
    from viguard_engine import normalize, openmed_candidates

    text = normalize(text)
    return bo_chong_lan(_bam_nhan(openmed_candidates(text, mh.openmed(), min_score=NGUONG_OPENMED), text))


def chay_B(text, policy, mh):
    """B: nguồn GLiNER như đi vào Fusion, chỉ ứng viên đạt ngưỡng nhãn → bo_chong_lan."""
    from viguard_engine import gliner_candidates, normalize
    from viguard_engine.ner import BELOW_THRESHOLD_FLAG, CANDIDATE_FLOOR, labels_from_policy

    text = normalize(text)
    cand = gliner_candidates(text, mh.gliner(), labels_from_policy(dict(policy or {})), floor=CANDIDATE_FLOOR)
    return bo_chong_lan(_bam_nhan([e for e in cand if BELOW_THRESHOLD_FLAG not in e.flags], text))


def _spans_presidio(found):
    """[(start, end, type, score)] → dict không chồng lấn bằng do_presidio.resolve (điểm cao trước, dài trước).

    Loại thuộc bộ nhãn đánh giá và loại ngoài bộ nhãn được xử lý chồng lấn riêng, để loại ngoài bộ nhãn (bị bỏ khi chấm)
    không đẩy mất khoảng của loại đánh giá; như run_default lọc loại không ánh xạ trước khi resolve.
    """
    from do_presidio import resolve

    codes = set(nhan_danh_gia())
    out = []
    for part in ([f for f in found if f[2] in codes], [f for f in found if f[2] not in codes]):
        best = {}
        for s, e, t, sc in part:
            best[(s, e, t)] = max(best.get((s, e, t), 0.0), float(sc))
        for span in resolve(part):
            out.append({"start": span.start, "end": span.end, "type": span.type, "score": best[(span.start, span.end, span.type)],
                        "source": "presidio", "flags": []})
    return sorted(out, key=lambda x: (x["start"], x["end"]))


def chay_C(text, policy, mh):
    """C: Presidio tiếng Việt (dòng chính) + C_mac_dinh (AnalyzerEngine() mặc định, tham khảo). Không luật, không mô hình HF."""
    from do_presidio import MAP_DEFAULT
    from viguard_engine import normalize

    vn, mac_dinh = mh.presidio()
    t = normalize(text)
    start = time.perf_counter()
    res = vn.analyze(text=t, language="vi", score_threshold=NGUONG_PRESIDIO)
    pred = _spans_presidio([(r.start, r.end, MAP_C.get(r.entity_type, r.entity_type), r.score) for r in res])
    giua = time.perf_counter()
    res2 = mac_dinh.analyze(text=t, language="en")
    pred_md = _spans_presidio([(r.start, r.end, MAP_DEFAULT.get(r.entity_type, r.entity_type), r.score) for r in res2])
    cuoi = time.perf_counter()
    return {"pred": pred, "pred_mac_dinh": pred_md, "elapsed_s": giua - start, "elapsed_mac_dinh_s": cuoi - giua}


def chay_D(text, policy, mh):
    """D: luật + OpenMed qua Fusion → chọn → định tuyến (HybridResult)."""
    from viguard_engine import detect_hybrid

    return detect_hybrid(text, dict(policy or {}), None, mh.openmed(), candidate_floor=SAN_UNG_VIEN,
                         second_min_score=NGUONG_OPENMED)


def chay_E(text, policy, mh):
    """E: ViGuard luồng cũ."""
    from viguard_engine import detect

    return detect(text, dict(policy or {}), mh.gliner())


def chay_Hp(text, policy, mh):
    """Hp (H′): kiến trúc lai đầy đủ (HybridResult)."""
    from viguard_engine import detect_hybrid

    return detect_hybrid(text, dict(policy or {}), mh.gliner(), mh.openmed(), candidate_floor=SAN_UNG_VIEN,
                         second_min_score=NGUONG_OPENMED)


def chay_G(pred_a, pred_b):
    """G: hợp dự đoán thô đã lưu của A và B → bo_chong_lan (không chạy lại mô hình)."""
    return bo_chong_lan([dict(p) for p in pred_a] + [dict(p) for p in pred_b])


CAU_HINH: dict[str, dict] = {code: {"mo_ta": desc, "runner": None} for code, desc in _CAU_HINH_1}
for _ma, _fn in (("R", chay_R), ("A", chay_A), ("B", chay_B), ("C", chay_C), ("D", chay_D), ("E", chay_E),
                 ("G", chay_G), ("Hp", chay_Hp)):
    CAU_HINH[_ma]["runner"] = _fn


def lay_runner(ma):
    cfg = CAU_HINH.get(ma)
    if cfg is None:
        raise ChuaTrienKhai(f"Mã {ma!r} chưa triển khai: không có trong Bảng 1 nên không chạy gì.")
    if cfg["runner"] is None:
        raise ChuaTrienKhai(f"Mã {ma!r} chưa triển khai: chờ trưởng nhóm chốt giữ hay bỏ, nên không chạy gì.")
    return cfg["runner"]


def _ket_qua_tai_lieu(ma, text, policy, mh):
    """Chạy runner của mã trên một văn bản, trả dict {"pred", ["suspects"], ["pred_mac_dinh", ...]}."""
    out = CAU_HINH[ma]["runner"](text, policy, mh)
    if ma in ("R", "E"):
        return {"pred": _bam_nhan(out, text)}
    if ma in ("D", "Hp"):
        return {"pred": _bam_nhan(out.entities, text), "suspects": _bam_nghi_ngo(out.suspects, text)}
    if ma == "C":
        return out
    return {"pred": out}


# --------------------------------------------------------------------------------------- đọc/ghi

def _read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _kd():
    import kiem_dinh_b

    return kiem_dinh_b


def thu_muc_ma(run_dir, bang, ma):
    return Path(run_dir) / THU_MUC_PHIEN / ma_day_du(bang, ma)


def thu_muc_du_doan(run_dir, bang, ma):
    """Dự đoán lưu theo mã (không theo bảng): `run_dir/thuc_nghiem/du-doan/<mã>`. `bang` chỉ để kiểm mã có trong bảng."""
    mo_ta(bang, ma)
    return Path(run_dir) / THU_MUC_PHIEN / THU_MUC_DU_DOAN / ma


def thu_muc_ket_qua(run_dir, bang, ma):
    return thu_muc_ma(run_dir, bang, ma) / THU_MUC_KET_QUA


def thu_muc_tong_hop(run_dir, bang):
    return Path(run_dir) / THU_MUC_PHIEN / f"B{bang}"


def _doc_du_doan(folder, lock_sha256):
    """{id: bản ghi} của các dự đoán đã có (bỏ tệp bắt đầu bằng "_"); sai khóa thì dừng."""
    out = {}
    folder = Path(folder)
    if not folder.is_dir():
        return out
    for path in sorted(folder.glob("*.json")):
        if path.name.startswith("_"):
            continue
        record = _read(path)
        if record.get("lock_sha256") != lock_sha256:
            raise ValueError("Dự đoán đã có thuộc lần khóa khác (lock.json đã đổi). Muốn đo lại phải tạo RUN_ID mới.")
        out[record["id"]] = record
    return out


def _phien(settings):
    """(run, entry, docs, gold, lock_sha) sau khi kiểm khóa và nhãn."""
    kd = _kd()
    run = Path(settings["run_dir"])
    entry = kd.read_lock(settings)
    docs = kd.read(run / "inputs.json")
    gold, hashes = kd.load_gold(run, docs)
    if hashes != entry["gold_sha256"]:
        raise ValueError("Nhãn đã đổi sau khi khóa.")
    return run, entry, docs, gold, file_sha256(run / "lock.json")


def _ghi_nap(folder, ma, mh, n_chay):
    path = Path(folder) / "_nap.json"
    history = _read(path) if path.exists() else []
    history.append({"luc_utc": datetime.now(timezone.utc).isoformat(), "so_tai_lieu_chay": n_chay,
                    "device_khai_bao": getattr(mh, "device", None), "thong_tin": mh.thong_tin_cho(ma)})
    write_json(path, history)


# --------------------------------------------------------------------------------------- dự đoán

def _chay_ma(run, entry, docs, lock_sha, bang, ma, mh, done):
    """Chạy các tài liệu còn thiếu của một mã; ghi một tệp mỗi tài liệu."""
    folder = thu_muc_du_doan(run, bang, ma)
    folder.mkdir(parents=True, exist_ok=True)
    missing = [d for d in docs if d["id"] not in done]
    print(f"{ma}: {len(done)} tài liệu đã có, chạy {len(missing)}/{len(docs)}.", flush=True)
    policy = entry["policy"]
    nguon = {}
    if ma == "G":
        for src in ("A", "B"):
            have = _doc_du_doan(thu_muc_du_doan(run, bang, src), lock_sha)
            thieu = [d["id"] for d in docs if d["id"] not in have]
            if thieu:
                raise ValueError(f"G cần dự đoán đủ của A và B trước; {src} còn thiếu {len(thieu)}/{len(docs)} tài liệu. "
                                 "Chạy A và B trước (G không chạy lại mô hình).")
            nguon[src] = have
    else:
        mh.chuan_bi(ma)   # nạp lười: chỉ nạp tài nguyên mã này cần, một lần trong tiến trình
        _ghi_nap(folder, ma, mh, len(missing))
    for i, d in enumerate(missing, 1):
        text = d["text"]
        if unicodedata.normalize("NFC", text) != text:
            raise ValueError("Văn bản chưa ở NFC; vị trí dự đoán sẽ lệch đáp án.")
        if ma == "G":
            start = time.perf_counter()
            pa, pb = nguon["A"][d["id"]]["pred"], nguon["B"][d["id"]]["pred"]
            ket_qua = {"pred": chay_G(pa, pb)}
            elapsed = time.perf_counter() - start
            ket_qua["tu_du_doan"] = {src: _kd().canonical_hash(nguon[src][d["id"]]["pred"]) for src in ("A", "B")}
        else:
            mh.dong_bo(ma)
            start = time.perf_counter()
            ket_qua = _ket_qua_tai_lieu(ma, text, policy, mh)
            mh.dong_bo(ma)
            elapsed = time.perf_counter() - start
        record = {"schema": 2, "ma": ma, "id": d["id"], "lock_sha256": lock_sha, "pred": ket_qua.pop("pred"),
                  "elapsed_s": ket_qua.pop("elapsed_s", elapsed), "n_words": len(text.split()),
                  "thiet_bi": mh.thiet_bi(ma), **ket_qua}
        write_json(folder / (d["id"] + ".json"), record)
        extra = f", {len(record['suspects'])} chỗ cần duyệt" if "suspects" in record else ""
        print(f"[{ma}] {len(done) + i}/{len(docs)} {d['id']}: {len(record['pred'])} dự đoán{extra}, "
              f"{record['elapsed_s']:.3f}s", flush=True)
    print("HOÀN TẤT", ma, flush=True)


def du_doan(settings, ma, bang=1, mh=None):
    """Một mã (CLI cũ): đủ dự đoán rồi thì bị chặn (đo lại = RUN_ID mới); dở dang thì chạy tiếp phần thiếu."""
    lay_runner(ma)
    run, entry, docs, _gold, lock_sha = _phien(settings)
    done = _doc_du_doan(thu_muc_du_doan(run, bang, ma), lock_sha)
    if not [d for d in docs if d["id"] not in done]:
        raise FileExistsError(f"{ma_day_du(bang, ma)} đã đo đủ {len(docs)} tài liệu trong phiên này; không chạy lại. "
                              "Đo lại cần RUN_ID mới (và coi tập là đã lộ).")
    _chay_ma(run, entry, docs, lock_sha, bang, ma, mh or tao_mo_hinh(settings), done)


def _thu_tu(ma_list):
    """Sắp theo thứ tự chạy R → A → B → C → D → E → G → Hp; bỏ trùng."""
    order = {m: i for i, m in enumerate(MA_BANG1)}
    return sorted(dict.fromkeys(ma_list), key=lambda m: order.get(m, len(order)))


def du_doan_nhieu(settings, ma_list, bang=1, mh=None):
    """Nhiều mã trong một tiến trình (mô hình nạp một lần). Mã đã đủ: in "đã có" và bỏ qua; mã dở: chạy tiếp.
    Khóa sai ở bất kỳ mã nào: dừng trước khi chạy gì. Một mã lỗi không chặn các mã sau; cuối bước báo mã lỗi."""
    for ma in ma_list:
        mo_ta(bang, ma)
    if any(m in CHO_CHOT for m in ma_list):
        print(THONG_BAO_CHO_CHOT + " (bỏ qua, không tạo tệp).", flush=True)
    ma_list = [m for m in _thu_tu(ma_list) if m not in CHO_CHOT]
    run, entry, docs, _gold, lock_sha = _phien(settings)
    done = {ma: _doc_du_doan(thu_muc_du_doan(run, bang, ma), lock_sha) for ma in ma_list}   # kiểm khóa trước
    mh = mh or tao_mo_hinh(settings)
    loi = {}
    for ma in ma_list:
        if not [d for d in docs if d["id"] not in done[ma]]:
            print(f"{ma}: đã có đủ {len(docs)} tài liệu, bỏ qua.", flush=True)
            continue
        try:
            _chay_ma(run, entry, docs, lock_sha, bang, ma, mh, done[ma])
        except Exception as error:  # noqa: BLE001  (một mã lỗi không chặn mã khác)
            log = Path(settings["work"]) / f"private_error_{ma}.txt"
            log.parent.mkdir(parents=True, exist_ok=True)
            log.write_text(traceback.format_exc(), encoding="utf-8")
            shown = isinstance(error, (ChuaTrienKhai, ValueError, FileExistsError, FileNotFoundError, KeyError, ImportError))
            loi[ma] = type(error).__name__
            print(f"LỖI mã {ma}: {type(error).__name__} · {error if shown else ''} (chi tiết: {log.name})", flush=True)
    if loi:
        raise RuntimeError("Các mã lỗi: " + ", ".join(f"{m} ({t})" for m, t in loi.items()) + ". Các mã khác đã chạy.")
    print("HOÀN TẤT các mã:", ", ".join(ma_list), flush=True)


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


def dong_csv(bang, ma, ket_qua, ten=None, phuong_an=None):
    ci = ket_qua["ktc95"]
    row = [ten or ma_day_du(bang, ma), phuong_an or mo_ta(bang, ma), ket_qua["tp"], ket_qua["fp"], ket_qua["fn"],
           _so(ket_qua["precision"]), _so(ket_qua["recall"]), _so(ket_qua["f1"]), _so(ket_qua["f2"])]
    for k in ("precision", "recall", "f1", "f2"):
        row += [_so(ci[k]["thap"]), _so(ci[k]["cao"])]
    return row


def _goi_thu_vien():
    return _phien_ban("google-re2", "lxml", "pymupdf", "numpy", "scipy", "torch", "transformers", "gliner",
                      "presidio-analyzer", "spacy", "en_core_web_lg")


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


def _preflight(settings):
    path = Path(settings["work"]) / "preflight_ok.json"
    if not path.exists():
        return None
    ready = _read(path)
    return {k: ready.get(k) for k in ("model_sha256", "config_sha256", "second_detector", "tokenizer", "environment")}


def tao_manifest(settings, entry, bang, ma, du_doan_hash, n_bo, extra=None):
    kd = _kd()
    run = Path(settings["run_dir"])
    inventory = _read(run / "inventory.json")
    return {
        "schema": 2, "ma": ma_day_du(bang, ma), "phuong_an": mo_ta(bang, ma), "run_id": settings.get("run_id", RUN_ID_CHUNG),
        "dinh_nghia": DINH_NGHIA.get(ma), "chuan_hoa_chung": CHUAN_HOA_CHUNG,
        "tham_so": {"san_ung_vien_lai": SAN_UNG_VIEN, "nguong_openmed": NGUONG_OPENMED, "nguong_presidio": NGUONG_PRESIDIO},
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
        "ghi_chu_thoi_gian": GHI_CHU_THOI_GIAN,
        "mo_hinh_preflight": _preflight(settings),
        **(extra or {}),
    }


def _ghi_csv(path, header, rows):
    with Path(path).open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        for row in rows:
            writer.writerow(row)


def _dong_json(ten, phuong_an, ket_qua, bo):
    return {"ma": ten, "phuong_an": phuong_an, "tp": ket_qua["tp"], "fp": ket_qua["fp"], "fn": ket_qua["fn"],
            "precision": ket_qua["precision"], "recall": ket_qua["recall"], "f1": ket_qua["f1"], "f2": ket_qua["f2"],
            "n_du_doan": ket_qua["n_du_doan"], "ktc95": ket_qua["ktc95"],
            "bo_ngoai_bo_nhan": {"tong": sum(bo.values()), "theo_loai": dict(sorted(bo.items()))}}


def _cham_mot(records, key, codes, entry):
    """Lọc loại ngoài bộ nhãn rồi tính dòng Bảng 1 cho dự đoán ở khóa `key` của từng bản ghi."""
    bo = Counter()
    scored = []
    for r in records:
        kept, dropped = loc_nhan(r[key], codes)
        bo.update(dropped)
        scored.append({**r, "pred": kept})
    return tinh_bang1(scored, entry["bootstrap"], entry["seed"]), bo


def thong_ke_duyet(records):
    """Gánh duyệt (D, Hp): số chỗ cần duyệt mỗi tài liệu; độ chính xác LỎNG (chạm đáp án ≥ 1 ký tự không phải khoảng
    trắng, không xét loại); số mục tự che mang cờ."""
    n = sum(len(r["suspects"]) for r in records)
    hit = sum(len(cham_dap_an(r["text"], r["gold"], r["suspects"])) for r in records)
    co = Counter(f for r in records for p in r["pred_tho"] for f in p.get("flags", []))
    return {"so_cho_can_duyet": n, "tb_moi_tai_lieu": n / len(records) if records else None,
            "cham_dap_an": hit, "do_chinh_xac_long": hit / n if n else None,
            "cach_tinh": "lỏng: chạm đáp án ≥ 1 ký tự không phải khoảng trắng, không xét loại",
            "so_tai_lieu_co_cho_can_duyet": sum(1 for r in records if r["suspects"]),
            "so_muc_tu_che_co_co": sum(1 for r in records for p in r["pred_tho"] if p.get("flags")),
            "tu_che_theo_co": dict(sorted(co.items()))}


TEN_DONG_PHU = {
    "C_mac_dinh": "Presidio mặc định (AnalyzerEngine(), tiếng Anh) · tham khảo",
    "(b)": "tự che + chấp nhận hết chỗ cần duyệt (accept_suspects)",
    "(c)": "tự che + người duyệt lý tưởng (chỉ chỗ cần duyệt chạm đáp án; cận trên dùng đáp án)",
}


def _tinh_ma(settings, run, entry, docs, gold, lock_sha, bang, ma, n_bo, codes):
    """Ghi kết quả của một mã đã đủ dự đoán. Trả JSON kết quả."""
    kd = _kd()
    saved = _doc_du_doan(thu_muc_du_doan(run, bang, ma), lock_sha)
    thieu = [d["id"] for d in docs if d["id"] not in saved]
    if thieu:
        raise ValueError(f"Chưa đủ dự đoán ({len(thieu)}/{len(docs)} tài liệu thiếu). Chạy du-doan trước.")
    records = []
    for d in sorted(docs, key=lambda x: x["id"]):
        s = saved[d["id"]]
        rec = {"id": d["id"], "folder": d["folder"], "family": d["family"], "text": d["text"], "gold": gold[d["id"]],
               "pred": s["pred"], "pred_tho": s["pred"], "elapsed_s": s["elapsed_s"], "n_words": s["n_words"]}
        if "suspects" in s:
            rec["suspects"] = s["suspects"]
            rec["pred_b"] = chap_nhan(s["pred"], s["suspects"])
            rec["pred_c"] = chap_nhan(s["pred"], cham_dap_an(d["text"], gold[d["id"]], s["suspects"]))
        if "pred_mac_dinh" in s:
            rec["pred_mac_dinh"] = s["pred_mac_dinh"]
        records.append(rec)
    ket_qua, bo = _cham_mot(records, "pred", codes, entry)
    dong_phu = []
    if ma == "C":
        kq, b = _cham_mot(records, "pred_mac_dinh", codes, entry)
        dong_phu.append(_dong_json(f"B{bang}-C_mac_dinh", TEN_DONG_PHU["C_mac_dinh"], kq, b) | {"_kq": kq})
    if ma in ("D", "Hp"):
        for key, nhan in (("pred_b", "(b)"), ("pred_c", "(c)")):
            kq, b = _cham_mot(records, key, codes, entry)
            dong_phu.append(_dong_json(f"B{bang}-{ma} {nhan}", f"{mo_ta(bang, ma)} · {TEN_DONG_PHU[nhan]}", kq, b) | {"_kq": kq})
    giay = sum(r["elapsed_s"] for r in records)
    tu = max(1, sum(r["n_words"] for r in records))
    du_doan_hash = kd.canonical_hash([[r["id"], [(p["start"], p["end"], p["type"]) for p in r["pred_tho"]],
                                       [(s["start"], s["end"], s["type"]) for s in r.get("suspects", [])]] for r in records])
    thiet_bi = Counter(json.dumps(saved[r["id"]].get("thiet_bi"), sort_keys=True, ensure_ascii=False) for r in records)
    ket_qua_json = {
        "schema": 2, "ma": ma_day_du(bang, ma), "phuong_an": mo_ta(bang, ma), "bang": bang,
        "dinh_nghia": DINH_NGHIA.get(ma), "chuan_hoa_chung": CHUAN_HOA_CHUNG,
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
        "bo_ngoai_bo_nhan": {"tong": sum(bo.values()), "theo_loai": dict(sorted(bo.items())),
                             "ghi_chu": "Dự đoán có loại ngoài 14 mã đánh giá: giữ trong dự đoán thô, bỏ khi chấm, không tính FP."},
        "dong_phu": [{k: v for k, v in row.items() if k != "_kq"} for row in dong_phu],
        "thoi_gian": {"tong_giay": giay, "ms_tren_tu": 1000 * giay / tu, "ghi_chu": GHI_CHU_THOI_GIAN},
        "ghi_chu": "Dữ liệu đã dùng ở đợt kiểm định 10/12: số này là thăm dò, không phải CK07g.",
    }
    if ma in ("D", "Hp"):
        ket_qua_json["can_duyet"] = thong_ke_duyet(records)
    if ma == "C":
        ket_qua_json["thoi_gian"]["tong_giay_mac_dinh"] = sum(saved[r["id"]].get("elapsed_mac_dinh_s", 0.0) for r in records)
    nap_path = thu_muc_du_doan(run, bang, ma) / "_nap.json"
    extra = {"bo_ngoai_bo_nhan": ket_qua_json["bo_ngoai_bo_nhan"],
             "thiet_bi_du_doan": {k: v for k, v in thiet_bi.items()},
             "lan_nap": _read(nap_path) if nap_path.exists() else []}
    if ma == "G":
        extra["tu_du_doan"] = ["A", "B"]
    out = thu_muc_ket_qua(run, bang, ma)
    out.mkdir(parents=True, exist_ok=True)
    write_json(out / ten_tep(bang, ma, "_ket-qua.json"), ket_qua_json)
    rows = [dong_csv(bang, ma, ket_qua)] + [dong_csv(bang, ma, row["_kq"], row["ma"], row["phuong_an"]) for row in dong_phu]
    _ghi_csv(out / ten_tep(bang, ma, "_ket-qua.csv"), COT_CSV, rows)
    write_json(out / ten_tep(bang, ma, "_manifest.json"), tao_manifest(settings, entry, bang, ma, du_doan_hash, n_bo, extra))
    private = out / ten_tep(bang, ma, "_du-doan_PRIVATE.zip")
    with zipfile.ZipFile(private, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(ten_tep(bang, ma, "_du-doan.json"), json.dumps(records, ensure_ascii=False))
    print(f"\nBảng {bang} · {ma_day_du(bang, ma)} · {mo_ta(bang, ma)} · {ket_qua['n_tai_lieu']} tài liệu, "
          f"{ket_qua['n_dap_an']} thực thể đáp án, {ket_qua['n_ho_mau']} họ mẫu, bỏ thiếu nhãn {n_bo}, "
          f"dự đoán ngoài bộ nhãn bị bỏ {sum(bo.values())}")
    print("  ".join(COT_CSV[:9]))
    for row in rows:
        print("  ".join(str(x) for x in row[:9]))
    ci = ket_qua["ktc95"]
    print("KTC 95%: " + "; ".join(f"{k} {_so(ci[k]['thap'])}–{_so(ci[k]['cao'])}" for k in ("precision", "recall", "f1", "f2")))
    if "can_duyet" in ket_qua_json:
        cd = ket_qua_json["can_duyet"]
        print(f"Cần duyệt: {cd['so_cho_can_duyet']} chỗ, {cd['tb_moi_tai_lieu']:.2f}/tài liệu, độ chính xác lỏng "
              f"{_so(cd['do_chinh_xac_long'])}")
    print("Đã ghi:", out, flush=True)
    return ket_qua_json


def _n_bo(run):
    bo = Path(run) / "bo_qua_thieu_nhan.json"
    return len(_read(bo)) if bo.exists() else 0


def bang1(settings, ma, bang=1):
    """Một mã (CLI cũ): đọc dự đoán đã lưu, tính dòng Bảng 1 và ghi ba tệp kết quả + gói dự đoán riêng tư, rồi cập nhật
    tệp tổng hợp. Chạy lại cho cùng kết quả."""
    lay_runner(ma)
    run, entry, docs, gold, lock_sha = _phien(settings)
    ket_qua = _tinh_ma(settings, run, entry, docs, gold, lock_sha, bang, ma, _n_bo(run), set(nhan_danh_gia()))
    tong_hop(settings, bang)
    return ket_qua


def bang1_nhieu(settings, ma_list, bang=1):
    """Nhiều mã: tính mã nào đủ dự đoán, mã chưa đủ thì báo và bỏ qua; rồi ghi tệp tổng hợp 10 dòng và zip kết quả."""
    for ma in ma_list:
        mo_ta(bang, ma)
    if any(m in CHO_CHOT for m in ma_list):
        print(THONG_BAO_CHO_CHOT + ".", flush=True)
    run, entry, docs, gold, lock_sha = _phien(settings)
    codes, n_bo = set(nhan_danh_gia()), _n_bo(run)
    out = {}
    for ma in [m for m in _thu_tu(ma_list) if m not in CHO_CHOT]:
        saved = _doc_du_doan(thu_muc_du_doan(run, bang, ma), lock_sha)
        if len([d for d in docs if d["id"] in saved]) < len(docs):
            print(f"{ma}: chưa đủ dự đoán ({len(saved)}/{len(docs)}), ghi {KY_HIEU_CHUA_DO} trong bảng tổng hợp.", flush=True)
            continue
        out[ma] = _tinh_ma(settings, run, entry, docs, gold, lock_sha, bang, ma, n_bo, codes)
    tong_hop(settings, bang)
    return out


# --------------------------------------------------------------------------------------- tổng hợp cấp bảng

def ten_tong_hop(bang, run_id, duoi):
    return f"B{bang}_tong-hop_{run_id}{duoi}"


def ten_zip_ket_qua(bang, run_id):
    return f"B{bang}_ket-qua_{run_id}.zip"


def tong_hop(settings, bang=1):
    """Tệp tổng hợp cấp bảng (đủ 10 dòng theo thứ tự R, A, B, C, D, E, F, G, Hp, I; F, I = N/A; mã chưa có kết quả =
    CHƯA ĐO) và zip mọi tệp không PRIVATE xếp đúng cây `Bảng 1 - .../B1-<mã> - <mô tả>/ket-qua/`."""
    if bang != 1:
        raise KeyError("Tổng hợp hiện chỉ có cho Bảng 1.")
    run = Path(settings["run_dir"])
    run_id = settings.get("run_id", RUN_ID_CHUNG)
    dong, dong_csv_ = [], []
    for ma in THU_TU_BANG1:
        path = thu_muc_ket_qua(run, bang, ma) / ten_tep(bang, ma, "_ket-qua.json")
        if ma in CHO_CHOT:
            dong.append({"ma": ma_day_du(bang, ma), "phuong_an": mo_ta(bang, ma), "trang_thai": KY_HIEU_KHONG_AP_DUNG,
                         "ghi_chu": THONG_BAO_CHO_CHOT})
            dong_csv_.append([ma_day_du(bang, ma), mo_ta(bang, ma)] + [KY_HIEU_KHONG_AP_DUNG] * (len(COT_CSV) - 2)
                             + [KY_HIEU_KHONG_AP_DUNG])
        elif path.exists():
            r = _read(path)
            dong.append({"ma": r["ma"], "phuong_an": r["phuong_an"], "trang_thai": "đã đo",
                         **{k: r[k] for k in ("tp", "fp", "fn", "precision", "recall", "f1", "f2", "ktc95", "n_du_doan")},
                         "bo_ngoai_bo_nhan": r["bo_ngoai_bo_nhan"]["tong"], "dong_phu": r.get("dong_phu", []),
                         **({"can_duyet": r["can_duyet"]} if "can_duyet" in r else {})})
            dong_csv_.append(dong_csv(bang, ma, {"tp": r["tp"], "fp": r["fp"], "fn": r["fn"], "precision": r["precision"],
                                                "recall": r["recall"], "f1": r["f1"], "f2": r["f2"], "ktc95": r["ktc95"]})
                             + ["đã đo"])
        else:
            dong.append({"ma": ma_day_du(bang, ma), "phuong_an": mo_ta(bang, ma), "trang_thai": KY_HIEU_CHUA_DO})
            dong_csv_.append([ma_day_du(bang, ma), mo_ta(bang, ma)] + [KY_HIEU_CHUA_DO] * (len(COT_CSV) - 2)
                             + [KY_HIEU_CHUA_DO])
    folder = thu_muc_tong_hop(run, bang)
    folder.mkdir(parents=True, exist_ok=True)
    tong = {"schema": 1, "bang": bang, "ten_bang": BANG[bang][0], "run_id": run_id,
            "tao_luc_utc": datetime.now(timezone.utc).isoformat(), "cot": COT_CSV + ["Trạng thái"],
            "ky_hieu": {KY_HIEU_KHONG_AP_DUNG: "không áp dụng (F, I chờ trưởng nhóm chốt)",
                        KY_HIEU_CHUA_DO: "chưa có kết quả trong phiên này (không phải 0)"},
            "chuan_hoa_chung": CHUAN_HOA_CHUNG, "dinh_nghia": {m: DINH_NGHIA[m] for m in THU_TU_BANG1}, "dong": dong,
            "ghi_chu": "Dữ liệu đã dùng ở đợt kiểm định 10/12: số là thăm dò, không phải CK07g. Chưa có kiểm định cặp giữa các mã."}
    write_json(folder / ten_tong_hop(bang, run_id, ".json"), tong)
    _ghi_csv(folder / ten_tong_hop(bang, run_id, ".csv"), COT_CSV + ["Trạng thái"], dong_csv_)
    zip_path = folder / ten_zip_ket_qua(bang, run_id)
    bang_dir = thu_muc_bang_ten(bang)
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for duoi in (".csv", ".json"):
            archive.write(folder / ten_tong_hop(bang, run_id, duoi), f"{bang_dir}/{ten_tong_hop(bang, run_id, duoi)}")
        for ma in THU_TU_BANG1:
            src = thu_muc_ket_qua(run, bang, ma)
            if ma in CHO_CHOT or not src.is_dir():
                continue
            ma_dir = duong_dan(bang, ma)[1]
            for path in sorted(src.iterdir()):
                if path.is_file() and "PRIVATE" not in path.name:
                    archive.write(path, f"{bang_dir}/{ma_dir}/{THU_MUC_KET_QUA}/{path.name}")
    print(f"Tổng hợp Bảng {bang}: " + ", ".join(f"{d['ma'].split('-', 1)[1]} {d['trang_thai']}" for d in dong), flush=True)
    print("Zip kết quả (không có PRIVATE):", zip_path, flush=True)
    return tong


# --------------------------------------------------------------------------------------- Drive

def _tai_len(service, folder, files, media_factory):
    from benchmark_drive import FOLDER, _find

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
    return uploaded


def _kiem_cha(service, parent_id):
    from benchmark_drive import FOLDER

    parent = service.files().get(fileId=parent_id, fields="id,name,mimeType,capabilities(canAddChildren)",
                                 supportsAllDrives=True).execute()
    if parent["mimeType"] != FOLDER or not parent.get("capabilities", {}).get("canAddChildren"):
        raise PermissionError("Tài khoản Colab cần quyền thêm tệp vào thư mục Drive được chỉ định.")


def _media(media_factory):
    if media_factory is None:
        from googleapiclient.http import MediaFileUpload
        media_factory = lambda p: MediaFileUpload(str(p), resumable=True)  # noqa: E731
    return media_factory


def luu_drive(service, parent_id, bang, ma, run_id, thu_muc_nguon, *, media_factory=None):
    """Tải bốn tệp kết quả của mã lên `<parent>/ViGuard-thuc-nghiem/<bảng>/<mã>/<run_id>/`, kiểm MD5.

    Chỉ thêm hoặc cập nhật tệp cùng tên trong thư mục của phiên; không đổi quyền, không di chuyển hay xóa. Chạy lại không nhân bản.
    """
    from benchmark_drive import ensure_folder

    media_factory = _media(media_factory)
    _kiem_cha(service, parent_id)
    thu_muc_nguon = Path(thu_muc_nguon)
    files = [thu_muc_nguon / ten_tep(bang, ma, h) for h in ("_ket-qua.json", "_ket-qua.csv", "_manifest.json", "_du-doan_PRIVATE.zip")]
    absent = [f.name for f in files if not f.is_file()]
    if absent:
        raise FileNotFoundError("Chưa có tệp kết quả: " + ", ".join(absent) + ". Chạy bước bang1 trước.")
    bang_dir, ma_dir = duong_dan(bang, ma)
    folder = parent_id
    for name in (THU_MUC_GOC, bang_dir, ma_dir, run_id):
        folder = ensure_folder(service, folder, name)
    uploaded = _tai_len(service, folder, files, media_factory)
    return {"folder_id": folder, "url": f"https://drive.google.com/drive/folders/{folder}",
            "path": "/".join((THU_MUC_GOC, bang_dir, ma_dir, run_id)), "files": uploaded}


def luu_drive_bang(service, parent_id, bang, ma_list, run_id, run_dir, *, media_factory=None):
    """Một lần đăng nhập: mỗi mã trong `ma_list` đã có kết quả lên `<bảng>/<mã>/<run_id>/`; tệp tổng hợp và zip kết quả lên
    `<bảng>/<run_id>/`. Mã chưa có kết quả thì báo và bỏ qua."""
    from benchmark_drive import ensure_folder

    media_factory = _media(media_factory)
    _kiem_cha(service, parent_id)
    run = Path(run_dir)
    receipts, bo_qua = {}, []
    for ma in [m for m in _thu_tu(ma_list) if m not in CHO_CHOT]:
        src = thu_muc_ket_qua(run, bang, ma)
        if not (src / ten_tep(bang, ma, "_ket-qua.json")).is_file():
            bo_qua.append(ma)
            print(f"{ma}: chưa có kết quả, không tải.", flush=True)
            continue
        receipts[ma] = luu_drive(service, parent_id, bang, ma, run_id, src, media_factory=media_factory)
    folder_bang = thu_muc_tong_hop(run, bang)
    files = [folder_bang / ten_tong_hop(bang, run_id, ".csv"), folder_bang / ten_tong_hop(bang, run_id, ".json"),
             folder_bang / ten_zip_ket_qua(bang, run_id)]
    absent = [f.name for f in files if not f.is_file()]
    if absent:
        raise FileNotFoundError("Chưa có tệp tổng hợp: " + ", ".join(absent) + ". Chạy bước bang1 trước.")
    bang_dir = thu_muc_bang_ten(bang)
    folder = parent_id
    for name in (THU_MUC_GOC, bang_dir, run_id):
        folder = ensure_folder(service, folder, name)
    tong = {"folder_id": folder, "url": f"https://drive.google.com/drive/folders/{folder}",
            "path": "/".join((THU_MUC_GOC, bang_dir, run_id)), "files": _tai_len(service, folder, files, media_factory)}
    return {"ma": receipts, "bo_qua": bo_qua, "tong_hop": tong}


# --------------------------------------------------------------------------------------- CLI

def doc_ma_list(value):
    """"R" → ["R"]; "R,A" → ["R", "A"]; "all" → R A B C D E G Hp."""
    if value.strip().lower() == "all":
        return list(MA_BANG1)
    items = [v.strip() for v in value.split(",") if v.strip()]
    if not items:
        raise KeyError("Danh sách mã rỗng.")
    return items


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("step", choices=["du-doan", "bang1"])
    ap.add_argument("--settings", type=Path, required=True)
    ap.add_argument("--ma", required=True, help='một mã ("R"), danh sách ("R,A,B") hoặc "all"')
    ap.add_argument("--bang", type=int)
    ap.add_argument("--nhieu", action="store_true", help="chế độ nhiều mã (bỏ qua mã đã đủ) kể cả khi chỉ có một mã")
    args = ap.parse_args(argv)
    settings = _read(args.settings)
    bang = args.bang or settings.get("bang", 1)
    try:
        ma_list = doc_ma_list(args.ma)
        nhieu = args.nhieu or len(ma_list) > 1 or args.ma.strip().lower() == "all"
        if args.step == "du-doan":
            du_doan_nhieu(settings, ma_list, bang) if nhieu else du_doan(settings, ma_list[0], bang)
        else:
            bang1_nhieu(settings, ma_list, bang) if nhieu else bang1(settings, ma_list[0], bang)
    except Exception as error:  # noqa: BLE001
        log = Path(settings["work"]) / "private_last_error.txt"
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text(traceback.format_exc(), encoding="utf-8")
        shown = isinstance(error, (ChuaTrienKhai, ValueError, FileExistsError, FileNotFoundError, KeyError, RuntimeError))
        print("DỪNG:", type(error).__name__, "·", error if shown else "", flush=True)
        print("Chi tiết kỹ thuật ở", log, "(không gửi log dữ liệu cho agent; chỉ báo tên bước và loại lỗi).", flush=True)
        return 1
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
