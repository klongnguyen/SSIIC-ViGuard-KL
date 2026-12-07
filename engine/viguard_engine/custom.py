"""Nhãn tùy biến của phòng ban: regex do quản trị viên nhập (D1) và từ khóa từ danh sách ví dụ (D2).

D1 = a: regex chạy bằng RE2 (thư viện google-re2), thời gian luôn tuyến tính theo độ dài văn bản,
nên một mẫu xấu như (a+)+$ không thể treo backend (ReDoS). RE2 không có lookaround, tham chiếu ngược:
mẫu dùng những cú pháp đó bị từ chối khi lưu.

D2 = g: mỗi ví dụ là một từ khóa luôn được bắt. So khớp theo từ (không bắt "Hoa" bên trong "Hoàng"),
không phân biệt hoa thường, coi mọi dấu cách, gạch nối, chấm giữa các từ là như nhau ("PRJ-ALPHA-26"
bằng "PRJ ALPHA 26"). Bật match_unaccented thì so khớp cả dạng bỏ dấu: chỉ nhập "Phượng Hoàng",
văn bản viết "phuong hoang" vẫn bị bắt. Tra theo bảng băm các cụm từ, mỗi vị trí thử tối đa
KEYWORD_MAX_WORDS từ, nên thời gian chỉ phụ thuộc độ dài văn bản, không phụ thuộc số từ khóa.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Iterable

from .entities import Entity, EntitySource

REGEX_MAX_LEN = 500
KEYWORD_MAX_WORDS = 12
_WORD = re.compile(r"\w+")


# --- D1: regex bằng RE2 ---

@lru_cache(maxsize=512)
def compile_regex(pattern: str) -> Any:
    """Biên dịch mẫu của quản trị viên bằng RE2. Báo ValueError (thông báo không chứa mẫu) nếu không hợp lệ.

    log_errors=False: mặc định RE2 in nguyên mẫu sai ra log của máy chủ, mà mẫu có thể chứa một phần bí mật.
    """
    try:
        import re2
    except ImportError as exc:  # thiếu thư viện thì từ chối, không lặng lẽ bỏ qua nhãn regex
        raise RuntimeError("Cần cài google-re2 để dùng nhãn regex (pip install -e 'engine[rules]')") from exc
    if not pattern or len(pattern) > REGEX_MAX_LEN:
        raise ValueError(f"Mẫu regex phải có từ 1 tới {REGEX_MAX_LEN} ký tự")
    opts = re2.Options()
    opts.log_errors = False
    opts.max_mem = 8 << 20  # giới hạn bộ nhớ cho mỗi mẫu
    try:
        compiled = re2.compile(pattern, options=opts)
    except re2.error:
        raise ValueError("Mẫu regex không hợp lệ hoặc dùng cú pháp RE2 không hỗ trợ (lookahead, lookbehind, "
                         "tham chiếu ngược)") from None
    if compiled.search("") is not None:
        raise ValueError("Mẫu regex không được khớp chuỗi rỗng (ví dụ a* hoặc x?)")
    return compiled


def detect_regex_rules(text: str, rules: Iterable[dict[str, Any]]) -> list[Entity]:
    """rules: [{"code": "MA_DU_AN", "pattern": "PH-\\d{4}-\\d{3}"}]. text đã chuẩn hóa NFC."""
    found = []
    for r in rules:
        for m in compile_regex(r["pattern"]).finditer(text):
            if m.end() > m.start():
                found.append(Entity(m.start(), m.end(), r["code"], m.group(), 1.0, EntitySource.REGEX))
    return found


# --- D2: từ khóa ---

def fold(s: str) -> str:
    """Bỏ dấu tiếng Việt và viết thường: "Phượng Hoàng" -> "phuong hoang". "đ" xử lý riêng vì NFD không tách."""
    s = unicodedata.normalize("NFD", s.replace("đ", "d").replace("Đ", "D"))
    return "".join(c for c in s if not unicodedata.combining(c)).casefold()


def _norm_word(w: str, unaccented: bool) -> str:
    return fold(w) if unaccented else unicodedata.normalize("NFC", w).casefold()


def keyword_key(term: str, unaccented: bool) -> str:
    """Dạng so khớp của một từ khóa: các từ nối bằng một dấu cách. Rỗng nếu từ khóa không có chữ hay số."""
    return " ".join(_norm_word(w, unaccented) for w in _WORD.findall(term))


@dataclass(frozen=True)
class _Index:
    exact: dict[tuple[str, ...], str]    # cụm từ đã viết thường -> mã nhãn
    folded: dict[tuple[str, ...], str]   # cụm từ đã bỏ dấu -> mã nhãn
    max_words: int


def _build_index(rules: Iterable[dict[str, Any]]) -> _Index:
    exact: dict[tuple[str, ...], str] = {}
    folded: dict[tuple[str, ...], str] = {}
    longest = 0
    for r in rules:
        target = folded if r.get("fold", True) else exact
        for term in r.get("terms") or []:
            key = tuple(keyword_key(term, r.get("fold", True)).split())
            if key and len(key) <= KEYWORD_MAX_WORDS:
                target.setdefault(key, r["code"])
                longest = max(longest, len(key))
    return _Index(exact, folded, longest)


def detect_keywords(text: str, rules: Iterable[dict[str, Any]]) -> list[Entity]:
    """rules: [{"code": "MA_DU_AN", "terms": ["Phượng Hoàng", "PRJ-ALPHA-26"], "fold": True}].

    Mỗi vị trí bắt đầu lấy cụm dài nhất khớp được. text đã chuẩn hóa NFC.
    """
    idx = _build_index(rules)
    if not idx.max_words:
        return []
    words = list(_WORD.finditer(text))
    exact = [_norm_word(w.group(), False) for w in words] if idx.exact else []
    folded = [fold(w.group()) for w in words] if idx.folded else []
    found = []
    for i in range(len(words)):
        for n in range(min(idx.max_words, len(words) - i), 0, -1):
            code = (idx.exact.get(tuple(exact[i:i + n])) if exact else None) or \
                   (idx.folded.get(tuple(folded[i:i + n])) if folded else None)
            if code:
                start, end = words[i].start(), words[i + n - 1].end()
                found.append(Entity(start, end, code, text[start:end], 1.0, EntitySource.DICTIONARY))
                break
    return found
