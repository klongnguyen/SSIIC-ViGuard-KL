"""Thống kê benchmark theo cụm tài liệu; không nạp mô hình hoặc chạy suy luận.

Đơn vị lấy mẫu/hoán vị là tài liệu. F2 micro được tính lại từ số đếm gộp,
không lấy trung bình F2 của từng tài liệu. Không suy p-value từ đuôi bootstrap.
"""

from __future__ import annotations

import math
import random
from collections import Counter

from metrics import Span, detection_scores, protection


def spans(items):
    return [Span(int(x["start"]), int(x["end"]), x["type"]) for x in items]


def counts(record, entity_type=None):
    gold, pred = spans(record["gold"]), spans(record["pred"])
    if entity_type is not None:
        gold = [g for g in gold if g.type == entity_type]
        pred = [p for p in pred if p.type == entity_type]
    strict = detection_scores([(gold, pred)])["tong"]
    overlap = detection_scores([(gold, pred)], "overlap")["tong"]
    safe = protection(record["text"], gold, pred)
    return [strict["tp"], strict["du_doan"], strict["dap_an"], overlap["tp"],
            safe["che_kin"], safe["lo_mot_phan"], safe["lo_hoan_toan"],
            safe["ky_tu_che_thua"], safe["ky_tu_ngoai_dap_an"]]


def aggregate(rows):
    return [sum(x) for x in zip(*rows)]


def scores(c):
    tp, npred, ngold, overlap, full, partial, leaked, extra, outside = c
    p = tp / npred if npred else (None if ngold == 0 else 0.0)
    r = tp / ngold if ngold else None
    return {"tp": tp, "du_doan": npred, "dap_an": ngold,
            "precision": p, "recall": r,
            "f1": 2 * tp / (npred + ngold) if npred + ngold else None,
            "f2": 5 * tp / (npred + 4 * ngold) if npred + ngold else None,
            "recall_overlap": overlap / ngold if ngold else None,
            "che_kin": full / ngold if ngold else None,
            "lo_mot_phan": partial / ngold if ngold else None,
            "lo_hoan_toan": leaked / ngold if ngold else None,
            "che_thua": extra / outside if outside else None}


def percentile(values, q):
    ordered = sorted(values)
    if not ordered:
        return None
    k = (len(ordered) - 1) * q
    low, high = math.floor(k), math.ceil(k)
    return ordered[low] + (ordered[high] - ordered[low]) * (k - low)


def intervals(rows, repetitions=2000, seed=2026):
    if len(rows) < 2 or repetitions < 100:
        raise ValueError("Cần ít nhất 2 tài liệu và 100 lượt bootstrap.")
    rng = random.Random(seed)
    draws = []
    for _ in range(repetitions):
        draws.append(scores(aggregate([rows[rng.randrange(len(rows))] for _ in rows])))
    keys = ("precision", "recall", "f1", "f2", "che_kin", "lo_hoan_toan", "che_thua")
    return {key: {"low": percentile(v := [d[key] for d in draws if d[key] is not None], .025),
                  "high": percentile(v, .975), "valid_draws": len(v)} for key in keys}


def summarize(records, repetitions=2000, seed=2026):
    if not records:
        raise ValueError("Chưa có dự đoán.")
    row_counts = [counts(r) for r in records]
    result = {**scores(aggregate(row_counts)), "n_docs": len(records)}
    detail = detection_scores([(spans(r["gold"]), spans(r["pred"])) for r in records])["theo_loai"]
    supported = [row["f2"] for row in detail.values() if row["dap_an"] > 0]
    result["macro_f2"] = sum(supported) / len(supported) if supported else None
    result["macro_n_types"] = len(supported)
    result["ci95"] = intervals(row_counts, repetitions, seed) if len(records) >= 2 else {}
    return result


def by_type(records, repetitions=2000, seed=2026):
    types = sorted({x["type"] for r in records for group in ("gold", "pred") for x in r[group]})
    out = []
    for typ in types:
        rows = [counts(r, typ) for r in records]
        row = {"type": typ, **scores(aggregate(rows)), "n_docs_support": sum(c[2] > 0 for c in rows)}
        # Một tài liệu chứa loại đó không đủ để ước lượng biến thiên giữa tài liệu.
        row["ci95"] = intervals(rows, repetitions, seed) if row["n_docs_support"] >= 2 else {}
        out.append(row)
    return out


def align_records(a, b):
    aa, bb = {r["id"]: r for r in a}, {r["id"]: r for r in b}
    if len(aa) != len(a) or len(bb) != len(b) or aa.keys() != bb.keys() or not aa:
        raise ValueError("Hai cấu hình phải có cùng tập ID tài liệu, không trùng ID.")
    keys = sorted(aa)
    for key in keys:
        if aa[key]["text"] != bb[key]["text"] or aa[key]["gold"] != bb[key]["gold"]:
            raise ValueError(f"Văn bản/đáp án không đồng nhất: {key}")
    return [aa[k] for k in keys], [bb[k] for k in keys]


def paired_comparison(a, b, repetitions=2000, permutations=9999, seed=2026):
    """ΔF2: bootstrap cặp; p hai phía: đổi nhãn A/B nguyên tài liệu.

    Kiểm định giả sử hai hệ thống có thể hoán đổi dưới H0, tài liệu độc lập.
    Exact khi n <= 14, nếu lớn hơn dùng Monte Carlo với hiệu chỉnh +1.
    """
    a, b = align_records(a, b)
    if len(a) < 2:
        raise ValueError("Cần ít nhất 2 tài liệu để so sánh.")
    ca, cb = [counts(r) for r in a], [counts(r) for r in b]

    def difference(x, y):
        return scores(aggregate(x))["f2"] - scores(aggregate(y))["f2"]

    observed = difference(ca, cb)
    rng = random.Random(seed)
    boot = []
    for _ in range(repetitions):
        idx = [rng.randrange(len(a)) for _ in a]
        boot.append(difference([ca[i] for i in idx], [cb[i] for i in idx]))
    exact = len(a) <= 14
    total = 2 ** len(a) if exact else permutations
    extreme = 0
    for k in range(total):
        bits = k if exact else rng.getrandbits(len(a))
        x = [cb[i] if bits >> i & 1 else ca[i] for i in range(len(a))]
        y = [ca[i] if bits >> i & 1 else cb[i] for i in range(len(a))]
        extreme += abs(difference(x, y)) >= abs(observed) - 1e-12
    pvalue = extreme / total if exact else (extreme + 1) / (total + 1)
    return {"delta_f2": observed, "ci_low": percentile(boot, .025), "ci_high": percentile(boot, .975),
            "p_two_sided": pvalue, "n_docs": len(a), "n_permutations": total,
            "test": "document-paired exact permutation" if exact else "document-paired Monte Carlo permutation"}


def holm(pvalues):
    """p đã hiệu chỉnh Holm; thứ tự trả về giống đầu vào."""
    if any(not 0 <= p <= 1 for p in pvalues):
        raise ValueError("p phải nằm trong [0, 1].")
    order = sorted(range(len(pvalues)), key=pvalues.__getitem__)
    adjusted, running = [0.] * len(pvalues), 0.
    for rank, i in enumerate(order):
        running = max(running, (len(pvalues) - rank) * pvalues[i])
        adjusted[i] = min(1., running)
    return adjusted


def compare_family(predictions, reference="viguard", repetitions=2000, permutations=9999, seed=2026):
    rows = []
    for other in predictions:
        if other == reference:
            continue
        rows.append({"reference": reference, "comparison": other,
                     **paired_comparison(predictions[reference], predictions[other], repetitions, permutations, seed)})
    for row, p in zip(rows, holm([r["p_two_sided"] for r in rows])):
        row["p_holm"] = p
    return rows


def diagnostics(records):
    """Ghép đúng-chặt trước rồi giao nhau lớn nhất; chỉ phục vụ phân tích lỗi.

    Đây là phép ghép chẩn đoán một-một, không thay thế matching trong metrics.py.
    Ma trận theo loại có thể có phần tử đường chéo bị sai ranh giới.
    """
    matrix, errors = Counter(), []
    for record in records:
        gold, pred = record["gold"], record["pred"]
        used_g, used_p = set(), set()
        for i, g in enumerate(gold):
            for j, p in enumerate(pred):
                if j not in used_p and all(g[k] == p[k] for k in ("start", "end", "type")):
                    used_g.add(i)
                    used_p.add(j)
                    matrix[g["type"], p["type"]] += 1
                    break
        candidates = sorted(((-min(g["end"], p["end"]) + max(g["start"], p["start"]), i, j)
                             for i, g in enumerate(gold) for j, p in enumerate(pred)
                             if i not in used_g and j not in used_p and g["start"] < p["end"] and p["start"] < g["end"]))
        for _, i, j in candidates:
            if i in used_g or j in used_p:
                continue
            used_g.add(i)
            used_p.add(j)
            g, p = gold[i], pred[j]
            matrix[g["type"], p["type"]] += 1
            errors.append({"id": record["id"], "error": "sai_loai" if g["type"] != p["type"] else "sai_ranh_gioi",
                           "gold_type": g["type"], "pred_type": p["type"],
                           "gold_text": record["text"][g["start"]:g["end"]],
                           "pred_text": record["text"][p["start"]:p["end"]]})
        for i, g in enumerate(gold):
            if i not in used_g:
                matrix[g["type"], "BO_SOT"] += 1
                errors.append({"id": record["id"], "error": "bo_sot", "gold_type": g["type"], "pred_type": "",
                               "gold_text": record["text"][g["start"]:g["end"]], "pred_text": ""})
        for j, p in enumerate(pred):
            if j not in used_p:
                matrix["BAT_THUA", p["type"]] += 1
                errors.append({"id": record["id"], "error": "bat_thua", "gold_type": "", "pred_type": p["type"],
                               "gold_text": "", "pred_text": record["text"][p["start"]:p["end"]]})
    return [{"gold": g, "pred": p, "count": n} for (g, p), n in sorted(matrix.items())], errors
