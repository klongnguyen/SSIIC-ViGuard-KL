"""Nhận diện thực thể phi cấu trúc bằng mô hình (việc VL09, Mục 3.4.2 và 3.8.3 của báo cáo).

Luồng xử lý cho một văn bản đã chuẩn hóa NFC:
  1. Mở rộng tạm viết tắt địa chỉ (P. -> Phường, TP. -> Thành phố, Cty -> Công ty), giữ bảng quy đổi vị trí.
  2. Cắt thành các đoạn W từ, gối đầu O từ (công thức 3.4), chạy mô hình theo lô.
  3. Quy đổi vị trí về văn bản gốc, gộp kết quả trùng ở vùng gối đầu, lọc theo ngưỡng riêng của từng nhãn.
  4. Nối các mảnh địa chỉ bị mô hình cắt rời và mở rộng tới hết đơn vị hành chính phía sau.

Mô hình được bọc sau giao diện NerModel để thay hoặc thêm mô hình khác (NlpHUST ở CK07) mà không sửa detect().
Thư viện gliner chỉ được nạp khi tạo GlinerModel, nên engine vẫn chạy được (chỉ regex) khi chưa cài.
"""

from __future__ import annotations

import re
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from .entities import Entity, EntitySource

# Độ dài đoạn và phần gối đầu, tính theo từ (âm tiết) tách bằng khoảng trắng.
# Báo cáo nêu 350–400 từ; chọn thấp hơn vì bộ tách từ của GLiNER còn tách cả dấu câu và tiếng Việt
# tốn nhiều token con. TV1 chỉnh lại theo số đo ở VL01/VL19.
CHUNK_WORDS = 250
OVERLAP_WORDS = 50


@dataclass(frozen=True)
class Label:
    code: str          # mã loại trong hệ thống, ví dụ HO_TEN
    prompt: str        # tên nhãn truyền cho mô hình, tiếng Anh nghĩa rõ (Mục 3.4.2)
    threshold: float = 0.5


# Ngưỡng ban đầu trong khoảng 0,40–0,55 của báo cáo, chưa đo; chỉnh theo VL01/VL19
DEFAULT_LABELS: tuple[Label, ...] = (
    Label("HO_TEN", "person name", 0.50),
    Label("TO_CHUC", "organization", 0.50),
    Label("DIA_CHI", "address", 0.45),
)


class NerModel(Protocol):
    """Giao diện chung cho mọi mô hình nhận diện thực thể."""

    name: str

    def predict(self, texts: list[str], prompts: list[str], threshold: float) -> list[list[dict[str, Any]]]:
        """Trả, cho từng đoạn văn bản, danh sách dict có start, end (vị trí ký tự trong đoạn), label, score."""
        ...


class GlinerModel:
    """gliner_multi-v2.1 (quyết định Q10). Nạp một lần, dùng chung cho mọi yêu cầu.

    Chạy không mạng cần đặt trước khi khởi động tiến trình:
        HF_HUB_CACHE=<thư mục mo-hinh>/hf-cache   HF_HUB_OFFLINE=1
    vì GLiNER đọc tokenizer theo tên "microsoft/mdeberta-v3-base" (xem docs/tai-nguyen.md).
    """

    def __init__(self, path: str | Path, batch_size: int = 4) -> None:
        from gliner import GLiNER

        self.name = Path(path).name
        self.batch_size = batch_size
        self._model = GLiNER.from_pretrained(str(path))
        self._model.eval()
        # Các luồng của threadpool dùng chung một mô hình: chạy lần lượt. Bản thân PyTorch đã dùng
        # hết các nhân CPU cho một lần suy luận, nên chạy song song không nhanh hơn mà còn tốn RAM.
        self._lock = threading.Lock()

    def predict(self, texts: list[str], prompts: list[str], threshold: float) -> list[list[dict[str, Any]]]:
        with self._lock:
            return self._model.inference(texts, prompts, threshold=threshold, batch_size=self.batch_size)


def labels_from_policy(policy: dict[str, Any]) -> list[Label]:
    """Nhãn mặc định, cộng hoặc ghi đè bằng nhãn trong chính sách (theo mã loại)."""
    labels = {lb.code: lb for lb in DEFAULT_LABELS}
    for item in policy.get("labels") or []:
        code = item["code"]
        base = labels.get(code)
        labels[code] = Label(
            code=code,
            prompt=item.get("prompt") or (base.prompt if base else code.lower().replace("_", " ")),
            threshold=float(item.get("threshold", base.threshold if base else 0.5)),
        )
    return list(labels.values())


# --- 1. Mở rộng viết tắt, giữ bảng quy đổi vị trí ---

_ABBR = re.compile(r"(?<!\w)(TP|Tp|TX|P|Q)\.[ \t]?|(?<!\w)(?:Cty|cty|CTY)(?!\w)\.?")
_EXPANSIONS = {"TP": "Thành phố", "Tp": "Thành phố", "TX": "Thị xã", "P": "Phường", "Q": "Quận"}


def _should_expand(text: str, m: re.Match[str]) -> bool:
    """Chỉ mở rộng khi chắc là địa chỉ: "P. Kế toán" là Phòng, "TP. Kinh doanh" là Trưởng phòng."""
    if m.group(1) is None:  # Cty
        return True
    nxt = text[m.end():m.end() + 3]
    if not nxt or not (nxt[0].isupper() or nxt[0].isdigit()):
        return False
    before = text[:m.start()].rstrip()
    after_comma = before.endswith(",")
    if m.group(1) in ("P", "Q"):
        return after_comma or nxt[0].isdigit()
    prev_word = before.rsplit(None, 1)[-1].casefold() if before else ""
    return after_comma or nxt.startswith("HCM") or prev_word in ("tại", "ở", "về", "đến", "thuộc")


def expand_abbreviations(text: str) -> tuple[str, list[int], list[int]]:
    """Trả (văn bản đã mở rộng, start_map, end_map).

    start_map[i]: vị trí trong văn bản gốc của một thực thể bắt đầu ở ký tự i của văn bản mở rộng.
    end_map[j]:   vị trí trong văn bản gốc của một thực thể kết thúc ở j (không tính).
    Thực thể bắt đầu hoặc kết thúc giữa một cụm đã mở rộng được kéo ra biên của cụm gốc.
    """
    out: list[str] = []
    start_map: list[int] = []
    end_map: list[int] = [0]
    cursor = 0

    def keep(a: int, b: int) -> None:
        out.append(text[a:b])
        for k in range(a, b):
            start_map.append(k)
            end_map.append(k + 1)

    for m in _ABBR.finditer(text):
        if not _should_expand(text, m):
            continue
        keep(cursor, m.start())
        word = _EXPANSIONS[m.group(1)] if m.group(1) else "Công ty"
        # Thêm khoảng trắng sau từ mở rộng nếu bản gốc có, hoặc nếu viết liền ("TP.HCM" -> "Thành phố HCM")
        spaced = m.group()[-1].isspace() or not text[m.end():m.end() + 1].isspace()
        repl = word + (" " if spaced else "")
        out.append(repl)
        start_map.extend([m.start()] * len(repl))
        # Thực thể kết thúc giữa từ mở rộng thì lấy hết cụm gốc (không tính khoảng trắng cuối)
        orig_end = m.start() + len(m.group().rstrip())
        end_map.extend([orig_end] * len(word) + ([m.end()] if spaced else []))
        cursor = m.end()
    keep(cursor, len(text))
    return "".join(out), start_map, end_map


# --- 2. Cắt đoạn gối đầu ---

def chunk_spans(text: str, words: int = CHUNK_WORDS, overlap: int = OVERLAP_WORDS) -> list[tuple[int, int]]:
    """Cắt văn bản thành các đoạn `words` từ, gối đầu `overlap` từ. Trả (vị trí đầu, vị trí cuối) từng đoạn.

    Văn bản N từ (N > words) cho ceil((N - overlap) / (words - overlap)) đoạn, công thức (3.4).
    """
    if not 0 <= overlap < words:
        raise ValueError("Cần 0 <= overlap < words")
    bounds = [(m.start(), m.end()) for m in re.finditer(r"\S+", text)]
    if len(bounds) <= words:
        return [(0, len(text))] if bounds else []
    spans = []
    step = words - overlap
    for first in range(0, len(bounds), step):
        last = min(first + words, len(bounds)) - 1
        spans.append((bounds[first][0], bounds[last][1]))
        if last == len(bounds) - 1:
            break
    return spans


# --- 4. Nối và mở rộng địa chỉ ---

_ADMIN_PREFIX = re.compile(
    r"[ \t]*,[ \t]*(?:(?:Phường|Xã|Thị trấn|Quận|Huyện|Thị xã|Thành phố|Tỉnh|Ấp|Thôn|Xóm|Khóm|Bản|Tổ|Khu phố|Khu)[ \t]+"
    r"|(?:TP|TX|P|Q)\.[ \t]?)",
    re.IGNORECASE,
)
# Đơn vị nhỏ hay nằm giữa hai mảnh mô hình bắt được: "Quốc lộ 51, Khu 5, Ấp 10, xã Phước An"
_UNIT_GAP = re.compile(
    r"[ \t]*,[ \t]*(?:(?:Khu phố|Khu|Ấp|Thôn|Xóm|Khóm|Bản|Tổ|Lô|Số|Tầng|Đường|Phố|Ngõ|Ngách|Hẻm|Kiệt)[ \t]+"
    r"[\w/.-]+(?:[ \t]+[\w/.-]+){0,3}[ \t]*,[ \t]*){1,3}",
    re.IGNORECASE,
)
_COUNTRY = re.compile(r"[ \t]*,[ \t]*(?:Việt Nam|Viet Nam|Vietnam)(?!\w)", re.IGNORECASE)
_WORD = re.compile(r"\w+")


def _admin_name_end(text: str, pos: int) -> int | None:
    """Tên đơn vị hành chính: các từ viết hoa chữ đầu hoặc là số ("Hồ Chí Minh", "Bến Thành", "1")."""
    end = None
    while (m := _WORD.match(text, pos)) and (m.group()[0].isupper() or m.group()[0].isdigit()):
        end = m.end()
        if not text.startswith(" ", end):
            break
        pos = end + 1
    return end


def _extend_addresses(text: str, entities: list[Entity]) -> list[Entity]:
    """Mô hình hay cắt địa chỉ dài thành nhiều mảnh hoặc bỏ sót phần cuối (chạy thử sót "TP. Hồ Chí Minh").

    Nối các mảnh DIA_CHI chỉ cách nhau bởi dấu phẩy, khoảng trắng; rồi mở rộng sang các cụm
    ", <Phường/Quận/TP.> <Tên viết hoa>" ngay phía sau. Không mở rộng tới dấu chấm câu như cách
    đơn giản, vì dễ nuốt cả phần câu không phải địa chỉ.
    """
    addresses = sorted((e for e in entities if e.type == "DIA_CHI"), key=lambda e: e.start)
    others = [e for e in entities if e.type != "DIA_CHI"]
    merged: list[Entity] = []
    for e in addresses:
        gap = text[merged[-1].end:e.start] if merged else None
        if gap is not None and (re.fullmatch(r"[\s,]{0,3}", gap) or _UNIT_GAP.fullmatch(gap)):
            prev = merged.pop()
            e = Entity(prev.start, max(prev.end, e.end), "DIA_CHI", "", min(prev.score, e.score), prev.source, prev.flags)
        merged.append(e)
    result = []
    for e in merged:
        end = e.end
        while (m := _ADMIN_PREFIX.match(text, end)) and (name_end := _admin_name_end(text, m.end())):
            end = name_end
        if m := _COUNTRY.match(text, end):
            end = m.end()
        result.append(Entity(e.start, end, e.type, text[e.start:end], e.score, e.source, e.flags))
    return others + result


# --- Hậu xử lý ---

# Cụm chung trong hợp đồng mà mô hình hay nhận nhầm là tổ chức/người (chạy thử: "Hai bên" bị bắt 80 lần
# trong một hợp đồng dài). Không phải dữ liệu nhạy cảm nên bỏ qua.
_GENERIC_TERMS = frozenset({
    "hai bên", "các bên", "mỗi bên", "bên a", "bên b", "bên c", "bên mua", "bên bán", "bên thuê",
    "bên cho thuê", "bên giao", "bên nhận", "công ty", "khách hàng", "người lao động",
    "người sử dụng lao động", "ngân hàng", "đối tác", "nhà cung cấp", "đại diện", "người đại diện",
    # Danh từ chỉ vai trò người làm việc (quan sát trên giao diện: "Nhân viên" bị bắt là họ tên)
    "nhân viên", "cán bộ", "cán bộ nhân viên", "cán bộ, nhân viên", "nhân sự", "người lao động",
})
# Danh xưng đứng trước họ tên: giữ lại ngoài mã để công cụ AI vẫn xưng hô đúng ("ông [HO_TEN_1]")
_HONORIFIC = re.compile(r"(?:ông|bà|anh|chị|cô|chú|em|bác|Mr\.?|Mrs\.?|Ms\.?)\s+", re.IGNORECASE)


# Vai trò trong hợp đồng song ngữ: "Party A", "the Buyer", "bên cung cấp dịch vụ" (chạy thử một hợp đồng
# song ngữ: "Party B" bị bắt là tổ chức 16 lần, "party A" 9 lần)
_ROLE = re.compile(
    r"(?:bên|party|the party)\s+[a-e]"
    r"|bên\s+(?:vay|cho vay|bảo lãnh|cung cấp(?: dịch vụ)?|sử dụng(?: dịch vụ)?|đặt hàng|vận chuyển|thuê dịch vụ"
    r"|bảo hiểm|được bảo hiểm|ủy quyền|uỷ quyền|nhận ủy quyền|nhận uỷ quyền|chuyển nhượng|nhận chuyển nhượng)"
    r"|(?:the\s+)?(?:parties|both parties|each party|either party|other party|buyer|seller|purchaser|vendor"
    r"|lessor|lessee|landlord|tenant|employer|employee|contractor|subcontractor|supplier|customer|client"
    r"|company|borrower|lender|guarantor)"
)
# Cơ quan nhà nước nêu ở phần căn cứ pháp lý, nơi giải quyết tranh chấp: thông tin công khai, không phải dữ liệu
# cá nhân hay bí mật doanh nghiệp. Che đi chỉ làm bản che khó đọc ("theo Thông tư của [TO_CHUC_3]").
_PUBLIC_BODY = re.compile(
    r"(?:liên\s+)?bộ\s+\w|(?:the\s+)?(?:joint\s+)?ministry\s+of\b|(?:the\s+)?ministries\b"
    r"|t(?:oà|òa|oa)\s+án|viện\s+kiểm\s+sát|(?:the\s+)?(?:supreme\s+)?people'?s\s+(?:court|procuracy)"
    r"|(?:the\s+)?(?:supreme|economic)\s+court|quốc\s+hội|chính\s+phủ|(?:the\s+)?national\s+assembly"
    r"|(?:the\s+)?government\b|thủ\s+tướng|(?:the\s+)?prime\s+minister|ngân\s+hàng\s+nhà\s+nước"
    r"|(?:the\s+)?state\s+bank\s+of\b|tổng\s+cục\s|(?:chi\s+)?cục\s+thuế|(?:the\s+)?tax\s+department"
    r"|(?:ủy|uỷ)\s+ban\s+nhân\s+dân|ubnd\b|(?:the\s+)?people'?s\s+committee"
    r"|phòng\s+đăng\s+ký\s+kinh\s+doanh|(?:the\s+)?business\s+registration\s+office"
    r"|sở\s+(?:kế\s+hoạch|tài\s+chính|tư\s+pháp|công\s+thương|lao\s+động|y\s+tế|giáo\s+dục|xây\s+dựng"
    r"|tài\s+nguyên|giao\s+thông|nội\s+vụ|thông\s+tin)"
)


# "ĐẠI DIỆN BÊN A", "Người đại diện của Bên B": tiêu đề khối ký, chỉ là vai trò (chạy thử một hợp đồng: bị bắt là tổ chức)
_REPRESENTATIVE = re.compile(r"(?:người\s+)?đại\s+diện(?:\s+(?:của|cho))?\s+")


def _is_role(phrase: str) -> bool:
    if phrase in _GENERIC_TERMS or _ROLE.fullmatch(phrase):
        return True
    m = _REPRESENTATIVE.match(phrase)
    if m is None:
        return False
    rest = phrase[m.end():]
    return rest in _GENERIC_TERMS or bool(_ROLE.fullmatch(rest))


def _clean(text: str, start: int, end: int, code: str) -> tuple[int, int] | None:
    if code == "HO_TEN" and (m := _HONORIFIC.match(text, start)) and m.end() < end:
        start = m.end()
    phrase = " ".join(text[start:end].split()).casefold()
    if _is_role(phrase):
        return None
    if code == "TO_CHUC" and _PUBLIC_BODY.match(phrase):
        return None
    return start, end


# --- Ghép lại ---

BELOW_THRESHOLD_FLAG = "duoi_nguong"   # cờ trên ứng viên GLiNER có điểm dưới ngưỡng của nhãn (kiến trúc lai, Q17)
CANDIDATE_FLOOR = 0.30                 # sàn điểm mặc định của ứng viên GLiNER (chốt ở CK07f, khóa bằng eval/khoa_cau_hinh_lai.py)


def _model_entities(
    text: str,
    model: NerModel,
    labels: list[Label],
    words: int,
    overlap: int,
    floor: float | None,
) -> list[Entity]:
    """Lõi chung của detect_with_model và gliner_candidates.

    floor None: chỉ giữ dự đoán đạt ngưỡng của nhãn, gọi mô hình với ngưỡng thấp nhất của các nhãn (luồng cũ).
    floor số: giữ dự đoán có điểm >= min(floor, ngưỡng nhãn) và gọi mô hình với min(floor, ngưỡng thấp nhất);
    dự đoán dưới ngưỡng nhãn mang cờ BELOW_THRESHOLD_FLAG.
    """
    if not labels or not text.strip():
        return []
    expanded, start_map, end_map = expand_abbreviations(text)
    spans = chunk_spans(expanded, words, overlap)
    by_prompt = {lb.prompt: lb for lb in labels}
    call_threshold = min(lb.threshold for lb in labels)
    if floor is not None:
        call_threshold = min(floor, call_threshold)
    predictions = model.predict([expanded[a:b] for a, b in spans], list(by_prompt), call_threshold)

    best: dict[tuple[int, int, str], Entity] = {}
    for (offset, _), preds in zip(spans, predictions):
        for p in preds:
            label = by_prompt.get(p["label"])
            if label is None:
                continue
            keep_from = label.threshold if floor is None else min(floor, label.threshold)
            if p["score"] < keep_from:
                continue
            start = start_map[offset + p["start"]]
            end = end_map[offset + p["end"]]
            # Bỏ khoảng trắng thừa ở hai đầu sau khi quy đổi
            while start < end and text[start].isspace():
                start += 1
            while end > start and text[end - 1].isspace():
                end -= 1
            if start >= end or (span := _clean(text, start, end, label.code)) is None:
                continue
            start, end = span
            key = (start, end, label.code)
            if key not in best or p["score"] > best[key].score:  # trùng ở vùng gối đầu: giữ điểm cao hơn
                flags = (BELOW_THRESHOLD_FLAG,) if p["score"] < label.threshold else ()
                best[key] = Entity(start, end, label.code, text[start:end], float(p["score"]), EntitySource.GLINER, flags)
    # Nối/mở rộng địa chỉ riêng từng nhóm: mảnh dưới ngưỡng không được nối vào mảnh đạt ngưỡng, để nhóm đạt ngưỡng
    # đúng bằng kết quả của luồng cũ (floor None: nhóm dưới ngưỡng rỗng, giống hệt trước đây).
    passing = [e for e in best.values() if not e.flags]
    below = [e for e in best.values() if e.flags]
    return _extend_addresses(text, passing) + (_extend_addresses(text, below) if below else [])


def detect_with_model(
    text: str,
    model: NerModel,
    labels: list[Label],
    words: int = CHUNK_WORDS,
    overlap: int = OVERLAP_WORDS,
) -> list[Entity]:
    """Chạy mô hình trên văn bản đã chuẩn hóa NFC, trả thực thể với vị trí trên chính văn bản đó."""
    return _model_entities(text, model, labels, words, overlap, None)


def gliner_candidates(
    text: str,
    model: NerModel,
    labels: list[Label] | None = None,
    *,
    floor: float = CANDIDATE_FLOOR,
    words: int = CHUNK_WORDS,
    overlap: int = OVERLAP_WORDS,
) -> list[Entity]:
    """Ứng viên của nguồn GLiNER cho kiến trúc lai: gồm cả dự đoán dưới ngưỡng của nhãn nhưng có điểm >= `floor`.

    Xử lý như detect_with_model (chia đoạn, làm sạch, gộp, nối địa chỉ); ứng viên dưới ngưỡng nhãn mang
    flags=("duoi_nguong",). Phần đạt ngưỡng trùng với kết quả của detect_with_model. labels None: DEFAULT_LABELS.
    Không tự che gì: người gọi quyết định số phận ứng viên dưới ngưỡng.
    """
    return _model_entities(text, model, list(DEFAULT_LABELS) if labels is None else labels, words, overlap, floor)
