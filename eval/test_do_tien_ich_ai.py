"""Test đo tiện ích LLM bằng mô hình giả (không gọi mạng), trên bộ giả VL03."""
from __future__ import annotations

import json

import pytest

import do_tien_ich_ai as ti


def _echo(system, user, seed=None):
    """Mô hình giả: chép lại cả văn bản. Bản che giữ mã nên thay ngược ra gần đúng bản gốc
    (cùng một số viết hai kiểu nhận cùng mã, thay ngược ra kiểu viết đầu tiên)."""
    return user.split("--- VĂN BẢN ---\n", 1)[1]


def test_metrics_basics():
    assert ti.chrf("Công ty An Bình", "công ty an bình") == pytest.approx(1.0)
    assert ti.token_f1("a b c", "a b d") == pytest.approx(2 / 3)
    assert ti.chrf("", "x") == 0.0
    # số viết khác dấu ngăn vẫn được coi là cùng giá trị; số dính vào số khác thì không ghép nhầm
    assert ti.present({"0912 345 678"}, "Gọi 0912.345.678 nhé") == {"0912 345 678"}
    assert ti.present({"0912345678"}, "năm 2026 091 và 2345678") == set()


def test_local_only_by_default():
    with pytest.raises(ValueError):
        ti.OpenAIChat("https://api.example.com/v1", "m")
    ti.OpenAIChat("http://127.0.0.1:11434/v1", "m")
    ti.OpenAIChat("https://api.example.com/v1", "m", allow_remote=True)


def test_gold_masking_restores_to_original_and_redaction_loses_facts(tmp_path):
    docs = ti.load_docs(ti.HERE / "data")[:3]
    rows = ti.run(docs, _echo, {}, None, ["goc", "che_dap_an", "xoa_dap_an"], ["tom_tat"],
                  tmp_path / "cache.jsonl", log=lambda *_: None)
    s = ti.summarize(rows)
    assert s["che_dap_an"]["chrf"] > 0.99 and s["che_dap_an"]["giu_du_kien"] == pytest.approx(1.0)
    assert s["che_dap_an"]["lo_trong_dau_ra"] == 0 and s["che_dap_an"]["ma_bia"] == 0
    assert s["xoa_dap_an"]["giu_du_kien"] == 0.0 and s["xoa_dap_an"]["chrf"] < 1.0
    # lần chạy sau dùng lại câu trả lời đã lưu, không gọi mô hình
    again = ti.run(docs, lambda *a, **k: pytest.fail("không được gọi lại"), {}, None,
                   ["goc", "che_dap_an", "xoa_dap_an"], ["tom_tat"], tmp_path / "cache.jsonl", log=lambda *_: None)
    assert again == rows


def test_viguard_condition_counts_leaks_it_missed():
    doc = ti.load_docs(ti.HERE / "data")[0]
    rows = ti.run([doc], _echo, {}, None, ["goc", "che_viguard"], ["tom_tat"], log=lambda *_: None)
    assert rows[0]["condition"] == "che_viguard" and rows[0]["lo_trong_dau_ra"] >= 0
    report = ti.markdown(ti.summarize(rows), {"model": "gia", "n_docs": 1, "detector": "chỉ luật"})
    assert "che_viguard" in report and json.dumps(rows)
