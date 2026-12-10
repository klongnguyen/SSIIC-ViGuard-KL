"""API đa định dạng: dữ liệu giả; không nạp model/đọc tài liệu người dùng."""
import io
import json
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

fitz = pytest.importorskip("pymupdf")
from app import main
from app.auth import current_user
from app.file_documents import sessions
from app.main import app
from conftest import STAFF

client = TestClient(app)


@pytest.fixture(autouse=True)
def clear_previews():
    for key in list(sessions._items):
        sessions.remove(key)
    yield
    for key in list(sessions._items):
        sessions.remove(key)


def pdf(text="Phone 0912345678"):
    with fitz.open() as book:
        book.new_page().insert_text((40, 80), text)
        return book.tobytes()


def post(url, data=None, **fields):
    return client.post(url, files={"file": ("source.docx", data or pdf(), "application/octet-stream")}, data=fields)


def test_pdf_review_export_and_release(audit_log):
    data = pdf()
    response = post("/api/files/scan", data)
    assert response.status_code == 200
    body = response.json()
    assert body["file_type"] == "pdf" and body["can_export"]
    page = client.get(f"/api/files/preview/{body['scan_id']}/0")
    assert page.status_code == 200 and page.content.startswith(b"\x89PNG")
    assert page.headers["cache-control"] == "no-store"
    out = post("/api/files", data, scan_id=body["scan_id"], entities=json.dumps(body["entities"]), reviewed_pages="[0]")
    assert out.status_code == 200 and out.headers["content-type"] == "application/pdf"
    with fitz.open(stream=out.content, filetype="pdf") as book:
        assert not book[0].get_text()
    assert client.get(f"/api/files/preview/{body['scan_id']}/0").status_code == 410
    assert "0912345678" not in repr(audit_log.records)


def test_source_policy_owner_and_review_cannot_be_substituted(monkeypatch):
    body = post("/api/files/scan").json()
    fields = {"scan_id": body["scan_id"], "entities": json.dumps(body["entities"]), "reviewed_pages": "[0]"}
    assert post("/api/files", pdf("Other data"), **fields).status_code == 422
    assert post("/api/files", reviewed_pages="[]", scan_id=body["scan_id"]).status_code == 422
    app.dependency_overrides[current_user] = lambda: replace(STAFF, user_id=STAFF.dept_id)
    assert client.get(f"/api/files/preview/{body['scan_id']}/0").status_code == 410
    assert post("/api/files", **fields).status_code == 422
    app.dependency_overrides[current_user] = lambda: STAFF
    entry = sessions.get(body["scan_id"], STAFF.user_id)
    entry.policy_digest = "different"
    assert post("/api/files", **fields).status_code == 422


def test_delete_and_quota_are_owned():
    first = post("/api/files/scan").json()["scan_id"]
    post("/api/files/scan")
    assert post("/api/files/scan").status_code == 422
    assert client.delete(f"/api/files/preview/{first}").status_code == 204
    assert post("/api/files/scan").status_code == 200


def test_excel_is_scan_only():
    from openpyxl import Workbook
    book = Workbook()
    book.active["A1"] = "Phone 0912345678"
    out = io.BytesIO()
    book.save(out)
    body = post("/api/files/scan", out.getvalue()).json()
    assert body["file_type"] == "xlsx" and not body["can_export"]
    assert body["units"][1]["location"].endswith("!A1")
    assert post("/api/files", out.getvalue(), scan_id=body["scan_id"]).status_code == 422


@pytest.mark.parametrize("regions", ['[{"page":0,"box":[0,0,2,1]}]', '["bad"]', '{}'])
def test_invalid_regions_do_not_export(regions):
    body = post("/api/files/scan").json()
    assert post("/api/files", scan_id=body["scan_id"], entities="[]", reviewed_pages="[0]", regions=regions).status_code == 422


def test_preview_expires_and_memory_quota_rejects():
    from app.file_documents import DocumentSessions
    from viguard_engine.document import Document, DocumentRejected
    cache = DocumentSessions()
    doc = Document("xlsx", text="synthetic")
    cache.max_memory = 1
    with pytest.raises(DocumentRejected, match="Bộ nhớ"):
        cache.put(STAFF.user_id, b"source", doc, None, [])
    cache.max_memory = 1000
    key = cache.put(STAFF.user_id, b"source", doc, None, [])
    cache.get(key, STAFF.user_id).expires = 0
    with pytest.raises(DocumentRejected, match="hết hạn"):
        cache.get(key, STAFF.user_id)
    cache.remove(key)


def test_pdf_export_requires_explicit_reviewed_entities():
    body = post("/api/files/scan").json()
    assert post("/api/files", scan_id=body["scan_id"], reviewed_pages="[0]").status_code == 422


@pytest.mark.real_auth
def test_preview_requires_auth():
    assert client.get("/api/files/preview/unknown/0").status_code == 401


def signed_pdf():
    from PIL import Image, ImageDraw
    sig = io.BytesIO()
    pic = Image.new("RGB", (240, 100), "white")
    ImageDraw.Draw(pic).line([(10, 80), (60, 20), (110, 80), (160, 20), (220, 70)], fill=(0, 0, 90), width=6)
    pic.save(sig, format="PNG")
    with fitz.open() as book:
        page = book.new_page(width=595, height=842)
        page.insert_text((60, 500), "DAI DIEN BEN A", fontsize=12)
        page.insert_image(fitz.Rect(60, 520, 200, 580), stream=sig.getvalue())
        page.insert_text((60, 640), "(Ky, ghi ro ho ten)", fontsize=10)
        return book.tobytes()


def test_signature_regions_are_suggested_and_flow_into_the_export(monkeypatch):
    from PIL import Image
    from app import file_documents
    # Trang có ảnh phải qua OCR; dùng OCR giả đọc chắc chắn một dòng để trang không bị khóa
    monkeypatch.setattr(file_documents, "local_ocr", lambda png: [{"text": "Ghi chu", "score": 0.99, "box": [0.1, 0.05, 0.3, 0.07]}])
    data = signed_pdf()
    body = post("/api/files/scan", data).json()
    regions = body["suggested_regions"]
    assert regions and all(r["kind"] == "signature" and r["page"] == 0 for r in regions)
    assert any("chữ ký" in w for w in body["warnings"])
    out = post("/api/files", data, scan_id=body["scan_id"], entities="[]", regions=json.dumps(regions), reviewed_pages="[0]")
    assert out.status_code == 200
    with fitz.open(stream=out.content, filetype="pdf") as book:
        pix = book[0].get_pixmap(matrix=fitz.Matrix(2, 2))
    image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    x0, y0, x1, y1 = regions[0]["box"]
    assert image.getpixel((int((x0 + x1) / 2 * image.width), int((y0 + y1) / 2 * image.height))) == (0, 0, 0)


def test_pdf_without_signature_context_has_no_suggested_regions():
    assert post("/api/files/scan", pdf()).json()["suggested_regions"] == []
