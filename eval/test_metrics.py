import pytest

from metrics import Span, detection_scores, f_beta, protection, protection_summary


def test_f_beta():
    assert f_beta(1, 1, 2) == 1
    assert f_beta(0, 0, 2) == 0
    # Recall nặng hơn: P=0,5 R=1 cho F2 cao hơn P=1 R=0,5
    assert f_beta(0.5, 1, 2) > f_beta(1, 0.5, 2)
    assert f_beta(0.5, 1, 2) == pytest.approx(5 * 0.5 / (4 * 0.5 + 1))


def test_strict_and_overlap():
    gold = [Span(0, 10, "HO_TEN"), Span(20, 35, "DIA_CHI")]
    pred = [Span(0, 10, "HO_TEN"), Span(24, 35, "DIA_CHI"), Span(40, 45, "TO_CHUC")]
    strict = detection_scores([(gold, pred)], "strict")
    assert strict["tong"]["tp"] == 1 and strict["tong"]["du_doan"] == 3 and strict["tong"]["dap_an"] == 2
    overlap = detection_scores([(gold, pred)], "overlap")
    assert overlap["theo_loai"]["DIA_CHI"]["tp"] == 1
    assert overlap["theo_loai"]["TO_CHUC"]["precision"] == 0


def test_overlap_matches_each_gold_once():
    gold = [Span(0, 20, "DIA_CHI")]
    pred = [Span(0, 5, "DIA_CHI"), Span(8, 20, "DIA_CHI")]  # hai mảnh của một địa chỉ
    s = detection_scores([(gold, pred)], "overlap")["tong"]
    assert s["tp"] == 1 and s["precision"] == 0.5 and s["recall"] == 1


def test_protection_ignores_type_and_spaces():
    text = "Ông Nguyễn Văn An ở 12 Lê Lợi, gọi 0912345678."
    a = text.index("Nguyễn")
    gold = [Span(a, a + 13, "HO_TEN"), Span(text.index("12"), text.index(","), "DIA_CHI"),
            Span(text.index("09"), text.index("09") + 10, "SDT")]
    pred = [Span(a, a + 13, "TO_CHUC"),            # sai loại nhưng vẫn che kín
            Span(text.index("Lê"), text.index(","), "DIA_CHI"),  # sót "12": lộ một phần
            Span(0, 3, "HO_TEN")]                  # che thừa "Ông"
    p = protection(text, gold, pred)
    assert (p["che_kin"], p["lo_mot_phan"], p["lo_hoan_toan"]) == (1, 1, 1)
    assert p["ky_tu_che_thua"] == 3
    s = protection_summary([p])
    assert s["ti_le_che_kin"] == pytest.approx(1 / 3)


def test_dataset_matches_sources():
    """Đáp án trong eval/data phải đúng bằng bản dựng lại từ eval/nguon: không sửa tay dữ liệu đã dựng."""
    import json
    from pathlib import Path

    from xay_du_lieu import build

    here = Path(__file__).resolve().parent
    sources = sorted((here / "nguon").glob("*.txt"))
    assert sources
    for src in sources:
        text, entities = build(src)
        assert (here / "data" / f"{src.stem}.txt").read_text(encoding="utf-8") == text
        saved = json.loads((here / "data" / f"{src.stem}.labels.json").read_text(encoding="utf-8"))
        assert saved["entities"] == entities


def test_docx_build_is_byte_identical(tmp_path):
    """Bản .docx dựng lại phải trùng từng byte với bản trong eval/data (không phụ thuộc giờ dựng)."""
    from pathlib import Path

    pytest.importorskip("docx")
    from xay_du_lieu import build, write_docx

    here = Path(__file__).resolve().parent
    for src in sorted((here / "nguon").glob("*.txt")):
        text, _ = build(src)
        write_docx(text, tmp_path / "x.docx")
        assert (tmp_path / "x.docx").read_bytes() == (here / "data" / f"{src.stem}.docx").read_bytes(), src.name
