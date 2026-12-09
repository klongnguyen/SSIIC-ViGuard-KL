"""VL14: che tệp .docx. Tệp thử được dựng ngay trong test, dữ liệu là giả."""

from __future__ import annotations

import io
import unicodedata
import zipfile

import pytest

pytest.importorskip("lxml")

from viguard_engine import Entity, EntitySource, Mode, detect, docx_mask
from viguard_engine.docx_mask import DocxRejected, docx_text, mask_docx

NS = ('xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
      'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
      'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
      'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
      'xmlns:v="urn:schemas-microsoft-com:vml" '
      'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
      'xmlns:w14="http://schemas.microsoft.com/office/word/2010/wordml" mc:Ignorable="w14"')
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
MAIN = "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"
HEAD = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'

# Dữ liệu giả, không phải của người thật
PHONE, EMAIL, NAME, AUTHOR = "0912345678", "an.nguyen@congty.vn", "Nguyễn Văn An", "Trần Thị Bình"
POLICY = {"keywords": [{"code": "HO_TEN", "terms": [NAME], "fold": True}]}


def find(text):
    return detect(text, POLICY)


def p(*runs: str) -> str:
    return "<w:p>" + "".join(runs) + "</w:p>"


def r(text: str, props: str = "") -> str:
    return f'<w:r>{"<w:rPr>" + props + "</w:rPr>" if props else ""}<w:t xml:space="preserve">{text}</w:t></w:r>'


def make_docx(body: str, parts: dict[str, str | bytes] | None = None, doc_rels: str = "",
              root_rels: str = "", overrides: str = "", main: str = MAIN) -> bytes:
    parts = dict(parts or {})
    files = {
        "[Content_Types].xml": HEAD + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Default Extension="png" ContentType="image/png"/><Default Extension="jpeg" ContentType="image/jpeg"/>'
        f'<Override PartName="/word/document.xml" ContentType="{main}"/>{overrides}</Types>',
        "_rels/.rels": HEAD + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        f'<Relationship Id="rId1" Type="{REL}/officeDocument" Target="word/document.xml"/>{root_rels}'
        '</Relationships>',
        "word/document.xml": HEAD + f"<w:document {NS}><w:body>{body}<w:sectPr/></w:body></w:document>",
        "word/_rels/document.xml.rels": HEAD +
        f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{doc_rels}</Relationships>',
    }
    files.update(parts)
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            z.writestr(name, data)
    return out.getvalue()


def members(data: bytes) -> dict[str, bytes]:
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        return {n: z.read(n) for n in z.namelist()}


def assert_gone(data: bytes, *values: str) -> None:
    """Không còn giá trị gốc ở bất kỳ phần nào của gói, kể cả dạng mã hóa URL."""
    for name, blob in members(data).items():
        for v in values:
            for form in {v, unicodedata.normalize("NFD", v), v.replace("@", "%40")}:
                assert form.encode() not in blob, f"{v!r} còn trong {name}"


# --- Thực thể vắt qua nhiều run (tiêu chí nghiệm thu VL14) ---

def test_entity_split_across_runs_is_replaced_and_keeps_first_run_format():
    data = make_docx(p(r("Liên hệ SĐT 0912", "<w:b/>"), r("345678", "<w:i/>"), r(" để nhận hàng")))
    res = mask_docx(data, find)
    xml = members(res.content)["word/document.xml"].decode()
    assert "<w:b/></w:rPr><w:t xml:space=\"preserve\">Liên hệ SĐT [SDT_1]</w:t>" in xml
    assert "<w:i/></w:rPr><w:t xml:space=\"preserve\"></w:t>" in xml  # phần còn lại bị xóa khỏi run sau
    assert " để nhận hàng" in xml
    assert_gone(res.content, PHONE, "345678")
    assert res.text == "Liên hệ SĐT 0912345678 để nhận hàng"


def test_same_value_gets_same_code_across_body_header_footnote():
    header = HEAD + f"<w:hdr {NS}>{p(r('Hotline ' + PHONE))}</w:hdr>"
    notes = HEAD + f'<w:footnotes {NS}><w:footnote w:id="1">{p(r("Gọi 0912.345.678 hoặc " + EMAIL))}</w:footnote></w:footnotes>'
    data = make_docx(p(r(f"Ông {NAME}, SĐT {PHONE}")), parts={"word/header1.xml": header, "word/footnotes.xml": notes})
    res = mask_docx(data, find)
    m = {k: v.decode() for k, v in members(res.content).items() if k.endswith(".xml")}
    assert "Ông [HO_TEN_1], SĐT [SDT_1]" in m["word/document.xml"]
    assert "Hotline [SDT_1]" in m["word/header1.xml"]
    assert "Gọi [SDT_1] hoặc [EMAIL_1]" in m["word/footnotes.xml"]
    assert_gone(res.content, PHONE, EMAIL, NAME, "0912.345.678")


# --- Mọi chỗ chứa chữ ---

def test_hidden_places_are_masked():
    body = (
        '<w:tbl><w:tblPr><w:tblCaption w:val="Danh bạ ' + NAME + '"/></w:tblPr><w:tr><w:tc>'
        + p(r(EMAIL)) + "</w:tc></w:tr></w:tbl>"
        + p('<w:r><w:pict><v:shape alt="Ảnh của ' + NAME + '"><v:textbox><w:txbxContent>' + p(r("Hộp chữ: " + PHONE))
            + "</w:txbxContent></v:textbox></v:shape></w:pict></w:r>")
        + p('<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
            f'<w:r><w:instrText xml:space="preserve"> HYPERLINK "mailto:{EMAIL}" </w:instrText></w:r>'
            '<w:r><w:fldChar w:fldCharType="separate"/></w:r>' + r("thư điện tử")
            + '<w:r><w:fldChar w:fldCharType="end"/></w:r>')
        + p(f'<w:hyperlink r:id="rId9" w:tooltip="Gửi cho {NAME}">' + r("liên kết") + "</w:hyperlink>")
        + p(f'<w:r><w:drawing><wp:inline><wp:docPr id="1" name="Hình 1" descr="Ảnh CCCD của {NAME}"/>'
            "</wp:inline></w:drawing></w:r>")
        + p(f'<w:fldSimple w:instr=" HYPERLINK &quot;tel:{PHONE}&quot; ">' + r("gọi") + "</w:fldSimple>")
    )
    watermark = '<w:r><w:pict><v:shape><v:textpath string="MẬT - ' + NAME + '"/></v:shape></w:pict></w:r>'
    header = HEAD + f"<w:hdr {NS}>{p(watermark)}</w:hdr>"
    comments = (HEAD + f'<w:comments {NS}><w:comment w:id="0" w:author="{AUTHOR}" w:initials="TTB">'
                + p(r(f"Kiểm tra lại số {PHONE}")) + "</w:comment></w:comments>")
    settings = HEAD + f'<w:settings {NS}><w:docVars><w:docVar w:name="khach" w:val="{NAME}"/></w:docVars></w:settings>'
    core = (HEAD + '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
            'xmlns:dc="http://purl.org/dc/elements/1.1/">'
            f"<dc:title>Hợp đồng {NAME}</dc:title><dc:creator>{AUTHOR}</dc:creator>"
            f"<cp:lastModifiedBy>{AUTHOR}</cp:lastModifiedBy></cp:coreProperties>")
    app = (HEAD + '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">'
           "<Company>Công ty Bí Mật</Company><Manager>" + AUTHOR + "</Manager></Properties>")
    custom_xml = HEAD + f"<khach><ten>{NAME}</ten><sdt>{PHONE}</sdt></khach>"
    people = (HEAD + f'<w15:people xmlns:w15="http://schemas.microsoft.com/office/word/2012/wordml">'
              f'<w15:person w15:author="{AUTHOR}"><w15:presenceInfo w15:providerId="AD" w15:userId="{EMAIL}"/>'
              "</w15:person></w15:people>")
    data = make_docx(
        body,
        parts={"word/header1.xml": header, "word/comments.xml": comments, "word/settings.xml": settings,
               "docProps/core.xml": core, "docProps/app.xml": app, "customXml/item1.xml": custom_xml,
               "word/people.xml": people},
        doc_rels=f'<Relationship Id="rId9" Type="{REL}/hyperlink" Target="mailto:{EMAIL.replace("@", "%40")}" '
                 'TargetMode="External"/>'
                 f'<Relationship Id="rId8" Type="{REL}/attachedTemplate" '
                 f'Target="file:///C:/Users/{AUTHOR}/Mau.dotx" TargetMode="External"/>',
    )
    res = mask_docx(data, find)
    assert_gone(res.content, PHONE, EMAIL, NAME, AUTHOR, "Công ty Bí Mật", "TTB")
    rels = members(res.content)["word/_rels/document.xml.rels"].decode()
    assert 'Target="mailto:[EMAIL_1]"' in rels and 'Target="about:blank"' in rels


WPS = 'xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape"'


def _text_box(choice_text: str, fallback_text: str) -> str:
    """Hộp chữ như Word ghi: bản DrawingML (mc:Choice) và bản VML dự phòng (mc:Fallback)."""
    return p(
        f'<w:r><mc:AlternateContent {WPS}><mc:Choice Requires="wps"><w:drawing><wp:anchor>'
        f'<wp:docPr id="1" name="Hộp 1" descr="Ảnh {NAME}"/><a:graphic><a:graphicData><wps:wsp><wps:txbx>'
        f"<w:txbxContent>{p(r(choice_text))}</w:txbxContent></wps:txbx></wps:wsp></a:graphicData></a:graphic>"
        f'</wp:anchor></w:drawing></mc:Choice><mc:Fallback><w:pict><v:shape alt="Ảnh {NAME}"><v:textbox>'
        f"<w:txbxContent>{p(r(fallback_text))}</w:txbxContent></v:textbox></v:shape></w:pict></mc:Fallback>"
        "</mc:AlternateContent></w:r>")


def test_text_box_with_fallback_is_read_once_and_both_copies_masked():
    header = HEAD + f"<w:hdr {NS}>{_text_box('ĐT: ' + PHONE, 'ĐT: ' + PHONE)}</w:hdr>"
    data = make_docx(p(r("Thân bài")), parts={"word/header1.xml": header})
    text = docx_text(data)
    assert text.count(PHONE) == 1 and text.count(NAME) == 1
    res = mask_docx(data, find)
    assert_gone(res.content, PHONE, NAME)
    hdr = members(res.content)["word/header1.xml"].decode()
    assert hdr.count("[SDT_1]") == 2  # bản chính và bản dự phòng đều có mã
    assert "mc:Fallback" in hdr
    # Mở lại bản đã che: vẫn chỉ một lần, vị trí khớp
    assert docx_text(res.content).count("[SDT_1]") == 1


def test_fallback_with_different_hidden_text_is_replaced():
    data = make_docx(_text_box("Hộp chữ", "Bí mật riêng " + EMAIL))
    assert EMAIL not in docx_text(data)  # Word mới không hiện bản dự phòng
    res = mask_docx(data, find)
    assert_gone(res.content, EMAIL, "Bí mật riêng")


def test_tracked_deletions_are_removed_and_insertions_accepted():
    body = p(r("Số cũ: "),
             f'<w:del w:id="1" w:author="{AUTHOR}"><w:r><w:delText>0987654321</w:delText></w:r></w:del>',
             f'<w:ins w:id="2" w:author="{AUTHOR}">' + r(PHONE) + "</w:ins>",
             f'<w:r><w:rPr><w:rPrChange w:id="3" w:author="{AUTHOR}"><w:rPr/></w:rPrChange></w:rPr>'
             '<w:t>.</w:t></w:r>')
    res = mask_docx(make_docx(body), find)
    xml = members(res.content)["word/document.xml"].decode()
    assert "0987654321" not in xml and "w:del " not in xml and "w:ins " not in xml and "rPrChange" not in xml
    assert res.text == f"Số cũ: {PHONE}." and "[SDT_1]" in xml
    assert any("thay đổi được theo dõi" in w for w in res.warnings)
    assert_gone(res.content, AUTHOR, PHONE)


def test_thumbnail_and_custom_properties_are_dropped_cleanly():
    custom = HEAD + '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/custom-properties"/>'
    data = make_docx(
        p(r("Xin chào")), parts={"docProps/thumbnail.jpeg": b"\xff\xd8 anh trang dau", "docProps/custom.xml": custom},
        root_rels=f'<Relationship Id="rId2" Type="{REL}/metadata/thumbnail" Target="docProps/thumbnail.jpeg"/>'
                  f'<Relationship Id="rId3" Type="{REL}/custom-properties" Target="docProps/custom.xml"/>',
        overrides='<Override PartName="/docProps/custom.xml" '
                  'ContentType="application/vnd.openxmlformats-officedocument.custom-properties+xml"/>')
    m = members(mask_docx(data, find).content)
    assert "docProps/thumbnail.jpeg" not in m and "docProps/custom.xml" not in m
    assert b"thumbnail" not in m["_rels/.rels"] and b"custom" not in m["_rels/.rels"]
    assert b"custom.xml" not in m["[Content_Types].xml"]
    assert list(m)[0] == "[Content_Types].xml"


def test_images_pass_through_with_warning():
    data = make_docx(p(r("Hình")), parts={"word/media/image1.png": b"\x89PNG anh"})
    res = mask_docx(data, find)
    assert members(res.content)["word/media/image1.png"] == b"\x89PNG anh"
    assert any("hình ảnh" in w for w in res.warnings)


# --- Unicode ---

def test_nfd_text_is_normalized_and_masked():
    res = mask_docx(make_docx(p(r(unicodedata.normalize("NFD", f"Ông {NAME} ký")))), find)
    assert res.text == f"Ông {NAME} ký"
    assert_gone(res.content, NAME)


def test_tone_mark_split_into_next_run_is_merged_then_masked():
    nfd = unicodedata.normalize("NFD", NAME)  # "Nguye" + dấu mũ + dấu ngã + "n Văn An"
    data = make_docx(p(r("Ông " + nfd[:5]), r(nfd[5:] + " ký")))
    res = mask_docx(data, find)
    assert res.text == f"Ông {NAME} ký"
    assert "Ông [HO_TEN_1] ký" in members(res.content)["word/document.xml"].decode()


def test_entity_spanning_two_paragraphs_is_removed_from_both():
    data = make_docx(p(r("Địa chỉ: 12 Lê Lợi,")) + p(r("Quận 1 hết.")))

    def addr(text):
        start = text.index("12 Lê")
        end = text.index(" hết")
        return [Entity(start, end, "DIA_CHI", text[start:end], 1.0, EntitySource.USER)]

    res = mask_docx(data, addr)
    xml = members(res.content)["word/document.xml"].decode()
    assert "Địa chỉ: [DIA_CHI_1]" in xml and "Lê Lợi" not in xml and "Quận 1" not in xml and " hết." in xml


def test_reviewed_entities_must_match_text():
    data = make_docx(p(r("SĐT " + PHONE)))
    with pytest.raises(ValueError):
        mask_docx(data, lambda t: [Entity(0, 3, "SDT", "xyz", 1.0, EntitySource.USER)])


def test_redact_mode_and_preview_text():
    data = make_docx(p(r(f"SĐT {PHONE}")))
    assert docx_text(data) == f"SĐT {PHONE}"
    assert "SĐT [DA_CHE]" in members(mask_docx(data, find, Mode.REDACT).content)["word/document.xml"].decode()


def test_output_opens_in_python_docx_and_rescan_finds_nothing():
    docx = pytest.importorskip("docx")
    data = make_docx(p(r(f"Ông {NAME}, SĐT 0912"), r("345678, thư " + EMAIL)))
    out = mask_docx(data, find).content
    assert docx.Document(io.BytesIO(out)).paragraphs[0].text == "Ông [HO_TEN_1], SĐT [SDT_1], thư [EMAIL_1]"
    assert find(docx_text(out)) == []


# --- Từ chối thay vì xuất bản che thiếu ---

@pytest.mark.parametrize("parts,why", [
    ({"word/embeddings/oleObject1.bin": b"ole"}, "nhúng"),
    ({"word/charts/chart1.xml": HEAD + "<c/>"}, "biểu đồ"),
    ({"word/diagrams/data1.xml": HEAD + "<d/>"}, "SmartArt"),
    ({"word/vbaProject.bin": b"vba"}, "macro"),
    ({"word/lạ.xml": HEAD + "<x/>"}, "chưa biết"),
])
def test_unsupported_parts_are_refused(parts, why):
    with pytest.raises(DocxRejected, match=why):
        mask_docx(make_docx(p(r("x")), parts=parts), find)


def test_macro_enabled_document_is_refused():
    with pytest.raises(DocxRejected, match="docm"):
        mask_docx(make_docx(p(r("x")), main="application/vnd.ms-word.document.macroEnabled.main+xml"), find)


@pytest.mark.parametrize("payload", [
    '<!DOCTYPE d [<!ENTITY x SYSTEM "file:///C:/Windows/win.ini">]><w:document ' + NS + '><w:body>&x;</w:body></w:document>',
    '<!DOCTYPE d [<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;&a;&a;&a;&a;&a;&a;&a;">]><d>&b;</d>',
])
def test_xml_entities_are_refused(payload):
    with pytest.raises(DocxRejected, match="DOCTYPE"):
        mask_docx(make_docx("", parts={"word/document.xml": HEAD + payload}), find)


def test_not_a_zip_and_bad_names_are_refused():
    with pytest.raises(DocxRejected):
        mask_docx(b"PK\x03\x04 hong", find)
    with pytest.raises(DocxRejected, match="không hợp lệ"):
        mask_docx(make_docx(p(r("x")), parts={"../ngoai.txt": b"x"}), find)


def test_zip_bomb_limits(monkeypatch):
    big = make_docx(p(r("x" * 5000)))
    monkeypatch.setattr(docx_mask, "MAX_MEMBER_BYTES", 2000)
    with pytest.raises(DocxRejected, match="quá lớn"):
        mask_docx(big, find)
    monkeypatch.setattr(docx_mask, "MAX_MEMBER_BYTES", 50 << 20)
    monkeypatch.setattr(docx_mask, "MAX_MEMBERS", 3)
    with pytest.raises(DocxRejected, match="quá nhiều"):
        mask_docx(big, find)
