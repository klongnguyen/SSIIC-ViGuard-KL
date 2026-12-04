"""ViGuard engine: nhận diện, ẩn danh và khôi phục dữ liệu nhạy cảm."""

from .entities import AnonymizeResult, Entity, EntitySource, Mode, RestoreResult
from .detect import detect, normalize
from .anonymize import anonymize, restore

__all__ = [
    "Entity",
    "EntitySource",
    "Mode",
    "AnonymizeResult",
    "RestoreResult",
    "detect",
    "normalize",
    "anonymize",
    "restore",
]
