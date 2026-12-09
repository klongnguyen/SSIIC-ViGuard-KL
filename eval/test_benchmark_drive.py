import hashlib
import re
from pathlib import Path

import pytest

from benchmark_drive import FOLDER, prepare_destination, upload_results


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
