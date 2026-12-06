"""Chính sách theo phòng ban (việc VL13), theo quyết định Q6 = c và Q7 = b.

- Khi quét, chính sách lấy theo dept_id trong vé đăng nhập; nhân viên không chọn được chính sách khác.
- PolicyAdmin được gửi policy_id để quét thử, chỉ với chính sách của phòng mình.
- Chỉ PolicyAdmin của đúng phòng ban được xem, thêm, sửa nhãn. Ví dụ và tên nhãn có thể là bí mật
  của phòng: không ghi vào nhật ký kiểm toán (chỉ ghi rule_id).
- Đọc chính sách từ CSDL mỗi lần quét, nên sửa xong là áp dụng ngay.

Chưa làm, chờ chốt docs/phuong-an-vl13.md: nhãn regex (D1), ví dụ làm từ khóa (D2), che xóa theo nhãn (D4).
Tới khi chốt, API từ chối các lựa chọn đó thay vì nhận rồi lặng lẽ bỏ qua.
"""

from __future__ import annotations

import re
import unicodedata
import uuid
from dataclasses import dataclass, field
from typing import Any, Protocol

from fastapi import Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import db

# Mã loại có sẵn của engine: nhãn tùy biến không được trùng, để không ghi đè nhận diện mặc định
BUILTIN_CODES = frozenset({"HO_TEN", "TO_CHUC", "DIA_CHI", "CCCD", "CMND", "SDT", "EMAIL", "MST", "STK", "SO_THE",
                           "DA_CHE"})
CODE_MAX = 40  # còn chỗ cho hậu tố _<số> trong mã giữ chỗ
MAX_RULES = 50
_CODE_RE = re.compile(r"^[A-Z][A-Z0-9_]*$")


class DuplicateCode(Exception):
    pass


def make_code(label_vi: str) -> str:
    """Q7 = b: bỏ dấu, viết hoa, ký tự khác chữ số thành "_", giữ chữ số. "Mã dự án 2026" -> MA_DU_AN_2026."""
    s = unicodedata.normalize("NFD", label_vi.replace("đ", "d").replace("Đ", "D"))
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"[^A-Za-z0-9]+", "_", s).upper()
    s = re.sub(r"^[0-9_]+", "", s)[:CODE_MAX].strip("_")  # mã phải bắt đầu bằng chữ
    if not s:
        raise ValueError("Tên nhãn phải có ít nhất một chữ cái")
    return s


def check_code(code: str) -> str:
    if not (_CODE_RE.match(code) and len(code) <= CODE_MAX):
        raise ValueError(f"Mã nhãn chỉ gồm chữ in hoa, chữ số, dấu gạch dưới, bắt đầu bằng chữ, tối đa {CODE_MAX} ký tự")
    if code in BUILTIN_CODES:
        raise ValueError(f"Mã {code} trùng loại có sẵn của hệ thống")
    return code


@dataclass(frozen=True)
class RuleRecord:
    rule_id: uuid.UUID
    policy_id: uuid.UUID
    code: str
    label_vi: str
    label_en: str | None = None
    rule_type: str = "model"
    regex_pattern: str | None = None
    threshold: float | None = None
    action_mode: str = "reversible"
    is_enabled: bool = True
    examples: list[str] = field(default_factory=list)


def engine_policy(rules: list[RuleRecord]) -> dict[str, Any]:
    """Đổi nhãn đang bật sang định dạng chính sách của engine (viguard_engine.detect)."""
    labels = [{"code": r.code, "prompt": r.label_en or r.label_vi, "threshold": r.threshold or 0.5}
              for r in rules if r.is_enabled and r.rule_type == "model"]
    return {"labels": labels}


class PolicyStore(Protocol):
    def active_rules(self, dept_id: uuid.UUID) -> list[RuleRecord]: ...
    def policy_dept(self, policy_id: uuid.UUID) -> uuid.UUID | None: ...
    def policy_rules(self, policy_id: uuid.UUID) -> list[RuleRecord]: ...
    def create_rule(self, dept_id: uuid.UUID, created_by: uuid.UUID, data: dict[str, Any]) -> RuleRecord: ...
    def update_rule(self, dept_id: uuid.UUID, rule_id: uuid.UUID, changes: dict[str, Any]) -> RuleRecord | None: ...


def _record(r: Any) -> RuleRecord:
    return RuleRecord(r.rule_id, r.policy_id, r.code, r.label_vi, r.label_en, r.rule_type, r.regex_pattern,
                      r.threshold, r.action_mode, r.is_enabled, list(r.examples or []))


class DbPolicyStore:
    def __init__(self, session: Session) -> None:
        self.session = session

    def _active_policy(self, dept_id: uuid.UUID):
        from .models import Policy

        return self.session.scalars(select(Policy).where(Policy.dept_id == dept_id, Policy.is_active)).first()

    def active_rules(self, dept_id: uuid.UUID) -> list[RuleRecord]:
        p = self._active_policy(dept_id)
        return self.policy_rules(p.policy_id) if p else []

    def policy_dept(self, policy_id: uuid.UUID) -> uuid.UUID | None:
        from .models import Policy

        p = self.session.get(Policy, policy_id)
        return p.dept_id if p else None

    def policy_rules(self, policy_id: uuid.UUID) -> list[RuleRecord]:
        from .models import PolicyRule

        rows = self.session.scalars(select(PolicyRule).where(PolicyRule.policy_id == policy_id)
                                    .order_by(PolicyRule.code)).all()
        return [_record(r) for r in rows]

    def create_rule(self, dept_id: uuid.UUID, created_by: uuid.UUID, data: dict[str, Any]) -> RuleRecord:
        from .models import Policy, PolicyRule

        p = self._active_policy(dept_id)
        if p is None:
            version = self.session.scalar(select(func.coalesce(func.max(Policy.version), 0))
                                          .where(Policy.dept_id == dept_id)) + 1
            p = Policy(dept_id=dept_id, version=version, is_active=True, created_by=created_by)
            self.session.add(p)
            self.session.flush()
        n = self.session.scalar(select(func.count()).select_from(PolicyRule).where(PolicyRule.policy_id == p.policy_id))
        if n >= MAX_RULES:
            raise ValueError(f"Mỗi phòng ban tối đa {MAX_RULES} nhãn")
        rule = PolicyRule(policy_id=p.policy_id, **data)
        try:
            with self.session.begin_nested():  # trùng mã: chỉ hủy phần này, giữ phiên để trả 409
                self.session.add(rule)
        except IntegrityError:
            raise DuplicateCode(data["code"]) from None
        return _record(rule)

    def update_rule(self, dept_id: uuid.UUID, rule_id: uuid.UUID, changes: dict[str, Any]) -> RuleRecord | None:
        from .models import PolicyRule

        p = self._active_policy(dept_id)
        rule = self.session.get(PolicyRule, rule_id)
        if p is None or rule is None or rule.policy_id != p.policy_id:
            return None
        for k, v in changes.items():
            setattr(rule, k, v)
        self.session.flush()
        return _record(rule)


def get_policy_store(session: Session = Depends(db.get_session)) -> PolicyStore:
    return DbPolicyStore(session)


# --- Phân quyền ---

FORBIDDEN = HTTPException(status_code=403, detail="Không có quyền với chính sách này")


def require_policy_admin(user: Any, dept_id: uuid.UUID) -> None:
    if user.role != "PolicyAdmin" or user.dept_id != dept_id:
        raise FORBIDDEN


def rules_for_scan(user: Any, policy_id: str | None, store: PolicyStore) -> tuple[list[RuleRecord], bool]:
    """Q6 = c. Trả (nhãn áp dụng, có phải quét thử không)."""
    if policy_id is None:
        return (store.active_rules(user.dept_id) if user.dept_id else []), False
    try:
        pid = uuid.UUID(policy_id)
    except ValueError:
        raise FORBIDDEN from None
    # Nhân viên gửi policy_id, hay PolicyAdmin gửi chính sách phòng khác: cùng một lỗi, không lộ chính sách có tồn tại
    if user.role != "PolicyAdmin" or user.dept_id is None or store.policy_dept(pid) != user.dept_id:
        raise FORBIDDEN
    return store.policy_rules(pid), True
