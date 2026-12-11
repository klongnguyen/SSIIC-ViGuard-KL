"""GĐ1: VL10 (mô hình nạp một lần, suy luận không chặn server) và VL05 (lược đồ CSDL).

Test với PostgreSQL thật chỉ chạy khi đặt TEST_DATABASE_URL, ví dụ:
    TEST_DATABASE_URL=postgresql://viguard:mat-khau@localhost:5432/viguard_test pytest
Cảnh báo: test xóa sạch và tạo lại các bảng trong CSDL đó.
"""

import asyncio
import os
import time

import httpx
import pytest
from fastapi.testclient import TestClient

from app import main
from app.main import app


class SlowModel:
    """Mô hình giả mất 1 giây cho mỗi lần suy luận, bắt "Nguyễn Văn An" là họ tên."""

    name = "slow-fake"

    def predict(self, texts, prompts, threshold):
        time.sleep(1.0)
        out = []
        for t in texts:
            i = t.find("Nguyễn Văn An")
            out.append([] if i < 0 else [{"start": i, "end": i + 13, "label": "person name", "score": 0.9}])
        return out


@pytest.fixture
def slow_model():
    app.state.model = SlowModel()
    yield app.state.model
    app.state.model = None


# --- VL10 ---

def test_health_reports_model_and_db_off_by_default(monkeypatch):
    monkeypatch.delenv("VIGUARD_GLINER_PATH", raising=False)
    with TestClient(app) as client:  # chạy lifespan: không có đường dẫn mô hình thì chỉ dùng regex
        body = client.get("/health").json()
    assert body["status"] == "ok" and body["model"] == "off"
    assert body["hybrid"] is False   # conftest đặt VIGUARD_HYBRID=0
    assert body["db"] in ("off", "ok", "error")


def test_scan_uses_loaded_model(slow_model):
    body = TestClient(app).post("/api/scan", json={"text": "Ông Nguyễn Văn An, SĐT 0912345678"}).json()
    assert [(e["type"], e["source"]) for e in body["entities"]] == [("HO_TEN", "gliner"), ("SDT", "regex")]


def test_slow_inference_does_not_block_other_requests(slow_model):
    async def run():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            scan = asyncio.create_task(client.post("/api/scan", json={"text": "Ông Nguyễn Văn An"}))
            await asyncio.sleep(0.1)
            start = time.perf_counter()
            health = await client.get("/health")
            health_time = time.perf_counter() - start
            await scan
            return health.status_code, health_time, scan.result()

    status, health_time, scan = asyncio.run(run())
    assert status == 200 and health_time < 0.5  # không phải chờ 1 giây suy luận
    assert scan.status_code == 200


def test_model_load_failure_stops_startup(monkeypatch):
    monkeypatch.setenv("VIGUARD_GLINER_PATH", "/khong/ton/tai")
    with pytest.raises(Exception):
        main._load_model()


# --- VL05 ---

def test_schema_has_the_seven_tables_of_the_erd():
    from app.models import Base

    assert set(Base.metadata.tables) == {
        "departments", "users", "policies", "policy_rules",
        "anonymization_sessions", "encrypted_mappings", "audit_logs",
    }


def test_database_url_uses_psycopg_driver(monkeypatch):
    from app.db import database_url

    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@db:5432/viguard")
    assert database_url() == "postgresql+psycopg://u:p@db:5432/viguard"


@pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="Cần TEST_DATABASE_URL trỏ tới PostgreSQL thử")
def test_migration_and_constraints_on_real_postgres(monkeypatch):
    from datetime import datetime, timedelta, timezone

    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine, inspect, select
    from sqlalchemy.exc import IntegrityError
    from sqlalchemy.orm import Session

    from app.db import database_url
    from app.models import AnonymizationSession, Department, EncryptedMapping, Policy, PolicyRule, User

    monkeypatch.setenv("DATABASE_URL", os.environ["TEST_DATABASE_URL"])
    cfg = Config(os.path.join(os.path.dirname(__file__), "..", "alembic.ini"))
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")

    engine = create_engine(database_url())
    assert {"departments", "audit_logs", "encrypted_mappings"} <= set(inspect(engine).get_table_names())

    with Session(engine) as s:
        dept = Department(dept_name="Kế toán")
        s.add(dept)
        s.flush()
        assert dept.dept_id is not None  # UUID do gen_random_uuid() sinh
        user = User(dept_id=dept.dept_id, username="an", password_hash="$argon2id$...", role="Staff")
        policy = Policy(dept_id=dept.dept_id, is_active=True)
        s.add_all([user, policy])
        s.flush()
        s.add(PolicyRule(policy_id=policy.policy_id, code="MA_DU_AN_2026", label_vi="Mã dự án 2026"))
        sess = AnonymizationSession(user_id=user.user_id, mode="reversible",
                                    expires_at=datetime.now(timezone.utc) + timedelta(hours=24))
        s.add(sess)
        s.flush()
        s.add(EncryptedMapping(session_id=sess.session_id, placeholder="[HO_TEN_1]", entity_type="HO_TEN",
                               ciphertext=b"x" * 30, nonce=b"n" * 12))
        s.commit()

        # Xóa phiên thì bảng ánh xạ của phiên bị xóa theo
        s.delete(sess)
        s.commit()
        assert s.scalars(select(EncryptedMapping)).all() == []

        for bad in (
            PolicyRule(policy_id=policy.policy_id, code="ma du an", label_vi="Sai mã"),          # mã không hợp lệ (Q7)
            PolicyRule(policy_id=policy.policy_id, code="MA_DU_AN_2026", label_vi="Trùng mã"),   # trùng mã trong chính sách
            Policy(dept_id=dept.dept_id, version=2, is_active=True),                            # hai chính sách đang bật
            User(username="x", password_hash="h", role="Admin"),                                # vai trò không có
        ):
            s.add(bad)
            with pytest.raises(IntegrityError):
                s.commit()
            s.rollback()
    command.downgrade(cfg, "base")


# --- L1 (nhật ký 06/12): lỗi 422 không được trả lại dữ liệu người dùng gửi lên ---

@pytest.mark.parametrize("path,body", [
    ("/api/scan", {"text": ["Nguyễn Văn An, CCCD 079203001234"]}),  # sai kiểu: danh sách thay vì chuỗi
    ("/api/anonymize", {"text": "x", "mode": "Nguyễn Văn An 079203001234"}),  # giá trị mode không hợp lệ
    ("/api/restore", {"session_id": 1, "text": {"bi_mat": "079203001234"}}),
])
def test_validation_errors_do_not_echo_input(path, body, restore_on):
    r = TestClient(app).post(path, json=body)
    assert r.status_code == 422
    assert "079203001234" not in r.text and "Nguyễn" not in r.text
    assert all(set(e) == {"type", "loc", "msg"} for e in r.json()["detail"])
