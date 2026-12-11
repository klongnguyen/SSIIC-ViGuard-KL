"""Cấu hình chung cho test backend.

Mặc định mỗi test chạy như đã đăng nhập (tài khoản Staff giả) với nơi lưu tài khoản và nhật ký trong RAM,
để test chức năng không cần PostgreSQL hay KEK. Test nào cần kiểm tra đăng nhập thật thì đánh dấu
@pytest.mark.real_auth: khi đó current_user không bị thay.
"""

from __future__ import annotations

import os
import secrets
import uuid
from dataclasses import replace

import pytest

# Test chạy với cấu hình mặc định (khôi phục tắt, H2) dù máy đang đặt biến này; test nào cần thì dùng restore_on
os.environ.pop("VIGUARD_ENABLE_RESTORE", None)
# Từ CK07f kiến trúc lai bật mặc định (cần OpenMed). Test chung chạy với lai tắt tường minh; test_hybrid.py tự bật
# Đường dẫn OpenMed/GLiNER thật (nếu máy có đặt) giữ lại cho test_hybrid_mo_hinh_that.py
REAL_MODEL_ENV = {k: os.environ.get(k) for k in ("VIGUARD_GLINER_PATH", "VIGUARD_SECOND_DETECTOR_PATH")}
os.environ["VIGUARD_HYBRID"] = "0"
os.environ.pop("VIGUARD_SECOND_DETECTOR_PATH", None)

from app import auth, main
from app.audit import AuditRecord, get_audit_sink
from app.auth import CurrentUser, UserRecord, current_user, get_user_store
from app.main import app
from app.policy import MAX_RULES, DraftInfo, DuplicateCode, RuleRecord, get_policy_store

# Sinh ngẫu nhiên mỗi lần chạy: repo không chứa chuỗi bí mật nào, kể cả của test
TEST_SECRET = secrets.token_urlsafe(48)
STAFF = CurrentUser(uuid.UUID(int=1), "nhanvien", "Staff", uuid.UUID(int=100))


class MemoryUsers:
    def __init__(self) -> None:
        self.users: dict[str, UserRecord] = {}

    def add(self, username: str, password: str, role: str = "Staff", is_active: bool = True,
            password_hash: str | None = None) -> UserRecord:
        u = UserRecord(uuid.uuid4(), username, password_hash or auth.hash_password(password), role,
                       uuid.UUID(int=100), is_active)
        self.users[username] = u
        return u

    def get(self, username: str) -> UserRecord | None:
        return self.users.get(username)

    def update_hash(self, user_id: uuid.UUID, password_hash: str) -> None:
        for name, u in self.users.items():
            if u.user_id == user_id:
                self.users[name] = UserRecord(u.user_id, u.username, password_hash, u.role, u.dept_id, u.is_active)


class MemoryPolicies:
    """Giống DbPolicyStore: mỗi phòng một bản đang bật, tối đa một bản nháp (D3 = c), bản cũ giữ lại."""

    def __init__(self) -> None:
        self.policies: dict[uuid.UUID, dict] = {}  # policy_id -> {dept, version, active, draft}
        self.rules: dict[uuid.UUID, RuleRecord] = {}

    def _find(self, dept_id, *, draft: bool):
        key = "draft" if draft else "active"
        return next((p for p, v in self.policies.items() if v["dept"] == dept_id and v[key]), None)

    def active_rules(self, dept_id):
        pid = self._find(dept_id, draft=False)
        return self.policy_rules(pid) if pid else []

    def policy_dept(self, policy_id):
        p = self.policies.get(policy_id)
        return p["dept"] if p else None

    def policy_rules(self, policy_id):
        return sorted((r for r in self.rules.values() if r.policy_id == policy_id), key=lambda r: r.code)

    def get_draft(self, dept_id):
        pid = self._find(dept_id, draft=True)
        return DraftInfo(pid, self.policies[pid]["version"]) if pid else None

    def ensure_draft(self, dept_id, created_by):
        if (d := self.get_draft(dept_id)) is not None:
            return d, False
        version = max((v["version"] for v in self.policies.values() if v["dept"] == dept_id), default=0) + 1
        pid = uuid.uuid4()
        self.policies[pid] = {"dept": dept_id, "version": version, "active": False, "draft": True}
        for r in self.active_rules(dept_id):
            copy = replace(r, rule_id=uuid.uuid4(), policy_id=pid)
            self.rules[copy.rule_id] = copy
        return DraftInfo(pid, version), True

    def create_rule(self, dept_id, created_by, data):
        d, _ = self.ensure_draft(dept_id, created_by)
        rules = self.policy_rules(d.policy_id)
        if len(rules) >= MAX_RULES:
            raise ValueError(f"Mỗi phòng ban tối đa {MAX_RULES} nhãn")
        if any(r.code == data["code"] for r in rules):
            raise DuplicateCode(data["code"])
        r = RuleRecord(uuid.uuid4(), d.policy_id, **data)
        self.rules[r.rule_id] = r
        return r

    def draft_rule(self, dept_id, rule_id):
        d = self.get_draft(dept_id)
        r = self.rules.get(rule_id)
        return r if d and r and r.policy_id == d.policy_id else None

    def update_rule(self, dept_id, rule_id, changes):
        r = self.draft_rule(dept_id, rule_id)
        if r is None:
            return None
        self.rules[rule_id] = r = replace(r, **changes)
        return r

    def delete_rule(self, dept_id, rule_id):
        if self.draft_rule(dept_id, rule_id) is None:
            return False
        del self.rules[rule_id]
        return True

    def apply_draft(self, dept_id):
        d = self.get_draft(dept_id)
        if d is None:
            return None
        if (old := self._find(dept_id, draft=False)) is not None:
            self.policies[old]["active"] = False
        self.policies[d.policy_id].update(active=True, draft=False)
        return d

    def discard_draft(self, dept_id):
        d = self.get_draft(dept_id)
        if d is None:
            return False
        del self.policies[d.policy_id]
        self.rules = {k: r for k, r in self.rules.items() if r.policy_id != d.policy_id}
        return True


class MemoryAudit:
    def __init__(self) -> None:
        self.records: list[AuditRecord] = []

    def write(self, record: AuditRecord) -> None:
        self.records.append(record)


def pytest_configure(config):
    config.addinivalue_line("markers", "real_auth: dùng xác thực JWT thật thay cho người dùng giả")


@pytest.fixture
def users() -> MemoryUsers:
    return MemoryUsers()


@pytest.fixture
def policies() -> MemoryPolicies:
    return MemoryPolicies()


@pytest.fixture
def audit_log() -> MemoryAudit:
    return MemoryAudit()


@pytest.fixture
def restore_on(monkeypatch):
    """Bật khôi phục như khi đặt VIGUARD_ENABLE_RESTORE=true (CK08), trả app về trạng thái tắt sau test."""
    routes = list(app.router.routes)
    monkeypatch.setattr(main, "RESTORE_ENABLED", True)
    app.include_router(main.restore_router)
    app.openapi_schema = None
    yield
    app.router.routes[:] = routes
    app.openapi_schema = None
    main._SESSIONS.clear()


@pytest.fixture(autouse=True)
def _test_env(request, monkeypatch, users, policies, audit_log):
    monkeypatch.setenv("JWT_SECRET", TEST_SECRET)
    monkeypatch.delenv("JWT_ACCESS_MINUTES", raising=False)
    app.dependency_overrides[get_user_store] = lambda: users
    app.dependency_overrides[get_audit_sink] = lambda: audit_log
    app.dependency_overrides[get_policy_store] = lambda: policies
    if request.node.get_closest_marker("real_auth") is None:
        app.dependency_overrides[current_user] = lambda: STAFF
    auth.limiter.reset()
    yield
    app.dependency_overrides.clear()
    auth.limiter.reset()
