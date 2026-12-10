"""S1: ảnh chữ ký trong Word được thay bằng khối đặc. Tệp thử dựng trong test, dữ liệu giả."""

from __future__ import annotations

import io

import pytest

pytest.importorskip("lxml")

from test_docx import NAME, REL, find, make_docx, members, p, r
from viguard_engine.docx_mask import mask_docx, read_docx

SECRET = b"\x89PNG-chu-ky-bi-mat-cua-nguyen-van-an"
FILE = "chuky_nguyen_van_an.png"


def picture(rid="rId5", cx=1_800_000, cy=900_000, name=FILE):
    return (f'<w:r><w:drawing><wp:inline><wp:extent cx="{cx}" cy="{cy}"/>'
            f'<wp:docPr id="1" name="{name}" descr="Chữ ký của {NAME}"/>'
            f'<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
            f'<pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">'
            f'<pic:nvPicPr><pic:cNvPr id="0" name="{name}"/><pic:cNvPicPr/></pic:nvPicPr>'
            f'<pic:blipFill><a:blip r:embed="{rid}"/></pic:blipFill></pic:pic>'
            f'</a:graphicData></a:graphic></wp:inline></w:drawing></w:r>')


RELS = f'<Relationship Id="rId5" Type="{REL}/image" Target="media/sig.png"/>'
PARTS = {"word/media/sig.png": SECRET}


def build(body, rels=RELS, parts=PARTS):
    return make_docx(body, parts=parts, doc_rels=rels)


def blank_rid(content):
    import re
    rels = members(content)["word/_rels/document.xml.rels"].decode()
    return re.search(r'Id="(rIdViGuardBlank)"[^>]*Target="media/viguard_signature_blank.png"', rels)


def test_image_under_party_heading_is_replaced_and_original_removed():
    body = (p(r("Hợp đồng được lập thành hai bản.")) + p(r("ĐẠI DIỆN BÊN A")) + p(picture())
            + p(r("(Ký, ghi rõ họ tên)")) + p(r(NAME)))
    res = mask_docx(build(body), find)
    parts = members(res.content)
    assert res.signature_images == 1
    assert "word/media/sig.png" not in parts
    assert SECRET not in b"".join(parts.values())
    assert FILE.encode() not in b"".join(parts.values())          # tên tệp ảnh cũng không còn
    assert blank_rid(res.content)
    assert parts["word/media/viguard_signature_blank.png"].startswith(b"\x89PNG")
    doc = parts["word/document.xml"].decode()
    assert 'r:embed="rIdViGuardBlank"' in doc and 'r:embed="rId5"' not in doc
    assert 'descr=""' in doc and "Chữ ký đã che" in doc
    assert any("khối chữ ký" in w for w in res.warnings)


def test_result_is_still_a_valid_document():
    docx = pytest.importorskip("docx")
    body = p(r("ĐẠI DIỆN BÊN B")) + p(picture()) + p(r("(Ký, ghi rõ họ tên)"))
    res = mask_docx(build(body), find)
    document = docx.Document(io.BytesIO(res.content))
    assert len(document.inline_shapes) == 1


def test_signature_table_cell_next_to_the_heading():
    cell = lambda inner: f"<w:tc>{inner}</w:tc>"  # noqa: E731
    table = ("<w:tbl><w:tr>" + cell(p(r("ĐẠI DIỆN BÊN A"))) + cell(p(r("ĐẠI DIỆN BÊN B"))) + "</w:tr>"
             "<w:tr>" + cell(p(picture())) + cell(p(r("")) + p(r(""))) + "</w:tr></w:tbl>")
    body = p(r("Nội dung.")) + table
    res = mask_docx(build(body), find)
    assert res.signature_images == 1
    assert SECRET not in b"".join(members(res.content).values())


def test_image_far_from_any_anchor_is_left_alone_with_a_warning():
    filler = "".join(p(r(f"Điều {i}. Nội dung thông thường.")) for i in range(8))
    body = p(picture()) + filler + p(r("ĐẠI DIỆN BÊN A")) + p(r(NAME))
    res = mask_docx(build(body), find)
    parts = members(res.content)
    assert res.signature_images == 0
    assert parts["word/media/sig.png"] == SECRET
    assert any("hình ảnh" in w for w in res.warnings)


def test_oversized_picture_is_not_treated_as_a_signature():
    body = p(r("ĐẠI DIỆN BÊN A")) + p(picture(cx=6_000_000, cy=4_000_000)) + p(r(NAME))
    res = mask_docx(build(body), find)
    assert res.signature_images == 0
    assert members(res.content)["word/media/sig.png"] == SECRET


def test_media_shared_with_a_non_signature_picture_is_kept():
    filler = "".join(p(r(f"Điều {i}. Nội dung thông thường.")) for i in range(8))
    body = p(picture(name="logo.png")) + filler + p(r("ĐẠI DIỆN BÊN A")) + p(picture()) + p(r(NAME))
    res = mask_docx(build(body), find)
    parts = members(res.content)
    assert res.signature_images == 1
    assert parts["word/media/sig.png"] == SECRET                 # logo vẫn dùng ảnh này
    doc = parts["word/document.xml"].decode()
    assert doc.count('r:embed="rId5"') == 1 and doc.count('r:embed="rIdViGuardBlank"') == 1


def test_scan_reports_signature_images_without_changing_text():
    body = p(r("ĐẠI DIỆN BÊN A")) + p(picture()) + p(r(f"Ông {NAME}"))
    text, warnings = read_docx(build(body))
    assert NAME in text
    assert any("khối chữ ký" in w for w in warnings)


def test_names_in_the_signature_block_are_still_masked():
    body = p(r("ĐẠI DIỆN BÊN A")) + p(picture()) + p(r(NAME))
    res = mask_docx(build(body), find)
    assert NAME.encode() not in members(res.content)["word/document.xml"]
    assert [e.text for e in res.entities] == [NAME]


@pytest.mark.parametrize("caption", ["(Ký, ghi rõ họ tên)", "Ký tên, đóng dấu", "Signature", "(Ký và ghi rõ họ tên)"])
def test_strong_caption_alone_is_an_anchor(caption):
    body = p(picture()) + p(r(caption))
    assert mask_docx(build(body), find).signature_images == 1


def test_document_without_images_is_unchanged_by_s1():
    body = p(r("ĐẠI DIỆN BÊN A")) + p(r(NAME))
    res = mask_docx(make_docx(body), find)
    assert res.signature_images == 0
    assert "word/media/viguard_signature_blank.png" not in members(res.content)
