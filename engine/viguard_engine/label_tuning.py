"""W3: tự chọn tên nhãn (prompt) cho GLiNER từ ví dụ của quản trị viên, không huấn luyện lại.

GLiNER nhận tên nhãn viết tự do ("project code", "mã dự án"...) và kết quả phụ thuộc rất nhiều vào cách đặt tên.
Quản trị viên khai báo "Mã dự án" kèm vài ví dụ thật và vài tài liệu mẫu; hàm này thử vài cách đặt tên,
chạy mô hình chỉ trên các ĐOẠN QUANH ví dụ (không chạy cả tài liệu) và xếp hạng:
  - Recall: bao nhiêu chỗ ví dụ mô hình tìm lại được;
  - báo nhầm chắc chắn: nhãn bắt trúng chỗ trên tài liệu ÂM (tài liệu quản trị biết là không có bí mật nào);
  - bắt thêm trong tài liệu dương: có thể là bí mật chưa liệt kê hoặc là báo nhầm, chỉ tính trọng số nhẹ.
Kết quả chỉ là GỢI Ý để quản trị viên đọc và chọn; ít ví dụ thì xếp hạng có thể là ngẫu nhiên và được cảnh báo.
"""

from __future__ import annotations

import re
import time
from typing import Any

from .detect import normalize
from .signature_anchors import fold

MAX_CANDIDATES = 6
MAX_EXAMPLES = 50
MAX_TEXTS = 5
MAX_TEXT_CHARS = 200_000
WINDOW = 250                # số ký tự lấy quanh mỗi chỗ ví dụ
MAX_SNIPPETS = 40
NEGATIVE_CHUNK = 500
MAX_NEGATIVE_CHUNKS = 12
EXTRA_WEIGHT = 0.25         # trọng số của chỗ bắt thêm trong tài liệu dương (chưa biết đúng hay sai)
MIN_EXAMPLES_FOR_CONFIDENCE = 3

# Từ vựng thường gặp của nhãn bí mật trong doanh nghiệp; chỉ dùng để sinh thêm tên tiếng Anh cho mô hình thử
_ENGLISH = {
    "ma du an": "project code", "ten du an": "project name", "du an": "project",
    "ma hop dong": "contract number", "so hop dong": "contract number", "hop dong": "contract",
    "doi tac": "business partner", "khach hang": "customer", "nha cung cap": "supplier",
    "gia thau": "bid price", "bao gia": "price quotation", "gia": "price", "doanh thu": "revenue",
    "ten ma": "code name", "ma san pham": "product code", "san pham": "product", "cong thuc": "formula",
    "luong": "salary", "ma nhan vien": "employee id", "ma": "code", "ten": "name",
}


def candidate_prompts(name: str, description: str | None = None, extra: tuple[str, ...] = ()) -> list[str]:
    """Các cách đặt tên nhãn đáng thử: nguyên văn, mô tả, bản tiếng Anh suy từ từ vựng quen thuộc."""
    out: list[str] = []

    def add(p: str | None) -> None:
        p = " ".join((p or "").split())
        if 1 < len(p) <= 80 and p.casefold() not in {x.casefold() for x in out}:
            out.append(p)

    add(name)
    for p in extra:
        add(p)
    add(description)
    key = fold(name)
    # cụm từ vựng dài nhất nằm trọn trong tên nhãn ("mã dự án mật" chứa "mã dự án")
    match = next((k for k in sorted(_ENGLISH, key=len, reverse=True) if f" {k} " in f" {key} "), None)
    if match:
        english = _ENGLISH[match]
        add(english)
        add(f"confidential {english}")
        add(f"{english} identifier")
    else:
        add(f"confidential {key}")
        add(key)
    return out[:MAX_CANDIDATES]


def _occurrences(text: str, examples: list[str]) -> list[tuple[int, int]]:
    spans: list[tuple[int, int]] = []
    for ex in examples:
        for m in re.finditer(rf"(?<!\w){re.escape(ex)}(?!\w)", text, re.IGNORECASE):
            spans.append((m.start(), m.end()))
    return sorted(set(spans))


def _snippets(text: str, spans: list[tuple[int, int]]) -> list[tuple[str, list[tuple[int, int]]]]:
    """Cửa sổ quanh các chỗ ví dụ, gộp cửa sổ chồng nhau; trả (đoạn, các chỗ ví dụ trong đoạn)."""
    windows: list[list[int]] = []
    for a, b in spans:
        lo, hi = max(0, a - WINDOW), min(len(text), b + WINDOW)
        if windows and lo <= windows[-1][1]:
            windows[-1][1] = max(windows[-1][1], hi)
        else:
            windows.append([lo, hi])
    out = []
    for lo, hi in windows:
        out.append((text[lo:hi], [(a - lo, b - lo) for a, b in spans if lo <= a and b <= hi]))
    return out


def _chunks(text: str) -> list[str]:
    parts, pos = [], 0
    while pos < len(text) and len(parts) < MAX_NEGATIVE_CHUNKS:
        end = min(len(text), pos + NEGATIVE_CHUNK)
        if end < len(text):
            cut = text.rfind(" ", pos, end)
            end = cut if cut > pos else end
        if text[pos:end].strip():
            parts.append(text[pos:end])
        pos = end
    return parts


def _overlap(a: tuple[int, int], b: tuple[int, int]) -> bool:
    return a[0] < b[1] and b[0] < a[1]


def rank_label_prompts(model: Any, examples: list[str], texts: list[str], negatives: list[str] | None = None,
                       candidates: list[str] | None = None, name: str = "", description: str | None = None,
                       threshold: float = 0.5, time_budget: float = 150.0) -> dict:
    """Xếp hạng các cách đặt tên nhãn. model theo giao diện ner.NerModel (predict(texts, prompts, threshold)).

    Trả {"ranking": [...], "best": prompt, "warnings": [...]}; mỗi mục xếp hạng có prompt, found, total, recall,
    precision_estimate, f2, false_positives_on_negatives, extra_in_positive.
    """
    examples = [" ".join(normalize(e).split()) for e in examples if e and e.strip()][:MAX_EXAMPLES]
    if not examples:
        raise ValueError("Cần ít nhất một ví dụ.")
    texts = [normalize(t)[:MAX_TEXT_CHARS] for t in texts[:MAX_TEXTS]]
    negatives = [normalize(t)[:MAX_TEXT_CHARS] for t in (negatives or [])[:MAX_TEXTS]]
    candidates = candidates or candidate_prompts(name or examples[0], description)
    candidates = candidates[:MAX_CANDIDATES]
    if not candidates:
        raise ValueError("Không có tên nhãn nào để thử.")

    snippets: list[tuple[str, list[tuple[int, int]]]] = []
    for t in texts:
        snippets += _snippets(t, _occurrences(t, examples))
    snippets = snippets[:MAX_SNIPPETS]
    total = sum(len(g) for _, g in snippets)
    if total == 0:
        raise ValueError("Không thấy ví dụ nào trong các tài liệu mẫu; hãy dán tài liệu có chứa ví dụ.")
    negative_chunks = [c for t in negatives for c in _chunks(t)][:MAX_NEGATIVE_CHUNKS]

    warnings: list[str] = []
    if total < MIN_EXAMPLES_FOR_CONFIDENCE:
        warnings.append(f"Chỉ tìm thấy {total} chỗ ví dụ trong tài liệu mẫu: xếp hạng có thể mang tính ngẫu nhiên, hãy thêm ví dụ.")
    if not negative_chunks:
        warnings.append("Chưa có tài liệu âm (không chứa bí mật): chưa đo được mức báo nhầm.")

    deadline = time.monotonic() + time_budget
    ranking: list[dict] = []
    skipped = 0
    for prompt in candidates:
        if time.monotonic() > deadline:
            skipped += 1
            continue
        pos_pred = model.predict([s for s, _ in snippets], [prompt], threshold)
        found = tp = extra = 0
        for (snippet, gold), preds in zip(snippets, pos_pred):
            spans = [(int(p["start"]), int(p["end"])) for p in preds if float(p.get("score", 1)) >= threshold]
            hit_gold = {i for i, g in enumerate(gold) if any(_overlap(g, s) for s in spans)}
            found += len(hit_gold)
            on_gold = sum(any(_overlap(g, s) for g in gold) for s in spans)
            tp += on_gold
            extra += len(spans) - on_gold
        fp_neg = 0
        if negative_chunks:
            neg_pred = model.predict(negative_chunks, [prompt], threshold)
            fp_neg = sum(1 for preds in neg_pred for p in preds if float(p.get("score", 1)) >= threshold)
        recall = found / total
        weighted_fp = fp_neg + EXTRA_WEIGHT * extra
        precision = tp / (tp + weighted_fp) if tp + weighted_fp > 0 else 0.0
        f2 = 5 * precision * recall / (4 * precision + recall) if precision + recall > 0 else 0.0
        ranking.append({"prompt": prompt, "found": found, "total": total, "recall": round(recall, 3),
                        "precision_estimate": round(precision, 3), "f2": round(f2, 3),
                        "false_positives_on_negatives": fp_neg, "extra_in_positive": extra})
    if skipped:
        warnings.append(f"Hết thời gian cho phép: bỏ qua {skipped} cách đặt tên chưa thử.")
    ranking.sort(key=lambda r: (-r["f2"], r["false_positives_on_negatives"], len(r["prompt"])))
    return {"ranking": ranking, "best": ranking[0]["prompt"] if ranking else None, "warnings": warnings}
