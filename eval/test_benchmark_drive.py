import hashlib
import re
from pathlib import Path

import pytest

from benchmark_drive import FOLDER, download_folder, prepare_destination, summarize_comments, upload_results


class FakeDrive:
    """API giả trong RAM: không xác thực hoặc ghi Google Drive thật."""
    def __init__(self, writable=True):
        self.rows = {"chosen": {"id": "chosen", "name": "Thư mục người dùng", "mimeType": FOLDER,
                                "capabilities": {"canAddChildren": writable}}}

    def files(self):
        return self

    def result(self, value):
        class Request:
            def execute(self):
                return value
        return Request()

    def get(self, fileId, **kwargs):
        return self.result(self.rows[fileId])

    def list(self, q, **kwargs):
        parent = re.search("'([^']+)' in parents", q)[1]
        name = re.search("name = '([^']+)'", q)[1]
        return self.result({"files": [r for r in self.rows.values() if parent in r.get("parents", []) and r["name"] == name]})

    def create(self, body, media_body=None, **kwargs):
        row = {"id": str(len(self.rows)), "mimeType": "application/octet-stream", **body}
        if media_body:
            row["md5Checksum"] = hashlib.md5(Path(media_body).read_bytes()).hexdigest()
        self.rows[row["id"]] = row
        return self.result(row)

    def update(self, fileId, media_body, **kwargs):
        self.rows[fileId]["md5Checksum"] = hashlib.md5(Path(media_body).read_bytes()).hexdigest()
        return self.result(self.rows[fileId])


def test_drive_upload_stays_in_selected_parent_and_is_repeatable(tmp_path):
    service = FakeDrive()
    destination = prepare_destination(service, "chosen")
    assert service.rows[destination]["parents"] == ["chosen"]
    assert service.rows[destination]["name"] == "benchmark"
    run = tmp_path / "run_001"
    (run / "analysis" / "figures").mkdir(parents=True)
    (run / "analysis" / "figures" / "B1.svg").write_text("<svg/>")
    (run / "protocol.json").write_text("{}")
    first = upload_results(service, run, destination, media_factory=str)
    ids = set(service.rows)
    (run / "protocol.json").write_text('{"checked": true}')
    second = upload_results(service, run, destination, media_factory=str)
    assert first["folder_id"] == second["folder_id"]
    assert ids == set(service.rows)
    assert len(second["files"]) == 2
    assert first["files"][1]["md5"] != second["files"][1]["md5"]


def test_readonly_parent_does_not_create_anything():
    service = FakeDrive(writable=False)
    with pytest.raises(PermissionError):
        prepare_destination(service, "chosen")
    assert len(service.rows) == 1


class ReadOnlyDrive:
    """Cây Drive giả: rows[id] = {name, mimeType, parents, content}; chỉ có các lời gọi đọc."""
    def __init__(self, rows):
        self.rows = rows

    def files(self):
        return self

    def result(self, value):
        class Request:
            def execute(self):
                return value
        return Request()

    def get(self, fileId, **kwargs):
        return self.result({"id": fileId, **self.rows[fileId]})

    def comments(self):
        return Comments(self)

    def list(self, q, **kwargs):
        parent = re.search("'([^']+)' in parents", q)[1]
        out = []
        for key, row in self.rows.items():
            if parent in row.get("parents", []):
                item = {"id": key, "name": row["name"], "mimeType": row["mimeType"]}
                if "content" in row:
                    item.update(size=str(len(row["content"])), md5Checksum=row.get("md5", hashlib.md5(row["content"]).hexdigest()))
                out.append(item)
        return self.result({"files": out})


class Comments:
    def __init__(self, drive):
        self.drive = drive

    def list(self, fileId, fields, pageSize, pageToken=None, includeDeleted=False):
        assert "quotedFileContent" in fields and not includeDeleted  # API bắt buộc `fields`
        rows = self.drive.rows[fileId].get("comments", [])
        first = pageToken is None
        item = rows[:1] if first and len(rows) > 1 else (rows[1:] if pageToken else rows)
        return self.drive.result({"comments": item, **({"nextPageToken": "t2"} if first and len(rows) > 1 else {})})


def fake_fetch(service, file_id, stream):
    stream.write(service.rows[file_id]["content"])


def tree():
    return {"root": {"name": "du-lieu", "mimeType": FOLDER},
            "d1": {"name": "hop-dong-a", "mimeType": FOLDER, "parents": ["root"]},
            "f1": {"name": "a.docx", "mimeType": "application/octet-stream", "parents": ["d1"], "content": b"AAA"},
            "f2": {"name": "../thoat.docx", "mimeType": "application/octet-stream", "parents": ["d1"], "content": b"BBB"},
            "f3": {"name": "a.docx", "mimeType": "application/octet-stream", "parents": ["d1"], "content": b"CCC"},
            "g1": {"name": "Bảng tính", "mimeType": "application/vnd.google-apps.spreadsheet", "parents": ["root"]},
            "f4": {"name": "ghi-chu.txt", "mimeType": "text/plain", "parents": ["root"], "content": "nội dung".encode()}}


def test_download_folder_keeps_structure_sanitizes_names_and_skips_google_native(tmp_path):
    dest = tmp_path / "raw"
    report = download_folder(ReadOnlyDrive(tree()), "root", dest, fetch=fake_fetch)
    assert report == {"files": 4, "bytes": 3 * 3 + len("nội dung".encode()),
                      "skipped_google_native": {"application/vnd.google-apps.spreadsheet": 1},
                      "pdf": 0, "pdf_with_comments": 0, "drive_comments": 0}
    names = sorted(p.relative_to(dest).as_posix() for p in dest.rglob("*") if p.is_file())
    assert "ghi-chu.txt" in names and "hop-dong-a/a.docx" in names
    assert len([n for n in names if n.startswith("hop-dong-a/a")]) == 2  # trùng tên: thêm hậu tố, không ghi đè
    assert all(".." not in n for n in names) and not (tmp_path / "thoat.docx").exists()
    assert not list(dest.rglob("*.part"))


def test_download_folder_rejects_bad_checksum_oversize_and_non_folder(tmp_path):
    rows = tree()
    rows["f1"]["md5"] = "0" * 32
    with pytest.raises(ValueError, match="Checksum"):
        download_folder(ReadOnlyDrive(rows), "root", tmp_path / "a", fetch=fake_fetch)
    assert not list((tmp_path / "a").rglob("*.part"))
    with pytest.raises(ValueError, match="giới hạn"):
        download_folder(ReadOnlyDrive(tree()), "root", tmp_path / "b", max_files=2, fetch=fake_fetch)
    with pytest.raises(ValueError, match="phải là một thư mục"):
        download_folder(ReadOnlyDrive(tree()), "f4", tmp_path / "c", fetch=fake_fetch)


def test_download_folder_saves_drive_comments_of_pdfs_without_author_and_summarizes(tmp_path):
    rows = {"root": {"name": "du-lieu", "mimeType": FOLDER},
            "p1": {"name": "r.pdf", "mimeType": "application/pdf", "parents": ["root"], "content": b"%PDF",
                   "comments": [{"id": "1", "content": "HO_TEN", "quotedFileContent": {"value": "Nguyễn Văn An"},
                                 "anchor": '{"r":"head","a":[{"pg":0}]}', "author": {"emailAddress": "x@example.com"}},
                                {"id": "2", "content": "sdt", "quotedFileContent": {"value": "0900000123"}},
                                {"id": "3", "content": "xóa rồi", "deleted": True},
                                {"id": "4", "content": "ghi chú tự do"}]},
            "p2": {"name": "khong-co.pdf", "mimeType": "application/pdf", "parents": ["root"], "content": b"%PDF2"}}
    report = download_folder(ReadOnlyDrive(rows), "root", tmp_path / "raw", fetch=fake_fetch, with_comments=True)
    assert (report["pdf"], report["pdf_with_comments"], report["drive_comments"]) == (2, 1, 3)
    saved = (tmp_path / "raw" / "r.pdf.drive_comments.json").read_text(encoding="utf-8")
    assert "x@example.com" not in saved and "author" not in saved and not (tmp_path / "raw" / "khong-co.pdf.drive_comments.json").exists()
    summary = summarize_comments(tmp_path / "raw")
    assert summary["tong_nhan_xet"] == 3 and summary["co_doan_trich"] == 2 and summary["theo_nhan"] == {"HO_TEN": 1, "SDT": 1}
    assert summary["khong_phai_ma_nhan"] == 1 and summary["khoa_anchor"] == {"r": 1, "a": 1}
    no_comments = download_folder(ReadOnlyDrive(rows), "root", tmp_path / "raw2", fetch=fake_fetch)
    assert no_comments["pdf"] == 0 and not list((tmp_path / "raw2").glob("*.json"))
