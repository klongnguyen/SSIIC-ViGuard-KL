"""Chuyển vùng bôi vàng (highlight) kèm comment trong PDF thành nhãn, tương tự `comment_sang_nhan.py` cho Word.

Người gán nhãn bôi vàng đúng phần giá trị trong bản sao PDF và ghi vào comment của vùng bôi đó **một mã nhãn**
(ví dụ `HO_TEN`). Script đổi vùng bôi thành vị trí ký tự trên chữ trích.

Chữ trích dựng đúng như `read_document` của engine (PyMuPDF `get_text("dict", sort=True)`: mỗi dòng của mỗi khối
chữ, chuẩn hóa NFC, mỗi dòng kết thúc bằng "\n"), nên bộ chấm đo đúng đường PDF của sản phẩm. Chú thích không nằm trong
chữ trích, nên chữ không phụ thuộc việc tệp đã được bôi vàng hay chưa.

Hai nguồn nhãn, dùng được cùng lúc:
  1. Chú thích nằm trong tệp PDF (vùng bôi vàng kèm comment, tạo bằng Adobe/Edge/Foxit...).
  2. Nhận xét của Google Drive ("Thêm nhận xét" khi chọn chữ trong khung xem PDF của Drive). Loại này **không nằm trong tệp PDF**
     tải về; notebook lấy bằng Drive API và lưu cạnh tệp (`<tệp>.pdf.drive_comments.json`). Drive chỉ trả đoạn chữ đã chọn
     (không trả vị trí ký tự), nên script tìm đoạn đó trong chữ trích: xem `_from_drive_comments`.

Quy ước: vùng bôi vàng (highlight), gạch chân hoặc lượn sóng; comment chỉ ghi mã nhãn. Comment không phải mã nhãn bị
bỏ qua (nhãn dư). Vùng bôi không có comment là lỗi (không biết nhãn gì). Ghi chú/hình khác được bỏ qua.

Không in nội dung tài liệu (giá trị được che bớt), không dùng mạng, không chạy mô hình.
"""
from __future__ import annotations

import hashlib
import re
import unicodedata
from collections import Counter

from comment_sang_nhan import CODES, Converted, _canon, _END_PUNCT, _finish, _is_tag, _mask

MAX_PAGES = 300
_MARKUP = {8, 9, 10}  # highlight, underline, squiggly (mã loại chú thích của PDF/PyMuPDF)


def _pymupdf():
    try:
        import pymupdf
    except ImportError:
        raise ValueError("Chưa cài PyMuPDF (pip install pymupdf).") from None
    return pymupdf


def _open(data: bytes):
    fitz = _pymupdf()
    doc = fitz.open(stream=data, filetype="pdf")
    if doc.needs_pass or doc.is_repaired or not 1 <= len(doc) <= MAX_PAGES:
        doc.close()
        raise ValueError("PDF có mật khẩu, lỗi cấu trúc hoặc quá nhiều trang.")
    return fitz, doc


def _clusters(chars):
    """Nhóm ký tự gốc + dấu kết hợp đi liền để NFC từng nhóm cho cùng kết quả NFC cả dòng."""
    out = []
    for ch in chars:
        c = ch["c"]
        if out and c and unicodedata.combining(c[0]):
            out[-1]["s"] += c
        else:
            out.append({"s": c, "bbox": ch["bbox"]})
    return out


def _page_text(page, offset):
    """Chữ của một trang như engine, kèm vị trí từng cụm ký tự: (đoạn chữ, [(start, end, cx, cy)], độ dài)."""
    parts, marks, pos = [], [], offset
    for block in page.get_text("rawdict", sort=True)["blocks"]:
        if block["type"] != 0:
            continue
        for line in block["lines"]:
            chars = [ch for span in line["spans"] for ch in span["chars"]]
            value = "".join(ch["c"] for ch in chars)
            if not value.strip():
                continue
            pieces = [(unicodedata.normalize("NFC", cl["s"]), cl["bbox"]) for cl in _clusters(chars)]
            if "".join(p for p, _ in pieces) != unicodedata.normalize("NFC", value):
                raise ValueError("Chữ PDF không ổn định khi chuẩn hóa NFC; vị trí sẽ lệch.")
            for piece, (x0, y0, x1, y1) in pieces:
                marks.append((pos, pos + len(piece), (x0 + x1) / 2, (y0 + y1) / 2))
                parts.append(piece)
                pos += len(piece)
            parts.append("\n")
            pos += 1
    return "".join(parts), marks


def extract(data: bytes):
    """Trả (chữ, danh sách vị trí theo trang, cảnh báo). Ném ValueError nếu không đọc được."""
    fitz, doc = _open(data)
    try:
        text, pages, warnings = "", [], []
        for page in doc:
            if page.rotation:
                raise ValueError("Trang PDF bị xoay; chưa hỗ trợ gán nhãn.")
            chunk, marks = _page_text(page, len(text))
            text += chunk
            pages.append(marks)
        if "�" in text or "\x00" in text:
            warnings.append("Chữ PDF có ký tự lỗi (có thể cần OCR hoặc phông chữ không có ánh xạ Unicode).")
        return text, pages, warnings
    finally:
        doc.close()


def extract_text(data: bytes):
    """Cho notebook: (chữ, cảnh báo)."""
    text, _, warnings = extract(data)
    return text, warnings


def convert_pdf(data: bytes, other_comments: str = "ignore", drive_comments: list | None = None) -> Converted:
    if other_comments not in ("ignore", "error", "keep"):
        raise ValueError("other_comments phải là ignore, error hoặc keep.")
    out = Converted()
    try:
        fitz, doc = _open(data)
    except ValueError as exc:
        out.errors.append(str(exc))
        return out
    try:
        try:
            text, pages, warnings = extract(data)
        except ValueError as exc:
            out.errors.append(str(exc))
            return out
        out.text, out.text_sha256 = text, hashlib.sha256(text.encode()).hexdigest()
        out.warnings += warnings
        ignored = []
        for number, page in enumerate(doc):
            marks = pages[number]
            for annot in page.annots() or []:
                kind = annot.type[0]
                if kind not in _MARKUP:
                    continue
                label = f"Trang {number + 1}, vùng bôi"
                content = (annot.info.get("content") or "").strip()
                if not content:
                    out.errors.append(f"{label} không có comment ghi mã nhãn (không biết nhãn gì).")
                    continue
                if _canon(content) not in CODES:
                    if other_comments == "error":
                        out.errors.append(f"{label}: comment không phải mã nhãn hợp lệ: «{content[:30]}».")
                    else:
                        ignored.append(content if _is_tag(content) else "(comment tự do)")
                    continue
                code = _canon(content)
                vertices = annot.vertices or []
                rects = [fitz.Quad(vertices[i:i + 4]).rect for i in range(0, len(vertices) - 3, 4)] or [annot.rect]
                chosen = [i for i, (_, _, cx, cy) in enumerate(marks)
                          if any(r.x0 - .5 <= cx <= r.x1 + .5 and r.y0 <= cy <= r.y1 for r in rects)]
                if not chosen:
                    out.errors.append(f"{label} ({code}): không bao chữ nào (có thể trang là ảnh, cần OCR).")
                    continue
                first, last = chosen[0], chosen[-1]
                hole = [i for i in range(first, last + 1) if i not in set(chosen)
                        and not text[marks[i][0]:marks[i][1]].isspace()]
                if hole:
                    out.errors.append(f"{label} ({code}): vùng bôi không liền mạch, bỏ sót {len(hole)} ký tự bên trong "
                                      "(có thể bôi qua hai cột hoặc lệch dòng). Bôi lại cho liền.")
                    continue
                start, end = marks[first][0], marks[last][1]
                span = text[start:end]
                start, end = start + len(span) - len(span.lstrip()), end - (len(span) - len(span.rstrip()))
                if start >= end:
                    out.errors.append(f"{label} ({code}): vùng bôi chỉ có khoảng trắng.")
                    continue
                value = text[start:end]
                if value[-1] in _END_PUNCT or value[0] in _END_PUNCT:
                    out.warnings.append(f"{label} ({code}): giá trị {_mask(value)} bắt đầu hoặc kết thúc bằng dấu câu; "
                                        "hướng dẫn gán nhãn chỉ lấy phần giá trị. Kiểm tra lại vùng bôi.")
                out.entities.append({"start": start, "end": end, "type": code, "text": value})
                out.n_label_comments += 1
        if drive_comments:
            _from_drive_comments(out, drive_comments, other_comments, ignored)
        if ignored:
            kinds = ", ".join(f"{k} ×{n}" for k, n in sorted(Counter(ignored).items()))
            out.warnings.append(f"Đã bỏ qua {len(ignored)} comment/vùng bôi có nội dung không thuộc 14 mã nhãn: {kinds}.")
        _finish(out)
        return out
    finally:
        doc.close()


def _quote_regex(quote: str):
    tokens = unicodedata.normalize("NFC", quote).split()
    if not tokens:
        return None
    head = r"(?<!\w)" if re.match(r"\w", tokens[0]) else ""
    tail = r"(?!\w)" if re.search(r"\w$", tokens[-1]) else ""
    return re.compile(head + r"\s+".join(re.escape(t) for t in tokens) + tail), tokens


def _from_drive_comments(out: Converted, comments: list, other_comments: str, ignored: list) -> None:
    """Nhận xét Drive gồm mã nhãn (content) và đoạn chữ đã chọn (quoted). Gán nhãn cho đoạn đó trong chữ trích.

    Drive không cho biết vị trí ký tự nên có thể mơ hồ khi một giá trị xuất hiện nhiều lần:
      - số nhận xét ≥ số lần xuất hiện thì gán mọi lần xuất hiện; ít hơn thì vẫn gán mọi lần xuất hiện (đúng hướng dẫn
        "gán ở mọi lần nhắc") và cảnh báo;
      - xử lý đoạn dài trước đoạn ngắn, bỏ lần xuất hiện chồng lên vùng đã gán (ví dụ "An" nằm trong "Nguyễn Văn An");
      - cùng một đoạn nhưng nhãn khác nhau, hoặc không tìm thấy đoạn trong chữ PDF: lỗi.
    """
    groups: dict[str, dict] = {}
    for n, c in enumerate(comments, 1):
        content, quote = (c.get("content") or "").strip(), (c.get("quoted") or "").strip()
        label = f"Nhận xét Drive #{n}"
        if _canon(content) not in CODES:
            if other_comments == "error":
                out.errors.append(f"{label}: nội dung không phải mã nhãn hợp lệ.")
            else:
                ignored.append(content if content and _is_tag(content) else "(nhận xét tự do)")
            continue
        regex = _quote_regex(quote)
        if regex is None:
            out.errors.append(f"{label} ({_canon(content)}): không kèm đoạn chữ đã chọn nên không biết gắn vào chữ nào.")
            continue
        key = " ".join(regex[1])
        g = groups.setdefault(key, {"regex": regex[0], "labels": Counter()})
        g["labels"][_canon(content)] += 1
    taken: list[tuple[int, int]] = []
    for key in sorted(groups, key=lambda k: (-len(k), k)):
        g = groups[key]
        if len(g["labels"]) > 1:
            out.errors.append(f"Một đoạn chữ {_mask(key)} có nhận xét với nhiều nhãn khác nhau ({', '.join(sorted(g['labels']))}); "
                              "không xác định được vị trí. Chọn đoạn dài hơn cho sát ngữ cảnh.")
            continue
        (code, k), = g["labels"].items()
        matches = [m for m in g["regex"].finditer(out.text)
                   if not any(m.start() < b and m.end() > a for a, b in taken)]
        if not matches:
            out.errors.append(f"Nhận xét {code}: không tìm thấy đoạn chữ {_mask(key)} trong chữ trích của PDF "
                              "(PDF có thể đổi chữ khi trích, hoặc đoạn chữ đã bị bỏ qua vì nằm trong nhãn dài hơn).")
            continue
        if len(matches) != k:
            out.warnings.append(f"Đoạn {_mask(key)} ({code}): có {k} nhận xét nhưng {len(matches)} lần xuất hiện; "
                                "đã gán cho mọi lần xuất hiện. Kiểm tra lại nếu có chỗ không phải thực thể.")
        for m in matches:
            span = out.text[m.start():m.end()]
            start, end = m.start() + len(span) - len(span.lstrip()), m.end() - (len(span) - len(span.rstrip()))
            taken.append((start, end))
            out.entities.append({"start": start, "end": end, "type": code, "text": out.text[start:end]})
            out.n_label_comments += 1
