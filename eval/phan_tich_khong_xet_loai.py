"""Phân tích hậu kiểm (post-hoc) trên kết quả kiểm định đã khóa: định danh trực tiếp lộ bao nhiêu nếu không xét loại.

Vì sao cần: M11 trong kiem_dinh_b.py tính tỉ lệ lộ theo từng loại (counts(record, kind) chỉ giữ dự đoán cùng loại),
nên một số CMND hay mã số thuế bị nhận thành CCCD — vẫn được che trong bản xuất — cũng bị đếm là "lộ hoàn toàn".
Từ 01/7/2025 mã số thuế cá nhân là số định danh 12 số (Thông tư 86/2024/TT-BTC), nên ranh giới MST/CCCD/CMND-12
phần lớn là quy ước nhãn. Script này tính thêm, cho từng cấu hình:

  1. theo loại (lặp lại M11, để đối chiếu với số đã báo cáo);
  2. không xét loại: một đáp án được che kín nếu mọi ký tự (trừ khoảng trắng) bị bất kỳ dự đoán nào phủ;
  3. gộp nhóm số định danh cá nhân: CMND, CCCD và MST 12 chữ số coi là cùng một loại rồi tính lại theo loại;
  4. phân rã từng loại đáp án: che kín đúng loại / che kín nhưng khác loại (loại nào) / lộ một phần / lộ hoàn toàn.

Không sửa kiem_dinh_b.py và không đụng mã băm đã khóa. Kết quả in ra và ghi tệp chỉ có số đếm, tên loại và tên cấu hình;
không có nội dung tài liệu hay giá trị thực thể. Đây là phân tích thăm dò sau khi đã xem kết quả, không thay tiêu chí C1–C8.

Dùng:  python eval/phan_tich_khong_xet_loai.py --run <thư mục RUN_DIR> [--split test] [--variant goc] [--out <thư mục>]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from benchmark_stats import aggregate, counts, scores, spans  # noqa: E402
from metrics import protection  # noqa: E402

DIRECT = ("EMAIL", "SDT", "CCCD", "CMND", "MST", "STK", "SO_THE", "HO_CHIEU", "BHXH", "BHYT")  # = IDENTIFIER_GROUPS
INDIRECT = ("HO_TEN", "TO_CHUC", "DIA_CHI", "MA_DU_AN")
PERSONAL_ID = "SO_DINH_DANH"


def wilson(k, n, z=1.959964):
    if not n:
        return None, None
    p = k / n
    d = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * (p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5 / d
    return max(0.0, centre - half), min(1.0, centre + half)


def merged_type(kind, value):
    """CMND, CCCD và MST đúng 12 chữ số là cùng một số định danh cá nhân."""
    if kind in ("CMND", "CCCD"):
        return PERSONAL_ID
    if kind == "MST" and len(re.sub(r"\D", "", value)) == 12:
        return PERSONAL_ID
    return kind


def merge_record(record):
    text = record["text"]
    fix = lambda items: [{**x, "type": merged_type(x["type"], text[x["start"]:x["end"]])} for x in items]  # noqa: E731
    return {**record, "gold": fix(record["gold"]), "pred": fix(record["pred"])}


def _protection_rate(full, partial, leaked):
    n = full + partial + leaked
    lo, hi = wilson(leaked, n)
    return {"dap_an": n, "che_kin": full / n if n else None, "lo_mot_phan": partial / n if n else None,
            "lo_hoan_toan": leaked / n if n else None, "so_lo_hoan_toan": leaked,
            "lo_hoan_toan_wilson": [lo, hi]}


def typed_group(records, kinds):
    """Như M11: mỗi loại chỉ được tính với dự đoán cùng loại."""
    c = aggregate([counts(r, k) for r in records for k in kinds]) if records else [0] * 9
    return _protection_rate(c[4], c[5], c[6])


def typeless_group(records, kinds):
    full = partial = leaked = 0
    for r in records:
        gold = [g for g in spans(r["gold"]) if g.type in kinds]
        if gold:
            p = protection(r["text"], gold, spans(r["pred"]))
            full, partial, leaked = full + p["che_kin"], partial + p["lo_mot_phan"], leaked + p["lo_hoan_toan"]
    return _protection_rate(full, partial, leaked)


def _covered(text, start, end, preds):
    chars = [i for i in range(start, end) if not text[i].isspace()]
    mask = bytearray(len(text))
    for p in preds:
        mask[p["start"]:p["end"]] = b"\x01" * (p["end"] - p["start"])
    hit = sum(mask[i] for i in chars)
    return hit, len(chars)


def breakdown(records, kinds):
    """Mỗi loại đáp án: che kín đúng loại / che kín khác loại (theo loại dự đoán phủ nhiều nhất) / lộ một phần / lộ hoàn toàn."""
    out = defaultdict(lambda: {"dap_an": 0, "che_kin_dung_loai": 0, "che_kin_khac_loai": Counter(),
                               "lo_mot_phan": 0, "lo_hoan_toan": 0})
    for r in records:
        text = r["text"]
        for g in r["gold"]:
            if g["type"] not in kinds:
                continue
            row = out[g["type"]]
            row["dap_an"] += 1
            same = [p for p in r["pred"] if p["type"] == g["type"]]
            hit_same, n = _covered(text, g["start"], g["end"], same)
            hit_any, _ = _covered(text, g["start"], g["end"], r["pred"])
            if n and hit_same == n:
                row["che_kin_dung_loai"] += 1
            elif hit_any == n:
                overlap = Counter()
                for p in r["pred"]:
                    overlap[p["type"]] += max(0, min(p["end"], g["end"]) - max(p["start"], g["start"]))
                row["che_kin_khac_loai"][overlap.most_common(1)[0][0] if overlap else "?"] += 1
            elif hit_any == 0:
                row["lo_hoan_toan"] += 1
            else:
                row["lo_mot_phan"] += 1
    return {k: {**v, "che_kin_khac_loai": dict(v["che_kin_khac_loai"])} for k, v in sorted(out.items())}


def strict_recall(records, kinds):
    c = aggregate([counts(r, k) for r in records for k in kinds]) if records else [0] * 9
    s = scores(c)
    return {"dap_an": c[2], "du_doan": c[1], "tp_chat": c[0], "recall_chat": s["recall"], "f2_chat": s["f2"]}


def family_bootstrap(records, kinds, repetitions=2000, seed=2026):
    """KTC 95% cho tỉ lệ lộ hoàn toàn không xét loại: lấy mẫu lại cả họ mẫu trong từng nguồn (như kiem_dinh_b)."""
    import random
    per_doc = []
    for r in records:
        gold = [g for g in spans(r["gold"]) if g.type in kinds]
        p = protection(r["text"], gold, spans(r["pred"])) if gold else {"lo_hoan_toan": 0, "so_thuc_the": 0}
        per_doc.append((r.get("folder", ""), r.get("family", r["id"]), p["lo_hoan_toan"], p["so_thuc_the"]))
    by = defaultdict(lambda: defaultdict(list))
    for folder, family, leaked, n in per_doc:
        by[folder][family].append((leaked, n))
    units = {f: [by[f][k] for k in sorted(by[f], key=str)] for f in sorted(by)}
    if len(per_doc) < 2:
        return None
    rng = random.Random(seed)
    draws = []
    for _ in range(repetitions):
        leaked = total = 0
        for f, fam in units.items():
            for _ in fam:
                for a, b in fam[rng.randrange(len(fam))]:
                    leaked, total = leaked + a, total + b
        if total:
            draws.append(leaked / total)
    draws.sort()
    if not draws:
        return None
    pick = lambda q: draws[min(len(draws) - 1, int(q * (len(draws) - 1) + 0.5))]  # noqa: E731
    return [pick(0.025), pick(0.975)]


def analyze_config(records, repetitions=2000, seed=2026):
    merged = [merge_record(r) for r in records]
    merged_direct = tuple(sorted({merged_type(k, "") for k in DIRECT} | {"MST"}))
    return {
        "n_docs": len(records),
        "truc_tiep_theo_loai": typed_group(records, DIRECT),
        "truc_tiep_khong_xet_loai": {**typeless_group(records, DIRECT),
                                     "lo_hoan_toan_ktc_ho_mau": family_bootstrap(records, DIRECT, repetitions, seed)},
        "truc_tiep_gop_so_dinh_danh": typed_group(merged, merged_direct),
        "gian_tiep_theo_loai": typed_group(records, INDIRECT),
        "gian_tiep_khong_xet_loai": typeless_group(records, INDIRECT),
        "tat_ca_khong_xet_loai": typeless_group(records, DIRECT + INDIRECT),
        "recall_chat_truc_tiep_theo_loai": strict_recall(records, DIRECT),
        "recall_chat_truc_tiep_gop_so_dinh_danh": strict_recall(merged, merged_direct),
        "phan_ra_truc_tiep": breakdown(records, DIRECT),
    }


def load_run(run, split="test", variant="goc"):
    """{cấu hình: records} từ predictions/epoch<lớn nhất>/<split>/<variant>/*.json, chỉ lấy tệp đã hoàn tất."""
    base = Path(run) / "predictions"
    epochs = sorted(base.glob("epoch*"), key=lambda p: int(re.sub(r"\D", "", p.name) or 0))
    if not epochs:
        raise FileNotFoundError(f"Không thấy {base}/epoch*: kiểm tra đường dẫn RUN_DIR.")
    folder = epochs[-1] / split / variant
    out = {}
    for path in sorted(folder.glob("*.json")):
        saved = json.loads(path.read_text(encoding="utf-8"))
        if saved.get("complete"):
            out[saved.get("configuration", path.stem)] = sorted(saved["records"], key=lambda r: r["id"])
    if not out:
        raise FileNotFoundError(f"Không có kết quả hoàn tất trong {folder}.")
    return out, epochs[-1].name


def _pct(x):
    return "–" if x is None else f"{100 * x:.1f}%"


def markdown(results, meta):
    lines = [f"# Định danh trực tiếp lộ bao nhiêu nếu không xét loại ({meta['split']}/{meta['variant']}, {meta['epoch']})",
             "", "Phân tích hậu kiểm, thăm dò; không thay tiêu chí đã khóa. Chỉ có số đếm.", "",
             "| Cấu hình | Đáp án | Lộ HT theo loại (M11) | Lộ HT không xét loại | KTC 95% (họ mẫu) | "
             "Lộ HT gộp số định danh | Che kín không xét loại | Recall chặt theo loại → gộp |",
             "|---|---|---|---|---|---|---|---|"]
    for config, r in results.items():
        a, b, c = r["truc_tiep_theo_loai"], r["truc_tiep_khong_xet_loai"], r["truc_tiep_gop_so_dinh_danh"]
        ci = b["lo_hoan_toan_ktc_ho_mau"]
        lines.append(f"| {config} | {a['dap_an']} | {_pct(a['lo_hoan_toan'])} ({a['so_lo_hoan_toan']}) | "
                     f"{_pct(b['lo_hoan_toan'])} ({b['so_lo_hoan_toan']}) | "
                     f"{'–' if not ci else _pct(ci[0]) + '–' + _pct(ci[1])} | {_pct(c['lo_hoan_toan'])} | "
                     f"{_pct(b['che_kin'])} | {_pct(r['recall_chat_truc_tiep_theo_loai']['recall_chat'])} → "
                     f"{_pct(r['recall_chat_truc_tiep_gop_so_dinh_danh']['recall_chat'])} |")
    for config in [c for c in ("viguard", "viguard_so2") if c in results] or list(results)[:1]:
        lines += ["", f"## Phân rã theo loại đáp án: {config}", "",
                  "| Loại | Đáp án | Che kín đúng loại | Che kín khác loại | Lộ một phần | Lộ hoàn toàn |",
                  "|---|---|---|---|---|---|"]
        for kind, row in results[config]["phan_ra_truc_tiep"].items():
            other = ", ".join(f"{k} {v}" for k, v in sorted(row["che_kin_khac_loai"].items())) or "0"
            lines.append(f"| {kind} | {row['dap_an']} | {row['che_kin_dung_loai']} | {other} | "
                         f"{row['lo_mot_phan']} | {row['lo_hoan_toan']} |")
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run", required=True, help="thư mục RUN_DIR của kiểm định (có predictions/)")
    ap.add_argument("--split", default="test")
    ap.add_argument("--variant", default="goc")
    ap.add_argument("--out", help="nơi ghi kết quả; mặc định <run>/hau_kiem_khong_xet_loai_<split>_<variant>")
    ap.add_argument("--bootstrap", type=int, default=2000)
    args = ap.parse_args(argv)
    pools, epoch = load_run(args.run, args.split, args.variant)
    results = {c: analyze_config(r, args.bootstrap) for c, r in pools.items()}
    meta = {"split": args.split, "variant": args.variant, "epoch": epoch, "post_hoc": True}
    out = Path(args.out or Path(args.run) / f"hau_kiem_khong_xet_loai_{args.split}_{args.variant}")
    out.mkdir(parents=True, exist_ok=True)
    (out / "ket_qua.json").write_text(json.dumps({"meta": meta, "results": results}, ensure_ascii=False, indent=2),
                                      encoding="utf-8")
    report = markdown(results, meta)
    (out / "bao_cao.md").write_text(report, encoding="utf-8")
    print(report)
    print("Đã ghi:", out)


if __name__ == "__main__":
    main()
