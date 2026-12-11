"""CK07e: kiến trúc nhận diện lai (Q17) qua API. GLiNER giả và bộ dò WordModel giả, dữ liệu giả, không nạp mô hình."""

from __future__ import annotations

import io
import json
import re

import pytest
from fastapi.testclient import TestClient

import viguard_engine
from app import main
from app.main import app
from viguard_engine.second_detector import WordPred

client = TestClient(app)


@pytest.fixture(autouse=True)
def khong_loc_nhieu(monkeypatch):
    """Các test này kiểm đường lai bằng tên giả không có họ Việt ("ZETA", "Binh An"); bộ lọc nhiễu có test riêng (test_loc_nhieu.py)."""
    monkeypatch.setenv("VIGUARD_LOC_NHIEU", "0")


# "Sao Mai": hai mô hình cùng thấy (dong_thuan); "ZETA": chỉ OpenMed thấy; "Binh An": chỉ GLiNER thấy, dưới ngưỡng nhãn
TEXT = "Gap Sao Mai ky ten. Lien he ZETA ngay. Gap Binh An nhe, email an@congty.vn."
DEAD = "an@congty.vn"


class FakeGliner:
    name = "fake-gliner"
    PHRASES = {"Sao Mai": ("organization", 0.8), "Binh An": ("person name", 0.35)}

    def predict(self, texts, prompts, threshold):
        out = []
        for t in texts:
            preds = []
            for phrase, (prompt, score) in self.PHRASES.items():
                if prompt in prompts and score >= threshold:
                    preds += [{"start": m.start(), "end": m.end(), "label": prompt, "score": score}
                              for m in re.finditer(re.escape(phrase), t)]
            out.append(preds)
        return out


class FakeOpenMed:
    name = "fake-openmed"
    inside_types = frozenset()
    TABLE = {"Sao": {"B-ORGANIZATION": 0.9}, "Mai": {"B-ORGANIZATION": 0.9}, "ZETA": {"B-FIRSTNAME": 0.9}}

    def predict_words(self, text):
        return [WordPred(m.start(), m.end(), self.TABLE.get(m.group(), {"O": 1.0})) for m in re.finditer(r"\S+", text)]


@pytest.fixture
def models(monkeypatch):
    monkeypatch.setattr(app.state, "model", FakeGliner(), raising=False)
    monkeypatch.setattr(app.state, "second", FakeOpenMed(), raising=False)
    monkeypatch.setattr(app.state, "second_min_score", 0.5, raising=False)


@pytest.fixture
def hybrid_on(models, monkeypatch):
    monkeypatch.setattr(app.state, "hybrid", True, raising=False)
    monkeypatch.setattr(app.state, "candidate_floor", 0.30, raising=False)


@pytest.fixture
def spies(monkeypatch):
    calls = {"hybrid": 0, "suspects": 0}
    real = viguard_engine.detect_hybrid

    def hybrid(*a, **k):
        calls["hybrid"] += 1
        return real(*a, **k)

    def suspects(*a, **k):
        calls["suspects"] += 1
        raise AssertionError("find_suspects không được gọi khi bật lai")

    monkeypatch.setattr(viguard_engine, "detect_hybrid", hybrid)
    monkeypatch.setattr(viguard_engine, "find_suspects", suspects)
    return calls


def check_hybrid_body(body):
    text = body["text"]
    ents = {(e["type"], text[e["start"]:e["end"]]): e for e in body["entities"]}
    assert ents[("TO_CHUC", "Sao Mai")]["flags"] == ["dong_thuan"] and ents[("TO_CHUC", "Sao Mai")]["source"] == "gliner"
    assert ents[("EMAIL", DEAD)]["flags"] == [] and ents[("EMAIL", DEAD)]["source"] == "regex"
    sus = {(s["text"], s["source"], s["reason"]) for s in body["suspects"]}
    assert sus == {("ZETA", "openmed", "sot"), ("Binh An", "gliner", "sot")}
    assert not any(s["start"] <= e["start"] < s["end"] for s in body["suspects"] for e in body["entities"])  # chưa che gì


# --- Tắt lai (đường dự phòng): chỉ detect(), không có chỗ cần duyệt ---

def test_hybrid_off_is_detect_only_without_suspects(models, monkeypatch):
    def boom(*a, **k):
        raise AssertionError("detect_hybrid không được gọi khi tắt lai")

    monkeypatch.setattr(viguard_engine, "detect_hybrid", boom)
    body = client.post("/api/scan", json={"text": TEXT}).json()
    assert [e["flags"] for e in body["entities"]] == [[] for _ in body["entities"]]
    assert all(e["source"] != "openmed" for e in body["entities"])
    assert body["suspects"] == []   # lớp 2 cũ đã gỡ: dù app.state.second có giá trị, lai tắt thì không có chỗ cần duyệt
    assert "Binh An" not in {e["text"] for e in body["entities"]}


def test_hybrid_off_without_second_has_no_suspects():
    assert client.post("/api/scan", json={"text": TEXT}).json()["suspects"] == []


# --- Bật lai ---

def test_scan_with_hybrid_returns_flags_sources_and_suspects(hybrid_on, spies, audit_log):
    body = client.post("/api/scan", json={"text": TEXT}).json()
    check_hybrid_body(body)
    assert spies == {"hybrid": 1, "suspects": 0}
    rec = audit_log.records[-1]
    assert rec.action == "scan" and "Sao Mai" not in repr(audit_log.records) and DEAD not in repr(audit_log.records)


def test_hybrid_floor_is_passed_through(hybrid_on):
    app.state.candidate_floor = 0.40   # "Binh An" (0,35) rơi khỏi ứng viên
    body = client.post("/api/scan", json={"text": TEXT}).json()
    assert {s["text"] for s in body["suspects"]} == {"ZETA"}


def test_openmed_min_score_filters_suspects_in_hybrid(hybrid_on):
    app.state.second_min_score = 0.95   # "ZETA" của OpenMed giả có xác suất 0,9
    assert {s["text"] for s in client.post("/api/scan", json={"text": TEXT}).json()["suspects"]} == {"Binh An"}
    app.state.second_min_score = 0.75
    assert {s["text"] for s in client.post("/api/scan", json={"text": TEXT}).json()["suspects"]} == {"ZETA", "Binh An"}


def test_file_scan_docx_with_hybrid(hybrid_on, spies):
    docx = pytest.importorskip("docx")
    d = docx.Document()
    d.add_paragraph(TEXT)
    buf = io.BytesIO()
    d.save(buf)
    r = client.post("/api/files/scan", files={"file": ("a.docx", buf.getvalue(), main.DOCX_MIME)})
    assert r.status_code == 200
    body = r.json()
    assert body["file_type"] == "docx"
    check_hybrid_body(body)
    assert spies == {"hybrid": 1, "suspects": 0}


def test_file_scan_pdf_with_hybrid(hybrid_on, spies):
    fitz = pytest.importorskip("pymupdf")
    with fitz.open() as book:
        book.new_page().insert_text((40, 80), TEXT)
        data = book.tobytes()
    r = client.post("/api/files/scan", files={"file": ("a.pdf", data, "application/octet-stream")})
    assert r.status_code == 200
    body = r.json()
    assert body["file_type"] == "pdf"
    check_hybrid_body(body)
    assert spies == {"hybrid": 1, "suspects": 0}
    client.delete(f"/api/files/preview/{body['scan_id']}")


def test_flagged_entities_and_openmed_source_are_accepted_back(hybrid_on):
    body = client.post("/api/scan", json={"text": TEXT}).json()
    sus = next(s for s in body["suspects"] if s["text"] == "ZETA")
    accepted = {k: sus[k] for k in ("start", "end", "type", "text", "score")} | {"source": "openmed", "flags": ["xung_dot"]}
    r = client.post("/api/anonymize", json={"text": body["text"], "mode": "redact", "entities": body["entities"] + [accepted]})
    assert r.status_code == 200
    out = r.json()
    assert "ZETA" not in out["text"] and DEAD not in out["text"] and "Sao Mai" not in out["text"]
    assert any(e["flags"] == ["xung_dot"] and e["source"] == "openmed" for e in out["entities"])


def test_flags_are_accepted_on_docx_export(hybrid_on):
    docx = pytest.importorskip("docx")
    d = docx.Document()
    d.add_paragraph(TEXT)
    buf = io.BytesIO()
    d.save(buf)
    files = {"file": ("a.docx", buf.getvalue(), main.DOCX_MIME)}
    scan = client.post("/api/files/scan", files=files).json()
    r = client.post("/api/files", files={"file": ("a.docx", buf.getvalue(), main.DOCX_MIME)},
                    data={"mode": "redact", "entities": json.dumps(scan["entities"])})
    assert r.status_code == 200
    assert DEAD.encode() not in r.content


# --- Cấu hình khởi động ---

@pytest.mark.parametrize("raw", ["0", "false", "OFF", "no", " off "])
def test_hybrid_flag_off_values(monkeypatch, raw):
    monkeypatch.setenv("VIGUARD_HYBRID", raw)
    monkeypatch.delenv("VIGUARD_SECOND_DETECTOR_PATH", raising=False)   # tắt thì không cần OpenMed
    assert main.hybrid_from_env() is False


def test_hybrid_is_on_by_default_and_needs_openmed_path(monkeypatch):
    """CK07f: không đặt VIGUARD_HYBRID (hoặc rỗng) là bật; thiếu đường dẫn OpenMed thì dừng và chỉ cách chạy dự phòng."""
    monkeypatch.delenv("VIGUARD_HYBRID", raising=False)
    monkeypatch.delenv("VIGUARD_SECOND_DETECTOR_PATH", raising=False)
    with pytest.raises(RuntimeError, match="VIGUARD_HYBRID=0") as exc:
        main.hybrid_from_env()
    assert "VIGUARD_SECOND_DETECTOR_PATH" in str(exc.value)
    monkeypatch.setenv("VIGUARD_SECOND_DETECTOR_PATH", "/models/openmed-pii-vi")
    assert main.hybrid_from_env() is True
    monkeypatch.setenv("VIGUARD_HYBRID", "")
    assert main.hybrid_from_env() is True


@pytest.mark.parametrize("raw", ["1", "true", " Yes ", "on"])
def test_hybrid_flag_on_needs_openmed_path(monkeypatch, raw):
    monkeypatch.setenv("VIGUARD_HYBRID", raw)
    monkeypatch.delenv("VIGUARD_SECOND_DETECTOR_PATH", raising=False)
    with pytest.raises(RuntimeError, match="VIGUARD_SECOND_DETECTOR_PATH"):
        main.hybrid_from_env()
    monkeypatch.setenv("VIGUARD_SECOND_DETECTOR_PATH", "  ")
    with pytest.raises(RuntimeError, match="VIGUARD_SECOND_DETECTOR_PATH"):
        main.hybrid_from_env()
    monkeypatch.setenv("VIGUARD_SECOND_DETECTOR_PATH", "/models/openmed-pii-vi")
    assert main.hybrid_from_env() is True


def test_startup_fails_by_default_without_openmed_path(monkeypatch):
    for var in ("VIGUARD_GLINER_PATH", "VIGUARD_SECOND_DETECTOR_PATH", "VIGUARD_HYBRID", "VIGUARD_CANDIDATE_FLOOR"):
        monkeypatch.delenv(var, raising=False)
    with pytest.raises(RuntimeError, match="VIGUARD_HYBRID=0"):
        with TestClient(app):
            pass


def _clear_state():
    for key in ("hybrid", "candidate_floor", "model", "second", "second_min_score"):
        app.state._state.pop(key, None)


def test_health_reports_hybrid_in_both_modes(monkeypatch):
    monkeypatch.delenv("VIGUARD_GLINER_PATH", raising=False)
    monkeypatch.setenv("VIGUARD_HYBRID", "0")
    monkeypatch.delenv("VIGUARD_SECOND_DETECTOR_PATH", raising=False)
    try:
        with TestClient(app) as c:
            assert c.get("/health").json()["hybrid"] is False
        # mặc định (không đặt VIGUARD_HYBRID): bật; OpenMed giả để không phải nạp mô hình thật
        monkeypatch.delenv("VIGUARD_HYBRID")
        monkeypatch.setenv("VIGUARD_SECOND_DETECTOR_PATH", "/khong/co/that")
        monkeypatch.setattr(main, "_load_second", lambda hybrid: FakeOpenMed() if hybrid else None)
        with TestClient(app) as c:
            body = c.get("/health").json()
            assert body["hybrid"] is True and body["status"] == "ok"
            assert isinstance(app.state.second, FakeOpenMed)
    finally:
        _clear_state()


def test_second_detector_is_not_loaded_when_hybrid_is_off(monkeypatch):
    monkeypatch.setenv("VIGUARD_SECOND_DETECTOR_PATH", "/khong/co/that")
    assert main._load_second(False) is None   # không nạp (nếu nạp thì lỗi vì đường dẫn không tồn tại)


def test_hybrid_flag_typo_stops_startup(monkeypatch):
    monkeypatch.setenv("VIGUARD_HYBRID", "ture")
    with pytest.raises(RuntimeError, match="VIGUARD_HYBRID"):
        main.hybrid_from_env()


def test_candidate_floor_parsing(monkeypatch):
    monkeypatch.delenv("VIGUARD_CANDIDATE_FLOOR", raising=False)
    assert main.candidate_floor_from_env() == 0.30
    monkeypatch.setenv("VIGUARD_CANDIDATE_FLOOR", "0.4")
    assert main.candidate_floor_from_env() == 0.4
    monkeypatch.setenv("VIGUARD_CANDIDATE_FLOOR", "1")
    assert main.candidate_floor_from_env() == 1.0
    for bad in ("abc", "0", "1.5", "-1", "nan"):
        monkeypatch.setenv("VIGUARD_CANDIDATE_FLOOR", bad)
        with pytest.raises(RuntimeError, match="VIGUARD_CANDIDATE_FLOOR"):
            main.candidate_floor_from_env()


@pytest.mark.parametrize("name,value", [("VIGUARD_HYBRID", "1"), ("VIGUARD_CANDIDATE_FLOOR", "2")])
def test_startup_fails_on_bad_hybrid_config(monkeypatch, name, value):
    """Lỗi cấu hình dừng ngay lúc khởi động (lifespan), trước khi nạp mô hình."""
    for var in ("VIGUARD_GLINER_PATH", "VIGUARD_SECOND_DETECTOR_PATH", "VIGUARD_HYBRID", "VIGUARD_CANDIDATE_FLOOR"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv(name, value)
    with pytest.raises(RuntimeError):
        with TestClient(app):
            pass


def test_partial_suspect_over_an_entity_is_passed_through(hybrid_on, monkeypatch):
    """Chỗ cần xem lại có thể chồng lên một thực thể đã che (che_mot_phan), kể cả nguồn gliner."""
    from viguard_engine import Entity, EntitySource, Suspect
    from viguard_engine.detect import HybridResult

    text = "Gap Nguyen Van An tai Ha Noi."
    ent = Entity(4, 14, "HO_TEN", text[4:14], 0.9, EntitySource.GLINER, ("xung_dot",))
    sus = Suspect(4, 18, "HO_TEN", text[4:18], 0.6, "che_mot_phan", 0.71, source="gliner")
    monkeypatch.setattr(viguard_engine, "detect_hybrid", lambda *a, **k: HybridResult([ent], [sus]))
    body = client.post("/api/scan", json={"text": text}).json()
    assert body["entities"][0]["flags"] == ["xung_dot"]
    assert [(s["reason"], s["source"], s["covered"]) for s in body["suspects"]] == [("che_mot_phan", "gliner", 0.71)]


# --- Lần sửa 1: mọi đường tự nhận diện dùng tập tự che của detect_hybrid; kiểm cờ đầu vào ---

class FakeOpenMedBinhAn(FakeOpenMed):
    """OpenMed cùng thấy "Binh An" mà GLiNER chỉ cho 0,35 (dưới ngưỡng nhãn): hai mô hình đồng thuận nên lai tự che, detect() thì không."""
    TABLE = FakeOpenMed.TABLE | {"Binh": {"B-FIRSTNAME": 0.9}, "An": {"I-FIRSTNAME": 0.9}}


def _docx_bytes():
    docx = pytest.importorskip("docx")
    d = docx.Document()
    d.add_paragraph(TEXT)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def test_anonymize_without_entities_uses_hybrid_set(hybrid_on):
    app.state.second = FakeOpenMedBinhAn()
    out = client.post("/api/anonymize", json={"text": TEXT, "mode": "redact"}).json()
    assert "Binh An" not in out["text"] and "Sao Mai" not in out["text"] and DEAD not in out["text"]
    assert "ZETA" in out["text"]                                  # chỉ OpenMed thấy: cần duyệt, chưa che
    assert any(e["text"] == "Binh An" and e["flags"] == ["dong_thuan"] for e in out["entities"])


def test_anonymize_without_entities_with_hybrid_off_is_unchanged(models):
    app.state.second = FakeOpenMedBinhAn()
    out = client.post("/api/anonymize", json={"text": TEXT, "mode": "redact"}).json()
    assert "Binh An" in out["text"]                               # detect() không bắt (0,35 < 0,50)
    assert all(e["flags"] == [] for e in out["entities"])


def test_docx_export_without_entities_uses_hybrid_set(hybrid_on):
    docx = pytest.importorskip("docx")
    app.state.second = FakeOpenMedBinhAn()
    r = client.post("/api/files", files={"file": ("a.docx", _docx_bytes(), main.DOCX_MIME)}, data={"mode": "redact"})
    assert r.status_code == 200
    masked = "\n".join(p.text for p in docx.Document(io.BytesIO(r.content)).paragraphs)
    assert "Binh An" not in masked and "Sao Mai" not in masked and DEAD not in masked and "ZETA" in masked


@pytest.mark.parametrize("flags", [["la"], ["dong_thuan", "xung_dot", "dong_thuan", "xung_dot", "xung_dot"], "xung_dot", [1]])
def test_invalid_flags_are_rejected_with_422(flags):
    ent = {"start": 4, "end": 11, "type": "TO_CHUC", "text": "Sao Mai", "flags": flags}
    r = client.post("/api/anonymize", json={"text": TEXT, "entities": [ent]})
    assert r.status_code == 422
    assert "Sao Mai" not in r.text                                # lỗi không chép lại dữ liệu đã gửi
    f = client.post("/api/files", files={"file": ("a.docx", _docx_bytes(), main.DOCX_MIME)},
                    data={"mode": "redact", "entities": json.dumps([ent])})
    assert f.status_code == 422


def test_valid_flags_up_to_four_are_accepted():
    ent = {"start": 4, "end": 11, "type": "TO_CHUC", "text": "Sao Mai", "flags": ["dong_thuan", "xung_dot", "dong_thuan", "xung_dot"]}
    assert client.post("/api/anonymize", json={"text": TEXT, "entities": [ent]}).status_code == 200
