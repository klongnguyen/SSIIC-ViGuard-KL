"""P1: sinh regex RE2 từ ví dụ. Dữ liệu là giả."""

import importlib.util

import pytest

pytest.importorskip("re2") if importlib.util.find_spec("re2") is None else None
needs_re2 = pytest.mark.skipif(importlib.util.find_spec("re2") is None, reason="chưa cài google-re2")

from viguard_engine import detect
from viguard_engine.custom import compile_regex
from viguard_engine.pattern_induction import induce_pattern

pytestmark = needs_re2


def covers(result, *values):
    compiled = compile_regex(result["pattern"])
    return all(compiled.search(v) is not None for v in values)


def test_project_codes_become_a_structural_pattern():
    r = induce_pattern(["PRJ-ALPHA-26", "PRJ-BETA-26", "PRJ-GAMMA-27", "PRJ-DELTA-27"])
    assert r["pattern"] == r"\bPRJ-[A-Z]{4,5}-\d{2}\b"
    assert (r["shapes"], r["examples"], r["warnings"]) == (1, 4, [])
    assert covers(r, "PRJ-OMEGA-31") and not covers(r, "DH-0045", "PRJ-OMEGA-3", "prj-alpha-26")


def test_digits_always_generalize_but_fixed_letters_stay_literal():
    r = induce_pattern(["HD-2026/001", "HD-2026/017", "HD-2027/102"])
    assert r["pattern"] == r"\bHD-\d{4}/\d{3}\b"
    assert covers(r, "HD-2031/999") and not covers(r, "HX-2026/001")


def test_variable_length_runs_use_observed_min_and_max():
    r = induce_pattern(["AB-1", "AB-12", "AB-123"])
    assert r["pattern"] == r"\bAB-\d{1,3}\b"


def test_case_classes_follow_the_examples():
    assert "[a-z]" in induce_pattern(["abc-12", "xyz-34"])["pattern"]
    assert "[A-Za-z]" in induce_pattern(["Alpha-1", "BETA-2", "gamma-3"])["pattern"]


def test_two_structures_become_an_alternation_and_five_are_refused():
    r = induce_pattern(["PRJ-ALPHA-26", "PRJ-BETA-27", "KH/2026/05", "KH/2027/11"])
    assert r["shapes"] == 2 and r["pattern"].startswith(r"\b(?:") and covers(r, "PRJ-OMEGA-30", "KH/2030/12")
    with pytest.raises(ValueError, match="kiểu cấu trúc"):
        induce_pattern(["A-1", "B/2", "C.3", "D_4", "E:5"])


def test_single_example_keeps_letters_and_warns():
    r = induce_pattern(["PRJ-ALPHA-26"])
    assert r["pattern"] == r"\bPRJ-ALPHA-\d{2}\b" and any("1 ví dụ" in w for w in r["warnings"])


def test_separators_and_regex_metacharacters_are_escaped():
    r = induce_pattern(["A.B(1)", "A.B(2)"])
    compiled = compile_regex(r["pattern"])
    assert compiled.fullmatch("A.B(7)") and not compiled.fullmatch("AxB(7)")


def test_edges_that_are_separators_get_no_word_boundary():
    r = induce_pattern(["(PRJ-1)", "(PRJ-2)"])
    assert not r["pattern"].startswith(r"\b") and not r["pattern"].endswith(r"\b")


def test_vietnamese_letters_use_unicode_classes_and_no_ascii_boundary():
    r = induce_pattern(["Phượng Hoàng", "Bình Minh Sao"])
    assert r["shapes"] == 1 or r["shapes"] == 2
    r2 = induce_pattern(["Đồng-01", "Đông-02", "Đỏ-03"])
    assert r2["pattern"].startswith(r"\p{") or r2["pattern"].startswith("(?:") or "\\b" not in r2["pattern"][:2]
    assert covers(r2, "Đồng-09")


def test_negative_documents_report_false_positives():
    r = induce_pattern(["PRJ-ALPHA-26", "PRJ-BETA-27"], negatives=["Thông báo: PRJ-TEST-00 chỉ là mẫu. Đơn DH-0045."])
    assert r["negative_count"] == 1 and r["negative_matches"] == ["PRJ-TEST-00"]
    assert any("không chứa bí mật" in w for w in r["warnings"])
    clean = induce_pattern(["PRJ-ALPHA-26", "PRJ-BETA-27"], negatives=["Nghỉ lễ. DH-0045 giao thứ Ba."])
    assert clean["negative_count"] == 0 and clean["warnings"] == []


def test_all_digit_examples_warn_about_being_generic():
    r = induce_pattern(["123456", "654321"])
    assert any("phần chữ cố định" in w for w in r["warnings"])


def test_bad_input_is_refused_without_echoing_the_examples():
    for bad in ([], ["   "], ["---", "..."], ["x" * 201]):
        with pytest.raises(ValueError):
            induce_pattern(bad)
    with pytest.raises(ValueError) as err:
        induce_pattern(["---", "..."])
    assert "---" not in str(err.value)


def test_duplicates_and_whitespace_are_cleaned_and_unicode_normalized():
    import unicodedata
    r = induce_pattern(["  PRJ-A-1 ", "PRJ-A-1", unicodedata.normalize("NFD", "PRJ-B-2")])
    assert r["examples"] == 2


def test_generated_pattern_works_as_a_policy_regex_rule():
    r = induce_pattern(["PRJ-ALPHA-26", "PRJ-BETA-26", "PRJ-GAMMA-27"])
    found = detect("Dự án PRJ-OMEGA-31 và PRJ-ALPHA-26. Đơn DH-0045.", {"regex": [{"code": "MA_DU_AN", "pattern": r["pattern"]}]})
    assert [(e.type, e.text) for e in found] == [("MA_DU_AN", "PRJ-OMEGA-31"), ("MA_DU_AN", "PRJ-ALPHA-26")]
