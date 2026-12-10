import hashlib
import json
import zipfile

import pytest

from real_input_loader import load_real_input_zip, select_source_variants


def test_wrapped_json_with_extra_readme_is_accepted(tmp_path):
    payloads = {"inputs.json": json.dumps([{"id": "fake", "text": "Synthetic"}]).encode(),
                "input_manifest.json": json.dumps([{"status": "extracted"}]).encode()}
    manifest = {"contains_predictions": False, "files_sha256": {
        name: hashlib.sha256(payload).hexdigest() for name, payload in payloads.items()}}
    packet = tmp_path / "data.zip"
    with zipfile.ZipFile(packet, "w") as z:
        z.writestr("wrapper/", "")
        z.writestr("README.txt", "Not an input document in prepared JSON mode")
        for name, payload in payloads.items():
            z.writestr("wrapper/" + name, payload)
        z.writestr("wrapper/packet_manifest.json", json.dumps(manifest))
    dest, mode, rows = load_real_input_zip(packet, tmp_path / "out")
    assert mode == "prepared_json"
    assert json.loads((dest / "inputs.json").read_text(encoding="utf-8"))[0]["id"] == "fake"


def test_raw_nested_text_and_office_lock(tmp_path):
    packet = tmp_path / "raw.zip"
    with zipfile.ZipFile(packet, "w") as z:
        z.writestr("documents/sample.txt", "Synthetic test text only")
        z.writestr("documents/~$lock.xlsx", "lock")
        z.writestr("__MACOSX/metadata", "ignore")
    dest, mode, rows = load_real_input_zip(packet, tmp_path / "out")
    docs = json.loads((dest / "inputs.json").read_text(encoding="utf-8"))
    assert mode == "raw_documents" and len(docs) == 1
    assert docs[0]["text"] == "Synthetic test text only"
    assert len(rows) == 1 and rows[0]["status"] == "extracted"


def test_standalone_pdf_is_not_dropped_when_deduplicating():
    docs = [{"id": "pdf", "source": "a.pdf", "group": "a"},
            {"id": "word", "source": "a.docx", "group": "a"},
            {"id": "only-pdf", "source": "b.pdf", "group": "b"}]
    assert {d["id"] for d in select_source_variants(docs)} == {"word", "only-pdf"}
    assert len(select_source_variants(docs, True)) == 3


@pytest.mark.parametrize("name", ["../outside.txt", "/absolute.txt", "C:/outside.txt", "folder/../../bad.txt"])
def test_zip_paths_are_checked_before_extraction(tmp_path, name):
    packet = tmp_path / "bad.zip"
    with zipfile.ZipFile(packet, "w") as z:
        z.writestr(name, "synthetic")
    with pytest.raises(ValueError, match="đường dẫn"):
        load_real_input_zip(packet, tmp_path / "out")
    assert not (tmp_path / "out").exists()


def test_size_error_is_explicit_not_format_error(tmp_path):
    packet = tmp_path / "large.zip"
    with zipfile.ZipFile(packet, "w") as z:
        z.writestr("sample.txt", "a" * 100)
    with pytest.raises(ValueError, match="dung lượng"):
        load_real_input_zip(packet, tmp_path / "out", max_bytes=10)


def test_single_docx_container_is_not_mistaken_for_document_zip(tmp_path):
    docx = pytest.importorskip("docx")
    document = docx.Document()
    document.add_paragraph("Synthetic sample only")
    packet = tmp_path / "office_as_input.zip"
    document.save(packet)
    dest, mode, rows = load_real_input_zip(packet, tmp_path / "out")
    docs = json.loads((dest / "inputs.json").read_text(encoding="utf-8"))
    assert mode == "single_office_document" and len(docs) == 1
    assert "Synthetic sample only" in docs[0]["text"]


def test_single_xlsx_preserves_zero_padding_and_does_not_evaluate_formula(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    book = openpyxl.Workbook()
    book.active["A1"] = "Synthetic identifier"
    book.active["A2"] = 1234
    book.active["A2"].number_format = "000000"
    book.active["B2"] = "=1+1"
    packet = tmp_path / "sheet_as_input.zip"
    book.save(packet)
    dest, mode, rows = load_real_input_zip(packet, tmp_path / "out")
    docs = json.loads((dest / "inputs.json").read_text(encoding="utf-8"))
    assert mode == "single_office_document"
    assert "001234" in docs[0]["text"] and "=1+1" in docs[0]["text"]


def test_pdf_without_text_is_reported_as_unprocessed(tmp_path):
    pypdf = pytest.importorskip("pypdf")
    from io import BytesIO
    writer = pypdf.PdfWriter()
    writer.add_blank_page(width=200, height=200)
    pdf = BytesIO()
    writer.write(pdf)
    packet = tmp_path / "raw.zip"
    with zipfile.ZipFile(packet, "w") as z:
        z.writestr("blank.pdf", pdf.getvalue())
        z.writestr("sample.txt", "Synthetic text")
    dest, mode, rows = load_real_input_zip(packet, tmp_path / "out")
    assert next(r for r in rows if r["source"] == "blank.pdf")["status"] == "extraction_failed"
    assert len(json.loads((dest / "inputs.json").read_text(encoding="utf-8"))) == 1
