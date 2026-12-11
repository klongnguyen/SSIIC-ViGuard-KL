"""ViGuard engine: nhận diện, ẩn danh và khôi phục dữ liệu nhạy cảm."""

from .entities import AnonymizeResult, Entity, EntitySource, Mode, RestoreResult, Suspect
from .detect import HybridResult, detect, detect_hybrid, normalize
from .anonymize import anonymize, plan_replacements, restore
from .ner import DEFAULT_LABELS, GlinerModel, Label, NerModel, gliner_candidates
from .second_detector import TokenClassifierModel, WordModel, WordPred, accept_suspects, find_suspects, openmed_candidates
from .custom import compile_regex, fold, keyword_key
from .docx_mask import DocxRejected, DocxResult, docx_text, mask_docx, read_docx

__all__ = [
    "Entity",
    "EntitySource",
    "Mode",
    "AnonymizeResult",
    "RestoreResult",
    "detect",
    "detect_hybrid",
    "HybridResult",
    "gliner_candidates",
    "openmed_candidates",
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
