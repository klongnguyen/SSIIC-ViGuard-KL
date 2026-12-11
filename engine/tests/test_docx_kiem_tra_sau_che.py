"""Bổ sung 11/12 cho che .docx: bỏ kho customXML thay vì từ chối, kiểm tra rò rỉ toàn gói sau khi che.
Tệp thử dựng ngay trong test, dữ liệu là giả."""

from __future__ import annotations

import pytest

pytest.importorskip("lxml")

from test_docx import EMAIL, HEAD, NAME, NS, PHONE, REL, assert_gone, find, make_docx, members, p, r  # noqa: E402

from viguard_engine import Entity, EntitySource, Mode  # noqa: E402
from viguard_engine.docx_mask import DocxRejected, docx_text, mask_docx  # noqa: E402

ITEM_PROPS = ("application/vnd.openxmlformats-officedocument.customXmlProperties+xml")


def _google_style_custom_xml(body: str, item: bytes) -> bytes:
    """Kho customXML kiểu Google Docs: thư mục viết hoa "customXML", nội dung không phải UTF-8."""
    props = (HEAD + '<ds:datastoreItem ds:itemID="{11111111-2222-3333-4444-555555555555}" '
             'xmlns:ds="http://schemas.openxmlformats.org/officeDocument/2006/customXml"/>')
    item_rels = (HEAD + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                 f'<Relationship Id="rId1" Type="{REL}/customXmlProps" Target="itemProps1.xml"/></Relationships>')
    return make_docx(
        body,
        parts={"customXML/item1.xml": item, "customXML/itemProps1.xml": props, "customXML/_rels/item1.xml.rels": item_rels},
        doc_rels=f'<Relationship Id="rId5" Type="{REL}/customXml" Target="../customXML/item1.xml"/>',
        overrides=f'<Override PartName="/customXML/itemProps1.xml" ContentType="{ITEM_PROPS}"/>',
    )


def test_google_docs_custom_xml_is_dropped_not_rejected():
    item = ('<?xml version="1.0" encoding="UTF-16"?><go xmlns="http://customooxmlschemas.google.com/">'
            f'<ten>{NAME}</ten><sdt>{PHONE}</sdt></go>').encode("utf-16")
    data = _google_style_custom_xml(p(r(f"Ông {NAME}, SĐT {PHONE}")), item)
    assert docx_text(data) == f"Ông {NAME}, SĐT {PHONE}"  # kho ẩn không lẫn vào chữ cần duyệt
    res = mask_docx(data, find)
    names = members(res.content)
    assert not any(n.lower().startswith("customxml/") for n in names)
    rels = names["word/_rels/document.xml.rels"].decode()
    assert "customXML" not in rels and "customXML" not in names["[Content_Types].xml"].decode()
    assert any("customXML" in w for w in res.warnings)
    assert_gone(res.content, NAME, PHONE)


def test_empty_word_bibliography_store_is_dropped_quietly():
    # Mẫu Word mặc định có kho danh mục tham khảo rỗng: bỏ đi mà không làm phiền người dùng
    item = HEAD + '<b:Sources xmlns:b="http://schemas.openxmlformats.org/officeDocument/2006/bibliography" StyleName="APA"/>'
    res = mask_docx(make_docx(p(r(f"SĐT {PHONE}")), parts={"customXml/item1.xml": item}), find)
    assert not any(n.lower().startswith("customxml/") for n in members(res.content))
    assert not any("customXML" in w for w in res.warnings)


def test_data_binding_is_removed_so_word_cannot_refill_from_store():
    body = ('<w:sdt><w:sdtPr><w:dataBinding w:xpath="/khach/ten" '
            'w:storeItemID="{11111111-2222-3333-4444-555555555555}"/></w:sdtPr>'
            f"<w:sdtContent>{p(r('Khách: ' + NAME))}</w:sdtContent></w:sdt>")
    data = make_docx(body, parts={"customXml/item1.xml": HEAD + f"<khach><ten>{NAME}</ten></khach>"})
    res = mask_docx(data, find)
    xml = members(res.content)["word/document.xml"].decode()
    assert "dataBinding" not in xml and "[HO_TEN_1]" in xml
    assert any("liên kết dữ liệu" in w for w in res.warnings)


def test_value_left_in_part_viguard_does_not_read_blocks_export():
    # Tên kiểu (styles.xml) là chỗ ViGuard không đọc: giá trị đã che còn ở đó thì không được xuất
    styles = (HEAD + f'<w:styles {NS}><w:style w:type="paragraph" w:styleId="KH">'
              f'<w:name w:val="Khách {PHONE}"/></w:style></w:styles>')
    data = make_docx(p(r(f"SĐT {PHONE}")), parts={"word/styles.xml": styles})
    with pytest.raises(DocxRejected, match="Kiểm tra sau khi che"):
        mask_docx(data, find)


def test_value_written_with_other_separators_in_hidden_part_is_caught():
    styles = (HEAD + f'<w:styles {NS}><w:style w:type="paragraph" w:styleId="KH">'
              '<w:name w:val="Khách 0912.345.678"/></w:style></w:styles>')
    data = make_docx(p(r(f"SĐT {PHONE}")), parts={"word/styles.xml": styles})
    with pytest.raises(DocxRejected):
        mask_docx(data, find)


def test_occurrence_the_user_chose_to_keep_does_not_block_export():
    data = make_docx(p(r(f"SĐT {PHONE}")) + p(r(f"Gọi lại {PHONE}")))
    text = docx_text(data)
    first = text.index(PHONE)
    keep_one = [Entity(first, first + len(PHONE), "SDT", PHONE, 1.0, EntitySource.REGEX)]
    res = mask_docx(data, lambda t: keep_one)
    xml = members(res.content)["word/document.xml"].decode()
    assert xml.count("[SDT_1]") == 1 and xml.count(PHONE) == 1


def test_split_runs_and_office_boilerplate_do_not_block_export():
    app = (HEAD + '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">'
           "<Application>Microsoft Office Word</Application></Properties>")
    data = make_docx(p(r("Đối tác: "), r("Microsoft "), r("Office"), r(f", email {EMAIL}")),
                     parts={"docProps/app.xml": app})
    text = docx_text(data)
    at = text.index("Microsoft")
    org = Entity(at, at + len("Microsoft Office"), "TO_CHUC", "Microsoft Office", 0.9, EntitySource.GLINER)
    res = mask_docx(data, lambda t: [org] + find(t), Mode.REDACT)
    assert_gone(res.content, EMAIL)
    assert "Microsoft Office Word" in members(res.content)["docProps/app.xml"].decode()
