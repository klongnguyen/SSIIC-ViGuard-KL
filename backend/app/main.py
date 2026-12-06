"""ViGuard backend (module M4) – bản khung.

Các endpoint bám theo docs/openapi.yaml để giao diện (M7) và tiện ích (M8)
tích hợp được ngay. Bảng ánh xạ hiện lưu tạm trong bộ nhớ; các việc còn lại:
  - VL05: PostgreSQL (lược đồ và kết nối ở app/db.py, app/models.py; Vòng Loại vẫn giữ ánh xạ trong RAM, Q8)
  - VL13, CK13: chính sách theo phòng ban
  - VL15, CK01, CK05, CK09: đăng nhập, phân quyền, mã hóa phong bì, nhật ký chuỗi băm
  - CK11: LLM Gateway /v1/chat/completions
"""

from __future__ import annotations

import logging
import os
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from functools import partial
from typing import Any, AsyncIterator, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from viguard_engine import Entity as EngineEntity
from viguard_engine import EntitySource, Mode, anonymize, detect, normalize, restore

from . import db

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


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.model = await run_in_threadpool(_load_model)
    yield


app = FastAPI(title="ViGuard API", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],  # Vite dev server của web/
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    """Lỗi 422 mặc định của FastAPI chép nguyên giá trị đã gửi vào trường `input`: với /api/scan đó là
    văn bản chứa dữ liệu cá nhân, với đăng nhập là mật khẩu (lỗi L1, nhật ký 06/12/2026).
    Chỉ trả vị trí và loại lỗi, không bao giờ trả lại dữ liệu người dùng gửi lên."""
    detail = [{"type": e.get("type"), "loc": list(e.get("loc", ())), "msg": e.get("msg")} for e in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": detail})

TTL = timedelta(hours=24)
# TODO(CK05): thay bằng bảng Encrypted_Mappings, mã hóa AES-256-GCM theo khóa phiên
_SESSIONS: dict[str, tuple[dict[str, str], datetime]] = {}


class Entity(BaseModel):
    start: int
    end: int
    type: str
    text: str
    score: float = 1.0
    source: Literal["regex", "gliner", "ner", "dictionary", "user"] = "regex"


class ScanRequest(BaseModel):
    text: str
    policy_id: str | None = None


class ScanResponse(BaseModel):
    text: str = Field(description="Văn bản đã chuẩn hóa NFC; vị trí thực thể tính trên chuỗi này")
    entities: list[Entity]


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
    return Entity(start=e.start, end=e.end, type=e.type, text=e.text, score=e.score, source=e.source.value)


def _to_engine(e: Entity) -> EngineEntity:
    return EngineEntity(e.start, e.end, e.type, e.text, e.score, EntitySource(e.source))


def _detect(text: str):
    """Chạy trong threadpool: suy luận nặng CPU không được chặn vòng lặp sự kiện (VL10).

    TODO(VL13): truyền chính sách lấy theo dept_id trong JWT; riêng PolicyAdmin được gửi policy_id
    để quét thử (quyết định Q6 = c).
    """
    return run_in_threadpool(partial(detect, text, None, getattr(app.state, "model", None)))


@app.get("/health")
def health() -> dict[str, str]:
    model = getattr(app.state, "model", None)
    return {"status": "ok", "model": model.name if model else "off", "db": db.status()}


@app.post("/api/scan", response_model=ScanResponse)
async def scan(req: ScanRequest) -> ScanResponse:
    text = normalize(req.text)
    found = await _detect(text)
    return ScanResponse(text=text, entities=[_to_api(e) for e in found])


@app.post("/api/anonymize", response_model=AnonymizeResponse)
async def anonymize_text(req: AnonymizeRequest) -> AnonymizeResponse:
    text = normalize(req.text)
    try:
        entities = (
            [_to_engine(e) for e in req.entities]
            if req.entities is not None
            else await _detect(text)
        )
        result = anonymize(text, entities, Mode(req.mode))
    except ValueError as exc:  # vị trí lệch hoặc chồng lấn: từ chối thay vì để lọt dữ liệu
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    session_id = expires_at = None
    if req.mode == "reversible":
        session_id = str(uuid.uuid4())
        expires_at = datetime.now(timezone.utc) + TTL
        _SESSIONS[session_id] = (result.mapping, expires_at)
    return AnonymizeResponse(
        session_id=session_id, text=result.text, entities=[_to_api(e) for e in entities], expires_at=expires_at
    )


@app.post("/api/restore", response_model=RestoreResponse)
def restore_text(req: RestoreRequest) -> RestoreResponse:
    entry = _SESSIONS.get(req.session_id)
    if entry is None or entry[1] < datetime.now(timezone.utc):
        _SESSIONS.pop(req.session_id, None)
        raise HTTPException(status_code=410, detail="Phiên không tồn tại hoặc đã hết hạn")
    result = restore(req.text, entry[0])
    return RestoreResponse(text=result.text, unresolved=result.unresolved)
