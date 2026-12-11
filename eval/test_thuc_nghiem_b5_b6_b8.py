"""Test Bảng 5, 6, 8 (eval/thuc_nghiem_b5_b6_b8.py): chỉ dữ liệu giả, mô hình giả, không Drive thật."""
from __future__ import annotations

import ast
import base64
import csv
import hashlib
import importlib.util
import io
import json
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

pytest.importorskip("lxml")

import thuc_nghiem as tn
import thuc_nghiem_b2_b7 as tb
import thuc_nghiem_b5_b6_b8 as t5
from benchmark_stats import counts
from test_benchmark_drive import FakeDrive
from test_thuc_nghiem import FakeMoHinh, locked  # noqa: F401  (locked: fixture dùng lại từ test Bảng 1)
from test_thuc_nghiem_b2_b7 import ReadDrive, _chay_b1, _settings_b, cay_drive, fake_fetch, ghi_nguon

ROOT = Path(__file__).resolve().parents[1]
RUN_ID = tn.RUN_ID_CHUNG


def _generator():
    spec = importlib.util.spec_from_file_location("tao_nb_tn_b5_b6_b8", ROOT / "scripts/tao_notebook_thuc_nghiem.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# ------------------------------------------------------------------------- bộ tay: 3 tài liệu, 13 đáp án, 8 mã

T1 = "HoTen AAAAAAAA | SDT 0911111111 | Mail x@y.vn | ToChuc BBBBBB | DiaChi CCCCCCC | Ma PROJ77 | nhieu ZZZZ | ngay 01011990"
T2 = "Nguoi KKKKKKKK | CCCD 001234567890 | MST 0100109106 | The 4111111111111111 | lienhe LLLL"
T3 = "Lien he MMMMMM va NNNNNN va OOOOOO end"
DOCS = [("doc-alpha-001", "nguon-bravo-xyz", "ho-charlie-777", T1), ("doc-alpha-002", "nguon-bravo-xyz", "ho-delta-888", T2),
        ("doc-beta-003", "nguon-echo-abc", "ho-foxtrot-999", T3)]
BI_MAT = ["doc-alpha", "doc-beta", "nguon-bravo", "nguon-echo", "ho-charlie", "ho-delta", "ho-foxtrot", "AAAAAAAA", "0911111111",
          "x@y.vn", "BBBBBB", "CCCCCCC", "PROJ77", "KKKKKKKK", "001234567890", "0100109106", "4111111111111111", "MMMMMM", "NNNNNN",
          "OOOOOO", "HoTen", "ToChuc", "DiaChi", "lienhe", "Nguoi"]
GOLD = [[("AAAAAAAA", "HO_TEN"), ("0911111111", "SDT"), ("x@y.vn", "EMAIL"), ("BBBBBB", "TO_CHUC"), ("CCCCCCC", "DIA_CHI"),
         ("PROJ77", "MA_DU_AN")],
        [("KKKKKKKK", "HO_TEN"), ("001234567890", "CCCD"), ("0100109106", "MST"), ("4111111111111111", "SO_THE")],
        [("MMMMMM", "HO_TEN"), ("NNNNNN", "HO_TEN"), ("OOOOOO", "HO_TEN")]]
# (mảnh chữ, loại, lệch đầu, lệch cuối)[, nguồn]
PRED = {
    "R": [[("0911111111", "SDT"), ("x@y.vn", "EMAIL"), ("01011990", "MST")],
          [("001234567890", "CCCD"), ("0100109106", "MST"), ("4111111111111111", "SO_THE")], []],
    "A": [[("AAAAAAAA", "HO_TEN"), ("0911111111", "SDT", 0, -3), ("x@y.vn", "SDT"), ("BBBBBB", "TO_CHUC", 0, 2),
           ("01011990", "NGAY_SINH")],
          [("KKKKKKKK", "HO_TEN"), ("001234567890", "DINH_DANH"), ("4111111111111111", "SO_THE")],
          [("MMMMMM", "HO_TEN", 2, 3), ("NNNNNN", "TO_CHUC")]],
    "B": [[("AAAAAAAA", "HO_TEN"), ("BBBBBB", "TO_CHUC"), ("CCCCCCC", "HO_TEN"), ("ZZZZ", "HO_TEN")],
          [("KKKKKKKK", "HO_TEN", 0, -4)], [("MMMMMM", "HO_TEN")]],
    "C": [[("AAAAAAAA", "HO_TEN"), ("0911111111", "SDT"), ("BBBBBB", "TO_CHUC")],
          [("001234567890", "CMND"), ("0100109106", "MST"), ("4111111111111111", "SO_THE")],
          [("MMMMMM", "HO_TEN"), ("NNNNNN", "HO_TEN")]],
    "D": [[("AAAAAAAA", "DIA_CHI"), ("0911111111", "SDT"), ("x@y.vn", "EMAIL"), ("BBBBBB", "TO_CHUC"), ("CCCCCCC", "DIA_CHI"),
           ("ZZZZ", "HO_TEN")],
          [("KKKKKKKK", "HO_TEN"), ("001234567890", "CCCD"), ("0100109106", "MST"), ("4111111111111111", "SO_THE")],
          [("MMMMMM", "HO_TEN", 2, 3), ("NNNNNN", "TO_CHUC")]],
    "E": [[("0911111111", "SDT"), ("x@y.vn", "EMAIL"), ("AAAAAAAA", "HO_TEN"), ("BBBBBB", "TO_CHUC"), ("CCCCCCC", "HO_TEN"),
           ("ZZZZ", "HO_TEN"), ("01011990", "MST")],
          [("001234567890", "CCCD"), ("0100109106", "MST"), ("4111111111111111", "SO_THE"), ("KKKKKKKK", "HO_TEN", 0, -4)],
          [("MMMMMM", "HO_TEN")]],
    "G": [[("AAAAAAAA", "HO_TEN"), ("BBBBBB", "TO_CHUC"), ("CCCCCCC", "HO_TEN"), ("ZZZZ", "HO_TEN"), ("01011990", "NGAY_SINH")],
          [("KKKKKKKK", "HO_TEN"), ("001234567890", "DINH_DANH"), ("4111111111111111", "SO_THE")], [("MMMMMM", "HO_TEN")]],
    "Hp": [[("AAAAAAAA", "HO_TEN", 0, 0, "openmed"), ("0911111111", "SDT", 0, 0, "regex"), ("x@y.vn", "EMAIL", 0, 0, "regex"),
            ("BBBBBB", "TO_CHUC", 0, 2, "gliner"), ("CCCCCCC", "DIA_CHI", 0, 0, "regex"), ("ZZZZ", "HO_TEN", 0, 0, "gliner")],
           [("KKKKKKKK", "HO_TEN", 0, -4, "gliner"), ("001234567890", "CCCD", 0, 0, "regex"), ("0100109106", "MST", 0, 0, "regex")],
           [("MMMMMM", "HO_TEN", 2, 3, "gliner"), ("NNNNNN", "TO_CHUC", 0, 0, "gliner")]]}
SUSPECTS = {
    "D": [[], [], [("OOOOOO", "HO_TEN")]],
    "Hp": [[("BBBBBB", "TO_CHUC"), ("PROJ77", "MA_DU_AN")], [("KKKKKKKK", "HO_TEN", 4, 0)], [("MMMMMM", "HO_TEN")]]}
NGUON_MAC_DINH = {"R": "regex", "A": "openmed", "B": "gliner", "C": "presidio", "D": "regex", "E": "regex", "G": "openmed"}


def _span(text, piece, a=0, b=0):
    i = text.index(piece)
    return i + a, i + len(piece) + b


def _pred(text, item, ma):
    piece, loai, *rest = item
    a, b = (rest + [0, 0])[:2]
    src = rest[2] if len(rest) > 2 else NGUON_MAC_DINH[ma]
    s, e = _span(text, piece, a, b)
    return {"start": s, "end": e, "type": loai, "score": 0.9, "source": src, "flags": []}


def _suspect(text, item):
    piece, loai, *rest = item
    a, b = (rest + [0, 0])[:2]
    s, e = _span(text, piece, a, b)
    return {"start": s, "end": e, "type": loai, "score": 0.6, "reason": "sot", "covered": 0.0, "source": "openmed",
            "source_labels": []}


def bo_tay(ma_list=tb.MA_MAC_DINH):
    out = {}
    for ma in ma_list:
        recs = []
        for k, (rid, folder, family, text) in enumerate(DOCS):
            gold = [{"start": _span(text, p)[0], "end": _span(text, p)[1], "type": t} for p, t in GOLD[k]]
            pred = [_pred(text, it, ma) for it in PRED[ma][k]]
            rec = {"id": rid, "folder": folder, "family": family, "text": text, "gold": gold, "pred": pred, "pred_tho": pred}
            if ma in SUSPECTS:
                rec["suspects"] = [_suspect(text, it) for it in SUSPECTS[ma][k]]
                rec["pred_b"] = tn.chap_nhan(pred, rec["suspects"])
                rec["pred_c"] = tn.chap_nhan(pred, tn.cham_dap_an(text, gold, rec["suspects"]))
            if ma == "C":
                rec["pred_mac_dinh"] = pred
            recs.append(rec)
        out[ma] = recs
    return out


def phan_tich_tay(ma_list=tb.MA_MAC_DINH):
    bo = bo_tay(ma_list)
    an = t5.an_danh(bo[ma_list[0]])
    return {m: t5.phan_tich_ma(bo[m], m, an) for m in ma_list}, bo, an


def _bang(kq, ma):
    """{entity_id: (trạng thái, chi tiết, che)}"""
    return {d["entity_id"]: (d["trang_thai"], d["chi_tiet"], d["che"]) for d in kq[ma]["dap_an"]}


# ------------------------------------------------------------------------- trạng thái từng thực thể

def test_anonymous_codes_follow_sorted_order():
    an = t5.an_danh(bo_tay(("R",))["R"])
    assert an["doc_key"] == {"doc-alpha-001": "T01", "doc-alpha-002": "T02", "doc-beta-003": "T03"}
    assert an["nguon"] == {"nguon-bravo-xyz": "N1", "nguon-echo-abc": "N2"}
    assert an["ho"] == {"ho-charlie-777": "F01", "ho-delta-888": "F02", "ho-foxtrot-999": "F03"}
    ids = [d["entity_id"] for d in phan_tich_tay(("R",))[0]["R"]["dap_an"]]
    assert ids == ["T01-e001", "T01-e002", "T01-e003", "T01-e004", "T01-e005", "T01-e006", "T02-e001", "T02-e002", "T02-e003",
                   "T02-e004", "T03-e001", "T03-e002", "T03-e003"]


def test_every_state_for_openmed_matches_the_hand_computation():
    kq, _, _ = phan_tich_tay()
    assert _bang(kq, "A") == {
        "T01-e001": ("OK", "", "KIN"), "T01-e002": ("PART", "thieu|cung_loai", "MOT_PHAN"), "T01-e003": ("LABEL", "SDT", "KIN"),
        "T01-e004": ("PART", "rong|cung_loai", "KIN"), "T01-e005": ("MISS", "", "LO"), "T01-e006": ("N/S", "nen=MISS", "LO"),
        "T02-e001": ("OK", "", "KIN"),
        # CCCD: A không hỗ trợ; dự đoán DINH_DANH (ngoài 14 mã) không thành dự đoán chặt nhưng vẫn che
        "T02-e002": ("N/S", "nen=MISS", "KIN"), "T02-e003": ("N/S", "nen=MISS", "LO"), "T02-e004": ("OK", "", "KIN"),
        "T03-e001": ("PART", "lech|cung_loai", "MOT_PHAN"), "T03-e002": ("LABEL", "TO_CHUC", "KIN"), "T03-e003": ("MISS", "", "LO")}
    a = kq["A"]
    trace = {d["entity_id"]: d["du_doan"] for d in a["dap_an"]}
    assert trace["T01-e001"]["id"] is None and trace["T01-e001"]["nguon"] == "openmed"           # OK: dự đoán ghép, không phải chưa ghép
    assert trace["T01-e002"]["id"] == "T01-A-p001" and trace["T01-e003"]["id"] == "T01-A-p002"
    assert trace["T01-e004"]["id"] == "T01-A-p003" and trace["T01-e005"] is None and trace["T01-e006"] is None
    assert trace["T02-e002"] is None                                                               # chỉ có dự đoán ngoài bộ nhãn
    assert (trace["T01-e002"]["start"], trace["T01-e002"]["end"]) == (T1.index("0911111111"), T1.index("0911111111") + 7)


def test_states_for_gliner_presidio_and_rules():
    kq, _, _ = phan_tich_tay()
    cnt = lambda ma: {t: sum(1 for d in kq[ma]["dap_an"] if d["trang_thai"] == t) for t in t5.TRANG_THAI}  # noqa: E731
    assert cnt("B") == {"OK": 3, "PART": 1, "LABEL": 1, "MISS": 2, "N/S": 6}
    assert cnt("C") == {"OK": 7, "PART": 0, "LABEL": 1, "MISS": 4, "N/S": 1}
    assert cnt("R") == {"OK": 5, "PART": 0, "LABEL": 0, "MISS": 7, "N/S": 1}
    assert _bang(kq, "B")["T02-e001"] == ("PART", "thieu|cung_loai", "MOT_PHAN")
    assert _bang(kq, "B")["T01-e005"] == ("LABEL", "HO_TEN", "KIN")
    assert _bang(kq, "C")["T02-e002"] == ("LABEL", "CMND", "KIN")
    assert _bang(kq, "B")["T01-e002"] == ("N/S", "nen=MISS", "LO")                                  # B không hỗ trợ SĐT
    assert _bang(kq, "Hp")["T01-e004"] == ("PART", "rong|cung_loai", "KIN")
    assert _bang(kq, "Hp")["T02-e001"] == ("PART", "thieu|cung_loai", "MOT_PHAN")
    assert _bang(kq, "Hp")["T03-e002"] == ("LABEL", "TO_CHUC", "KIN")
    for ma in tb.MA_MAC_DINH:                                                                       # mã dự án: không nguồn nào hỗ trợ
        assert _bang(kq, ma)["T01-e006"][0] == "N/S"


def test_unsupported_but_correct_stays_ok_and_is_counted_as_contradiction():
    text = "SDT 0911111111 va PROJ77 end"
    gold = [{"start": 4, "end": 14, "type": "SDT"}, {"start": 18, "end": 24, "type": "MA_DU_AN"}]
    pred = [{"start": 4, "end": 14, "type": "SDT", "score": .9, "source": "regex", "flags": []},
            {"start": 18, "end": 24, "type": "MA_DU_AN", "score": .9, "source": "regex", "flags": []}]
    rec = {"id": "a", "folder": "f", "family": "g", "text": text, "gold": gold, "pred": pred, "pred_tho": pred}
    an = t5.an_danh([rec])
    kq = t5.phan_tich_ma([rec], "R", an)
    assert [d["trang_thai"] for d in kq["dap_an"]] == ["OK", "OK"]       # R khai MA_DU_AN là không hỗ trợ, nhưng đúng thì vẫn OK
    assert kq["ho_tro_mau_thuan"] == 1


def test_matching_is_one_to_one_and_the_extra_duplicate_is_a_false_positive():
    text = "Ho AAAAAAAA end"
    g = {"start": 3, "end": 11, "type": "HO_TEN"}
    p = lambda score: {"start": 3, "end": 11, "type": "HO_TEN", "score": score, "source": "x", "flags": []}  # noqa: E731
    rec = {"id": "a", "folder": "f", "family": "g", "text": text, "gold": [g], "pred": [p(0.4), p(0.8)], "pred_tho": [p(0.4), p(0.8)]}
    kq = t5.phan_tich_ma([rec], "B", t5.an_danh([rec]))
    assert [d["trang_thai"] for d in kq["dap_an"]] == ["OK"] and kq["dap_an"][0]["du_doan"]["diem"] == 0.8   # ghép dự đoán điểm cao
    assert [(f["quan_he_loai"], f["score"]) for f in kq["fp"]] == [("PART", 0.4)]
    assert t5.kiem_khop("B", kq, [rec])["so_fp_chat"] == 1                                                    # counts() cũng ra FP = 1


def test_fp_rows_cover_all_three_relations_and_outside_labels():
    kq, _, _ = phan_tich_tay()
    fp = {f["id"]: (f["quan_he"], f["type"]) for f in kq["A"]["fp"]}
    assert fp == {"T01-A-p001": ("PART T01-e002", "SDT"), "T01-A-p002": ("LABEL T01-e003", "SDT"),
                  "T01-A-p003": ("PART T01-e004", "TO_CHUC"), "T01-A-p004": ("NGOAI_BO_NHAN", "NGAY_SINH"),
                  "T02-A-p001": ("NGOAI_BO_NHAN", "DINH_DANH"), "T03-A-p001": ("PART T03-e001", "HO_TEN"),
                  "T03-A-p002": ("LABEL T03-e002", "TO_CHUC")}
    assert {f["quan_he"] for f in kq["B"]["fp"]} == {"LABEL T01-e005", "FP_THUAN", "PART T02-e001"}       # FP_THUAN: ZZZZ chồng không đáp án nào
    thuan = next(f for f in kq["B"]["fp"] if f["quan_he"] == "FP_THUAN")
    assert thuan["quan_he_loai"] == "FP_THUAN" and thuan["type"] == "HO_TEN"
    stats = t5.thong_ke_ma(kq["A"])
    assert stats["fp"]["tong_chat"] == 5 and stats["fp"]["theo_quan_he"] == {"LABEL": 2, "PART": 3, "FP_THUAN": 0, "NGOAI_BO_NHAN": 2}
    assert stats["fp"]["ngoai_bo_nhan"]["theo_loai"] == {"DINH_DANH": 1, "NGAY_SINH": 1}


def test_cover_is_computed_from_every_prediction_not_only_the_fourteen_labels():
    kq, bo, _ = phan_tich_tay()
    for ma in tb.MA_MAC_DINH:
        che = [d["che"] for d in kq[ma]["dap_an"]]
        c = t5.aggregate([counts(r) for r in bo[ma]])
        assert (che.count("KIN"), che.count("MOT_PHAN"), che.count("LO")) == (c[4], c[5], c[6]), ma
    assert [d["che"] for d in kq["Hp"]["dap_an"]].count("LO") == 3


def test_verification_matches_counts_and_catches_a_wrong_number():
    kq, bo, _ = phan_tich_tay()
    for ma in tb.MA_MAC_DINH:
        assert t5.kiem_khop(ma, kq[ma], bo[ma])["ket_luan"] == "KHỚP"
    assert t5.kiem_khop("Hp", kq["Hp"], bo["Hp"])["phan_tich"]["tp"] == 6
    sai = json.loads(json.dumps({k: v for k, v in kq["A"].items()}))
    next(d for d in sai["dap_an"] if d["trang_thai"] == "OK")["trang_thai"] = "MISS"                         # OK thành MISS
    with pytest.raises(tb.KiemTraLoi, match=r"tp = 2"):
        t5.kiem_khop("A", sai, bo["A"])
    sai = json.loads(json.dumps(kq["A"]))
    next(d for d in sai["dap_an"] if d["che"] == "LO")["che"] = "KIN"                                         # che bị đổi
    with pytest.raises(tb.KiemTraLoi, match="lo_hoan_toan"):
        t5.kiem_khop("A", sai, bo["A"])
    sai = json.loads(json.dumps(kq["A"]))
    sai["fp"] = sai["fp"][:-1]                                                                                  # mất một dòng FP
    with pytest.raises(tb.KiemTraLoi, match="Phép kiểm khớp"):
        t5.kiem_khop("A", sai, bo["A"])


def test_a_gold_type_outside_the_fourteen_codes_stops_the_run():
    rec = bo_tay(("R",))["R"][0]
    rec["gold"][0]["type"] = "NGAY_SINH"
    with pytest.raises(tb.KiemTraLoi, match="ngoài 14 mã"):
        t5.phan_tich_ma([rec], "R", t5.an_danh([rec]))


# ------------------------------------------------------------------------- chuyển đổi trước/sau

def _chuyen(truoc, sau):
    kq, _, _ = phan_tich_tay()
    return t5.chuyen_doi(kq[truoc], kq[sau], t5.fp_gop(kq, tb.MA_MAC_DINH))


def test_transition_a_to_d_has_add_correct_remove_keep_and_fp_changes():
    ct = _chuyen("A", "D")
    hd = {d["entity_id"]: d["hanh_dong"] for d in ct["dap_an"]}
    assert [k for k, v in hd.items() if v == "ADD"] == ["T01-e005", "T02-e002", "T02-e003"]
    assert [k for k, v in hd.items() if v == "CORRECT"] == ["T01-e002", "T01-e003", "T01-e004"]
    assert [k for k, v in hd.items() if v == "REMOVE"] == ["T01-e001"]
    assert sum(1 for v in hd.values() if v == "KEEP") == 6
    t = ct["tom_tat"]
    assert (t["tp_truoc"], t["tp_sau"], t["tp_tang"], t["tp_mat"]) == (3, 8, 6, 1) and t["tp_sau"] - t["tp_truoc"] == 6 - 1
    assert (t["fp_truoc"], t["fp_sau"]) == (5, 4) and t["fp"] == {"FP_GIAM": 3, "FP_TANG": 2, "FP_GIU": 2}
    assert t["fp_sau"] - t["fp_truoc"] == t["fp_tang"] - t["fp_giam"]
    assert t["ma_tran_che"]["LO"] == {"KIN": 2, "MOT_PHAN": 0, "LO": 2} and t["ma_tran_che"]["MOT_PHAN"] == {"KIN": 1, "MOT_PHAN": 1, "LO": 0}
    assert (t["lo_truoc"], t["lo_sau"]) == (4, 2) and t["trang_thai_sau_cua_remove"] == {"LABEL": 1}
    row = next(d for d in ct["dap_an"] if d["entity_id"] == "T01-e005")
    assert (row["trang_thai_truoc"], row["trang_thai_sau"], row["che_truoc"], row["che_sau"], row["doi_che"]) == \
        ("MISS", "OK", "LO", "KIN", True)
    assert "rule_id" in t and "nguon" in t["rule_id"]
    fp = {(f["hanh_dong"], f["loai"]) for f in ct["fp"]}
    assert fp == {("FP_GIAM", "SDT"), ("FP_GIAM", "TO_CHUC"), ("FP_TANG", "DIA_CHI"), ("FP_TANG", "HO_TEN"), ("FP_GIU", "HO_TEN"),
                  ("FP_GIU", "TO_CHUC")}


def test_transition_b_to_e_only_adds():
    t = _chuyen("B", "E")["tom_tat"]
    assert t["dap_an"] == {"ADD": 5, "CORRECT": 0, "REMOVE": 0, "KEEP": 8} and (t["tp_truoc"], t["tp_sau"]) == (3, 8)
    assert t["fp"] == {"FP_GIAM": 0, "FP_TANG": 1, "FP_GIU": 3}
    assert t["theo_nguon"]["ADD"] == {"regex": 5}


def test_transition_g_to_hp_and_its_source_column():
    ct = _chuyen("G", "Hp")
    t = ct["tom_tat"]
    assert t["dap_an"] == {"ADD": 4, "CORRECT": 1, "REMOVE": 4, "KEEP": 4}
    assert (t["tp_truoc"], t["tp_sau"], t["fp_truoc"], t["fp_sau"]) == (5, 6, 2, 5)
    assert t["fp"] == {"FP_GIAM": 1, "FP_TANG": 4, "FP_GIU": 1}
    assert t["trang_thai_sau_cua_remove"] == {"MISS": 1, "PART": 3}
    assert t["theo_nguon"]["ADD"] == {"regex": 4} and t["theo_nguon"]["CORRECT"] == {"regex": 1}
    assert t["theo_nguon"]["REMOVE"] == {"openmed": 4}                                   # nguồn của dự đoán TRƯỚC (G)
    kq, _, _ = phan_tich_tay()
    (_, rows_tt), (_, rows_che) = t5.ma_tran_b6(kq, t5.fp_gop(kq, tb.MA_MAC_DINH), ct)
    by = {r[1]: r for r in rows_tt if r[0] == "DAP_AN"}
    assert by["T01-e002"][-1] == "ADD · regex" and by["T01-e005"][-1] == "CORRECT · regex" and by["T01-e001"][-1] == "KEEP"
    assert by["T01-e004"][-1] == "REMOVE · openmed"


def test_inconsistent_transition_is_rejected():
    kq, _, _ = phan_tich_tay()
    kq["D"]["dap_an"][0]["entity_id"] = "T99-e001"
    with pytest.raises(tb.KiemTraLoi, match="danh sách đáp án khác"):
        t5.chuyen_doi(kq["A"], kq["D"], {})
    truoc, sau = phan_tich_tay()[0]["A"], phan_tich_tay()[0]["D"]
    ct = t5.chuyen_doi(truoc, sau, t5.fp_gop({"A": truoc, "D": sau}, ["A", "D"]))
    sau["dap_an"][1]["trang_thai"] = "MISS"                                           # TP sau đổi nhưng hành động giữ nguyên
    with pytest.raises(tb.KiemTraLoi, match="TP sau - TP trước"):
        t5.tom_tat_chuyen(truoc, sau, ct["dap_an"], ct["fp"])


# ------------------------------------------------------------------------- Bảng 8

def test_ab_partition_sums_to_support_and_counts_g():
    kq, _, _ = phan_tich_tay()
    ab, rows = t5.phan_hoach_ab(kq)
    n = ab["nhom"]
    assert (n["chi_openmed_dung"]["so"], n["chi_gliner_dung"]["so"], n["ca_hai_dung"]["so"], n["ca_hai_bo_sot"]["so"]) == (2, 2, 1, 8)
    assert sum(v["so"] for v in n.values()) == ab["tong_bang_support"] == 13
    assert (n["chi_openmed_dung"]["g_con_ok"], n["chi_gliner_dung"]["g_con_ok"], n["ca_hai_dung"]["g_con_ok"],
            n["ca_hai_bo_sot"]["g_con_ok"]) == (2, 2, 1, 0)
    assert n["ca_hai_dung"]["vi_du"] == ["T01-e001"] and n["chi_gliner_dung"]["theo_loai"] == {"TO_CHUC": 1, "HO_TEN": 1}
    che = ab["che_kin_A_x_B"]
    assert (che["ca_hai_kin"]["so"], che["chi_A_kin"]["so"], che["chi_B_kin"]["so"], che["ca_hai_khong_kin"]["so"]) == (2, 5, 2, 4)
    assert all(len(v["vi_du"]) <= 5 for v in list(n.values()) + list(che.values())) and len(rows) == 13


def test_g_to_hp_groups():
    g = t5.nhom_g_hp(_chuyen("G", "Hp"))
    assert (g["luat_khoi_phuc_FN"]["so"], g["luat_khoi_phuc_FN"]["ADD"], g["luat_khoi_phuc_FN"]["CORRECT"]) == (5, 4, 1)
    assert g["luat_loai_FP"]["so"] == 1 and g["luat_loai_FP"]["theo_loai"] == {"HO_TEN": 1}
    assert g["luat_lam_mat_TP"]["so"] == 4 and g["luat_lam_mat_TP"]["trang_thai_sau"] == {"MISS": 1, "PART": 3}
    assert g["luat_them_FP"]["so"] == 4 and set(g["luat_loai_FP"]["vi_du"]) <= {f"T01-n{i:03d}" for i in range(1, 20)}


def test_hp_misses_cover_the_five_causes_with_evidence_only():
    kq, bo, _ = phan_tich_tay()
    ket, rows = t5.hp_sot(kq, bo["Hp"])
    assert ket["so_dap_an_hp_khong_ok"] == 7 and ket["so_ok"] == 6
    assert ket["theo_nguyen_nhan"] == {"khong_ho_tro": 1, "sai_loai": 1, "sai_bien_thieu": 1, "sai_bien_rong": 1, "sai_bien_lech": 1,
                                       "bo_sot_co_nguon_bat": 1, "bo_sot_moi_nguon": 1}
    by = {r[0]: dict(zip(t5.COT_B8_SOT, r)) for r in rows}
    assert by["T01-e004"]["nguyen_nhan"] == "sai_bien_rong" and by["T01-e004"]["trong_can_duyet"] == "trung_khop"
    assert by["T01-e004"]["ma_khac_dung"] == "B|C|D|E|G"
    assert by["T01-e006"]["nguyen_nhan"] == "khong_ho_tro" and by["T01-e006"]["trong_can_duyet"] == "trung_khop"   # cùng loại, cùng khoảng
    assert by["T02-e001"]["nguyen_nhan"] == "sai_bien_thieu" and by["T02-e001"]["trong_can_duyet"] == "cham"
    assert by["T02-e001"]["ma_khac_dung"] == "A|D|G"
    assert by["T02-e004"]["nguyen_nhan"] == "bo_sot_co_nguon_bat" and by["T02-e004"]["ma_khac_dung"] == "R|A|C|D|E|G"
    assert by["T03-e001"]["nguyen_nhan"] == "sai_bien_lech" and by["T03-e001"]["trong_can_duyet"] == "trung_khop"
    assert by["T03-e002"]["nguyen_nhan"] == "sai_loai" and by["T03-e002"]["trong_can_duyet"] == "khong"
    assert by["T03-e003"]["nguyen_nhan"] == "bo_sot_moi_nguon" and by["T03-e003"]["ma_khac_dung"] == ""
    assert ket["theo_trong_can_duyet"] == {"trung_khop": 3, "cham": 1, "khong": 3}
    assert ket["theo_che"] == {"KIN": 2, "MOT_PHAN": 2, "LO": 3} and ket["kiem_lo_hoan_toan"]["khop"] is True      # LO = lộ hoàn toàn của Hp
    assert "chưa xác định" in ket["nguyen_nhan_khac"] and set(ket["dinh_nghia_nguyen_nhan"]) == set(ket["theo_nguyen_nhan"])
    assert sum(ket["nguyen_nhan_x_loai"]["sai_bien_thieu"].values()) == 1
    bad = {**kq["Hp"], "dap_an": [dict(d) for d in kq["Hp"]["dap_an"]]}
    next(d for d in bad["dap_an"] if d["che"] == "LO" and d["trang_thai"] != "OK")["che"] = "KIN"
    with pytest.raises(tb.KiemTraLoi, match="lộ hoàn toàn"):
        t5.hp_sot({**kq, "Hp": bad}, bo["Hp"])


# ------------------------------------------------------------------------- đầu-cuối trên nguồn tay

def _settings(tmp_path, nguon_dir, bang):
    return {"work": str(tmp_path / f"work{bang}"), "run_dir": str(tmp_path / f"run{bang}"), "nguon_dir": str(nguon_dir),
            "bang": bang, "ma_list": ["x"], "run_id": RUN_ID, "nguon_run_id": RUN_ID, "bootstrap": 200, "seed": 7,
            "payload_sha256": "b" * 64, "engine_lock_tong": None}


@pytest.fixture
def nguon_tay(tmp_path):
    return ghi_nguon(tmp_path / "nguon", bo_tay())


def _doc(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.reader(f))


def _tat_ca_csv_deu_cot(run):
    for path in Path(run).rglob("*.csv"):
        rows = _doc(path)
        assert rows and all(len(r) == len(rows[0]) for r in rows), path.name


def _noi_dung_cong_khai(run):
    out = []
    for path in Path(run).rglob("*"):
        if path.is_file() and "PRIVATE" not in path.name:
            out.append((path.name, path.read_bytes().decode("utf-8-sig", errors="ignore")))
    return out


def _khong_lo_chu(run):
    for ten, noi_dung in _noi_dung_cong_khai(run):
        for s in BI_MAT:
            assert s not in noi_dung, (ten, s)


def test_table_5_end_to_end(tmp_path, nguon_tay, capsys):
    s = _settings(tmp_path, nguon_tay, 5)
    settings_path = tmp_path / "s5.json"
    settings_path.write_text(json.dumps(s), encoding="utf-8")
    assert t5.main(["tinh", "--settings", str(settings_path)]) == 0
    out = Path(s["run_dir"])
    for ma in ("A", "B", "C"):
        folder = tn.thu_muc_ket_qua(out, 5, ma)
        assert sorted(p.name for p in folder.iterdir()) == sorted(tn.ten_tep(5, ma, h) for h in ("_ket-qua.csv", "_ket-qua.json", "_manifest.json"))
    assert not (out / "thuc_nghiem" / "B5-F").exists()
    kq_a = json.loads((tn.thu_muc_ket_qua(out, 5, "A") / "B5-A_ket-qua.json").read_text(encoding="utf-8"))
    assert kq_a["dem_theo_trang_thai"] == {"OK": 3, "PART": 3, "LABEL": 2, "MISS": 2, "N/S": 3}
    assert kq_a["theo_che"] == {"KIN": 7, "MOT_PHAN": 2, "LO": 4} and kq_a["fp"]["tong_chat"] == 5
    assert kq_a["doi_chung_am"].startswith("không có nhãn đối chứng âm") and kq_a["phep_kiem"]["ket_luan"] == "KHỚP"
    assert kq_a["theo_loai"]["HO_TEN"] == {"support": 5, "OK": 2, "PART": 1, "LABEL": 1, "MISS": 1, "N/S": 0}
    assert "N/S" in kq_a["dinh_nghia_trang_thai"] and kq_a["ho_tro"]["CCCD"]["ho_tro"] == "khong"
    rows = _doc(tn.thu_muc_ket_qua(out, 5, "A") / "B5-A_ket-qua.csv")
    assert rows[0] == t5.COT_B5 and len(rows) == 1 + 13 + 7                       # 13 đáp án + 7 dự đoán chưa ghép (5 FP chặt + 2 ngoài bộ nhãn)
    by = {r[1]: dict(zip(t5.COT_B5, r)) for r in rows[1:]}
    assert by["T01-e002"]["trang_thai"] == "PART" and by["T01-e002"]["du_doan_id"] == "T01-A-p001"
    assert by["T01-A-p004"]["trang_thai"] == "NGOAI_BO_NHAN" and by["T01-A-p004"]["quan_he"] == "NGOAI_BO_NHAN"
    assert by["T01-A-p001"]["trang_thai"] == "FP" and by["T01-A-p001"]["quan_he"] == "PART T01-e002"
    manifest = json.loads((tn.thu_muc_ket_qua(out, 5, "A") / "B5-A_manifest.json").read_text(encoding="utf-8"))
    assert manifest["kiem_tra_nguon"]["ket_luan"] == "QUA" and manifest["kiem_tra_khop"]["ket_luan"] == "KHỚP"
    assert manifest["nguon"]["A"]["du_doan_private_zip_sha256"] and manifest["thiet_bi"]["dung_mo_hinh"] is False
    folder = tn.thu_muc_tong_hop(out, 5)
    mt = _doc(folder / f"B5_ma-tran_{RUN_ID}.csv")
    assert mt[0] == ["dong", "entity_id", "doc_key", "nguon_an", "ho_an", "loai", "start", "end", "A", "B", "C", "che_A", "che_B", "che_C"]
    gold_rows = [r for r in mt[1:] if r[0] == "DAP_AN"]
    fp_rows = [r for r in mt[1:] if r[0] == "FP"]
    assert len(gold_rows) == 13 and gold_rows[1][8:11] == ["PART", "N/S", "OK"] and gold_rows[1][11:] == ["MOT_PHAN", "LO", "KIN"]
    assert len(fp_rows) == len({(r[2], r[6], r[7], r[5]) for r in fp_rows}) == 9 and all(r[1].split("-")[1].startswith("n") for r in fp_rows)
    assert all(set(r[8:11]) <= {"FP", "—"} and set(r[8:11]) != {"—"} for r in fp_rows)
    tt = json.loads((folder / f"B5_tom-tat_{RUN_ID}.json").read_text(encoding="utf-8"))
    hang = {h["loai"]: h for h in tt["hang"]}
    assert [h["loai"] for h in tt["hang"]] == list(tb.NHAN_14) + ["TONG"]
    assert hang["BHXH"]["A"]["OK"] == "N/A" and hang["BHXH"]["B"]["N/S"] == "N/A" and hang["MA_DU_AN"]["A"]["N/S"] == 1            # support 0: N/A, không phải 0
    assert hang["SDT"]["A"]["PART"] == 1 and hang["SDT"]["A"]["FP_LABEL"] == 1 and hang["SDT"]["A"]["FP_PART"] == 1
    assert hang["TONG"]["A"]["OK"] == 3 and hang["TONG"]["A"][t5.NGOAI] == 2 and hang["TONG"]["support"] == 13
    assert hang["TONG"]["C"]["LABEL"] == 1 and hang["TONG"]["B"]["FP_THUAN"] == 1
    tcsv = _doc(folder / f"B5_tom-tat_{RUN_ID}.csv")
    assert tcsv[0] == tt["cot"] and len(tcsv) == 16
    _tat_ca_csv_deu_cot(out)
    _khong_lo_chu(out)
    # tệp bằng chứng PRIVATE: có ánh xạ và chữ, không vào zip
    chung = folder / f"B5_bang-chung_{RUN_ID}_PRIVATE.csv"
    noi = chung.read_text(encoding="utf-8-sig")
    assert "doc-alpha-001" in noi and "AAAAAAAA" in noi and "ho-charlie-777" in noi and "T01-A-p001" in noi
    with zipfile.ZipFile(folder / f"B5_ket-qua_{RUN_ID}.zip") as z:
        names = z.namelist()
    bang_dir = "Bảng 5 - Ma trận từng thực thể"
    assert not any("PRIVATE" in n for n in names) and len(names) == 3 + 3 * 3
    for name in (f"B5_ma-tran_{RUN_ID}.csv", f"B5_tom-tat_{RUN_ID}.csv", f"B5_tom-tat_{RUN_ID}.json"):
        assert f"{bang_dir}/{name}" in names
    for ma in ("A", "B", "C"):
        for h in ("_ket-qua.json", "_ket-qua.csv", "_manifest.json"):
            assert f"{bang_dir}/{tn.duong_dan(5, ma)[1]}/ket-qua/{tn.ten_tep(5, ma, h)}" in names
    first = (tn.thu_muc_ket_qua(out, 5, "A") / "B5-A_ket-qua.json").read_text(encoding="utf-8")
    t5.tinh(s)
    again = (tn.thu_muc_ket_qua(out, 5, "A") / "B5-A_ket-qua.json").read_text(encoding="utf-8")
    assert json.loads(first)["dem_theo_trang_thai"] == json.loads(again)["dem_theo_trang_thai"]       # chạy lại cho cùng số
    assert "PHÉP KIỂM KHỚP QUA" in capsys.readouterr().out


def test_table_6_end_to_end(tmp_path, nguon_tay):
    s = _settings(tmp_path, nguon_tay, 6)
    tong, zip_path = t5.tinh(s)
    out = Path(s["run_dir"])
    folder = tn.thu_muc_tong_hop(out, 6)
    for ten in ("A-D", "B-E", "G-Hp"):
        d = tn.thu_muc_ket_qua(out, 6, ten)
        assert sorted(p.name for p in d.iterdir()) == sorted(tn.ten_tep(6, ten, h) for h in ("_ket-qua.csv", "_ket-qua.json", "_manifest.json"))
    for ten in ("C-F", "Hp-I"):
        assert not tn.thu_muc_ket_qua(out, 6, ten).exists()                                          # chờ chốt: không thư mục
    ket = json.loads((tn.thu_muc_ket_qua(out, 6, "G-Hp") / "B6-G-Hp_ket-qua.json").read_text(encoding="utf-8"))
    assert ket["dap_an"] == {"ADD": 4, "CORRECT": 1, "REMOVE": 4, "KEEP": 4} and ket["kiem"]["tp"].endswith("đúng")
    assert "rule_id" in ket and "chưa truy vết" in ket["rule_id"]
    rows = _doc(tn.thu_muc_ket_qua(out, 6, "A-D") / "B6-A-D_ket-qua.csv")
    assert rows[0] == t5.COT_B6_CHUYEN and len(rows) == 1 + 13 + 7                                    # 13 đáp án + 7 dòng FP (3 giảm, 2 tăng, 2 giữ)
    by = {r[2]: dict(zip(t5.COT_B6_CHUYEN, r)) for r in rows[1:] if r[0] == "DAP_AN"}
    assert by["T01-e001"]["hanh_dong"] == "REMOVE" and by["T01-e001"]["doi_che"] == "không"
    assert by["T01-e005"]["hanh_dong"] == "ADD" and by["T01-e005"]["doi_che"] == "LO→KIN" and by["T01-e005"]["sau_nguon"] == "regex"
    assert {r[1] for r in rows[1:] if r[0] == "FP"} == {"FP_GIAM", "FP_TANG", "FP_GIU"}
    mt = _doc(folder / f"B6_ma-tran_{RUN_ID}.csv")
    assert mt[0] == ["dong", "entity_id", "doc_key", "nguon_an", "ho_an", "loai", "start", "end",
                     "R", "A", "B", "C", "D", "E", "F", "G", "H′", "I", "G→Hp"]
    g = [dict(zip(mt[0], r)) for r in mt[1:] if r[0] == "DAP_AN"]
    assert len(g) == 13 and all(r["F"] == "N/A" and r["I"] == "N/A" for r in g)
    assert g[0]["R"] == "MISS" and g[0]["H′"] == "OK" and g[0]["G→Hp"] == "KEEP" and g[1]["G→Hp"] == "ADD · regex"
    fp = [dict(zip(mt[0], r)) for r in mt[1:] if r[0] == "FP"]
    assert fp and all(r["F"] == "N/A" and r["I"] == "N/A" and r["G→Hp"] == "" for r in fp)
    assert all(r["entity_id"].split("-")[1].startswith("n") for r in fp)
    ch = _doc(folder / f"B6_ma-tran-che_{RUN_ID}.csv")
    assert ch[0][:8] == mt[0][:8] and [r[:8] for r in ch[1:]] == [r[:8] for r in mt[1:] if r[0] == "DAP_AN"]
    assert ch[0][8:] == ["che_R", "che_A", "che_B", "che_C", "che_D", "che_E", "che_F", "che_G", "che_H′", "che_I", "G→Hp (che)"]
    assert ch[1][8:] == ["LO", "KIN", "KIN", "KIN", "KIN", "KIN", "N/A", "KIN", "KIN", "N/A", "không đổi"]
    tom = _doc(folder / f"B6_tom-tat_{RUN_ID}.csv")
    assert tom[0] == t5.COT_B6_TOM_TAT and [r[0] for r in tom[1:]] == ["B6-A-D", "B6-B-E", "B6-C-F", "B6-G-Hp", "B6-Hp-I"]
    assert set(tom[3][1:]) == {"N/A"} and set(tom[5][1:]) == {"N/A"} and tom[4][5:9] == ["4", "1", "4", "4"]
    tj = json.loads((folder / f"B6_tom-tat_{RUN_ID}.json").read_text(encoding="utf-8"))
    assert [d["trang_thai"] for d in tj["dong"]] == ["đã đo", "đã đo", "N/A", "đã đo", "N/A"]
    _tat_ca_csv_deu_cot(out)
    _khong_lo_chu(out)
    with zipfile.ZipFile(zip_path) as z:
        names = z.namelist()
    bang_dir = "Bảng 6 - Trước và sau luật"
    assert not any("PRIVATE" in n for n in names) and len(names) == 4 + 3 * 3
    assert not any("C-F" in n or "Hp-I" in n for n in names)
    for ten in ("A-D", "B-E", "G-Hp"):
        assert f"{bang_dir}/{tn.duong_dan(6, ten)[1]}/ket-qua/{tn.ten_tep(6, ten, '_ket-qua.csv')}" in names
    assert (folder / f"B6_bang-chung_{RUN_ID}_PRIVATE.csv").is_file()


def test_table_8_end_to_end(tmp_path, nguon_tay):
    s = _settings(tmp_path, nguon_tay, 8)
    tong, zip_path = t5.tinh(s)
    out = Path(s["run_dir"])
    folder = tn.thu_muc_tong_hop(out, 8)
    for ten in ("AB", "G-Hp", "Hp-sot"):
        d = tn.thu_muc_ket_qua(out, 8, ten)
        assert sorted(p.name for p in d.iterdir()) == sorted(tn.ten_tep(8, ten, h) for h in ("_ket-qua.csv", "_ket-qua.json", "_manifest.json"))
    assert not tn.thu_muc_ket_qua(out, 8, "Hp-I").exists()
    ab = json.loads((tn.thu_muc_ket_qua(out, 8, "AB") / "B8-AB_ket-qua.json").read_text(encoding="utf-8"))
    assert ab["tong_bang_support"] == 13 and ab["nhom"]["ca_hai_dung"]["so"] == 1
    rows = _doc(tn.thu_muc_ket_qua(out, 8, "AB") / "B8-AB_ket-qua.csv")
    assert rows[0] == t5.COT_B8_AB and len(rows) == 14 and sum(1 for r in rows[1:] if r[11] == "có") == 5
    sot = _doc(tn.thu_muc_ket_qua(out, 8, "Hp-sot") / "B8-Hp-sot_ket-qua.csv")
    assert sot[0] == t5.COT_B8_SOT and len(sot) == 8 and sum(1 for r in sot[1:] if r[9] == "LO") == 3
    ghp = _doc(tn.thu_muc_ket_qua(out, 8, "G-Hp") / "B8-G-Hp_ket-qua.csv")
    assert ghp[0] == t5.COT_B8_GHP and sorted({r[0] for r in ghp[1:]}) == ["luat_khoi_phuc_FN", "luat_lam_mat_TP", "luat_loai_FP",
                                                                             "luat_them_FP"]
    assert len(ghp) == 1 + 5 + 4 + 1 + 4                                                           # ADD+CORRECT, REMOVE, FP_GIAM, FP_TANG
    tt = _doc(folder / f"B8_tom-tat_{RUN_ID}.csv")
    assert tt[0] == t5.COT_B8_TOM_TAT and [r[0] for r in tt[1:]] == [
        "Chỉ OpenMed đúng", "Chỉ GLiNER đúng", "Cả hai đúng", "Cả hai bỏ sót", "G → H′: luật khôi phục FN", "G → H′: luật loại FP",
        "G → H′: luật làm mất TP / thêm FP", "H′ → I: TP mới / TP mất / FP thay đổi", "H′ vẫn bỏ sót"]
    assert [r[1] for r in tt[1:]] == ["2", "2", "1", "8", "5", "1", "4", "N/A", "7"] and tt[7][2] == "4"
    tj = json.loads((folder / f"B8_tom-tat_{RUN_ID}.json").read_text(encoding="utf-8"))
    assert "chưa xác định" in tj["nguyen_nhan_khac"]
    _tat_ca_csv_deu_cot(out)
    _khong_lo_chu(out)
    with zipfile.ZipFile(zip_path) as z:
        names = z.namelist()
    assert not any("PRIVATE" in n for n in names) and len(names) == 2 + 3 * 3 and not any("Hp-I" in n for n in names)


def test_stops_before_computing_when_a_source_record_was_changed(tmp_path, nguon_tay):
    bo = bo_tay()
    with zipfile.ZipFile(Path(nguon_tay) / "B1-G_du-doan_PRIVATE.zip", "w") as z:
        sua = json.loads(json.dumps(bo["G"]))
        sua[0]["pred_tho"][0]["end"] -= 1
        z.writestr("B1-G_du-doan.json", json.dumps(sua, ensure_ascii=False))
    s = _settings(tmp_path, nguon_tay, 6)
    p = tmp_path / "s.json"
    p.write_text(json.dumps(s), encoding="utf-8")
    assert t5.main(["tinh", "--settings", str(p)]) == 1
    assert not list(Path(s["run_dir"]).rglob("B6*"))                                               # chưa ghi gì
    with pytest.raises(tb.KiemTraLoi, match="du_doan_sha256"):
        t5.tinh(s)


def test_each_table_loads_only_the_codes_it_needs(tmp_path):
    nguon = ghi_nguon(tmp_path / "chi-abc", bo_tay(("A", "B", "C")))
    t5.tinh(_settings(tmp_path, nguon, 5))                                                          # B5 chỉ cần A, B, C
    with pytest.raises(FileNotFoundError, match="Thiếu B1-R_"):
        t5.tinh(_settings(tmp_path, nguon, 6))
    assert t5.ma_can(5) == ["A", "B", "C"] and t5.ma_can(8) == list(tb.MA_MAC_DINH)
    with pytest.raises(KeyError):
        t5.ma_can(2)


# ------------------------------------------------------------------------- Drive (giả)

def test_drive_upload_puts_private_evidence_only_in_the_table_folder_and_is_repeatable(tmp_path, nguon_tay):
    for bang in (5, 6, 8):
        s = _settings(tmp_path, nguon_tay, bang)
        t5.tinh(s)
        service = FakeDrive()
        r = t5.luu_drive(service, "chosen", bang, RUN_ID, s["run_dir"], media_factory=str)
        bang_dir = tn.thu_muc_bang_ten(bang)
        assert set(r["ma"]) == set(t5.MA_KET_QUA[bang]) and r["bo_qua"] == []
        ma0 = t5.MA_KET_QUA[bang][0]
        assert r["ma"][ma0]["path"] == f"ViGuard-thuc-nghiem/{bang_dir}/{tn.duong_dan(bang, ma0)[1]}/{RUN_ID}"
        assert [f["name"] for f in r["ma"][ma0]["files"]] == [tn.ten_tep(bang, ma0, h) for h in ("_ket-qua.json", "_ket-qua.csv", "_manifest.json")]
        assert r["tong_hop"]["path"] == f"ViGuard-thuc-nghiem/{bang_dir}/{RUN_ID}"
        assert [f["name"] for f in r["tong_hop"]["files"]] == t5.tep_tong_hop(bang, RUN_ID) + [
            tb.ten_zip(bang, RUN_ID), t5.ten_bang_chung(bang, RUN_ID)]
        privados = [row for row in service.rows.values() if "PRIVATE" in row.get("name", "")]
        assert [row["name"] for row in privados] == [t5.ten_bang_chung(bang, RUN_ID)]
        n = len(service.rows)
        t5.luu_drive(service, "chosen", bang, RUN_ID, s["run_dir"], media_factory=str)
        assert len(service.rows) == n
        with pytest.raises(PermissionError):
            t5.luu_drive(FakeDrive(writable=False), "chosen", bang, RUN_ID, s["run_dir"], media_factory=str)
    with pytest.raises(FileNotFoundError, match="tổng hợp"):
        t5.luu_drive(FakeDrive(), "chosen", 5, "phien_khac", str(tmp_path / "run5"), media_factory=str)


# ------------------------------------------------------------------------- đầu-cuối trên đường Bảng 1 (Word giả, mô hình giả)

@pytest.fixture
def b1_xong(locked):
    settings, run = locked
    return settings, run, _chay_b1(settings, run)


def test_all_three_tables_reproduce_table_1_numbers_on_the_word_pipeline(b1_xong, tmp_path):
    settings, run, nguon_dir = b1_xong
    b1 = {ma: json.loads((tn.thu_muc_ket_qua(run, 1, ma) / f"B1-{ma}_ket-qua.json").read_text(encoding="utf-8")) for ma in tn.MA_BANG1}
    out = {}
    for bang in (5, 6, 8):
        s = _settings_b(tmp_path, nguon_dir, bang)
        tong, zip_path = t5.tinh(s)
        out[bang] = Path(s["run_dir"])
        _tat_ca_csv_deu_cot(out[bang])
        assert not list(out[bang].rglob("*PRIVATE*")) or all(p.name.endswith(f"{RUN_ID}_PRIVATE.csv") for p in out[bang].rglob("*PRIVATE*"))
        with zipfile.ZipFile(zip_path) as z:
            assert not any("PRIVATE" in n for n in z.namelist())
    for ma in ("A", "B", "C"):
        kq = json.loads((tn.thu_muc_ket_qua(out[5], 5, ma) / f"B5-{ma}_ket-qua.json").read_text(encoding="utf-8"))
        assert kq["phep_kiem"]["phan_tich"]["tp"] == b1[ma]["tp"] and kq["fp"]["tong_chat"] == b1[ma]["fp"]
        assert kq["n_dap_an"] == b1[ma]["n_thuc_the_dap_an"] and kq["fp"]["ngoai_bo_nhan"]["tong"] == b1[ma]["bo_ngoai_bo_nhan"]["tong"]
    for ten, (truoc, sau) in t5.CHUYEN_B6.items():
        t = json.loads((tn.thu_muc_ket_qua(out[6], 6, ten) / f"B6-{ten}_ket-qua.json").read_text(encoding="utf-8"))
        assert (t["tp_truoc"], t["fp_truoc"], t["tp_sau"], t["fp_sau"]) == (b1[truoc]["tp"], b1[truoc]["fp"], b1[sau]["tp"], b1[sau]["fp"])
        assert t["tp_sau"] - t["tp_truoc"] == t["tp_tang"] - t["tp_mat"] and t["fp_sau"] - t["fp_truoc"] == t["fp_tang"] - t["fp_giam"]
    sot = json.loads((tn.thu_muc_ket_qua(out[8], 8, "Hp-sot") / "B8-Hp-sot_ket-qua.json").read_text(encoding="utf-8"))
    assert sot["so_ok"] == b1["Hp"]["tp"] and sot["so_dap_an"] == b1["Hp"]["n_thuc_the_dap_an"]
    assert sot["so_dap_an_hp_khong_ok"] == b1["Hp"]["fn"]
    ab = json.loads((tn.thu_muc_ket_qua(out[8], 8, "AB") / "B8-AB_ket-qua.json").read_text(encoding="utf-8"))
    assert ab["tong_bang_support"] == b1["A"]["n_thuc_the_dap_an"]
    assert (ab["nhom"]["chi_openmed_dung"]["so"] + ab["nhom"]["ca_hai_dung"]["so"]) == b1["A"]["tp"]
    assert (ab["nhom"]["chi_gliner_dung"]["so"] + ab["nhom"]["ca_hai_dung"]["so"]) == b1["B"]["tp"]
    for bang in (5, 6, 8):                                                  # không lộ chữ tài liệu giả ở tệp công khai
        docs = json.loads((run / "inputs.json").read_text(encoding="utf-8"))
        for ten, noi in _noi_dung_cong_khai(out[bang]):
            assert not any(d["text"][:25] in noi for d in docs), ten
            assert not any(d["id"] in noi for d in docs), ten


def test_download_from_drive_for_all_eight_codes_passes_verification(b1_xong, tmp_path):
    settings, run, _ = b1_xong
    service = ReadDrive(cay_drive(run))
    dich = tmp_path / "tai"
    tb.tai_nguon_tu_drive(service, "root", t5.ma_can(6), RUN_ID, dich, fetch=fake_fetch)
    s = _settings_b(tmp_path, dich, 6)
    t5.tinh(s)
    assert (tn.thu_muc_ket_qua(s["run_dir"], 6, "G-Hp") / "B6-G-Hp_ket-qua.json").is_file()


# ------------------------------------------------------------------------- notebook

@pytest.fixture
def dest(tmp_path):
    root = tmp_path / "ViGuard-thuc-nghiem"
    for bang in (2, 5, 6, 7, 8):
        (root / tn.thu_muc_bang_ten(bang)).mkdir(parents=True)
    return root


def _cells(path):
    nb = json.loads(path.read_text(encoding="utf-8"))
    return nb, [c for c in nb["cells"] if c["cell_type"] == "code"]


@pytest.mark.parametrize("bang", [5, 6, 8])
def test_generator_writes_a_notebook_without_models(dest, bang):
    gen = _generator()
    assert gen.main(["--bang", str(bang), "--tat-ca", "--dich", str(dest)]) == 0
    path = dest / tn.thu_muc_bang_ten(bang) / f"B{bang}.ipynb"
    nb, code = _cells(path)
    ids = [c["id"] for c in nb["cells"]]
    assert len(ids) == len(set(ids)) and nb["cells"][0]["cell_type"] == "markdown"
    for cell in code:
        ast.parse("".join(cell["source"]))
        assert cell["outputs"] == [] and cell["execution_count"] is None
    order = ["tn-config", "tn-source", "tn-env", "tn-drive", "tn-kiem", "tn-tinh", "tn-save"]
    positions = [ids.index(i) for i in order]
    assert positions == sorted(positions)
    text = "\n".join("".join(c["source"]) for c in code)
    assert f"BANG = {bang}" in text and f"MA_CAN = {json.dumps(t5.ma_can(bang))}" in text
    assert 'NGUON_RUN_ID = "thuc_nghiem_2"' in text and "10nAwUDnwoSxJvzAi2xsaewhoAc0QvkIE" in text
    assert "NGUON_LOCAL_DIR" in text and "tb5.kiem(" in text and "tb5.tinh(" in text and "tb5.luu_drive(" in text
    assert "tb5.ma_can(BANG)" in text
    ma_nguon = "\n".join("".join(c["source"]) for c in code if c["id"] != "tn-source").lower()
    for cam in ('step("models")', "nvidia-smi", "pip install", "venv", "presidio", "torch", "tai_mo_hinh", "gliner", "cuda", "subprocess"):
        assert cam not in ma_nguon, cam
    intro = "".join(nb["cells"][0]["source"])
    assert "không chạy mô hình" in intro and "thuc_nghiem_2" in intro and "PRIVATE" in intro and "doc_key" in intro
    assert "F, I: chờ trưởng nhóm chốt" in intro and not any(line.startswith("    ") for line in intro.splitlines())
    assert all(t5.DINH_NGHIA_TRANG_THAI[k][:25] in intro for k in ("OK", "N/S", "LABEL", "PART", "MISS"))
    source = next("".join(c["source"]) for c in code if c["id"] == "tn-source")
    sha = source.split('PAYLOAD_SHA256 = "')[1].split('"')[0]
    raw = base64.b64decode(source.split('PAYLOAD_B64 = "')[1].split('"')[0])
    assert hashlib.sha256(raw).hexdigest() == sha
    archive = zipfile.ZipFile(io.BytesIO(raw))
    for needed in ("eval/thuc_nghiem_b5_b6_b8.py", "eval/thuc_nghiem_b2_b7.py", "eval/thuc_nghiem.py", "eval/kiem_dinh_b.py",
                   "eval/benchmark_drive.py", "eval/benchmark_stats.py", "eval/metrics.py", "eval/benchmark_session.py"):
        assert needed in archive.namelist()
    mine = (ROOT / "eval/thuc_nghiem_b5_b6_b8.py").read_bytes().replace(b"\r\n", b"\n")
    assert json.loads(archive.read("embedded_manifest.json"))["files_sha256"]["eval/thuc_nghiem_b5_b6_b8.py"] == hashlib.sha256(mine).hexdigest()


def test_embedded_payload_of_tables_1_2_7_is_unchanged_by_adding_tables_5_6_8():
    gen = _generator()
    for_b1 = set(zipfile.ZipFile(io.BytesIO(gen.source_payload())).namelist())
    for_b2 = set(zipfile.ZipFile(io.BytesIO(gen.source_payload(extra=("thuc_nghiem_b2_b7.py",)))).namelist())
    for_b5 = set(zipfile.ZipFile(io.BytesIO(gen.source_payload(extra=("thuc_nghiem_b2_b7.py", "thuc_nghiem_b5_b6_b8.py")))).namelist())
    assert "eval/thuc_nghiem_b5_b6_b8.py" not in for_b1 | for_b2
    assert for_b5 - for_b2 == {"eval/thuc_nghiem_b5_b6_b8.py"}


def test_generator_does_not_overwrite_a_notebook_with_outputs_and_still_refuses_other_tables(dest, tmp_path):
    gen = _generator()
    gen.main(["--bang", "6", "--tat-ca", "--dich", str(dest)])
    path = dest / tn.thu_muc_bang_ten(6) / "B6.ipynb"
    nb = json.loads(path.read_text(encoding="utf-8"))
    next(c for c in nb["cells"] if c["cell_type"] == "code")["outputs"] = [{"output_type": "stream", "name": "stdout", "text": ["x"]}]
    path.write_text(json.dumps(nb), encoding="utf-8")
    with pytest.raises(SystemExit, match="ghi-de"):
        gen.main(["--bang", "6", "--tat-ca", "--dich", str(dest)])
    with pytest.raises(SystemExit, match="Bảng 1 đến 8"):
        gen.main(["--bang", "9", "--tat-ca", "--dich", str(dest)])
    with pytest.raises(SystemExit, match="không tồn tại"):
        gen.main(["--bang", "8", "--tat-ca", "--dich", str(tmp_path / "go-sai")])
    with pytest.raises(SystemExit, match="Từ chối"):
        gen.main(["--bang", "5", "--ma", "A", "--dich", str(dest)])
    assert not (tmp_path / "go-sai").exists()
    b2 = dest / tn.thu_muc_bang_ten(2) / "B2.ipynb"                                             # B2, B7 vẫn sinh như cũ
    assert gen.main(["--bang", "2", "--tat-ca", "--dich", str(dest)]) == 0 and b2.is_file()


def test_the_embedded_source_runs_with_the_standard_library_only():
    chan = ("import sys\nfor name in ('numpy','torch','gliner','presidio_analyzer','spacy','lxml','google_re2','re2','transformers',"
            "'pymupdf'):\n    sys.modules[name] = None\nsys.path.insert(0, %r)\nimport thuc_nghiem_b5_b6_b8 as t5\n"
            "assert t5.ma_can(6)[-1] == 'Hp'\nprint('OK')\n" % str(ROOT / "eval"))
    result = subprocess.run([sys.executable, "-I", "-X", "utf8", "-c", chan], capture_output=True, text=True, encoding="utf-8")
    assert result.returncode == 0 and "OK" in result.stdout, result.stderr[-500:]
