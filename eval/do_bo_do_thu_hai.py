"""Đo bộ dò thứ hai (tầng "nghi ngờ") trên bộ giả VL03 (eval/data, 12 tài liệu giả, 204 thực thể).

Câu hỏi: ngoài ViGuard đầy đủ (luật + GLiNER + chính sách), bộ dò thứ hai (OpenMed PII tiếng Việt) bắt thêm được
bao nhiêu chỗ ViGuard còn lộ, và phải đổi bằng bao nhiêu nghi ngờ thừa cho người duyệt?

Giao thức, khóa TRƯỚC khi chạy (không chọn cấu hình sau khi thấy kết quả):
  - Cấu hình chính: word_mode="first", min_score=0.5 (mặc định của engine). Các cấu hình khác chỉ là phân tích độ nhạy.
  - Không chỉnh luật, mô hình, ngưỡng nào của ViGuard. ViGuard = detect(text, chinh_sach.json, GLiNER), đúng như số chính thức.
  - Hai cận của người duyệt: "chấp nhận hết" (mọi nghi ngờ được che) và "lý tưởng" (chỉ che nghi ngờ chạm đáp án).
    Người duyệt thật nằm giữa; số đo này không đo hành vi của người duyệt.
  - Kết quả là THĂM DÒ: bộ giả do dự án tự sinh, dùng để phát triển luật, và mô hình thứ hai học từ dữ liệu tổng hợp
    nên có thể quen kiểu câu này. Không dùng làm kiểm chứng độc lập, không thay số chính thức.

Chạy (cần gliner, torch, transformers, google-re2 theo constraints.txt; không cần mạng):

    HF_HUB_OFFLINE=1 HF_HUB_CACHE=<mo-hinh>/hf-cache python eval/do_bo_do_thu_hai.py --models <mo-hinh> --out eval/runs/bo_do_thu_hai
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

from chay_danh_gia import CONFIGS as BASE_CONFIGS  # noqa: E402
from chay_danh_gia import POLICY, CachedModel, evaluate, load_data, strip_accents  # noqa: E402
from metrics import Span, bootstrap_ci, detection_scores, protection, protection_summary  # noqa: E402
from viguard_engine import GlinerModel, TokenClassifierModel, detect, find_suspects, normalize  # noqa: E402

PRIMARY = ("first", 0.5)
CONFIGS = [PRIMARY, ("first", 0.3), ("first", 0.7), ("max", 0.5)]


class CachedWords:
    """Chạy bộ dò thứ hai một lần cho mỗi (chế độ, văn bản); đổi ngưỡng không phải chạy lại mô hình."""

    def __init__(self, model: TokenClassifierModel):
        self.model, self.name, self.inside_types = model, model.name, model.inside_types
        self.mode = model.word_mode
        self.cache: dict = {}
        self.seconds: dict = {}

    def predict_words(self, text):
        key = (self.mode, text)
        if key not in self.cache:
            self.model.word_mode = self.mode
            t0 = time.perf_counter()
            self.cache[key] = self.model.predict_words(text)
            self.seconds[key] = time.perf_counter() - t0
        return self.cache[key]


def spans_of(items) -> list[Span]:
    return [Span(i.start, i.end, i.type) for i in items]


def accept(ents, sus) -> list[Span]:
    """Kết quả khi người duyệt chấp nhận các nghi ngờ `sus`: thực thể cũ bị nghi ngờ phủ lên thì được thay bằng nghi ngờ."""
    keep = [e for e in ents if not any(e.start < x.end and x.start < e.end for x in sus)]
    return spans_of(keep) + spans_of(sus)


def f2s(pairs) -> dict:
    strict, overlap = detection_scores(pairs, "strict")["tong"], detection_scores(pairs, "overlap")["tong"]
    return {"f2_chat": strict["f2"], "p_chat": strict["precision"], "r_chat": strict["recall"], "f2_chong_lan": overlap["f2"]}


def touches(text: str, s_start: int, s_end: int, g: Span) -> bool:
    """Khoảng s chạm đáp án g ở ít nhất một ký tự không phải khoảng trắng."""
    return any(not text[i].isspace() for i in range(max(s_start, g.start), min(s_end, g.end)))


def status_by_type(text: str, gold: list[Span], pred: list[Span]) -> dict:
    """Số thực thể đáp án theo loại và mức che: {loại: {"kin","mot_phan","lo"}} (không xét loại dự đoán)."""
    masked = bytearray(len(text))
    for p in pred:
        masked[p.start:p.end] = b"\x01" * (p.end - p.start)
    out: dict = {}
    for g in gold:
        chars = [i for i in range(g.start, g.end) if not text[i].isspace()]
        c = sum(masked[i] for i in chars)
        key = "kin" if c == len(chars) else ("lo" if c == 0 else "mot_phan")
        out.setdefault(g.type, {"kin": 0, "mot_phan": 0, "lo": 0})[key] += 1
    return out


def add_status(acc: dict, part: dict) -> None:
    for t, d in part.items():
        for k, v in d.items():
            acc.setdefault(t, {"kin": 0, "mot_phan": 0, "lo": 0})[k] += v


def run_variant(docs, label, text_of, gl, words: CachedWords) -> dict:
    """Chạy một biến thể văn bản (gốc / không dấu) với mọi cấu hình. Trả số liệu tổng hợp và danh sách nghi ngờ."""
    base_preds = []
    for d in docs:
        t = text_of(d)
        assert normalize(t) == t, "văn bản phải là NFC để vị trí khớp đáp án"
        base_preds.append(detect(t, POLICY, gl))
    base_prot = [protection(text_of(d), d["gold"], spans_of(e)) for d, e in zip(docs, base_preds)]

    result = {"viguard": protection_summary(base_prot), "cau_hinh": {}, "chi_tiet": {}, "so_sanh": {}}
    for key, mo_ta, run in BASE_CONFIGS:
        r = evaluate(docs, run, gl, text_of)
        result["so_sanh"][key] = {"mo_ta": mo_ta, "bao_mat": r["bao_mat"], **f2s(r["_pred"])}
    for mode, min_score in CONFIGS:
        words.mode = mode
        per_doc, records = [], []
        pairs_het, pairs_ly_tuong = [], []
        by_type_before, by_type_after_all, by_type_after_ideal = {}, {}, {}
        for d, ents, bp in zip(docs, base_preds, base_prot):
            t = text_of(d)
            sus = find_suspects(t, ents, words, min_score=min_score)
            hits = [s for s in sus if any(touches(t, s.start, s.end, g) for g in d["gold"])]
            base_sp = spans_of(ents)
            all_sp = base_sp + spans_of(sus)
            ideal_sp = base_sp + spans_of(hits)
            pairs_het.append((d["gold"], accept(ents, sus)))
            pairs_ly_tuong.append((d["gold"], accept(ents, hits)))
            per_doc.append({"n": len(sus), "hit": len(hits), "truoc": bp,
                            "sau_het": protection(t, d["gold"], all_sp), "sau_ly_tuong": protection(t, d["gold"], ideal_sp)})
            add_status(by_type_before, status_by_type(t, d["gold"], base_sp))
            add_status(by_type_after_all, status_by_type(t, d["gold"], all_sp))
            add_status(by_type_after_ideal, status_by_type(t, d["gold"], ideal_sp))
            for s in sus:
                near = [g.type for g in d["gold"] if touches(t, s.start, s.end, g)]
                records.append({"tai_lieu": d["ten"], "loai": s.type, "text": s.text, "diem": s.score, "ly_do": s.reason,
                                "chạm_đáp_án": near, "nhãn_gốc": list(s.source_labels)})
        n = sum(x["n"] for x in per_doc)
        hit = sum(x["hit"] for x in per_doc)
        summ = lambda key: protection_summary([x[key] for x in per_doc])  # noqa: E731
        stat_after = lambda s, key: protection_summary([x[key] for x in s])["ti_le_lo_hoan_toan"]  # noqa: E731
        result["cau_hinh"][f"{mode}_{min_score}"] = {
            "f2_sau_chap_nhan_het": f2s(pairs_het), "f2_sau_ly_tuong": f2s(pairs_ly_tuong),
            "so_nghi_ngo": n, "nghi_ngo_cham_dap_an": hit, "do_chinh_xac_nghi_ngo": hit / n if n else None,
            "nghi_ngo_tb_moi_tai_lieu": n / len(docs),
            "truoc": summ("truoc"), "sau_chap_nhan_het": summ("sau_het"), "sau_ly_tuong": summ("sau_ly_tuong"),
            "ci95_lo_hoan_toan_truoc": bootstrap_ci(per_doc, lambda s: stat_after(s, "truoc")),
            "ci95_lo_hoan_toan_sau_het": bootstrap_ci(per_doc, lambda s: stat_after(s, "sau_het")),
            "ci95_lo_hoan_toan_sau_ly_tuong": bootstrap_ci(per_doc, lambda s: stat_after(s, "sau_ly_tuong")),
            "ci95_do_chinh_xac": bootstrap_ci(per_doc, lambda s: (sum(x["hit"] for x in s) / max(sum(x["n"] for x in s), 1))),
            "theo_loai_truoc": by_type_before, "theo_loai_sau_het": by_type_after_all, "theo_loai_sau_ly_tuong": by_type_after_ideal,
        }
        result["chi_tiet"][f"{mode}_{min_score}"] = records

    # Bộ dò thứ hai đứng một mình (không trừ phần ViGuard đã che): so với ViGuard
    words.mode = PRIMARY[0]
    alone = [find_suspects(text_of(d), [], words, min_score=PRIMARY[1]) for d in docs]
    alone_prot = [protection(text_of(d), d["gold"], spans_of(s)) for d, s in zip(docs, alone)]
    n_alone = sum(len(s) for s in alone)
    hit_alone = sum(1 for d, ss in zip(docs, alone) for s in ss if any(touches(text_of(d), s.start, s.end, g) for g in d["gold"]))
    result["bo_do_thu_hai_mot_minh"] = {"bao_mat": protection_summary(alone_prot), "so_cum": n_alone,
                                        **f2s([(d["gold"], spans_of(a)) for d, a in zip(docs, alone)]),
                                        "do_chinh_xac": hit_alone / n_alone if n_alone else None}
    # Lượt chạy đầu của mỗi văn bản (chế độ chính), gồm cả lần nạp/làm nóng ở tài liệu đầu: chỉ là ước lượng thô
    result["thoi_gian_moi_tai_lieu_s"] = sum(words.seconds[(PRIMARY[0], text_of(d))] for d in docs) / len(docs)
    print(f"[{label}] xong", flush=True)
    return result


def fmt(x, pct=True):
    return "-" if x is None else (f"{100 * x:.1f}%" if pct else f"{x:.2f}")


def write_markdown(rep: dict, path: Path) -> None:
    lines = ["# Đo bộ dò thứ hai (thăm dò, bộ giả VL03)", "",
             f"Dữ liệu: {rep['du_lieu']['so_tai_lieu']} tài liệu giả, {rep['du_lieu']['so_thuc_the']} thực thể. "
             "Cấu hình chính: `first`, ngưỡng 0,5 (khóa trước khi đo). **Không phải kiểm chứng độc lập.**", ""]
    for var, r in rep["bien_the"].items():
        v = r["viguard"]
        p0 = r["cau_hinh"][f"{PRIMARY[0]}_{PRIMARY[1]}"]
        rows = [(v_["mo_ta"], v_["f2_chat"], v_["f2_chong_lan"], v_["bao_mat"], None) for v_ in r["so_sanh"].values()]
        rows += [("**ViGuard + bộ dò thứ hai, chấp nhận hết nghi ngờ**", p0["f2_sau_chap_nhan_het"]["f2_chat"],
                  p0["f2_sau_chap_nhan_het"]["f2_chong_lan"], p0["sau_chap_nhan_het"], p0["nghi_ngo_tb_moi_tai_lieu"]),
                 ("**ViGuard + bộ dò thứ hai, người duyệt lý tưởng**", p0["f2_sau_ly_tuong"]["f2_chat"],
                  p0["f2_sau_ly_tuong"]["f2_chong_lan"], p0["sau_ly_tuong"], p0["nghi_ngo_tb_moi_tai_lieu"]),
                 ("Bộ dò thứ hai đứng một mình", r["bo_do_thu_hai_mot_minh"]["f2_chat"],
                  r["bo_do_thu_hai_mot_minh"]["f2_chong_lan"], r["bo_do_thu_hai_mot_minh"]["bao_mat"], None)]
        lines += [f"## Văn bản {var}", "", "### Bảng so sánh chất lượng (cùng một phiên bản engine, cùng dữ liệu)", "",
                  "| Cấu hình | F2 chặt | F2 chồng lấn | Che kín | Lộ hoàn toàn | Che thừa | Nghi ngờ/tài liệu |",
                  "|---|---|---|---|---|---|---|"]
        for name, f2c, f2o, b, nsus in rows:
            lines.append(f"| {name} | {f2c:.3f} | {f2o:.3f} | {fmt(b['ti_le_che_kin'])} | {fmt(b['ti_le_lo_hoan_toan'])} | "
                         f"{fmt(b['ti_le_che_thua'])} | {'-' if nsus is None else f'{nsus:.1f}'} |")
        lines += ["", "### Chi tiết bộ dò thứ hai", "",
                  f"ViGuard đầy đủ (không có bộ dò thứ hai): che kín {fmt(v['ti_le_che_kin'])}, lộ một phần "
                  f"{fmt(v['ti_le_lo_mot_phan'])}, lộ hoàn toàn {fmt(v['ti_le_lo_hoan_toan'])}, che thừa {fmt(v['ti_le_che_thua'])}.", "",
                  "| Cấu hình | Nghi ngờ | Chạm đáp án | Độ chính xác (KTC95) | Lộ hoàn toàn: trước | sau (chấp nhận hết) | sau (lý tưởng) | Che kín sau (hết / lý tưởng) | Che thừa sau (hết) |",
                  "|---|---|---|---|---|---|---|---|---|"]
        for k, c in r["cau_hinh"].items():
            lo, hi = c["ci95_do_chinh_xac"]
            lines.append(
                f"| {k} | {c['so_nghi_ngo']} ({c['nghi_ngo_tb_moi_tai_lieu']:.1f}/tài liệu) | {c['nghi_ngo_cham_dap_an']} | "
                f"{fmt(c['do_chinh_xac_nghi_ngo'])} ({fmt(lo)}–{fmt(hi)}) | {fmt(c['truoc']['ti_le_lo_hoan_toan'])} | "
                f"{fmt(c['sau_chap_nhan_het']['ti_le_lo_hoan_toan'])} | {fmt(c['sau_ly_tuong']['ti_le_lo_hoan_toan'])} | "
                f"{fmt(c['sau_chap_nhan_het']['ti_le_che_kin'])} / {fmt(c['sau_ly_tuong']['ti_le_che_kin'])} | "
                f"{fmt(c['sau_chap_nhan_het']['ti_le_che_thua'])} |")
        p = r["cau_hinh"][f"{PRIMARY[0]}_{PRIMARY[1]}"]
        lines += ["", f"Theo loại (cấu hình chính), số thực thể chưa che kín: trước → sau (lý tưởng) → sau (chấp nhận hết):", "",
                  "| Loại | Đáp án | Chưa che kín trước | sau lý tưởng | sau chấp nhận hết |", "|---|---|---|---|---|"]
        for t in sorted(p["theo_loai_truoc"]):
            b, i, a = p["theo_loai_truoc"][t], p["theo_loai_sau_ly_tuong"][t], p["theo_loai_sau_het"][t]
            total = b["kin"] + b["mot_phan"] + b["lo"]
            lines.append(f"| {t} | {total} | {b['mot_phan'] + b['lo']} | {i['mot_phan'] + i['lo']} | {a['mot_phan'] + a['lo']} |")
        a = r["bo_do_thu_hai_mot_minh"]
        lines += ["", f"Bộ dò thứ hai đứng một mình: che kín {fmt(a['bao_mat']['ti_le_che_kin'])}, lộ hoàn toàn "
                      f"{fmt(a['bao_mat']['ti_le_lo_hoan_toan'])}, {a['so_cum']} cụm, độ chính xác {fmt(a['do_chinh_xac'])}. "
                      f"Thời gian bộ dò thứ hai ≈ {r['thoi_gian_moi_tai_lieu_s']:.1f} giây/tài liệu (CPU).", ""]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", required=True, help="thư mục mo-hinh (có gliner_multi-v2.1 và openmed-pii-vi)")
    ap.add_argument("--out", default=str(HERE / "runs" / "bo_do_thu_hai"))
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    docs = load_data()
    gl = CachedModel(GlinerModel(Path(args.models) / "gliner_multi-v2.1"))
    gl.predict(["Khởi động mô hình."], ["person name"], 0.5)
    words = CachedWords(TokenClassifierModel(Path(args.models) / "openmed-pii-vi"))

    report = {"du_lieu": {"so_tai_lieu": len(docs), "so_thuc_the": sum(len(d["gold"]) for d in docs)},
              "giao_thuc": {"chinh": list(PRIMARY), "do_nhay": [list(c) for c in CONFIGS]}, "bien_the": {}}
    for label, text_of in (("goc", lambda d: d["text"]), ("khong_dau", lambda d: strip_accents(d["text"]))):
        report["bien_the"][label] = run_variant(docs, label, text_of, gl, words)

    details = {k: v.pop("chi_tiet") for k, v in report["bien_the"].items()}
    (out / "ket_qua.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "nghi_ngo_chi_tiet.json").write_text(json.dumps(details, ensure_ascii=False, indent=1), encoding="utf-8")
    write_markdown(report, out / "bao_cao.md")
    print((out / "bao_cao.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
