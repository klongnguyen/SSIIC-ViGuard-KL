"""ViGuard engine: nhận diện, ẩn danh và khôi phục dữ liệu nhạy cảm."""

from .entities import AnonymizeResult, Entity, EntitySource, Mode, RestoreResult
from .detect import detect, normalize
from .anonymize import anonymize, restore
from .ner import DEFAULT_LABELS, GlinerModel, Label, NerModel
from .custom import compile_regex, fold, keyword_key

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
    "Label",
    "DEFAULT_LABELS",
    "NerModel",
    "GlinerModel",
    "compile_regex",
    "fold",
    "keyword_key",
]
