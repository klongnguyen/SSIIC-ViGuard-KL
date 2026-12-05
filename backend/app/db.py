"""Kết nối PostgreSQL (việc VL05).

Đọc DATABASE_URL từ biến môi trường (xem .env.example). Không đặt thì backend vẫn chạy,
chỉ các chức năng cần CSDL báo lỗi 503: Vòng Loại giữ bảng ánh xạ trong RAM (quyết định Q8).

Tạo bảng:  cd backend && alembic upgrade head
"""

from __future__ import annotations

import os
from collections.abc import Iterator

from fastapi import HTTPException
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

_engine: Engine | None = None
_sessions: sessionmaker[Session] | None = None


def database_url() -> str | None:
    """DATABASE_URL, đổi tiền tố postgresql:// sang driver psycopg 3 của SQLAlchemy."""
    url = os.environ.get("DATABASE_URL")
    if url and url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url.removeprefix("postgresql://")
    return url


def get_engine() -> Engine | None:
    global _engine, _sessions
    if _engine is None and (url := database_url()):
        _engine = create_engine(url, pool_pre_ping=True, connect_args={"connect_timeout": 3})
        _sessions = sessionmaker(_engine, expire_on_commit=False)
    return _engine


def get_session() -> Iterator[Session]:
    """Dependency của FastAPI: một phiên làm việc cho mỗi yêu cầu, tự commit khi xong, rollback khi lỗi."""
    if get_engine() is None or _sessions is None:
        raise HTTPException(status_code=503, detail="Chưa cấu hình cơ sở dữ liệu (DATABASE_URL)")
    with _sessions() as session, session.begin():
        yield session


def status() -> str:
    """'off' khi chưa cấu hình, 'ok' khi kết nối được, 'error' khi không kết nối được."""
    engine = get_engine()
    if engine is None:
        return "off"
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return "ok"
    except Exception:  # health check: không để lỗi CSDL làm hỏng cả endpoint
        return "error"
