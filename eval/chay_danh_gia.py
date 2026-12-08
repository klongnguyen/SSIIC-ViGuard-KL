"""Chạy toàn bộ thực nghiệm đánh giá (VL19) trên eval/data, ghi eval/results/ket_qua.json và bao_cao.md.

Chạy trong image Docker của api (có sẵn GLiNER), không mạng, dùng engine trong repo:

    docker run --rm --network none -v <repo>:/repo:ro -v <mo-hinh>:/models:ro -v <repo>/eval/results:/out \
        -e HF_HUB_OFFLINE=1 -e HF_HUB_CACHE=/models/hf-cache --entrypoint python viguard-api:vl18 \
        /repo/eval/chay_danh_gia.py --models /models --out /out

Thực nghiệm:
  1. So sánh cấu hình (ablation): regex định danh / GLiNER thuần / GLiNER + hậu xử lý / regex + GLiNER /
     ViGuard đầy đủ (thêm quy tắc địa chỉ theo nhãn, tên doanh nghiệp) / ViGuard với mô hình gliner_multi_pii-v1.
  2. Dò ngưỡng của mô hình (0,20–0,70) trên ViGuard đầy đủ.
  3. Độ bền: văn bản dấu tổ hợp (NFD), văn bản không dấu, không có chính sách phòng, tệp .docx.
  4. Độ trễ theo độ dài văn bản, RAM.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import platform
import resource
import sys
import time
import unicodedata
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "engine"))
sys.path.insert(0, str(HERE))

from metrics import Span, bootstrap_ci, detection_scores, f_beta, protection, protection_summary  # noqa: E402
from viguard_engine import GlinerModel, Mode, detect, mask_docx, normalize  # noqa: E402
from viguard_engine.detect import _detect_regex, _resolve_overlaps  # noqa: E402
from viguard_engine.custom import detect_keywords, detect_regex_rules  # noqa: E402
from viguard_engine.ner import DEFAULT_LABELS, chunk_spans, detect_with_model  # noqa: E402

POLICY = json.loads((HERE / "chinh_sach.json").read_text(encoding="utf-8"))
POLICY.pop("ghi_chu", None)

# GLiNER thuần: hỏi mô hình mọi loại bằng tên tiếng Anh (zero-shot), không regex, không hậu xử lý
RAW_PROMPTS = {
    "person name": "HO_TEN", "organization": "TO_CHUC", "address": "DIA_CHI", "email": "EMAIL",
    "phone number": "SDT", "national id number": "CCCD", "tax code": "MST", "bank account number": "STK",
    "credit card number": "SO_THE", "project code name": "MA_DU_AN",
}


class CachedModel:
    """Gọi mô hình một lần ở ngưỡng thấp, lọc lại theo ngưỡng được hỏi.

    Với cách giải mã tham lam của GLiNER (chọn đoạn điểm cao trước, bỏ đoạn chồng lấn), kết quả ở ngưỡng t
    đúng bằng kết quả ở ngưỡng thấp hơn rồi lọc điểm >= t, nên dò ngưỡng không cần chạy lại mô hình.
    """

    FLOOR = 0.1

    def __init__(self, model):
        self.model = model
        self.name = model.name
        self.cache: dict = {}

    def predict(self, texts, prompts, threshold):
        key = (tuple(texts), tuple(prompts))
        if key not in self.cache:
            self.cache[key] = self.model.predict(list(texts), list(prompts), min(threshold, self.FLOOR))
        return [[p for p in preds if p["score"] >= threshold] for preds in self.cache[key]]


def load_data(data_dir: Path):
    docs = []
    for lab in sorted(data_dir.glob("*.labels.json")):
        meta = json.loads(lab.read_text(encoding="utf-8"))
        text = (data_dir / meta["document"]).read_text(encoding="utf-8")
        gold = [Span(e["start"], e["end"], e["type"]) for e in meta["entities"]]
        for e in meta["entities"]:
            assert text[e["start"]:e["end"]] == e["text"], (lab.name, e)
        docs.append({"ten": lab.name.removesuffix(".labels.json"), "text": text, "gold": gold, "nhan": meta["entities"]})
    return docs


def spans(entities) -> list[Span]:
    return [Span(e.start, e.end, e.type) for e in entities]


# --- Các cấu hình ---

def cfg_regex(text, model):
    t = normalize(text)
    ents = _detect_regex(t) + detect_regex_rules(t, POLICY["regex"]) + detect_keywords(t, POLICY["keywords"])
    return _resolve_overlaps(t, ents)


def cfg_gliner_raw(text, model, threshold=0.5):
    from viguard_engine.entities import Entity, EntitySource

    t = normalize(text)
    parts = chunk_spans(t)
    preds = model.predict([t[a:b] for a, b in parts], list(RAW_PROMPTS), threshold)
    best = {}
    for (offset, _), ps in zip(parts, preds):
        for p in ps:
            s, e, typ = offset + p["start"], offset + p["end"], RAW_PROMPTS[p["label"]]
            if (s, e, typ) not in best or p["score"] > best[(s, e, typ)].score:
                best[(s, e, typ)] = Entity(s, e, typ, t[s:e], float(p["score"]), EntitySource.GLINER)
    return _resolve_overlaps(t, list(best.values()))


def cfg_gliner_post(text, model):
    t = normalize(text)
    return _resolve_overlaps(t, detect_with_model(t, model, list(DEFAULT_LABELS)))


def cfg_regex_gliner(text, model):
    t = normalize(text)
    ents = cfg_regex(t, None) + detect_with_model(t, model, list(DEFAULT_LABELS))
    return _resolve_overlaps(t, ents)


def cfg_viguard(text, model, policy=POLICY):
    return detect(text, policy, model)


CONFIGS = [
    ("regex", "Regex định danh + nhãn phòng ban", cfg_regex),
    ("gliner_tho", "GLiNER thuần (10 nhãn zero-shot)", cfg_gliner_raw),
    ("gliner_hau_xu_ly", "GLiNER + hậu xử lý (3 nhãn)", cfg_gliner_post),
    ("regex_gliner", "Regex + GLiNER + hậu xử lý", cfg_regex_gliner),
    ("viguard", "ViGuard đầy đủ (thêm quy tắc địa chỉ, tên doanh nghiệp)", cfg_viguard),
]


def evaluate(docs, run, model, text_of=lambda d: d["text"]):
    per_doc_pred, prot, times = [], [], []
    for d in docs:
        t0 = time.perf_counter()
        ents = run(text_of(d), model)
        times.append(time.perf_counter() - t0)
        pred = spans(ents)
        per_doc_pred.append((d["gold"], pred))
        prot.append(protection(d["text"], d["gold"], pred))
    strict = detection_scores(per_doc_pred, "strict")
    overlap = detection_scores(per_doc_pred, "overlap")
    pairs = list(zip(per_doc_pred, prot))
    ci_f2 = bootstrap_ci(pairs, lambda s: detection_scores([x[0] for x in s], "strict")["tong"]["f2"])
    ci_kin = bootstrap_ci(pairs, lambda s: protection_summary([x[1] for x in s])["ti_le_che_kin"])
    return {
        "chat": strict, "chong_lan": overlap, "bao_mat": protection_summary(prot),
        "ci95_f2_chat": ci_f2, "ci95_che_kin": ci_kin,
        "thoi_gian_s": {"tong": sum(times), "tb_tai_lieu": sum(times) / len(times), "max": max(times)},
        "_pred": per_doc_pred,
    }


def errors(docs, result):
    """Liệt kê bỏ sót / bắt thừa (khớp chặt) để phân tích lỗi. Dữ liệu đều là giả."""
    out = []
    for d, (gold, pred) in zip(docs, result["_pred"]):
        gs = {(g.start, g.end, g.type) for g in gold}
        ps = {(p.start, p.end, p.type) for p in pred}
        for s, e, t in sorted(gs - ps):
            got = [f"{p.type}:{d['text'][p.start:p.end]}" for p in pred if p.start < e and s < p.end]
            out.append({"tai_lieu": d["ten"], "loai_loi": "bo_sot", "type": t, "text": d["text"][s:e], "he_thong": got})
        for s, e, t in sorted(ps - gs):
            if not any(g[0] < e and s < g[1] and g[2] == t for g in gs):
                out.append({"tai_lieu": d["ten"], "loai_loi": "bat_thua", "type": t, "text": d["text"][s:e]})
    return out


def strip_accents(text: str) -> str:
    """Bỏ dấu từng ký tự, giữ nguyên độ dài để vị trí đáp án không đổi."""
    out = []
    for ch in text:
        base = "".join(c for c in unicodedata.normalize("NFD", ch) if not unicodedata.combining(c))
        base = base.replace("đ", "d").replace("Đ", "D")
        out.append(base if len(base) == 1 else ch)
    return "".join(out)


def docx_leaks(docs, model, data_dir: Path):
    """Che tệp .docx rồi tìm nguyên văn từng giá trị đáp án trong mọi phần XML của tệp xuất."""
    rows = []
    for d in docs:
        path = data_dir / f"{d['ten']}.docx"
        if not path.exists():
            continue
        t0 = time.perf_counter()
        res = mask_docx(path.read_bytes(), lambda t: detect(t, POLICY, model), Mode.REVERSIBLE)
        dt = time.perf_counter() - t0
        xml = ""
        with zipfile.ZipFile(io.BytesIO(res.content)) as z:
            for n in z.namelist():
                xml += z.read(n).decode("utf-8", "replace")
        values = {e["text"] for e in d["nhan"]}
        found = sorted(v for v in values if v in xml or v.replace("&", "&amp;") in xml)
        rows.append({"tai_lieu": d["ten"], "gia_tri": len(values), "con_nguyen_van": len(found),
                     "danh_sach": found, "thuc_the_he_thong": len(res.entities), "thoi_gian_s": dt})
    return rows


def maxrss_mb() -> float:
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024


def cpu_name() -> str:
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default="/models")
    ap.add_argument("--data", default=str(HERE / "data"), help="thư mục có .txt, .labels.json (và .docx nếu có)")
    ap.add_argument("--out", default=str(HERE / "results"))
    ap.add_argument("--nhanh", action="store_true", help="bỏ qua đo độ trễ theo độ dài")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    import gliner
    import torch

    data_dir = Path(args.data)
    docs = load_data(data_dir)
    if not docs:
        sys.exit(f"Không có tệp .labels.json nào trong {data_dir}")
    rss0 = maxrss_mb()
    t0 = time.perf_counter()
    base = GlinerModel(Path(args.models) / "gliner_multi-v2.1")
    load_s = time.perf_counter() - t0
    rss_model = maxrss_mb()
    base.predict(["Khởi động mô hình."], ["person name"], 0.5)  # làm nóng

    report = {
        "moi_truong": {
            "cpu": cpu_name(), "so_luong": os.cpu_count(), "torch_threads": torch.get_num_threads(),
            "python": platform.python_version(), "torch": torch.__version__, "gliner": getattr(gliner, "__version__", "?"),
            "commit": os.environ.get("VIGUARD_COMMIT", "?"), "ngay": time.strftime("%d/%m/%Y %H:%M"),
            "mang": "không (docker --network none)" if os.environ.get("VIGUARD_NO_NET") else "?",
        },
        "du_lieu": {
            "thu_muc": data_dir.name, "so_tai_lieu": len(docs), "so_tu": sum(len(d["text"].split()) for d in docs),
            "so_thuc_the": sum(len(d["gold"]) for d in docs),
            "theo_loai": {t: sum(1 for d in docs for g in d["gold"] if g.type == t)
                          for t in sorted({g.type for d in docs for g in d["gold"]})},
        },
        "mo_hinh": {"nap_s": load_s, "ram_truoc_mb": rss0, "ram_sau_nap_mb": rss_model},
    }

    # 1. Độ trễ thật (mô hình chưa có bộ nhớ đệm) của ViGuard đầy đủ, đo trước khi bật bộ nhớ đệm
    cold = evaluate(docs, cfg_viguard, base)
    report["do_tre_viguard"] = cold["thoi_gian_s"]

    model = CachedModel(base)
    results = {}
    for key, name, run in CONFIGS:
        r = evaluate(docs, run, model)
        results[key] = r
        print(f"{name}: F2={r['chat']['tong']['f2']:.3f} che kín={r['bao_mat']['ti_le_che_kin']:.3f}", flush=True)
    pii_path = Path(args.models) / "gliner_multi_pii-v1"
    if pii_path.exists():
        try:
            pii = CachedModel(GlinerModel(pii_path))
            results["viguard_pii"] = evaluate(docs, cfg_viguard, pii)
            CONFIGS.append(("viguard_pii", "ViGuard đầy đủ, mô hình gliner_multi_pii-v1", cfg_viguard))
            del pii
        except Exception as exc:  # mô hình phụ, không bắt buộc
            report["loi_mo_hinh_pii"] = repr(exc)
    report["cau_hinh"] = {k: n for k, n, _ in CONFIGS}
    report["so_sanh"] = {k: {x: v for x, v in r.items() if x != "_pred"} for k, r in results.items()}
    (out / "loi_viguard.json").write_text(json.dumps(errors(docs, results["viguard"]), ensure_ascii=False, indent=1),
                                          encoding="utf-8")

    # 2. Dò ngưỡng
    sweep = []
    for t in [x / 100 for x in range(20, 75, 5)]:
        pol = {**POLICY, "labels": [{"code": lb.code, "threshold": t} for lb in DEFAULT_LABELS]}
        r = evaluate(docs, lambda text, m, p=pol: cfg_viguard(text, m, p), model)
        row = {"nguong": t, "f2_chat": r["chat"]["tong"]["f2"], "che_kin": r["bao_mat"]["ti_le_che_kin"],
               "che_thua": r["bao_mat"]["ti_le_che_thua"]}
        for typ in ("HO_TEN", "TO_CHUC", "DIA_CHI"):
            s = r["chong_lan"]["theo_loai"].get(typ, {})
            row[typ] = {"p": s.get("precision", 0), "r": s.get("recall", 0), "f2": s.get("f2", 0)}
        sweep.append(row)
    report["do_nguong"] = sweep

    # 3. Độ bền
    robust = {}
    for key, text_of in (
        ("nfd", lambda d: unicodedata.normalize("NFD", d["text"])),
        ("khong_dau", lambda d: strip_accents(d["text"])),
    ):
        r = evaluate(docs, cfg_viguard, model, text_of)
        robust[key] = {x: v for x, v in r.items() if x != "_pred"}
    r = evaluate(docs, lambda text, m: cfg_viguard(text, m, None), model)
    robust["khong_chinh_sach"] = {x: v for x, v in r.items() if x != "_pred"}
    robust["docx"] = docx_leaks(docs, model, data_dir)
    report["do_ben"] = robust

    # 4. Độ trễ theo độ dài (mô hình thật, không bộ nhớ đệm)
    if not args.nhanh:
        corpus = " ".join(d["text"] for d in docs).split()
        scale = []
        for n in (250, 500, 1000, 2000, 5000, 10000):
            words = (corpus * (n // len(corpus) + 1))[:n]
            text = " ".join(words)
            t0 = time.perf_counter()
            detect(text, POLICY, base)
            scale.append({"so_tu": n, "so_ky_tu": len(text), "thoi_gian_s": time.perf_counter() - t0})
            print(f"{n} từ: {scale[-1]['thoi_gian_s']:.2f}s", flush=True)
        report["do_tre_theo_do_dai"] = scale
    report["mo_hinh"]["ram_dinh_mb"] = maxrss_mb()

    (out / "ket_qua.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print("Đã ghi", out / "ket_qua.json")


if __name__ == "__main__":
    main()
