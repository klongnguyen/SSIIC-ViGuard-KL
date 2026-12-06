"""Kiểm tra nhanh các mô hình đã tải chạy được KHÔNG CẦN MẠNG (việc VL01).

Nạp từng mô hình, chạy một câu tiếng Việt mẫu, in thời gian nạp, thời gian suy luận
và các thực thể tìm được. Đây là phép thử "chạy được", không phải đo chất lượng:
đo Recall/Precision dùng eval/metrics.py (việc VL19).

    pip install gliner gliner2 transformers torch
    python scripts/kiem_tra_mo_hinh.py --models ../ViGuard-tai-nguyen/mo-hinh
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

SAMPLE = (
    "Bên A: Công ty TNHH Minh Phát, đại diện bởi ông Nguyễn Văn An, địa chỉ 12 Lê Lợi, "
    "Phường Bến Thành, TP. Hồ Chí Minh. Mã dự án DA-2026-X9."
)
LABELS = ["person name", "organization", "address", "project code"]


def run_gliner(path: Path):
    from gliner import GLiNER

    model = GLiNER.from_pretrained(str(path))  # tệp .bin được nạp với weights_only=True
    return lambda: [(e["label"], e["score"], e["text"]) for e in model.predict_entities(SAMPLE, LABELS, threshold=0.45)]


def run_gliner2(path: Path):
    from gliner2 import GLiNER2

    model = GLiNER2.from_pretrained(str(path))

    def infer():
        out = model.extract_entities(SAMPLE, LABELS, include_confidence=True)
        rows = []
        for label, items in out.get("entities", {}).items():
            for it in items:
                text, score = (it["text"], it.get("confidence", 0.0)) if isinstance(it, dict) else (it, 0.0)
                rows.append((label, score, text))
        return rows

    return infer


def run_hf_ner(path: Path):
    from transformers import pipeline

    ner = pipeline("token-classification", model=str(path), aggregation_strategy="simple")
    return lambda: [(e["entity_group"], float(e["score"]), e["word"]) for e in ner(SAMPLE)]


CANDIDATES = [
    ("gliner_multi-v2.1", run_gliner),
    ("gliner_multi_pii-v1", run_gliner),
    ("gliner2-pii500k", run_gliner2),
    ("ner-vietnamese-electra-base", run_hf_ner),
]


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", type=Path, required=True, help="Thư mục --dest đã dùng với tai_mo_hinh.py")
    args = ap.parse_args()

    # Phải đặt trước khi import thư viện Hugging Face
    os.environ["HF_HUB_CACHE"] = str(args.models / "hf-cache")
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"

    failed = 0
    for name, loader in CANDIDATES:
        print(f"\n=== {name}", flush=True)
        try:
            t = time.perf_counter()
            infer = loader(args.models / name)
            load_s = time.perf_counter() - t
            t = time.perf_counter()
            rows = infer()
            infer_s = time.perf_counter() - t
            print(f"nạp {load_s:.1f}s, suy luận {infer_s:.2f}s")
            for label, score, text in rows:
                print(f"  {label:14s} {score:.2f}  {text}")
        except Exception as exc:  # báo lỗi rồi thử mô hình tiếp theo
            failed += 1
            print(f"LỖI: {type(exc).__name__}: {exc}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
