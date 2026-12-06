"""Cấu hình chung cho test backend.

Mặc định mỗi test chạy như đã đăng nhập (tài khoản Staff giả) với nơi lưu tài khoản và nhật ký trong RAM,
để test chức năng không cần PostgreSQL hay KEK. Test nào cần kiểm tra đăng nhập thật thì đánh dấu
@pytest.mark.real_auth: khi đó current_user không bị thay.
"""

from __future__ import annotations

import secrets
import uuid

import pytest

from app import auth
from app.audit import AuditRecord, get_audit_sink
from app.auth import CurrentUser, UserRecord, current_user, get_user_store
from app.main import app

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
def audit_log() -> MemoryAudit:
    return MemoryAudit()


@pytest.fixture(autouse=True)
def _test_env(request, monkeypatch, users, audit_log):
    monkeypatch.setenv("JWT_SECRET", TEST_SECRET)
    monkeypatch.delenv("JWT_ACCESS_MINUTES", raising=False)
    app.dependency_overrides[get_user_store] = lambda: users
    app.dependency_overrides[get_audit_sink] = lambda: audit_log
    if request.node.get_closest_marker("real_auth") is None:
        app.dependency_overrides[current_user] = lambda: STAFF
    auth.limiter.reset()
    yield
    app.dependency_overrides.clear()
    auth.limiter.reset()
