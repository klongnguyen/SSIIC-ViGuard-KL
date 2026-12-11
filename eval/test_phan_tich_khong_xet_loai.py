"""Test phân tích hậu kiểm không xét loại trên bản ghi giả (giá trị đều bịa, không lấy từ tài liệu thật)."""
from __future__ import annotations

import json

import phan_tich_khong_xet_loai as pt

TEXT = "CMND 012345678901, MST 8012345678, SĐT 0912345678, tên Nguyễn Văn An."


def _span(text, value, kind):
    start = text.index(value)
    return {"start": start, "end": start + len(value), "type": kind}


def _record(pred, doc_id="d1", family="h1", folder="n1"):
    gold = [_span(TEXT, "012345678901", "CMND"), _span(TEXT, "8012345678", "MST"),
            _span(TEXT, "0912345678", "SDT"), _span(TEXT, "Nguyễn Văn An", "HO_TEN")]
    return {"id": doc_id, "family": family, "folder": folder, "text": TEXT, "gold": gold, "pred": pred,
            "elapsed_s": 0.0, "n_words": len(TEXT.split())}


def test_masked_but_mistyped_counts_as_leak_only_when_typed():
    # CMND bị nhận thành CCCD (vẫn che), MST nhận đúng, SĐT sót hẳn
    rec = _record([_span(TEXT, "012345678901", "CCCD"), _span(TEXT, "8012345678", "MST")])
    r = pt.analyze_config([rec], repetitions=200)
    assert r["truc_tiep_theo_loai"]["so_lo_hoan_toan"] == 2          # CMND (sai loại) + SĐT
    assert r["truc_tiep_khong_xet_loai"]["so_lo_hoan_toan"] == 1     # chỉ SĐT thật sự còn hiện
    assert r["truc_tiep_gop_so_dinh_danh"]["so_lo_hoan_toan"] == 1   # CMND ≡ CCCD
    row = r["phan_ra_truc_tiep"]["CMND"]
    assert row["che_kin_dung_loai"] == 0 and row["che_kin_khac_loai"] == {"CCCD": 1}
    assert r["phan_ra_truc_tiep"]["SDT"]["lo_hoan_toan"] == 1
    assert r["recall_chat_truc_tiep_gop_so_dinh_danh"]["tp_chat"] == 2


def test_twelve_digit_tax_code_merges_with_personal_id_but_ten_digit_does_not():
    assert pt.merged_type("MST", "0123 4567 8901") == pt.PERSONAL_ID
    assert pt.merged_type("MST", "8012345678") == "MST"
    assert pt.merged_type("CMND", "123456789") == pt.PERSONAL_ID


def test_partial_cover_is_partial_not_full():
    rec = _record([_span(TEXT, "09123", "SDT")])
    row = pt.analyze_config([rec], repetitions=200)["phan_ra_truc_tiep"]["SDT"]
    assert row["lo_mot_phan"] == 1 and row["lo_hoan_toan"] == 0


def test_run_directory_reader_and_report_have_no_values(tmp_path):
    folder = tmp_path / "predictions" / "epoch1" / "test" / "goc"
    folder.mkdir(parents=True)
    recs = [_record([_span(TEXT, "012345678901", "CCCD")], f"d{i}", f"h{i % 2}") for i in range(3)]
    (folder / "viguard.json").write_text(json.dumps({"configuration": "viguard", "complete": True, "records": recs}),
                                         encoding="utf-8")
    (folder / "regex.json").write_text(json.dumps({"configuration": "regex", "complete": False, "records": []}),
                                       encoding="utf-8")
    pt.main(["--run", str(tmp_path), "--bootstrap", "200"])
    out = tmp_path / "hau_kiem_khong_xet_loai_test_goc"
    report = (out / "bao_cao.md").read_text(encoding="utf-8")
    saved = json.loads((out / "ket_qua.json").read_text(encoding="utf-8"))
    assert list(saved["results"]) == ["viguard"]                       # tệp chưa hoàn tất bị bỏ
    for secret in ("012345678901", "8012345678", "0912345678", "Nguyễn"):
        assert secret not in report and secret not in json.dumps(saved, ensure_ascii=False)
    ci = saved["results"]["viguard"]["truc_tiep_khong_xet_loai"]["lo_hoan_toan_ktc_ho_mau"]
    assert ci[0] <= saved["results"]["viguard"]["truc_tiep_khong_xet_loai"]["lo_hoan_toan"] <= ci[1]
