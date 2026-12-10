"""Chuyển comment Word thành tệp nhãn `.labels.json` cho bộ chấm.

Người gán nhãn bôi đen đúng phần giá trị trong bản sao tệp .docx, thêm comment chỉ chứa mã nhãn
(ví dụ `HO_TEN`). Script đọc vùng bôi đen của từng comment, đổi thành vị trí ký tự trên chữ trích bằng
đúng bộ trích của ViGuard (`viguard_engine.read_docx`, cùng bộ trích mà notebook dùng), rồi ghi
`{id}.labels.json` theo định dạng mà `reviewed_gold` trong `notebook_worker.py` đọc.

Chữ dùng để tính vị trí là chữ của tệp **sau khi bỏ các comment nhãn**, nên trùng chữ của tệp gốc chưa gán
nhãn mà notebook đã trích (comment cũng là chữ nên nếu không bỏ thì vị trí và hash sẽ lệch).

Dùng:
    python eval/comment_sang_nhan.py thu_muc_docx --ra gold --manifest input_manifest.json
    python eval/comment_sang_nhan.py TL-007.docx --ra gold            # thử một tệp, chưa có manifest

Script chỉ đọc tệp được chỉ định, không in nội dung tài liệu (giá trị được che bớt trong cảnh báo),
không chạy mô hình, không dùng mạng.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))

from viguard_engine import docx_mask  # noqa: E402
from viguard_engine.docx_mask import DocxRejected, W, _Doc, _local, _Package, _Seg  # noqa: E402

CODES = ("HO_TEN", "TO_CHUC", "DIA_CHI", "EMAIL", "SDT", "CCCD", "CMND", "MST", "STK", "SO_THE",
         "HO_CHIEU", "BHXH", "BHYT", "MA_DU_AN")
_CRS, _CRE = f"{{{W}}}commentRangeStart", f"{{{W}}}commentRangeEnd"
_ID = f"{{{W}}}id"
_END_PUNCT = ",;:."
_MIN_REPEAT = 2


@dataclass
class Converted:
    text: str = ""
    text_sha256: str = ""
    entities: list[dict] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    n_label_comments: int = 0


def _mask(value: str) -> str:
    """Che bớt giá trị khi in ra màn hình: chỉ đủ để người gán nhận ra."""
    return value[:3] + "…(" + str(len(value)) + " ký tự)" if len(value) > 3 else "…(" + str(len(value)) + " ký tự)"


def _canon(value: str) -> str:
    return re.sub(r"[\s\-]+", "_", value.strip().upper())


def _comment_text(comment) -> str:
    return "".join(t.text or "" for t in comment.iter(f"{{{W}}}t")).strip()


def _is_tag(value: str) -> bool:
    """Nhãn ghi chú kiểu mã (ví dụ NGAY_SINH): ngắn, viết hoa hoàn toàn, có chữ cái."""
    v = value.strip()
    return 0 < len(v) <= 30 and v == v.upper() and any(c.isalpha() for c in v) and bool(re.fullmatch(r"[\w \-]+", v))


def strip_custom_xml(data: bytes) -> tuple[bytes, int]:
    """Bỏ các phần `customXML/*` (siêu dữ liệu không hiển thị, ví dụ dữ liệu khứ hồi của Google Docs hoặc danh mục tài liệu
    tham khảo) cùng quan hệ và khai báo kiểu của chúng, để bộ trích của ViGuard (từ chối phần chưa biết cách che) đọc được
    chữ của tài liệu. **Chỉ dùng cho đo đạc**: sản phẩm vẫn từ chối loại tệp này. Trả (gói mới, số phần đã bỏ)."""
    import io
    import zipfile

    from lxml import etree

    try:
        zin = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        return data, 0
    drop = {i.filename for i in zin.infolist() if i.filename.lower().startswith("customxml/")}
    if not drop:
        return data, 0
    if sum(i.file_size for i in zin.infolist()) > 300_000_000:
        return data, 0  # để bộ trích của engine từ chối gói quá lớn theo quy tắc của nó
    parser = etree.XMLParser(resolve_entities=False, no_network=True)
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zout:
        for info in zin.infolist():
            if info.filename in drop:
                continue
            content = zin.read(info.filename)
            if info.filename == "[Content_Types].xml":
                root = etree.fromstring(content, parser)
                for el in list(root):
                    if (el.get("PartName") or "").lower().startswith("/customxml/"):
                        root.remove(el)
                content = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
            elif info.filename.endswith(".rels"):
                root = etree.fromstring(content, parser)
                for el in list(root):
                    target = (el.get("Target") or "").lower().replace("\\", "/")
                    if (el.get("Type") or "").lower().endswith("/customxml") or "customxml/" in target:
                        root.remove(el)
                content = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
            zout.writestr(info.filename, content)
    return out.getvalue(), len([n for n in drop if "_rels" not in n and not n.lower().endswith(".rels")])


def strip_annotation_comments(data: bytes) -> tuple[bytes, int]:
    """Bỏ các comment nhãn (mã hợp lệ hoặc nhãn viết hoa kiểu mã) khỏi gói, để chữ trích ra không phụ thuộc
    việc tệp đã được gán nhãn hay chưa. Comment văn xuôi của tài liệu được giữ nguyên."""
    pkg = _Package(data)
    removed = 0
    if "word/comments.xml" in pkg.raw:
        root = pkg.tree("word/comments.xml")
        for comment in list(root):
            if _local(comment.tag) == "comment":
                value = _comment_text(comment)
                if _canon(value) in CODES or _is_tag(value):
                    root.remove(comment)
                    removed += 1
    return (pkg.save() if removed else data), removed


def convert_docx(data: bytes, other_comments: str = "ignore", drop_custom_xml: bool = False) -> Converted:
    """Đọc một tệp .docx đã gán nhãn bằng comment. Không ném lỗi nội dung: lỗi nằm trong `errors`.

    other_comments: cách xử lý comment không phải mã nhãn của 14 loại (nhãn dư, ghi chú rà soát):
      "ignore" (mặc định): bỏ qua và bỏ khỏi chữ trích; "error": coi là lỗi; "keep": coi là comment có sẵn của
      tài liệu, giữ trong chữ trích.
    """
    if other_comments not in ("ignore", "error", "keep"):
        raise ValueError("other_comments phải là ignore, error hoặc keep.")
    out = Converted()
    if drop_custom_xml:
        data, _ = strip_custom_xml(data)
    try:
        pkg = _Package(data)
        labels: dict[str, str] = {}
        ignored: list[str] = []
        if "word/comments.xml" in pkg.raw:
            root = pkg.tree("word/comments.xml")
            for comment in list(root):
                if _local(comment.tag) != "comment":
                    continue
                cid, value = comment.get(_ID), _comment_text(comment)
                if _canon(value) in CODES:
                    labels[cid] = _canon(value)
                    root.remove(comment)
                elif other_comments == "error":
                    out.errors.append(f"Comment #{cid} không phải mã nhãn hợp lệ: «{value[:30]}».")
                elif other_comments == "ignore":
                    ignored.append(value.strip() if _is_tag(value) else "(comment tự do)")
                    root.remove(comment)
        out.n_label_comments = len(labels)
        if ignored:
            kinds = ", ".join(f"{k} ×{n}" for k, n in sorted(Counter(ignored).items()))
            out.warnings.append(f"Đã bỏ qua {len(ignored)} comment không thuộc 14 mã nhãn: {kinds}. "
                                "Nếu đó là comment có sẵn của tài liệu gốc, chạy lại với --giu-comment-khac.")
        doc = _Doc(pkg.save())
    except DocxRejected as exc:
        out.errors.append("Tệp không đọc được bằng bộ trích của ViGuard: " + str(exc))
        return out

    original = {id(p): p.text for unit in doc.units for p in unit if isinstance(p, _Seg)}
    text = doc.build_text()
    if unicodedata.normalize("NFC", text) != text:
        out.errors.append("Chữ trích ra không ở dạng NFC; vị trí sẽ lệch so với notebook. Báo cho người phụ trách script.")
        return out
    out.text, out.text_sha256 = text, hashlib.sha256(text.encode()).hexdigest()

    unit_of = {id(p): i for i, unit in enumerate(doc.units) for p in unit if isinstance(p, _Seg)}
    merged = {id(s) for s in doc.segs if s.text != unicodedata.normalize("NFC", original.get(id(s), s.text))}
    seg_of = {s.el: s for s in doc.segs if s.attr is None}

    ranges: dict[str, list[_Seg]] = {}
    started: set[str] = set()
    for name in doc.pkg.order:
        if not docx_mask._TEXT_PARTS.fullmatch(name):
            continue
        open_: dict[str, list[_Seg]] = {}
        for el in doc.pkg.tree(name).iter():
            if not isinstance(el.tag, str):
                continue
            if el.tag == _CRS and el.get(_ID) in labels:
                open_[el.get(_ID)] = []
                started.add(el.get(_ID))
            elif el.tag == _CRE and el.get(_ID) in open_:
                ranges[el.get(_ID)] = open_.pop(el.get(_ID))
            elif el.tag in docx_mask._TEXT and el in seg_of:  # bỏ qua mã trường (instrText)
                for members in open_.values():
                    members.append(seg_of[el])

    for cid in sorted(labels, key=lambda v: (len(v), v)):
        if cid not in ranges:
            reason = "không có điểm cuối" if cid in started else "không tìm thấy vùng bôi đen"
            out.errors.append(f"Comment #{cid} ({labels[cid]}): {reason}. Thường do comment nằm trên chữ thuộc "
                              "thay đổi được theo dõi đã xóa, hoặc tệp bị sửa bằng công cụ khác.")
            continue
        segs = ranges[cid]
        if not segs:
            out.errors.append(f"Comment #{cid} ({labels[cid]}): chưa bôi đen chữ nào (comment đặt tại một điểm).")
            continue
        if len({unit_of[id(s)] for s in segs}) > 1:
            out.errors.append(f"Comment #{cid} ({labels[cid]}): vùng bôi đen vắt qua nhiều đoạn hoặc ô bảng. "
                              "Mỗi thực thể phải nằm trong một đoạn; tách thành các comment riêng.")
            continue
        if any(id(s) in merged for s in segs):
            out.errors.append(f"Comment #{cid} ({labels[cid]}): chữ có dấu bị tách giữa các run nên không xác định "
                              "được vị trí. Gõ lại cụm chữ này trong tệp gốc cho liền mạch.")
            continue
        start, end = min(s.start for s in segs), max(s.start + len(s.text) for s in segs)
        span = text[start:end]
        start, end = start + len(span) - len(span.lstrip()), end - (len(span) - len(span.rstrip()))
        if start >= end:
            out.errors.append(f"Comment #{cid} ({labels[cid]}): vùng bôi đen chỉ có khoảng trắng.")
            continue
        value = text[start:end]
        if value[-1] in _END_PUNCT or value[0] in _END_PUNCT:
            out.warnings.append(f"Comment #{cid} ({labels[cid]}): giá trị {_mask(value)} bắt đầu hoặc kết thúc bằng "
                                "dấu câu; hướng dẫn gán nhãn chỉ lấy phần giá trị. Kiểm tra lại vùng bôi đen.")
        out.entities.append({"start": start, "end": end, "type": labels[cid], "text": value})

    _finish(out)
    return out


def _finish(out: Converted) -> None:
    """Sắp xếp, loại trùng, kiểm tra chồng lấn và cảnh báo giá trị lặp chưa gán."""
    seen, unique = set(), []
    for e in sorted(out.entities, key=lambda e: (e["start"], e["end"], e["type"])):
        key = (e["start"], e["end"], e["type"])
        if key in seen:
            out.warnings.append(f"Hai comment cùng mã {e['type']} trên cùng một vùng ({_mask(e['text'])}); chỉ giữ một.")
            continue
        seen.add(key)
        unique.append(e)
    for a, b in zip(unique, unique[1:]):
        if b["start"] < a["end"]:
            out.errors.append(f"Hai vùng nhãn chồng nhau: {a['type']} {_mask(a['text'])} và {b['type']} {_mask(b['text'])}.")
    out.entities = unique

    spans = [(e["start"], e["end"]) for e in unique]
    for (kind, value) in sorted({(e["type"], e["text"]) for e in unique if len(e["text"]) >= _MIN_REPEAT}):
        missing = sum(1 for m in re.finditer(r"(?<!\w)" + re.escape(value) + r"(?!\w)", out.text)
                      if not any(m.start() < b and m.end() > a for a, b in spans))
        if missing:
            out.warnings.append(f"Giá trị {_mask(value)} ({kind}) còn {missing} chỗ chưa gán nhãn. "
                                "Hướng dẫn yêu cầu gán ở mọi lần xuất hiện; kiểm tra rồi gán thêm hoặc bỏ qua nếu chủ ý.")


def label_file(doc_id: str, converted: Converted, reviewed: bool) -> dict:
    return {"id": doc_id, "text_sha256": converted.text_sha256, "reviewed": reviewed,
            "entities": [{k: e[k] for k in ("start", "end", "type", "text")} for e in converted.entities]}


def _manifest_ids(path: Path) -> dict[str, list[str]]:
    rows = json.loads(path.read_text(encoding="utf-8"))
    by_hash: dict[str, list[str]] = {}
    for row in rows:
        if row.get("id") and row.get("text_sha256"):
            by_hash.setdefault(row["text_sha256"], []).append(row["id"])
    return by_hash


def _collect(paths: list[str]) -> list[Path]:
    files: list[Path] = []
    for raw in paths:
        p = Path(raw)
        found = sorted([*p.rglob("*.docx"), *p.rglob("*.pdf")]) if p.is_dir() else [p]
        files += [f for f in found if not f.name.startswith("~$")]
    return files


def run(inputs: list[str], out_dir: Path, manifest: Path | None = None, reviewed: bool = False,
        negatives: list[str] | None = None, other_comments: str = "ignore", log=print, drop_custom_xml: bool = False) -> int:
    """Trả 0 nếu mọi tệp chuyển được, 1 nếu có tệp lỗi (các tệp tốt vẫn được ghi)."""
    negatives = {n.casefold() for n in (negatives or [])}
    by_hash = _manifest_ids(manifest) if manifest else None
    files = _collect(inputs)
    if not files:
        log("Không tìm thấy tệp .docx hoặc .pdf nào.")
        return 1
    out_dir.mkdir(parents=True, exist_ok=True)
    bad, summary = 0, []
    for path in files:
        if path.suffix.lower() == ".pdf":
            from pdf_sang_nhan import convert_pdf  # PDF: vùng bôi vàng kèm comment mã nhãn
            sidecar = path.with_name(path.name + ".drive_comments.json")  # nhận xét Google Drive tải bằng API
            drive_comments = json.loads(sidecar.read_text(encoding="utf-8")) if sidecar.exists() else None
            c = convert_pdf(path.read_bytes(), other_comments, drive_comments)
            if by_hash is not None and not c.errors and c.text_sha256 not in by_hash:
                log(f"[BỎ QUA] {path.name}: bản PDF không nằm trong phiên (thường là bản xuất của một tệp Word cùng tên).")
                continue
        else:
            c = convert_docx(path.read_bytes(), other_comments, drop_custom_xml)
        is_negative = path.name.casefold() in negatives
        problems = list(c.errors)
        if is_negative and c.n_label_comments:
            problems.append("Tệp được khai là không có thực thể (--am-tinh) nhưng có comment nhãn.")
        if not c.n_label_comments and not is_negative and not problems:
            c.warnings.append("Không có comment nhãn nào; chưa ghi tệp nhãn. Nếu tài liệu thật sự không có thực "
                              "thể cần che, thêm tên tệp vào --am-tinh.")
            log(f"[BỎ QUA] {path.name}\n    - " + "\n    - ".join(c.warnings))
            bad += 1
            continue
        doc_id = path.stem
        if by_hash is not None and not problems:
            ids = by_hash.get(c.text_sha256, [])
            if len(ids) != 1:
                problems.append("Chữ của tệp " + ("không khớp tài liệu nào trong manifest" if not ids
                                else "khớp nhiều tài liệu trong manifest") + ". Chữ có thể đã bị sửa so với tệp "
                                "gốc notebook đã trích, hoặc tài liệu này không nằm trong phiên.")
            else:
                doc_id = ids[0]
        if problems:
            bad += 1
            log(f"[LỖI] {path.name}\n    - " + "\n    - ".join(problems + c.warnings))
            continue
        (out_dir / f"{doc_id}.labels.json").write_text(
            json.dumps(label_file(doc_id, c, reviewed), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        counts = Counter(e["type"] for e in c.entities)
        summary.append({"file": path.name, "id": doc_id, "entities": len(c.entities), "by_type": dict(counts),
                        "warnings": len(c.warnings), "reviewed": reviewed})
        log(f"[OK] {path.name} -> {doc_id}.labels.json: {len(c.entities)} thực thể"
            + (" (" + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())) + ")" if counts else " (âm tính)"))
        for w in c.warnings:
            log("    - cảnh báo: " + w)
    (out_dir / "tom_tat.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    total = Counter()
    for row in summary:
        total.update(row["by_type"])
    log(f"Đã ghi {len(summary)} tệp nhãn, {bad} tệp lỗi hoặc bị bỏ qua. Tổng thực thể theo loại: "
        + (", ".join(f"{k} {v}" for k, v in sorted(total.items())) or "không có"))
    if not reviewed and summary:
        log("Các tệp nhãn đang để reviewed=false. Chỉ chạy lại với --da-duyet sau khi đã rà soát xong.")
    return 1 if bad else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("vao", nargs="+", help="Tệp .docx/.pdf hoặc thư mục chứa các tệp đã gán nhãn")
    parser.add_argument("--ra", required=True, type=Path, help="Thư mục ghi tệp .labels.json")
    parser.add_argument("--manifest", type=Path, help="input_manifest.json của phiên notebook: ghép tệp với ID R001... theo hash chữ")
    parser.add_argument("--da-duyet", action="store_true", help="Ghi reviewed=true (chỉ dùng sau khi rà soát xong)")
    parser.add_argument("--am-tinh", nargs="*", default=[], metavar="TEN_TEP", help="Tên tệp đã duyệt là không có thực thể")
    other = parser.add_mutually_exclusive_group()
    other.add_argument("--giu-comment-khac", action="store_true",
                       help="Coi comment không phải mã nhãn là comment có sẵn của tài liệu gốc (giữ trong chữ trích)")
    other.add_argument("--nghiem-ngat", action="store_true", help="Báo lỗi với mọi comment không phải mã nhãn thay vì bỏ qua")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    mode = "keep" if args.giu_comment_khac else ("error" if args.nghiem_ngat else "ignore")
    return run(args.vao, args.ra, args.manifest, args.da_duyet, args.am_tinh, mode)


if __name__ == "__main__":
    raise SystemExit(main())
