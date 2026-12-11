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


class _FakeSecond:
    """Bộ dò OpenMed giả: coi từ "ZETA" là họ tên (xác suất cao) để không cần nạp mô hình thật."""

    name = "fake-second"
    inside_types = frozenset()

    def predict_words(self, text):
        import re
        from viguard_engine.second_detector import WordPred

        return [WordPred(m.start(), m.end(), {"B-FIRSTNAME": 0.9, "O": 0.1} if m.group() == "ZETA" else {"O": 1.0})
                for m in re.finditer(r"\S+", text)]


def test_suspects_are_empty_when_hybrid_is_off():
    assert client.post("/api/scan", json={"text": RAW}).json()["suspects"] == []


def test_old_layer2_is_gone_even_if_a_second_detector_is_assigned(monkeypatch):
    """Từ CK07f lớp 2 cũ đã gỡ khỏi backend: lai tắt thì suspects luôn rỗng, dù app.state.second có giá trị."""
    text = "Liên hệ ZETA , email an@congty.vn."
    before = client.post("/api/scan", json={"text": text}).json()
    monkeypatch.setattr(app.state, "second", _FakeSecond(), raising=False)
    after = client.post("/api/scan", json={"text": text}).json()
    assert after["entities"] == before["entities"] and after["suspects"] == []


def test_second_min_score_env_is_validated(monkeypatch):
    """Ngưỡng OpenMed trong kiến trúc lai: giá trị lạ dừng khởi động. Tác dụng của ngưỡng lên chỗ cần duyệt: test_hybrid.py."""
    from app import main
    monkeypatch.delenv("VIGUARD_SECOND_MIN_SCORE", raising=False)
    assert main.second_min_score_from_env() == 0.5
    monkeypatch.setenv("VIGUARD_SECOND_MIN_SCORE", "0.75")
    assert main.second_min_score_from_env() == 0.75
    for bad in ("abc", "0", "1.5", "-1", "nan"):
        monkeypatch.setenv("VIGUARD_SECOND_MIN_SCORE", bad)
        with pytest.raises(RuntimeError):
            main.second_min_score_from_env()
