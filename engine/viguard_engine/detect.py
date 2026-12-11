"""Bộ phát hiện thực thể (module M1).

Hai nguồn kết quả:
  - Regex có kiểm tra hợp lệ (việc VL07): email, số di động, MST, CCCD, CMND, số thẻ, số tài khoản.
  - Theo nhãn trường và tiêu đề cột (Q16, labeled_ids.py): số hộ chiếu, mã số BHXH, số thẻ BHYT.
  - Mô hình (việc VL09, ner.py): họ tên, tổ chức, địa chỉ, nhãn tùy biến. Chỉ chạy khi có truyền mô hình.
Việc còn lại:
  - CK07: kết hợp mô hình NER tiếng Việt, từ điển, mẫu ngữ cảnh
"""

from __future__ import annotations

import dataclasses
import re
import unicodedata
from dataclasses import dataclass
from typing import Any, Callable

from .address import detect_labeled_addresses
from .labeled_ids import detect_labeled_ids
from .org import detect_company_names
from .coref import link_short_names
from .custom import detect_keywords, detect_regex_rules
from .names_unaccented import detect_unaccented_names
from .propagate import propagate_values
from .entities import Entity, EntitySource, Suspect
from . import validators as v

# Không dính vào một dãy số dài hơn ở phía trước / phía sau (kể cả dãy viết cách bằng dấu cách, chấm, gạch)
_NOT_AFTER_DIGITS = r"(?<!\d)(?<!\d[ .-])"
_NOT_BEFORE_DIGITS = r"(?![ .-]?\d)"


# Hình dạng số điện thoại trong nước: 0 / +84 / (+84) (0) / (0xx) + 8–11 chữ số có thể ngăn bằng cách, chấm, gạch.
# Không bắt đầu giữa một chữ hay giữa một số viết có dấu chấm ("1.028.383.000")
_PHONE_SHAPE = re.compile(
    r"(?<!\d[.,])(?<![\w+(])(?:\(?\+?84\)?[\s.-]?(?:\(0\)[\s.-]?)?|\(0\d{1,3}\)[\s.-]?|0)(?:\d[\s.-]?){7,10}\d(?!\d)"
)


@dataclass(frozen=True)
class _Rule:
    type: str
    pattern: re.Pattern[str]
    check: Callable[[str], bool] | None = None
    needs_context: bool = False  # chỉ nhận khi có từ khóa ngữ cảnh (dãy số không có quy tắc kiểm tra riêng)


_RULES: list[_Rule] = [
    # (?<![\w.+-]): chỉ thử bắt đầu ở đầu một chuỗi ký tự. Thiếu điều kiện này, chuỗi dài toàn chữ mà không có @
    # làm thư viện re thử lại từ mọi vị trí, thời gian tăng theo bình phương độ dài (50.000 ký tự mất 9,5 giây)
    _Rule("EMAIL", re.compile(r"(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
    _Rule("SDT", re.compile(r"(?<!\d)(?:\+?84|0)(?:[\s.-]?\d){9}(?!\d)"), v.is_valid_mobile),
    # Di động 11 số đầu cũ (0168 123 4567): số cá nhân, cần từ khóa vì dãy 11 số dễ trùng số khác
    _Rule("SDT", _PHONE_SHAPE, v.is_old_mobile, needs_context=True),
    _Rule("MST", re.compile(r"(?<!\d)\d{10}(?:-?\d{3})?(?!\d)"), v.is_valid_mst),
    # MST viết tách nhóm 4-3-3 ("0312 345 678", "0312.345.678"), có thể kèm mã chi nhánh " - 001"
    _Rule("MST", re.compile(
        rf"{_NOT_AFTER_DIGITS}\d{{4}}([ .-])\d{{3}}\1\d{{3}}(?:[ \t]*[-–][ \t]*\d{{3}})?{_NOT_BEFORE_DIGITS}"
    ), v.is_valid_mst),
    # CCCD: viết liền, hoặc viết cách theo nhóm 3-3-3-3 / 4-4-4 với cùng một dấu ngăn cách
    _Rule("CCCD", re.compile(
        r"(?<!\d)\d{12}(?!\d)"
        rf"|{_NOT_AFTER_DIGITS}\d{{3}}([ .-])\d{{3}}\1\d{{3}}\1\d{{3}}{_NOT_BEFORE_DIGITS}"
        rf"|{_NOT_AFTER_DIGITS}\d{{4}}([ .-])\d{{4}}\2\d{{4}}{_NOT_BEFORE_DIGITS}"
    ), v.is_valid_cccd),
    # CMND 9 số, hoặc CMND 12 số (cùng cấu trúc CCCD): dãy 9 số rất phổ biến (mã hàng, số tiền) nên bắt buộc có
    # từ khóa. Số 12 chữ số đứng sau "CMND" mang loại CMND (theo nhãn trên giấy tờ); sau "CCCD" thì luật CCCD thắng
    _Rule("CMND", re.compile(
        r"(?<!\d)\d{9}(?!\d)|(?<!\d)\d{12}(?!\d)"
        rf"|{_NOT_AFTER_DIGITS}\d{{3}}([ .-])\d{{3}}\1\d{{3}}(?:\1\d{{3}})?{_NOT_BEFORE_DIGITS}"
        rf"|{_NOT_AFTER_DIGITS}\d{{4}}([ .-])\d{{4}}\2\d{{4}}{_NOT_BEFORE_DIGITS}"
    ), v.is_valid_cmnd, needs_context=True),
    _Rule("SO_THE", re.compile(r"(?<!\d)(?:\d[\s-]?){12,18}\d(?!\d)"), v.is_valid_luhn),
    # Số tài khoản: không có quy tắc kiểm tra chung, chỉ nhận khi có "STK" hoặc tên ngân hàng (Mục 3.4.1)
    _Rule("STK", re.compile(rf"{_NOT_AFTER_DIGITS}\d(?:[ .-]?\d){{7,18}}{_NOT_BEFORE_DIGITS}"),
          v.is_valid_bank_account, needs_context=True),
]

# Khi hai thực thể regex trùng đúng một đoạn (ví dụ dãy 10 số vừa là số di động hợp lệ
# vừa đúng chữ số kiểm tra của MST, khoảng 9% số di động rơi vào trường hợp này),
# loại có từ khóa ngữ cảnh gần hơn thắng; nếu không có, xét theo thứ hạng bên dưới.
# CCCD xếp trên SO_THE: thẻ thanh toán 12 số rất hiếm, và "thẻ căn cước" chứa cả hai từ khóa.
# BHYT, hộ chiếu có hình dạng riêng; BHXH (dãy số) xếp trên MST, STK: 10 số có nhãn BHXH thì là mã BHXH
_TYPE_RANK = {"EMAIL": 9, "BHYT": 8, "HO_CHIEU": 8, "CCCD": 6, "CMND": 5, "BHXH": 4.5, "STK": 4, "SO_THE": 3,
              "SDT": 2, "MST": 1}

_BANKS = (
    "ngân hàng", "ngan hang", "bank", "vietcombank", "vcb", "vietinbank", "bidv", "agribank",
    "techcombank", "tcb", "mbbank", "mb bank", "vpbank", "acb", "sacombank", "tpbank", "shb", "hdbank",
    "vib", "ocb", "msb", "seabank", "eximbank", "lpbank", "lienvietpostbank", "scb", "abbank",
    "namabank", "nam á", "bac a bank", "bắc á", "pvcombank", "kienlongbank", "baovietbank",
    "vietabank", "ncb", "đông á", "dongabank", "oceanbank", "gpbank", "cbbank", "shinhan",
    "woori", "hsbc", "standard chartered", "uob", "vrb", "cake", "timo",
)

# Từ khóa đứng TRƯỚC thực thể (trong _CONTEXT_WINDOW ký tự)
# Số bàn và tổng đài: theo hướng dẫn gán nhãn (eval/huong-dan-gan-nhan.md), số của tổ chức là thông tin liên hệ công
# khai, không phải dữ liệu cá nhân, nên mặc định KHÔNG che. Phòng ban muốn che bật {"landline_numbers": True}.
_LANDLINE_RULES: list[_Rule] = [
    # Số cố định dạng mới (028 3823 4567, (024) 3xxx xxxx, +84 28...): 11 số, mã vùng hợp lệ
    _Rule("SDT", _PHONE_SHAPE, v.is_valid_landline),
    # Hình dạng điện thoại không có quy tắc riêng (mã vùng cũ (08) 3823 4567...): bắt buộc có từ khóa
    _Rule("SDT", _PHONE_SHAPE, v.is_phone_number, needs_context=True),
    # Tổng đài 1800/1900: dễ trùng dãy số khác nên bắt buộc có từ khóa
    _Rule("SDT", re.compile(r"(?<!\d)1[89]00(?:[\s.-]?\d){4,6}(?!\d)"), v.is_valid_hotline, needs_context=True),
]

_CONTEXT_KEYWORDS: dict[str, tuple[str, ...]] = {
    "MST": ("mst", "mã số thuế", "ma so thue", "mã số doanh nghiệp", "mã doanh nghiệp", "tax", "tax code"),
    # "cmnd" không còn là từ khóa của CCCD: số 12 chữ số đứng sau "CMND" mang loại CMND (luật CMND 12 số)
    "CCCD": ("cccd", "căn cước", "can cuoc", "định danh", "dinh danh", "id"),
    "CMND": ("cmnd", "cmtnd", "chứng minh", "chung minh", "chứng minh nhân dân", "cmt"),
    "SDT": ("sđt", "sdt", "điện thoại", "dien thoai", "đt", "dt", "phone", "telephone", "hotline", "zalo", "tel",
            "mobile", "di động", "fax", "tổng đài", "tong dai", "đường dây nóng", "liên hệ", "lien he", "số máy"),
    "SO_THE": ("số thẻ", "so the", "thẻ", "card", "visa", "mastercard", "jcb"),
    "STK": ("stk", "số tài khoản", "so tai khoan", "tài khoản số", "tài khoản", "tk", "số tk", "account")
    + _BANKS,
    # Chỉ dùng để xếp ưu tiên khi chồng lấn; luật nhận các loại này nằm ở labeled_ids.py
    "HO_CHIEU": ("hộ chiếu", "ho chieu", "passport"),
    "BHXH": ("bhxh", "bảo hiểm xã hội", "bao hiem xa hoi", "sổ bảo hiểm", "social insurance"),
    "BHYT": ("bhyt", "bảo hiểm y tế", "bao hiem y te", "health insurance"),
}
# Từ khóa đứng SAU thực thể: "0123456789 tại Vietcombank"
_CONTEXT_KEYWORDS_AFTER: dict[str, tuple[str, ...]] = {"STK": _BANKS}
# Từ khóa phủ định: dãy 12 số đứng sau "mã đơn hàng" là mã đơn, không phải CCCD,
# trừ khi có từ khóa CCCD gần hơn
_NEGATIVE_KEYWORDS: dict[str, tuple[str, ...]] = {
    "CCCD": ("mã đơn", "đơn hàng", "hóa đơn", "hoá đơn", "mã hàng", "mã sản phẩm", "sku", "số hợp đồng",
             "mã vận đơn", "vận đơn", "mã giao dịch", "mã gd", "order", "invoice", "serial", "số seri",
             "mã hồ sơ", "mã tra cứu", "tracking"),
}
_CONTEXT_WINDOW = 40  # số ký tự trước/sau thực thể được xét


def _keyword_regex(words: tuple[str, ...]) -> re.Pattern[str]:
    # Khớp nguyên từ: "tel" không khớp trong "hotel", "đt" không khớp trong "sđt"
    alts = "|".join(re.escape(w) for w in sorted(set(words), key=len, reverse=True))
    return re.compile(rf"(?<!\w)(?:{alts})(?!\w)")


_CTX_BEFORE = {t: _keyword_regex(w) for t, w in _CONTEXT_KEYWORDS.items()}
_CTX_AFTER = {t: _keyword_regex(w) for t, w in _CONTEXT_KEYWORDS_AFTER.items()}
_CTX_NEGATIVE = {t: _keyword_regex(w) for t, w in _NEGATIVE_KEYWORDS.items()}


def _distance_before(text: str, start: int, pattern: re.Pattern[str] | None) -> int | None:
    """Khoảng cách từ từ khóa gần nhất phía trước tới thực thể, None nếu không có.

    Bỏ qua từ khóa bị ngăn bởi một dãy số khác: trong "MST: 0101234567, SĐT: 0912345678",
    từ khóa "MST" thuộc về số thứ nhất, không phải số thứ hai.
    """
    if pattern is None:
        return None
    window = text[max(0, start - _CONTEXT_WINDOW):start].casefold()
    best = None
    for m in pattern.finditer(window):
        if not any(ch.isdigit() for ch in window[m.end():]):
            best = len(window) - m.end()
    return best


def _distance_after(text: str, end: int, pattern: re.Pattern[str] | None) -> int | None:
    if pattern is None:
        return None
    window = text[end:end + _CONTEXT_WINDOW].casefold()
    m = pattern.search(window)
    if m is None or any(ch.isdigit() for ch in window[:m.start()]):
        return None
    return m.start()


def _context_distance(text: str, e: Entity) -> int | None:
    found = [
        d for d in (
            _distance_before(text, e.start, _CTX_BEFORE.get(e.type)),
            _distance_after(text, e.end, _CTX_AFTER.get(e.type)),
        ) if d is not None
    ]
    return min(found) if found else None


def normalize(text: str) -> str:
    """Đưa văn bản về Unicode dạng dựng sẵn (NFC) trước mọi bước nhận diện."""
    return unicodedata.normalize("NFC", text)


def _detect_regex(text: str, landline: bool = False) -> list[Entity]:
    found: list[Entity] = []
    for rule in _RULES + (_LANDLINE_RULES if landline else []):
        for m in rule.pattern.finditer(text):
            if rule.check is not None and not rule.check(m.group()):
                continue
            e = Entity(m.start(), m.end(), rule.type, m.group(), 1.0, EntitySource.REGEX)
            positive = _context_distance(text, e)
            if rule.needs_context and positive is None:
                continue
            negative = _distance_before(text, e.start, _CTX_NEGATIVE.get(rule.type))
            if negative is not None and (positive is None or negative < positive):
                continue
            found.append(e)
    return found


# Số định danh đã qua luật có kiểm tra hợp lệ hoặc nhãn trường (nguồn REGEX)
IDENTIFIER_TYPES = frozenset({"EMAIL", "SDT", "MST", "CCCD", "CMND", "SO_THE", "STK", "HO_CHIEU", "BHXH", "BHYT"})
_PIECE_TRIM = " \t\n\r,;:-–|/()"
# Mảnh còn lại chỉ là nhãn trường ("ĐT", "Fax") sau khi tách số ra: không giữ làm thực thể
_FIELD_WORDS = frozenset({"đt", "sđt", "dt", "sdt", "tel", "fax", "mst", "stk", "tk", "email", "e-mail", "điện thoại",
                          "di động", "mobile", "phone", "hotline", "cccd", "cmnd", "số", "số tk", "mã số thuế"})


def _is_identifier(e: Entity) -> bool:
    return e.source == EntitySource.REGEX and e.type in IDENTIFIER_TYPES


def _carve_identifiers(text: str, entities: list[Entity]) -> list[Entity]:
    """Tách số định danh ra khỏi thực thể dài chồng lên nó, thay vì để một bên thắng cả cụm.

    Trước đây "Địa chỉ: 12 Lê Lợi, Q1 ĐT 0912345678" là một địa chỉ (luật địa chỉ có nguồn REGEX, đoạn dài hơn
    thắng), nên số điện thoại bị che dưới loại DIA_CHI; còn khi mô hình bắt một họ tên dính vào email thì regex
    thắng và cả họ tên bị bỏ. Nay số định danh giữ đúng loại, phần chữ hai bên được giữ thành các mảnh cùng loại.
    """
    ids = [e for e in entities if _is_identifier(e)]
    if not ids:
        return entities
    out: list[Entity] = []
    for e in entities:
        cuts = sorted((i.start, i.end) for i in ids if i.start < e.end and i.end > e.start) if not _is_identifier(e) else []
        if not cuts:
            out.append(e)
            continue
        pos = e.start
        for a, b in cuts + [(e.end, e.end)]:
            lo, hi = pos, min(max(a, pos), e.end)
            while lo < hi and text[lo] in _PIECE_TRIM:
                lo += 1
            while hi > lo and text[hi - 1] in _PIECE_TRIM:
                hi -= 1
            piece = text[lo:hi]
            if (sum(ch.isalpha() for ch in piece) >= 2
                    and " ".join(piece.casefold().strip(".").split()) not in _FIELD_WORDS):
                out.append(Entity(lo, hi, e.type, piece, e.score, e.source, e.flags))
            pos = max(pos, b)
    return out


def _resolve_overlaps(text: str, entities: list[Entity]) -> list[Entity]:
    """Khi hai thực thể chồng lấn (Mục 3.4.3): trước hết tách số định danh khỏi thực thể chữ chồng lên nó
    (_carve_identifiers); còn lại ưu tiên regex, rồi đoạn dài hơn, rồi loại có từ khóa ngữ cảnh gần hơn,
    rồi thứ hạng loại (_TYPE_RANK), cuối cùng là điểm cao hơn."""
    entities = _carve_identifiers(text, entities)

    def priority(e: Entity) -> tuple[int, int, int, int, int, float]:
        dist = _context_distance(text, e)
        return (
            1 if e.source == EntitySource.REGEX else 0,
            e.end - e.start,
            1 if dist is not None else 0,
            -dist if dist is not None else 0,
            _TYPE_RANK.get(e.type, 0),
            e.score,
        )

    kept: list[Entity] = []
    for e in sorted(entities, key=priority, reverse=True):
        if all(e.end <= k.start or e.start >= k.end for k in kept):
            kept.append(e)
    return sorted(kept, key=lambda e: e.start)


def _drop_excluded(entities: list[Entity], exclude: list[str]) -> list[Entity]:
    """Danh sách loại trừ của quản trị viên (tên chính công ty, sản phẩm công khai): không ẩn danh."""
    if not exclude:
        return entities
    banned = {" ".join(normalize(w).split()).casefold() for w in exclude}
    return [e for e in entities if " ".join(e.text.split()).casefold() not in banned]


def _rule_entities(text: str, policy: dict[str, Any]) -> list[Entity]:
    """Nguồn luật: mọi bước nhận diện không cần mô hình. `text` đã chuẩn hóa NFC."""
    # Địa chỉ sau nhãn ("Địa chỉ:", "Address:") và tên doanh nghiệp có loại hình pháp lý: bắt bằng quy tắc,
    # thắng các mảnh mô hình bắt được và không phụ thuộc điểm của mô hình
    entities = (_detect_regex(text, bool(policy.get("landline_numbers", False))) + detect_labeled_ids(text) + detect_labeled_addresses(text)
                + detect_company_names(text))
    if policy.get("unaccented_names", True):
        # W2: "Nguyen Van An", "TRAN THI HOA" (họ tên bỏ dấu). Tắt bằng policy {"unaccented_names": False} để đối chứng.
        entities += detect_unaccented_names(text)
    if policy.get("regex"):
        entities += detect_regex_rules(text, policy["regex"])
    if policy.get("keywords"):
        entities += detect_keywords(text, policy["keywords"])
    return entities


def _link_and_propagate(text: str, resolved: list[Entity], policy: dict[str, Any], exclude: list[str]) -> list[Entity]:
    if policy.get("link_names", True):
        # W1: "anh Khoa" sau khi tài liệu đã có "Trần Minh Khoa". Tắt bằng policy {"link_names": False} khi cần đo đối chứng.
        resolved = sorted(resolved + _drop_excluded(link_short_names(text, resolved), exclude), key=lambda e: e.start)
    if policy.get("propagate_values", True):
        # Lan che: mọi lần xuất hiện khác của giá trị đã nhận (họ tên IN HOA ở khối ký, số viết lại không từ khóa).
        # Tắt bằng policy {"propagate_values": False} khi cần đo đối chứng.
        resolved = sorted(resolved + _drop_excluded(propagate_values(text, resolved), exclude), key=lambda e: e.start)
    return resolved


def detect(text: str, policy: dict[str, Any] | None = None, model: Any | None = None) -> list[Entity]:
    r"""Trả danh sách thực thể nhạy cảm trong văn bản, sắp theo vị trí.

    Vị trí tính trên normalize(text), không phải trên text truyền vào. Mọi bước sau
    (tô sáng, ẩn danh) phải dùng văn bản đã chuẩn hóa, nếu không sẽ lệch vị trí và lộ dữ liệu.

    policy: cấu hình chính sách của phòng ban (VL13):
        {"labels": [{"code": "MA_DU_AN", "prompt": "project code", "threshold": 0.5}],   # mô hình
         "regex": [{"code": "MA_DU_AN", "pattern": "PH-\d{4}-\d{3}"}],                 # D1, chạy bằng RE2
         "keywords": [{"code": "MA_DU_AN", "terms": ["Phượng Hoàng"], "fold": True}],     # D2, luôn bắt
         "exclude": ["Tên công ty mình"],
         "link_names": True,                                                              # W1, mặc định bật
         "unaccented_names": True,                                                        # W2, mặc định bật
         "propagate_values": True,                                                        # lan che, mặc định bật
         "landline_numbers": False}                                                       # số bàn/tổng đài, mặc định tắt
    Nhãn regex và từ khóa chạy cả khi không có mô hình.
    model: mô hình NER theo giao diện ner.NerModel (ví dụ ner.GlinerModel). None thì chỉ chạy regex.
    """
    text = normalize(text)
    policy = policy or {}
    entities = _rule_entities(text, policy)
    if model is not None:
        from .ner import detect_with_model, labels_from_policy

        entities += detect_with_model(text, model, labels_from_policy(policy))
    exclude = policy.get("exclude") or []
    resolved = _resolve_overlaps(text, _drop_excluded(entities, exclude))
    return _link_and_propagate(text, resolved, policy, exclude)


@dataclass(frozen=True)
class HybridResult:
    entities: list[Entity]   # tự che (kể cả tự che có cờ dong_thuan, xung_dot)
    suspects: list[Suspect]  # cần duyệt, chưa che


def detect_hybrid(
    text: str,
    policy: dict[str, Any] | None = None,
    model: Any | None = None,
    second: Any | None = None,
    *,
    candidate_floor: float = 0.30,
    second_min_score: float | None = None,
) -> HybridResult:
    """Kiến trúc nhận diện lai (Q17): ba nguồn -> Fusion -> bộ luật chọn -> định tuyến.

    Nguồn 1 là luật (như detect), nguồn 2 là GLiNER (`model`, gồm ứng viên dưới ngưỡng từ `candidate_floor`),
    nguồn 3 là OpenMed (`second`, giao diện second_detector.WordModel, ngưỡng `second_min_score`, mặc định DEFAULT_MIN_SCORE).
    Phần tự che luôn CHỨA phần tự che của detect() cùng chính sách và mô hình (xét theo ký tự): hàm này chỉ thêm.
    detect() giữ nguyên, hàm này không thay nó.
    """
    from .chon_ket_qua import chon
    from .dinh_tuyen import bao_dam_chua_cu, dinh_tuyen
    from .fusion import gom_cum
    from .ner import gliner_candidates, labels_from_policy
    from .second_detector import DEFAULT_MIN_SCORE, _coverage, openmed_candidates

    text = normalize(text)
    policy = policy or {}
    exclude = policy.get("exclude") or []
    rules = _drop_excluded(_rule_entities(text, policy), exclude)
    gliner: list[Entity] = []
    if model is not None:
        gliner = _drop_excluded(
            gliner_candidates(text, model, labels_from_policy(policy), floor=candidate_floor), exclude)
    openmed: list[Entity] = []
    if second is not None:
        min_score = DEFAULT_MIN_SCORE if second_min_score is None else second_min_score
        openmed = _drop_excluded(openmed_candidates(text, second, min_score=min_score), exclude)

    # Phần tự che của luồng cũ: nguồn luật + GLiNER đạt ngưỡng (đúng bằng đầu vào của detect() trước W1 và lan che)
    cu = _resolve_overlaps(text, rules + [e for e in gliner if not e.flags])

    # Tách số định danh khỏi thực thể chữ rồi gom, chọn, định tuyến
    candidates = _carve_identifiers(text, rules + gliner + openmed)
    ket_qua = [k for cum in gom_cum(candidates) for k in chon(text, cum)]
    auto, suspects = dinh_tuyen(text, ket_qua)

    resolved = bao_dam_chua_cu(text, cu, auto)
    final = _link_and_propagate(text, resolved, policy, exclude)
    # W1 và lan che chạy trên tập mới có thể không sinh lại đúng những gì chúng sinh trên tập cũ: bảo đảm lần nữa
    reference = _link_and_propagate(text, cu, policy, exclude)
    final = bao_dam_chua_cu(text, reference, final)

    kept: list[Suspect] = []
    for s in suspects:
        ratio, uncovered = _coverage(text, s.start, s.end, final)
        if len(re.sub(r"[\W_]+", "", uncovered)) < 2:
            continue   # đã được che gần hết, phần dư chỉ là dấu câu hoặc lệch biên
        kept.append(s)
    merged = _merge_suspects(text, kept)
    result: list[Suspect] = []
    for s in merged:
        ratio, _ = _coverage(text, s.start, s.end, final)
        result.append(dataclasses.replace(s, reason="sot" if ratio == 0 else "che_mot_phan", covered=round(ratio, 4)))
    return HybridResult(final, result)


def _merge_suspects(text: str, suspects: list[Suspect]) -> list[Suspect]:
    """Gộp các Suspect chồng lấn (theo thành phần liên thông) thành một: khoảng là hợp, type và source của Suspect dài nhất
    (hòa thì điểm cao hơn), score cao nhất, source_labels là hợp. reason và covered do người gọi tính lại."""
    comps: list[list[Suspect]] = []
    end = -1
    for s in sorted(suspects, key=lambda x: (x.start, x.end)):
        if comps and s.start < end:
            comps[-1].append(s)
            end = max(end, s.end)
        else:
            comps.append([s])
            end = s.end
    out: list[Suspect] = []
    for comp in comps:
        if len(comp) == 1:
            out.append(comp[0])
            continue
        lo, hi = min(s.start for s in comp), max(s.end for s in comp)
        lead = max(comp, key=lambda s: (s.end - s.start, s.score))
        labels = tuple(sorted({x for s in comp for x in s.source_labels}))
        out.append(dataclasses.replace(lead, start=lo, end=hi, text=text[lo:hi], score=max(s.score for s in comp),
                                       source_labels=labels))
    return out
