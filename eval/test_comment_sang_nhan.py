"""Test script chuyển comment Word sang nhãn. Tệp .docx được dựng ngay trong test, dữ liệu hoàn toàn giả."""
from __future__ import annotations

import hashlib
import io
import json
import zipfile

import pytest

pytest.importorskip("lxml")

from comment_sang_nhan import convert_docx, main, run, strip_annotation_comments
from viguard_engine import read_docx

NS = ('xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
      'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006"')
HEAD = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
MAIN = "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"
COMMENTS_CT = "application/vnd.openxmlformats-officedocument.wordprocessingml.comments+xml"
NAME, PHONE = "Nguyễn Văn An", "0912345678"


def run_(text):
    return f'<w:r><w:t xml:space="preserve">{text}</w:t></w:r>'


def mark(cid, *runs):
    return (f'<w:commentRangeStart w:id="{cid}"/>' + "".join(runs) + f'<w:commentRangeEnd w:id="{cid}"/>'
            f'<w:r><w:commentReference w:id="{cid}"/></w:r>')


def para(*items):
    return "<w:p>" + "".join(items) + "</w:p>"


def docx(body, comments=None):
    """comments: {id: nội dung comment}. None: tệp gốc chưa có comment nào."""
    files = {
        "[Content_Types].xml": HEAD + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        f'<Override PartName="/word/document.xml" ContentType="{MAIN}"/>'
        + (f'<Override PartName="/word/comments.xml" ContentType="{COMMENTS_CT}"/>' if comments else "") + "</Types>",
        "_rels/.rels": HEAD + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument"'
        ' Target="word/document.xml"/></Relationships>',
        "word/document.xml": HEAD + f"<w:document {NS}><w:body>{body}<w:sectPr/></w:body></w:document>",
        "word/_rels/document.xml.rels": HEAD +
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"></Relationships>',
    }
    if comments:
        items = "".join(f'<w:comment w:id="{i}" w:author="Người gán" w:initials="NG">{para(run_(t))}</w:comment>'
                        for i, t in comments.items())
        files["word/comments.xml"] = HEAD + f"<w:comments {NS}>{items}</w:comments>"
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for n, d in files.items():
            z.writestr(n, d)
    return out.getvalue()


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def basic():
    """Cùng một văn bản: bản gốc (không comment) và bản đã gán nhãn."""
    plain = para(run_("Ông "), run_(NAME), run_(f", SĐT {PHONE}."))
    plain += para(run_("Ông "), run_(NAME), run_(" ký tên."))
    labeled = (para(run_("Ông "), mark(0, run_(NAME)), run_(", SĐT "), mark(1, run_(PHONE)), run_("."))
               + para(run_("Ông "), mark(2, run_(NAME)), run_(" ký tên.")))
    return docx(plain), docx(labeled, {0: "HO_TEN", 1: "sdt", 2: " HO_TEN "})


def test_labels_are_offsets_on_the_text_of_the_unlabeled_original():
    original, labeled = basic()
    expected_text = read_docx(original)[0]
    c = convert_docx(labeled)
    assert c.errors == [] and c.warnings == []
    assert c.text == expected_text and c.text_sha256 == sha(expected_text)  # trùng chữ notebook đã trích
    assert [(e["type"], e["text"]) for e in c.entities] == [("HO_TEN", NAME), ("SDT", PHONE), ("HO_TEN", NAME)]
    for e in c.entities:
        assert c.text[e["start"]:e["end"]] == e["text"]


def test_value_split_over_runs_and_trailing_space_is_trimmed():
    plain = para(run_("Gọi 0912 "), run_("345678 ngay"))
    labeled = para(run_("Gọi "), mark(0, run_("0912 "), run_("345678 ")), run_("ngay"))
    c = convert_docx(docx(labeled, {0: "SDT"}))
    assert c.errors == [] and c.text == read_docx(docx(plain))[0]
    assert c.entities[0]["text"] == "0912 345678"


def test_extra_labels_are_ignored_and_do_not_change_the_text():
    body = para(mark(0, run_(NAME)), run_(" ký ngày "), mark(1, run_("10/12/2026")), run_(" tại "),
                mark(2, run_("Hà Nội")))
    data = docx(body, {0: "HO_TEN", 1: "NGAY_KY", 2: "Kiểm tra lại giúp"})
    c = convert_docx(data)
    assert c.errors == [] and [e["text"] for e in c.entities] == [NAME]
    assert any("2 comment" in w and "NGAY_KY ×1" in w and "comment tự do" in w for w in c.warnings)
    original = docx(para(run_(NAME), run_(" ký ngày "), run_("10/12/2026"), run_(" tại "), run_("Hà Nội")))
    assert c.text == read_docx(original)[0]  # nhãn dư bị bỏ khỏi chữ trích, không làm lệch hash
    assert "NGAY_KY" not in c.text and "Kiểm tra" not in c.text


def test_extra_labels_can_be_strict_errors_or_kept_as_document_comments():
    body = para(mark(0, run_(NAME)), run_(" và "), mark(1, run_("Trần Bình")))
    data = docx(body, {0: "HO_TEN", 1: "Họ tên người"})
    strict = convert_docx(data, "error")
    assert len(strict.errors) == 1 and "Comment #1" in strict.errors[0]
    kept = convert_docx(data, "keep")
    assert kept.errors == [] and [e["text"] for e in kept.entities] == [NAME]
    assert "Họ tên người" in kept.text  # comment có sẵn vẫn là chữ của tài liệu, giống bộ trích của notebook
    with pytest.raises(ValueError):
        convert_docx(data, "khac")


def test_strip_annotation_comments_makes_text_independent_of_labeling():
    original, labeled = basic()
    cleaned, removed = strip_annotation_comments(labeled)
    assert removed == 3 and read_docx(cleaned)[0] == read_docx(original)[0]
    with_tag = docx(para(mark(0, run_("a")), run_(" b "), mark(1, run_("c"))), {0: "NGAY_KY", 1: "Giữ comment văn xuôi này"})
    stripped, n = strip_annotation_comments(with_tag)
    text = read_docx(stripped)[0]
    assert n == 1 and "NGAY_KY" not in text and "Giữ comment văn xuôi này" in text
    assert strip_annotation_comments(original) == (original, 0)


def test_range_across_paragraphs_collapsed_and_whitespace_only_are_errors():
    across = (f'<w:p><w:commentRangeStart w:id="0"/>{run_("Số 18")}</w:p>'
              f'<w:p>{run_("đường A")}<w:commentRangeEnd w:id="0"/><w:r><w:commentReference w:id="0"/></w:r></w:p>')
    assert "nhiều đoạn" in convert_docx(docx(across, {0: "DIA_CHI"})).errors[0]
    collapsed = para(run_("Chữ"), '<w:commentRangeStart w:id="0"/><w:commentRangeEnd w:id="0"/>',
                     '<w:r><w:commentReference w:id="0"/></w:r>')
    assert "chưa bôi đen" in convert_docx(docx(collapsed, {0: "HO_TEN"})).errors[0]
    blank = para(run_("a"), mark(0, run_("   ")), run_("b"))
    assert "khoảng trắng" in convert_docx(docx(blank, {0: "HO_TEN"})).errors[0]


def test_overlap_duplicate_and_unlabeled_repeat():
    overlap = para(mark(0, run_("Công ty "), mark(1, run_("Sao Mai"))))
    assert any("chồng nhau" in e for e in convert_docx(docx(overlap, {0: "TO_CHUC", 1: "TO_CHUC"})).errors)
    dup = para(run_("x "), '<w:commentRangeStart w:id="0"/><w:commentRangeStart w:id="1"/>', run_("Sao Mai"),
               '<w:commentRangeEnd w:id="0"/><w:commentRangeEnd w:id="1"/>')
    c = convert_docx(docx(dup, {0: "TO_CHUC", 1: "TO_CHUC"}))
    assert c.errors == [] and len(c.entities) == 1 and any("chỉ giữ một" in w for w in c.warnings)
    missed = para(mark(0, run_(NAME)), run_(" gặp "), run_(NAME), run_(" và 'Văn An'"))
    c = convert_docx(docx(missed, {0: "HO_TEN"}))
    assert any("1 chỗ chưa gán" in w for w in c.warnings)
    assert all(NAME not in w for w in c.warnings)  # cảnh báo không in nguyên giá trị


def test_punctuation_at_the_end_is_warned_and_field_code_is_ignored():
    c = convert_docx(docx(para(mark(0, run_("0912345678,"))), {0: "SDT"}))
    assert c.errors == [] and any("dấu câu" in w for w in c.warnings)
    field = ('<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
             '<w:r><w:instrText xml:space="preserve"> HYPERLINK "mailto:an@x.vn" </w:instrText></w:r>'
             '<w:r><w:fldChar w:fldCharType="separate"/></w:r>' + run_("an@x.vn") + '<w:r><w:fldChar w:fldCharType="end"/></w:r>')
    c = convert_docx(docx(para('<w:commentRangeStart w:id="0"/>' + field + '<w:commentRangeEnd w:id="0"/>',
                               '<w:r><w:commentReference w:id="0"/></w:r>'), {0: "EMAIL"}))
    assert c.errors == [] and [e["text"] for e in c.entities] == ["an@x.vn"]


def test_run_matches_manifest_ids_and_output_passes_the_notebook_gold_reader(tmp_path):
    from notebook_worker import reviewed_gold
    original, labeled = basic()
    clean = para(run_("Không có gì cần che ở đây."))
    folder = tmp_path / "in"
    folder.mkdir()
    (folder / "TL-001.docx").write_bytes(labeled)
    (folder / "TL-002.docx").write_bytes(docx(clean))
    text1, text2 = read_docx(original)[0], read_docx(docx(clean))[0]
    manifest = tmp_path / "input_manifest.json"
    manifest.write_text(json.dumps([{"id": "R007", "text_sha256": sha(text1), "status": "extracted"},
                                    {"id": "R009", "text_sha256": sha(text2), "status": "extracted"}]), encoding="utf-8")
    out = tmp_path / "gold"
    log = []
    assert run([str(folder)], out, manifest, reviewed=True, negatives=["tl-002.docx"], log=log.append) == 0
    assert sorted(p.name for p in out.glob("*.labels.json")) == ["R007.labels.json", "R009.labels.json"]
    docs = [{"id": "R007", "group": "a", "text": text1}, {"id": "R009", "group": "b", "text": text2}]
    gold, _ = reviewed_gold(docs, out)  # đọc đúng như bộ chấm thật
    assert len(gold["R007"]) == 3 and gold["R009"] == []


def test_files_without_labels_or_with_changed_text_are_not_written(tmp_path):
    original, labeled = basic()
    folder = tmp_path / "in"
    folder.mkdir()
    (folder / "chua_gan.docx").write_bytes(docx(para(run_("Chưa gán gì"))))
    (folder / "da_sua_chu.docx").write_bytes(labeled)
    manifest = tmp_path / "m.json"
    manifest.write_text(json.dumps([{"id": "R001", "text_sha256": sha("văn bản khác"), "status": "extracted"}]))
    out = tmp_path / "gold"
    log = []
    assert run([str(folder)], out, manifest, log=log.append) == 1
    assert list(out.glob("*.labels.json")) == []  # thiếu nhãn khác với âm tính: không ghi
    assert any("không khớp tài liệu nào" in line for line in log)
    assert any("--am-tinh" in line for line in log)


def test_negative_file_with_labels_is_rejected_and_cli_writes_unreviewed(tmp_path):
    _, labeled = basic()
    path = tmp_path / "a.docx"
    path.write_bytes(labeled)
    assert run([str(path)], tmp_path / "o1", negatives=["a.docx"], log=lambda *_: None) == 1
    assert main([str(path), "--ra", str(tmp_path / "o2")]) == 0
    saved = json.loads((tmp_path / "o2" / "a.labels.json").read_text(encoding="utf-8"))
    assert saved["reviewed"] is False and saved["id"] == "a" and len(saved["entities"]) == 3
