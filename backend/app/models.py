"""Lược đồ CSDL theo ERD Mục 3.5 của báo cáo (việc VL05, quyết định Q9: SQLAlchemy 2 + Alembic, UUID v4).

7 bảng: departments, users, policies, policy_rules, anonymization_sessions, encrypted_mappings, audit_logs.
Sửa file này thì sinh migration mới:  cd backend && alembic revision --autogenerate -m "mo ta"

Khác với Bảng 3.3 của báo cáo (cần cả nhóm duyệt):
  - policy_rules thêm `code` (mã loại, ví dụ MA_DU_AN_2026, quyết định Q7) và `is_enabled` (bật/tắt nhãn, VL16).
  - anonymization_sessions thêm `wrapped_dek`, `kek_id`, `created_at`: mã hóa phong bì (quyết định M2).
  - audit_logs dùng khóa số tăng dần thay vì UUID: chuỗi HMAC (quyết định M3) cần thứ tự bản ghi chặt chẽ.
  - users thêm `is_active`, `created_at`; dept_id được để trống cho SysAdmin.
Bảng phản hồi bắt dư/bỏ sót để sang CK13 (Q9).
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Identity,
    Index,
    Integer,
    LargeBinary,
    MetaData,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

ROLES = ("Staff", "PolicyAdmin", "SysAdmin")
MODES = ("reversible", "redact")
RULE_TYPES = ("model", "regex")  # model: nhãn cho GLiNER; regex: biểu thức do quản trị viên khai báo
SOURCE_TYPES = ("text", "docx", "xlsx", "pdf", "gateway", "extension")
SESSION_STATUSES = ("active", "closed", "expired")


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class Base(DeclarativeBase):
    # Tên ràng buộc cố định để Alembic sinh migration giống nhau trên mọi máy
    metadata = MetaData(naming_convention={
        "pk": "pk_%(table_name)s",
        "fk": "fk_%(table_name)s_%(column_0_name)s",
        "uq": "uq_%(table_name)s_%(column_0_N_name)s",
        "ck": "ck_%(table_name)s_%(constraint_name)s",
        "ix": "ix_%(table_name)s_%(column_0_name)s",
    })


def _uuid_pk() -> Mapped[uuid.UUID]:
    # UUID v4 do PostgreSQL sinh (gen_random_uuid() có sẵn từ bản 13), quyết định Q9
    return mapped_column(UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()"))


def _created_at() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class Department(Base):
    __tablename__ = "departments"

    dept_id: Mapped[uuid.UUID] = _uuid_pk()
    dept_name: Mapped[str] = mapped_column(String(200), unique=True)
    created_at: Mapped[datetime] = _created_at()


class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint(_in("role", ROLES), name="role_hop_le"),)

    user_id: Mapped[uuid.UUID] = _uuid_pk()
    dept_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("departments.dept_id"))
    username: Mapped[str] = mapped_column(String(100), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))  # Argon2id (quyết định M4), dạng chuỗi $argon2id$...
    role: Mapped[str] = mapped_column(String(20), server_default="Staff")
    is_active: Mapped[bool] = mapped_column(server_default=text("true"))
    created_at: Mapped[datetime] = _created_at()


class Policy(Base):
    __tablename__ = "policies"
    __table_args__ = (
        UniqueConstraint("dept_id", "version"),
        # Mỗi phòng ban chỉ có một chính sách đang bật
        Index("ix_policies_mot_ban_dang_bat", "dept_id", unique=True, postgresql_where=text("is_active")),
        # D3 = c: mỗi phòng ban tối đa một bản nháp; bản nháp không thể đồng thời đang bật
        Index("ix_policies_mot_ban_nhap", "dept_id", unique=True, postgresql_where=text("is_draft")),
        CheckConstraint("NOT (is_draft AND is_active)", name="nhap_khong_dang_bat"),
    )

    policy_id: Mapped[uuid.UUID] = _uuid_pk()
    dept_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("departments.dept_id"))
    version: Mapped[int] = mapped_column(Integer, server_default="1")
    is_active: Mapped[bool] = mapped_column(server_default=text("false"))
    # Bản nháp (D3 = c): quản trị viên sửa và quét thử ở đây, bấm "Áp dụng" mới thành bản đang bật.
    # Không nháp, không đang bật: phiên bản cũ, giữ lại để truy vết.
    is_draft: Mapped[bool] = mapped_column(server_default=text("false"))
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.user_id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = _created_at()


class PolicyRule(Base):
    __tablename__ = "policy_rules"
    __table_args__ = (
        UniqueConstraint("policy_id", "code"),  # kiểm tra trùng mã khi tạo nhãn (Q7)
        CheckConstraint("code ~ '^[A-Z][A-Z0-9_]*$'", name="code_hop_le"),
        CheckConstraint(_in("rule_type", RULE_TYPES), name="rule_type_hop_le"),
        CheckConstraint(_in("action_mode", MODES), name="action_mode_hop_le"),
        CheckConstraint("threshold IS NULL OR (threshold > 0 AND threshold <= 1)", name="threshold_hop_le"),
        CheckConstraint("rule_type <> 'regex' OR regex_pattern IS NOT NULL", name="regex_can_mau"),
    )

    rule_id: Mapped[uuid.UUID] = _uuid_pk()
    policy_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("policies.policy_id", ondelete="CASCADE"))
    code: Mapped[str] = mapped_column(String(64))
    label_vi: Mapped[str] = mapped_column(String(200))
    label_en: Mapped[str | None] = mapped_column(String(200))  # tên nhãn truyền cho GLiNER
    rule_type: Mapped[str] = mapped_column(String(10), server_default="model")
    regex_pattern: Mapped[str | None] = mapped_column(Text)
    threshold: Mapped[float | None] = mapped_column(Float)
    action_mode: Mapped[str] = mapped_column(String(12), server_default="reversible")
    is_enabled: Mapped[bool] = mapped_column(server_default=text("true"))
    examples: Mapped[list[str]] = mapped_column(JSONB, server_default=text("'[]'::jsonb"))
    # D2 = g: ví dụ khớp cả dạng bỏ dấu ("phuong hoang" bằng "Phượng Hoàng")
    match_unaccented: Mapped[bool] = mapped_column(server_default=text("true"))


class AnonymizationSession(Base):
    __tablename__ = "anonymization_sessions"
    __table_args__ = (
        CheckConstraint(_in("mode", MODES), name="mode_hop_le"),
        CheckConstraint(_in("source_type", SOURCE_TYPES), name="source_type_hop_le"),
        CheckConstraint(_in("status", SESSION_STATUSES), name="status_hop_le"),
        Index(None, "expires_at"),  # tác vụ tự hủy quét theo cột này
    )

    session_id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.user_id"))
    policy_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("policies.policy_id", ondelete="SET NULL"))
    mode: Mapped[str] = mapped_column(String(12))
    source_type: Mapped[str] = mapped_column(String(10), server_default="text")
    status: Mapped[str] = mapped_column(String(10), server_default="active")
    created_at: Mapped[datetime] = _created_at()
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # Mã hóa phong bì (M2): khóa phiên ngẫu nhiên (DEK) được bọc bằng KEK theo AES Key Wrap (RFC 3394).
    # Hết hạn thì xóa wrapped_dek: bản mã còn sót trong bản sao lưu cũng không giải mã được nữa.
    wrapped_dek: Mapped[bytes | None] = mapped_column(LargeBinary)
    kek_id: Mapped[str | None] = mapped_column(String(64))  # KEK nào đã bọc, để xoay khóa sau này


class EncryptedMapping(Base):
    __tablename__ = "encrypted_mappings"
    __table_args__ = (
        UniqueConstraint("session_id", "placeholder"),
        CheckConstraint("octet_length(nonce) = 12", name="nonce_96_bit"),
    )

    mapping_id: Mapped[uuid.UUID] = _uuid_pk()
    session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("anonymization_sessions.session_id", ondelete="CASCADE")
    )
    placeholder: Mapped[str] = mapped_column(String(128))
    entity_type: Mapped[str] = mapped_column(String(64))
    # AES-256-GCM (M1), dữ liệu liên kết (AAD) = session_id + placeholder: tráo bản ghi giữa các phiên là giải mã lỗi
    ciphertext: Mapped[bytes] = mapped_column(LargeBinary)
    nonce: Mapped[bytes] = mapped_column(LargeBinary)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (
        CheckConstraint("octet_length(hash) = 32", name="hash_32_byte"),
        CheckConstraint("prev_hash IS NULL OR octet_length(prev_hash) = 32", name="prev_hash_32_byte"),
    )

    log_id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.user_id"))
    dept_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("departments.dept_id"))
    action: Mapped[str] = mapped_column(String(50))
    # Chỉ thống kê số lượng theo loại, không bao giờ chứa giá trị gốc
    entity_counts_json: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    decision: Mapped[str | None] = mapped_column(String(50))
    created_at: Mapped[datetime] = _created_at()
    # Chuỗi HMAC-SHA256 (M3): hash_i = HMAC(K_audit, prev_hash ‖ nội dung bản ghi i); K_audit nằm ngoài CSDL
    prev_hash: Mapped[bytes | None] = mapped_column(LargeBinary)  # NULL ở bản ghi đầu tiên
    hash: Mapped[bytes] = mapped_column(LargeBinary, unique=True)
