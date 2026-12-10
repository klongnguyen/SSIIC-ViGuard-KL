"""Test đọc vùng bôi vàng trong PDF thành nhãn, trên PDF hoàn toàn giả dựng bằng PyMuPDF."""
from __future__ import annotations

import json
import os

import pytest

pymupdf = pytest.importorskip("pymupdf")
pytest.importorskip("PIL")
matplotlib = pytest.importorskip("matplotlib")

import comment_sang_nhan as cs
import kiem_dinh_b as kd
import pdf_sang_nhan as ps
from viguard_engine.document import read_document

FONT = os.path.join(matplotlib.get_data_path(), "fonts/ttf/DejaVuSans.ttf")
LINES = ["HỢP ĐỒNG DỊCH VỤ SỐ 012/2026",
         "Bên A: Công ty TNHH Mẫu Giả Một, địa chỉ số 12 đường Mẫu, quận Hai.",
         "Đại diện: ông Nguyễn Văn An, điện thoại 0900000123.",
         "Anh An phụ trách theo dõi, ký ngày 12/12/2026."]


def make_pdf(highlights=(), lines=LINES):
    """highlights: [(chuỗi cần bôi, nội dung comment)]. Bôi lần xuất hiện đầu tiên."""
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_font(fontname="dj", fontfile=FONT)
    for i, line in enumerate(lines):
        page.insert_text((60, 100 + 24 * i), line, fontname="dj", fontsize=11)
    for needle, content in highlights:
        quads = page.search_for(needle, quads=True)
        annot = page.add_highlight_annot(quads=quads[:1])
        if content:
            annot.set_info(content=content)
        annot.update()
    data = doc.tobytes()
    doc.close()
    return data


MARKS = [("Công ty TNHH Mẫu Giả Một", "TO_CHUC"), ("Nguyễn Văn An", "HO_TEN"), ("0900000123", "sdt"),
         ("12/12/2026", "NGAY_KY")]


def test_text_equals_the_engine_text_and_ignores_annotations():
    clean, marked = make_pdf(), make_pdf(MARKS)
    assert ps.extract_text(marked)[0] == ps.extract_text(clean)[0]
    assert ps.extract_text(clean)[0] == read_document(clean, "pdf").text  # đúng đường PDF của sản phẩm


def test_highlights_become_offsets_and_extra_labels_are_ignored():
    c = ps.convert_pdf(make_pdf(MARKS))
    assert not c.errors
    found = {(e["type"], e["text"]) for e in c.entities}
    assert found == {("TO_CHUC", "Công ty TNHH Mẫu Giả Một"), ("HO_TEN", "Nguyễn Văn An"), ("SDT", "0900000123")}
    for e in c.entities:
        assert c.text[e["start"]:e["end"]] == e["text"]
    assert any("NGAY_KY" in w for w in c.warnings)  # nhãn dư được bỏ qua, chỉ báo số lượng
    strict = ps.convert_pdf(make_pdf(MARKS), "error")
    assert strict.errors and any("NGAY_KY" in e for e in strict.errors)


def test_highlight_without_comment_and_without_text_are_errors():
    c = ps.convert_pdf(make_pdf([("Nguyễn Văn An", "")]))
    assert any("không có comment" in e for e in c.errors)
    doc = pymupdf.open()
    page = doc.new_page()
    annot = page.add_highlight_annot(quads=[pymupdf.Rect(50, 50, 200, 70).quad])
    annot.set_info(content="HO_TEN")
    annot.update()
    empty = ps.convert_pdf(doc.tobytes())
    assert any("không bao chữ nào" in e for e in empty.errors)


def test_non_contiguous_highlight_is_an_error():
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_font(fontname="dj", fontfile=FONT)
    page.insert_text((60, 100), "Nguyễn Văn An gọi 0900000123 hôm nay", fontname="dj", fontsize=11)
    quads = page.search_for("Nguyễn", quads=True)[:1] + page.search_for("0900000123", quads=True)[:1]
    annot = page.add_highlight_annot(quads=quads)  # một vùng bôi gồm hai mảnh cách nhau
    annot.set_info(content="HO_TEN")
    annot.update()
    c = ps.convert_pdf(doc.tobytes())
    assert any("không liền mạch" in e for e in c.errors) and not c.entities


def test_scan_corpus_gold_step_and_run_with_manifest(tmp_path):
    raw = tmp_path / "raw" / "nguon-a"
    raw.mkdir(parents=True)
    (raw / "rieng.pdf").write_bytes(make_pdf(MARKS[:3]))
    (raw / "ban-xuat.pdf").write_bytes(make_pdf([], LINES[:2]))  # không có Word cùng tên trong phiên này
    docs, report, inv = kd.scan_corpus(tmp_path / "raw", dev_sources=(), plan="A")
    assert {d["group"] for d in docs} == {"nguon-a/rieng", "nguon-a/ban-xuat"} and not inv["unlabelable"]
    assert {d["extraction"] for d in docs} == {"pymupdf_dict_sorted"}
    only = [d for d in docs if d["group"].endswith("rieng")]
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps([{"id": "nguon-a-01", "text_sha256": only[0]["text_sha256"]}]), encoding="utf-8")
    logs = []
    code = cs.run([str(tmp_path / "raw")], tmp_path / "gold", manifest, True, [], "ignore", log=logs.append)
    gold = json.loads((tmp_path / "gold" / "nguon-a-01.labels.json").read_text(encoding="utf-8"))
    assert len(gold["entities"]) == 3 and gold["text_sha256"] == only[0]["text_sha256"]
    assert any("không nằm trong phiên" in line for line in logs) and code == 0
    # EXCLUDE loại một tệp khỏi phiên
    docs2, report2, _ = kd.scan_corpus(tmp_path / "raw", dev_sources=(), plan="A", exclude=["ban-xuat.pdf"])
    assert [d["group"] for d in docs2] == ["nguon-a/rieng"]
    assert any(r["status"] == "excluded_by_user" for r in report2)


def test_drive_comments_label_quoted_text_longest_first_and_report_ambiguity():
    lines = ["Ông Nguyễn Văn An, điện thoại 0900000123.", "Anh An ký nhận. Liên hệ lại ông Nguyễn Văn An.", "Địa chỉ: số 12 Mẫu."]
    data = make_pdf([], lines)
    comments = [{"content": "HO_TEN", "quoted": "Nguyễn Văn  An"},   # khoảng trắng thừa; xuất hiện 2 lần, 1 nhận xét
                {"content": "HO_TEN", "quoted": "An"},               # chỉ "Anh An" nằm ngoài tên dài
                {"content": "sdt", "quoted": "0900000123"},
                {"content": "ghi chú tự do", "quoted": "Mẫu"}]
    c = ps.convert_pdf(data, drive_comments=comments)
    assert not c.errors, c.errors
    values = sorted((e["type"], e["text"]) for e in c.entities)
    assert values == [("HO_TEN", "An"), ("HO_TEN", "Nguyễn Văn An"), ("HO_TEN", "Nguyễn Văn An"), ("SDT", "0900000123")]
    assert any("2 lần xuất hiện" in w for w in c.warnings) and any("bỏ qua" in w for w in c.warnings)
    for e in c.entities:
        assert c.text[e["start"]:e["end"]] == e["text"]


def test_drive_comment_errors_missing_quote_missing_text_and_conflicting_labels():
    data = make_pdf([], LINES)
    c = ps.convert_pdf(data, drive_comments=[{"content": "HO_TEN", "quoted": ""},
                                             {"content": "HO_TEN", "quoted": "Không có trong tài liệu"},
                                             {"content": "HO_TEN", "quoted": "Mẫu Giả"}, {"content": "TO_CHUC", "quoted": "Mẫu Giả"}])
    messages = " | ".join(c.errors)
    assert "không kèm đoạn chữ" in messages and "không tìm thấy" in messages and "nhiều nhãn khác nhau" in messages
    assert "Không có trong tài liệu" not in messages  # thông báo không in nội dung


def test_sidecar_comments_are_used_by_run_and_skipped_by_corpus_scan(tmp_path):
    raw = tmp_path / "raw" / "nguon-a"
    raw.mkdir(parents=True)
    (raw / "r.pdf").write_bytes(make_pdf())
    (raw / "r.pdf.drive_comments.json").write_text(json.dumps(
        [{"content": "HO_TEN", "quoted": "Nguyễn Văn An"}, {"content": "SDT", "quoted": "0900000123"}], ensure_ascii=False), encoding="utf-8")
    docs, report, _ = kd.scan_corpus(tmp_path / "raw", dev_sources=(), plan="A")
    assert [d["group"] for d in docs] == ["nguon-a/r"] and not any("drive_comments" in r["file"] for r in report)
    manifest = tmp_path / "m.json"
    manifest.write_text(json.dumps([{"id": "a-01", "text_sha256": docs[0]["text_sha256"]}]), encoding="utf-8")
    assert cs.run([str(tmp_path / "raw")], tmp_path / "gold", manifest, True, [], "ignore", log=lambda *_: None) == 0
    gold = json.loads((tmp_path / "gold" / "a-01.labels.json").read_text(encoding="utf-8"))
    assert {e["type"] for e in gold["entities"]} == {"HO_TEN", "SDT"}
