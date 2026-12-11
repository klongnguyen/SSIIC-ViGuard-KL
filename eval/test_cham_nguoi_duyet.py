"""Test chấm thử nghiệm người duyệt: bản xuất dựng bằng mask_docx trên tài liệu giả VL03, phiếu giả."""
from __future__ import annotations

import csv

import pytest

pytest.importorskip("lxml")

import cham_nguoi_duyet as cn  # noqa: E402
from viguard_engine import Entity, EntitySource, Mode, mask_docx  # noqa: E402

DOC = "07_bien_ban_hop"


def _export(keep_every=None, mode=Mode.REVERSIBLE, extra=None):
    """Giả lập người duyệt: che theo đáp án, bỏ sót mỗi đáp án thứ `keep_every`, che thừa thêm `extra` (chuỗi)."""
    original, gold = cn.load_reference(cn.HERE / "data", DOC)

    def find(text):
        assert text == original
        ents = [Entity(g.start, g.end, g.type, text[g.start:g.end], 1.0, EntitySource.REGEX)
                for i, g in enumerate(gold) if not (keep_every and i % keep_every == 0)]
        if extra:
            s = text.index(extra)
            if not any(e.start < s + len(extra) and s < e.end for e in ents):
                ents.append(Entity(s, s + len(extra), "TU_CHON", extra, 1.0, EntitySource.REGEX))
        return sorted(ents, key=lambda e: e.start)

    return mask_docx((cn.HERE / "data" / f"{DOC}.docx").read_bytes(), find, mode).content, len(gold)


def _score(content):
    from viguard_engine import docx_text
    original, gold = cn.load_reference(cn.HERE / "data", DOC)
    return cn.score_export(original, docx_text(content), gold)


def test_perfect_review_has_no_leak_and_no_overmask():
    content, n = _export()
    s = _score(content)
    assert s["dap_an"] == n and s["che_kin"] == n and s["lo_hoan_toan"] == 0 and s["ky_tu_che_thua"] == 0


def test_missed_entities_are_leaks_and_extra_masking_is_counted():
    content, n = _export(keep_every=3, extra="Biên bản")
    s = _score(content)
    assert s["lo_hoan_toan"] == len(range(0, n, 3)) and s["che_kin"] == n - s["lo_hoan_toan"]
    assert s["ky_tu_che_thua"] >= len("Biênbản")


def test_redaction_mode_scores_the_same():
    content, n = _export(mode=Mode.REDACT)
    assert _score(content)["che_kin"] == n


def test_sheet_assignment_and_paired_summary(tmp_path):
    plan = cn.assign(4, ["a", "b", "c", "d"])
    assert len(plan) == 16
    for p in {r["nguoi"] for r in plan}:
        conds = [r["dieu_kien"] for r in plan if r["nguoi"] == p]
        assert conds.count("lop2_tat") == conds.count("lop2_bat") == 2
    good, _ = _export()
    bad, _ = _export(keep_every=2)
    (tmp_path / "tot.docx").write_bytes(good)
    (tmp_path / "sot.docx").write_bytes(bad)
    with open(tmp_path / "phieu.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["nguoi", "tai_lieu", "dieu_kien", "giay", "tep_xuat"])
        for person in ("P01", "P02", "P03"):
            w.writerow([person, DOC, "lop2_tat", "300", "sot.docx"])
            w.writerow([person, DOC, "lop2_bat", "360", "tot.docx"])
    summary = cn.summarize(cn.score_sheet(tmp_path / "phieu.csv", cn.HERE / "data"))
    assert summary["theo_dieu_kien"]["lop2_bat"]["lo_hoan_toan"] == 0
    d = summary["so_cap_trong_nguoi"]["lo_hoan_toan"]
    assert d["n_nguoi"] == 3 and d["hieu_trung_binh"] < 0 and d["p_hoan_vi"] == pytest.approx(0.25)
    assert summary["so_cap_trong_nguoi"]["giay"]["hieu_trung_binh"] == pytest.approx(60)
