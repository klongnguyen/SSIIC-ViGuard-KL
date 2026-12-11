"""So sánh gợi ý lớp 2 KHÔNG lọc với CÓ bộ lọc luật (second_detector.SUSPECT_RULES) trên bộ giả VL03.

Câu hỏi: luật (trùng giá trị, đúng dạng, đúng ngữ cảnh) bỏ được bao nhiêu gợi ý thừa, và làm mất bao nhiêu gợi ý đúng?

Giao thức, khóa TRƯỚC khi chạy:
  - Cùng cấu hình chính của do_bo_do_thu_hai: word_mode="first", ngưỡng 0,5. ViGuard lớp 1 không đổi.
  - Biến thể: không lọc (cũ), từng nhóm luật riêng, cả ba nhóm. Luật viết từ hiểu biết chung, KHÔNG chỉnh sau khi xem kết quả;
    nếu sửa luật thì ghi rõ là lượt mới và không dùng bộ giả này làm bằng chứng nữa.
  - Chỉ số: số gợi ý/tài liệu, độ chính xác gợi ý (chạm đáp án), số gợi ý đúng bị mất, tỉ lệ lộ hoàn toàn/che kín/che thừa
    ở hai cận của người duyệt ("chấp nhận hết" và "lý tưởng"), F2 chặt khi chấp nhận hết.
  - THĂM DÒ: bộ giả do dự án sinh, đã dùng để phát triển luật lớp 1; không phải kiểm chứng độc lập, không thay số chính thức.

Chạy (cần gliner, torch, transformers, google-re2 theo constraints.txt; không cần mạng):

    HF_HUB_OFFLINE=1 python eval/do_loc_lop2.py --models <mo-hinh> --out eval/runs/loc_lop2
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "engine"))
sys.path.insert(0, str(HERE))

from chay_danh_gia import CachedModel, load_data, strip_accents  # noqa: E402
from do_bo_do_thu_hai import (CachedWords, PRIMARY, accept, add_status, f2s, spans_of,  # noqa: E402
                              status_by_type, touches)
from chay_danh_gia import POLICY  # noqa: E402
from metrics import bootstrap_ci, protection, protection_summary  # noqa: E402
from viguard_engine import GlinerModel, TokenClassifierModel, detect, find_suspects, normalize  # noqa: E402
from viguard_engine.second_detector import SUSPECT_RULES, filter_suspects  # noqa: E402

VARIANTS = {
    "khong_loc": (),
    "chi_trung": ("trung",),
    "chi_hinh_thuc": ("hinh_thuc",),
    "chi_ngu_canh": ("ngu_canh",),
    "ca_ba_nhom": SUSPECT_RULES,
}


def fmt(x):
    return "-" if x is None else f"{100 * x:.1f}%"


def run(docs, text_of, gl, words) -> dict:
    words.mode = PRIMARY[0]
    base = []
    for d in docs:
        t = text_of(d)
        assert normalize(t) == t
        base.append(detect(t, POLICY, gl))
    base_prot = [protection(text_of(d), d["gold"], spans_of(e)) for d, e in zip(docs, base)]
    # Gợi ý chưa lọc, chạy mô hình một lần; mỗi biến thể lọc từ cùng danh sách này (công bằng, cùng đầu vào)
    raw = [find_suspects(text_of(d), e, words, min_score=PRIMARY[1]) for d, e in zip(docs, base)]

    out, dropped_log = {}, {}
    for name, rules in VARIANTS.items():
        per_doc, pairs_all = [], []
        by_before, by_all, by_ideal = {}, {}, {}
        n = hit = 0
        lost_hits = 0
        kept_total = 0
        for d, ents, bp, sus in zip(docs, base, base_prot, raw):
            t = text_of(d)
            if rules:
                kept, dropped = filter_suspects(t, sus, ents, rules)
            else:
                kept, dropped = sus, []
            hits = [s for s in kept if any(touches(t, s.start, s.end, g) for g in d["gold"])]
            for s, rule in dropped:
                is_hit = any(touches(t, s.start, s.end, g) for g in d["gold"])
                lost_hits += is_hit
                dropped_log.setdefault(name, []).append({"tai_lieu": d["ten"], "loai": s.type, "text": s.text,
                                                         "luat": rule, "la_dap_an": is_hit})
            base_sp = spans_of(ents)
            all_sp, ideal_sp = base_sp + spans_of(kept), base_sp + spans_of(hits)
            pairs_all.append((d["gold"], accept(ents, kept)))
            per_doc.append({"n": len(kept), "hit": len(hits), "truoc": bp,
                            "sau_het": protection(t, d["gold"], all_sp), "sau_ly_tuong": protection(t, d["gold"], ideal_sp)})
            add_status(by_before, status_by_type(t, d["gold"], base_sp))
            add_status(by_all, status_by_type(t, d["gold"], all_sp))
            add_status(by_ideal, status_by_type(t, d["gold"], ideal_sp))
            n += len(kept)
            hit += len(hits)
        summ = lambda key: protection_summary([x[key] for x in per_doc])  # noqa: E731
        out[name] = {
            "luat": list(rules), "so_nghi_ngo": n, "tb_moi_tai_lieu": n / len(docs), "cham_dap_an": hit,
            "do_chinh_xac": hit / n if n else None,
            "ci95_do_chinh_xac": bootstrap_ci(per_doc, lambda s: sum(x["hit"] for x in s) / max(sum(x["n"] for x in s), 1)),
            "so_goi_y_dung_bi_loai": lost_hits,
            "truoc": summ("truoc"), "sau_chap_nhan_het": summ("sau_het"), "sau_ly_tuong": summ("sau_ly_tuong"),
            "f2_chap_nhan_het": f2s(pairs_all),
            "theo_loai_sau_het": by_all, "theo_loai_sau_ly_tuong": by_ideal, "theo_loai_truoc": by_before,
        }
    return {"ket_qua": out, "bi_loai": dropped_log,
            "so_nghi_ngo_chua_loc_theo_loai": _count_types(raw)}


def _count_types(raw) -> dict:
    c: dict = {}
    for sus in raw:
        for s in sus:
            c[s.type] = c.get(s.type, 0) + 1
    return c


def write_md(rep: dict, path: Path) -> None:
    lines = ["# Lọc luật cho gợi ý lớp 2 (thăm dò, bộ giả VL03)", "",
             f"{rep['du_lieu']['so_tai_lieu']} tài liệu giả, {rep['du_lieu']['so_thuc_the']} thực thể; cấu hình `first`, ngưỡng 0,5. "
             "**Không phải kiểm chứng độc lập.** Luật không chỉnh sau khi xem kết quả.", ""]
    for var, r in rep["bien_the"].items():
        lines += [f"## Văn bản {var}", "",
                  "| Biến thể | Gợi ý | /tài liệu | Chạm đáp án | Độ chính xác (KTC95) | Gợi ý đúng bị loại | "
                  "Lộ hoàn toàn: trước → sau (hết / lý tưởng) | Che kín sau (hết / lý tưởng) | Che thừa sau (hết) | F2 chặt (hết) |",
                  "|---|---|---|---|---|---|---|---|---|---|"]
        for name, v in r["ket_qua"].items():
            lo, hi = v["ci95_do_chinh_xac"]
            lines.append(
                f"| {name} | {v['so_nghi_ngo']} | {v['tb_moi_tai_lieu']:.1f} | {v['cham_dap_an']} | "
                f"{fmt(v['do_chinh_xac'])} ({fmt(lo)}–{fmt(hi)}) | {v['so_goi_y_dung_bi_loai']} | "
                f"{fmt(v['truoc']['ti_le_lo_hoan_toan'])} → {fmt(v['sau_chap_nhan_het']['ti_le_lo_hoan_toan'])} / "
                f"{fmt(v['sau_ly_tuong']['ti_le_lo_hoan_toan'])} | "
                f"{fmt(v['sau_chap_nhan_het']['ti_le_che_kin'])} / {fmt(v['sau_ly_tuong']['ti_le_che_kin'])} | "
                f"{fmt(v['sau_chap_nhan_het']['ti_le_che_thua'])} | {v['f2_chap_nhan_het']['f2_chat']:.3f} |")
        lines += ["", f"Gợi ý chưa lọc theo loại: {r['so_nghi_ngo_chua_loc_theo_loai']}", ""]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", required=True)
    ap.add_argument("--out", default=str(HERE / "runs" / "loc_lop2"))
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    docs = load_data()
    gl = CachedModel(GlinerModel(Path(args.models) / "gliner_multi-v2.1"))
    gl.predict(["Khởi động mô hình."], ["person name"], 0.5)
    words = CachedWords(TokenClassifierModel(Path(args.models) / "openmed-pii-vi"))
    rep = {"du_lieu": {"so_tai_lieu": len(docs), "so_thuc_the": sum(len(d["gold"]) for d in docs)}, "bien_the": {}}
    for label, text_of in (("goc", lambda d: d["text"]), ("khong_dau", lambda d: strip_accents(d["text"]))):
        rep["bien_the"][label] = run(docs, text_of, gl, words)
        print(f"[{label}] xong", flush=True)
    dropped = {k: v.pop("bi_loai") for k, v in rep["bien_the"].items()}
    (out / "ket_qua.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "bi_loai_chi_tiet.json").write_text(json.dumps(dropped, ensure_ascii=False, indent=1), encoding="utf-8")
    write_md(rep, out / "bao_cao.md")
    print((out / "bao_cao.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
