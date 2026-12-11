"""Test phần thuần của đối chứng Presidio; phần cần Presidio/spaCy chỉ chạy khi đã cài."""
from __future__ import annotations

import re

import pytest

import do_presidio as dp


def test_resolve_prefers_higher_score_then_longer():
    spans = dp.resolve([(0, 10, "SDT", 0.5), (0, 12, "STK", 0.5), (2, 8, "CCCD", 0.9), (20, 25, "EMAIL", 0.3)])
    assert [(s.start, s.end, s.type) for s in spans] == [(2, 8, "CCCD"), (20, 25, "EMAIL")]


def test_vietnamese_patterns_compile_and_match_fake_values():
    pats = {c + str(i): re.compile(r) for i, (c, r, _, _) in enumerate(dp.VN_PATTERNS)}
    assert pats["SDT0"].search("Gọi 0912 345 678") and pats["SDT1"].search("ĐT: 024 3825 1234")
    assert pats["CCCD2"].search("CCCD 001090012345") and not pats["CCCD2"].search("1001090012345")
    for code, _, score, context in dp.VN_PATTERNS:
        assert 0 < score <= 1 and all(" " not in w for w in context), code  # Presidio so ngữ cảnh theo từng từ


def test_presidio_vn_engine_runs_without_model():
    pytest.importorskip("presidio_analyzer")
    spacy = pytest.importorskip("spacy")
    if not spacy.util.is_package("en_core_web_lg"):
        pytest.skip("chưa có en_core_web_lg")

    class NoModel:
        def predict(self, texts, labels, threshold):
            return [[] for _ in texts]

    run = dp.run_vn(dp.vn_engine(NoModel()))
    text = "Số điện thoại 0912345678, mã số thuế 0101234567, email an@vidu.vn."
    found = {(text[s.start:s.end], s.type) for s in run(text, None)}
    assert ("0912345678", "SDT") in found and ("an@vidu.vn", "EMAIL") in found
