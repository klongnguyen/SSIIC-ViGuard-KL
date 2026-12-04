import unicodedata

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
RAW = unicodedata.normalize("NFD", "Ông Nguyễn Văn Ánh, email an@congty.vn")


def test_scan_returns_normalized_text_matching_offsets():
    body = client.post("/api/scan", json={"text": RAW}).json()
    assert body["text"] == unicodedata.normalize("NFC", RAW)
    for e in body["entities"]:
        assert body["text"][e["start"]:e["end"]] == e["text"]


def test_anonymize_with_scanned_entities_then_restore():
    scan = client.post("/api/scan", json={"text": RAW}).json()
    anon = client.post("/api/anonymize", json={"text": RAW, "entities": scan["entities"]}).json()
    assert anon["text"].endswith("email [EMAIL_1]") and "congty" not in anon["text"]
    back = client.post("/api/restore", json={"session_id": anon["session_id"], "text": anon["text"]}).json()
    assert back["text"] == scan["text"] and back["unresolved"] == []


def test_anonymize_rejects_misaligned_entities():
    bad = [{"start": 0, "end": 5, "type": "EMAIL", "text": "an@congty.vn"}]
    r = client.post("/api/anonymize", json={"text": RAW, "entities": bad})
    assert r.status_code == 422
