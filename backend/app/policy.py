"""Chính sách theo phòng ban (việc VL13), theo Q6 = c, Q7 = b, D1 = a, D2 = g, D3 = c, H3 = a.

- Khi quét, chính sách lấy theo dept_id trong vé đăng nhập; nhân viên không chọn được chính sách khác.
- PolicyAdmin được gửi policy_id để quét thử, chỉ với chính sách của phòng mình (kể cả bản nháp).
- Chỉ PolicyAdmin của đúng phòng ban được xem, sửa. Ví dụ và tên nhãn có thể là bí mật của phòng:
  không ghi vào nhật ký kiểm toán (chỉ ghi rule_id, policy_id).
- D3 = c: mọi chỉnh sửa diễn ra trên **bản nháp**. Nhân viên vẫn dùng bản đang bật tới khi quản trị viên
  quét thử bản nháp và bấm "Áp dụng". Bản cũ giữ lại (không nháp, không đang bật) để truy vết.
- D1 = a: nhãn regex chạy bằng RE2; mẫu được biên dịch thử ngay khi lưu.
- D2 = g: ví dụ là từ khóa luôn bắt, khớp cả dạng không dấu nếu bật match_unaccented; khi lưu, hệ thống
  tự kiểm tra nhãn và trả cảnh báo (ví dụ ngắn dễ bắt nhầm, ví dụ không khớp mẫu regex...).
- H3 = a: mọi nhãn che như nhau; action_mode khác mặc định bị từ chối.
"""

from __future__ import annotations

import re
import unicodedata
import uuid
from dataclasses import dataclass, field, replace
from typing import Any, Protocol

from fastapi import Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from viguard_engine import compile_regex, detect, fold, keyword_key

from . import db

# Mã loại có sẵn của engine: nhãn tùy biến không được trùng, để không ghi đè nhận diện mặc định
BUILTIN_CODES = frozenset({"HO_TEN", "TO_CHUC", "DIA_CHI", "CCCD", "CMND", "SDT", "EMAIL", "MST", "STK", "SO_THE",
                           "HO_CHIEU", "BHXH", "BHYT", "DA_CHE"})
CODE_MAX = 40  # còn chỗ cho hậu tố _<số> trong mã giữ chỗ
MAX_RULES = 50
MAX_EXAMPLES = 2000      # mỗi nhãn (D2 = g: nhập hàng loạt)
EXAMPLE_MAX_LEN = 200
SHORT_UNACCENTED = 4     # ví dụ một từ, bỏ dấu còn từ chừng này ký tự trở xuống: dễ bắt nhầm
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
    match_unaccented: bool = True


@dataclass(frozen=True)
class DraftInfo:
    policy_id: uuid.UUID
    version: int


# Các trường của một nhãn (không gồm rule_id, policy_id): dùng khi sao chép nhãn sang bản nháp
RULE_FIELDS = ("code", "label_vi", "label_en", "rule_type", "regex_pattern", "threshold", "action_mode",
               "is_enabled", "examples", "match_unaccented")


def engine_policy(rules: list[RuleRecord]) -> dict[str, Any]:
    """Đổi nhãn đang bật sang định dạng chính sách của engine (viguard_engine.detect)."""
    on = [r for r in rules if r.is_enabled]
    return {
        "labels": [{"code": r.code, "prompt": r.label_en or r.label_vi, "threshold": r.threshold or 0.5}
                   for r in on if r.rule_type == "model"],
        "regex": [{"code": r.code, "pattern": r.regex_pattern} for r in on if r.rule_type == "regex"],
        "keywords": [{"code": r.code, "terms": r.examples, "fold": r.match_unaccented} for r in on if r.examples],
    }


# --- Kiểm tra khi lưu (D1, D2) ---

def clean_examples(examples: list[str]) -> list[str]:
    """Bỏ khoảng trắng thừa, chuẩn hóa NFC, bỏ trùng (giữ thứ tự). Báo ValueError nếu vượt giới hạn."""
    out, seen = [], set()
    for raw in examples:
        ex = " ".join(unicodedata.normalize("NFC", raw).split())
        if not ex or ex in seen:
            continue
        if len(ex) > EXAMPLE_MAX_LEN:
            raise ValueError(f"Mỗi ví dụ tối đa {EXAMPLE_MAX_LEN} ký tự")
        if not keyword_key(ex, False):
            raise ValueError("Ví dụ phải có ít nhất một chữ cái hoặc chữ số")
        seen.add(ex)
        out.append(ex)
    if len(out) > MAX_EXAMPLES:
        raise ValueError(f"Mỗi nhãn tối đa {MAX_EXAMPLES} ví dụ")
    return out


def validate_rule(r: RuleRecord) -> list[str]:
    """Kiểm tra một nhãn trước khi lưu. ValueError: không lưu được. Trả về danh sách cảnh báo (vẫn lưu).

    Cảnh báo có thể nhắc lại ví dụ: chỉ PolicyAdmin của phòng (người được xem ví dụ) nhận được.
    """
    if r.action_mode != "reversible":
        raise ValueError("Chế độ xử lý theo nhãn không dùng ở Vòng Loại: mọi nhãn che như nhau (H3)")
    if r.rule_type == "regex":
        if not r.regex_pattern:
            raise ValueError("Nhãn regex cần có mẫu (regex_pattern)")
        compile_regex(r.regex_pattern)  # D1: mẫu sai, cú pháp RE2 không hỗ trợ, khớp chuỗi rỗng -> ValueError
    elif r.regex_pattern:
        raise ValueError("regex_pattern chỉ dùng cho nhãn loại regex")

    warnings = []
    if r.rule_type == "model" and not r.examples:
        warnings.append("Nhãn mô hình chưa có ví dụ: chỉ bắt được khi có mô hình GLiNER và có thể bỏ sót. "
                        "Thêm ví dụ để những giá trị đã biết luôn bị bắt.")
    if r.match_unaccented:
        short = [ex for ex in r.examples if len(fold(ex).split()) == 1 and len(fold(ex)) <= SHORT_UNACCENTED]
        if short:
            warnings.append(f"Ví dụ ngắn dễ bắt nhầm khi khớp không dấu: {', '.join(short[:10])}. "
                            "Cân nhắc tắt khớp không dấu cho nhãn này.")
    if r.rule_type == "regex" and r.examples:
        pattern = compile_regex(r.regex_pattern)
        miss = [ex for ex in r.examples if not pattern.fullmatch(ex)]
        if miss:
            warnings.append(f"Ví dụ không khớp mẫu regex (vẫn được bắt nhờ danh sách ví dụ): {', '.join(miss[:10])}")
    # Tự kiểm tra (D2): quét từng ví dụ bằng chính nhãn này, không dùng mô hình
    if r.examples:
        pol = engine_policy([replace(r, is_enabled=True)])
        pol["labels"] = []
        missed = [ex for ex in r.examples if not _covered(ex, r.code, pol)]
        if missed:
            warnings.append(f"Nhãn không tự bắt được các ví dụ: {', '.join(missed[:10])}")
    return warnings


def _covered(example: str, code: str, pol: dict[str, Any]) -> bool:
    words = list(re.finditer(r"\w+", example))
    hits = [e for e in detect(example, pol) if e.type == code]
    return any(e.start <= words[0].start() and e.end >= words[-1].end() for e in hits)


# --- Nơi lưu ---

class PolicyStore(Protocol):
    def active_rules(self, dept_id: uuid.UUID) -> list[RuleRecord]: ...
    def policy_dept(self, policy_id: uuid.UUID) -> uuid.UUID | None: ...
    def policy_rules(self, policy_id: uuid.UUID) -> list[RuleRecord]: ...
    def get_draft(self, dept_id: uuid.UUID) -> DraftInfo | None: ...
    def ensure_draft(self, dept_id: uuid.UUID, created_by: uuid.UUID) -> tuple[DraftInfo, bool]: ...
    def create_rule(self, dept_id: uuid.UUID, created_by: uuid.UUID, data: dict[str, Any]) -> RuleRecord: ...
    def draft_rule(self, dept_id: uuid.UUID, rule_id: uuid.UUID) -> RuleRecord | None: ...
    def update_rule(self, dept_id: uuid.UUID, rule_id: uuid.UUID, changes: dict[str, Any]) -> RuleRecord | None: ...
    def delete_rule(self, dept_id: uuid.UUID, rule_id: uuid.UUID) -> bool: ...
    def apply_draft(self, dept_id: uuid.UUID) -> DraftInfo | None: ...
    def discard_draft(self, dept_id: uuid.UUID) -> bool: ...


def _record(r: Any) -> RuleRecord:
    return RuleRecord(r.rule_id, r.policy_id, r.code, r.label_vi, r.label_en, r.rule_type, r.regex_pattern,
                      r.threshold, r.action_mode, r.is_enabled, list(r.examples or []), bool(r.match_unaccented))


class DbPolicyStore:
    def __init__(self, session: Session) -> None:
        self.session = session

    def _policy(self, dept_id: uuid.UUID, *, draft: bool, lock: bool = False):
        from .models import Policy

        q = select(Policy).where(Policy.dept_id == dept_id, Policy.is_draft if draft else Policy.is_active)
        return self.session.scalars(q.with_for_update() if lock else q).first()

    def active_rules(self, dept_id: uuid.UUID) -> list[RuleRecord]:
        p = self._policy(dept_id, draft=False)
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

    def get_draft(self, dept_id: uuid.UUID) -> DraftInfo | None:
        p = self._policy(dept_id, draft=True)
        return DraftInfo(p.policy_id, p.version) if p else None

    def ensure_draft(self, dept_id: uuid.UUID, created_by: uuid.UUID) -> tuple[DraftInfo, bool]:
        """Trả bản nháp đang có, hoặc tạo bản nháp mới chép toàn bộ nhãn của bản đang bật."""
        from .models import Policy, PolicyRule

        if (d := self.get_draft(dept_id)) is not None:
            return d, False
        version = self.session.scalar(select(func.coalesce(func.max(Policy.version), 0))
                                      .where(Policy.dept_id == dept_id)) + 1
        p = Policy(dept_id=dept_id, version=version, is_active=False, is_draft=True, created_by=created_by)
        try:
            with self.session.begin_nested():  # hai quản trị viên cùng tạo nháp: một người thắng, người kia dùng lại
                self.session.add(p)
                self.session.flush()
        except IntegrityError:
            return self.get_draft(dept_id), False
        for r in self.active_rules(dept_id):
            self.session.add(PolicyRule(policy_id=p.policy_id, **{k: getattr(r, k) for k in RULE_FIELDS}))
        self.session.flush()
        return DraftInfo(p.policy_id, p.version), True

    def create_rule(self, dept_id: uuid.UUID, created_by: uuid.UUID, data: dict[str, Any]) -> RuleRecord:
        from .models import PolicyRule

        draft, _ = self.ensure_draft(dept_id, created_by)
        n = self.session.scalar(select(func.count()).select_from(PolicyRule)
                                .where(PolicyRule.policy_id == draft.policy_id))
        if n >= MAX_RULES:
            raise ValueError(f"Mỗi phòng ban tối đa {MAX_RULES} nhãn")
        rule = PolicyRule(policy_id=draft.policy_id, **data)
        try:
            with self.session.begin_nested():  # trùng mã: chỉ hủy phần này, giữ phiên để trả 409
                self.session.add(rule)
        except IntegrityError:
            raise DuplicateCode(data["code"]) from None
        return _record(rule)

    def _draft_row(self, dept_id: uuid.UUID, rule_id: uuid.UUID):
        from .models import PolicyRule

        d = self.get_draft(dept_id)
        rule = self.session.get(PolicyRule, rule_id)
        return rule if d and rule and rule.policy_id == d.policy_id else None

    def draft_rule(self, dept_id: uuid.UUID, rule_id: uuid.UUID) -> RuleRecord | None:
        rule = self._draft_row(dept_id, rule_id)
        return _record(rule) if rule else None

    def update_rule(self, dept_id: uuid.UUID, rule_id: uuid.UUID, changes: dict[str, Any]) -> RuleRecord | None:
        rule = self._draft_row(dept_id, rule_id)
        if rule is None:
            return None
        for k, v in changes.items():
            setattr(rule, k, v)
        self.session.flush()
        return _record(rule)

    def delete_rule(self, dept_id: uuid.UUID, rule_id: uuid.UUID) -> bool:
        rule = self._draft_row(dept_id, rule_id)
        if rule is None:
            return False
        self.session.delete(rule)
        self.session.flush()
        return True

    def apply_draft(self, dept_id: uuid.UUID) -> DraftInfo | None:
        """Bản nháp thành bản đang bật, bản đang bật thành bản cũ, trong cùng một giao dịch."""
        draft = self._policy(dept_id, draft=True, lock=True)
        if draft is None:
            return None
        if (active := self._policy(dept_id, draft=False, lock=True)) is not None:
            active.is_active = False
            self.session.flush()  # chỉ một bản đang bật mỗi phòng (chỉ mục duy nhất)
        draft.is_draft, draft.is_active = False, True
        self.session.flush()
        return DraftInfo(draft.policy_id, draft.version)

    def discard_draft(self, dept_id: uuid.UUID) -> bool:
        draft = self._policy(dept_id, draft=True, lock=True)
        if draft is None:
            return False
        self.session.delete(draft)  # nhãn của bản nháp bị xóa theo (ON DELETE CASCADE)
        self.session.flush()
        return True


def get_policy_store(session: Session = Depends(db.get_session)) -> PolicyStore:
    return DbPolicyStore(session)


# --- Phân quyền ---

FORBIDDEN = HTTPException(status_code=403, detail="Không có quyền với chính sách này")


def require_policy_admin(user: Any, dept_id: uuid.UUID) -> None:
    if user.role != "PolicyAdmin" or user.dept_id != dept_id:
        raise FORBIDDEN


def rules_for_scan(user: Any, policy_id: str | None, store: PolicyStore) -> tuple[list[RuleRecord], bool]:
    """Q6 = c. Trả (nhãn áp dụng, có phải quét thử không). Quét thử được cả bản nháp của phòng mình (D3 = c)."""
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
