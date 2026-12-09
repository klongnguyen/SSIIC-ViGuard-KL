"""Đa định dạng: chỉ dữ liệu giả, kiểm tra xóa pixel và các đường từ chối."""
import io
import zipfile

import pytest

fitz = pytest.importorskip("pymupdf")
Image = pytest.importorskip("PIL.Image")
from viguard_engine import detect
from viguard_engine.document import DocumentRejected, file_kind, mask_document, read_document


def pdf(text="Phone: 0912345678", rotate=0):
    with fitz.open() as book:
        page = book.new_page(width=400, height=240)
        page.insert_text((30, 80), text, fontsize=16)
        page.set_rotation(rotate)
        book.set_metadata({"author": "Private author", "subject": "0912345678"})
        book.embfile_add("secret.txt", b"0912345678")
        return book.tobytes()


def image():
    out = io.BytesIO()
    Image.new("RGB", (600, 300), "white").save(out, format="PNG")
    return out.getvalue()


@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
def test_pdf_mask_rebuilds_image_without_text_metadata_or_attachments(rotation):
    document = read_document(pdf(rotate=rotation), "pdf")
    entities = detect(document.text)
    assert any(e.type == "SDT" for e in entities)
    output = mask_document(document, entities, [], [0])
    with fitz.open(stream=output, filetype="pdf") as book:
        assert not book[0].get_text() and book.embfile_count() == 0
        assert "0912345678" not in repr(book.metadata)
        assert len(book[0].get_images()) == 1
        pix = book[0].get_pixmap(matrix=fitz.Matrix(2, 2))
        rendered = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        x0, y0, x1, y1 = document.units[0].box
        # Nội dung dòng nguồn đã thành pixel đen, kể cả dấu/nét mép.
        center = ((x0 + x1) / 2 * rendered.width, (y0 + y1) / 2 * rendered.height)
        assert rendered.getpixel(tuple(map(int, center))) == (0, 0, 0)


def test_unknown_ocr_does_not_export_until_entire_page_is_removed():
    document = read_document(image(), "png")
    assert document.pages[0].blocked
    with pytest.raises(DocumentRejected, match="chưa đọc"):
        mask_document(document, [], [], [0])
    assert mask_document(document, [], [{"page": 0, "box": [0, 0, 1, 1]}], [0]).startswith(b"%PDF")


def test_ocr_line_coordinates_and_confidence_are_used():
    reader = lambda _: [{"text": "Phone: 0912345678", "score": 0.99, "box": [.1, .2, .8, .4]}]
    document = read_document(image(), "png", reader)
    assert not document.pages[0].blocked
    assert detect(document.text)
    assert mask_document(document, detect(document.text), [], [0])
    document = read_document(image(), "png", lambda _: [{"text": "?", "score": 0.1, "box": [.1, .2, .8, .4]}])
    assert document.pages[0].blocked


def test_high_confidence_does_not_hide_incomplete_vietnamese_charset():
    reader = lambda _: [{"text": "Phone 0912345678", "score": 0.999, "box": [.1, .2, .8, .4], "limited_charset": True}]
    document = read_document(image(), "png", reader)
    assert document.pages[0].ocr_limited
    assert any("ký tự tiếng Việt" in w for w in document.warnings)


@pytest.mark.parametrize("box", [[0, 0, 2, 1], [0, 0, float("nan"), 1], [1, 1, 0, 0], [0, 0, True, 1]])
def test_bad_boxes_rejected(box):
    document = read_document(pdf(), "pdf")
    with pytest.raises(DocumentRejected):
        mask_document(document, [], [{"page": 0, "box": box}], [0])


def test_review_and_source_entities_are_required():
    from dataclasses import replace
    document = read_document(pdf(), "pdf")
    with pytest.raises(DocumentRejected, match="duyệt"):
        mask_document(document, [], [], [])
    wrong = replace(detect(document.text)[0], text="other text")
    with pytest.raises(DocumentRejected, match="khớp"):
        mask_document(document, [wrong], [], [0])


def test_encrypted_pdf_and_forms_rejected():
    import secrets
    password = secrets.token_urlsafe(20)
    with fitz.open(stream=pdf(), filetype="pdf") as book:
        encrypted = book.tobytes(encryption=fitz.PDF_ENCRYPT_AES_256, user_pw=password, owner_pw=password)
        widget = fitz.Widget()
        widget.field_name = "private"
        widget.field_type = fitz.PDF_WIDGET_TYPE_TEXT
        widget.rect = fitz.Rect(10, 10, 100, 30)
        book[0].add_widget(widget)
        form = book.tobytes()
    for data in [encrypted, form]:
        with pytest.raises(DocumentRejected):
            read_document(data, "pdf")


def workbook():
    from openpyxl import Workbook
    book = Workbook()
    book.active["A1"] = "Phone"
    book.active["B1"] = 912345678
    book.active["B1"].number_format = "0000000000"
    hidden = book.create_sheet("Hidden")
    hidden.sheet_state = "hidden"
    hidden["A1"] = "private@example.test"
    hidden["A2"] = '=CONCAT("private", "@example.test")'
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def test_xlsx_scans_hidden_numeric_and_formula_cells_without_export():
    document = read_document(workbook(), "xlsx")
    assert "0912345678" in document.text and "private@example.test" in document.text
    assert any(u.location == "Hidden!A2" for u in document.units)
    assert any(e.type == "SDT" for e in detect(document.text))
    with pytest.raises(DocumentRejected, match="chỉ quét"):
        mask_document(document, [], [], [])


def test_xlsx_refuses_xml_entities_and_macros():
    for name, data in [("xl/vbaProject.bin", b"fake"), ("unknown.xml", b'<!DOCTYPE x [<!ENTITY y "private">]><x>&y;</x>')]:
        out = io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(workbook())) as source, zipfile.ZipFile(out, "w") as target:
            for member in source.infolist():
                target.writestr(member.filename, source.read(member))
            target.writestr(name, data)
        with pytest.raises(DocumentRejected):
            read_document(out.getvalue(), "xlsx")


def test_format_is_content_based():
    assert file_kind(pdf()) == "pdf" and file_kind(image()) == "png" and file_kind(workbook()) == "xlsx"
    with pytest.raises(DocumentRejected):
        file_kind(b"ordinary text disguised as PDF")
