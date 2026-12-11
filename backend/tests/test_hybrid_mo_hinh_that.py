"""CK07f: kiến trúc lai với mô hình thật (GLiNER + OpenMed), qua app khởi động thật (lifespan). Chậm (nạp ~1,5 GB).

Chỉ chạy khi đặt VIGUARD_GLINER_PATH và VIGUARD_SECOND_DETECTOR_PATH (thư mục mô hình), ví dụ:
  HF_HUB_OFFLINE=1 HF_HUB_CACHE=<mo-hinh>/hf-cache VIGUARD_GLINER_PATH=<mo-hinh>/gliner_multi-v2.1 \
  VIGUARD_SECOND_DETECTOR_PATH=<mo-hinh>/openmed-pii-vi pytest tests/test_hybrid_mo_hinh_that.py
Không đặt VIGUARD_HYBRID: kiểm chính mặc định. Chỉ dùng câu giả; lưu trữ tài khoản/nhật ký/chính sách trong RAM như mọi test backend.
"""

from __future__ import annotations

import io

import pytest
from fastapi.testclient import TestClient

from app import main
from app.main import app
from conftest import REAL_MODEL_ENV

GLINER, OPENMED = REAL_MODEL_ENV["VIGUARD_GLINER_PATH"], REAL_MODEL_ENV["VIGUARD_SECOND_DETECTOR_PATH"]
pytestmark = pytest.mark.skipif(not (GLINER and OPENMED), reason="Cần VIGUARD_GLINER_PATH và VIGUARD_SECOND_DETECTOR_PATH")

SENTENCES = [
    "Ông Nguyễn Văn An, số điện thoại 0912345678, email an.nguyen@congty.vn, làm việc tại Công ty TNHH Sao Mai.",
    "Bà Trần Thị Mai ở số 12 đường Lê Lợi, phường Bến Nghé, Quận 1, Thành phố Hồ Chí Minh.",
    "Hợp đồng ký ngày 01/02/2026 giữa hai bên; liên hệ ZETA phòng kế hoạch.",
]
FLAGS = {"dong_thuan", "xung_dot"}


@pytest.fixture(scope="module")
def live():
    mp = pytest.MonkeyPatch()
    mp.setenv("VIGUARD_GLINER_PATH", GLINER)
    mp.setenv("VIGUARD_SECOND_DETECTOR_PATH", OPENMED)
    mp.delenv("VIGUARD_HYBRID", raising=False)          # dùng mặc định: bật
    mp.delenv("VIGUARD_CANDIDATE_FLOOR", raising=False)
    mp.delenv("VIGUARD_SECOND_MIN_SCORE", raising=False)
    try:
        with TestClient(app) as client:
            yield client
    finally:
        for key in ("hybrid", "candidate_floor", "model", "second", "second_min_score"):
            app.state._state.pop(key, None)
        mp.undo()


def test_health_reports_hybrid_and_both_models(live):
    body = live.get("/health").json()
    assert body["status"] == "ok" and body["hybrid"] is True and body["model"] != "off"
    assert app.state.second is not None and app.state.candidate_floor == 0.30


@pytest.mark.parametrize("text", SENTENCES)
def test_scan_returns_valid_flags_and_suspect_sources(live, text):
    body = live.post("/api/scan", json={"text": text}).json()
    assert body["entities"], "câu giả có SĐT/email nên phải có thực thể"
    for e in body["entities"]:
        assert body["text"][e["start"]:e["end"]] == e["text"]
        assert set(e["flags"]) <= FLAGS and e["source"] in {"regex", "gliner", "ner", "dictionary", "user", "openmed"}
    for s in body["suspects"]:
        assert s["source"] in {"gliner", "openmed"} and s["reason"] in {"sot", "che_mot_phan"} and 0 <= s["covered"] < 1
    # chỗ đã che không bị lộ ở bản che tự động
    anon = live.post("/api/anonymize", json={"text": text, "mode": "redact"}).json()
    assert "0912345678" not in anon["text"] and "an.nguyen@congty.vn" not in anon["text"]


def test_docx_scan_and_export_return_200(live):
    docx = pytest.importorskip("docx")
    d = docx.Document()
    d.add_paragraph(SENTENCES[0])
    buf = io.BytesIO()
    d.save(buf)
    files = {"file": ("a.docx", buf.getvalue(), main.DOCX_MIME)}
    scan = live.post("/api/files/scan", files=files)
    assert scan.status_code == 200 and scan.json()["file_type"] == "docx" and scan.json()["entities"]
    out = live.post("/api/files", files={"file": ("a.docx", buf.getvalue(), main.DOCX_MIME)}, data={"mode": "redact"})
    assert out.status_code == 200 and b"0912345678" not in out.content
