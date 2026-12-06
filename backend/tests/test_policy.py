"""VL13: chính sách theo phòng ban (Q6 = c, Q7 = b)."""

from __future__ import annotations

import os
import uuid
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from app import policy
from app.auth import current_user
from app.main import app
from conftest import STAFF

client = TestClient(app)
DEPT = STAFF.dept_id
ADMIN = replace(STAFF, user_id=uuid.UUID(int=9), username="quantri", role="PolicyAdmin")
TEXT = "Hợp đồng thuộc mã dự án mật PRJ-ALPHA-26, liên hệ SĐT 0912345678"


class ProjectModel:
    """Mô hình giả: chỉ bắt "PRJ-ALPHA-26" khi được hỏi đúng nhãn của chính sách."""

    name = "fake"

    def __init__(self, prompt: str) -> None:
        self.prompt, self.seen = prompt, []

    def predict(self, texts, prompts, threshold):
        self.seen.append(list(prompts))
        out = []
        for t in texts:
            i = t.find("PRJ-ALPHA-26")
            out.append([{"start": i, "end": i + 12, "label": self.prompt, "score": 0.9}]
                       if i >= 0 and self.prompt in prompts else [])
        return out


@pytest.fixture
def as_admin():
    app.dependency_overrides[current_user] = lambda: ADMIN


@pytest.fixture
def model():
    app.state.model = ProjectModel("project code")
    yield app.state.model
    app.state.model = None


def add_rule(**body):
    return client.post(f"/api/policies/{DEPT}/rules", json={"label_vi": "Mã dự án mật", "label_en": "project code"} | body)


# --- Mã nhãn (Q7) ---

@pytest.mark.parametrize("label,code", [
    ("Mã dự án mật", "MA_DU_AN_MAT"),
    ("Mã dự án 2026", "MA_DU_AN_2026"),       # giữ chữ số (Q7 = b)
    ("Đơn giá — nội bộ!", "DON_GIA_NOI_BO"),
    ("2026 hợp đồng", "HOP_DONG"),             # mã phải bắt đầu bằng chữ
])
def test_make_code(label, code):
    assert policy.make_code(label) == code


@pytest.mark.parametrize("bad", ["123", "!!!"])
def test_make_code_needs_a_letter(bad):
    with pytest.raises(ValueError):
        policy.make_code(bad)


# --- Tiêu chí nghiệm thu: thêm nhãn rồi quét lại thì bắt được ngay ---

def test_new_rule_applies_on_next_scan(as_admin, model, audit_log):
    before = client.post("/api/scan", json={"text": TEXT}).json()["entities"]
    assert [e["type"] for e in before] == ["SDT"]

    r = add_rule()
    assert r.status_code == 201 and r.json()["code"] == "MA_DU_AN_MAT"

    after = client.post("/api/scan", json={"text": TEXT}).json()["entities"]
    assert [(e["type"], e["text"]) for e in after] == [("MA_DU_AN_MAT", "PRJ-ALPHA-26"), ("SDT", "0912345678")]

    anon = client.post("/api/anonymize", json={"text": TEXT}).json()
    assert "[MA_DU_AN_MAT_1]" in anon["text"] and "PRJ-ALPHA" not in anon["text"]
    back = client.post("/api/restore", json={"session_id": anon["session_id"], "text": anon["text"]}).json()
    assert back["text"] == TEXT and back["unresolved"] == []

    create = next(r for r in audit_log.records if r.action == "policy_rule_create")
    assert create.decision == r.json()["rule_id"]
    assert "dự án" not in repr(audit_log.records) and "PRJ" not in repr(audit_log.records)


def test_disabled_rule_stops_applying(as_admin, model):
    rule = add_rule().json()
    r = client.patch(f"/api/policies/{DEPT}/rules/{rule['rule_id']}", json={"is_enabled": False})
    assert r.status_code == 200 and r.json()["is_enabled"] is False
    assert [e["type"] for e in client.post("/api/scan", json={"text": TEXT}).json()["entities"]] == ["SDT"]


def test_label_vi_is_prompt_when_no_english_label(as_admin, model):
    client.post(f"/api/policies/{DEPT}/rules", json={"label_vi": "Mã dự án mật"})
    client.post("/api/scan", json={"text": TEXT})
    assert "Mã dự án mật" in model.seen[-1]


# --- Chính sách đi theo phòng ban trong vé (Q6) ---

def test_staff_gets_own_department_policy_only(as_admin, model, policies):
    add_rule()
    other = replace(STAFF, dept_id=uuid.UUID(int=200))
    app.dependency_overrides[current_user] = lambda: other
    assert [e["type"] for e in client.post("/api/scan", json={"text": TEXT}).json()["entities"]] == ["SDT"]
    app.dependency_overrides[current_user] = lambda: STAFF
    assert len(client.post("/api/scan", json={"text": TEXT}).json()["entities"]) == 2


def test_policy_id_only_for_policy_admin_of_same_department(as_admin, model, policies, audit_log):
    pid = add_rule().json()["policy_id"]
    r = client.post("/api/scan", json={"text": TEXT, "policy_id": pid})
    assert r.status_code == 200 and audit_log.records[-1].decision == "thu_chinh_sach"

    for who in (STAFF, replace(ADMIN, dept_id=uuid.UUID(int=200))):
        app.dependency_overrides[current_user] = lambda who=who: who
        for p in (pid, str(uuid.uuid4()), "khong-phai-uuid"):  # cùng một lỗi: không lộ chính sách có tồn tại
            assert client.post("/api/scan", json={"text": TEXT, "policy_id": p}).status_code == 403
            assert client.post("/api/anonymize", json={"text": TEXT, "policy_id": p}).status_code == 403


# --- Quản lý nhãn ---

@pytest.mark.parametrize("who", [STAFF, replace(ADMIN, dept_id=uuid.UUID(int=200)), replace(ADMIN, role="SysAdmin")])
def test_only_policy_admin_of_department_manages_rules(who):
    app.dependency_overrides[current_user] = lambda: who
    assert client.get(f"/api/policies/{DEPT}/rules").status_code == 403
    assert add_rule().status_code == 403


def test_rule_validation(as_admin):
    assert add_rule().status_code == 201
    assert add_rule().status_code == 409                                   # trùng mã (Q7)
    assert add_rule(label_vi="Họ tên", code="HO_TEN").status_code == 422   # trùng loại có sẵn
    assert add_rule(code="ma thuong").status_code == 422
    assert add_rule(label_vi="Khác", threshold=1.5).status_code == 422
    assert add_rule(label_vi="Mẫu", rule_type="regex", regex_pattern=r"PRJ-\d+").status_code == 422  # chờ D1
    assert add_rule(label_vi="Lương", action_mode="redact").status_code == 422                       # chờ D4
    assert [r["code"] for r in client.get(f"/api/policies/{DEPT}/rules").json()] == ["MA_DU_AN_MAT"]


def test_update_rule_of_other_department_is_not_found(as_admin, policies):
    other = policies.create_rule(uuid.UUID(int=200), ADMIN.user_id, {"code": "KHAC", "label_vi": "Khác"})
    r = client.patch(f"/api/policies/{DEPT}/rules/{other.rule_id}", json={"is_enabled": False})
    assert r.status_code == 404
    assert client.patch(f"/api/policies/{DEPT}/rules/{other.rule_id}", json={"label_vi": None}).status_code == 422


# --- PostgreSQL thật ---

@pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="Cần TEST_DATABASE_URL trỏ tới PostgreSQL thử")
def test_policy_store_on_real_postgres(monkeypatch):
    from alembic import command
    from alembic.config import Config
    from sqlalchemy.orm import Session

    from app import db
    from app.models import Department, User

    monkeypatch.setenv("DATABASE_URL", os.environ["TEST_DATABASE_URL"])
    monkeypatch.setattr(db, "_engine", None)
    monkeypatch.setattr(db, "_sessions", None)
    cfg = Config(os.path.join(os.path.dirname(__file__), "..", "alembic.ini"))
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
    try:
        with Session(db.get_engine()) as s, s.begin():
            dept = Department(dept_name="Kế toán")
            s.add(dept)
            s.flush()
            admin = User(username="qt", password_hash="x", role="PolicyAdmin", dept_id=dept.dept_id)
            s.add(admin)
            s.flush()
            store = policy.DbPolicyStore(s)
            r = store.create_rule(dept.dept_id, admin.user_id, {"code": "MA_DU_AN", "label_vi": "Mã dự án"})
            with pytest.raises(policy.DuplicateCode):
                store.create_rule(dept.dept_id, admin.user_id, {"code": "MA_DU_AN", "label_vi": "Trùng"})
            store.create_rule(dept.dept_id, admin.user_id, {"code": "DON_GIA", "label_vi": "Đơn giá"})
            assert [x.code for x in store.active_rules(dept.dept_id)] == ["DON_GIA", "MA_DU_AN"]
            assert store.policy_dept(r.policy_id) == dept.dept_id
            assert store.update_rule(dept.dept_id, r.rule_id, {"is_enabled": False}).is_enabled is False
            assert store.update_rule(uuid.uuid4(), r.rule_id, {"is_enabled": True}) is None
    finally:
        db.get_engine().dispose()
        command.downgrade(cfg, "base")
