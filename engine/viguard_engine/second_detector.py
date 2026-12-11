"""Bộ dò thứ hai ở tầng "nghi ngờ" (Hướng 3: phát hiện cái mô hình chính bỏ sót).

Chạy một mô hình gán nhãn token khác nguồn (OpenMed PII tiếng Việt, DeBERTa-v3-base) cạnh luồng detect().
Chỗ nào mô hình này thấy mà danh sách thực thể hiện có chưa che thì trả về như một *nghi ngờ*
cho người duyệt quyết định. Module này KHÔNG tự che, KHÔNG sửa detect(), KHÔNG đổi Entity,
nên các số đo đã báo cáo không thay đổi. Mặc định không ai gọi nó: phải chủ động gọi find_suspects().

Luồng xử lý trên một văn bản đã chuẩn hóa NFC (vị trí tính trên normalize(text), như detect()):
  1. Mô hình trả nhãn theo từ (WordPred): cắt cửa sổ theo token, mỗi token lấy dự đoán ở cửa sổ có nhiều ngữ cảnh nhất,
     rồi gom các token con về từ (tiếng Việt, nhất là chữ IN HOA, bị chẻ rất vụn nên nhãn từng token lộn xộn).
  2. Gom xác suất theo loại của ViGuard (FIRSTNAME, MIDDLENAME, LASTNAME cùng thành HO_TEN), chọn loại thắng.
  3. Nối các từ liền nhau cùng loại thành cụm; làm sạch (bỏ dấu câu hai đầu, danh xưng, vai trò hợp đồng, cơ quan nhà nước).
  4. Trừ phần đã nằm trong thực thể hiện có: còn lại là nghi ngờ ("sot") hoặc đã che một phần ("che_mot_phan").

Mô hình được bọc sau giao diện WordModel để test không cần torch.
Cần transformers + torch chỉ khi tạo TokenClassifierModel (đã có sẵn cùng GLiNER).
"""

from __future__ import annotations

import re
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Mapping, Protocol

from .detect import _drop_excluded, normalize
from .entities import Entity, EntitySource, Suspect
from .ner import _clean, _extend_addresses

# Ánh xạ từ nhãn của mô hình sang mã loại của ViGuard. Loại không có trong bảng (ngày thường, tiền, giờ, giới tính,
# chiều cao, nghề nghiệp, danh xưng...) bị bỏ vì không phải dữ liệu cần che.
# NGAY_SINH và DINH_DANH chưa có bộ dò riêng trong ViGuard: chỉ dùng để gợi ý cho người duyệt.
DEFAULT_LABEL_MAP: dict[str, str] = {
    "FIRSTNAME": "HO_TEN", "MIDDLENAME": "HO_TEN", "LASTNAME": "HO_TEN",
    "PHONE": "SDT",
    "EMAIL": "EMAIL",
    "BANKACCOUNT": "STK", "IBAN": "STK",
    "CREDITCARD": "SO_THE",
    "SSN": "DINH_DANH",
    "DATEOFBIRTH": "NGAY_SINH",
    "STREET": "DIA_CHI", "BUILDINGNUMBER": "DIA_CHI", "CITY": "DIA_CHI", "COUNTY": "DIA_CHI",
    "STATE": "DIA_CHI", "SECONDARYADDRESS": "DIA_CHI", "ZIPCODE": "DIA_CHI",
    "ORGANIZATION": "TO_CHUC",
}

# Ngưỡng điểm tối thiểu để thành nghi ngờ. Chưa chỉnh theo dữ liệu nào; chọn 0,5 vì mô hình hay cho điểm khoảng 0,5
# với tên IN HOA. Chỉnh trên tập phát triển, không chỉnh trên tập kiểm thử đã khóa.
DEFAULT_MIN_SCORE = 0.5

_NUMERIC_TYPES = frozenset({"SDT", "STK", "SO_THE", "DINH_DANH"})
_EDGE_PUNCT = ".,;:!?()[]{}<>\"'“”‘’«»-–—/\\|"
_SAME_LINE_GAP = re.compile(r"[ \t]{1,3}")


@dataclass(frozen=True)
class WordPred:
    """Dự đoán của mô hình cho một từ (đoạn không chứa khoảng trắng) trong văn bản.

    probs: nhãn đầy đủ ("B-PHONE", "I-PHONE", "O"...) -> xác suất. Có thể bỏ nhãn xác suất rất nhỏ.
    """

    start: int
    end: int
    probs: Mapping[str, float]


class WordModel(Protocol):
    """Giao diện chung của bộ dò thứ hai: trả dự đoán theo từ cho cả văn bản."""

    name: str
    inside_types: frozenset[str]   # loại có nhãn I- riêng ("PHONE"); loại chỉ có B- thì từ liền nhau thuộc một cụm

    def predict_words(self, text: str) -> list[WordPred]:
        ...


# --- Giải mã dự đoán theo từ thành cụm ---

@dataclass
class _Run:
    vtype: str
    start: int
    end: int
    scores: list[float]
    labels: list[str]
    last_open_type: str   # loại gốc của mô hình ở từ cuối cụm


def _word_decision(pred: WordPred, label_map: Mapping[str, str], min_score: float) -> tuple[str, float, str, str] | None:
    """Chọn loại ViGuard cho một từ: (loại, điểm, tiền tố B/I, loại gốc của mô hình) hoặc None nếu không phải nghi ngờ.

    Cộng xác suất theo loại ViGuard để họ, tên đệm và tên (mô hình tách ba nhãn, mỗi nhãn chỉ ~0,3) không triệt nhau.
    Từ chỉ được nhận khi điểm nhóm đạt ngưỡng và hơn cả xác suất "không phải" lẫn loại không cần che.
    """
    groups: dict[str, float] = {}
    best_label: dict[str, tuple[float, str]] = {}
    competitor = float(pred.probs.get("O", 0.0))
    for label, p in pred.probs.items():
        if label == "O":
            continue
        prefix, _, open_type = label.partition("-")
        vtype = label_map.get(open_type)
        if vtype is None:
            competitor = max(competitor, float(p))
            continue
        groups[vtype] = groups.get(vtype, 0.0) + float(p)
        if vtype not in best_label or p > best_label[vtype][0]:
            best_label[vtype] = (float(p), label)
    if not groups:
        return None
    vtype = max(groups, key=groups.__getitem__)
    score = min(groups[vtype], 1.0)
    if score < min_score or score <= competitor:
        return None
    label = best_label[vtype][1]
    prefix, _, open_type = label.partition("-")
    return vtype, score, prefix, open_type


def decode_runs(
    text: str,
    words: Iterable[WordPred],
    inside_types: frozenset[str] | set[str],
    label_map: Mapping[str, str] = DEFAULT_LABEL_MAP,
    min_score: float = DEFAULT_MIN_SCORE,
) -> list[_Run]:
    """Nối các từ liền nhau cùng loại thành cụm. Từ nhãn B- của loại có I- riêng mở cụm mới (hai số điện thoại liền nhau)."""
    runs: list[_Run] = []
    current: _Run | None = None
    for w in sorted(words, key=lambda x: x.start):
        decision = _word_decision(w, label_map, min_score)
        if decision is None:
            current = None
            continue
        vtype, score, prefix, open_type = decision
        joinable = (
            current is not None
            and current.vtype == vtype
            and _SAME_LINE_GAP.fullmatch(text[current.end:w.start]) is not None
            and not (prefix == "B" and open_type in inside_types and current.last_open_type == open_type)
        )
        if joinable:
            assert current is not None
            current.end = w.end
            current.scores.append(score)
            current.labels.append(f"{prefix}-{open_type}")
            current.last_open_type = open_type
        else:
            current = _Run(vtype, w.start, w.end, [score], [f"{prefix}-{open_type}"], open_type)
            runs.append(current)
    return runs


# --- Làm sạch và đối chiếu với thực thể hiện có ---

def _trim(text: str, start: int, end: int) -> tuple[int, int]:
    while start < end and (text[start].isspace() or text[start] in _EDGE_PUNCT):
        start += 1
    while end > start and (text[end - 1].isspace() or text[end - 1] in _EDGE_PUNCT):
        end -= 1
    return start, end


# Lõi của cụm số: chỉ chữ số và dấu phân cách của loại đó. "0310567896/HĐVC" (từ dính mã hợp đồng) chỉ lấy "0310567896".
_NUMERIC_CORE = re.compile(r"\+?\(?\d(?:[\d .\-()]*\d)?")
_DATE_CORE = re.compile(r"\d(?:[\d/.\-]*\d)?")


def _numeric_core(text: str, start: int, end: int, vtype: str) -> tuple[int, int] | None:
    if vtype not in _NUMERIC_TYPES and vtype != "NGAY_SINH":
        return start, end
    m = (_DATE_CORE if vtype == "NGAY_SINH" else _NUMERIC_CORE).search(text, start, end)
    return (m.start(), m.end()) if m else None


def _plausible(vtype: str, piece: str) -> bool:
    """Loại bỏ cụm quá ngắn hoặc sai dạng: một chữ số lẻ không phải số điện thoại, một năm đứng riêng ("2010")
    không phải ngày sinh, tên không thể toàn chữ số."""
    letters = sum(ch.isalpha() for ch in piece)
    digits = sum(ch.isdigit() for ch in piece)
    if vtype in _NUMERIC_TYPES or vtype == "NGAY_SINH":
        return digits >= 6
    if vtype == "EMAIL":
        return "@" in piece and letters >= 2
    if vtype == "DIA_CHI":
        return letters >= 2 and len(piece) >= 4
    return letters >= 2 and digits <= letters   # HO_TEN, TO_CHUC


def _coverage(text: str, start: int, end: int, entities: list[Entity]) -> tuple[float, str]:
    """(tỉ lệ ký tự đã được phủ, phần chưa phủ ghép lại) của khoảng start..end."""
    covered = [False] * (end - start)
    for e in entities:
        for i in range(max(start, e.start), min(end, e.end)):
            covered[i - start] = True
    uncovered = "".join(ch for ch, c in zip(text[start:end], covered) if not c)
    return sum(covered) / max(end - start, 1), uncovered


# --- Bộ lọc luật cho gợi ý (tùy chọn, mặc định tắt) ---
# Cùng ý tưởng với lớp 1: mô hình đề xuất, luật xác nhận. Ba nhóm luật, bật riêng được để đo từng nhóm:
#   "trung":     bỏ gợi ý trùng giá trị với một thực thể lớp 1 đã che (cùng giá trị che rồi, không cần hỏi lại).
#   "hinh_thuc": số/ngày/email phải đúng dạng của loại đó (số thẻ qua Luhn, ngày sinh là ngày có thật...).
#   "ngu_canh":  tên người, tổ chức, địa chỉ phải có dấu hiệu của loại đó (viết hoa từ, loại hình pháp lý, từ chỉ địa giới)
#                hoặc đứng sau danh xưng/nhãn.
# Các luật viết từ hiểu biết chung về văn bản tiếng Việt, chưa chỉnh theo kết quả đo nào.
SUSPECT_RULES = ("trung", "hinh_thuc", "ngu_canh")

# Các mẫu dưới đây viết KHÔNG DẤU và so khớp trên văn bản đã bỏ dấu (custom.fold), để chạy đúng cả với văn bản không dấu.
_PRE_NAME = re.compile(
    r"(?:ong|ba|anh|chi|co|chu|bac|mr\.?|mrs\.?|ms\.?|ho\s+(?:va\s+)?ten|nguoi\s+dai\s+dien|dai\s+dien|giam\s+doc"
    r"|chu\s+tich|ke\s+toan|sinh\s+vien|hoc\s+sinh|benh\s+nhan|khach\s+hang|nguoi\s+lao\s+dong|nhan\s+vien)\s*[:\-]?\s*$")
_PRE_ORG = re.compile(r"(?:don\s+vi|to\s+chuc|co\s+quan|noi\s+lam\s+viec|ten\s+cong\s+ty|ben\s+[a-e])\s*[:\-]?\s*$")
_ORG_WORD = re.compile(
    r"cong\s+ty|tnhh|co\s+phan|\bcp\b|\bjsc\b|\bltd\b|\bco\.|\bcorp|\binc\b|\bllc\b|company|limited|tap\s+doan|group"
    r"|doanh\s+nghiep|ngan\s+hang|bank|truong|benh\s+vien|hop\s+tac\s+xa|chi\s+nhanh|trung\s+tam|\bvien\b|van\s+phong"
    r"|\bhoi\b|quy\b|nha\s+may|xi\s+nghiep")
_ADDR_WORD = re.compile(
    r"phuong|\bxa\b|quan\b|huyen|thi\s+xa|thi\s+tran|thanh\s+pho|\btp\b|tinh\b|duong|\bpho\b|\bngo\b|ngach|\bhem\b"
    r"|\bthon\b|\bxom\b|\bap\b|\bkhu\b|\bto\s+\d|\bso\b|street|road|district|ward|city|province|viet\s+nam|vietnam"
    r"|\bst\b|\bave")


def _same_line_before(text: str, start: int, width: int = 40) -> str:
    from .custom import fold
    chunk = text[max(0, start - width):start]
    return fold(chunk.rsplit("\n", 1)[-1])


def _norm_value(value: str) -> str:
    return re.sub(r"[\W_]+", "", value, flags=re.UNICODE).casefold()


def _form_ok(s: Suspect) -> bool:
    from . import validators as v
    return v.form_ok(s.type, s.text)


def _context_ok(text: str, s: Suspect) -> bool:
    from .custom import fold
    before = _same_line_before(text, s.start)
    if s.type == "HO_TEN":
        if _PRE_NAME.search(before):
            return True
        words = s.text.split()
        return len(words) >= 2 and all(w[:1].isupper() for w in words if w[:1].isalpha())
    if s.type == "TO_CHUC":
        return _ORG_WORD.search(fold(s.text)) is not None or _PRE_ORG.search(before) is not None
    if s.type == "DIA_CHI":
        return any(ch.isdigit() for ch in s.text) or _ADDR_WORD.search(fold(s.text)) is not None
    return True


def filter_suspects(text: str, suspects: list[Suspect], entities: list[Entity],
                    rules: Iterable[str] = SUSPECT_RULES) -> tuple[list[Suspect], list[tuple[Suspect, str]]]:
    """Luồng cũ (lớp 2): từ CK07f chỉ dùng để đo so sánh; sản phẩm dùng `detect_hybrid`.

    Lọc gợi ý bằng luật. Trả (giữ lại, bị loại kèm tên luật). `text` đã chuẩn hóa NFC, cùng hệ vị trí với gợi ý."""
    active = set(rules)
    unknown = active - set(SUSPECT_RULES)
    if unknown:
        raise ValueError(f"Luật không có: {sorted(unknown)}")
    masked = {_norm_value(e.text) for e in entities}
    kept: list[Suspect] = []
    dropped: list[tuple[Suspect, str]] = []
    for s in suspects:
        if "trung" in active and _norm_value(s.text) in masked:
            dropped.append((s, "trung"))
        elif "hinh_thuc" in active and not _form_ok(s):
            dropped.append((s, "hinh_thuc"))
        elif "ngu_canh" in active and not _context_ok(text, s):
            dropped.append((s, "ngu_canh"))
        else:
            kept.append(s)
    return kept, dropped


def _decode_candidates(
    text: str,
    model: WordModel,
    mapping: Mapping[str, str],
    min_score: float,
    source: EntitySource,
) -> list[tuple[Entity, tuple[str, ...]]]:
    """Lõi chung của find_suspects và openmed_candidates: dự đoán theo từ -> cụm đã làm sạch, cắt lõi số, nối địa chỉ.

    `text` đã chuẩn hóa NFC. Trả (thực thể, nhãn gốc của mô hình) cho cụm hợp lý; chưa đối chiếu với thực thể nào có sẵn.
    """
    runs = decode_runs(text, model.predict_words(text), model.inside_types, mapping, min_score)

    # Cụm địa chỉ do mô hình cắt vụn: nối và mở rộng sang phường/quận/thành phố như với GLiNER (ner._extend_addresses)
    pieces: list[tuple[Entity, tuple[str, ...]]] = []
    for r in runs:
        start, end = _trim(text, r.start, r.end)
        if start >= end:
            continue
        if r.vtype in ("HO_TEN", "TO_CHUC"):
            cleaned = _clean(text, start, end, r.vtype)
            if cleaned is None:
                continue
            start, end = cleaned
        core = _numeric_core(text, start, end, r.vtype)
        if core is None:
            continue
        start, end = core
        # Địa chỉ kiểm tra sau khi nối: "12" (số nhà) tự nó không hợp lý nhưng "12 Lê Lợi" thì có
        if r.vtype != "DIA_CHI" and not _plausible(r.vtype, text[start:end]):
            continue
        score = sum(r.scores) / len(r.scores)
        pieces.append((Entity(start, end, r.vtype, text[start:end], score, source), tuple(sorted(set(r.labels)))))

    merged = _extend_addresses(text, [e for e, _ in pieces])
    candidates: list[tuple[Entity, tuple[str, ...]]] = []
    for e in merged:
        # Nhãn gốc của cụm = hợp nhãn của mọi mảnh nằm trong cụm (địa chỉ nối từ nhiều mảnh)
        lb = tuple(sorted({x for p, labels in pieces if p.type == e.type and p.start < e.end and p.end > e.start
                           for x in labels}))
        if _plausible(e.type, e.text):
            candidates.append((e, lb))
    return candidates


def find_suspects(
    text: str,
    entities: list[Entity],
    model: WordModel,
    *,
    min_score: float = DEFAULT_MIN_SCORE,
    label_map: Mapping[str, str] | None = None,
    exclude: list[str] | None = None,
    rules: Iterable[str] | None = None,
) -> list[Suspect]:
    """Luồng cũ (lớp 2): từ CK07f chỉ dùng để đo so sánh; sản phẩm dùng `detect_hybrid`.

    Trả các chỗ bộ dò thứ hai thấy mà `entities` (kết quả detect) chưa che đủ, sắp theo vị trí.

    text: văn bản bất kỳ, được chuẩn hóa NFC; `entities` phải tính trên chính normalize(text), như detect().
    exclude: danh sách loại trừ của quản trị viên (tên công ty mình, sản phẩm công khai), cùng ý nghĩa với detect().
    rules: tên các nhóm luật lọc gợi ý (xem SUSPECT_RULES); None (mặc định) = không lọc, giữ hành vi cũ.
    Không sửa `entities`, không gọi mạng, không ghi gì ra đĩa.
    """
    text = normalize(text)
    if not text.strip():
        return []
    mapping = DEFAULT_LABEL_MAP if label_map is None else label_map
    candidates = _decode_candidates(text, model, mapping, min_score, EntitySource.NER)

    suspects: list[Suspect] = []
    for e, lb in candidates:
        ratio, uncovered = _coverage(text, e.start, e.end, entities)
        if len(re.sub(r"[\W_]+", "", uncovered)) < 2:
            continue   # đã phủ gần hết, phần dư chỉ là dấu câu hoặc lệch biên
        suspects.append(Suspect(e.start, e.end, e.type, e.text, round(e.score, 4),
                                "sot" if ratio == 0 else "che_mot_phan", round(ratio, 4), lb))

    suspects = _drop_excluded(suspects, exclude or [])   # type: ignore[arg-type]  # chỉ dùng thuộc tính .text
    if rules is not None:
        suspects, _ = filter_suspects(text, suspects, entities, rules)   # lọc trước khi chọn cụm không chồng lấn
    kept: list[Suspect] = []
    for s in sorted(suspects, key=lambda x: (-x.score, -(x.end - x.start))):
        if all(s.end <= k.start or s.start >= k.end for k in kept):
            kept.append(s)
    return sorted(kept, key=lambda x: x.start)


def openmed_candidates(
    text: str,
    model: WordModel,
    *,
    min_score: float = DEFAULT_MIN_SCORE,
    label_map: Mapping[str, str] | None = None,
    exclude: list[str] | None = None,
) -> list[Entity]:
    """Nguồn OpenMed của kiến trúc lai (Q17): mọi dự đoán đã ánh xạ sang mã ViGuard, sắp theo vị trí.

    Dùng cùng phần giải mã với find_suspects (chuẩn hóa, gom từ thành cụm, làm sạch, cắt lõi số, nối địa chỉ) nhưng
    KHÔNG đối chiếu với thực thể lớp 1 và KHÔNG lọc luật: khoảng đã được che vẫn được trả, để Fusion thấy đồng thuận.
    Chỉ chọn không chồng lấn trong nội bộ OpenMed (điểm cao hơn, rồi khoảng dài hơn). Trả cả NGAY_SINH và DINH_DANH:
    việc chúng không tự che do định tuyến quyết định (Q5), không phải do nguồn này.
    Điểm là trung bình điểm các từ trong cụm; chỉ so sánh được trong cùng mô hình. Không gọi mạng, không ghi đĩa.
    """
    text = normalize(text)
    if not text.strip():
        return []
    mapping = DEFAULT_LABEL_MAP if label_map is None else label_map
    found = [e for e, _ in _decode_candidates(text, model, mapping, min_score, EntitySource.OPENMED)]
    found = _drop_excluded(found, exclude or [])
    kept: list[Entity] = []
    for e in sorted(found, key=lambda x: (-x.score, -(x.end - x.start))):
        if all(e.end <= k.start or e.start >= k.end for k in kept):
            kept.append(e)
    return sorted(kept, key=lambda x: (x.start, x.end))


# --- Mô hình thật ---

def accept_suspects(entities: list[Entity], suspects: list[Suspect]) -> list[Entity]:
    """Luồng cũ (lớp 2): từ CK07f chỉ dùng để đo so sánh; sản phẩm dùng `detect_hybrid`.

    Kết quả khi người duyệt chấp nhận các nghi ngờ `suspects`.

    Thực thể hiện có bị một nghi ngờ phủ lên (chồng lấn) thì được thay bằng nghi ngờ; phần còn lại giữ nguyên.
    Dùng để đo cận "chấp nhận hết"; không phải đường tự che của ViGuard.
    """
    keep = [e for e in entities if not any(e.start < s.end and s.start < e.end for s in suspects)]
    added = [Entity(s.start, s.end, s.type, s.text, s.score, EntitySource.NER) for s in suspects]
    return sorted(keep + added, key=lambda e: (e.start, e.end))


class TokenClassifierModel:
    """OpenMed-PII-Vietnamese-SuperClinical-Base-184M-v1 (xem docs/tai-nguyen.md). Nạp một lần, chạy không mạng.

    Mô hình giới hạn 512 token: văn bản dài được cắt cửa sổ gối đầu theo token (không theo từ như GLiNER, vì tiếng
    Việt tốn nhiều token con). Mỗi token lấy dự đoán ở cửa sổ mà nó xa mép nhất.
    word_mode: "first" lấy token con chữ-số đầu tiên của từ (cách huấn luyện thông thường); "max" lấy xác suất lớn nhất
    của từng nhãn qua các token con (nhạy hơn, nhiễu hơn).
    """

    def __init__(self, path: str | Path, *, batch_size: int = 4, window: int = 510, overlap: int = 64,
                 word_mode: str = "first") -> None:
        if word_mode not in ("first", "max"):
            raise ValueError("word_mode phải là 'first' hoặc 'max'")
        if not 0 <= overlap < window <= 510:
            raise ValueError("Cần 0 <= overlap < window <= 510 (512 trừ hai token đặc biệt)")
        import torch
        from transformers import AutoModelForTokenClassification, AutoTokenizer

        self._torch = torch
        self.name = Path(path).name
        self.batch_size, self.window, self.overlap, self.word_mode = batch_size, window, overlap, word_mode
        self._tok = AutoTokenizer.from_pretrained(str(path), local_files_only=True)
        if not getattr(self._tok, "is_fast", False):
            raise RuntimeError("Cần tokenizer nhanh (có offset_mapping) để quy đổi vị trí về văn bản")
        self._model = AutoModelForTokenClassification.from_pretrained(str(path), local_files_only=True)
        self._model.eval()
        self._id2label: dict[int, str] = {int(k): v for k, v in self._model.config.id2label.items()}
        self.inside_types = frozenset(v.partition("-")[2] for v in self._id2label.values() if v.startswith("I-"))
        self._lock = threading.Lock()   # một mô hình dùng chung, chạy lần lượt như GlinerModel

    def _token_probs(self, ids: list[int]) -> Any:
        """Ma trận xác suất (số token x số nhãn), mỗi token lấy từ cửa sổ có nhiều ngữ cảnh nhất."""
        torch = self._torch
        n, num = len(ids), len(self._id2label)
        probs = torch.zeros(n, num)
        edge = torch.full((n,), -1)
        windows: list[tuple[int, int]] = []
        step = self.window - self.overlap
        start = 0
        while True:
            end = min(start + self.window, n)
            windows.append((start, end))
            if end == n:
                break
            start += step
        cls, sep, pad = self._tok.cls_token_id, self._tok.sep_token_id, self._tok.pad_token_id
        for b in range(0, len(windows), self.batch_size):
            batch = windows[b:b + self.batch_size]
            width = max(e - s for s, e in batch) + 2
            input_ids = torch.full((len(batch), width), pad, dtype=torch.long)
            mask = torch.zeros((len(batch), width), dtype=torch.long)
            for i, (s, e) in enumerate(batch):
                seq = [cls, *ids[s:e], sep]
                input_ids[i, :len(seq)] = torch.tensor(seq)
                mask[i, :len(seq)] = 1
            with torch.no_grad():
                out = self._model(input_ids=input_ids, attention_mask=mask).logits.softmax(-1)
            for i, (s, e) in enumerate(batch):
                length = e - s
                dist = torch.minimum(torch.arange(length), length - 1 - torch.arange(length))
                better = dist > edge[s:e]
                probs[s:e][better] = out[i, 1:1 + length][better]
                edge[s:e][better] = dist[better]
        return probs

    def predict_words(self, text: str) -> list[WordPred]:
        words = [(m.start(), m.end()) for m in re.finditer(r"\S+", text)]
        if not words:
            return []
        with self._lock:
            enc = self._tok(text, return_offsets_mapping=True, add_special_tokens=False)
            ids, offsets = enc["input_ids"], enc["offset_mapping"]
            if not ids:
                return []
            probs = self._token_probs(ids)

        # Gán token vào từ. Offset của token con có thể chứa khoảng trắng đứng trước: cắt đi.
        members: list[list[int]] = [[] for _ in words]
        wi = 0
        for ti, (a, b) in enumerate(offsets):
            while a < b and text[a].isspace():
                a += 1
            if a >= b or not any(ch.isalnum() for ch in text[a:b]):
                continue   # token đặc biệt, khoảng trắng hoặc chỉ dấu câu: không quyết định nhãn của từ
            while wi < len(words) and words[wi][1] <= a:
                wi += 1
            if wi < len(words) and words[wi][0] <= a:
                members[wi].append(ti)

        result: list[WordPred] = []
        for (ws, we), toks in zip(words, members):
            if not toks:
                continue
            if self.word_mode == "first":
                vec = probs[toks[0]]
            else:
                vec = probs[toks].max(0).values
                vec[0] = probs[toks, 0].mean()   # nhãn "O": lấy trung bình để không bị một token con đẩy lên
            keep = {self._id2label[i]: float(p) for i, p in enumerate(vec.tolist()) if p >= 0.01 or i == 0}
            result.append(WordPred(ws, we, keep))
        return result
