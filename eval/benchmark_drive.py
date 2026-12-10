"""Lưu kết quả vào đúng thư mục Drive theo ID; xác thực do người dùng ở Colab.

Không có OAuth token trong mã nguồn. Không đổi quyền chia sẻ hoặc di chuyển tệp.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

FOLDER = "application/vnd.google-apps.folder"


def _quoted(value):
    return value.replace("\\", "\\\\").replace("'", "\\'")


def _find(service, parent, name):
    query = f"'{_quoted(parent)}' in parents and name = '{_quoted(name)}' and trashed = false"
    rows, token = [], None
    while True:
        result = service.files().list(q=query, fields="nextPageToken,files(id,name,mimeType)",
                                      pageToken=token, pageSize=100, supportsAllDrives=True,
                                      includeItemsFromAllDrives=True).execute()
        rows.extend(result.get("files", []))
        token = result.get("nextPageToken")
        if not token:
            break
    if len(rows) > 1:
        raise ValueError(f"Có nhiều mục trùng tên {name!r} trong cùng thư mục Drive; cần xử lý trước.")
    return rows[0] if rows else None


def ensure_folder(service, parent, name):
    existing = _find(service, parent, name)
    if existing:
        if existing["mimeType"] != FOLDER:
            raise ValueError(f"Mục {name!r} đã tồn tại nhưng không phải thư mục.")
        return existing["id"]
    return service.files().create(body={"name": name, "mimeType": FOLDER, "parents": [parent]},
                                  fields="id", supportsAllDrives=True).execute()["id"]


def prepare_destination(service, parent_id):
    parent = service.files().get(fileId=parent_id, fields="id,name,mimeType,capabilities(canAddChildren)",
                                 supportsAllDrives=True).execute()
    if parent["mimeType"] != FOLDER or not parent.get("capabilities", {}).get("canAddChildren"):
        raise PermissionError("Tài khoản Colab cần quyền thêm tệp vào thư mục Drive được chỉ định.")
    return ensure_folder(service, parent_id, "benchmark")


def upload_results(service, source_dir, benchmark_id, archive_path=None, *, media_factory=None):
    """Một thư mục cho mỗi phiên; chạy lại cập nhật cùng tệp, không nhân bản.

    Chỉ báo thành công khi Drive trả MD5 đúng với tệp local. API thất bại được
    báo ra để người dùng thử lại; tệp local vẫn còn nguyên.
    """
    if media_factory is None:
        from googleapiclient.http import MediaFileUpload
        media_factory = lambda p: MediaFileUpload(str(p), resumable=True)
    source_dir = Path(source_dir).resolve()
    if not source_dir.is_dir():
        raise FileNotFoundError(source_dir)
    run_id = ensure_folder(service, benchmark_id, source_dir.name)
    folders, uploaded = {Path("."): run_id}, []
    files = [(p, p.relative_to(source_dir)) for p in sorted(source_dir.rglob("*"))
             if p.is_file() and not p.name.endswith(".tmp")]
    if archive_path:
        archive_path = Path(archive_path).resolve()
        files.append((archive_path, Path(archive_path.name)))
    for path, relative in files:
        if path.is_symlink() or (path != archive_path and not path.resolve().is_relative_to(source_dir)):
            raise ValueError("Không tải liên kết tượng trưng hoặc tệp ngoài thư mục kết quả.")
        for directory in reversed(relative.parent.parents):
            if directory != Path(".") and directory not in folders:
                folders[directory] = ensure_folder(service, folders[directory.parent], directory.name)
        directory = relative.parent
        if directory not in folders:
            folders[directory] = ensure_folder(service, folders[directory.parent], directory.name)
        parent = folders[directory]
        existing = _find(service, parent, path.name)
        if existing and existing["mimeType"] == FOLDER:
            raise ValueError(f"Tên tệp trùng thư mục trên Drive: {relative}")
        params = {"media_body": media_factory(path), "fields": "id,md5Checksum", "supportsAllDrives": True}
        if existing:
            response = service.files().update(fileId=existing["id"], **params).execute()
        else:
            response = service.files().create(body={"name": path.name, "parents": [parent]}, **params).execute()
        digest = hashlib.md5(path.read_bytes()).hexdigest()
        if response.get("md5Checksum") != digest:
            raise IOError(f"Chưa xác nhận được checksum sau khi tải: {relative}")
        uploaded.append({"path": relative.as_posix(), "id": response["id"], "md5": digest})
        print(f"Drive: {relative} ✓", flush=True)
    return {"folder_id": run_id, "url": f"https://drive.google.com/drive/folders/{run_id}", "files": uploaded}


GOOGLE_APPS = "application/vnd.google-apps."


def _safe_name(name):
    clean = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(" .")
    return clean[:150] if clean and clean not in (".", "..") else "tep"


def _children(service, parent):
    rows, token = [], None
    query = f"'{_quoted(parent)}' in parents and trashed = false"
    while True:
        result = service.files().list(q=query, fields="nextPageToken,files(id,name,mimeType,size,md5Checksum)",
                                      pageToken=token, pageSize=200, supportsAllDrives=True,
                                      includeItemsFromAllDrives=True).execute()
        rows.extend(result.get("files", []))
        token = result.get("nextPageToken")
        if not token:
            return rows


def _fetch(service, file_id, stream):
    from googleapiclient.http import MediaIoBaseDownload

    downloader = MediaIoBaseDownload(stream, service.files().get_media(fileId=file_id, supportsAllDrives=True),
                                     chunksize=1024 * 1024)
    done = False
    while not done:
        _, done = downloader.next_chunk(num_retries=3)


COMMENT_FIELDS = "nextPageToken,comments(id,content,quotedFileContent(value),anchor,deleted,resolved)"
COMMENT_SUFFIX = ".drive_comments.json"


def list_comments(service, file_id):
    """Nhận xét (comment) gắn vào một tệp trên Drive, ví dụ khi chọn chữ trong khung xem PDF rồi "Thêm nhận xét".

    Nhận xét kiểu này nằm trong hệ thống Drive, **không** nằm trong tệp PDF tải về. Bỏ tên và email người viết.
    """
    out, token = [], None
    while True:
        page = service.comments().list(fileId=file_id, fields=COMMENT_FIELDS, pageSize=100, pageToken=token,
                                       includeDeleted=False).execute()
        for c in page.get("comments", []):
            if c.get("deleted"):
                continue
            out.append({"content": c.get("content", ""), "quoted": (c.get("quotedFileContent") or {}).get("value", ""),
                        "anchor": c.get("anchor", ""), "resolved": bool(c.get("resolved"))})
        token = page.get("nextPageToken")
        if not token:
            return out


def summarize_comments(root):
    """Tóm tắt cấu trúc các tệp nhận xét đã tải, không in nội dung: để kiểm tra trước khi tin vào bộ chuyển nhãn."""
    import json
    from collections import Counter

    files = sorted(Path(root).rglob("*" + COMMENT_SUFFIX))
    total, quoted, anchors, labels, other, keys = 0, 0, 0, Counter(), 0, Counter()
    for f in files:
        for c in json.loads(f.read_text(encoding="utf-8")):
            total += 1
            quoted += bool(c["quoted"].strip())
            anchors += bool(c["anchor"])
            code = re.sub(r"[\s\-]+", "_", c["content"].strip().upper())
            if code in LABEL_CODES:
                labels[code] += 1
            else:
                other += 1
            if c["anchor"]:
                try:
                    data = json.loads(c["anchor"])
                    keys.update(data.keys() if isinstance(data, dict) else ["(không phải đối tượng)"])
                except ValueError:
                    keys.update(["(không phải JSON)"])
    return {"pdf_co_nhan_xet": len(files), "tong_nhan_xet": total, "co_doan_trich": quoted, "co_anchor": anchors,
            "theo_nhan": dict(labels), "khong_phai_ma_nhan": other, "khoa_anchor": dict(keys)}


LABEL_CODES = ("HO_TEN", "TO_CHUC", "DIA_CHI", "EMAIL", "SDT", "CCCD", "CMND", "MST", "STK", "SO_THE",
               "HO_CHIEU", "BHXH", "BHYT", "MA_DU_AN")


def download_folder(service, folder_id, destination, *, max_files=500, max_bytes=500_000_000, max_depth=6, fetch=None,
                    with_comments=False):
    """Tải đệ quy một thư mục Drive về máy chạy notebook, giữ cấu trúc thư mục.

    Chỉ đọc. Từ chối thư mục quá nhiều tệp hoặc quá lớn; bỏ qua tệp Google Docs/Sheets (không phải tệp nhị phân);
    kiểm MD5 từng tệp khi Drive cung cấp; làm sạch tên tệp để không ghi ra ngoài thư mục đích.
    """
    fetch = fetch or _fetch
    root = Path(destination).resolve()
    root.mkdir(parents=True, exist_ok=True)
    meta = service.files().get(fileId=folder_id, fields="id,name,mimeType", supportsAllDrives=True).execute()
    if meta["mimeType"] != FOLDER:
        raise ValueError("ID Drive phải là một thư mục.")
    state = {"files": 0, "bytes": 0, "skipped": {}, "pdf": 0, "pdf_commented": 0, "comments": 0}

    def walk(parent, directory, depth):
        if depth > max_depth:
            raise ValueError("Thư mục Drive lồng quá sâu.")
        used = set()
        for row in sorted(_children(service, parent), key=lambda r: r["name"]):
            name = _safe_name(row["name"])
            if name.casefold() in used:
                name = f"{Path(name).stem}-{row['id'][:6]}{Path(name).suffix}"
            used.add(name.casefold())
            target = (directory / name).resolve()
            if not target.is_relative_to(root):
                raise ValueError("Tên tệp Drive dẫn ra ngoài thư mục đích.")
            kind = row["mimeType"]
            if kind == FOLDER:
                target.mkdir(exist_ok=True)
                walk(row["id"], target, depth + 1)
            elif kind.startswith(GOOGLE_APPS):
                state["skipped"][kind] = state["skipped"].get(kind, 0) + 1
            else:
                state["files"] += 1
                state["bytes"] += int(row.get("size", 0))
                if state["files"] > max_files or state["bytes"] > max_bytes:
                    raise ValueError("Thư mục Drive vượt giới hạn số tệp hoặc dung lượng; thu hẹp trước khi tải.")
                partial = target.with_name(target.name + ".part")
                try:
                    with partial.open("wb") as stream:
                        fetch(service, row["id"], stream)
                    if row.get("md5Checksum") and hashlib.md5(partial.read_bytes()).hexdigest() != row["md5Checksum"]:
                        raise ValueError("Checksum Drive không khớp; chưa dùng dữ liệu.")
                    partial.replace(target)
                finally:
                    partial.unlink(missing_ok=True)
                if with_comments and target.suffix.lower() == ".pdf":
                    import json
                    state["pdf"] += 1
                    found = list_comments(service, row["id"])
                    if found:
                        state["pdf_commented"] += 1
                        state["comments"] += len(found)
                        target.with_name(target.name + COMMENT_SUFFIX).write_text(
                            json.dumps(found, ensure_ascii=False), encoding="utf-8")

    walk(folder_id, root, 0)
    return {"files": state["files"], "bytes": state["bytes"], "skipped_google_native": state["skipped"],
            "pdf": state["pdf"], "pdf_with_comments": state["pdf_commented"], "drive_comments": state["comments"]}
