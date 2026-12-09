"""Lưu kết quả vào đúng thư mục Drive theo ID; xác thực do người dùng ở Colab.

Không có OAuth token trong mã nguồn. Không đổi quyền chia sẻ hoặc di chuyển tệp.
"""

from __future__ import annotations

import hashlib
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
