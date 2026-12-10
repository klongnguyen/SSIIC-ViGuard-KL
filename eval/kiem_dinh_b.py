"""Kiểm định theo phương án B (chia theo nguồn): xem docs/ke-hoach-chia-du-lieu-va-kiem-dinh.md.

Luồng: corpus (kiểm kê, trích chữ, chia tập) → gold (comment Word thành nhãn) → lock (khóa giao thức và tiêu chí)
→ predict (dev/test, từng cấu hình) → analyze (kiểm định phân tầng theo nguồn, tiêu chí đạt).

Nguyên tắc: nhãn khóa trước mọi dự đoán; tập kiểm thử chỉ đo một lần; kết quả in ra chỉ có số đếm, ID và chỉ số,
không in nội dung tài liệu. Hàm thuần (chia tập, bỏ dấu, bootstrap phân tầng, tiêu chí) có test trên dữ liệu giả.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import random
import re
import shutil
import sys
import time
import traceback
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timezone
from math import sqrt
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT / "eval"))

from benchmark_session import file_sha256, write_json  # noqa: E402
from benchmark_stats import (aggregate, align_records, counts, diagnostics, holm, paired_comparison,  # noqa: E402
                             percentile, scores)

SUPPORTED = {".docx", ".doc", ".xlsx", ".pdf", ".txt"}
DEV_SOURCES = ("hop-dong-hien-phat",)
BASE_CONFIGS = ["regex", "gliner_tho", "gliner_hau_xu_ly", "regex_gliner"]
# A0: tắt W1 và W2; A1: bật W1; A2 (= "viguard", mã hiện hành): bật cả hai.
ABLATION = {"viguard_a0": {"link_names": False, "unaccented_names": False},
            "viguard_a1": {"link_names": True, "unaccented_names": False},
            "viguard": {}}
# Bộ dò thứ hai (OpenMed) ở tầng nghi ngờ: A2 + chấp nhận hết nghi ngờ (cận "người duyệt bấm chấp nhận tất cả").
# Cận "lý tưởng" (chỉ nhận nghi ngờ chạm đáp án) suy ra lúc phân tích từ cùng dự đoán, không chạy thêm.
SECOND = "viguard_so2"
SECOND_IDEAL = "viguard_so2_ly_tuong"
ALL_CONFIGS = BASE_CONFIGS + list(ABLATION) + [SECOND]
ACCENT_CONFIGS = ["viguard_a1", "viguard", SECOND]
CONFIG_LABELS = {"regex": "Regex", "gliner_tho": "GLiNER thuần", "gliner_hau_xu_ly": "GLiNER + hậu xử lý",
                 "regex_gliner": "Regex + GLiNER", "viguard_a0": "ViGuard A0 (tắt W1, W2)",
                 "viguard_a1": "ViGuard A1 (bật W1)", "viguard": "ViGuard A2 (hiện hành)",
                 SECOND: "A2 + bộ dò thứ hai (chấp nhận hết)", SECOND_IDEAL: "A2 + bộ dò thứ hai (lý tưởng)"}
CONFIRMATORY = [
    {"id": "C5", "name": "ViGuard A2 so với Regex + GLiNER hậu xử lý", "a": "viguard", "b": "regex_gliner", "variant": "goc"},
    {"id": "C6", "name": "Tác dụng của W1 (A1 so với A0)", "a": "viguard_a1", "b": "viguard_a0", "variant": "goc"},
    {"id": "C7", "name": "Tác dụng của W2 (A2 so với A1, văn bản không dấu)", "a": "viguard", "b": "viguard_a1",
     "variant": "khong_dau"},
]
# Tiêu chí đạt ĐỀ XUẤT. Trưởng nhóm có thể sửa trong notebook TRƯỚC khi chạy bước khóa; sau khóa không đổi được.
DEFAULT_CRITERIA = {
    "min_test_groups": 15,        # dưới mức này không chia B (xem kế hoạch, mục 3)
    "min_test_entities": 100,     # dưới mức này C1, C2 không kết luận
    "min_type_entities": 10,      # loại có ít thực thể hơn: không kết luận
    "alpha": 0.05,
    "C1_leak_max": 0.10,          # tỉ lệ lộ hoàn toàn của ViGuard A2: cận trên KTC 95% phải không vượt mức này
    "C2_f2_min": 0.80,            # micro F2 khớp chặt của ViGuard A2: cận dưới KTC 95% phải đạt mức này
    "C3_source_f2_min": 0.70,     # F2 từng nguồn kiểm thử (nguồn có đủ thực thể) không thấp hơn
    "C3_min_source_entities": 10,
    "C4_margin": 0.02,            # ΔF2 so với Regex+GLiNER: cận dưới KTC không thấp hơn -margin (không kém)
    "C8_type_recall_min": 0.80,   # recall chồng lấn theo loại (loại đủ thực thể)
    "w_source_tolerance": 0.01,   # ΔF2 từng nguồn không âm quá mức này (W1, W2)
}
VERDICT_PASS, VERDICT_FAIL = "ĐẠT", "CHƯA ĐẠT"
VERDICT_OPEN, VERDICT_NA = "CHƯA ĐỦ BẰNG CHỨNG", "KHÔNG KẾT LUẬN (mẫu quá ít)"


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def sha_text(text):
    return hashlib.sha256(text.encode()).hexdigest()


def canonical_hash(value):
    return sha_text(json.dumps(value, ensure_ascii=False, sort_keys=True))


def _slug(name):
    folded = unicodedata.normalize("NFD", name.casefold().replace("đ", "d"))
    folded = "".join(c for c in folded if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "-", folded).strip("-") or "nguon"


# --------------------------------------------------------------------------------------- corpus

def family_of(folder, group):
    """Họ mẫu: bỏ hậu tố "(N)" của tên tệp. `ten`, `ten(1)`, `ten(2)` là biến thể của cùng một mẫu nên không độc lập;
    bootstrap và hoán vị lấy theo họ mẫu thay vì theo từng tài liệu."""
    return folder + "/" + re.sub(r"\s*\(\d+\)$", "", group.split("/")[-1])


class SmallTestSet(ValueError):
    """Tập kiểm thử ít hơn mức tối thiểu trong tiêu chí (kế hoạch: chuyển sang phương án A)."""


LABELABLE = (".docx", ".pdf")  # Word (comment) và PDF (vùng bôi vàng kèm comment); Excel/DOC/TXT không có đường gán nhãn


def scan_corpus(raw_root, dev_sources=DEV_SOURCES, plan="B", min_test_groups=15, allow_legacy_doc=True,
                labelable=LABELABLE, exclude=(), drop_custom_xml=False):
    """Đọc cây `<raw_root>/<nguồn>/...`; mỗi thư mục cấp một là một nguồn.

    Trả (docs, report, inventory). docs có văn bản (riêng tư); report và inventory chỉ có số đếm, hash, đuôi tệp.
    Comment nhãn (nếu tệp đã bị gán nhãn tại chỗ) được bỏ khỏi chữ trích để chữ không phụ thuộc việc gán nhãn.
    """
    from comment_sang_nhan import strip_annotation_comments, strip_custom_xml
    from pdf_sang_nhan import extract_text as pdf_text
    from real_input_loader import _read_source, select_source_variants
    from viguard_engine import read_docx

    if plan not in ("A", "B"):
        raise ValueError("plan phải là A hoặc B.")
    raw_root = Path(raw_root)
    exclude = {x.casefold().replace("\\", "/") for x in exclude}
    candidates, report = [], []
    for path in sorted(p for p in raw_root.rglob("*") if p.is_file()):
        rel = path.relative_to(raw_root)
        if any(part.startswith(".") or part == "__MACOSX" for part in rel.parts) or path.name.startswith("~$"):
            continue
        if path.name.endswith(".drive_comments.json"):
            continue  # nhận xét Drive đã tải kèm PDF: dữ liệu nhãn, không phải tài liệu
        folder = rel.parts[0] if len(rel.parts) > 1 else "(goc)"
        ext = path.suffix.lower()
        row = {"file": rel.as_posix(), "folder": folder, "ext": ext, "bytes": path.stat().st_size}
        if ext not in SUPPORTED:
            report.append({**row, "status": "unsupported_extension"})
            continue
        if (rel.as_posix().casefold() in exclude or path.name.casefold() in exclude
                or (len(rel.parts) > 1 and rel.parts[0].casefold() in exclude)):  # cũng loại cả thư mục (không phải nguồn)
            report.append({**row, "status": "excluded_by_user"})
            continue
        try:
            if ext == ".docx":
                data = path.read_bytes()
                if drop_custom_xml:
                    data, row["custom_xml_dropped"] = strip_custom_xml(data)
                data, stripped = strip_annotation_comments(data)
                text, warnings = read_docx(data)
                method = "engine.read_docx"
                row["label_comments_stripped"] = stripped
            elif ext == ".pdf":
                text, warnings = pdf_text(path.read_bytes())  # cùng cách trích với engine và với bộ đọc nhãn PDF
                method = "pymupdf_dict_sorted"
            else:
                text, method, warnings = _read_source(path, False, allow_legacy_doc)
            text = unicodedata.normalize("NFC", text)
            if not text.strip():
                raise ValueError("Không có chữ trích được; có thể cần OCR.")
        except Exception as exc:  # không đưa nội dung hay thông điệp có thể chứa chữ vào báo cáo
            report.append({**row, "status": "extraction_failed", "error_type": type(exc).__name__})
            continue
        candidates.append({"source": rel.as_posix(), "folder": folder, "group": rel.with_suffix("").as_posix().casefold(),
                           "text": text, "extraction": method, "warnings": warnings, "row": row})
    chosen = select_source_variants(candidates)
    # PDF cùng tên với một .docx đã bị bỏ ở bước trên; PDF/Excel/DOC đứng một mình không có đường gán nhãn.
    unlabelable = [c for c in chosen if c["row"]["ext"] not in labelable]
    for c in unlabelable:
        report.append({**c["row"], "status": "khong_gan_duoc_nhan"})
    chosen = [c for c in chosen if c["row"]["ext"] in labelable]
    seen, docs = {}, []
    for d in sorted(chosen, key=lambda x: (x["folder"], x["group"])):
        digest = sha_text(d["text"])
        if digest in seen:
            report.append({**d["row"], "status": "duplicate_text", "duplicate_of_group": seen[digest]})
            continue
        seen[digest] = d["group"]
        docs.append(d)
    dropped = {id(c) for c in candidates} - {id(d) for d in docs} - {id(c) for c in unlabelable}
    for c in candidates:
        if id(c) in dropped and not any(r["file"] == c["row"]["file"] for r in report):
            report.append({**c["row"], "status": "variant_not_selected"})
    slugs: dict[str, str] = {}
    for folder in sorted({d["folder"] for d in docs}):
        slug = _slug(folder)
        while slug in slugs.values():
            slug += "-x"
        slugs[folder] = slug
    folders = sorted(slugs)
    if plan == "B":
        missing = set(dev_sources) - set(folders)
        if missing:
            raise ValueError("Nguồn phát triển không có trong dữ liệu: " + ", ".join(sorted(missing)))
    counters: Counter = Counter()
    for d in docs:
        counters[d["folder"]] += 1
        d["id"] = f"{slugs[d['folder']]}-{counters[d['folder']]:02d}"
        d["split"] = "dev" if plan == "B" and d["folder"] in dev_sources else "test"
        d["text_sha256"] = sha_text(d["text"])
        d["family"] = family_of(d["folder"], d["group"])
        report.append({**d["row"], "status": "extracted", "id": d["id"], "split": d["split"],
                       "text_sha256": d["text_sha256"], "extraction": d["extraction"],
                       "words": len(d["text"].split()), "characters": len(d["text"])})
    inventory = {"plan": plan, "dev_sources": list(dev_sources) if plan == "B" else [], "sources": {}}
    for folder in folders:
        rows = [r for r in report if r["folder"] == folder]
        selected = [r for r in rows if r["status"] == "extracted"]
        inventory["sources"][folder] = {
            "files": len(rows), "by_extension": dict(Counter(r["ext"] or "(không đuôi)" for r in rows)),
            "documents": len(selected), "words": sum(r["words"] for r in selected),
            "split": selected[0]["split"] if selected else None,
            "not_used": dict(Counter(r["status"] for r in rows if r["status"] != "extracted")),
            "label_comments_stripped": sum(r.get("label_comments_stripped", 0) for r in rows),
            "custom_xml_files": sum(1 for r in rows if r.get("custom_xml_dropped"))}
    inventory["n_test_families"] = len({d["family"] for d in docs if d["split"] == "test"})
    inventory["n_dev_families"] = len({d["family"] for d in docs if d["split"] == "dev"})
    inventory["unlabelable"] = dict(Counter(r["ext"] for r in report if r["status"] == "khong_gan_duoc_nhan"))
    inventory["n_dev"] = sum(d["split"] == "dev" for d in docs)
    inventory["n_test"] = sum(d["split"] == "test" for d in docs)
    inventory["split_sha256"] = canonical_hash(sorted((d["id"], d["text_sha256"], d["split"]) for d in docs))
    inventory["too_small"] = inventory["n_test_families"] < min_test_groups
    return docs, report, inventory


def corpus(settings):
    run = Path(settings["run_dir"])
    if (run / "lock.json").exists():
        raise FileExistsError("Đã khóa giao thức; không đổi dữ liệu. Tạo RUN_ID mới nếu cần chia lại.")
    run.mkdir(parents=True, exist_ok=True)
    criteria = settings["criteria"]
    docs, report, inventory = scan_corpus(settings["raw_dir"], tuple(settings["dev_sources"]), settings["plan"],
                                          criteria["min_test_groups"], settings.get("allow_legacy_doc", True),
                                          exclude=settings.get("exclude", []),
                                          drop_custom_xml=settings.get("drop_custom_xml", True))
    write_json(run / "inventory.json", inventory)
    print_inventory(inventory)
    if not docs:
        raise ValueError("Không trích được tài liệu nào.")
    if inventory["too_small"]:
        raise SmallTestSet(f"Tập kiểm thử chỉ có {inventory['n_test_families']} họ mẫu độc lập ({inventory['n_test']} tài liệu), dưới mức tối thiểu "
                           f"{criteria['min_test_groups']}. Theo kế hoạch: chuyển sang PLAN='A' (đo ngoài, không chỉnh luật) "
                           "hoặc hạ min_test_groups có chủ ý và ghi lại lý do. Chưa ghi đầu vào.")
    write_json(run / "inputs.json", [{k: d[k] for k in ("id", "folder", "group", "family", "split", "text", "extraction",
                                                         "warnings", "text_sha256")} for d in docs])
    write_json(run / "input_manifest.json", report)
    write_json(run / "split.json", {"plan": settings["plan"], "dev_sources": inventory["dev_sources"],
                                    "split_sha256": inventory["split_sha256"],
                                    "documents": [{"id": d["id"], "folder": d["folder"], "split": d["split"],
                                                   "text_sha256": d["text_sha256"]} for d in docs]})
    print("Đã chốt đầu vào và cách chia. Mã băm danh sách chia:", inventory["split_sha256"][:16], flush=True)


def print_inventory(inventory):
    print(f"Phương án {inventory['plan']} · phát triển: {inventory['n_dev']} tài liệu ({inventory['n_dev_families']} họ mẫu) · "
          f"kiểm thử: {inventory['n_test']} tài liệu ({inventory['n_test_families']} họ mẫu độc lập)")
    for folder, row in inventory["sources"].items():
        ext = ", ".join(f"{k} {v}" for k, v in sorted(row["by_extension"].items()))
        skipped = ", ".join(f"{k} {v}" for k, v in sorted(row["not_used"].items())) or "không"
        print(f"  {folder}: {row['files']} tệp ({ext}) → {row['documents']} nhóm nguồn, {row['words']} từ, "
              f"tập {row['split']}; không dùng: {skipped}; comment nhãn đã bỏ: {row['label_comments_stripped']}"
              + (f"; tệp có customXML đã bỏ phần này để đọc: {row['custom_xml_files']}" if row.get("custom_xml_files") else ""))
    if inventory.get("unlabelable"):
        print("CẢNH BÁO: tệp không phải .docx và không có bản Word cùng tên nên không gán nhãn được, đã loại khỏi kiểm định: "
              + ", ".join(f"{k} {v}" for k, v in sorted(inventory["unlabelable"].items()))
              + ". Nếu số này lớn, mở lại bản Word tương ứng (cùng tên) hoặc gán nhãn bản Word trước.")


# --------------------------------------------------------------------------------------- nhãn

def build_gold(settings):
    from comment_sang_nhan import run as convert

    run = Path(settings["run_dir"])
    if (run / "lock.json").exists():
        raise FileExistsError("Đã khóa giao thức; không đổi nhãn. Tạo RUN_ID mới nếu cần gán lại.")
    docs = read(run / "inputs.json")
    gold_dir = run / "gold"
    if gold_dir.exists():
        shutil.rmtree(gold_dir)
    convert([settings["labeled_dir"]], gold_dir, run / "input_manifest.json", settings["gold_reviewed"],
            settings.get("negatives", []), settings.get("other_comments", "ignore"),
            drop_custom_xml=settings.get("drop_custom_xml", True))
    missing = [d["id"] for d in docs if not (gold_dir / (d["id"] + ".labels.json")).exists()]
    table: dict = defaultdict(Counter)
    for d in docs:
        path = gold_dir / (d["id"] + ".labels.json")
        if path.exists():
            for e in read(path)["entities"]:
                table[e["type"]][d["split"]] += 1
    print("Số thực thể đáp án theo loại (đã gán):")
    for kind in sorted(table):
        small = " · ít, chỉ báo số đếm" if table[kind]["test"] < settings["criteria"]["min_type_entities"] else ""
        print(f"  {kind}: phát triển {table[kind]['dev']}, kiểm thử {table[kind]['test']}{small}")
    if missing and settings.get("skip_unlabeled", False):
        docs = _drop_unlabeled(run, docs, missing, settings["criteria"]["min_test_groups"])
        missing = []
    if missing:
        groups = {d["id"]: d["group"] for d in docs}
        raise ValueError(f"Thiếu nhãn cho {len(missing)} tài liệu (thiếu nhãn khác với âm tính): "
                         + ", ".join(f"{m} ({groups[m]})" for m in missing)
                         + ". Gán nhãn; hoặc khai tài liệu không có thực thể bằng NEGATIVES; hoặc, nếu đó là bản PDF "
                         "của một Word khác tên, loại khỏi phiên bằng EXCLUDE.")
    if not settings["gold_reviewed"]:
        print("Nhãn đang để reviewed=false. Đặt GOLD_REVIEWED=True sau khi rà soát rồi chạy lại bước này.", flush=True)


def _drop_unlabeled(run, docs, missing, min_test_groups):
    """Bỏ tài liệu không đọc ra được nhãn khỏi phiên (chạy trước khóa) và ghi rõ để báo cáo; cập nhật cách chia và kiểm kê."""
    run = Path(run)
    dropped = [d for d in docs if d["id"] in set(missing)]
    kept = [d for d in docs if d["id"] not in set(missing)]
    if not kept:
        raise ValueError("Không còn tài liệu nào có nhãn.")
    write_json(run / "inputs.json", kept)
    split = read(run / "split.json")
    split["documents"] = [x for x in split["documents"] if x["id"] not in set(missing)]
    split["split_sha256"] = canonical_hash(sorted((d["id"], d["text_sha256"], d["split"]) for d in kept))
    write_json(run / "split.json", split)
    inventory = read(run / "inventory.json")
    inventory.update(n_test=sum(d["split"] == "test" for d in kept), n_dev=sum(d["split"] == "dev" for d in kept),
                     n_test_families=len({d["family"] for d in kept if d["split"] == "test"}),
                     n_dev_families=len({d["family"] for d in kept if d["split"] == "dev"}),
                     split_sha256=split["split_sha256"], skipped_unlabeled=len(dropped))
    inventory["too_small"] = inventory["n_test_families"] < min_test_groups
    write_json(run / "inventory.json", inventory)
    write_json(run / "bo_qua_thieu_nhan.json", [{"id": d["id"], "group": d["group"], "family": d["family"]} for d in dropped])
    print(f"ĐÃ BỎ {len(dropped)} tài liệu không đọc ra được nhãn (khai trong báo cáo như hạn chế): "
          + ", ".join(f"{d['id']} ({d['group']})" for d in dropped))
    print(f"Còn lại {inventory['n_test']} tài liệu kiểm thử, {inventory['n_test_families']} họ mẫu; mã băm cách chia mới: "
          f"{split['split_sha256'][:16]}")
    if inventory["too_small"]:
        raise SmallTestSet(f"Sau khi bỏ, chỉ còn {inventory['n_test_families']} họ mẫu, dưới mức tối thiểu {min_test_groups}.")
    return kept


def load_gold(run, docs):
    from notebook_worker import reviewed_gold
    return reviewed_gold(docs, Path(run) / "gold")


# --------------------------------------------------------------------------------------- khóa

def _prediction_files(run, split=None):
    base = Path(run) / "predictions"
    pattern = f"epoch*/{split}/*/*.json" if split else "epoch*/*/*/*.json"
    return sorted(base.glob(pattern)) if base.exists() else []


def lock(settings):
    run = Path(settings["run_dir"])
    docs = read(run / "inputs.json")
    gold, hashes = load_gold(run, docs)
    reviewer = settings.get("gold_reviewer", "").strip()
    if not reviewer:
        raise ValueError("Cần ghi tên người duyệt nhãn (GOLD_REVIEWER).")
    criteria = settings["criteria"]
    previous = read(run / "lock.json") if (run / "lock.json").exists() else None
    if previous is None:
        if _prediction_files(run):
            raise ValueError("Đã có dự đoán trước khi khóa; nhãn phải khóa trước mọi dự đoán. Tạo RUN_ID mới.")
    else:
        if _prediction_files(run, "test"):
            raise ValueError("Tập kiểm thử đã được đo; không khóa lại. Muốn đo lại phải tạo RUN_ID mới và coi tập đã lộ.")
        if (previous["criteria_sha256"] != canonical_hash(criteria) or previous["gold_sha256"] != hashes
                or previous["split_sha256"] != read(run / "split.json")["split_sha256"]):
            raise ValueError("Khóa lại chỉ được đổi mã: tiêu chí, nhãn và cách chia phải giữ nguyên như lần khóa đầu.")
        history = read(run / "lock_history.json") if (run / "lock_history.json").exists() else []
        write_json(run / "lock_history.json", history + [previous])
    entry = {"schema": 1, "epoch": (previous["epoch"] + 1) if previous else 1,
             "created_utc": datetime.now(timezone.utc).isoformat(),
             "payload_sha256": settings["payload_sha256"], "plan": settings["plan"],
             "dev_sources": settings["dev_sources"], "split_sha256": read(run / "split.json")["split_sha256"],
             "gold_sha256": hashes, "gold_reviewer": reviewer,
             "gold_exposure": previous["gold_exposure"] if previous else "before_predictions",
             "criteria": criteria, "criteria_sha256": canonical_hash(criteria), "policy": settings["policy"],
             "seed": settings["seed"], "bootstrap": settings["bootstrap"], "permutations": settings["permutations"],
             "configurations": ALL_CONFIGS, "n_entities": sum(map(len, gold.values()))}
    write_json(run / "lock.json", entry)
    print(f"ĐÃ KHÓA (lần {entry['epoch']}): mã {entry['payload_sha256'][:12]}, {len(docs)} tài liệu, "
          f"{entry['n_entities']} thực thể, tiêu chí {entry['criteria_sha256'][:12]}.", flush=True)


def read_lock(settings):
    path = Path(settings["run_dir"]) / "lock.json"
    if not path.exists():
        raise FileNotFoundError("Chưa khóa giao thức. Chạy bước khóa trước khi dự đoán.")
    entry = read(path)
    if entry["payload_sha256"] != settings["payload_sha256"]:
        raise ValueError("Mã của notebook khác mã đã khóa. Sau khi chỉnh luật, chạy lại bước khóa (chỉ cho phép khi tập kiểm thử chưa đo).")
    return entry


# --------------------------------------------------------------------------------------- biến thể không dấu

def strip_accents(text, gold):
    """Bỏ dấu tiếng Việt, tính lại vị trí nhãn. Độ dài thường giữ nguyên nhưng vẫn ánh xạ tổng quát."""
    parts, pos = [], [0]
    for ch in text:
        base = "".join(c for c in unicodedata.normalize("NFD", ch) if unicodedata.category(c) != "Mn")
        base = base.replace("đ", "d").replace("Đ", "D")
        parts.append(base)
        pos.append(pos[-1] + len(base))
    mapped = []
    for g in gold:
        a, b = pos[g["start"]], pos[g["end"]]
        if a < b:
            mapped.append({**g, "start": a, "end": b})
    return "".join(parts), mapped


# --------------------------------------------------------------------------------------- dự đoán

def _runner(configuration, policy):
    from benchmark_session import configuration_functions
    from viguard_engine import detect

    if configuration in ABLATION:
        flags = ABLATION[configuration]
        return lambda text, model: detect(text, {**policy, **flags}, model)
    return configuration_functions(policy)[configuration]


def _runtime(settings, configuration):
    """Nạp mô hình (trừ cấu hình chỉ dùng regex). Tách riêng để test thay bằng bản giả."""
    import notebook_worker as worker

    worker.require_ready(settings)
    worker.offline(settings)
    if configuration == "regex":
        return None, None
    from benchmark_session import open_model
    return open_model(Path(settings["model_root"]) / "gliner_multi-v2.1", settings["device"], settings["seed"])


def _spans_json(entities, text):
    out = []
    for e in entities:
        if not 0 <= e.start < e.end <= len(text):
            raise ValueError("Dự đoán sai vị trí ký tự.")
        out.append({"start": e.start, "end": e.end, "type": e.type, "score": float(e.score)})
    return out


def _second_runtime(settings):
    """Nạp bộ dò thứ hai (ngoại tuyến, đã kiểm SHA ở bước chuẩn bị). Tách riêng để test thay bằng bản giả."""
    from viguard_engine import TokenClassifierModel

    path = Path(settings["model_root"]) / "openmed-pii-vi"
    return TokenClassifierModel(path), {"name": "openmed-pii-vi", "path": path.name}


def _run_second(text, model, second, policy, base_runner):
    """A2 + bộ dò thứ hai. Trả (thực thể sau khi chấp nhận hết, thực thể A2, nghi ngờ)."""
    from viguard_engine import accept_suspects, find_suspects, normalize

    base = base_runner(text, model)
    suspects = find_suspects(normalize(text), base, second, exclude=policy.get("exclude") or [])
    return accept_suspects(base, suspects), base, suspects


def predict(settings, split, variant, configuration):
    if split not in ("dev", "test") or variant not in ("goc", "khong_dau") or configuration not in ALL_CONFIGS:
        raise ValueError("split ∈ {dev, test}; variant ∈ {goc, khong_dau}; cấu hình phải thuộc " + ", ".join(ALL_CONFIGS))
    if variant == "khong_dau" and configuration not in ACCENT_CONFIGS:
        raise ValueError("Biến thể không dấu chỉ chạy cho " + ", ".join(ACCENT_CONFIGS))
    run = Path(settings["run_dir"])
    entry = read_lock(settings)
    docs = [d for d in read(run / "inputs.json") if d["split"] == split]
    all_docs = read(run / "inputs.json")
    gold, hashes = load_gold(run, all_docs)
    if hashes != entry["gold_sha256"]:
        raise ValueError("Nhãn đã đổi sau khi khóa.")
    if split == "test" and any(p.name == configuration + ".json" and p.parent.name == variant
                               for p in _prediction_files(run, "test")):
        raise FileExistsError("Tập kiểm thử chỉ đo một lần cho mỗi cấu hình và biến thể; không ghi đè. "
                              "Đo lại cần RUN_ID mới và coi tập là đã lộ.")
    target = run / "predictions" / f"epoch{entry['epoch']}" / split / variant / (configuration + ".json")
    if target.exists():
        raise FileExistsError("Đã có kết quả cho cấu hình này trong lần khóa hiện tại.")
    target.parent.mkdir(parents=True, exist_ok=True)
    model, info = _runtime(settings, configuration)
    second = None
    if configuration == SECOND:
        second, info2 = _second_runtime(settings)
        info = {**(info or {}), "second_detector": info2}
    runner = _runner("viguard" if configuration == SECOND else configuration, entry["policy"])
    payload = {"schema": 1, "configuration": configuration, "split": split, "variant": variant,
               "epoch": entry["epoch"], "complete": False, "records": [], "model": info,
               "lock_sha256": file_sha256(run / "lock.json")}
    write_json(target, payload)
    for i, d in enumerate(docs, 1):
        text, g = d["text"], gold[d["id"]]
        if variant == "khong_dau":
            text, g = strip_accents(text, g)
        start = time.perf_counter()
        extra = {}
        if configuration == SECOND:
            entities, base, suspects = _run_second(text, model, second, entry["policy"], runner)
            extra = {"base_pred": _spans_json(base, text),
                     "suspects": [{**_spans_json([x], text)[0], "reason": x.reason, "covered": float(x.covered)} for x in suspects]}
        else:
            entities = runner(text, model)
        elapsed = time.perf_counter() - start
        pred = _spans_json(entities, text)
        payload["records"].append({"id": d["id"], "folder": d["folder"], "family": d["family"], "text": text, "gold": g, "pred": pred,
                                   "elapsed_s": elapsed, "n_words": len(text.split()), **extra})
        write_json(target, payload)
        print(f"[{split}/{variant}/{configuration}] {i}/{len(docs)} {d['id']}: {len(pred)} dự đoán, {elapsed:.2f}s", flush=True)
    payload["complete"] = True
    write_json(target, payload)
    print("HOÀN TẤT", split, variant, configuration, flush=True)


# --------------------------------------------------------------------------------------- thống kê

def wilson(k, n, z=1.959964):
    if n == 0:
        return None, None
    p, d = k / n, 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, centre - half), min(1.0, centre + half)


def _clusters(rows, groups, clusters):
    """{nguồn: {họ mẫu: [dòng]}}. Không có `clusters` thì mỗi dòng là một họ riêng."""
    by = defaultdict(lambda: defaultdict(list))
    for i, (row, g) in enumerate(zip(rows, groups)):
        by[g][clusters[i] if clusters else i].append(row)
    return {g: [by[g][k] for k in sorted(by[g], key=str)] for g in sorted(by)}


def strat_bootstrap(rows, groups, repetitions=2000, seed=2026, clusters=None,
                    keys=("precision", "recall", "f2", "recall_overlap", "che_kin", "lo_hoan_toan")):
    """Bootstrap lấy mẫu lại họ mẫu trong từng nguồn (nguyên cả họ), giữ nguyên số họ mẫu mỗi nguồn."""
    if len(rows) < 2 or repetitions < 100:
        raise ValueError("Cần ít nhất 2 tài liệu và 100 lượt bootstrap.")
    by = _clusters(rows, groups, clusters)
    rng = random.Random(seed)
    draws = []
    for _ in range(repetitions):
        sample = []
        for g in by:
            units = by[g]
            for _ in units:
                sample += units[rng.randrange(len(units))]
        draws.append(scores(aggregate(sample)))
    out = {}
    for key in keys:
        values = [d[key] for d in draws if d[key] is not None]
        out[key] = {"low": percentile(values, .025), "high": percentile(values, .975), "valid_draws": len(values)}
    return out


def summarize_config(records, repetitions, seed):
    rows = [counts(r) for r in records]
    result = {**scores(aggregate(rows)), "n_docs": len(records),
              "n_families": len({r.get("family", r["id"]) for r in records}),
              "ci95": strat_bootstrap(rows, [r["folder"] for r in records], repetitions, seed,
                                      [r.get("family", r["id"]) for r in records])}
    result["seconds"] = sum(r["elapsed_s"] for r in records)
    result["ms_per_word"] = 1000 * result["seconds"] / max(1, sum(r["n_words"] for r in records))
    return result


def per_source(records):
    out = {}
    for folder in sorted({r["folder"] for r in records}):
        rows = [counts(r) for r in records if r["folder"] == folder]
        out[folder] = {**scores(aggregate(rows)), "n_docs": len(rows)}
    return out


def _delta(a_rows, b_rows, metric="f2"):
    fa, fb = scores(aggregate(a_rows))[metric], scores(aggregate(b_rows))[metric]
    return None if fa is None or fb is None else fa - fb


def paired_stratified(a, b, repetitions=2000, permutations=9999, seed=2026, metric="f2"):
    """ΔF2 = F2(a) − F2(b). KTC bootstrap phân tầng theo nguồn và lấy mẫu theo họ mẫu; p bằng hoán vị cặp đổi nhãn A/B
    nguyên họ mẫu (exact khi ≤ 14 họ, nếu nhiều hơn dùng Monte Carlo có hiệu chỉnh +1); ΔF2 từng nguồn và khi bỏ lần lượt
    từng nguồn (leave-one-source-out)."""
    a, b = align_records(a, b)
    if len(a) < 2:
        raise ValueError("Cần ít nhất 2 tài liệu để so sánh.")
    ca, cb = [counts(r) for r in a], [counts(r) for r in b]
    groups = [r["folder"] for r in a]
    families = [r.get("family", r["id"]) for r in a]
    observed = _delta(ca, cb, metric)
    by = defaultdict(list)
    for i, g in enumerate(groups):
        by[g].append(i)
    units = {g: [[i for i in by[g] if families[i] == f] for f in sorted({families[j] for j in by[g]})] for g in sorted(by)}
    rng = random.Random(seed + 1)
    boot = []
    for _ in range(repetitions):
        idx = []
        for g in units:
            pool = units[g]
            for _ in pool:
                idx += pool[rng.randrange(len(pool))]
        d = _delta([ca[i] for i in idx], [cb[i] for i in idx], metric)
        if d is not None:
            boot.append(d)
    clusters = [[i for i in range(len(a)) if families[i] == f] for f in sorted(set(families))]
    exact = len(clusters) <= 14
    total = 2 ** len(clusters) if exact else permutations
    extreme = 0
    for k in range(total):
        bits = k if exact else rng.getrandbits(len(clusters))
        x, y = list(ca), list(cb)
        for c, members in enumerate(clusters):
            if bits >> c & 1:
                for i in members:
                    x[i], y[i] = cb[i], ca[i]
        extreme += abs(_delta(x, y, metric)) >= abs(observed) - 1e-12
    pvalue = extreme / total if exact else (extreme + 1) / (total + 1)
    out = {"metric": metric, "delta_f2": observed, "ci_low": percentile(boot, .025), "ci_high": percentile(boot, .975),
           "p_two_sided": pvalue, "n_docs": len(a), "n_families": len(clusters), "n_permutations": total,
           "test": "family-paired exact permutation" if exact else "family-paired Monte Carlo permutation",
           "ci_method": "bootstrap phân tầng theo nguồn, lấy mẫu theo họ mẫu",
           "per_source": {g: _delta([ca[i] for i in by[g]], [cb[i] for i in by[g]], metric) for g in sorted(by)},
           "leave_one_source_out": {}}
    for g in sorted(by):
        rest = [i for i in range(len(a)) if groups[i] != g]
        out["leave_one_source_out"][g] = _delta([ca[i] for i in rest], [cb[i] for i in rest], metric) if rest else None
    return out


def short_name_endpoint(predictions, configs):
    """Chỉ số hẹp của W1: tỉ lệ che kín của HO_TEN gồm một từ (tên gọi ngắn như "Hùng")."""
    result = {}
    for config in configs:
        if config not in predictions:
            continue
        rows, n = [], 0
        for r in predictions[config]:
            short = [g for g in r["gold"] if g["type"] == "HO_TEN" and not re.search(r"\s", r["text"][g["start"]:g["end"]])]
            n += len(short)
            rows.append(counts({**r, "gold": short}))
        s = scores(aggregate(rows)) if rows else {}
        result[config] = {"n_short_names": n, "che_kin": s.get("che_kin"), "lo_hoan_toan": s.get("lo_hoan_toan")}
    return result


def type_table(records, min_entities):
    rows = []
    for kind in sorted({e["type"] for r in records for e in r["gold"]}):
        c = aggregate([counts(r, kind) for r in records])
        n = c[2]
        low, high = wilson(c[3], n)
        rows.append({"type": kind, "dap_an": n, "f2": scores(c)["f2"], "recall_strict": c[0] / n if n else None,
                     "recall_overlap": c[3] / n if n else None, "wilson_low": low, "wilson_high": high,
                     "n_docs": sum(1 for r in records if any(e["type"] == kind for e in r["gold"])),
                     "enough": n >= min_entities})
    return rows


# Nhóm định danh cho M11, chốt cùng mã nguồn nên nằm trong băm khóa: trực tiếp = một giá trị đủ để nhận ra
# hoặc liên hệ cá nhân/tổ chức; gián tiếp = cần ghép với thông tin khác.
IDENTIFIER_GROUPS = {
    "truc_tiep": ("EMAIL", "SDT", "CCCD", "CMND", "MST", "STK", "SO_THE", "HO_CHIEU", "BHXH", "BHYT"),
    "gian_tiep": ("HO_TEN", "TO_CHUC", "DIA_CHI", "MA_DU_AN"),
}


def _norm_value(text):
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def macro_f2(by_type_rows):
    """M9: trung bình F2 các loại đủ thực thể."""
    values = [t["f2"] for t in by_type_rows if t["enough"] and t["f2"] is not None]
    return sum(values) / len(values) if values else None


def entity_level_recall(records):
    """M10 (kiểu TAB): thực thể = các lần nhắc cùng loại và cùng giá trị trong một tài liệu.
    Chỉ được tính là bảo vệ đầy đủ khi mọi lần nhắc đều che kín (mọi ký tự không phải khoảng trắng bị phủ)."""
    entities = protected = mentions = covered_mentions = multi = multi_protected = 0
    for r in records:
        masked = bytearray(len(r["text"]))
        for p in r["pred"]:
            masked[p["start"]:p["end"]] = b"\x01" * (p["end"] - p["start"])
        groups = {}
        for g in r["gold"]:
            chars = [i for i in range(g["start"], g["end"]) if not r["text"][i].isspace()]
            ok = all(masked[i] for i in chars)
            groups.setdefault((g["type"], _norm_value(r["text"][g["start"]:g["end"]])), []).append(ok)
        for oks in groups.values():
            entities += 1
            mentions += len(oks)
            covered_mentions += sum(oks)
            protected += all(oks)
            if len(oks) > 1:
                multi += 1
                multi_protected += all(oks)
    low, high = wilson(protected, entities)
    return {"entities": entities, "protected": protected, "rate": protected / entities if entities else None,
            "wilson_low": low, "wilson_high": high, "mentions": mentions,
            "mention_rate": covered_mentions / mentions if mentions else None,
            "multi_mention_entities": multi,
            "multi_rate": multi_protected / multi if multi else None}


def identifier_groups(records, min_entities):
    """M11: recall chồng lấn và tỉ lệ che kín theo nhóm định danh trực tiếp/gián tiếp (tính theo loại, như M4)."""
    out = {}
    for name, kinds in IDENTIFIER_GROUPS.items():
        c = aggregate([counts(r, kind) for r in records for kind in kinds])
        n = c[2]
        low, high = wilson(c[4], n)
        out[name] = {"types": list(kinds), "dap_an": n, "recall_overlap": c[3] / n if n else None,
                     "che_kin": c[4] / n if n else None, "lo_hoan_toan": c[6] / n if n else None,
                     "wilson_low": low, "wilson_high": high, "enough": n >= min_entities}
    return out


# --------------------------------------------------------------------------------------- tiêu chí

def judge_min(point, low, threshold):
    """Đạt khi cận dưới KTC ≥ ngưỡng; chưa đạt khi ước lượng điểm đã dưới ngưỡng; còn lại chưa đủ bằng chứng."""
    if point is None or low is None:
        return VERDICT_NA
    return VERDICT_PASS if low >= threshold else (VERDICT_FAIL if point < threshold else VERDICT_OPEN)


def judge_max(point, high, threshold):
    if point is None or high is None:
        return VERDICT_NA
    return VERDICT_PASS if high <= threshold else (VERDICT_FAIL if point > threshold else VERDICT_OPEN)


def judge_superior(c, alpha, tolerance):
    """Khẳng định "tốt hơn": ΔF2 có cận dưới KTC > 0, p sau Holm < alpha và không nguồn nào âm quá dung sai."""
    if c.get("delta_f2") is None or c.get("ci_low") is None:
        return VERDICT_NA
    if c["ci_high"] < 0:
        return VERDICT_FAIL
    worse = [g for g, v in c["per_source"].items() if v is not None and v < -tolerance]
    if c["ci_low"] > 0 and c["p_holm"] < alpha and not worse:
        return VERDICT_PASS
    return VERDICT_OPEN


def evaluate_criteria(criteria, results):
    """Áp tiêu chí đã khóa lên kết quả của tập kiểm thử. Trả danh sách dòng: id, nội dung, giá trị, ngưỡng, kết luận."""
    viguard = results["summary"]["viguard"]
    ci = viguard["ci95"]
    enough = results["n_entities"] >= criteria["min_test_entities"]
    rows = []

    def add(cid, text, value, threshold, verdict, note=""):
        rows.append({"id": cid, "criterion": text, "value": value, "threshold": threshold, "verdict": verdict, "note": note})

    add("C1", "Bảo vệ: tỉ lệ lộ hoàn toàn của ViGuard A2, cận trên KTC 95%", ci["lo_hoan_toan"]["high"],
        f"≤ {criteria['C1_leak_max']}",
        judge_max(viguard["lo_hoan_toan"], ci["lo_hoan_toan"]["high"], criteria["C1_leak_max"]) if enough else VERDICT_NA,
        f"ước lượng điểm {viguard['lo_hoan_toan']}" if enough else f"cần ≥ {criteria['min_test_entities']} thực thể")
    add("C2", "Chất lượng: micro F2 khớp chặt của ViGuard A2, cận dưới KTC 95%", ci["f2"]["low"],
        f"≥ {criteria['C2_f2_min']}",
        judge_min(viguard["f2"], ci["f2"]["low"], criteria["C2_f2_min"]) if enough else VERDICT_NA,
        f"ước lượng điểm {viguard['f2']}" if enough else f"cần ≥ {criteria['min_test_entities']} thực thể")
    sources = {g: v for g, v in results["per_source"]["viguard"].items() if v["dap_an"] >= criteria["C3_min_source_entities"]}
    if sources:
        low = {g: v["f2"] for g, v in sources.items() if v["f2"] is not None and v["f2"] < criteria["C3_source_f2_min"]}
        add("C3", "Nhất quán: F2 từng nguồn kiểm thử (nguồn đủ thực thể)", {g: v["f2"] for g, v in sources.items()},
            f"mỗi nguồn ≥ {criteria['C3_source_f2_min']}", VERDICT_FAIL if low else VERDICT_PASS,
            "nguồn dưới ngưỡng: " + ", ".join(sorted(low)) if low else "")
    else:
        add("C3", "Nhất quán: F2 từng nguồn kiểm thử", None, f"mỗi nguồn ≥ {criteria['C3_source_f2_min']}", VERDICT_NA,
            f"không nguồn nào có ≥ {criteria['C3_min_source_entities']} thực thể")
    conf = {c["id"]: c for c in results["confirmatory"]}
    c5 = conf.get("C5")
    if c5 and c5.get("delta_f2") is not None:
        add("C4", "Không kém đối chứng: ΔF2 (A2 − Regex+GLiNER), cận dưới KTC", c5["ci_low"], f"≥ -{criteria['C4_margin']}",
            judge_min(c5["delta_f2"], c5["ci_low"], -criteria["C4_margin"]), f"ΔF2 = {c5['delta_f2']}")
    else:
        add("C4", "Không kém đối chứng", None, f"≥ -{criteria['C4_margin']}", VERDICT_NA, "chưa có so sánh C5")
    for cid, text in (("C5", "Tốt hơn đối chứng (Holm): ViGuard A2 so với Regex+GLiNER"),
                      ("C6", "W1 có tác dụng (Holm): A1 so với A0"),
                      ("C7", "W2 có tác dụng (Holm, văn bản không dấu): A2 so với A1")):
        c = conf.get(cid)
        if c is None or c.get("delta_f2") is None:
            add(cid, text, None, "ΔF2 > 0, p Holm < α", VERDICT_NA, "chưa chạy hoặc không tính được")
            continue
        add(cid, text, {"delta_f2": c["delta_f2"], "ci": [c["ci_low"], c["ci_high"]], "p_holm": c["p_holm"]},
            f"cận dưới > 0, p Holm < {criteria['alpha']}, không nguồn nào âm hơn {criteria['w_source_tolerance']}"
            if cid != "C5" else f"cận dưới > 0, p Holm < {criteria['alpha']}",
            judge_superior(c, criteria["alpha"], criteria["w_source_tolerance"] if cid != "C5" else 1.0),
            "ΔF2 từng nguồn: " + ", ".join(f"{g} {v:+.3f}" for g, v in c["per_source"].items() if v is not None))
    assessable = [t for t in results["by_type"] if t["enough"]]
    if assessable:
        low = [t["type"] for t in assessable if t["recall_overlap"] < criteria["C8_type_recall_min"]]
        add("C8", "Theo loại: recall chồng lấn của ViGuard A2 (loại đủ thực thể)",
            {t["type"]: round(t["recall_overlap"], 3) for t in assessable}, f"mỗi loại ≥ {criteria['C8_type_recall_min']}",
            VERDICT_FAIL if low else VERDICT_PASS,
            ("loại dưới ngưỡng: " + ", ".join(low) + ". " if low else "")
            + "loại ít thực thể (không kết luận): " + (", ".join(t["type"] for t in results["by_type"] if not t["enough"]) or "không"))
    else:
        add("C8", "Theo loại", None, f"mỗi loại ≥ {criteria['C8_type_recall_min']}", VERDICT_NA,
            f"không loại nào có ≥ {criteria['min_type_entities']} thực thể")
    return rows


def _touches(text, a, b, g):
    """Khoảng [a, b) chạm đáp án g ở ít nhất một ký tự không phải khoảng trắng."""
    return any(not text[i].isspace() for i in range(max(a, g["start"]), min(b, g["end"])))


def ideal_records(records):
    """Cận trên (giả định người duyệt luôn đúng): chỉ nhận nghi ngờ chạm một đáp án; thực thể A2 bị phủ thì được thay."""
    out = []
    for r in records:
        taken = [s for s in r["suspects"] if any(_touches(r["text"], s["start"], s["end"], g) for g in r["gold"])]
        keep = [p for p in r["base_pred"] if not any(p["start"] < s["end"] and s["start"] < p["end"] for s in taken)]
        pred = sorted(keep + [{k: s[k] for k in ("start", "end", "type", "score")} for s in taken],
                      key=lambda p: (p["start"], p["end"]))
        out.append({**r, "pred": pred})
    return out


def second_detector_report(pool, repetitions, permutations, seed):
    """Tác dụng của bộ dò thứ hai (thăm dò, không nằm trong tiêu chí C1–C8 đã khóa). pool: {config: records}."""
    base, so2 = pool["viguard"], pool[SECOND]
    ideal = pool[SECOND_IDEAL]
    sus = [(r, s) for r in so2 for s in r["suspects"]]
    hit = [any(_touches(r["text"], s["start"], s["end"], g) for g in r["gold"]) for r, s in sus]
    low, high = wilson(sum(hit), len(hit))
    by_type: dict = {}
    for (r, s), h in zip(sus, hit):
        t = by_type.setdefault(s["type"], {"nghi_ngo": 0, "chạm_đáp_án": 0})
        t["nghi_ngo"] += 1
        t["chạm_đáp_án"] += h
    by_reason: dict = {}
    for (r, s), h in zip(sus, hit):
        t = by_reason.setdefault(s["reason"], {"nghi_ngo": 0, "chạm_đáp_án": 0})
        t["nghi_ngo"] += 1
        t["chạm_đáp_án"] += h
    comparisons = []
    for label, other, metric in (("Lộ hoàn toàn: A2 + bộ dò thứ hai (chấp nhận hết) so với A2", so2, "lo_hoan_toan"),
                                 ("Lộ hoàn toàn: A2 + bộ dò thứ hai (lý tưởng) so với A2", ideal, "lo_hoan_toan"),
                                 ("F2: A2 + bộ dò thứ hai (chấp nhận hết) so với A2", so2, "f2"),
                                 ("F2: A2 + bộ dò thứ hai (lý tưởng) so với A2", ideal, "f2")):
        comparisons.append({"name": label, **paired_stratified(other, base, repetitions, permutations, seed, metric)})
    for c, p in zip(comparisons, holm([c["p_two_sided"] for c in comparisons])):
        c["p_holm"] = p
    return {"n_docs": len(so2), "n_suspects": len(sus), "suspects_per_doc": len(sus) / max(1, len(so2)),
            "suspect_precision": (sum(hit) / len(hit)) if hit else None, "suspect_precision_ci95": [low, high] if hit else None,
            "by_type": by_type, "by_reason": by_reason,
            "per_source_suspects": {g: sum(1 for r, _ in sus if r["folder"] == g) for g in sorted({r["folder"] for r in so2})},
            "comparisons": comparisons, "note": "thăm dò; p Holm trong họ 4 phép; ngoài C1–C8"}


def analyze_records(predictions, criteria, repetitions, permutations, seed):
    """predictions: {variant: {config: records}}. Hàm thuần; không đọc/ghi tệp."""
    goc = dict(predictions["goc"])
    if "viguard" not in goc:
        raise ValueError("Thiếu cấu hình viguard.")
    if SECOND in goc:
        goc[SECOND_IDEAL] = ideal_records(goc[SECOND])
        predictions = {**predictions}
        if SECOND in predictions.get("khong_dau", {}):
            predictions["khong_dau"] = {**predictions["khong_dau"], SECOND_IDEAL: ideal_records(predictions["khong_dau"][SECOND])}
    results = {"summary": {k: summarize_config(r, repetitions, seed) for k, r in goc.items()},
               "per_source": {k: per_source(r) for k, r in goc.items()},
               "n_docs": len(goc["viguard"]),
               "n_entities": sum(len(r["gold"]) for r in goc["viguard"]),
               "by_type": type_table(goc["viguard"], criteria["min_type_entities"]),
               "short_names": short_name_endpoint(goc, ("viguard_a0", "viguard_a1", "viguard"))}
    results["macro_f2"] = macro_f2(results["by_type"])
    results["entity_level"] = {k: entity_level_recall(r) for k, r in goc.items()}
    results["identifier_groups"] = {k: identifier_groups(r, criteria["min_type_entities"]) for k, r in goc.items()}
    if "khong_dau" in predictions:
        results["robustness_unaccented"] = {k: summarize_config(r, repetitions, seed)
                                            for k, r in predictions["khong_dau"].items()}
    confirmatory = []
    for spec in CONFIRMATORY:
        pool = predictions.get(spec["variant"], {})
        if spec["a"] in pool and spec["b"] in pool:
            confirmatory.append({**spec, **paired_stratified(pool[spec["a"]], pool[spec["b"]], repetitions, permutations, seed)})
        else:
            confirmatory.append({**spec, "delta_f2": None, "ci_low": None, "ci_high": None, "p_holm": None,
                                 "per_source": {}, "leave_one_source_out": {}, "note": "chưa chạy"})
    done = [c for c in confirmatory if c["delta_f2"] is not None]
    for c, p in zip(done, holm([c["p_two_sided"] for c in done]) if done else []):
        c["p_holm"] = p
    results["confirmatory"] = confirmatory
    exploratory = []
    for other in ("regex", "gliner_tho", "gliner_hau_xu_ly"):
        if other in goc:
            exploratory.append({"a": "viguard", "b": other, **paired_stratified(goc["viguard"], goc[other], repetitions, permutations, seed),
                                "note": "thăm dò, p chưa hiệu chỉnh"})
    results["exploratory"] = exploratory
    if SECOND in goc:
        results["second_detector"] = {"goc": second_detector_report(goc, repetitions, permutations, seed)}
        nd = predictions.get("khong_dau", {})
        if "viguard" in nd and SECOND in nd:
            results["second_detector"]["khong_dau"] = second_detector_report(nd, repetitions, permutations, seed)
    return results


# --------------------------------------------------------------------------------------- phân tích

def load_predictions(settings, entry, split):
    run = Path(settings["run_dir"])
    docs = sorted(d["id"] for d in read(run / "inputs.json") if d["split"] == split)
    out: dict = {}
    for variant in ("goc", "khong_dau"):
        for config in ALL_CONFIGS:
            path = run / "predictions" / f"epoch{entry['epoch']}" / split / variant / (config + ".json")
            if not path.exists():
                continue
            saved = read(path)
            if not saved["complete"] or saved["lock_sha256"] != file_sha256(run / "lock.json"):
                raise ValueError(f"Kết quả chưa hoàn tất hoặc không thuộc lần khóa hiện tại: {split}/{variant}/{config}")
            if sorted(r["id"] for r in saved["records"]) != docs:
                raise ValueError(f"Kết quả không đủ tài liệu: {split}/{variant}/{config}")
            out.setdefault(variant, {})[config] = sorted(saved["records"], key=lambda r: r["id"])
    missing = [c for c in ALL_CONFIGS if c not in out.get("goc", {})]
    if missing:
        raise ValueError("Chưa đủ cấu hình trên văn bản gốc: " + ", ".join(missing))
    return out


def _fmt(x, digits=3):
    return "–" if x is None else (f"{x:.{digits}f}" if isinstance(x, float) else str(x))


def analyze(settings, split):
    run = Path(settings["run_dir"])
    entry = read_lock(settings)
    target = run / f"analysis_{split}_epoch{entry['epoch']}"
    if target.exists():
        raise FileExistsError("Đã có phân tích cho lần khóa này; không ghi đè.")
    predictions = load_predictions(settings, entry, split)
    results = analyze_records(predictions, entry["criteria"], entry["bootstrap"], entry["permutations"], entry["seed"])
    verdicts = evaluate_criteria(entry["criteria"], results) if split == "test" else []
    target.mkdir()
    write_json(target / "results.json", results)
    write_json(target / "criteria_verdict.json", verdicts)
    confusion = None
    for variant, pool in predictions.items():
        for config, records in pool.items():
            if variant == "goc" and config == "viguard":
                matrix, errors = diagnostics(records)
                confusion = matrix
                with (target / "errors_PRIVATE.csv").open("w", encoding="utf-8-sig", newline="") as f:
                    w = csv.DictWriter(f, fieldnames=["id", "error", "gold_type", "pred_type", "gold_text", "pred_text"])
                    w.writeheader()
                    w.writerows(errors)
                write_json(target / "confusion.json", matrix)
    plot_results(results, verdicts, target, split)
    plot_extra(results, target, split, confusion)
    write_json(target / "source_alias_PRIVATE.json", source_aliases(results))
    print_report(results, verdicts, split)
    print("Đã ghi:", target, flush=True)


def print_report(results, verdicts, split):
    label = "KIỂM THỬ KHÓA" if split == "test" else "PHÁT TRIỂN (tham khảo, không dùng để kết luận)"
    print(f"\n=== {label}: {results['n_docs']} nhóm nguồn, {results['n_entities']} thực thể ===")
    print(f"{'cấu hình':28} {'P':>6} {'R':>6} {'F2':>6} {'F2 KTC95%':>15} {'lộ h.toàn':>10}")
    for key, s in results["summary"].items():
        c = s["ci95"]["f2"]
        print(f"{CONFIG_LABELS[key]:28} {_fmt(s['precision']):>6} {_fmt(s['recall']):>6} {_fmt(s['f2']):>6} "
              f"{_fmt(c['low']) + '–' + _fmt(c['high']):>15} {_fmt(s['lo_hoan_toan']):>10}")
    print("\nF2 theo nguồn:")
    for key in ("regex_gliner", "viguard"):
        print("  " + CONFIG_LABELS[key] + ": " + "; ".join(
            f"{g} {_fmt(v['f2'])} (n={v['dap_an']})" for g, v in results["per_source"][key].items()))
    print("\nSo sánh khẳng định (Holm trong họ 3 phép):")
    for c in results["confirmatory"]:
        if c["delta_f2"] is None:
            print(f"  {c['id']} {c['name']}: chưa chạy")
            continue
        print(f"  {c['id']} {c['name']}: ΔF2 {c['delta_f2']:+.3f} (KTC {c['ci_low']:+.3f}…{c['ci_high']:+.3f}), "
              f"p {c['p_two_sided']:.4f}, p Holm {c['p_holm']:.4f}; từng nguồn: "
              + ", ".join(f"{g} {_fmt(v)}" for g, v in c["per_source"].items()))
    print(f"\nmacro F2 (loại đủ thực thể): {_fmt(results.get('macro_f2'))}")
    print("Che thừa (ký tự ngoài đáp án bị che): " + "; ".join(
        f"{CONFIG_LABELS[k]} {_fmt(s.get('che_thua'))}" for k, s in results["summary"].items()))
    print("Che theo thực thể qua mọi lần nhắc (M10): " + "; ".join(
        f"{CONFIG_LABELS[k]} {_fmt(e['rate'])} ({e['protected']}/{e['entities']}, nhiều lần nhắc: {_fmt(e['multi_rate'])} trên {e['multi_mention_entities']})"
        for k, e in results["entity_level"].items() if k in ("regex_gliner", "viguard")))
    for k in ("regex_gliner", "viguard"):
        g = results["identifier_groups"].get(k)
        if g:
            print(f"Nhóm định danh (M11, {CONFIG_LABELS[k]}): " + "; ".join(
                f"{n} che kín {_fmt(v['che_kin'])} (n={v['dap_an']}{'' if v['enough'] else ', ít'})" for n, v in g.items()))
    print("\nTên gọi ngắn (chỉ số hẹp của W1): " + "; ".join(
        f"{CONFIG_LABELS[k]} che kín {_fmt(v['che_kin'])} (n={v['n_short_names']})" for k, v in results["short_names"].items()))
    for variant, block in (results.get("second_detector") or {}).items():
        name = "văn bản gốc" if variant == "goc" else "văn bản không dấu"
        lo, hi = block["suspect_precision_ci95"] or (None, None)
        print(f"\nBộ dò thứ hai (thăm dò, {name}): {block['n_suspects']} nghi ngờ ({_fmt(block['suspects_per_doc'], 1)}/tài liệu), "
              f"chạm đáp án {_fmt(block['suspect_precision'])} (KTC95 {_fmt(lo)}–{_fmt(hi)})")
        print("  theo loại: " + "; ".join(f"{t} {v['chạm_đáp_án']}/{v['nghi_ngo']}" for t, v in sorted(block["by_type"].items())))
        print("  theo lý do: " + "; ".join(f"{t} {v['chạm_đáp_án']}/{v['nghi_ngo']}" for t, v in sorted(block["by_reason"].items())))
        for c in block["comparisons"]:
            print(f"  {c['name']}: Δ {c['delta_f2']:+.3f} (KTC {c['ci_low']:+.3f}…{c['ci_high']:+.3f}), p {c['p_two_sided']:.4f}, p Holm {c['p_holm']:.4f}")
    print("\nTheo loại (ViGuard A2):")
    for t in results["by_type"]:
        flag = "" if t["enough"] else "  [ít thực thể: chỉ báo số đếm]"
        print(f"  {t['type']:9} n={t['dap_an']:4} recall chặt {_fmt(t['recall_strict'])} chồng lấn {_fmt(t['recall_overlap'])} "
              f"Wilson {_fmt(t['wilson_low'])}–{_fmt(t['wilson_high'])}{flag}")
    if verdicts:
        print("\n=== KẾT LUẬN THEO TIÊU CHÍ ĐÃ KHÓA ===")
        for v in verdicts:
            print(f"  {v['id']}: {v['verdict']:28} {v['criterion']} · ngưỡng {v['threshold']}" + (f" · {v['note']}" if v["note"] else ""))
        print("Giới hạn: ít nguồn nên p chỉ mô tả; xem ΔF2 từng nguồn để đánh giá tính nhất quán.")


def plot_results(results, verdicts, out_dir, split):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.family": "DejaVu Sans", "axes.spines.top": False, "axes.spines.right": False})
    caption = f"{results['n_docs']} nhóm nguồn · {results['n_entities']} thực thể · tập {split}"
    keys = list(results["summary"])
    fig, ax = plt.subplots(figsize=(9, 4.6))
    for i, key in enumerate(keys):
        s = results["summary"][key]
        ax.barh(i, s["f2"] or 0, color="#126E75" if key == "viguard" else "#8497AD")
        ax.plot([s["ci95"]["f2"]["low"], s["ci95"]["f2"]["high"]], [i, i], color="#172334", linewidth=2)
    ax.set(yticks=range(len(keys)), yticklabels=[CONFIG_LABELS[k] for k in keys], xlim=(0, 1), xlabel="F2 khớp chặt (micro)",
           title="So sánh cấu hình; đoạn: KTC 95% bootstrap phân tầng theo nguồn\n" + caption)
    fig.tight_layout()
    for ext in ("png", "svg"):
        fig.savefig(out_dir / f"B1_so_sanh_f2.{ext}", dpi=300)
    plt.close(fig)
    sources = sorted(results["per_source"]["viguard"])
    fig, ax = plt.subplots(figsize=(9, 4.6))
    width = .38
    for j, key in enumerate(("regex_gliner", "viguard")):
        ax.bar([i + (j - .5) * width for i in range(len(sources))],
               [results["per_source"][key][s]["f2"] or 0 for s in sources], width, label=CONFIG_LABELS[key],
               color=("#8497AD", "#126E75")[j])
    aliases = source_aliases(results)
    ax.set(xticks=range(len(sources)), xticklabels=[aliases[x] for x in sources], ylim=(0, 1), ylabel="F2 khớp chặt",
           title="F2 theo nguồn: nhất quán hay chỉ đúng với một doanh nghiệp\n" + caption)
    ax.legend()
    fig.tight_layout()
    for ext in ("png", "svg"):
        fig.savefig(out_dir / f"B2_f2_theo_nguon.{ext}", dpi=300)
    plt.close(fig)
    done = [c for c in results["confirmatory"] if c["delta_f2"] is not None]
    if done:
        fig, ax = plt.subplots(figsize=(9, 1.8 + .9 * len(done)))
        for i, c in enumerate(done):
            ax.plot([c["ci_low"], c["ci_high"]], [i, i], color="#126E75", linewidth=2)
            ax.plot(c["delta_f2"], i, "o", color="#126E75")
            for g, v in c["per_source"].items():
                if v is not None:
                    ax.plot(v, i + .22, "x", color="#C44B4F")
        ax.axvline(0, color="#172334", linewidth=1)
        ax.set(yticks=range(len(done)), yticklabels=[f"{c['id']} {c['name']}" for c in done], xlabel="ΔF2 (chấm: tổng, x: từng nguồn)",
               title="Chênh lệch F2 cặp, KTC phân tầng theo nguồn\n" + caption)
        fig.tight_layout()
        for ext in ("png", "svg"):
            fig.savefig(out_dir / f"B3_forest_delta_f2.{ext}", dpi=300)
        plt.close(fig)


def source_aliases(results):
    """Tên nguồn có thể là tên doanh nghiệp: biểu đồ đưa ra ngoài dùng N1, N2... (bảng đối chiếu chỉ ghi ở máy)."""
    return {g: f"N{i}" for i, g in enumerate(sorted(results["per_source"]["viguard"]), 1)}


C_TEAL, C_GREY, C_RED, C_AMBER, C_DARK = "#126E75", "#8497AD", "#C44B4F", "#D9A441", "#172334"


def plot_extra(results, out_dir, split, confusion=None):
    """K4–K11 (kế hoạch triển khai kiểm định). Chỉ vẽ số đếm, tỉ lệ và mã loại, không có chữ của tài liệu."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import LinearSegmentedColormap

    plt.rcParams.update({"font.family": "DejaVu Sans", "axes.spines.top": False, "axes.spines.right": False})
    aliases = source_aliases(results)
    caption = f"{results['n_docs']} nhóm nguồn · {results['n_entities']} thực thể · tập {split}"
    summary, labels = results["summary"], CONFIG_LABELS

    def save(fig, name):
        fig.tight_layout()
        for ext in ("png", "svg"):
            fig.savefig(out_dir / f"{name}.{ext}", dpi=300)
        plt.close(fig)

    rows = results["by_type"]
    if rows:
        fig, ax = plt.subplots(figsize=(9, .42 * len(rows) + 1.9))
        for i, t in enumerate(rows):
            color = C_TEAL if t["enough"] else "#B8C0CC"
            ax.plot([t["wilson_low"], t["wilson_high"]], [i, i], color=color, linewidth=2)
            ax.plot(t["recall_overlap"], i, "o", color=color)
        ax.set(yticks=range(len(rows)), yticklabels=[f"{t['type']} (n={t['dap_an']})" for t in rows], xlim=(0, 1.02),
               xlabel="Recall chồng lấn, khoảng Wilson 95% (xám: ít thực thể, không kết luận)",
               title="K4 · Recall theo loại (ViGuard A2)\n" + caption)
        ax.invert_yaxis()
        save(fig, "K4_recall_theo_loai")

    keys = list(summary)
    fig, ax = plt.subplots(figsize=(9, 4.6))
    left = [0.0] * len(keys)
    for field, color, name in (("che_kin", C_TEAL, "che kín"), ("lo_mot_phan", C_AMBER, "lộ một phần"),
                               ("lo_hoan_toan", C_RED, "lộ hoàn toàn")):
        vals = [summary[k][field] or 0 for k in keys]
        ax.barh(range(len(keys)), vals, left=left, color=color, label=name)
        left = [a + b for a, b in zip(left, vals)]
    ax.set(yticks=range(len(keys)), yticklabels=[labels[k] for k in keys], xlim=(0, 1), xlabel="Tỉ lệ thực thể đáp án",
           title="K5 · Mức bảo vệ theo cấu hình\n" + caption)
    ax.invert_yaxis()
    ax.legend(ncol=3, loc="lower center", bbox_to_anchor=(.5, -.28), frameon=False)
    save(fig, "K5_muc_bao_ve")

    if confusion:
        gold_axis = sorted({c["gold"] for c in confusion})
        pred_axis = sorted({c["pred"] for c in confusion})
        grid = [[0] * len(pred_axis) for _ in gold_axis]
        for c in confusion:
            grid[gold_axis.index(c["gold"])][pred_axis.index(c["pred"])] = c["count"]
        share = [[v / (sum(row) or 1) for v in row] for row in grid]
        fig, ax = plt.subplots(figsize=(1 + .7 * len(pred_axis), 1.6 + .45 * len(gold_axis)))
        ax.imshow(share, cmap=LinearSegmentedColormap.from_list("t", ["#FFFFFF", C_TEAL]), vmin=0, vmax=1, aspect="auto")
        for i, row in enumerate(grid):
            for j, v in enumerate(row):
                if v:
                    ax.text(j, i, str(v), ha="center", va="center", fontsize=8, color="#FFFFFF" if share[i][j] > .55 else C_DARK)
        ax.set(xticks=range(len(pred_axis)), yticks=range(len(gold_axis)), xlabel="Dự đoán", ylabel="Đáp án",
               title="K6 · Nhầm lẫn theo loại (số đếm; màu theo tỉ lệ hàng)\n" + caption)
        ax.set_xticklabels(pred_axis, rotation=45, ha="right")
        ax.set_yticklabels(gold_axis)
        save(fig, "K6_nham_lan")

    robust = results.get("robustness_unaccented")
    if robust:
        keys7 = [k for k in ("viguard_a1", "viguard") if k in robust and k in summary]
        fig, ax = plt.subplots(figsize=(8, 4.4))
        for j, (pool, name, color) in enumerate(((summary, "văn bản gốc", C_GREY), (robust, "không dấu", C_RED))):
            xs = [i + (j - .5) * .36 for i in range(len(keys7))]
            vals = [pool[k]["f2"] or 0 for k in keys7]
            err = [[v - pool[k]["ci95"]["f2"]["low"] for v, k in zip(vals, keys7)],
                   [pool[k]["ci95"]["f2"]["high"] - v for v, k in zip(vals, keys7)]]
            ax.bar(xs, vals, .36, yerr=err, color=color, label=name, capsize=3)
        ax.set(xticks=range(len(keys7)), xticklabels=[labels[k] for k in keys7], ylim=(0, 1), ylabel="F2 khớp chặt",
               title="K7 · Độ bền khi bỏ dấu (KTC 95%)\n" + caption)
        ax.legend()
        save(fig, "K7_do_ben_khong_dau")

    short = results.get("short_names", {})
    conf = {c["id"]: c for c in results["confirmatory"] if c.get("delta_f2") is not None}
    if short or conf:
        fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 4.2))
        ks = [k for k in ("viguard_a0", "viguard_a1", "viguard") if k in short]
        a1.bar(range(len(ks)), [short[k]["che_kin"] or 0 for k in ks], color=C_TEAL)
        a1.set(xticks=range(len(ks)), xticklabels=[f"{labels[k]}\nn={short[k]['n_short_names']}" for k in ks], ylim=(0, 1),
               ylabel="Tỉ lệ che kín", title="Tên gọi ngắn (chỉ số hẹp của W1)")
        plt.setp(a1.get_xticklabels(), fontsize=8)
        ids = [i for i in ("C6", "C7") if i in conf]
        for i, cid in enumerate(ids):
            c = conf[cid]
            a2.plot([c["ci_low"], c["ci_high"]], [i, i], color=C_TEAL, linewidth=2)
            a2.plot(c["delta_f2"], i, "o", color=C_TEAL)
        a2.axvline(0, color=C_DARK, linewidth=1)
        a2.set(yticks=range(len(ids)), yticklabels=[{"C6": "W1: A1 − A0", "C7": "W2: A2 − A1\n(không dấu)"}[i] for i in ids],
               xlabel="ΔF2, KTC 95%", title="Tác dụng của W1 và W2")
        a2.invert_yaxis()
        fig.suptitle("K8 · " + caption, fontsize=9)
        save(fig, "K8_tac_dung_w1_w2")

    loso = [c for c in results["confirmatory"] if c.get("delta_f2") is not None and c.get("leave_one_source_out")]
    if loso:
        fig, ax = plt.subplots(figsize=(9, 1.8 + .9 * len(loso)))
        for i, c in enumerate(loso):
            ax.axvline(c["delta_f2"], ymin=0, ymax=1, color="#D0D5DC", linewidth=0.8)
            for g, v in c["leave_one_source_out"].items():
                if v is not None:
                    ax.plot(v, i, "o", color=C_TEAL, alpha=.8)
                    ax.annotate("bỏ " + aliases.get(g, g), (v, i), textcoords="offset points", xytext=(0, 7), ha="center", fontsize=7)
        ax.axvline(0, color=C_DARK, linewidth=1)
        ax.set(yticks=range(len(loso)), yticklabels=[f"{c['id']} {c['name']}" for c in loso], xlabel="ΔF2 khi bỏ một nguồn",
               title="K9 · Bỏ lần lượt từng nguồn (kết quả ổn định nếu các chấm cùng một phía của 0)\n" + caption)
        ax.invert_yaxis()
        save(fig, "K9_bo_tung_nguon")

    groups = results.get("identifier_groups", {})
    cfgs = [k for k in ("regex_gliner", "viguard") if k in groups]
    if cfgs:
        names = {"truc_tiep": "Định danh trực tiếp", "gian_tiep": "Định danh gián tiếp"}
        fig, ax = plt.subplots(figsize=(8, 4.4))
        for j, k in enumerate(cfgs):
            for i, g in enumerate(("truc_tiep", "gian_tiep")):
                v = groups[k][g]
                x = i + (j - .5) * .36
                color = (C_GREY, C_TEAL)[j] if v["enough"] else "#D0D5DC"
                ax.bar(x, v["che_kin"] or 0, .36, color=color, label=labels[k] if i == 0 else None)
                if v["wilson_low"] is not None:
                    ax.plot([x, x], [v["wilson_low"], v["wilson_high"]], color=C_DARK, linewidth=1.5)
                ax.text(x, .02, f"n={v['dap_an']}", ha="center", fontsize=8, color=C_DARK)
        ax.set(xticks=range(2), xticklabels=[names["truc_tiep"], names["gian_tiep"]], ylim=(0, 1.02),
               ylabel="Tỉ lệ che kín (Wilson 95%)", title="K10 · Trực tiếp so với gián tiếp\n" + caption)
        ax.legend()
        save(fig, "K10_truc_tiep_gian_tiep")

    entity = results.get("entity_level", {})
    if entity:
        ks = list(entity)
        fig, ax = plt.subplots(figsize=(9, 4.6))
        for i, k in enumerate(ks):
            e = entity[k]
            ax.plot(e["mention_rate"], i, "s", color=C_GREY, label="từng lần nhắc" if i == 0 else None)
            ax.plot([e["wilson_low"], e["wilson_high"]], [i, i], color=C_TEAL, linewidth=2)
            ax.plot(e["rate"], i, "o", color=C_TEAL, label="thực thể qua mọi lần nhắc" if i == 0 else None)
        ax.set(yticks=range(len(ks)), yticklabels=[f"{labels[k]} (n={entity[k]['entities']})" for k in ks], xlim=(0, 1.02),
               xlabel="Tỉ lệ được che kín", title="K11 · Che theo thực thể qua mọi lần nhắc (kiểu TAB)\n" + caption)
        ax.invert_yaxis()
        ax.legend(loc="lower left")
        save(fig, "K11_thuc_the_qua_moi_lan_nhac")


# --------------------------------------------------------------------------------------- CLI

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["corpus", "gold", "lock", "predict", "analyze"])
    ap.add_argument("--settings", type=Path, required=True)
    ap.add_argument("--split", choices=["dev", "test"])
    ap.add_argument("--variant", choices=["goc", "khong_dau"], default="goc")
    ap.add_argument("--configuration")
    args = ap.parse_args(argv)
    settings = read(args.settings)
    os.environ["MPLBACKEND"] = "Agg"
    try:
        if args.step == "corpus":
            corpus(settings)
        elif args.step == "gold":
            build_gold(settings)
        elif args.step == "lock":
            lock(settings)
        elif args.step == "predict":
            predict(settings, args.split, args.variant, args.configuration)
        else:
            analyze(settings, args.split)
    except Exception as error:
        log = Path(settings["work"]) / "private_last_error.txt"
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text(traceback.format_exc(), encoding="utf-8")
        print("DỪNG:", type(error).__name__, "·", error if isinstance(error, (SmallTestSet, ValueError, FileExistsError, FileNotFoundError)) else "",
              flush=True)
        print("Chi tiết kỹ thuật ở", log, "(không gửi log dữ liệu cho agent; chỉ báo tên bước và loại lỗi).", flush=True)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
