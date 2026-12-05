"""Môi trường chạy migration: lấy DATABASE_URL từ biến môi trường, lược đồ từ app/models.py."""

from alembic import context
from sqlalchemy import create_engine, pool

from app.db import database_url
from app.models import Base

config = context.config
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """alembic upgrade head --sql: chỉ in câu lệnh SQL, không cần kết nối CSDL."""
    context.configure(
        url=database_url() or "postgresql+psycopg://",
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    url = database_url()
    if not url:
        raise SystemExit("Chưa đặt DATABASE_URL (xem .env.example)")
    engine = create_engine(url, poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
