"""Nhận gói JSON hoặc ZIP tài liệu gốc; chỉ chạy khi người dùng thực thi notebook.

Không tự tải mạng, không chạy mô hình. Kiểm thử dùng tài liệu tổng hợp.
"""

import hashlib
import importlib
import json
import shutil
import subprocess
import sys
import unicodedata
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def _checked_members(archive, max_bytes):
    members, total = {}, 0
    if len(archive.infolist()) > 2000:
        raise ValueError("ZIP có hơn 2000 mục; chưa giải nén.")
    for info in archive.infolist():
        name = PurePosixPath(info.filename.replace("\\", "/"))
        if name.is_absolute() or ".." in name.parts or any(":" in p for p in name.parts):
            raise ValueError("ZIP chứa đường dẫn không an toàn; chưa giải nén.")
        if (info.external_attr >> 16) & 0o170000 == 0o120000:
            raise ValueError("ZIP chứa liên kết tượng trưng; chưa giải nén.")
        if info.flag_bits & 1:
            raise ValueError("ZIP có mật khẩu; cần giải mã cục bộ trước.")
        total += info.file_size
        if total > max_bytes:
            raise ValueError(f"Tổng dung lượng sau giải nén vượt {max_bytes / 1_000_000:g} MB; chưa giải nén.")
        if info.is_dir():
            continue
        if name.as_posix() in members:
            raise ValueError("ZIP chứa tên tệp trùng nhau.")
        members[name.as_posix()] = info
    return members


def _module(name, package, install):
    try:
        return importlib.import_module(name)
    except ImportError as exc:
        if not install:
            raise RuntimeError(f"Thiếu thư viện {package}; bật INSTALL_READERS hoặc tự cài thư viện trong kernel.") from exc
        print("Cài thư viện đọc:", package, flush=True)
        subprocess.check_call([sys.executable, "-m", "pip", "install", package])
        return importlib.import_module(name)


def _read_source(path, install_readers, allow_legacy_doc):
    suffix = path.suffix.lower()
    warnings = []
    if suffix == ".txt":
        return path.read_text(encoding="utf-8-sig"), "utf8_text", warnings
    if suffix == ".docx":
        _module("lxml", "lxml", install_readers)
        from viguard_engine import read_docx
        text, warnings = read_docx(path.read_bytes())
        return text, "engine.read_docx", warnings
    if suffix == ".pdf":
        pypdf = _module("pypdf", "pypdf", install_readers)
        pages = [p.extract_text(extraction_mode="layout") or "" for p in pypdf.PdfReader(path).pages]
        empty = sum(not p.strip() for p in pages)
        if empty:
            warnings.append(f"{empty} trang không có lớp chữ; chưa OCR.")
        return "\n\n".join(pages), "pypdf_text_only_not_native_redaction", warnings
    if suffix == ".xlsx":
        openpyxl = _module("openpyxl", "openpyxl", install_readers)
        book = openpyxl.load_workbook(path, read_only=True, data_only=False, keep_links=False)
        output, total_cells = [], 0
        try:
            for sheet in book:
                if sheet.max_row * sheet.max_column > 2_000_000:
                    raise ValueError("Sheet có vùng sử dụng quá lớn; cần thu gọn trước khi đọc.")
                output.append("Sheet: " + sheet.title)
                for row in sheet.iter_rows():
                    values = []
                    for cell in row:
                        value = cell.value
                        if value is None:
                            values.append("")
                            continue
                        total_cells += 1
                        if total_cells > 200_000:
                            raise ValueError("Sổ tính vượt 200000 ô có dữ liệu.")
                        if isinstance(value, (int, float)) and str(cell.number_format).strip("0") == "":
                            value = str(int(value)).zfill(len(cell.number_format))
                        values.append(str(value).replace("\n", " "))
                    while values and not values[-1]:
                        values.pop()
                    if any(values):
                        output.append(" | ".join(values))
        finally:
            book.close()
        warnings.append("Đọc chữ trong ô; chưa kiểm tra che xuất XLSX hoặc chữ trong ảnh.")
        return "\n".join(output), "openpyxl_text_only_not_native_redaction", warnings
    if suffix == ".doc":
        antiword = shutil.which("antiword")
        if not antiword and allow_legacy_doc and sys.platform.startswith("linux"):
            # Người dùng xem mã và chủ động chạy ô; không dùng Docker/Word hoặc thực thi macro.
            print("Cài antiword trong kernel để đọc DOC cũ.", flush=True)
            subprocess.check_call(["apt-get", "update", "-qq"])
            subprocess.check_call(["apt-get", "install", "-y", "-qq", "antiword"])
            antiword = shutil.which("antiword")
        if not antiword:
            raise RuntimeError("Thiếu antiword cho DOC cũ; bật ALLOW_LEGACY_DOC trên Linux hoặc tự đổi DOC sang DOCX.")
        result = subprocess.run([antiword, "-m", "UTF-8.txt", str(path)], capture_output=True, timeout=90)
        if result.returncode:
            raise RuntimeError("antiword chưa đọc được DOC; cần tự chuyển thành DOCX.")
        return result.stdout.decode("utf-8"), "antiword_text_only", warnings
    raise ValueError("Định dạng chưa hỗ trợ: " + suffix)


def load_real_input_zip(packet_path, output_root, *, install_readers=False, allow_legacy_doc=False,
                        max_bytes=100_000_000):
    """Chỉ đọc archive được caller chỉ định; không tự quét thư mục tài liệu."""
    packet_path, output_root = Path(packet_path), Path(output_root)
    with zipfile.ZipFile(packet_path) as archive:
        members = _checked_members(archive, max_bytes)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        destination = output_root / stamp
        destination.mkdir(parents=True, exist_ok=False)
        manifests = [n for n in members if PurePosixPath(n).name == "packet_manifest.json"]
        if len(manifests) > 1:
            raise ValueError("Có nhiều gói JSON trong ZIP; chỉ chọn một gói đầu vào.")
        office_type = ".docx" if "word/document.xml" in members and "[Content_Types].xml" in members else (
            ".xlsx" if "xl/workbook.xml" in members and "[Content_Types].xml" in members else None)
        if office_type:
            raw_path = destination / ("drive_input" + office_type)
            shutil.copyfile(packet_path, raw_path)
            text, method, warnings = _read_source(raw_path, install_readers, allow_legacy_doc)
            text = unicodedata.normalize("NFC", text)
            if not text.strip():
                raise ValueError("Tệp Office không có chữ trích được.")
            docs = [{"id": "R001", "source": raw_path.name, "group": "drive_input", "text": text,
                     "extraction": method, "warnings": warnings}]
            report = [{"id": "R001", "source": raw_path.name, "group": "drive_input", "status": "extracted",
                       "sha256": _sha(raw_path.read_bytes()), "text_sha256": _sha(text.encode()),
                       "extraction": method, "warnings": warnings, "ground_truth": "not_provided"}]
            _write(destination / "inputs.json", docs)
            _write(destination / "input_manifest.json", report)
            mode = "single_office_document"
        elif manifests:
            manifest_name = manifests[0]
            packet = json.loads(archive.read(members[manifest_name]))
            if packet.get("contains_predictions"):
                raise ValueError("Gói đầu vào chứa dự đoán cũ.")
            hashes = packet.get("files_sha256", {})
            if not {"inputs.json", "input_manifest.json"} <= hashes.keys():
                raise ValueError("Manifest JSON thiếu hash của inputs.json/input_manifest.json.")
            prefix = str(PurePosixPath(manifest_name).parent)
            for name, expected in hashes.items():
                if name not in {"inputs.json", "input_manifest.json"}:
                    raise ValueError("Manifest chỉ được tham chiếu hai tệp JSON đầu vào.")
                member_name = name if prefix == "." else prefix + "/" + name
                if member_name not in members:
                    raise ValueError("Gói JSON thiếu tệp: " + name)
                payload = archive.read(members[member_name])
                if _sha(payload) != expected:
                    raise ValueError("Hash JSON không khớp: " + name)
                (destination / name).write_bytes(payload)
            docs = json.loads((destination / "inputs.json").read_text(encoding="utf-8"))
            report = json.loads((destination / "input_manifest.json").read_text(encoding="utf-8"))
            mode = "prepared_json"
        else:
            docs, report = [], []
            supported = {".docx", ".pdf", ".xlsx", ".doc", ".txt"}
            for name, info in sorted(members.items()):
                relative = PurePosixPath(name)
                if "__MACOSX" in relative.parts or relative.name.startswith(("~$", ".")):
                    continue
                row = {"source": name, "group": relative.with_suffix("").as_posix().casefold(),
                       "bytes": info.file_size, "ground_truth": "not_provided"}
                if relative.suffix.lower() not in supported:
                    row["status"] = "unsupported_extension"
                    report.append(row)
                    continue
                raw_path = destination / "raw" / Path(*relative.parts)
                raw_path.parent.mkdir(parents=True, exist_ok=True)
                payload = archive.read(info)
                if len(payload) != info.file_size:
                    raise ValueError("Kích thước tệp ZIP không khớp.")
                raw_path.write_bytes(payload)
                row["sha256"] = _sha(payload)
                try:
                    text, method, warnings = _read_source(raw_path, install_readers, allow_legacy_doc)
                    text = unicodedata.normalize("NFC", text)
                    if not text.strip():
                        raise ValueError("Không có chữ trích được; có thể cần OCR.")
                    ident = "R" + str(len(docs) + 1).zfill(3)
                    docs.append({"id": ident, "source": name, "group": row["group"], "text": text,
                                 "extraction": method, "warnings": warnings})
                    row.update(id=ident, status="extracted", extraction=method, warnings=warnings,
                               text_sha256=_sha(text.encode()), characters=len(text), words=len(text.split()))
                except Exception as exc:
                    # Không đưa nội dung tài liệu vào lỗi; người dùng tự xem chi tiết trong kernel.
                    row.update(status="extraction_failed", error_type=type(exc).__name__, error=str(exc))
                report.append(row)
            _write(destination / "inputs.json", docs)
            _write(destination / "input_manifest.json", report)
            mode = "raw_documents"
        _write(destination / "loader_status.json", {"format": mode, "documents_extracted": len(docs),
               "unprocessed_files": sum(r.get("status") != "extracted" for r in report),
               "source_zip_sha256": _sha(packet_path.read_bytes())})
        if not docs:
            raise ValueError("Không trích được tài liệu nào. Xem input_manifest.json tại " + str(destination))
        return destination, mode, report


def select_source_variants(docs, include_pdf_variants=False):
    if include_pdf_variants:
        return list(docs)
    priority = {".docx": 0, ".doc": 1, ".xlsx": 2, ".txt": 3, ".pdf": 4}
    chosen = {}
    for doc in docs:
        group = doc["group"]
        rank = priority.get(Path(doc["source"]).suffix.lower(), 10)
        if group not in chosen or rank < chosen[group][0]:
            chosen[group] = (rank, doc)
    # Giữ PDF không có bản Word tương ứng; chỉ bỏ biến thể trùng nhóm.
    return [pair[1] for pair in chosen.values()]
