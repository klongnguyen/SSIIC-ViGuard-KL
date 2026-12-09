"""Phiên benchmark do người dùng điều khiển từng cấu hình trong notebook.

Không tự tải mô hình, không tự chạy khi import. Kết quả ở thư mục mới, có
checkpoint sau mỗi tài liệu; giữ nguyên eval/results của lần đo chính thức.
"""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import os
import platform
import random
import subprocess
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

from benchmark_stats import counts, scores

CONFIG_NAMES = {
    "regex": "Regex + nhãn phòng", "gliner_tho": "GLiNER thuần",
    "gliner_hau_xu_ly": "GLiNER + hậu xử lý", "regex_gliner": "Regex + GLiNER + hậu xử lý",
    "viguard": "ViGuard đầy đủ", "viguard_pii": "ViGuard với pii-v1",
}


def write_json(path, value):
    path = Path(path)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temp.replace(path)


def file_sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def environment(repo):
    def git(*args):
        result = subprocess.run(["git", "-c", f"safe.directory={Path(repo).as_posix()}", "-C", str(repo), *args],
                                capture_output=True, text=True, encoding="utf-8")
        return result.stdout.strip() if result.returncode == 0 else "unavailable"

    versions = {}
    for name in ("gliner", "torch", "transformers", "numpy", "pandas", "scipy", "matplotlib", "google-re2"):
        try:
            versions[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            versions[name] = None
    result = {"python": platform.python_version(), "platform": platform.platform(),
            "cpu": platform.processor(), "logical_cpus": os.cpu_count(), "packages": versions,
            "git_commit": git("rev-parse", "HEAD"), "git_status": git("status", "--porcelain"),
            "time_utc": datetime.now(timezone.utc).isoformat()}
    bundle = Path(repo) / "bundle_provenance.json"
    if bundle.exists():
        result["bundle_provenance"] = json.loads(bundle.read_text(encoding="utf-8"))
    return result


def load_dataset(data_dir):
    data_dir = Path(data_dir)
    docs, hashes = [], {}
    for lab in sorted(data_dir.glob("*.labels.json")):
        labels = json.loads(lab.read_text(encoding="utf-8"))
        text_path = (data_dir / labels["document"]).resolve()
        if text_path.parent != data_dir.resolve():
            raise ValueError("Tên tài liệu phải nằm ngay trong thư mục dữ liệu.")
        text = text_path.read_text(encoding="utf-8")
        if unicodedata.normalize("NFC", text) != text:
            raise ValueError(f"Dữ liệu chưa ở NFC: {text_path.name}")
        gold = []
        for e in labels["entities"]:
            a, b = e["start"], e["end"]
            if not 0 <= a < b <= len(text) or text[a:b] != e["text"]:
                raise ValueError(f"Sai vị trí nhãn: {lab.name}")
            gold.append({"start": a, "end": b, "type": e["type"]})
        if len({(e["start"], e["end"], e["type"]) for e in gold}) != len(gold):
            raise ValueError(f"Nhãn trùng: {lab.name}")
        docs.append({"id": lab.name.removesuffix(".labels.json"), "text": text, "gold": gold})
        hashes[lab.name], hashes[text_path.name] = file_sha256(lab), file_sha256(text_path)
    if len(docs) < 2 or not any(d["gold"] for d in docs):
        raise ValueError("Cần ít nhất 2 tài liệu và có thực thể đáp án.")
    return docs, hashes


def create_session(repo, output_root, data_dir, policy_path, configurations, *,
                   dataset_kind="development", labels_reviewed=False, seed=2026,
                   bootstrap=2000, permutations=9999, device="cpu"):
    repo, data_dir, policy_path = Path(repo).resolve(), Path(data_dir).resolve(), Path(policy_path).resolve()
    known_holdout = "giu_rieng" in data_dir.parts
    if dataset_kind not in ("development", "holdout", "external_test"):
        raise ValueError("Loại tập dữ liệu không hợp lệ.")
    if known_holdout and dataset_kind != "holdout":
        raise ValueError("eval/giu_rieng phải khai báo là holdout.")
    if dataset_kind != "development" and not labels_reviewed:
        raise ValueError("Dừng: chỉ đo tập giữ riêng/ngoài khi người duyệt đã duyệt xong nhãn.")
    configurations = list(configurations)
    if (len(set(configurations)) != len(configurations) or "viguard" not in configurations
            or not set(configurations) <= CONFIG_NAMES.keys()):
        raise ValueError("Cấu hình phải duy nhất, có viguard và nằm trong CONFIG_NAMES.")
    if device not in ("cpu", "cuda") or bootstrap < 100 or permutations < 100:
        raise ValueError("Chọn cpu/cuda; bootstrap và hoán vị ít nhất 100 lượt.")
    docs, hashes = load_dataset(data_dir)
    policy = json.loads(policy_path.read_text(encoding="utf-8"))
    policy.pop("ghi_chu", None)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    out = Path(output_root) / stamp
    out.mkdir(parents=True, exist_ok=False)
    manifest = {"schema": 1, "dataset_kind": dataset_kind, "labels_reviewed": labels_reviewed,
                "validity": "exploratory development benchmark" if dataset_kind == "development" else
                ("Q16/table independence limitations: see eval/giu_rieng/README.md" if known_holdout else
                 "external test; provenance and independence must be documented by reviewer"),
                "environment": environment(repo), "data_sha256": hashes, "policy_sha256": file_sha256(policy_path),
                "configurations": configurations, "seed": seed, "bootstrap": bootstrap,
                "permutations": permutations, "device": device,
                "n_documents": len(docs), "n_entities": sum(len(d["gold"]) for d in docs)}
    source_paths = sorted(set((repo / "engine" / "viguard_engine").glob("*.py")) | set((repo / "eval").glob("*.py")))
    manifest["source_sha256"] = {p.relative_to(repo).as_posix(): file_sha256(p) for p in source_paths}
    write_json(out / "protocol.json", manifest)
    return {"out": out, "manifest": manifest, "docs": docs, "policy": policy, "predictions": {}}


def open_model(model_dir, device="cpu", seed=2026):
    import torch
    from viguard_engine import GlinerModel

    random.seed(seed)
    torch.manual_seed(seed)
    if device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("Kernel chưa có CUDA. Chọn runtime GPU hoặc DEVICE='cpu'.")
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    torch.use_deterministic_algorithms(True, warn_only=True)
    start = time.perf_counter()
    model = GlinerModel(model_dir)
    model._model.to(device)
    model._model.eval()
    model.predict(["Khởi động mô hình."], ["person name"], .5)
    if device == "cuda":
        torch.cuda.synchronize()
    paths = sorted(p for p in Path(model_dir).rglob("*") if p.is_file() and ".cache" not in p.parts)
    info = {"name": Path(model_dir).name, "device": device, "load_and_warmup_s": time.perf_counter() - start,
            "torch_threads": torch.get_num_threads(), "gpu": torch.cuda.get_device_name() if device == "cuda" else None,
            "artifact_sha256": {p.relative_to(model_dir).as_posix(): file_sha256(p) for p in paths}}
    return model, info


def configuration_functions(policy):
    import chay_danh_gia as old
    from viguard_engine import detect, normalize
    from viguard_engine.custom import detect_keywords, detect_regex_rules
    from viguard_engine.detect import _detect_regex, _resolve_overlaps
    from viguard_engine.ner import DEFAULT_LABELS, detect_with_model

    def regex(text, model):
        text = normalize(text)
        return _resolve_overlaps(text, _detect_regex(text) + detect_regex_rules(text, policy.get("regex", []))
                                 + detect_keywords(text, policy.get("keywords", [])))

    def regex_gliner(text, model):
        text = normalize(text)
        return _resolve_overlaps(text, regex(text, model) + detect_with_model(text, model, list(DEFAULT_LABELS)))

    return {"regex": regex, "gliner_tho": old.cfg_gliner_raw, "gliner_hau_xu_ly": old.cfg_gliner_post,
            "regex_gliner": regex_gliner, "viguard": lambda text, model: detect(text, policy, model),
            "viguard_pii": lambda text, model: detect(text, policy, model)}


def collect(session, key, model, model_info=None, *, runner=None):
    """Một cấu hình, không cache suy luận; in và ghi checkpoint từng tài liệu."""
    if key not in session["manifest"]["configurations"]:
        raise ValueError("Cấu hình chưa được chốt trong protocol.")
    target = session["out"] / f"predictions_{key}.json"
    if target.exists():
        raise FileExistsError("Cấu hình này đã có checkpoint; tạo phiên mới để chạy lại.")
    runner = runner or configuration_functions(session["policy"])[key]
    records = []
    payload = {"schema": 1, "configuration": key, "complete": False, "model": model_info, "records": records,
               "protocol_sha256": file_sha256(session["out"] / "protocol.json")}
    write_json(target, payload)
    device = session["manifest"]["device"]

    def sync():
        if device == "cuda":
            import torch
            torch.cuda.synchronize()

    for i, doc in enumerate(session["docs"], 1):
        sync()
        start = time.perf_counter()
        entities = runner(doc["text"], model)
        sync()
        elapsed = time.perf_counter() - start
        pred = [{"start": e.start, "end": e.end, "type": e.type, "score": float(e.score)} for e in entities]
        if any(not 0 <= p["start"] < p["end"] <= len(doc["text"]) for p in pred):
            raise ValueError(f"Dự đoán ngoài văn bản: {doc['id']}")
        record = {**doc, "pred": pred, "elapsed_s": elapsed, "n_words": len(doc["text"].split())}
        records.append(record)
        write_json(target, payload)
        s = scores(counts(record))
        print(f"[{key}] {i}/{len(session['docs'])} {doc['id']}: "
              f"{elapsed:.2f}s; đúng={s['tp']}/{s['dap_an']}; dự đoán={s['du_doan']}", flush=True)
    payload["complete"] = True
    write_json(target, payload)
    session["predictions"][key] = records
    return records


def load_predictions(run_dir):
    run_dir = Path(run_dir)
    protocol = json.loads((run_dir / "protocol.json").read_text(encoding="utf-8"))
    predictions = {}
    for key in protocol["configurations"]:
        saved = json.loads((run_dir / f"predictions_{key}.json").read_text(encoding="utf-8"))
        if (not saved["complete"] or len(saved["records"]) != protocol["n_documents"]
                or saved["configuration"] != key or saved["protocol_sha256"] != file_sha256(run_dir / "protocol.json")):
            raise ValueError(f"Checkpoint chưa hoàn tất: {key}")
        predictions[key] = saved["records"]
    return protocol, predictions
