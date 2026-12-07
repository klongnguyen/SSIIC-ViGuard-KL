import unicodedata

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
RAW = unicodedata.normalize("NFD", "Ông Nguyễn Văn Ánh, email an@congty.vn")


def test_scan_returns_normalized_text_matching_offsets():
    body = client.post("/api/scan", json={"text": RAW}).json()
    assert body["text"] == unicodedata.normalize("NFC", RAW)
    for e in body["entities"]:
        assert body["text"][e["start"]:e["end"]] == e["text"]


def test_restore_off_by_default_keeps_no_original_values():
    """H2 = a: mặc định không có /api/restore, che xong không còn giá trị gốc nào nằm lại trong backend."""
    from app import main
    anon = client.post("/api/anonymize", json={"text": RAW}).json()
    assert "[EMAIL_1]" in anon["text"] and "congty" not in anon["text"]  # H1 = a: mã theo loại có đánh số
    assert anon["session_id"] is None and anon["expires_at"] is None
    assert main._SESSIONS == {}
    assert client.post("/api/restore", json={"session_id": "x", "text": "x"}).status_code == 404
    assert "/api/restore" not in client.get("/openapi.json").json()["paths"]


@pytest.mark.parametrize("raw,expected", [("", False), ("false", False), ("0", False), ("OFF", False),
                                          ("true", True), ("1", True), (" Yes ", True)])
def test_restore_flag_parsing(monkeypatch, raw, expected):
    from app import main
    monkeypatch.setenv("VIGUARD_ENABLE_RESTORE", raw)
    assert main.restore_enabled_from_env() is expected


def test_restore_flag_typo_stops_startup(monkeypatch):
    from app import main
    monkeypatch.setenv("VIGUARD_ENABLE_RESTORE", "ture")
    with pytest.raises(RuntimeError):
        main.restore_enabled_from_env()


def test_anonymize_with_scanned_entities_then_restore(restore_on):
    scan = client.post("/api/scan", json={"text": RAW}).json()
    anon = client.post("/api/anonymize", json={"text": RAW, "entities": scan["entities"]}).json()
    assert anon["text"].endswith("email [EMAIL_1]") and "congty" not in anon["text"]
    back = client.post("/api/restore", json={"session_id": anon["session_id"], "text": anon["text"]}).json()
    assert back["text"] == scan["text"] and back["unresolved"] == []


def test_anonymize_rejects_misaligned_entities():
    bad = [{"start": 0, "end": 5, "type": "EMAIL", "text": "an@congty.vn"}]
    r = client.post("/api/anonymize", json={"text": RAW, "entities": bad})
    assert r.status_code == 422
