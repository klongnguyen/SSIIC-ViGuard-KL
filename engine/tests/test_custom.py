"""Nhãn tùy biến: regex bằng RE2 (D1 = a) và từ khóa có biến thể không dấu (D2 = g)."""

import importlib.util
import time

import pytest

from viguard_engine import compile_regex, detect, fold, keyword_key

needs_re2 = pytest.mark.skipif(importlib.util.find_spec("re2") is None, reason="chưa cài google-re2")


# --- D1: regex bằng RE2 ---

@needs_re2
def test_regex_rule_catches_codes_that_do_not_exist_yet():
    pol = {"regex": [{"code": "MA_DU_AN", "pattern": r"PH-\d{4}-\d{3}"}]}
    found = detect("Dự án PH-2026-017 và PH-2027-001.", pol)
    assert [(e.type, e.text) for e in found] == [("MA_DU_AN", "PH-2026-017"), ("MA_DU_AN", "PH-2027-001")]


@needs_re2
def test_redos_pattern_runs_in_linear_time():
    """(a+)+$ làm thư viện re dò ngược theo cấp số nhân; RE2 chạy xong ngay."""
    pol = {"regex": [{"code": "XAU", "pattern": r"(a+)+$"}]}
    start = time.perf_counter()
    detect("a" * 50_000 + "!", pol)
    assert time.perf_counter() - start < 2


@needs_re2
@pytest.mark.parametrize("pattern", [r"(?<=PH-)\d+", r"(\w)\1", "", "x" * 501, "(", r"a*", r"x?"])
def test_bad_patterns_rejected_without_echoing_them(pattern):
    with pytest.raises(ValueError) as err:
        compile_regex(pattern)
    if len(pattern) > 3:
        assert pattern not in str(err.value)  # thông báo lỗi không lặp lại mẫu (có thể chứa bí mật)


@needs_re2
def test_regex_works_without_model_and_with_vietnamese_offsets():
    text = "Phượng Hoàng mã PH-2026-017"
    (e,) = detect(text, {"regex": [{"code": "MA", "pattern": r"PH-\d{4}-\d{3}"}]})
    assert text[e.start:e.end] == "PH-2026-017"


# --- D2: từ khóa ---

def test_fold_handles_d_and_tones():
    assert fold("Đường Phượng Hoàng") == "duong phuong hoang"
    assert keyword_key("PRJ-ALPHA-26", True) == "prj alpha 26"


def test_keyword_entered_once_matches_unaccented_text():
    pol = {"keywords": [{"code": "DU_AN", "terms": ["Phượng Hoàng"], "fold": True}]}
    for text in ("Kế hoạch Phượng Hoàng", "ke hoach phuong hoang", "KẾ HOẠCH PHƯỢNG HOÀNG", "phượng   hoàng"):
        found = detect(text, pol)
        assert [e.type for e in found] == ["DU_AN"], text
        assert fold(found[0].text).split() == ["phuong", "hoang"]


def test_keyword_without_fold_requires_accents():
    pol = {"keywords": [{"code": "DU_AN", "terms": ["Hoa"], "fold": False}]}
    assert [e.text for e in detect("dự án Hoa", pol)] == ["Hoa"]
    assert detect("hòa bình, hóa đơn, hoa", pol)[0].text == "hoa"  # chỉ "hoa", không phải "hòa", "hóa"
    assert len(detect("hòa bình", pol)) == 0


def test_keyword_matches_whole_words_only():
    pol = {"keywords": [{"code": "DU_AN", "terms": ["Hoa"], "fold": True}]}
    assert detect("Phượng Hoàng, Hoan", pol) == []  # không bắt bên trong từ khác


def test_keyword_separators_are_equivalent_and_longest_wins():
    pol = {"keywords": [{"code": "DU_AN", "terms": ["PRJ-ALPHA-26", "PRJ"], "fold": True}]}
    found = detect("mã PRJ ALPHA 26 và prj-alpha-26, riêng PRJ", pol)
    assert [e.text for e in found] == ["PRJ ALPHA 26", "prj-alpha-26", "PRJ"]


def test_many_keywords_scale_with_text_not_with_list():
    terms = [f"Dự án số {i}" for i in range(2000)]
    pol = {"keywords": [{"code": "DU_AN", "terms": terms, "fold": True}]}
    text = "Báo cáo về du an so 1999 và dự án số 7. " * 200
    start = time.perf_counter()
    found = detect(text, pol)
    assert len(found) == 400 and time.perf_counter() - start < 2


# --- Lỗi có sẵn phát hiện khi làm D1 (nhật ký 07/12): regex email chạy theo bình phương độ dài ---

@pytest.mark.parametrize("text", ["a" * 100_000, "a." * 50_000, "a@" + "b" * 100_000, "1 " * 50_000])
def test_builtin_regex_stays_fast_on_long_input(text):
    start = time.perf_counter()
    detect(text)
    assert time.perf_counter() - start < 1  # trước khi sửa: 100.000 chữ "a" mất hàng chục giây


def test_email_still_found_after_fix():
    assert [e.text for e in detect("Liên hệ: an.nguyen+hd@cong-ty.com.vn, hoặc (b@x.vn).")] == \
        ["an.nguyen+hd@cong-ty.com.vn", "b@x.vn"]
