"""Nhật ký kiểm toán (VL15: mỗi thao tác một dòng; M3: chuỗi HMAC-SHA256 chống sửa đổi).

Mỗi dòng chỉ chứa số lượng thực thể theo loại, không bao giờ chứa giá trị gốc hay mật khẩu.
    hash_i = HMAC-SHA256(K_audit, prev_hash ‖ nội dung dòng i)
Sửa hoặc xóa một dòng ở giữa thì verify_rows() báo đứt chuỗi từ dòng đó.

K_audit nằm ngoài CSDL: dẫn xuất từ KEK (tệp VIGUARD_KEK_FILE, 256 bit dạng hex) bằng HKDF-SHA256
với nhãn riêng, nên quản trị viên CSDL không tự tính lại được chuỗi. Thiếu KEK thì từ chối ghi (503):
hệ thống bảo mật không được chạy mà không có nhật ký.
Việc còn lại ở CK09: lưu giá trị băm cuối ra nơi độc lập, giao diện kiểm tra chuỗi.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Protocol

from fastapi import Depends, HTTPException
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from . import db

_LOCK_ID = 0x56494755  # khóa advisory của PostgreSQL: ghi nhật ký tuần tự để chuỗi không rẽ nhánh


@dataclass(frozen=True)
class AuditRecord:
    action: str
    user_id: uuid.UUID | None
    dept_id: uuid.UUID | None
    entity_counts: dict[str, int]
    decision: str | None
    created_at: datetime


def record_bytes(r: AuditRecord) -> bytes:
    """Dạng chuẩn để băm: JSON sắp khóa, không khoảng trắng."""
    return json.dumps(
        {
            "action": r.action,
            "user_id": str(r.user_id) if r.user_id else None,
            "dept_id": str(r.dept_id) if r.dept_id else None,
            "entity_counts": r.entity_counts,
            "decision": r.decision,
            "created_at": r.created_at.astimezone(timezone.utc).isoformat(timespec="microseconds"),
        },
        sort_keys=True, separators=(",", ":"), ensure_ascii=False,
    ).encode()


def chain_hash(key: bytes, prev_hash: bytes | None, r: AuditRecord) -> bytes:
    return hmac.new(key, (prev_hash or b"") + record_bytes(r), hashlib.sha256).digest()


def verify_rows(key: bytes, rows: list[tuple[AuditRecord, bytes | None, bytes]]) -> int | None:
    """rows = [(bản ghi, prev_hash, hash)] theo thứ tự ghi. Trả vị trí dòng đầu tiên bị đứt, None nếu nguyên vẹn."""
    prev = None
    for i, (r, prev_hash, h) in enumerate(rows):
        if prev_hash != prev or not hmac.compare_digest(h, chain_hash(key, prev, r)):
            return i
        prev = h
    return None


def audit_key() -> bytes:
    """K_audit = HKDF-SHA256(KEK, info="viguard-audit-v1") (RFC 5869, một khối 32 byte)."""
    path = os.environ.get("VIGUARD_KEK_FILE")
    try:
        kek = bytes.fromhex(open(path, encoding="ascii").read().strip()) if path else b""
    except (OSError, ValueError):
        kek = b""
    if len(kek) != 32:
        raise HTTPException(status_code=503, detail="Chưa cấu hình khóa KEK (VIGUARD_KEK_FILE) cho nhật ký kiểm toán")
    prk = hmac.new(b"viguard-hkdf-salt", kek, hashlib.sha256).digest()
    return hmac.new(prk, b"viguard-audit-v1\x01", hashlib.sha256).digest()


def counts_by_type(entities: list[Any]) -> dict[str, int]:
    out: dict[str, int] = {}
    for e in entities:
        out[e.type] = out.get(e.type, 0) + 1
    return dict(sorted(out.items()))


class AuditSink(Protocol):
    def write(self, record: AuditRecord) -> None: ...


class DbAuditSink:
    def __init__(self, session: Session) -> None:
        self.session = session

    def write(self, record: AuditRecord) -> None:
        from .models import AuditLog

        key = audit_key()
        self.session.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": _LOCK_ID})
        prev = self.session.scalars(select(AuditLog.hash).order_by(AuditLog.log_id.desc()).limit(1)).first()
        self.session.add(AuditLog(
            user_id=record.user_id, dept_id=record.dept_id, action=record.action,
            entity_counts_json=record.entity_counts, decision=record.decision, created_at=record.created_at,
            prev_hash=prev, hash=chain_hash(key, prev, record),
        ))
        self.session.flush()


def get_audit_sink(session: Session = Depends(db.get_session)) -> AuditSink:
    return DbAuditSink(session)


def new_record(action: str, user_id: uuid.UUID | None, dept_id: uuid.UUID | None,
               counts: dict[str, int] | None = None, decision: str | None = None) -> AuditRecord:
    return AuditRecord(action, user_id, dept_id, counts or {}, decision, datetime.now(timezone.utc))


def verify_db(session: Session) -> int | None:
    """Kiểm tra toàn bộ chuỗi trong CSDL; trả log_id của dòng đầu tiên bị đứt."""
    from .models import AuditLog

    key = audit_key()
    logs = session.scalars(select(AuditLog).order_by(AuditLog.log_id)).all()
    rows = [(AuditRecord(a.action, a.user_id, a.dept_id, a.entity_counts_json, a.decision, a.created_at),
             a.prev_hash, a.hash) for a in logs]
    i = verify_rows(key, rows)
    return None if i is None else logs[i].log_id
