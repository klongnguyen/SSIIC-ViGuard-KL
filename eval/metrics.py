"""Chỉ số đánh giá (việc VL19). Hàm thuần, không phụ thuộc mô hình, có test trong eval/test_metrics.py.

Ba nhóm chỉ số:
  1. Nhận diện (khớp chặt): đúng cả vị trí đầu, cuối và loại. Precision, Recall, F1, F2 theo loại và gộp (micro).
     F2 coi Recall nặng gấp đôi Precision, vì bỏ sót (lộ dữ liệu) đắt hơn che thừa.
  2. Nhận diện (khớp chồng lấn): cùng loại và có ít nhất một ký tự chung, mỗi thực thể đáp án chỉ khớp một lần.
     Đo được cả khi ranh giới lệch ("TP. Hồ Chí Minh" so với "Hồ Chí Minh").
  3. Bảo mật, không xét loại (thứ người nhận bản che thật sự thấy):
     - Che kín: mọi ký tự (trừ khoảng trắng) của thực thể đáp án nằm trong vùng bị che.
     - Lộ một phần / lộ hoàn toàn: còn ký tự / không ký tự nào bị che.
     - Che thừa: tỉ lệ ký tự không thuộc đáp án mà bị che (đo mức làm hỏng văn bản).
"""

from __future__ import annotations

import random
from collections import defaultdict
from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class Span:
    start: int
    end: int
    type: str


def f_beta(p: float, r: float, beta: float) -> float:
    if p == 0 and r == 0:
        return 0.0
    b2 = beta * beta
    return (1 + b2) * p * r / (b2 * p + r)


def _prf(tp: int, n_pred: int, n_gold: int) -> dict:
    p = tp / n_pred if n_pred else (1.0 if n_gold == 0 else 0.0)
    r = tp / n_gold if n_gold else 1.0
    return {"tp": tp, "du_doan": n_pred, "dap_an": n_gold, "precision": p, "recall": r,
            "f1": f_beta(p, r, 1), "f2": f_beta(p, r, 2)}


def match_counts(gold: list[Span], pred: list[Span], mode: str = "strict") -> tuple[dict, dict, dict]:
    """Trả (tp, số dự đoán, số đáp án) theo loại. mode: strict hoặc overlap."""
    tp: dict[str, int] = defaultdict(int)
    n_pred: dict[str, int] = defaultdict(int)
    n_gold: dict[str, int] = defaultdict(int)
    for g in gold:
        n_gold[g.type] += 1
    for p in pred:
        n_pred[p.type] += 1
    if mode == "strict":
        gold_set = {(g.start, g.end, g.type) for g in gold}
        for p in set(pred):
            if (p.start, p.end, p.type) in gold_set:
                tp[p.type] += 1
    else:
        used: set[int] = set()
        for p in sorted(pred, key=lambda s: s.start):
            for i, g in enumerate(gold):
                if i not in used and g.type == p.type and p.start < g.end and g.start < p.end:
                    used.add(i)
                    tp[p.type] += 1
                    break
    return tp, n_pred, n_gold


def detection_scores(docs: Iterable[tuple[list[Span], list[Span]]], mode: str = "strict") -> dict:
    """Gộp nhiều tài liệu. Trả {"theo_loai": {loai: prf}, "tong": prf (micro)}."""
    tp: dict[str, int] = defaultdict(int)
    n_pred: dict[str, int] = defaultdict(int)
    n_gold: dict[str, int] = defaultdict(int)
    for gold, pred in docs:
        a, b, c = match_counts(gold, pred, mode)
        for d_src, d_dst in ((a, tp), (b, n_pred), (c, n_gold)):
            for k, v in d_src.items():
                d_dst[k] += v
    types = sorted(set(n_gold) | set(n_pred))
    return {
        "theo_loai": {t: _prf(tp[t], n_pred[t], n_gold[t]) for t in types},
        "tong": _prf(sum(tp.values()), sum(n_pred.values()), sum(n_gold.values())),
    }


def protection(text: str, gold: list[Span], pred: list[Span]) -> dict:
    """Chỉ số bảo mật trên một tài liệu, không xét loại."""
    masked = bytearray(len(text))
    for p in pred:
        masked[p.start:p.end] = b"\x01" * (p.end - p.start)
    in_gold = bytearray(len(text))
    full = partial = leaked = 0
    for g in gold:
        in_gold[g.start:g.end] = b"\x01" * (g.end - g.start)
        chars = [i for i in range(g.start, g.end) if not text[i].isspace()]
        covered = sum(masked[i] for i in chars)
        if covered == len(chars):
            full += 1
        elif covered == 0:
            leaked += 1
        else:
            partial += 1
    outside = [i for i in range(len(text)) if not in_gold[i] and not text[i].isspace()]
    return {"che_kin": full, "lo_mot_phan": partial, "lo_hoan_toan": leaked, "so_thuc_the": len(gold),
            "ky_tu_ngoai_dap_an": len(outside), "ky_tu_che_thua": sum(masked[i] for i in outside)}


def protection_summary(per_doc: list[dict]) -> dict:
    tot = defaultdict(int)
    for d in per_doc:
        for k, v in d.items():
            tot[k] += v
    n = tot["so_thuc_the"] or 1
    return {
        **dict(tot),
        "ti_le_che_kin": tot["che_kin"] / n,
        "ti_le_lo_mot_phan": tot["lo_mot_phan"] / n,
        "ti_le_lo_hoan_toan": tot["lo_hoan_toan"] / n,
        "ti_le_che_thua": tot["ky_tu_che_thua"] / (tot["ky_tu_ngoai_dap_an"] or 1),
    }


def bootstrap_ci(per_doc: list, stat, n: int = 2000, seed: int = 2026, alpha: float = 0.05) -> tuple[float, float]:
    """Khoảng tin cậy theo bootstrap trên tài liệu: lấy mẫu lại tài liệu có hoàn lại, tính lại chỉ số."""
    rng = random.Random(seed)
    values = sorted(stat([per_doc[rng.randrange(len(per_doc))] for _ in per_doc]) for _ in range(n))
    return values[int(n * alpha / 2)], values[int(n * (1 - alpha / 2)) - 1]
