"""Các bước notebook v2, chạy trong Python riêng; import không đọc dữ liệu.

Chỉ CLI do người dùng gọi mới tải mô hình hoặc xử lý đầu vào.
Log mặc định chỉ có ID/số đếm; traceback dữ liệu không in ra notebook.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
import platform
import subprocess
import sys
import time
import traceback
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT / "eval"))
from benchmark_session import configuration_functions, file_sha256, open_model, write_json

BACKBONE = "microsoft/mdeberta-v3-base"
REVISION = "a0484667b22365f84929a935b5e50a51f71f159d"
SAMPLE = "Nguyễn Văn An làm việc tại công ty Sao Mai."
CORE = ("torch", "transformers", "tokenizers", "gliner", "sentencepiece", "protobuf",
        "huggingface_hub", "safetensors", "numpy", "google-re2", "lxml", "openpyxl",
        "pypdf", "pandas", "matplotlib", "scipy", "psutil")


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def packages():
    return {p: importlib.metadata.version(p) for p in CORE}


def offline(settings):
    os.environ["HF_HUB_CACHE"] = str(Path(settings["model_root"]) / "hf-cache")
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    os.environ["TOKENIZERS_PARALLELISM"] = "false"


def tokenizer_probe(snapshot):
    """Phân biệt SPM lỗi với lỗi converter; dùng đúng AutoTokenizer của GLiNER."""
    import sentencepiece as spm
    from transformers import AutoTokenizer

    snapshot = Path(snapshot)
    processor = spm.SentencePieceProcessor(model_file=str(snapshot / "spm.model"))
    if not processor.encode(SAMPLE, out_type=int):
        raise RuntimeError("SentencePiece không mã hóa được câu mẫu.")
    tokenizer = AutoTokenizer.from_pretrained(snapshot, local_files_only=True)
    ids = tokenizer(SAMPLE)["input_ids"]
    if not ids:
        raise RuntimeError("AutoTokenizer trả danh sách token rỗng.")
    return {"class": type(tokenizer).__name__, "is_fast": tokenizer.is_fast,
            "sample_tokens": len(ids), "spm_sha256": file_sha256(snapshot / "spm.model"),
            "sentencepiece_valid": True}


def check_imports(settings):
    import torch
    import sentencepiece
    import google.protobuf
    from gliner import GLiNER
    from transformers import AutoTokenizer

    subprocess.run([sys.executable, "-m", "pip", "check"], check=True)
    result = {"python": platform.python_version(), "platform": platform.platform(),
              "packages": packages(), "executable": sys.executable,
              "system_site_packages": False, "device": settings["device"],
              "torch_cuda_build": torch.version.cuda}
    write_json(Path(settings["work"]) / "imports_ok.json", result)
    print("IMPORT QUA: Torch, GLiNER, Transformers, SentencePiece, Protobuf; pip check sạch.", flush=True)


SECOND_DIR = "openmed-pii-vi"


def _second_files(models):
    root = Path(models) / SECOND_DIR
    return {"model.safetensors": root / "model.safetensors", "config.json": root / "config.json"}


def _prepare_second(settings, models):
    """Bộ dò thứ hai: tải đúng revision đã ghim, kiểm SHA theo danh mục dự án, warm-up bằng câu tổng hợp."""
    online = {k: v for k, v in os.environ.items() if k not in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE")}
    subprocess.run([sys.executable, str(ROOT / "scripts/tai_mo_hinh.py"), "--dest", str(models), "--only", SECOND_DIR],
                   check=True, env=online)
    expected = {line.split(maxsplit=1)[1].strip(): line.split(maxsplit=1)[0]
                for line in (ROOT / "scripts/mo_hinh.sha256").read_text(encoding="utf-8").splitlines() if line.strip()}
    digests = {}
    for name, path in _second_files(models).items():
        digests[name] = file_sha256(path)
        if expected.get(f"{SECOND_DIR}/{name}") != digests[name]:
            raise ValueError(f"SHA-256 của {SECOND_DIR}/{name} khác danh mục mô hình đã ghim; dừng, không đọc dữ liệu.")
    from viguard_engine import TokenClassifierModel

    model = TokenClassifierModel(Path(models) / SECOND_DIR)
    model.predict_words("Số điện thoại 0912345678, email an.nguyen@abc.vn.")
    print("BỘ DÒ THỨ HAI QUA: nạp ngoại tuyến, SHA-256 đúng bản ghim, warm-up bằng câu tổng hợp.", flush=True)
    return digests


def prepare_models(settings):
    from huggingface_hub import snapshot_download

    work, models = Path(settings["work"]), Path(settings["model_root"])
    for key in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE"):
        os.environ.pop(key, None)
    check_imports(settings)
    cache = models / "hf-cache"
    snapshot = snapshot_download(BACKBONE, revision=REVISION, cache_dir=cache,
                                 allow_patterns=["config.json", "spm.model", "tokenizer_config.json"])
    result = tokenizer_probe(snapshot)
    # Kiểm tra tệp công khai bằng danh mục SHA dự án trước khi tải trọng số lớn.
    expected = {line.split(maxsplit=1)[1]: line.split(maxsplit=1)[0]
                for line in (ROOT / "scripts/mo_hinh.sha256").read_text(encoding="utf-8").splitlines() if line.strip()}
    rel = f"hf-cache/models--microsoft--mdeberta-v3-base/snapshots/{REVISION}/spm.model"
    if expected.get(rel) != result["spm_sha256"]:
        raise ValueError("SHA-256 tokenizer khác danh mục mô hình đã ghim; dừng, không đọc dữ liệu.")
    write_json(work / "tokenizer_ok.json", result)
    print("TOKENIZER QUA: SentencePiece + AutoTokenizer, SHA-256 đúng bản ghim.", flush=True)
    subprocess.run([sys.executable, str(ROOT / "scripts/tai_mo_hinh.py"), "--dest", str(models),
                    "--only", "gliner_multi-v2.1", "hf-cache/mdeberta-v3-base"], check=True)
    offline(settings)
    model, info = open_model(models / "gliner_multi-v2.1", settings["device"], settings["seed"])
    # open_model đã warm-up một câu tổng hợp, không chạm đầu vào thực.
    del model
    second = _prepare_second(settings, models) if settings.get("second_detector") else None
    result = {"environment": packages(), "tokenizer": result, "model": info,
              "model_sha256": file_sha256(models / "gliner_multi-v2.1/model.safetensors"),
              "config_sha256": file_sha256(models / "gliner_multi-v2.1/gliner_config.json"),
              "source_sha256": read(ROOT / "embedded_manifest.json")["files_sha256"]}
    if second:
        result["second_detector"] = second
    write_json(work / "preflight_ok.json", result)
    print("MÔ HÌNH QUA: nạp và warm-up bằng câu tổng hợp. Bây giờ mới nạp tài liệu.", flush=True)


def require_ready(settings):
    ready = read(Path(settings["work"]) / "preflight_ok.json")
    if packages() != ready["environment"]:
        raise RuntimeError("Thư viện đã đổi sau preflight; tạo phiên mới và chạy lại kiểm tra.")
    for rel, digest in ready["source_sha256"].items():
        if file_sha256(ROOT / rel) != digest:
            raise ValueError("Mã đã đổi sau preflight; cần tạo phiên mới.")
    models = Path(settings["model_root"])
    for rel, key in [("model.safetensors", "model_sha256"), ("gliner_config.json", "config_sha256")]:
        if file_sha256(models / "gliner_multi-v2.1" / rel) != ready[key]:
            raise ValueError("Mô hình đã đổi sau preflight.")
    if settings.get("second_detector"):
        if "second_detector" not in ready:
            raise ValueError("Bộ dò thứ hai chưa qua preflight; chạy lại bước chuẩn bị mô hình.")
        for name, path in _second_files(models).items():
            if file_sha256(path) != ready["second_detector"][name]:
                raise ValueError("Bộ dò thứ hai đã đổi sau preflight.")
    spm_path = models / "hf-cache" / "models--microsoft--mdeberta-v3-base" / "snapshots" / REVISION / "spm.model"
    if file_sha256(spm_path) != ready["tokenizer"]["spm_sha256"]:
        raise ValueError("Tokenizer đã đổi sau preflight.")
    return ready


def prepare_inputs(settings):
    from real_input_loader import load_real_input_zip, select_source_variants

    ready = require_ready(settings)
    run = Path(settings["run_dir"])
    if (run / "protocol.json").exists():
        raise FileExistsError("Phiên đã chốt đầu vào. Giữ phiên đó hoặc tạo RUN_ID mới.")
    run.mkdir(parents=True, exist_ok=True)
    inputs, kind, report = load_real_input_zip(settings["input_zip"], Path(settings["work"]) / "inputs",
        install_readers=False, allow_legacy_doc=settings["allow_legacy_doc"], max_bytes=100_000_000)
    all_docs = read(inputs / "inputs.json")
    docs = select_source_variants(all_docs, settings["include_pdf_variants"])
    if not docs or len({d["id"] for d in docs}) != len(docs):
        raise ValueError("Đầu vào rỗng hoặc ID trùng.")
    manifest = {r.get("id"): r for r in report if r.get("id")}
    for d in docs:
        if hashlib.sha256(d["text"].encode()).hexdigest() != manifest[d["id"]]["text_sha256"]:
            raise ValueError("Hash văn bản đầu vào sai.")
    write_json(run / "selected_inputs.json", docs)
    write_json(run / "input_manifest.json", report)
    protocol = {"schema": 2, "method": "notebook_isolated_worker", "seed": settings["seed"],
                "device": settings["device"], "policy": settings["policy"],
                "configurations": settings["configurations"], "bootstrap": settings["bootstrap"],
                "permutations": settings["permutations"], "ground_truth": "not_provided",
                "n_documents": len(docs), "n_source_groups": len({d["group"] for d in docs}),
                "input_format": kind, "input_zip_sha256": file_sha256(settings["input_zip"]),
                "selected_inputs_sha256": file_sha256(run / "selected_inputs.json"),
                "preflight": ready, "created_utc": datetime.now(timezone.utc).isoformat(),
                "unprocessed_files": sum(r.get("status") != "extracted" for r in report),
                "validity": "external documents; no quality metrics until reviewed gold; same-company small sample"}
    write_json(run / "protocol.json", protocol)
    # Không đặt gold=[]: thiếu nhãn không đồng nghĩa tài liệu âm tính.
    template = run / "gold_template"
    template.mkdir(exist_ok=True)
    for d in docs:
        write_json(template / (d["id"] + ".labels.json"), {
            "id": d["id"], "text_sha256": hashlib.sha256(d["text"].encode()).hexdigest(),
            "reviewed": False, "entities": []})
    summary = {"documents": len(docs), "source_groups": protocol["n_source_groups"],
               "unprocessed_files": protocol["unprocessed_files"],
               "selected": [{"id": d["id"], "words": len(d["text"].split()), "extraction": d["extraction"]} for d in docs]}
    write_json(run / "input_summary.json", summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    print("Đã chốt đầu vào; số tệp chưa xử lý ở trên phải được công bố. Chưa có P/R/F1/F2.", flush=True)


def session_inputs(settings):
    require_ready(settings)
    run = Path(settings["run_dir"])
    protocol = read(run / "protocol.json")
    if file_sha256(run / "selected_inputs.json") != protocol["selected_inputs_sha256"]:
        raise ValueError("Đầu vào đã thay đổi sau khi chốt.")
    for key in ("seed", "device", "policy", "configurations", "bootstrap", "permutations"):
        if settings[key] != protocol[key]:
            raise ValueError("Cấu hình đã đổi giữa phiên: " + key)
    if read(Path(settings["work"]) / "preflight_ok.json") != protocol["preflight"]:
        raise ValueError("Preflight thay đổi giữa phiên.")
    return run, protocol, read(run / "selected_inputs.json")


def predict(settings, configuration):
    run, protocol, docs = session_inputs(settings)
    if configuration not in protocol["configurations"]:
        raise ValueError("Cấu hình chưa được chốt.")
    target = run / ("predictions_" + configuration + ".json")
    if target.exists():
        raise FileExistsError("Đã có checkpoint cấu hình này. Không ghi đè; tạo RUN_ID mới để đo lại.")
    offline(settings)
    model = info = None
    if configuration != "regex":
        model, info = open_model(Path(settings["model_root"]) / "gliner_multi-v2.1",
                                 protocol["device"], protocol["seed"])
    runner = configuration_functions(protocol["policy"])[configuration]
    payload = {"schema": 2, "configuration": configuration, "complete": False, "records": [],
               "protocol_sha256": file_sha256(run / "protocol.json"), "model": info}
    write_json(target, payload)
    for i, doc in enumerate(docs, 1):
        start = time.perf_counter()
        entities = runner(doc["text"], model)
        elapsed = time.perf_counter() - start
        predictions = []
        for e in entities:
            if not 0 <= e.start < e.end <= len(doc["text"]) or doc["text"][e.start:e.end] != e.text:
                raise ValueError("Dự đoán sai vị trí ký tự.")
            predictions.append({"start": e.start, "end": e.end, "type": e.type, "score": float(e.score)})
        payload["records"].append({**doc, "pred": predictions, "elapsed_s": elapsed,
                                   "n_words": len(doc["text"].split())})
        write_json(target, payload)
        print(f"[{configuration}] {i}/{len(docs)} {doc['id']}: {len(predictions)} dự đoán, {elapsed:.2f}s", flush=True)
    payload["complete"] = True
    write_json(target, payload)
    print("HOÀN TẤT", configuration, "(thời gian không gồm nạp/warm-up mô hình).", flush=True)


def complete_predictions(settings):
    run, protocol, docs = session_inputs(settings)
    predictions = {}
    for key in protocol["configurations"]:
        payload = read(run / ("predictions_" + key + ".json"))
        if (not payload["complete"] or payload["configuration"] != key
                or payload["protocol_sha256"] != file_sha256(run / "protocol.json")):
            raise ValueError("Checkpoint chưa hoàn tất hoặc không cùng protocol: " + key)
        records = payload["records"]
        if len(records) != len(docs) or any((r["id"], r["text"], r["group"]) !=
            (d["id"], d["text"], d["group"]) for r, d in zip(records, docs)):
            raise ValueError("Checkpoint không khớp đầu vào.")
        predictions[key] = records
    return run, protocol, predictions


def describe(settings):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import pandas as pd

    run, protocol, predictions = complete_predictions(settings)
    rows = [{"configuration": k, "id": r["id"], "predictions": len(r["pred"]),
             "elapsed_s": r["elapsed_s"], "words": r["n_words"],
             **dict(Counter(e["type"] for e in r["pred"]))} for k, records in predictions.items() for r in records]
    table = pd.DataFrame(rows).fillna(0)
    table.to_csv(run / "counts_NOT_accuracy.csv", index=False, encoding="utf-8-sig")
    for column, title in [("predictions", "Số dự đoán — chưa xác nhận đúng/sai"),
                          ("elapsed_s", "Thời gian suy luận CPU mỗi tài liệu (giây)")]:
        ax = table.pivot(index="id", columns="configuration", values=column).plot.barh(figsize=(11, 6))
        ax.set_title(title)
        ax.set_xlabel("Số lượng" if column=="predictions" else "Giây")
        plt.tight_layout()
        for ext in ("png", "svg"):
            plt.savefig(run / f"{column}_descriptive.{ext}", dpi=200)
        plt.close()
    print(table[["configuration", "id", "predictions", "elapsed_s"]].to_string(index=False), flush=True)
    print("Chỉ là số đếm/thời gian. Chưa tính độ chính xác hoặc p-value.")


def reviewed_gold(docs, directory):
    gold, hashes = {}, {}
    if len({d["group"] for d in docs}) != len(docs):
        raise ValueError("Không kiểm định với các biến thể Word/PDF trùng nhóm; tạo phiên chỉ một biến thể/nhóm.")
    if len(docs) < 2 or len({d["text"] for d in docs}) != len(docs):
        raise ValueError("Cần ít nhất hai tài liệu khác nhau; loại văn bản trùng trước khi đo.")
    for d in docs:
        path = Path(directory) / (d["id"] + ".labels.json")
        value = read(path)
        if value.get("reviewed") is not True or value.get("id") != d["id"]:
            raise ValueError("Nhãn chưa được duyệt hoặc ID sai: " + d["id"])
        if value.get("text_sha256") != hashlib.sha256(d["text"].encode()).hexdigest():
            raise ValueError("Nhãn không thuộc văn bản đã chốt: " + d["id"])
        entities = value["entities"]
        if not isinstance(entities, list):
            raise ValueError("entities phải là danh sách.")
        spans = set()
        for g in entities:
            a, b, kind = g["start"], g["end"], g["type"]
            if (type(a) is not int or type(b) is not int or not 0 <= a < b <= len(d["text"])
                    or d["text"][a:b] != g["text"] or not isinstance(kind, str) or not kind):
                raise ValueError("Sai vị trí/nội dung/loại nhãn: " + d["id"])
            if (a,b,kind) in spans:
                raise ValueError("Nhãn trùng: " + d["id"])
            spans.add((a,b,kind))
        gold[d["id"]] = [{k: g[k] for k in ("start", "end", "type")} for g in entities]
        hashes[path.name] = file_sha256(path)
    if not any(gold.values()):
        raise ValueError("Toàn bộ tập không có thực thể đáp án; không tính benchmark F1/F2.")
    return gold, hashes


def score(settings):
    gold_dir = settings.get("gold_dir")
    if not gold_dir:
        print("BỎ QUA CHẤM: chưa có nhãn đáp án. Không tạo P/R/F1/F2 hoặc kiểm định.")
        return
    if (not settings.get("gold_reviewed") or not settings.get("gold_reviewer", "").strip()
            or settings.get("gold_exposure") not in ("before_predictions", "after_predictions")):
        raise ValueError("Cần xác nhận nhãn đã duyệt, người duyệt và đã xem dự đoán trước khi gán nhãn hay chưa.")
    run, protocol, predictions = complete_predictions(settings)
    docs = read(run / "selected_inputs.json")
    gold, hashes = reviewed_gold(docs, gold_dir)
    labeled = {key: [{**r, "gold": gold[r["id"]]} for r in records] for key, records in predictions.items()}
    stats_protocol = {**protocol, "ground_truth": "reviewed", "gold_sha256": hashes,
                      "gold_reviewer": settings["gold_reviewer"], "gold_exposure": settings["gold_exposure"],
                      "n_entities": sum(map(len, gold.values())),
                      "validity": "small same-company external sample; document-cluster inference is exploratory"}
    target = run / "labeled_analysis"
    if target.exists():
        raise FileExistsError("Đã có phân tích nhãn. Không ghi đè kết quả cũ.")
    target.mkdir()
    write_json(target / "analysis_protocol.json", stats_protocol)
    write_json(target / "labeled_predictions.json", labeled)
    import matplotlib
    matplotlib.use("Agg")
    from benchmark_plots import analysis_tables, export_tables, plot_tables

    tables = analysis_tables(stats_protocol, labeled)
    export_tables(tables, stats_protocol, target)
    plot_tables(tables, target, "Tài liệu thực · mẫu nhỏ; xem giới hạn trong protocol")
    print(tables["summary"].to_string(index=False))
    print(tables["comparisons"].to_string(index=False))
    print("Đã xuất bảng và biểu đồ PNG/SVG; bootstrap/hoán vị theo tài liệu, hiệu chỉnh Holm.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["imports", "models", "inputs", "predict", "describe", "score"])
    ap.add_argument("--settings", type=Path, required=True)
    ap.add_argument("--configuration")
    args = ap.parse_args()
    settings = read(args.settings)
    os.environ["MPLBACKEND"] = "Agg"
    try:
        if settings["device"] != "cpu" and args.step not in ("imports", "models"):  # kiểm tra môi trường/mô hình cho phép GPU (notebook kiểm định); benchmark v2 vẫn cố định CPU
            raise ValueError("Notebook v2 cố định CPU để tách phụ thuộc CUDA. GPU cần protocol riêng.")
        if args.step == "predict":
            predict(settings, args.configuration)
        else:
            {"imports": check_imports, "models": prepare_models, "inputs": prepare_inputs,
             "describe": describe, "score": score}[args.step](settings)
    except Exception as error:
        # Chỉ bước môi trường/mô hình có traceback công khai an toàn để chia sẻ.
        # Bước dữ liệu giữ chi tiết lỗi ngoài Git để người dùng tự xem.
        if args.step in ("imports", "models"):
            log = Path(settings["work"]) / ("environment_" + args.step + "_error.txt")
            log.write_text(traceback.format_exc(), encoding="utf-8")
            chain, seen, current = [], set(), error
            while current is not None and id(current) not in seen:
                seen.add(id(current))
                chain.append(f"{type(current).__name__}: {current}")
                current = current.__cause__ or current.__context__
            print("NGUYÊN NHÂN GỐC:", chain[-1], flush=True)
            print("Log môi trường có thể chia sẻ:", log, flush=True)
        else:
            log = Path(settings["work"]) / "private_last_error.txt"
            log.write_text(traceback.format_exc(), encoding="utf-8")
            print("DỪNG:", type(error).__name__, "· xem riêng", log, flush=True)
            print("Không gửi log dữ liệu cho agent; chỉ báo tên bước và loại lỗi.", flush=True)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
