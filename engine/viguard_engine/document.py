"""Tài liệu có vị trí nguồn; PDF đầu ra chỉ chứa pixel đã xử lý, XLSX chỉ quét."""
from __future__ import annotations

import io
import math
import unicodedata
import zipfile
from dataclasses import dataclass, field

from .entities import Entity

MAX_PAGES = 40
MAX_PIXELS = 10_000_000
MAX_TOTAL_PIXELS = 60_000_000
MAX_MEMORY = 32 << 20
MAX_TEXT = 200_000


class DocumentRejected(ValueError):
    pass


@dataclass
class Unit:
    start: int
    end: int
    text: str
    page: int | None = None
    box: list[float] | None = None  # tọa độ chuẩn hóa trên ảnh xem trước
    location: str | None = None
    score: float | None = None


@dataclass
class Page:
    png: bytes
    width: int
    height: int
    blocked: bool = False
    ocr_limited: bool = False
    image_boxes: list[list[float]] = field(default_factory=list)  # ảnh nhúng trong PDF (tọa độ chuẩn hóa), cho S2


@dataclass
class Document:
    kind: str
    text: str = ""
    units: list[Unit] = field(default_factory=list)
    pages: list[Page] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    suggested_regions: list[dict] = field(default_factory=list)  # S2: vùng chữ ký đề xuất để người duyệt xem

    def add(self, value: str, **kwargs) -> None:
        value = unicodedata.normalize("NFC", value)
        if not value:
            return
        start = len(self.text)
        if start + len(value) + 1 > MAX_TEXT or len(self.units) >= 50_000:
            raise DocumentRejected("Tài liệu có quá nhiều chữ hoặc ô; hãy chia tệp nhỏ hơn.")
        self.units.append(Unit(start, start + len(value), value, **kwargs))
        self.text += value + "\n"


def file_kind(data: bytes) -> str:
    if data.startswith(b"%PDF-"):
        return "pdf"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if data.startswith(b"PK\x03\x04"):
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                names = set(archive.namelist())
                if "xl/workbook.xml" in names:
                    if "word/document.xml" in names:
                        raise DocumentRejected("Gói tài liệu có cấu trúc không rõ loại.")
                    return "xlsx"
        except zipfile.BadZipFile:
            pass  # bộ xử lý DOCX sẽ kiểm tra gói và trả lỗi như trước
        return "docx"
    raise DocumentRejected("Chỉ nhận DOCX, PDF, XLSX, PNG hoặc JPEG theo nội dung tệp.")


def image_bytes(image) -> bytes:
    out = io.BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


def valid_box(box) -> list[float]:
    if not isinstance(box, (list, tuple)) or len(box) != 4:
        raise DocumentRejected("Vùng che không hợp lệ.")
    if any(isinstance(n, bool) or not isinstance(n, (int, float)) or not math.isfinite(n) for n in box):
        raise DocumentRejected("Vùng che không hợp lệ.")
    x0, y0, x1, y1 = box
    if not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1):
        raise DocumentRejected("Vùng che nằm ngoài trang.")
    return list(box)


def read_document(data: bytes, kind: str, ocr=None) -> Document:
    if kind == "xlsx":
        from .xlsx_scan import read_xlsx
        return read_xlsx(data)
    try:
        import pymupdf as fitz
        from PIL import Image, ImageOps
    except ImportError:
        raise DocumentRejected("Chưa cài bộ xử lý PDF/ảnh (engine[files]).") from None
    doc = Document(kind)
    total_pixels = 0

    def add_page(image, lines, needs_ocr, image_boxes=()):
        nonlocal total_pixels
        width, height = image.size
        total_pixels += width * height
        if width * height > MAX_PIXELS or total_pixels > MAX_TOTAL_PIXELS:
            raise DocumentRejected("Tổng kích thước trang ảnh vượt giới hạn; hãy chia tệp.")
        index = len(doc.pages)
        page = Page(image_bytes(image), width, height, image_boxes=[list(b) for b in image_boxes])
        doc.pages.append(page)
        if sum(len(p.png) for p in doc.pages) > MAX_MEMORY:
            raise DocumentRejected("Ảnh xem trước vượt giới hạn bộ nhớ; hãy chia tệp.")
        for text, box in lines:
            doc.add(text, page=index, box=valid_box(box))
        if needs_ocr:
            if ocr is None:
                page.blocked = True
                doc.warnings.append(f"Trang {index + 1}: chưa có OCR cục bộ; chỉ xuất được nếu che kín cả trang.")
            else:
                try:
                    result = ocr(page.png)
                    if not result:
                        raise DocumentRejected("OCR không trả vùng chữ.")
                    for line in result:
                        box = valid_box(line["box"])
                        score = float(line["score"])
                        if not math.isfinite(score) or not 0 <= score <= 1:
                            raise DocumentRejected("Điểm OCR không hợp lệ.")
                        value = str(line["text"])
                        if line.get("limited_charset"):
                            page.ocr_limited = True
                        doc.add(value, page=index, box=box, score=score)
                        if not value.strip() or score < 0.75:
                            page.blocked = True
                    if page.blocked:
                        doc.warnings.append(f"Trang {index + 1}: có vùng OCR chưa đọc chắc chắn; che cả trang để xuất.")
                    if page.ocr_limited:
                        doc.warnings.append(f"Trang {index + 1}: model OCR thiếu một số ký tự tiếng Việt có dấu. Phải đọc ảnh gốc và tự đánh dấu tên/địa chỉ hoặc chỗ OCR bỏ sót trước khi xác nhận.")
                except (DocumentRejected, KeyError, TypeError, ValueError):
                    page.blocked = True
                    doc.warnings.append(f"Trang {index + 1}: OCR không hoàn tất; che cả trang hoặc thử lại sau.")

    try:
        if kind in {"png", "jpeg"}:
            with Image.open(io.BytesIO(data)) as source:
                if source.width * source.height > MAX_PIXELS or getattr(source, "n_frames", 1) != 1:
                    raise DocumentRejected("Ảnh quá lớn hoặc có nhiều khung hình.")
                image = ImageOps.exif_transpose(source).convert("RGB")
                add_page(image, [], True)
        else:
            with fitz.open(stream=data, filetype="pdf") as source:
                if source.needs_pass or source.is_repaired or not 1 <= len(source) <= MAX_PAGES:
                    raise DocumentRejected("PDF có mật khẩu, lỗi cấu trúc hoặc quá nhiều trang.")
                if source.embfile_count():
                    doc.warnings.append("Bản xuất không giữ tệp đính kèm và siêu dữ liệu của PDF gốc.")
                for page in source:
                    if page.first_widget or page.first_annot:
                        raise DocumentRejected("PDF có biểu mẫu/chú thích chưa hỗ trợ; hãy xuất bản PDF tĩnh trước.")
                    rect = page.rect
                    if rect.is_empty or rect.width * rect.height * 4 > MAX_PIXELS:
                        raise DocumentRejected("Kích thước trang PDF vượt giới hạn.")
                    pix = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False, colorspace=fitz.csRGB)
                    image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
                    lines = []
                    raw = page.get_text("dict", sort=True)
                    has_images = bool(page.get_images()) or any(b["type"] == 1 for b in raw["blocks"])
                    for block in raw["blocks"]:
                        if block["type"] != 0:
                            continue
                        for line in block["lines"]:
                            value = "".join(span["text"] for span in line["spans"])
                            bounds = fitz.Rect(line["bbox"]) * page.rotation_matrix
                            bounds &= rect
                            if value.strip() and not bounds.is_empty:
                                box = [max(0, bounds.x0 / rect.width), max(0, bounds.y0 / rect.height),
                                       min(1, bounds.x1 / rect.width), min(1, bounds.y1 / rect.height)]
                                lines.append((value, box))
                    bad_text = any("\ufffd" in t or "\x00" in t for t, _ in lines)
                    image_boxes = []
                    try:
                        for info in page.get_image_info():
                            bounds = fitz.Rect(info["bbox"]) * page.rotation_matrix
                            bounds &= rect
                            if not bounds.is_empty:
                                image_boxes.append([max(0, bounds.x0 / rect.width), max(0, bounds.y0 / rect.height),
                                                    min(1, bounds.x1 / rect.width), min(1, bounds.y1 / rect.height)])
                    except Exception:  # vị trí ảnh chỉ để đề xuất vùng ký; lỗi không làm hỏng việc quét
                        image_boxes = []
                    add_page(image, lines, has_images or not lines or bad_text, image_boxes)
    except DocumentRejected:
        raise
    except Exception:
        raise DocumentRejected("Không đọc được PDF/ảnh; không xuất bản che thiếu.") from None
    doc.warnings.append("PDF xuất là bản ảnh: mất chọn/tìm chữ và hiệu lực chữ ký số. Vùng PII được che cả dòng.")
    try:  # S2: vùng nghi là chữ ký, chỉ đề xuất; lỗi phân tích không làm hỏng việc quét
        from .signature import suggest_signature_regions
        doc.suggested_regions = [r for r in suggest_signature_regions(doc) if _safe_box(r["box"])]
    except Exception:
        doc.suggested_regions = []
    if doc.suggested_regions:
        pages = sorted({r["page"] + 1 for r in doc.suggested_regions})
        doc.warnings.append(f"Nghi có chữ ký ở trang {', '.join(map(str, pages))}: đã đề xuất {len(doc.suggested_regions)} "
                            "vùng che (nhãn 'Chữ ký (đề xuất)'). Hãy xem từng trang, giữ hoặc bỏ vùng trước khi xuất.")
    return doc


def _safe_box(box) -> bool:
    try:
        valid_box(box)
        return True
    except DocumentRejected:
        return False


def mask_document(doc: Document, entities: list[Entity], regions: list[dict], reviewed_pages: list[int]) -> bytes:
    if doc.kind == "xlsx":
        raise DocumentRejected("Excel hiện chỉ quét/cảnh báo; không xuất workbook đã che.")
    if set(reviewed_pages) != set(range(len(doc.pages))):
        raise DocumentRejected("Cần duyệt từng trang trước khi xuất.")
    boxes: dict[int, list[list[float]]] = {i: [] for i in range(len(doc.pages))}
    for region in regions:
        page = region.get("page")
        if isinstance(page, bool) or not isinstance(page, int) or page not in boxes:
            raise DocumentRejected("Trang của vùng che không hợp lệ.")
        boxes[page].append(valid_box(region.get("box")))
    for entity in entities:
        if doc.text[entity.start:entity.end] != entity.text or entity.end > len(doc.text):
            raise DocumentRejected("Thực thể đã duyệt không khớp tài liệu.")
        matched = [u for u in doc.units if u.start < entity.end and entity.start < u.end]
        if not matched or any(u.page is None or u.box is None for u in matched):
            raise DocumentRejected("Không định vị được thực thể; hãy chọn vùng trên trang.")
        for unit in matched:
            boxes[unit.page].append(unit.box)
    import pymupdf as fitz
    from PIL import Image, ImageDraw
    with fitz.open() as output:
        for number, page in enumerate(doc.pages):
            if page.blocked and [0, 0, 1, 1] not in boxes[number]:
                raise DocumentRejected(f"Trang {number + 1} chưa đọc đầy đủ; cần che kín cả trang hoặc quét lại.")
            image = Image.open(io.BytesIO(page.png)).convert("RGB")
            draw = ImageDraw.Draw(image)
            for x0, y0, x1, y1 in boxes[number]:
                # Lề 3px phủ dấu/nét chữ; thay pixel trước khi nhúng, không phủ lên ảnh gốc trong PDF.
                draw.rectangle((max(0, math.floor(x0 * page.width) - 3), max(0, math.floor(y0 * page.height) - 3),
                                min(page.width - 1, math.ceil(x1 * page.width) + 3),
                                min(page.height - 1, math.ceil(y1 * page.height) + 3)), fill="black")
            target = output.new_page(width=page.width / 2, height=page.height / 2)
            target.insert_image(target.rect, stream=image_bytes(image))
        result = output.tobytes(garbage=4, deflate=True)
        if len(result) > MAX_MEMORY:
            raise DocumentRejected("PDF xuất vượt giới hạn; hãy chia tài liệu.")
    return result
