"""VL15: đăng nhập JWT, bảo vệ API, nhật ký kiểm toán; theo 9 biện pháp của Q5."""

from __future__ import annotations

import os
import secrets
import uuid
from dataclasses import replace
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient

from app import audit, auth, cli, main
from app.main import app
from conftest import STAFF, TEST_SECRET

PASSWORD = secrets.token_urlsafe(18)  # 24 ký tự, sinh lúc chạy
client = TestClient(app)


def login(username: str, password: str, ip: str | None = None):
    c = client if ip is None else TestClient(app, client=(ip, 50000))
    return c.post("/api/auth/login", data={"username": username, "password": password})


# --- Đăng nhập ---

@pytest.mark.real_auth
def test_login_success_returns_token_that_unlocks_api(users, audit_log):
    u = users.add("an", PASSWORD)
    r = login("an", PASSWORD)
    assert r.status_code == 200
    assert r.headers["cache-control"] == "no-store"  # biện pháp 7
    body = r.json()
    assert body["token_type"] == "bearer" and body["expires_in"] == 1800  # 30 phút (biện pháp 8)
    assert body["user"] == {"id": str(u.user_id), "username": "an", "role": "Staff", "dept_id": str(u.dept_id)}
    assert jwt.get_unverified_header(body["access_token"])["alg"] == "HS256"

    scan = client.post("/api/scan", json={"text": "SĐT 0912345678"},
                       headers={"Authorization": f"Bearer {body['access_token']}"})
    assert scan.status_code == 200
    assert [r.action for r in audit_log.records] == ["login_success", "scan"]
    assert audit_log.records[1].user_id == u.user_id


@pytest.mark.real_auth
@pytest.mark.parametrize("case", ["sai_mat_khau", "khong_ton_tai", "bi_khoa", "qua_dai"])
def test_login_failures_share_one_generic_error(users, audit_log, case):
    users.add("an", PASSWORD, is_active=case != "bi_khoa")
    username, password = {
        "sai_mat_khau": ("an", "mat-khau-sai-hoan-toan"),
        "khong_ton_tai": ("khong-co-ai", PASSWORD),
        "bi_khoa": ("an", PASSWORD),
        "qua_dai": ("an", PASSWORD + "x" * 200),  # biện pháp 6: không cắt ngắn rồi chấp nhận
    }[case]
    r = login(username, password)
    assert r.status_code == 401
    assert r.json() == {"detail": auth.GENERIC_LOGIN_ERROR}  # biện pháp 3
    assert r.headers["cache-control"] == "no-store"
    assert password not in r.text and username not in r.text
    rec = audit_log.records[-1]
    assert rec.action == "login_failed" and rec.entity_counts == {}
    assert (rec.user_id is None) == (case == "khong_ton_tai")  # không ghi tên đã thử


def test_unknown_user_still_runs_argon2(monkeypatch):
    calls, real = [], auth.hasher

    class Spy:
        def verify(self, h, p):
            calls.append(h)
            return real.verify(h, p)

    monkeypatch.setattr(auth, "hasher", Spy())
    assert auth.verify_password(None, PASSWORD) is False
    assert calls == [auth._DUMMY_HASH]  # biện pháp 2: thời gian như tài khoản có thật


@pytest.mark.real_auth
def test_lockout_after_five_failures_per_account(users, audit_log):
    users.add("an", PASSWORD)
    for i in range(5):
        assert login("an", "sai-mat-khau-lan-nay", ip=f"10.0.0.{i}").status_code == 401
    r = login("an", PASSWORD, ip="10.0.0.99")  # đúng mật khẩu, IP khác: vẫn phải chờ
    assert r.status_code == 429 and 0 < int(r.headers["retry-after"]) <= 60
    assert r.json() == {"detail": auth.GENERIC_LOGIN_ERROR}
    assert audit_log.records[-1].action == "login_locked"


@pytest.mark.real_auth
def test_lockout_per_ip_across_accounts(users):
    users.add("an", PASSWORD)
    for i in range(5):
        login(f"nguoi-{i}", "sai-mat-khau-lan-nay", ip="10.0.0.7")
    assert login("an", PASSWORD, ip="10.0.0.7").status_code == 429
    assert login("an", PASSWORD, ip="10.0.0.8").status_code == 200


def test_limiter_wait_doubles_and_window_expires():
    lim = auth.LoginLimiter()
    for t in range(5):
        lim.fail(["k"], now=t)
    assert lim.retry_after(["k"], now=4) == 60
    lim.fail(["k"], now=70)
    assert lim.retry_after(["k"], now=70) == 120  # lần sai thứ 6: gấp đôi
    assert lim.retry_after(["k"], now=70 + 15 * 60) == 0  # hết cửa sổ 15 phút


@pytest.mark.real_auth
def test_success_clears_account_counter_not_ip_counter(users):
    users.add("an", PASSWORD)
    for _ in range(4):
        login("an", "sai-mat-khau-lan-nay", ip="10.0.0.5")
    assert login("an", PASSWORD, ip="10.0.0.5").status_code == 200
    assert auth.limiter.retry_after(["u:an"]) == 0
    login("an", "sai-mat-khau-lan-nay", ip="10.0.0.5")  # lần sai thứ 5 của IP
    assert login("an", PASSWORD, ip="10.0.0.5").status_code == 429


@pytest.mark.real_auth
def test_outdated_hash_is_upgraded_on_login(users):
    weak = auth.PasswordHasher(time_cost=1, memory_cost=8192, parallelism=1).hash(PASSWORD)
    users.add("an", PASSWORD, password_hash=weak)
    assert login("an", PASSWORD).status_code == 200
    assert not auth.hasher.check_needs_rehash(users.get("an").password_hash)


# --- Vé đăng nhập ---

def _token(**over):
    now = datetime.now(timezone.utc)
    claims = {"sub": str(STAFF.user_id), "name": "an", "role": "Staff", "dept": None,
              "iss": "viguard", "iat": now, "exp": now + timedelta(minutes=30)} | over
    return jwt.encode(claims, TEST_SECRET, algorithm="HS256")


@pytest.mark.real_auth
@pytest.mark.parametrize("header", [
    None,
    "Bearer khong-phai-jwt",
    "Bearer " + jwt.encode({"sub": "x", "iss": "viguard", "iat": 0, "exp": 9999999999}, secrets.token_urlsafe(48), "HS256"),
    "Bearer " + jwt.encode({"sub": "x", "iss": "viguard", "iat": 0, "exp": 9999999999}, None, "none"),
])
def test_api_rejects_missing_or_forged_token(header):
    r = client.post("/api/scan", json={"text": "x"}, headers={"Authorization": header} if header else {})
    assert r.status_code == 401 and r.headers["www-authenticate"] == "Bearer"


@pytest.mark.real_auth
def test_api_rejects_expired_token_and_wrong_issuer():
    past = datetime.now(timezone.utc) - timedelta(hours=1)
    for token in (_token(iat=past - timedelta(minutes=30), exp=past), _token(iss="ke-khac")):
        r = client.post("/api/restore", json={"session_id": "x", "text": "x"},
                        headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 401


@pytest.mark.real_auth
def test_weak_or_missing_secret_refuses_to_issue_tokens(users, monkeypatch):
    users.add("an", PASSWORD)
    monkeypatch.setenv("JWT_SECRET", secrets.token_hex(15))  # 30 byte, như khóa mẫu trong .env.example
    assert login("an", PASSWORD).status_code == 503


# --- Phiên ẩn danh và nhật ký ---

def test_restore_by_another_user_looks_like_missing_session(monkeypatch):
    anon = client.post("/api/anonymize", json={"text": "email an@congty.vn"}).json()
    other = replace(STAFF, user_id=uuid.UUID(int=2))
    app.dependency_overrides[auth.current_user] = lambda: other
    r = client.post("/api/restore", json={"session_id": anon["session_id"], "text": anon["text"]})
    assert r.status_code == 410 and r.json()["detail"] == "Phiên không tồn tại hoặc đã hết hạn"


def test_audit_rows_hold_counts_never_values(audit_log):
    text = "Email an@congty.vn, SĐT 0912345678, email b@x.vn"
    client.post("/api/scan", json={"text": text})
    anon = client.post("/api/anonymize", json={"text": text}).json()
    client.post("/api/restore", json={"session_id": anon["session_id"], "text": anon["text"] + " [EMAIL_9]"})
    scan, anonymize, restore = audit_log.records
    assert scan.entity_counts == {"EMAIL": 2, "SDT": 1}
    assert (anonymize.action, anonymize.decision, anonymize.entity_counts) == ("anonymize", "reversible", scan.entity_counts)
    assert restore.entity_counts == {"unresolved": 1}
    dump = repr(audit_log.records)
    assert "congty" not in dump and "0912345678" not in dump


def test_hmac_chain_detects_edit_and_deletion():
    key = b"k" * 32
    rows, prev = [], None
    for i in range(4):
        r = audit.new_record("scan", STAFF.user_id, None, {"EMAIL": i})
        h = audit.chain_hash(key, prev, r)
        rows.append((r, prev, h))
        prev = h
    assert audit.verify_rows(key, rows) is None
    edited = list(rows)
    edited[1] = (replace(rows[1][0], entity_counts={"EMAIL": 0}), rows[1][1], rows[1][2])
    assert audit.verify_rows(key, edited) == 1
    assert audit.verify_rows(key, rows[:1] + rows[2:]) == 1  # xóa một dòng ở giữa
    assert audit.verify_rows(b"x" * 32, rows) == 0  # không có khóa thì không giả được chuỗi


def test_audit_key_requires_kek(tmp_path, monkeypatch):
    monkeypatch.delenv("VIGUARD_KEK_FILE", raising=False)
    with pytest.raises(auth.HTTPException):
        audit.audit_key()
    kek = tmp_path / "kek"
    kek.write_text("ab" * 32)
    monkeypatch.setenv("VIGUARD_KEK_FILE", str(kek))
    assert len(audit.audit_key()) == 32 and audit.audit_key() != bytes.fromhex("ab" * 32)


# --- Lệnh tạo tài khoản ---

@pytest.mark.parametrize("password", ["ngan-qua", "x" * 129])
def test_cli_rejects_password_outside_policy(password, monkeypatch):
    monkeypatch.setattr(cli, "_read_password", lambda: password)
    assert cli.main(["tao-tai-khoan", "--ten", "an", "--vai-tro", "Staff"]) == 1


def test_generated_password_meets_policy():
    p = auth.generate_password()
    auth.check_password_policy(p)
    assert len(p) == 24


# --- PostgreSQL thật ---

@pytest.mark.real_auth
@pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="Cần TEST_DATABASE_URL trỏ tới PostgreSQL thử")
def test_login_and_audit_chain_on_real_postgres(tmp_path, monkeypatch):
    from alembic import command
    from alembic.config import Config

    from app import db

    monkeypatch.setenv("DATABASE_URL", os.environ["TEST_DATABASE_URL"])
    kek = tmp_path / "kek"
    kek.write_text("cd" * 32)
    monkeypatch.setenv("VIGUARD_KEK_FILE", str(kek))
    monkeypatch.setattr(db, "_engine", None)
    monkeypatch.setattr(db, "_sessions", None)
    app.dependency_overrides.clear()  # dùng nơi lưu tài khoản và nhật ký thật

    cfg = Config(os.path.join(os.path.dirname(__file__), "..", "alembic.ini"))
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
    try:
        cli.create_user("quantri", "SysAdmin", "Phòng CNTT", PASSWORD)
        assert login("quantri", "sai-mat-khau-lan-nay").status_code == 401
        token = login("quantri", PASSWORD).json()["access_token"]
        r = client.post("/api/scan", json={"text": "SĐT 0912345678"}, headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 200
        with db._sessions() as s:
            assert audit.verify_db(s) is None
            from sqlalchemy import select, text
            from app.models import AuditLog

            actions = s.scalars(select(AuditLog.action).order_by(AuditLog.log_id)).all()
            assert actions == ["login_failed", "login_success", "scan"]
            s.execute(text("UPDATE audit_logs SET entity_counts_json = '{\"SDT\": 0}' WHERE action = 'scan'"))
            assert audit.verify_db(s) is not None  # sửa trực tiếp trong CSDL thì chuỗi đứt
            s.rollback()
    finally:
        db.get_engine().dispose()
        command.downgrade(cfg, "base")


@pytest.mark.real_auth
def test_login_validation_error_does_not_echo_input():
    r = client.post("/api/auth/login", data={"username": "Nguyễn Văn An 079203001234"})  # thiếu mật khẩu
    assert r.status_code == 422 and "079203001234" not in r.text and "Nguy" not in r.text
