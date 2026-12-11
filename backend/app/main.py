"""ViGuard backend (module M4) – bản khung.

Các endpoint bám theo docs/openapi.yaml để giao diện (M7) và tiện ích (M8)
tích hợp được ngay. Theo Q14 (hướng A) và H2 = a (docs/phuong-an-huong-a.md), Vòng Loại che một chiều:
khôi phục tắt mặc định (VIGUARD_ENABLE_RESTORE), khi tắt thì không có /api/restore và không lưu bảng ánh xạ.
Các việc còn lại:
  - VL05: PostgreSQL (lược đồ và kết nối ở app/db.py, app/models.py)
  - VL13 (phần lõi đã làm, app/policy.py): chính sách theo phòng ban; CK13: phiên bản, bản nháp
  - VL15 (đã làm, app/auth.py, app/audit.py): đăng nhập JWT, mọi API cần vé, mỗi thao tác một dòng nhật ký
  - CK01, CK05, CK09: phân quyền đầy đủ và refresh token, mã hóa phong bì, giao diện kiểm tra chuỗi băm
  - CK11: LLM Gateway /v1/chat/completions
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import logging
import os
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from functools import partial
from typing import Annotated, Any, AsyncIterator, Literal
from urllib.parse import quote

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, Field, StringConstraints, TypeAdapter, ValidationError
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartParser

from viguard_engine import Entity as EngineEntity
from viguard_engine import DocxRejected, EntitySource, Mode, anonymize, detect, mask_docx, normalize, read_docx, restore
from viguard_engine.document import DocumentRejected, file_kind
from viguard_engine.label_tuning import candidate_prompts, rank_label_prompts
from viguard_engine.pattern_induction import induce_pattern

from . import auth, db, policy
from .file_documents import sessions as file_sessions, read_file, export_file, policy_hash
from .audit import AuditSink, counts_by_type, get_audit_sink, new_record
from .auth import CurrentUser, UserStore, current_user, get_user_store
from .policy import PolicyStore, get_policy_store
from .loc_nhieu import loc_goi_y, loc_thuc_the

log = logging.getLogger("viguard")


def _load_model() -> Any | None:
    """Nạp mô hình NER một lần khi khởi động (VL10). Không đặt VIGUARD_GLINER_PATH thì chỉ chạy regex.

    Chạy không mạng cần thêm HF_HUB_CACHE=<mo-hinh>/hf-cache và HF_HUB_OFFLINE=1 (docs/tai-nguyen.md).
    Đã đặt đường dẫn mà nạp lỗi thì dừng khởi động luôn, để không lặng lẽ chạy thiếu mô hình.
    """
    path = os.environ.get("VIGUARD_GLINER_PATH")
    if not path:
        log.warning("Chưa đặt VIGUARD_GLINER_PATH: chỉ nhận diện bằng regex, chưa có họ tên/tổ chức/địa chỉ")
        return None
    from viguard_engine import GlinerModel

    model = GlinerModel(path)
    log.info("Đã nạp mô hình %s", model.name)
    return model


def _load_second(hybrid: bool) -> Any | None:
    """Nạp OpenMed, nguồn thứ ba của kiến trúc lai (Q17). Chỉ nạp khi lai bật; lai tắt (đường dự phòng) thì bỏ qua để đỡ RAM.

    Đã đặt đường dẫn mà nạp lỗi thì dừng khởi động.
    """
    path = os.environ.get("VIGUARD_SECOND_DETECTOR_PATH")
    if not path:
        return None
    if not hybrid:
        log.info("VIGUARD_HYBRID tắt: bỏ qua VIGUARD_SECOND_DETECTOR_PATH, không nạp OpenMed")
        return None
    from viguard_engine import TokenClassifierModel

    model = TokenClassifierModel(path)
    log.info("Đã nạp OpenMed %s (nguồn thứ ba của kiến trúc lai)", model.name)
    return model


def second_min_score_from_env() -> float:
    """Ngưỡng điểm của OpenMed trong kiến trúc lai (VIGUARD_SECOND_MIN_SCORE), mặc định 0,5 như engine. Giá trị lạ thì dừng khởi động."""
    from viguard_engine.second_detector import DEFAULT_MIN_SCORE

    raw = os.environ.get("VIGUARD_SECOND_MIN_SCORE", "").strip()
    if not raw:
        return DEFAULT_MIN_SCORE
    try:
        value = float(raw)
    except ValueError:
        value = float("nan")
    if not 0.0 < value <= 1.0:
        raise RuntimeError("VIGUARD_SECOND_MIN_SCORE phải là số trong khoảng (0, 1], ví dụ 0.75")
    return value


_TRUE, _FALSE = {"1", "true", "yes", "on"}, {"", "0", "false", "no", "off"}


def hybrid_from_env() -> bool:
    """Kiến trúc nhận diện lai (Q17, VIGUARD_HYBRID), mặc định BẬT từ CK07f.

    Không đặt hoặc để rỗng: bật. 0/false/no/off: tắt (đường dự phòng, chỉ detect(), không có chỗ cần duyệt).
    Bật thì bắt buộc có VIGUARD_SECOND_DETECTOR_PATH (OpenMed là nguồn thứ ba của kiến trúc lai).
    Giá trị không nhận ra hoặc thiếu OpenMed thì dừng khởi động, không lặng lẽ chạy luồng khác.
    """
    raw = os.environ.get("VIGUARD_HYBRID", "").strip().lower()
    if raw in _FALSE - {""}:
        return False
    if raw != "" and raw not in _TRUE:
        raise RuntimeError("VIGUARD_HYBRID chỉ nhận true/false (hoặc 1/0, yes/no, on/off); bỏ trống là bật")
    if not os.environ.get("VIGUARD_SECOND_DETECTOR_PATH", "").strip():
        raise RuntimeError("Kiến trúc lai (mặc định) cần mô hình OpenMed: đặt VIGUARD_SECOND_DETECTOR_PATH tới thư mục mô hình, "
                           "hoặc đặt VIGUARD_HYBRID=0 để chạy đường dự phòng (chỉ luật và GLiNER, không có chỗ cần duyệt)")
    return True


def candidate_floor_from_env() -> float:
    """Sàn điểm ứng viên GLiNER của kiến trúc lai (VIGUARD_CANDIDATE_FLOOR), mặc định 0,30. Giá trị lạ thì dừng khởi động."""
    raw = os.environ.get("VIGUARD_CANDIDATE_FLOOR", "").strip()
    if not raw:
        return 0.30
    try:
        value = float(raw)
    except ValueError:
        value = float("nan")
    if not 0.0 < value <= 1.0:
        raise RuntimeError("VIGUARD_CANDIDATE_FLOOR phải là số trong khoảng (0, 1], ví dụ 0.30")
    return value


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Kiểm tra cấu hình trước khi nạp mô hình nặng để lỗi cấu hình dừng khởi động ngay
    app.state.hybrid = hybrid_from_env()
    app.state.candidate_floor = candidate_floor_from_env()
    app.state.model = await run_in_threadpool(_load_model)
    app.state.second = await run_in_threadpool(_load_second, app.state.hybrid)
    app.state.second_min_score = second_min_score_from_env()
    yield


app = FastAPI(title="ViGuard API", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],  # Vite dev server của web/
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition", "X-ViGuard-So-Thuc-The", "X-ViGuard-Canh-Bao"],
)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    """Lỗi 422 mặc định của FastAPI chép nguyên giá trị đã gửi vào trường `input`: với /api/scan đó là
    văn bản chứa dữ liệu cá nhân, với đăng nhập là mật khẩu (lỗi L1, nhật ký 06/12/2026).
    Chỉ trả vị trí và loại lỗi, không bao giờ trả lại dữ liệu người dùng gửi lên."""
    detail = [{"type": e.get("type"), "loc": list(e.get("loc", ())), "msg": e.get("msg")} for e in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": detail})

def restore_enabled_from_env() -> bool:
    """Đọc VIGUARD_ENABLE_RESTORE (H2 = a). Mặc định tắt: Vòng Loại không khôi phục (Q14).

    Giá trị không nhận ra thì dừng khởi động: gõ sai (ví dụ "ture") không được lặng lẽ thành bật hay tắt.
    """
    raw = os.environ.get("VIGUARD_ENABLE_RESTORE", "").strip().lower()
    if raw in _TRUE:
        return True
    if raw in _FALSE:
        return False
    raise RuntimeError("VIGUARD_ENABLE_RESTORE chỉ nhận true/false (hoặc 1/0, yes/no, on/off)")


# Đọc một lần khi khởi động. Tắt: /api/restore không được đăng ký, /api/anonymize không lưu giá trị gốc;
# bảng ánh xạ chỉ tồn tại trong lúc xử lý một yêu cầu. Bật lại khi làm tiện ích Chrome (CK08).
RESTORE_ENABLED = restore_enabled_from_env()

TTL = timedelta(hours=24)
# Chỉ dùng khi RESTORE_ENABLED. phiên -> (bảng ánh xạ, hạn dùng, user_id chủ phiên); chỉ chủ phiên được khôi phục.
# TODO(CK05): thay bằng bảng Encrypted_Mappings, mã hóa AES-256-GCM theo khóa phiên
_SESSIONS: dict[str, tuple[dict[str, str], datetime, uuid.UUID]] = {}


class LoginUser(BaseModel):
    id: uuid.UUID
    username: str
    role: str
    dept_id: uuid.UUID | None


class LoginResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int = Field(description="Số giây vé còn hiệu lực")
    user: LoginUser


class RuleIn(BaseModel):
    """Nhãn bí mật tùy biến. Lưu ý: mã nhãn nằm trong mã giữ chỗ của bản che ([MA_DU_AN_1]),
    nên đặt tên chung ("Mã dự án mật"), không đặt tên riêng của dự án."""

    label_vi: str = Field(min_length=1, max_length=200, examples=["Mã dự án mật"])
    label_en: str | None = Field(default=None, max_length=200, examples=["project code"])
    code: str | None = Field(default=None, description="Bỏ trống để sinh từ label_vi (Q7)")
    rule_type: Literal["model", "regex"] = "model"
    regex_pattern: str | None = Field(default=None, max_length=500)
    threshold: float | None = Field(default=None, gt=0, le=1)
    examples: list[str] = Field(default_factory=list, max_length=policy.MAX_EXAMPLES,
                                description="Từ khóa luôn bắt (D2); nhập hàng loạt tối đa 2000")
    match_unaccented: bool = Field(default=True, description="Khớp cả dạng bỏ dấu của ví dụ (D2 = g)")
    action_mode: Literal["reversible", "redact"] = "reversible"
    is_enabled: bool = True


class RuleUpdate(BaseModel):
    """Mã nhãn không sửa được."""

    label_vi: str | None = Field(default=None, min_length=1, max_length=200)
    label_en: str | None = Field(default=None, max_length=200)
    rule_type: Literal["model", "regex"] | None = None
    regex_pattern: str | None = Field(default=None, max_length=500)
    threshold: float | None = Field(default=None, gt=0, le=1)
    examples: list[str] | None = Field(default=None, max_length=policy.MAX_EXAMPLES)
    match_unaccented: bool | None = None
    action_mode: Literal["reversible", "redact"] | None = None
    is_enabled: bool | None = None


class RuleOut(BaseModel):
    rule_id: uuid.UUID
    policy_id: uuid.UUID
    code: str
    label_vi: str
    label_en: str | None
    rule_type: str
    regex_pattern: str | None
    threshold: float | None
    examples: list[str]
    match_unaccented: bool
    action_mode: str
    is_enabled: bool


class RuleSaved(RuleOut):
    warnings: list[str] = Field(default_factory=list, description="Kết quả tự kiểm tra nhãn khi lưu (D2)")


class LabelPromptRequest(BaseModel):
    """W3: ví dụ và tài liệu mẫu để thử các cách đặt tên nhãn cho mô hình. Chỉ xử lý trong RAM, không lưu."""
    name: str = Field(min_length=1, max_length=100, description="Tên nhãn, ví dụ: Mã dự án")
    description: str | None = Field(None, max_length=200)
    candidates: list[Annotated[str, StringConstraints(min_length=2, max_length=80)]] = Field(
        default_factory=list, max_length=5, description="Cách đặt tên quản trị viên muốn thử thêm (nằm ngay sau tên nhãn)")
    examples: list[Annotated[str, StringConstraints(min_length=1, max_length=200)]] = Field(min_length=1, max_length=50)
    texts: list[Annotated[str, StringConstraints(max_length=200_000)]] = Field(min_length=1, max_length=5,
                                                                               description="Tài liệu mẫu có chứa các ví dụ")
    negatives: list[Annotated[str, StringConstraints(max_length=200_000)]] = Field(
        default_factory=list, max_length=5, description="Tài liệu không chứa bí mật nào, để đo báo nhầm")
    threshold: float = Field(0.5, ge=0.1, le=0.95)


class LabelPromptRow(BaseModel):
    prompt: str
    found: int
    total: int
    recall: float
    precision_estimate: float
    f2: float
    false_positives_on_negatives: int
    extra_in_positive: int


class LabelPromptResponse(BaseModel):
    ranking: list[LabelPromptRow]
    best: str | None
    warnings: list[str]


class LabelNamesResponse(BaseModel):
    candidates: list[str]


class RegexSuggestRequest(BaseModel):
    """P1: ví dụ (và tài liệu âm tùy chọn) để sinh mẫu regex. Chỉ xử lý trong RAM, không lưu."""
    examples: list[Annotated[str, StringConstraints(min_length=1, max_length=200)]] = Field(min_length=1, max_length=50)
    negatives: list[Annotated[str, StringConstraints(max_length=200_000)]] = Field(
        default_factory=list, max_length=5, description="Tài liệu không chứa bí mật nào, để thấy mẫu bắt nhầm gì")


class RegexSuggestResponse(BaseModel):
    pattern: str
    shapes: int
    examples: int
    negative_count: int
    negative_matches: list[str]
    warnings: list[str]


class DraftOut(BaseModel):
    policy_id: uuid.UUID = Field(description="Gửi làm policy_id của /api/scan để quét thử bản nháp")
    version: int
    rules: list[RuleOut]


class PolicyVersion(BaseModel):
    policy_id: uuid.UUID
    version: int


class Entity(BaseModel):
    start: int
    end: int
    type: str
    text: str
    score: float = 1.0
    source: Literal["regex", "gliner", "ner", "dictionary", "user", "openmed"] = "regex"
    flags: list[Literal["dong_thuan", "xung_dot"]] = Field(
        default_factory=list, max_length=4, description="Cờ của kiến trúc lai, chỉ để hiển thị: dong_thuan, xung_dot")


class ScanRequest(BaseModel):
    text: str
    policy_id: str | None = None


class Suspect(BaseModel):
    """Chỗ cần xem lại: còn sót hoặc mới che một phần. Chưa che: người duyệt quyết định."""

    start: int
    end: int
    type: str
    text: str
    score: float
    reason: Literal["sot", "che_mot_phan"] = Field(description="sot: chưa thực thể nào phủ; che_mot_phan: thực thể hiện có chỉ phủ một phần")
    covered: float = Field(description="Tỉ lệ ký tự đã nằm trong thực thể hiện có")
    source: Literal["gliner", "openmed"] = Field("openmed", description="Mô hình đề xuất chỗ này")


class ScanResponse(BaseModel):
    text: str = Field(description="Văn bản đã chuẩn hóa NFC; vị trí thực thể tính trên chuỗi này")
    entities: list[Entity]
    suspects: list[Suspect] = Field(default_factory=list, description="Chỗ cần bạn xem lại, chưa che (kiến trúc lai; rỗng khi VIGUARD_HYBRID=0)")


class AnonymizeRequest(BaseModel):
    text: str
    mode: Literal["reversible", "redact"] = "reversible"
    entities: list[Entity] | None = Field(
        default=None, description="Danh sách đã được người dùng chỉnh; bỏ trống để hệ thống tự quét"
    )
    policy_id: str | None = None


class AnonymizeResponse(BaseModel):
    session_id: str | None
    text: str
    entities: list[Entity]
    expires_at: datetime | None


class RestoreRequest(BaseModel):
    session_id: str
    text: str


class RestoreResponse(BaseModel):
    text: str
    unresolved: list[str]


def _to_api(e: EngineEntity) -> Entity:
    return Entity(start=e.start, end=e.end, type=e.type, text=e.text, score=e.score, source=e.source.value,
                  flags=list(e.flags))


def _to_engine(e: Entity) -> EngineEntity:
    return EngineEntity(e.start, e.end, e.type, e.text, e.score, EntitySource(e.source), tuple(e.flags))


def _run_detect(text: str, pol: dict[str, Any]):
    """Đồng bộ (chạy trong threadpool). Bật VIGUARD_HYBRID: HybridResult của detect_hybrid; tắt: danh sách của detect()."""
    model = getattr(app.state, "model", None)
    if not getattr(app.state, "hybrid", False):
        return detect(text, pol, model)
    from viguard_engine import detect_hybrid

    return detect_hybrid(text, pol, model, getattr(app.state, "second", None),
                         candidate_floor=getattr(app.state, "candidate_floor", 0.30),
                         second_min_score=getattr(app.state, "second_min_score", None))


def _auto_entities(text: str, pol: dict[str, Any]) -> list[EngineEntity]:
    """Tập tự che khi hệ thống tự nhận diện (client không gửi entities): khi bật lai là tập tự che của detect_hybrid."""
    result = _run_detect(text, pol)
    return loc_thuc_the(result.entities if getattr(app.state, "hybrid", False) else result, text)


async def _detect(text: str, rules: list[policy.RuleRecord]) -> list[EngineEntity]:
    """Chạy trong threadpool: suy luận nặng CPU không được chặn vòng lặp sự kiện (VL10)."""
    return await run_in_threadpool(_auto_entities, text, policy.engine_policy(rules))


def _to_suspect(x: Any) -> Suspect:
    return Suspect(start=x.start, end=x.end, type=x.type, text=x.text, score=x.score, reason=x.reason,
                   covered=x.covered, source=x.source)


async def _analyze(text: str, rules: list[policy.RuleRecord]) -> tuple[list[EngineEntity], list[Suspect]]:
    """Thực thể đã che và chỗ cần xem lại của một văn bản. Bật VIGUARD_HYBRID (mặc định): một lần detect_hybrid.
    Tắt (đường dự phòng): chỉ detect(), không có chỗ cần xem lại."""
    result = await run_in_threadpool(_run_detect, text, policy.engine_policy(rules))
    if not getattr(app.state, "hybrid", False):
        return loc_thuc_the(result, text), []
    return loc_thuc_the(result.entities, text), loc_goi_y([_to_suspect(x) for x in result.suspects], text)


async def _rules(user: CurrentUser, policy_id: str | None, store: PolicyStore) -> tuple[list[policy.RuleRecord], str | None]:
    """Chính sách áp dụng (Q6 = c) và giá trị cột decision của nhật ký ("thu_chinh_sach" khi quét thử)."""
    rules, trial = await run_in_threadpool(policy.rules_for_scan, user, policy_id, store)
    return rules, "thu_chinh_sach" if trial else None


@app.get("/health")
def health() -> dict[str, Any]:
    model = getattr(app.state, "model", None)
    return {"status": "ok", "model": model.name if model else "off", "db": db.status(),
            "hybrid": bool(getattr(app.state, "hybrid", False))}


def _login_failed(status: int, headers: dict[str, str] | None = None) -> JSONResponse:
    """Trả lỗi thay vì raise, để phiên CSDL vẫn commit dòng nhật ký đăng nhập thất bại."""
    return JSONResponse(status_code=status, content={"detail": auth.GENERIC_LOGIN_ERROR},
                        headers={"Cache-Control": "no-store", **(headers or {})})


@app.post("/api/auth/login", response_model=LoginResponse, responses={401: {}, 429: {}})
def login(
    request: Request,
    form: OAuth2PasswordRequestForm = Depends(),
    users: UserStore = Depends(get_user_store),
    sink: AuditSink = Depends(get_audit_sink),
) -> Any:
    """Đăng nhập (VL15, Q5). Sai tên, sai mật khẩu hay tài khoản bị khóa đều nhận cùng một lỗi 401.

    Nhật ký không ghi tên đã thử hay mật khẩu; chỉ ghi user_id khi tài khoản có thật.
    TODO(CK17): sau Caddy, request.client là địa chỉ của Caddy: chạy uvicorn --proxy-headers
    --forwarded-allow-ips=<địa chỉ Caddy> để đếm đúng theo IP người dùng.
    """
    username = form.username.strip()
    keys = [f"u:{username.casefold()}", f"ip:{request.client.host if request.client else '?'}"]
    user = users.get(username) if 0 < len(username) <= 100 else None

    if (wait := auth.limiter.retry_after(keys)) > 0:
        sink.write(new_record("login_locked", user.user_id if user else None, None))
        return _login_failed(429, {"Retry-After": str(wait)})

    # Mật khẩu quá dài vẫn chạy Argon2 trên giá trị băm giả để thời gian phản hồi như nhau
    too_long = len(form.password) > auth.PASSWORD_MAX
    ok = auth.verify_password(None if too_long or user is None else user.password_hash,
                              form.password[:auth.PASSWORD_MAX])
    if not ok or user is None or not user.is_active:
        auth.limiter.fail(keys)
        sink.write(new_record("login_failed", user.user_id if user else None, None))
        return _login_failed(401, {"WWW-Authenticate": "Bearer"})

    auth.limiter.clear(keys[0])  # không xóa bộ đếm theo IP: một tài khoản đúng không được mở khóa cho cả IP
    if auth.hasher.check_needs_rehash(user.password_hash):
        users.update_hash(user.user_id, auth.hasher.hash(form.password))
    token, expires_in = auth.create_token(user)
    sink.write(new_record("login_success", user.user_id, user.dept_id))
    body = LoginResponse(access_token=token, expires_in=expires_in,
                         user=LoginUser(id=user.user_id, username=user.username, role=user.role, dept_id=user.dept_id))
    return JSONResponse(body.model_dump(mode="json"), headers={"Cache-Control": "no-store"})


@app.post("/api/scan", response_model=ScanResponse)
async def scan(
    req: ScanRequest, user: CurrentUser = Depends(current_user), sink: AuditSink = Depends(get_audit_sink),
    store: PolicyStore = Depends(get_policy_store),
) -> ScanResponse:
    text = normalize(req.text)
    rules, decision = await _rules(user, req.policy_id, store)
    found, suspects = await _analyze(text, rules)
    await run_in_threadpool(sink.write, new_record("scan", user.user_id, user.dept_id, counts_by_type(found), decision))
    return ScanResponse(text=text, entities=[_to_api(e) for e in found], suspects=suspects)


@app.post("/api/anonymize", response_model=AnonymizeResponse)
async def anonymize_text(
    req: AnonymizeRequest, user: CurrentUser = Depends(current_user), sink: AuditSink = Depends(get_audit_sink),
    store: PolicyStore = Depends(get_policy_store),
) -> AnonymizeResponse:
    text = normalize(req.text)
    rules = [] if req.entities is not None else (await _rules(user, req.policy_id, store))[0]
    try:
        entities = (
            [_to_engine(e) for e in req.entities]
            if req.entities is not None
            else await _detect(text, rules)
        )
        result = anonymize(text, entities, Mode(req.mode))
    except ValueError as exc:  # vị trí lệch hoặc chồng lấn: từ chối thay vì để lọt dữ liệu
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    session_id = expires_at = None
    if RESTORE_ENABLED and req.mode == "reversible":  # tắt (mặc định): bỏ result.mapping, không giữ giá trị gốc
        session_id = str(uuid.uuid4())
        expires_at = datetime.now(timezone.utc) + TTL
        _SESSIONS[session_id] = (result.mapping, expires_at, user.user_id)
    await run_in_threadpool(sink.write, new_record("anonymize", user.user_id, user.dept_id,
                                                   counts_by_type(entities), req.mode))
    return AnonymizeResponse(
        session_id=session_id, text=result.text, entities=[_to_api(e) for e in entities], expires_at=expires_at
    )


# --- Tệp tại máy trạm: DOCX, PDF/ảnh R1, XLSX E1 ---

DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
MAX_UPLOAD_BYTES = int(os.environ.get("VIGUARD_MAX_UPLOAD_MB", "20")) * 1024 * 1024
# Mặc định Starlette ghi phần tải lên lớn hơn 1 MB ra tệp tạm trên đĩa: bản gốc chưa che có thể còn
# phục hồi được trên đĩa dù tệp tạm đã xóa. Giữ trong RAM (giới hạn bởi MAX_UPLOAD_BYTES, kiểm tra trước).
MultiPartParser.spool_max_size = MAX_UPLOAD_BYTES + 1
_ENTITY_LIST = TypeAdapter(list[Entity])


class FileScanResponse(ScanResponse):
    warnings: list[str] = Field(default_factory=list, description="Ví dụ: tài liệu có hình (không đọc chữ trong hình)")
    file_type: str = "docx"
    scan_id: str | None = None
    source_hash: str | None = None
    can_export: bool = True
    units: list[dict[str, Any]] = Field(default_factory=list)
    pages: list[dict[str, Any]] = Field(default_factory=list)
    suggested_regions: list[dict[str, Any]] = Field(default_factory=list, description="S2: vùng nghi là chữ ký (page, box, kind, source, label)")


async def _file_form(request: Request) -> tuple[bytes, dict[str, str]]:
    """Đọc multipart trong RAM, kiểm tra kích thước và loại theo nội dung."""
    try:
        length = int(request.headers["content-length"])
    except (KeyError, ValueError):
        raise HTTPException(status_code=411, detail="Cần header Content-Length") from None
    if length > MAX_UPLOAD_BYTES + (1 << 20):
        raise HTTPException(status_code=413, detail=f"Tệp tối đa {MAX_UPLOAD_BYTES >> 20} MB")
    form = await request.form(max_files=1, max_fields=8, max_part_size=4 << 20)
    try:
        upload = form.get("file")
        if not isinstance(upload, UploadFile):
            raise HTTPException(status_code=422, detail="Thiếu trường file")
        data = await upload.read(MAX_UPLOAD_BYTES + 1)
        fields = {k: v for k, v in form.items() if isinstance(v, str)}
    finally:
        await form.close()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail=f"Tệp tối đa {MAX_UPLOAD_BYTES >> 20} MB")
    try:
        file_kind(data)
    except DocumentRejected as exc:
        raise HTTPException(status_code=415, detail=str(exc)) from None
    return data, fields


@app.post("/api/files/scan", response_model=FileScanResponse, responses={411: {}, 413: {}, 415: {}, 422: {}})
async def scan_file(
    request: Request, user: CurrentUser = Depends(current_user), sink: AuditSink = Depends(get_audit_sink),
    store: PolicyStore = Depends(get_policy_store),
) -> FileScanResponse:
    """Quét tài liệu tại máy; PDF/ảnh/XLSX kèm phiên và vị trí nguồn để duyệt."""
    data, fields = await _file_form(request)
    rules, decision = await _rules(user, fields.get("policy_id"), store)
    kind = file_kind(data)
    if kind != "docx":
        try:
            document = await run_in_threadpool(read_file, data, kind)
            found, suspects = await _analyze(document.text, rules)
            scan_id = file_sessions.put(user.user_id, data, document, fields.get("policy_id"), rules)
        except DocumentRejected as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None
        await run_in_threadpool(sink.write, new_record("file_scan", user.user_id, user.dept_id,
                                                       counts_by_type(found), decision))
        return FileScanResponse(text=document.text, entities=[_to_api(e) for e in found], suspects=suspects, warnings=document.warnings,
                                file_type=kind, scan_id=scan_id, source_hash=hashlib.sha256(data).hexdigest(),
                                can_export=kind != "xlsx", units=[dataclasses.asdict(u) for u in document.units],
                                pages=[{"width": p.width, "height": p.height, "blocked": p.blocked, "ocr_limited": p.ocr_limited}
                                       for p in document.pages],
                                suggested_regions=document.suggested_regions)
    try:
        text, warnings = await run_in_threadpool(read_docx, data)
    except DocxRejected as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    found, suspects = await _analyze(text, rules)
    await run_in_threadpool(sink.write, new_record("file_scan", user.user_id, user.dept_id, counts_by_type(found), decision))
    return FileScanResponse(text=text, entities=[_to_api(e) for e in found], suspects=suspects, warnings=warnings)


@app.post("/api/files", response_class=Response,
          responses={200: {"content": {DOCX_MIME: {}, "application/pdf": {}}, "description": "DOCX hoặc PDF R1 đã che"},
                     411: {}, 413: {}, 415: {}, 422: {}})
async def anonymize_file(
    request: Request, user: CurrentUser = Depends(current_user), sink: AuditSink = Depends(get_audit_sink),
    store: PolicyStore = Depends(get_policy_store),
) -> Response:
    """Xuất DOCX hoặc PDF R1 đã che. XLSX E1 không có chức năng xuất.

    Trường mode: reversible (mã giữ chỗ, mặc định) hoặc redact. Trường entities (JSON, tùy chọn): danh sách
    người dùng đã duyệt trên kết quả /api/files/scan; bỏ trống thì hệ thống tự quét theo chính sách.
    Tên tệp trả về cố định, không lặp lại tên tệp gốc (tên tệp có thể chứa tên người).
    """
    data, fields = await _file_form(request)
    if file_kind(data) != "docx":
        try:
            entry = file_sessions.get(fields.get("scan_id"), user.user_id)
            if entry.digest != hashlib.sha256(data).hexdigest():
                raise DocumentRejected("Tệp đã thay đổi sau khi quét; hãy quét lại.")
            rules, _ = await _rules(user, entry.policy_id, store)
            if policy_hash(rules) != entry.policy_digest:
                raise DocumentRejected("Chính sách đã thay đổi; hãy quét lại.")
            if "entities" not in fields:
                raise DocumentRejected("Cần gửi danh sách thực thể đã duyệt, kể cả khi danh sách rỗng.")
            reviewed = [_to_engine(e) for e in _ENTITY_LIST.validate_json(fields.get("entities", "[]"))]
            regions = json.loads(fields.get("regions", "[]"))
            pages = json.loads(fields.get("reviewed_pages", "[]"))
            if (not isinstance(regions, list) or len(regions) > 2000 or not all(isinstance(r, dict) for r in regions)
                    or not isinstance(pages, list) or not all(type(p) is int for p in pages)):
                raise DocumentRejected("Danh sách vùng/trang duyệt không hợp lệ.")
            content = await run_in_threadpool(export_file, entry.document, reviewed, regions, pages)
            warnings = entry.document.warnings
        except (ValueError, TypeError, KeyError) as exc:
            message = str(exc) if isinstance(exc, DocumentRejected) else "Dữ liệu duyệt không hợp lệ."
            raise HTTPException(status_code=422, detail=message) from None
        file_sessions.remove(fields.get("scan_id"))
        await run_in_threadpool(sink.write, new_record("file_anonymize", user.user_id, user.dept_id,
                                                       counts_by_type(reviewed), "pdf_raster"))
        return Response(content, media_type="application/pdf", headers={
            "Content-Disposition": 'attachment; filename="tai-lieu-da-che.pdf"', "Cache-Control": "no-store",
            "X-ViGuard-So-Thuc-The": str(len(reviewed) + len(regions)),
            "X-ViGuard-Canh-Bao": quote(json.dumps(warnings, ensure_ascii=False)),
        })
    mode = fields.get("mode", "reversible")
    if mode not in ("reversible", "redact"):
        raise HTTPException(status_code=422, detail="mode phải là reversible hoặc redact")
    if "entities" in fields:
        try:
            reviewed = [_to_engine(e) for e in _ENTITY_LIST.validate_json(fields["entities"])]
        except ValidationError:
            raise HTTPException(status_code=422, detail="Trường entities không hợp lệ") from None
        find = lambda _text: reviewed  # noqa: E731
    else:
        rules, _ = await _rules(user, fields.get("policy_id"), store)
        pol = policy.engine_policy(rules)
        find = lambda text: _auto_entities(text, pol)  # noqa: E731
    try:
        result = await run_in_threadpool(mask_docx, data, find, Mode(mode))
    except ValueError as exc:  # DocxRejected, hoặc thực thể đã duyệt không khớp chữ của tệp
        raise HTTPException(status_code=422, detail=str(exc)) from None
    await run_in_threadpool(sink.write, new_record("file_anonymize", user.user_id, user.dept_id,
                                                   counts_by_type(result.entities), mode))
    return Response(result.content, media_type=DOCX_MIME, headers={
        "Content-Disposition": 'attachment; filename="tai-lieu-da-che.docx"',
        "Cache-Control": "no-store",
        "X-ViGuard-So-Thuc-The": str(len(result.entities)),
        "X-ViGuard-Canh-Bao": quote(json.dumps(result.warnings, ensure_ascii=False)),
    })


@app.get("/api/files/preview/{scan_id}/{page}")
def preview_file(scan_id: str, page: int, user: CurrentUser = Depends(current_user)):
    try:
        entry = file_sessions.get(scan_id, user.user_id)
        if not 0 <= page < len(entry.document.pages):
            raise DocumentRejected("Không tìm thấy trang.")
        return Response(entry.document.pages[page].png, media_type="image/png", headers={"Cache-Control": "no-store"})
    except DocumentRejected:
        raise HTTPException(status_code=410, detail="Phiên hoặc trang không tồn tại; hãy quét lại.") from None


@app.delete("/api/files/preview/{scan_id}", status_code=204)
def delete_file_preview(scan_id: str, user: CurrentUser = Depends(current_user)):
    try:
        file_sessions.get(scan_id, user.user_id)
        file_sessions.remove(scan_id)
    except DocumentRejected:
        pass
    return Response(status_code=204)


restore_router = APIRouter()


@restore_router.post("/api/restore", response_model=RestoreResponse)
def restore_text(
    req: RestoreRequest, user: CurrentUser = Depends(current_user), sink: AuditSink = Depends(get_audit_sink)
) -> RestoreResponse:
    entry = _SESSIONS.get(req.session_id)
    if entry is None or entry[1] < datetime.now(timezone.utc):
        _SESSIONS.pop(req.session_id, None)
        entry = None
    if entry is None or entry[2] != user.user_id:  # phiên của người khác: trả cùng lỗi, không lộ phiên có tồn tại
        raise HTTPException(status_code=410, detail="Phiên không tồn tại hoặc đã hết hạn")
    result = restore(req.text, entry[0])
    sink.write(new_record("restore", user.user_id, user.dept_id, {"unresolved": len(result.unresolved)}))
    return RestoreResponse(text=result.text, unresolved=result.unresolved)


if RESTORE_ENABLED:
    log.warning("VIGUARD_ENABLE_RESTORE bật: /api/anonymize giữ giá trị gốc trong RAM %s để khôi phục", TTL)
    app.include_router(restore_router)


# --- Chính sách (VL13): sửa trên bản nháp, quét thử, rồi áp dụng (D3 = c) ---

def _rule_out(r: policy.RuleRecord) -> RuleOut:
    return RuleOut(**r.__dict__)


def _validate(rule: policy.RuleRecord) -> list[str]:
    try:
        return policy.validate_rule(rule)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None


def _draft_out(store: PolicyStore, d: policy.DraftInfo) -> DraftOut:
    return DraftOut(policy_id=d.policy_id, version=d.version, rules=[_rule_out(r) for r in store.policy_rules(d.policy_id)])


@app.get("/api/policies/{dept_id}/rules", response_model=list[RuleOut])
def list_rules(
    dept_id: uuid.UUID, user: CurrentUser = Depends(current_user), store: PolicyStore = Depends(get_policy_store)
) -> list[RuleOut]:
    """Nhãn của chính sách đang bật (nhân viên đang dùng)."""
    policy.require_policy_admin(user, dept_id)
    return [_rule_out(r) for r in store.active_rules(dept_id)]


@app.get("/api/policies/{dept_id}/draft", response_model=DraftOut, responses={404: {}})
def get_draft(
    dept_id: uuid.UUID, user: CurrentUser = Depends(current_user), store: PolicyStore = Depends(get_policy_store)
) -> DraftOut:
    policy.require_policy_admin(user, dept_id)
    d = store.get_draft(dept_id)
    if d is None:
        raise HTTPException(status_code=404, detail="Phòng ban chưa có bản nháp")
    return _draft_out(store, d)


@app.post("/api/policies/{dept_id}/draft", response_model=DraftOut, status_code=201)
def create_draft(
    dept_id: uuid.UUID, user: CurrentUser = Depends(current_user),
    store: PolicyStore = Depends(get_policy_store), sink: AuditSink = Depends(get_audit_sink),
) -> Any:
    """Tạo bản nháp chép từ bản đang bật; đã có bản nháp thì trả bản đó (200)."""
    policy.require_policy_admin(user, dept_id)
    d, created = store.ensure_draft(dept_id, user.user_id)
    if not created:
        return JSONResponse(_draft_out(store, d).model_dump(mode="json"))
    sink.write(new_record("policy_draft_create", user.user_id, user.dept_id, decision=str(d.policy_id)))
    return _draft_out(store, d)


@app.post("/api/policies/{dept_id}/draft/rules", response_model=RuleSaved, status_code=201)
def create_rule(
    dept_id: uuid.UUID, req: RuleIn, user: CurrentUser = Depends(current_user),
    store: PolicyStore = Depends(get_policy_store), sink: AuditSink = Depends(get_audit_sink),
) -> RuleSaved:
    """Thêm nhãn vào bản nháp (tự tạo bản nháp nếu chưa có). Nhân viên chưa bị ảnh hưởng tới khi áp dụng."""
    policy.require_policy_admin(user, dept_id)
    try:
        code = policy.check_code(req.code if req.code is not None else policy.make_code(req.label_vi))
        data = req.model_dump(exclude={"code"}) | {"code": code, "examples": policy.clean_examples(req.examples)}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    warnings = _validate(policy.RuleRecord(uuid.UUID(int=0), uuid.UUID(int=0), **data))
    try:
        rule = store.create_rule(dept_id, user.user_id, data)
    except policy.DuplicateCode:
        raise HTTPException(status_code=409, detail="Bản nháp đã có nhãn cùng mã") from None
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    # Không ghi tên nhãn hay ví dụ vào nhật ký: có thể là bí mật của phòng
    sink.write(new_record("policy_rule_create", user.user_id, user.dept_id, decision=str(rule.rule_id)))
    return RuleSaved(**rule.__dict__, warnings=warnings)


@app.patch("/api/policies/{dept_id}/draft/rules/{rule_id}", response_model=RuleSaved)
def update_rule(
    dept_id: uuid.UUID, rule_id: uuid.UUID, req: RuleUpdate, user: CurrentUser = Depends(current_user),
    store: PolicyStore = Depends(get_policy_store), sink: AuditSink = Depends(get_audit_sink),
) -> RuleSaved:
    policy.require_policy_admin(user, dept_id)
    changes = req.model_dump(exclude_unset=True)
    for k in ("label_vi", "rule_type", "examples", "match_unaccented", "is_enabled", "action_mode"):
        if k in changes and changes[k] is None:
            raise HTTPException(status_code=422, detail=f"Trường {k} không được để trống")
    current = store.draft_rule(dept_id, rule_id)
    if current is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy nhãn trong bản nháp")
    if "examples" in changes:
        try:
            changes["examples"] = policy.clean_examples(changes["examples"])
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None
    if changes.get("rule_type") == "model" and "regex_pattern" not in changes:
        changes["regex_pattern"] = None  # đổi sang nhãn mô hình thì bỏ mẫu cũ
    warnings = _validate(dataclasses.replace(current, **changes))
    rule = store.update_rule(dept_id, rule_id, changes)
    sink.write(new_record("policy_rule_update", user.user_id, user.dept_id, decision=str(rule_id)))
    return RuleSaved(**rule.__dict__, warnings=warnings)


@app.delete("/api/policies/{dept_id}/draft/rules/{rule_id}", status_code=204, response_class=Response, response_model=None)
def delete_rule(
    dept_id: uuid.UUID, rule_id: uuid.UUID, user: CurrentUser = Depends(current_user),
    store: PolicyStore = Depends(get_policy_store), sink: AuditSink = Depends(get_audit_sink),
) -> None:
    policy.require_policy_admin(user, dept_id)
    if not store.delete_rule(dept_id, rule_id):
        raise HTTPException(status_code=404, detail="Không tìm thấy nhãn trong bản nháp")
    sink.write(new_record("policy_rule_delete", user.user_id, user.dept_id, decision=str(rule_id)))


@app.post("/api/policies/{dept_id}/draft/label-prompts", response_model=LabelPromptResponse,
          responses={403: {}, 422: {}, 503: {}})
async def suggest_label_prompts(
    dept_id: uuid.UUID, req: LabelPromptRequest, user: CurrentUser = Depends(current_user),
    sink: AuditSink = Depends(get_audit_sink),
) -> LabelPromptResponse:
    """W3: thử vài cách đặt tên nhãn cho mô hình trên đoạn quanh các ví dụ rồi xếp hạng (gợi ý, không tự áp dụng).

    Tài liệu mẫu và ví dụ chỉ nằm trong RAM của yêu cầu; nhật ký chỉ ghi số cách đặt tên đã thử.
    """
    policy.require_policy_admin(user, dept_id)
    model = getattr(app.state, "model", None)
    if model is None:
        raise HTTPException(status_code=503, detail="Chưa nạp mô hình NER nên chưa thử được tên nhãn.")
    try:
        prompts = candidate_prompts(req.name, req.description, tuple(req.candidates))
        result = await run_in_threadpool(rank_label_prompts, model, req.examples, req.texts, req.negatives, prompts,
                                         req.name, req.description, req.threshold)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    await run_in_threadpool(sink.write, new_record("policy_label_prompts", user.user_id, user.dept_id,
                                                   {"prompts": len(result["ranking"])}, str(dept_id)))
    return LabelPromptResponse(**result)


@app.get("/api/policies/{dept_id}/draft/label-names", response_model=LabelNamesResponse, responses={403: {}})
def suggest_label_names(
    dept_id: uuid.UUID, name: Annotated[str, Query(min_length=1, max_length=100)],
    user: CurrentUser = Depends(current_user),
) -> LabelNamesResponse:
    """Gợi ý nhanh các cách đặt tên nhãn cho mô hình (không chạy mô hình): nguyên văn, bản tiếng Anh suy từ từ vựng."""
    policy.require_policy_admin(user, dept_id)
    return LabelNamesResponse(candidates=candidate_prompts(name))


@app.post("/api/policies/{dept_id}/draft/suggest-regex", response_model=RegexSuggestResponse,
          responses={403: {}, 422: {}})
async def suggest_regex(
    dept_id: uuid.UUID, req: RegexSuggestRequest, user: CurrentUser = Depends(current_user),
    sink: AuditSink = Depends(get_audit_sink),
) -> RegexSuggestResponse:
    """P1: sinh mẫu regex RE2 từ ví dụ rồi báo mẫu bắt nhầm gì trên tài liệu âm. Chỉ là gợi ý, không tự lưu.

    Ví dụ và tài liệu chỉ nằm trong RAM của yêu cầu; nhật ký chỉ ghi số ví dụ.
    """
    policy.require_policy_admin(user, dept_id)
    try:
        result = await run_in_threadpool(induce_pattern, req.examples, req.negatives)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    await run_in_threadpool(sink.write, new_record("policy_regex_suggest", user.user_id, user.dept_id,
                                                   {"examples": result["examples"]}, str(dept_id)))
    return RegexSuggestResponse(**result)


@app.post("/api/policies/{dept_id}/draft/apply", response_model=PolicyVersion, responses={404: {}})
def apply_draft(
    dept_id: uuid.UUID, user: CurrentUser = Depends(current_user),
    store: PolicyStore = Depends(get_policy_store), sink: AuditSink = Depends(get_audit_sink),
) -> PolicyVersion:
    """Bản nháp thành chính sách đang bật; nhân viên dùng bản mới từ lần quét kế tiếp. Bản cũ giữ lại."""
    policy.require_policy_admin(user, dept_id)
    d = store.apply_draft(dept_id)
    if d is None:
        raise HTTPException(status_code=404, detail="Phòng ban chưa có bản nháp")
    sink.write(new_record("policy_draft_apply", user.user_id, user.dept_id,
                          {"so_nhan": len(store.policy_rules(d.policy_id))}, decision=str(d.policy_id)))
    return PolicyVersion(policy_id=d.policy_id, version=d.version)


@app.delete("/api/policies/{dept_id}/draft", status_code=204, response_class=Response, response_model=None)
def discard_draft(
    dept_id: uuid.UUID, user: CurrentUser = Depends(current_user),
    store: PolicyStore = Depends(get_policy_store), sink: AuditSink = Depends(get_audit_sink),
) -> None:
    policy.require_policy_admin(user, dept_id)
    if not store.discard_draft(dept_id):
        raise HTTPException(status_code=404, detail="Phòng ban chưa có bản nháp")
    sink.write(new_record("policy_draft_discard", user.user_id, user.dept_id))
