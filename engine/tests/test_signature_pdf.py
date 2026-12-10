"""S2: đề xuất vùng chữ ký trên trang PDF/ảnh quét. Trang thử dựng bằng Pillow/PyMuPDF, dữ liệu giả."""

import io
import math

import pytest

fitz = pytest.importorskip("pymupdf")
Image = pytest.importorskip("PIL.Image")
from PIL import ImageDraw

from viguard_engine.document import Document, Page, Unit, mask_document, read_document
from viguard_engine.signature import suggest_signature_regions
from viguard_engine.signature_anchors import fold, is_anchor, is_caption

W, H = 1190, 1684


def page_with(drawer=None):
    image = Image.new("RGB", (W, H), "white")
    if drawer:
        drawer(ImageDraw.Draw(image))
    out = io.BytesIO()
    image.save(out, format="PNG")
    return Page(out.getvalue(), W, H)


def doc_of(page, units):
    doc = Document("png", pages=[page])
    for i, (text, box, score) in enumerate(units):
        doc.units.append(Unit(i, i + len(text), text, page=0, box=box, score=score))
    return doc


def px(box):
    return [box[0] * W, box[1] * H, box[2] * W, box[3] * H]


def text_block(draw, box):
    """Giả lập vết mực của một dòng chữ đã được OCR đọc: khối đặc nhỏ."""
    x0, y0, x1, y1 = px(box)
    for x in range(int(x0), int(x1), 12):
        draw.rectangle((x, y0 + 3, x + 7, y1 - 3), fill="black")


def scribble(draw, box):
    x0, y0, x1, y1 = px(box)
    points = [(x0 + (x1 - x0) * i / 8, y0 + (y1 - y0) * (0.15 if i % 2 else 0.85)) for i in range(9)]
    draw.line(points, fill=(20, 20, 120), width=5)


ANCHOR = ("ĐẠI DIỆN BÊN A", [0.10, 0.60, 0.40, 0.62], 0.97)
CAPTION = ("(Ký, ghi rõ họ tên)", [0.10, 0.80, 0.40, 0.82], 0.96)
NAME = ("Nguyễn Văn An", [0.14, 0.84, 0.36, 0.86], 0.95)
SIGN = [0.14, 0.66, 0.36, 0.76]


def covers(region, box, tolerance=0.01):
    r = region["box"]
    return r[0] <= box[0] + tolerance and r[1] <= box[1] + tolerance and r[2] >= box[2] - tolerance and r[3] >= box[3] - tolerance


def test_fold_removes_diacritics_and_matches_ocr_without_accents():
    assert fold("(Ký, ghi rõ họ tên)") == "(ky, ghi ro ho ten)"
    assert is_anchor("DAI DIEN BEN A") and is_anchor("ĐẠI DIỆN BÊN A") and is_caption("(Ky, ghi ro ho ten)")


@pytest.mark.parametrize("line", ["Đại diện bên A là ông Nguyễn Văn An, chức vụ giám đốc công ty.",
                                  "Điều 3. Thanh toán trong 05 ngày làm việc.", "Hai bên thống nhất như sau:"])
def test_ordinary_sentences_are_not_anchors(line):
    assert not is_anchor(line)


def test_scribble_below_a_party_heading_is_suggested():
    def draw(d):
        for _, box, _ in (ANCHOR, CAPTION, NAME):
            text_block(d, box)
        scribble(d, SIGN)
    regions = suggest_signature_regions(doc_of(page_with(draw), [ANCHOR, CAPTION, NAME]))
    assert len(regions) == 1
    region = regions[0]
    assert (region["page"], region["kind"], region["source"]) == (0, "signature", "ink")
    assert covers(region, SIGN)
    assert region["box"][1] > ANCHOR[1][3] - 0.001 and region["box"][3] < CAPTION[1][1] + 0.011   # không lấn vào chữ
    assert (region["box"][2] - region["box"][0]) * (region["box"][3] - region["box"][1]) < 0.1
    assert all(0 <= v <= 1 for v in region["box"])


def test_two_columns_give_two_separate_regions():
    right = ("ĐẠI DIỆN BÊN B", [0.58, 0.60, 0.88, 0.62], 0.97)
    sign_right = [0.62, 0.66, 0.84, 0.76]
    def draw(d):
        for _, box, _ in (ANCHOR, right):
            text_block(d, box)
        scribble(d, SIGN)
        scribble(d, sign_right)
    regions = suggest_signature_regions(doc_of(page_with(draw), [ANCHOR, right]))
    assert len(regions) == 2
    left_region, right_region = sorted(regions, key=lambda r: r["box"][0])
    assert covers(left_region, SIGN) and left_region["box"][2] < 0.5
    assert covers(right_region, sign_right) and right_region["box"][0] > 0.5


def test_signature_above_a_caption_is_found():
    def draw(d):
        text_block(d, CAPTION[1])
        scribble(d, [0.14, 0.70, 0.36, 0.78])
    regions = suggest_signature_regions(doc_of(page_with(draw), [CAPTION]))
    assert len(regions) == 1 and covers(regions[0], [0.14, 0.70, 0.36, 0.78])


def test_no_anchor_means_no_suggestion():
    def draw(d):
        scribble(d, SIGN)
    assert suggest_signature_regions(doc_of(page_with(draw), [("Điều 3. Thanh toán", [0.1, 0.3, 0.5, 0.32], 0.97)])) == []


def test_text_only_and_rules_are_not_signatures():
    def draw(d):
        for _, box, _ in (ANCHOR, CAPTION, NAME):
            text_block(d, box)
        d.line((px([0.12, 0.78, 0.38, 0.78])[0], 0.78 * H, 0.38 * W, 0.78 * H), fill="black", width=3)   # đường kẻ ký
        d.line((0.12 * W, 0.64 * H, 0.12 * W, 0.78 * H), fill="black", width=3)                          # nét dọc của bảng
    assert suggest_signature_regions(doc_of(page_with(draw), [ANCHOR, CAPTION, NAME])) == []


def test_ocr_garbage_over_a_scribble_does_not_hide_it():
    garbage = ("~/\\_", [0.14, 0.66, 0.36, 0.76], 0.31)     # OCR đọc nét ký thành ký tự rác, điểm thấp
    def draw(d):
        text_block(d, ANCHOR[1])
        scribble(d, SIGN)
    regions = suggest_signature_regions(doc_of(page_with(draw), [ANCHOR, garbage]))
    assert len(regions) == 1 and covers(regions[0], SIGN)


def test_embedded_image_near_the_anchor_is_suggested_but_a_full_page_scan_is_not():
    page = page_with()
    page.image_boxes = [[0.14, 0.66, 0.34, 0.74], [0.0, 0.0, 1.0, 1.0]]
    regions = suggest_signature_regions(doc_of(page, [ANCHOR, CAPTION]))
    assert [r["source"] for r in regions] == ["image"]
    assert covers(regions[0], [0.14, 0.66, 0.34, 0.74])


def test_suggested_regions_flow_through_the_pixel_redaction_path():
    def draw(d):
        text_block(d, ANCHOR[1])
        scribble(d, SIGN)
    doc = doc_of(page_with(draw), [ANCHOR])
    doc.suggested_regions = suggest_signature_regions(doc)
    pdf = mask_document(doc, [], [{"page": r["page"], "box": r["box"]} for r in doc.suggested_regions], [0])
    with fitz.open(stream=pdf, filetype="pdf") as book:
        pix = book[0].get_pixmap(matrix=fitz.Matrix(2, 2))
        rendered = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    cx, cy = (SIGN[0] + SIGN[2]) / 2, (SIGN[1] + SIGN[3]) / 2
    assert rendered.getpixel((int(cx * rendered.width), int(cy * rendered.height))) == (0, 0, 0)


def test_read_document_suggests_the_embedded_signature_picture_of_a_real_pdf():
    sig = io.BytesIO()
    pic = Image.new("RGB", (240, 100), "white")
    ImageDraw.Draw(pic).line([(10, 80), (60, 20), (110, 80), (160, 20), (220, 70)], fill=(0, 0, 90), width=6)
    pic.save(sig, format="PNG")
    with fitz.open() as book:
        page = book.new_page(width=595, height=842)
        page.insert_text((60, 500), "DAI DIEN BEN A", fontsize=12)
        page.insert_image(fitz.Rect(60, 520, 200, 580), stream=sig.getvalue())
        page.insert_text((60, 640), "(Ky, ghi ro ho ten)", fontsize=10)
        data = book.tobytes()
    doc = read_document(data, "pdf")
    assert doc.pages[0].image_boxes, "phải ghi lại vị trí ảnh nhúng"
    assert any(r["source"] == "image" and r["page"] == 0 for r in doc.suggested_regions)
    assert any("chữ ký" in w for w in doc.warnings)
    x0, y0, x1, y1 = doc.suggested_regions[0]["box"]
    assert math.isclose((x0 + x1) / 2, 130 / 595, abs_tol=0.05) and math.isclose((y0 + y1) / 2, 550 / 842, abs_tol=0.05)


def test_pdf_without_signature_context_has_no_suggestions_or_warning():
    with fitz.open() as book:
        book.new_page(width=400, height=240).insert_text((30, 80), "Phone: 0912345678", fontsize=16)
        data = book.tobytes()
    doc = read_document(data, "pdf")
    assert doc.suggested_regions == [] and not any("chữ ký" in w and "Nghi" in w for w in doc.warnings)
