"""ViGuard engine: nhận diện, ẩn danh và khôi phục dữ liệu nhạy cảm."""

from .entities import AnonymizeResult, Entity, EntitySource, Mode, RestoreResult
from .detect import detect, normalize
from .anonymize import anonymize, plan_replacements, restore
from .ner import DEFAULT_LABELS, GlinerModel, Label, NerModel
from .second_detector import Suspect, TokenClassifierModel, WordModel, WordPred, accept_suspects, find_suspects
from .custom import compile_regex, fold, keyword_key
from .docx_mask import DocxRejected, DocxResult, docx_text, mask_docx, read_docx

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
    "Suspect",
    "TokenClassifierModel",
    "WordModel",
    "WordPred",
    "accept_suspects",
    "find_suspects",
    "compile_regex",
    "fold",
    "keyword_key",
    "plan_replacements",
    "DocxRejected",
    "DocxResult",
    "docx_text",
    "mask_docx",
    "read_docx",
]
