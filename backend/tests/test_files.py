"""VL14 + VL12: quét và che tệp .docx qua API. Tệp thử sinh bằng python-docx, dữ liệu giả."""

from __future__ import annotations

import io
import json
import uuid
import zipfile
from dataclasses import replace
from urllib.parse import unquote

import pytest
from fastapi.testclient import TestClient

from app import main
from app.auth import current_user
from app.main import app
from conftest import STAFF

docx = pytest.importorskip("docx")
client = TestClient(app)
MIME = main.DOCX_MIME
PHONE, EMAIL = "0912345678", "an.nguyen@congty.vn"
ADMIN = replace(STAFF, user_id=uuid.UUID(int=9), username="quantri", role="PolicyAdmin")


def make(paragraphs=(f"Ông A, SĐT 0912", "345678, thư " + EMAIL), header=f"Hotline {PHONE}") -> bytes:
    d = docx.Document()
    d.sections[0].header.paragraphs[0].text = header
    p = d.add_paragraph()
    for part in paragraphs:
        p.add_run(part)  # mỗi phần một run: thực thể vắt qua hai run
    d.add_table(rows=1, cols=1).cell(0, 0).text = "Dự án Phượng Hoàng"
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def post(url, data: bytes | None = None, **fields):
    files = {"file": ("hop-dong-Nguyen-Van-A.docx", data if data is not None else make(), MIME)}
    return client.post(url, files=files, data=fields)


def opened(content: bytes):
    return docx.Document(io.BytesIO(content))


def raw(content: bytes) -> bytes:
    with zipfile.ZipFile(io.BytesIO(content)) as z:
        return b"".join(z.read(n) for n in z.namelist())


def test_scan_file_returns_text_and_entities(audit_log):
    r = post("/api/files/scan")
    assert r.status_code == 200
    body = r.json()
    assert [(e["type"], body["text"][e["start"]:e["end"]]) for e in body["entities"]] == \
        [("SDT", PHONE), ("EMAIL", EMAIL), ("SDT", PHONE)]  # thân bài trước, rồi đầu trang
    assert audit_log.records[-1].action == "file_scan" and PHONE not in repr(audit_log.records)


def test_anonymize_file_returns_masked_docx(audit_log):
    r = post("/api/files")
    assert r.status_code == 200 and r.headers["content-type"] == MIME
    assert r.headers["content-disposition"] == 'attachment; filename="tai-lieu-da-che.docx"'  # không lặp tên gốc
    assert r.headers["cache-control"] == "no-store" and r.headers["x-viguard-so-thuc-the"] == "3"
    assert json.loads(unquote(r.headers["x-viguard-canh-bao"])) == ["Đã bỏ ảnh thu nhỏ trang đầu."]
    d = opened(r.content)
    assert d.paragraphs[0].text == "Ông A, SĐT [SDT_1], thư [EMAIL_1]"
    assert d.sections[0].header.paragraphs[0].text == "Hotline [SDT_1]"
    assert PHONE.encode() not in raw(r.content) and b"an.nguyen" not in raw(r.content)
    rec = audit_log.records[-1]
    assert rec.action == "file_anonymize" and rec.entity_counts == {"SDT": 2, "EMAIL": 1}
    assert PHONE not in repr(audit_log.records) and "Nguyen" not in repr(audit_log.records)


def test_redact_mode():
    r = post("/api/files", mode="redact")
    assert opened(r.content).paragraphs[0].text == "Ông A, SĐT [DA_CHE], thư [DA_CHE]"
    assert post("/api/files", mode="xoa").status_code == 422


def test_reviewed_entities_keep_what_user_unchecked():
    scan = post("/api/files/scan").json()
    keep = [e for e in scan["entities"] if e["type"] != "EMAIL"]  # người dùng bỏ chọn email
    r = post("/api/files", entities=json.dumps(keep))
    assert r.status_code == 200
    assert opened(r.content).paragraphs[0].text == f"Ông A, SĐT [SDT_1], thư {EMAIL}"

    wrong = [{**keep[0], "text": "khác"}]
    assert post("/api/files", entities=json.dumps(wrong)).status_code == 422
    assert post("/api/files", entities="khong-phai-json").status_code == 422


def test_department_policy_applies_to_files(policies):
    app.dependency_overrides[current_user] = lambda: ADMIN
    client.post(f"/api/policies/{STAFF.dept_id}/draft/rules",
                json={"label_vi": "Tên dự án", "examples": ["Phượng Hoàng"]})
    client.post(f"/api/policies/{STAFF.dept_id}/draft/apply")
    app.dependency_overrides[current_user] = lambda: STAFF
    r = post("/api/files")
    assert opened(r.content).tables[0].cell(0, 0).text == "Dự án [TEN_DU_AN_1]"
    assert "Phượng".encode() not in raw(r.content)


def test_policy_id_of_other_department_is_forbidden():
    assert post("/api/files", policy_id=str(uuid.uuid4())).status_code == 403
    assert post("/api/files/scan", policy_id=str(uuid.uuid4())).status_code == 403


@pytest.mark.parametrize("url", ["/api/files", "/api/files/scan"])
def test_bad_uploads(url, monkeypatch):
    assert post(url, b"day khong phai docx").status_code == 415
    zipped = io.BytesIO()
    with zipfile.ZipFile(zipped, "w") as z:
        z.writestr("a.txt", "x")
    assert post(url, zipped.getvalue()).status_code == 422          # zip nhưng không phải tài liệu Word
    assert client.post(url, data={"mode": "redact"}).status_code in (411, 422)
    monkeypatch.setattr(main, "MAX_UPLOAD_BYTES", 1000)
    assert post(url).status_code == 413


def test_embedded_object_is_refused():
    buf = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(make())) as src, zipfile.ZipFile(buf, "w") as dst:
        for n in src.namelist():
            dst.writestr(n, src.read(n))
        dst.writestr("word/embeddings/oleObject1.bin", b"ole")
    r = post("/api/files", buf.getvalue())
    assert r.status_code == 422 and "nhúng" in r.json()["detail"]


@pytest.mark.real_auth
@pytest.mark.parametrize("url", ["/api/files", "/api/files/scan"])
def test_files_need_login(url):
    assert post(url).status_code == 401
