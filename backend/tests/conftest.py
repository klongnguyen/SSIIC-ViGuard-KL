"""Cấu hình chung cho test backend.

Mặc định mỗi test chạy như đã đăng nhập (tài khoản Staff giả) với nơi lưu tài khoản và nhật ký trong RAM,
để test chức năng không cần PostgreSQL hay KEK. Test nào cần kiểm tra đăng nhập thật thì đánh dấu
@pytest.mark.real_auth: khi đó current_user không bị thay.
"""

from __future__ import annotations

import os
import secrets
import uuid

import pytest

# Test chạy với cấu hình mặc định (khôi phục tắt, H2) dù máy đang đặt biến này; test nào cần thì dùng restore_on
os.environ.pop("VIGUARD_ENABLE_RESTORE", None)

from app import auth, main
from app.audit import AuditRecord, get_audit_sink
from app.auth import CurrentUser, UserRecord, current_user, get_user_store
from app.main import app
from app.policy import DuplicateCode, RuleRecord, get_policy_store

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
    """Mỗi phòng ban một chính sách đang bật, tạo khi thêm nhãn đầu tiên."""

    def __init__(self) -> None:
        self.policies: dict[uuid.UUID, uuid.UUID] = {}  # policy_id -> dept_id
        self.rules: dict[uuid.UUID, RuleRecord] = {}

    def _pid(self, dept_id: uuid.UUID) -> uuid.UUID | None:
        return next((p for p, d in self.policies.items() if d == dept_id), None)

    def active_rules(self, dept_id):
        pid = self._pid(dept_id)
        return self.policy_rules(pid) if pid else []

    def policy_dept(self, policy_id):
        return self.policies.get(policy_id)

    def policy_rules(self, policy_id):
        return sorted((r for r in self.rules.values() if r.policy_id == policy_id), key=lambda r: r.code)

    def create_rule(self, dept_id, created_by, data):
        pid = self._pid(dept_id) or uuid.uuid4()
        self.policies[pid] = dept_id
        if any(r.code == data["code"] for r in self.policy_rules(pid)):
            raise DuplicateCode(data["code"])
        r = RuleRecord(uuid.uuid4(), pid, **data)
        self.rules[r.rule_id] = r
        return r

    def update_rule(self, dept_id, rule_id, changes):
        r = self.rules.get(rule_id)
        if r is None or r.policy_id != self._pid(dept_id):
            return None
        self.rules[rule_id] = r = RuleRecord(**(r.__dict__ | changes))
        return r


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
