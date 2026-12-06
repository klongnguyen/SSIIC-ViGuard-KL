"""Đăng nhập và xác thực (việc VL15), theo quyết định Q5, M4, M5.

Áp dụng 9 biện pháp bắt buộc ở mục Q5 của docs/phuong-an-quyet-dinh.md:
  2. Argon2id; tài khoản không tồn tại vẫn kiểm tra trên một giá trị băm giả (thời gian phản hồi như nhau).
  3. Một thông báo lỗi chung cho sai tên, sai mật khẩu, tài khoản bị khóa.
  4. Sai 5 lần trong 15 phút (theo tài khoản và theo IP) thì phải chờ, thời gian chờ tăng dần.
  5. Lỗi 422 không trả lại dữ liệu đã gửi (main.validation_error); không ghi thân yêu cầu vào log.
  6. Mật khẩu 12–128 ký tự, không cắt ngắn âm thầm.
  7. Phản hồi đăng nhập có Cache-Control: no-store.
  8. JWT HS256 hạn 30 phút, khóa ít nhất 256 bit, chỉ chấp nhận đúng HS256.
  9. Không có mật khẩu mặc định: tài khoản đầu tiên tạo bằng lệnh (app/cli.py).
Biện pháp 1 (TLS) nằm ở triển khai: tới CK17 chỉ nghe 127.0.0.1 (deploy/docker-compose.yml).

Vé đăng nhập không có trạng thái: khóa tài khoản có hiệu lực khi vé cũ hết hạn (tối đa 30 phút).
Thu hồi vé và refresh token làm ở CK01.
"""

from __future__ import annotations

import os
import secrets
import threading
import time
import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Protocol

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import db

ALGORITHM = "HS256"
ISSUER = "viguard"
MIN_SECRET_BYTES = 32  # 256 bit (M5)
PASSWORD_MIN, PASSWORD_MAX = 12, 128
GENERIC_LOGIN_ERROR = "Tên đăng nhập hoặc mật khẩu không đúng"

# Argon2id với tham số tối thiểu OWASP (M4): 19 MiB, 2 vòng, song song 1
hasher = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1)
# Giá trị băm giả cho tài khoản không tồn tại, để thời gian phản hồi giống tài khoản có thật
_DUMMY_HASH = hasher.hash(secrets.token_urlsafe(32))


@dataclass(frozen=True)
class UserRecord:
    user_id: uuid.UUID
    username: str
    password_hash: str
    role: str
    dept_id: uuid.UUID | None
    is_active: bool


@dataclass(frozen=True)
class CurrentUser:
    """Người dùng lấy từ vé đăng nhập, gắn vào từng yêu cầu."""

    user_id: uuid.UUID
    username: str
    role: str
    dept_id: uuid.UUID | None


# --- Mật khẩu ---

def check_password_policy(password: str) -> None:
    """Biện pháp 6: báo lỗi thay vì cắt ngắn âm thầm."""
    if not PASSWORD_MIN <= len(password) <= PASSWORD_MAX:
        raise ValueError(f"Mật khẩu phải dài từ {PASSWORD_MIN} đến {PASSWORD_MAX} ký tự")


def hash_password(password: str) -> str:
    check_password_policy(password)
    return hasher.hash(password)


def generate_password() -> str:
    """Mật khẩu ngẫu nhiên 24 ký tự (khoảng 144 bit) cho tài khoản tạo bằng lệnh."""
    return secrets.token_urlsafe(18)


def verify_password(password_hash: str | None, password: str) -> bool:
    """Luôn chạy Argon2, kể cả khi không có tài khoản (biện pháp 2)."""
    try:
        return hasher.verify(password_hash or _DUMMY_HASH, password) and password_hash is not None
    except (VerificationError, InvalidHashError):
        return False


# --- Nơi lưu tài khoản ---

class UserStore(Protocol):
    def get(self, username: str) -> UserRecord | None: ...
    def update_hash(self, user_id: uuid.UUID, password_hash: str) -> None: ...


class DbUserStore:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, username: str) -> UserRecord | None:
        from .models import User

        u = self.session.scalars(select(User).where(User.username == username)).first()
        if u is None:
            return None
        return UserRecord(u.user_id, u.username, u.password_hash, u.role, u.dept_id, u.is_active)

    def update_hash(self, user_id: uuid.UUID, password_hash: str) -> None:
        from .models import User

        if (u := self.session.get(User, user_id)) is not None:
            u.password_hash = password_hash


def get_user_store(session: Session = Depends(db.get_session)) -> UserStore:
    return DbUserStore(session)


# --- Giới hạn số lần thử (biện pháp 4) ---

class LoginLimiter:
    """Đếm lần sai trong cửa sổ 15 phút theo khóa ("u:<tên>", "ip:<địa chỉ>").

    Từ lần sai thứ 5 phải chờ 60 s, sau đó gấp đôi mỗi lần sai thêm, tối đa 15 phút.
    Lưu trong RAM: đúng với uvicorn 1 worker (quyết định Q8).
    """

    WINDOW = 15 * 60
    MAX_FAILURES = 5
    BASE_WAIT, MAX_WAIT = 60, 15 * 60

    def __init__(self) -> None:
        self._fails: dict[str, list[float]] = defaultdict(list)
        self._lock = threading.Lock()

    def _recent(self, key: str, now: float) -> list[float]:
        fails = [t for t in self._fails.get(key, []) if now - t < self.WINDOW]
        if fails:
            self._fails[key] = fails
        else:
            self._fails.pop(key, None)
        return fails

    def retry_after(self, keys: list[str], now: float | None = None) -> int:
        """Số giây còn phải chờ (0 = được thử)."""
        now = time.monotonic() if now is None else now
        wait = 0.0
        with self._lock:
            for key in keys:
                fails = self._recent(key, now)
                if len(fails) >= self.MAX_FAILURES:
                    step = min(self.BASE_WAIT * 2 ** (len(fails) - self.MAX_FAILURES), self.MAX_WAIT)
                    wait = max(wait, fails[-1] + step - now)
        return max(0, int(wait + 0.999))

    def fail(self, keys: list[str], now: float | None = None) -> None:
        now = time.monotonic() if now is None else now
        with self._lock:
            for key in keys:
                self._fails[key].append(now)

    def clear(self, key: str) -> None:
        with self._lock:
            self._fails.pop(key, None)

    def reset(self) -> None:
        with self._lock:
            self._fails.clear()


limiter = LoginLimiter()


# --- Vé đăng nhập (JWT, M5) ---

def _secret() -> str:
    secret = os.environ.get("JWT_SECRET", "")
    if len(secret.encode()) < MIN_SECRET_BYTES:
        # Từ chối thay vì chạy với khóa yếu hoặc khóa mẫu trong .env.example
        raise HTTPException(status_code=503, detail="Chưa cấu hình JWT_SECRET đủ 256 bit")
    return secret


def access_minutes() -> int:
    return int(os.environ.get("JWT_ACCESS_MINUTES", "30"))


def create_token(user: UserRecord) -> tuple[str, int]:
    now = datetime.now(timezone.utc)
    ttl = timedelta(minutes=access_minutes())
    claims = {
        "sub": str(user.user_id),
        "name": user.username,
        "role": user.role,
        "dept": str(user.dept_id) if user.dept_id else None,
        "iss": ISSUER,
        "iat": now,
        "exp": now + ttl,
        "jti": secrets.token_hex(8),
    }
    return jwt.encode(claims, _secret(), algorithm=ALGORITHM), int(ttl.total_seconds())


_bearer = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)
_UNAUTHORIZED = HTTPException(
    status_code=401, detail="Chưa đăng nhập hoặc phiên đăng nhập đã hết hạn",
    headers={"WWW-Authenticate": "Bearer"},
)


def current_user(token: str | None = Depends(_bearer)) -> CurrentUser:
    """Dependency cho mọi API cần đăng nhập. Không có vé, vé sai chữ ký, sai thuật toán hay hết hạn: 401."""
    if not token:
        raise _UNAUTHORIZED
    try:
        c = jwt.decode(token, _secret(), algorithms=[ALGORITHM], issuer=ISSUER,
                       options={"require": ["exp", "iat", "sub", "iss"]})
        return CurrentUser(uuid.UUID(c["sub"]), c["name"], c["role"], uuid.UUID(c["dept"]) if c.get("dept") else None)
    except (jwt.PyJWTError, KeyError, ValueError):
        raise _UNAUTHORIZED from None
