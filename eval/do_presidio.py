"""Đối chứng Presidio (CK16) trên bộ giả VL03 (eval/data, 12 tài liệu, 204 thực thể).

Hai cấu hình Presidio, chốt TRƯỚC khi chạy, không chỉnh sau khi thấy kết quả:

  presidio_mac_dinh  AnalyzerEngine() như khi cài (spaCy en_core_web_lg, mọi bộ nhận diện có sẵn, ngôn ngữ "en",
                     không đặt ngưỡng). Loại của Presidio đổi sang mã ViGuard theo MAP_DEFAULT; loại không có tương ứng
                     (DATE_TIME, URL, NRP...) bị bỏ, không tính là bắt thừa.
  presidio_vn        Presidio cấu hình cho tiếng Việt như một kỹ sư làm trong một buổi: bộ nhận diện theo mẫu (regex)
                     cho SĐT, CCCD, CMND, MST, STK, hộ chiếu, BHXH kèm từ ngữ cảnh tiếng Việt (cơ chế tăng điểm theo
                     ngữ cảnh của Presidio), email và thẻ tín dụng (Luhn) có sẵn, cộng GLiNER gliner_multi-v2.1 cắt đoạn
                     và ngưỡng ĐÚNG NHƯ ViGuard cho họ tên, tổ chức, địa chỉ. Không dùng bộ kiểm tra hợp lệ, luật địa chỉ,
                     luật tên doanh nghiệp, chính sách phòng ban hay W1/W2 của ViGuard. Ngưỡng phân tích 0,4.

So cùng lượt với regex_gliner và viguard (đúng như eval/chay_danh_gia.py), cùng mô hình đã nạp.
Kết quả là THĂM DÒ trên bộ giả dự án tự sinh và đã dùng để phát triển luật: thiên về ViGuard, không phải kiểm chứng
độc lập. Chồng lấn giữa các dự đoán của Presidio xử lý tham lam: điểm cao trước, dài hơn trước.

Chạy (cần presidio-analyzer, spacy, en_core_web_lg, gliner theo constraints.txt; không cần mạng):
    HF_HUB_OFFLINE=1 HF_HUB_CACHE=<mo-hinh>/hf-cache python eval/do_presidio.py --models <mo-hinh> --out eval/runs/presidio
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "engine"))
sys.path.insert(0, str(HERE))

from chay_danh_gia import CachedModel, cfg_regex_gliner, cfg_viguard, evaluate, load_data  # noqa: E402
from metrics import Span  # noqa: E402
from viguard_engine import normalize  # noqa: E402
from viguard_engine.ner import DEFAULT_LABELS, chunk_spans  # noqa: E402

MAP_DEFAULT = {"PERSON": "HO_TEN", "EMAIL_ADDRESS": "EMAIL", "PHONE_NUMBER": "SDT", "LOCATION": "DIA_CHI",
               "ORGANIZATION": "TO_CHUC", "CREDIT_CARD": "SO_THE", "IBAN_CODE": "STK", "US_BANK_NUMBER": "STK",
               "US_PASSPORT": "HO_CHIEU"}
VN_THRESHOLD = 0.4
# (mã, mẫu, điểm gốc, từ ngữ cảnh). Presidio so từ ngữ cảnh với từng từ quanh kết quả, nên mỗi từ ngữ cảnh là một từ.
VN_PATTERNS = [
    ("SDT", r"(?<![\d+])(?:\+?84|0)[35789]\d(?:[ .-]?\d){7}(?!\d)", 0.5,
     ["sđt", "đt", "điện", "thoại", "di", "động", "phone", "tel", "hotline", "liên", "zalo"]),
    ("SDT", r"(?<!\d)02\d{1,2}[ .-]?\d{3,4}[ .-]?\d{4}(?!\d)", 0.3, ["sđt", "đt", "điện", "thoại", "phone", "tel", "fax"]),
    ("CCCD", r"(?<!\d)0\d{11}(?!\d)", 0.4, ["cccd", "căn", "cước", "định", "danh"]),
    ("CMND", r"(?<!\d)\d{9}(?!\d)", 0.2, ["cmnd", "chứng", "minh"]),
    ("MST", r"(?<!\d)\d{10}(?:-\d{3})?(?!\d)", 0.3, ["mst", "thuế", "tax"]),
    ("STK", r"(?<!\d)\d{8,15}(?!\d)", 0.1, ["stk", "khoản", "account", "ngân", "hàng"]),
    ("HO_CHIEU", r"\b[A-Z]\d{7,8}\b", 0.3, ["hộ", "chiếu", "passport"]),
    ("BHXH", r"(?<!\d)\d{10}(?!\d)", 0.1, ["bhxh", "bảo", "hiểm"]),
]
GLINER_CODES = ("HO_TEN", "TO_CHUC", "DIA_CHI")


def resolve(found):
    """[(start, end, type, score)] -> Span không chồng lấn: điểm cao trước, đoạn dài trước."""
    kept = []
    for s, e, t, sc in sorted(found, key=lambda x: (-x[3], -(x[1] - x[0]), x[0])):
        if all(e <= a or s >= b for a, b, _ in kept):
            kept.append((s, e, t))
    return [Span(s, e, t) for s, e, t in sorted(kept)]


def default_engine():
    from presidio_analyzer import AnalyzerEngine
    return AnalyzerEngine()


def run_default(engine):
    def run(text, _model):
        t = normalize(text)
        res = engine.analyze(text=t, language="en")
        return resolve([(r.start, r.end, MAP_DEFAULT[r.entity_type], r.score) for r in res if r.entity_type in MAP_DEFAULT])
    return run


def vn_engine(model):
    from presidio_analyzer import AnalyzerEngine, EntityRecognizer, Pattern, PatternRecognizer, RecognizerRegistry, RecognizerResult
    from presidio_analyzer.nlp_engine import NlpEngineProvider
    from presidio_analyzer.predefined_recognizers import CreditCardRecognizer, EmailRecognizer

    class GlinerChunks(EntityRecognizer):
        """GLiNER như ViGuard dùng: cùng mô hình, cùng cách cắt đoạn gối đầu, cùng câu nhắc và ngưỡng từng nhãn."""

        def __init__(self):
            self.labels = {lab.prompt: lab for lab in DEFAULT_LABELS if lab.code in GLINER_CODES}
            super().__init__(supported_entities=list(GLINER_CODES), supported_language="vi", name="GlinerChunks")

        def load(self):
            pass

        def analyze(self, text, entities, nlp_artifacts=None):
            parts = chunk_spans(text)
            floor = min(lab.threshold for lab in self.labels.values())
            preds = model.predict([text[a:b] for a, b in parts], list(self.labels), floor)
            out = []
            for (offset, _), ps in zip(parts, preds):
                for p in ps:
                    lab = self.labels[p["label"]]
                    if p["score"] >= lab.threshold:
                        out.append(RecognizerResult(lab.code, offset + p["start"], offset + p["end"], float(p["score"])))
            return out

    provider = NlpEngineProvider(nlp_configuration={
        "nlp_engine_name": "spacy", "models": [{"lang_code": "vi", "model_name": "en_core_web_lg"}],
        # spaCy tiếng Anh chỉ dùng để tách từ cho bước tăng điểm theo ngữ cảnh; bỏ nhãn NER của nó
        "ner_model_configuration": {"labels_to_ignore": ["PERSON", "PER", "ORG", "GPE", "LOC", "NORP", "FAC", "DATE",
                                                         "TIME", "MONEY", "CARDINAL", "ORDINAL", "PERCENT", "QUANTITY",
                                                         "EVENT", "LAW", "LANGUAGE", "PRODUCT", "WORK_OF_ART"]}})
    registry = RecognizerRegistry(supported_languages=["vi"])
    for i, (code, regex, score, context) in enumerate(VN_PATTERNS):
        registry.add_recognizer(PatternRecognizer(supported_entity=code, name=f"vn_{code}_{i}", supported_language="vi",
                                                  patterns=[Pattern(f"{code}_{i}", regex, score)], context=context))
    registry.add_recognizer(EmailRecognizer(supported_language="vi"))
    registry.add_recognizer(CreditCardRecognizer(supported_language="vi", context=["thẻ", "visa", "mastercard", "card"]))
    registry.add_recognizer(GlinerChunks())
    return AnalyzerEngine(nlp_engine=provider.create_engine(), registry=registry, supported_languages=["vi"])


def run_vn(engine):
    vn_map = {"EMAIL_ADDRESS": "EMAIL", "CREDIT_CARD": "SO_THE"}

    def run(text, _model):
        t = normalize(text)
        res = engine.analyze(text=t, language="vi", score_threshold=VN_THRESHOLD)
        return resolve([(r.start, r.end, vn_map.get(r.entity_type, r.entity_type), r.score) for r in res])
    return run


def _row(name, label, result):
    tong = result["chat"]["tong"]
    bm = result["bao_mat"]
    return {"cau_hinh": name, "mo_ta": label, "precision": tong["precision"], "recall": tong["recall"], "f2": tong["f2"],
            "f2_ktc95": list(result["ci95_f2_chat"]), "che_kin": bm["ti_le_che_kin"], "lo_hoan_toan": bm["ti_le_lo_hoan_toan"],
            "che_thua": bm["ti_le_che_thua"], "giay": result["thoi_gian_s"]["tong"],
            "recall_theo_loai": {t: v["recall"] for t, v in result["chat"]["theo_loai"].items() if v["dap_an"]},
            "recall_chong_lan_theo_loai": {t: v["recall"] for t, v in result["chong_lan"]["theo_loai"].items() if v["dap_an"]},
            "recall_chong_lan": result["chong_lan"]["tong"]["recall"]}


def write_markdown(report, path):
    f = lambda x: "–" if x is None else f"{x:.3f}"  # noqa: E731
    lines = [f"# Đối chứng Presidio trên bộ giả VL03 ({report['du_lieu']['so_tai_lieu']} tài liệu, "
             f"{report['du_lieu']['so_thuc_the']} thực thể)", "",
             "Thăm dò: bộ giả do dự án tự sinh và đã dùng để phát triển luật ViGuard, nên thiên về ViGuard. "
             "F2 khớp chặt, KTC 95% bootstrap theo tài liệu; che kín/lộ hoàn toàn không xét loại. "
             "Không so thời gian: các cấu hình dùng chung bộ đệm kết quả GLiNER. MA_DU_AN cần chính sách phòng ban "
             "(eval/chinh_sach.json); hai cấu hình Presidio không nạp chính sách này.", "",
             "| Cấu hình | P | R | F2 chặt (KTC 95%) | Recall chồng lấn | Che kín | Lộ hoàn toàn | Che thừa |",
             "|---|---|---|---|---|---|---|---|"]
    for r in report["cau_hinh"]:
        lines.append(f"| {r['cau_hinh']} | {f(r['precision'])} | {f(r['recall'])} | {f(r['f2'])} "
                     f"({f(r['f2_ktc95'][0])}–{f(r['f2_ktc95'][1])}) | {f(r['recall_chong_lan'])} | {f(r['che_kin'])} | "
                     f"{f(r['lo_hoan_toan'])} | {f(r['che_thua'])} |")
    types = sorted({t for r in report["cau_hinh"] for t in r["recall_theo_loai"]})
    lines += ["", "Recall theo loại, khớp chặt / chồng lấn cùng loại:", "",
              "| Loại | " + " | ".join(r["cau_hinh"] for r in report["cau_hinh"]) + " |",
              "|---|" + "---|" * len(report["cau_hinh"])]
    for t in types:
        lines.append(f"| {t} | " + " | ".join(f"{f(r['recall_theo_loai'].get(t))} / {f(r['recall_chong_lan_theo_loai'].get(t))}"
                                              for r in report["cau_hinh"]) + " |")
    lines += ["", f"Phiên bản: {json.dumps(report['phien_ban'], ensure_ascii=False)}"]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--models", required=True)
    ap.add_argument("--out", default=str(HERE / "runs" / "presidio"))
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    from importlib.metadata import version

    import spacy
    from viguard_engine import GlinerModel

    docs = load_data()
    model = CachedModel(GlinerModel(Path(args.models) / "gliner_multi-v2.1"))
    model.predict(["Khởi động mô hình."], ["person name"], 0.5)
    t0 = time.perf_counter()
    default, vn = default_engine(), vn_engine(model)
    load_s = time.perf_counter() - t0
    configs = [
        ("presidio_mac_dinh", "Presidio mặc định (spaCy en_core_web_lg, tiếng Anh)", run_default(default)),
        ("presidio_vn", "Presidio cấu hình tiếng Việt + GLiNER như ViGuard", run_vn(vn)),
        ("regex_gliner", "Regex + GLiNER + hậu xử lý (ViGuard bỏ luật địa chỉ/doanh nghiệp)", cfg_regex_gliner),
        ("viguard", "ViGuard đầy đủ (mã hiện tại)", cfg_viguard),
    ]
    report = {"du_lieu": {"so_tai_lieu": len(docs), "so_thuc_the": sum(len(d["gold"]) for d in docs)},
              "phien_ban": {"presidio_analyzer": version("presidio-analyzer"), "spacy": spacy.__version__,
                            "en_core_web_lg": version("en_core_web_lg"), "gliner": version("gliner"),
                            "nap_presidio_giay": round(load_s, 1)},
              "giao_thuc": {"map_mac_dinh": MAP_DEFAULT, "nguong_vn": VN_THRESHOLD,
                            "mau_vn": [[c, r, s, ctx] for c, r, s, ctx in VN_PATTERNS]},
              "cau_hinh": []}
    for name, label, run in configs:
        res = evaluate(docs, run, model)
        res.pop("_pred")
        report["cau_hinh"].append(_row(name, label, res))
        print(name, f"F2 {res['chat']['tong']['f2']:.3f}", flush=True)
    (out / "ket_qua.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    write_markdown(report, out / "bao_cao.md")
    print((out / "bao_cao.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
