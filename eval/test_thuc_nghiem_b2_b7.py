"""Test Bảng 2 và Bảng 7 (eval/thuc_nghiem_b2_b7.py): chỉ dữ liệu giả, mô hình giả, không Drive thật."""
from __future__ import annotations

import ast
import csv
import hashlib
import importlib.util
import io
import json
import re
import zipfile
from pathlib import Path

import pytest

pytest.importorskip("lxml")

import thuc_nghiem as tn
import thuc_nghiem_b2_b7 as tb
from test_benchmark_drive import FakeDrive
from test_thuc_nghiem import FakeMoHinh, locked  # noqa: F401  (locked: fixture dùng lại từ test Bảng 1)
from viguard_engine import detect

ROOT = Path(__file__).resolve().parents[1]
BOOT, SEED = 200, 7


def _generator():
    spec = importlib.util.spec_from_file_location("tao_nb_tn_b2_b7", ROOT / "scripts/tao_notebook_thuc_nghiem.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# ------------------------------------------------------------------------- ví dụ tính tay

def _g(a, b, t):
    return {"start": a, "end": b, "type": t}


def _p(a, b, t, score=0.9):
    return {"start": a, "end": b, "type": t, "score": score, "source": "x", "flags": []}


def vi_du():
    """Ba tài liệu giả; số liệu tính tay ở các test bên dưới."""
    d1 = {"id": "a-1", "folder": "a", "family": "f1", "text": "AAAA BBBB CCCC DDDD EEEE FFFF",
          "gold": [_g(0, 4, "HO_TEN"), _g(5, 9, "SDT"), _g(10, 19, "TO_CHUC"), _g(25, 29, "EMAIL")],
          "pred": [_p(0, 4, "DIA_CHI"),          # sai loại nhưng che kín AAAA
                   _p(5, 7, "SDT"),               # che 2/4 ký tự của BBBB: lộ một phần
                   _p(10, 14, "TO_CHUC"),         # che CCCC, không che DDDD: lộ một phần
                   _p(20, 22, "NGAY_SINH")]}      # ngoài bộ nhãn; 2 ký tự ngoài đáp án bị che (che thừa)
    d2 = {"id": "a-2", "folder": "a", "family": "f2", "text": "XXXX YYYY", "gold": [_g(0, 4, "HO_TEN")],
          "pred": [_p(0, 4, "HO_TEN")]}
    d3 = {"id": "b-1", "folder": "b", "family": "f3", "text": "ZZZZ", "gold": [_g(0, 4, "SDT")], "pred": [_p(0, 2, "SDT")]}
    return [{**d, "pred_tho": d["pred"]} for d in (d1, d2, d3)]


def test_table_2_matches_hand_computation():
    row = tb.tinh_dong_b2(vi_du(), "B2-X", "thử", BOOT, SEED)
    assert row["n_dap_an"] == 6
    assert (row["che_kin"]["so"], row["lo_mot_phan"]["so"], row["lo_hoan_toan"]["so"]) == (2, 3, 1)
    assert row["che_kin"]["ti_le"] == pytest.approx(2 / 6) and row["lo_mot_phan"]["ti_le"] == pytest.approx(3 / 6)
    assert row["lo_hoan_toan"]["ti_le"] == pytest.approx(1 / 6)
    assert (row["che_thua"]["ky_tu_che_thua"], row["che_thua"]["ky_tu_ngoai_dap_an"]) == (2, 8)   # 2/8 = 0,25
    assert row["che_thua"]["ti_le"] == pytest.approx(0.25)
    lo = row["tai_lieu_con_lo"]
    assert lo["n_tai_lieu"] == 3 and lo["lo_hoan_toan"] == {"so": 1, "ti_le": pytest.approx(1 / 3)}
    assert lo["lo_mot_phan_hoac_hoan_toan"] == {"so": 2, "ti_le": pytest.approx(2 / 3)}   # d1 và d3; d2 che kín
    # dự đoán ngoài bộ nhãn vẫn tính vào che thừa và được báo số lượng
    assert row["du_doan_ngoai_bo_nhan"] == {"tong": 1, "theo_loai": {"NGAY_SINH": 1}, "tong_du_doan": 6}
    for key in ("che_kin", "lo_hoan_toan", "che_thua"):
        ci = row[key]["ktc95"]
        assert ci["so_luot_hop_le"] > 0 and ci["thap"] <= ci["cao"]


def test_wrong_type_prediction_still_counts_as_masking():
    rec = [{"id": "x", "folder": "a", "family": "f", "text": "AAAA", "gold": [_g(0, 4, "HO_TEN")], "pred": [_p(0, 4, "STK")]},
           {"id": "y", "folder": "b", "family": "g", "text": "BBBB", "gold": [_g(0, 4, "HO_TEN")], "pred": []}]
    row = tb.tinh_dong_b2(rec, "B2-X", "thử", BOOT, SEED)
    assert (row["che_kin"]["so"], row["lo_hoan_toan"]["so"]) == (1, 1)
    assert row["che_thua"]["ti_le"] is None or row["che_thua"]["ky_tu_ngoai_dap_an"] == 0
    # cùng dữ liệu nhưng tính theo loại (như M11) thì tài liệu x thành lộ hoàn toàn
    assert row["nhom_dinh_danh"]["gian_tiep"]["theo_loai_nhu_M11"]["lo_hoan_toan"] == 2


def test_identifier_groups_not_typed_vs_m11_typed():
    groups = tb.tinh_dong_b2(vi_du(), "B2-X", "thử", BOOT, SEED)["nhom_dinh_danh"]
    truc, gian = groups["truc_tiep"], groups["gian_tiep"]
    assert truc["loai"] == list(tb.kd.IDENTIFIER_GROUPS["truc_tiep"]) and gian["loai"] == list(tb.kd.IDENTIFIER_GROUPS["gian_tiep"])
    assert (truc["dap_an"], truc["lo_hoan_toan"]) == (3, 1)          # SDT b, SDT z (một phần), EMAIL (lộ)
    assert truc["ti_le_lo_hoan_toan"] == pytest.approx(1 / 3)
    assert (gian["dap_an"], gian["lo_hoan_toan"], gian["che_kin"], gian["lo_mot_phan"]) == (3, 0, 2, 1)
    # M11 chỉ tính dự đoán cùng loại: HO_TEN của d1 bị DIA_CHI che nên thành lộ hoàn toàn
    assert gian["theo_loai_nhu_M11"]["lo_hoan_toan"] == 1 and truc["theo_loai_nhu_M11"]["lo_hoan_toan"] == 1
    assert truc["wilson95_thap"] is not None and truc["wilson95_thap"] <= 1 / 3 <= truc["wilson95_cao"]


def test_table_7_per_type_matches_hand_computation():
    recs = vi_du()
    d = {loai: tb.tinh_loai(recs, loai, "B7-X", "thử", "R", BOOT, SEED) for loai in tb.NHAN_14}
    ho = d["HO_TEN"]
    assert (ho["support"], ho["tp"], ho["fp"], ho["fn"]) == (2, 1, 0, 1)
    assert ho["precision"] == pytest.approx(1.0) and ho["recall"] == pytest.approx(0.5)
    assert ho["f1"] == pytest.approx(2 / 3) and ho["f2"] == pytest.approx(5 / 9)
    # che theo loại so với MỌI dự đoán: HO_TEN của d1 được che bởi dự đoán DIA_CHI
    assert (ho["che_moi_loai"]["che_kin"], ho["che_moi_loai"]["lo_hoan_toan"]) == (2, 0)
    sdt = d["SDT"]
    assert (sdt["support"], sdt["tp"], sdt["fp"], sdt["fn"]) == (2, 0, 2, 2) and sdt["recall"] == 0.0
    assert sdt["che_moi_loai"]["lo_mot_phan"] == 2
    em = d["EMAIL"]
    assert (em["support"], em["tp"], em["fp"], em["fn"]) == (1, 0, 0, 1)
    assert em["precision"] == 0.0 and em["che_moi_loai"]["lo_hoan_toan"] == 1
    # support 0 -> Recall không xác định, không phải 0 hay 1
    dc = d["DIA_CHI"]
    assert dc["support"] == 0 and dc["recall"] is None and dc["fp"] == 1 and dc["recall_ktc95"]["thap"] is None
    assert dc["recall_ktc95"]["so_luot_hop_le"] == 0
    assert d["MA_DU_AN"]["support"] == 0 and d["MA_DU_AN"]["recall"] is None
    assert tb.o_ma_tran(dc) == "N/A" and tb.o_ma_tran(d["MA_DU_AN"]) == "N/A"
    assert sum(x["support"] for x in d.values()) == sum(len(r["gold"]) for r in recs) == 6
    assert ho["mau_nho"] and "mẫu nhỏ" in ho["ghi_chu"]                      # support 2 < 10
    assert all(0 <= x["recall_ktc95"]["thap"] <= x["recall_ktc95"]["cao"] <= 1 for x in d.values() if x["support"])


def test_unsupported_cells_are_marked_with_star_but_keep_the_measured_number():
    recs = vi_du()
    sdt_b = tb.tinh_loai(recs, "SDT", "B7-B", "GLiNER", "B", BOOT, SEED)        # B (GLiNER) không hỗ trợ SĐT
    assert sdt_b["ho_tro"] == tb.KHONG and tb.o_ma_tran(sdt_b) == "0.000*"
    sdt_r = tb.tinh_loai(recs, "SDT", "B7-R", "luật", "R", BOOT, SEED)
    assert sdt_r["ho_tro"] == tb.CO and tb.o_ma_tran(sdt_r) == "0.000"
    assert "không hỗ trợ theo cấu hình" in sdt_b["ghi_chu"]
    # loại không hỗ trợ nhưng support 0: N/A, không phải 0,000*
    assert tb.o_ma_tran(tb.tinh_loai(recs, "MA_DU_AN", "B7-R", "luật", "R", BOOT, SEED)) == "N/A"
    unknown = dict(sdt_r, ho_tro=tb.CHUA_XAC_DINH, recall=0.25)
    assert tb.o_ma_tran(unknown) == "0.250†"


# ------------------------------------------------------------------------- HO_TRO khai tĩnh

def test_ho_tro_follows_sources_and_unions():
    from do_presidio import VN_PATTERNS
    from viguard_engine import DEFAULT_LABELS
    from viguard_engine.second_detector import DEFAULT_LABEL_MAP

    assert tb.NHAN_14 == tn.nhan_danh_gia()                                  # bản chép tĩnh khớp comment_sang_nhan.CODES
    codes = set(tb.NHAN_14)
    sup = lambda ma: {loai for loai in tb.NHAN_14 if tb.ho_tro(ma, loai)[0] == tb.CO}  # noqa: E731
    assert sup("A") == set(DEFAULT_LABEL_MAP.values()) & codes == {"HO_TEN", "SDT", "EMAIL", "STK", "SO_THE", "DIA_CHI", "TO_CHUC"}
    assert sup("B") == {lb.code for lb in DEFAULT_LABELS} == {"HO_TEN", "TO_CHUC", "DIA_CHI"}
    c = {code for code, *_ in VN_PATTERNS} | {"EMAIL", "SO_THE"} | {tn.MAP_C[k] for k in ("PERSON", "ORGANIZATION", "LOCATION")}
    assert sup("C") == c & codes and sup("C") == codes - {"BHYT", "MA_DU_AN"}
    assert sup("R") == codes - {"MA_DU_AN"}
    assert sup("D") == sup("R") | sup("A") and sup("E") == sup("R") | sup("B")
    assert sup("G") == sup("A") | sup("B") and sup("Hp") == sup("R") | sup("A") | sup("B")
    for ma in tb.MA_MAC_DINH:                                                 # POLICY = {}: không nguồn nào có mã dự án
        assert tb.ho_tro(ma, "MA_DU_AN")[0] == tb.KHONG
    assert tb.ho_tro("A", "CCCD")[0] == tb.KHONG and "DINH_DANH" in tb.ho_tro("A", "CCCD")[1]
    state, can_cu = tb.ho_tro("Hp", "SDT")
    assert state == tb.CO and can_cu.startswith("R:") and "A:" in can_cu       # căn cứ ghi nguồn nào hỗ trợ
    for ma in tb.MA_MAC_DINH:
        for loai in tb.NHAN_14:
            assert tb.ho_tro(ma, loai)[1]                                      # mọi ô đều có căn cứ
    with pytest.raises(KeyError):
        tb.ho_tro("F", "SDT")
    table = tb.bang_ho_tro()
    assert set(table) == set(tb.MA_MAC_DINH) and all(set(v) == set(tb.NHAN_14) for v in table.values())


def test_rule_support_matches_what_the_rule_engine_can_catch():
    """Bảo vệ khai báo tĩnh của R: mỗi loại R khai là hỗ trợ phải bắt được một câu mẫu giả khi POLICY = {}."""
    mau = {"HO_TEN": "Họ tên: Nguyen Van An", "TO_CHUC": "Công ty TNHH Thương mại Sao Việt ký hợp đồng.",
           "DIA_CHI": "Địa chỉ: 12 Lê Lợi, Quận 1, Thành phố Hồ Chí Minh", "EMAIL": "Email an@example.com",
           "SDT": "SĐT: 0912345678", "CCCD": "CCCD: 001212345678", "CMND": "Số CMND 025123456 do CA TP.HCM cấp",
           "MST": "MST: 0100109106", "STK": "Số tài khoản 0071000123457 Vietcombank", "SO_THE": "Thẻ 4111 1111 1111 1111",
           "HO_CHIEU": "Số hộ chiếu: C4471820", "BHXH": "Số sổ BHXH: 4009812244", "BHYT": "Mã thẻ BHYT: DN4791234567890"}
    assert set(mau) == {loai for loai in tb.NHAN_14 if tb.ho_tro("R", loai)[0] == tb.CO}
    for loai, text in mau.items():
        assert loai in {e.type for e in detect(text, {}, None)}, loai


# ------------------------------------------------------------------------- dựng nguồn giả và kiểm

def _manifest(ma, records, **override):
    m = {"ma": f"B1-{ma}", "run_id": tn.RUN_ID_CHUNG, "khoa_engine": {"trang_thai": "khop", "tong": "t" * 8},
         "payload_sha256": "p" * 64, "nhan_sha256": "n" * 64, "lock": {"sha256": "l" * 64, "epoch": 1},
         "kiem_ke": {"n_tai_lieu": len(records), "n_ho_mau": 3}, "policy": {}, "cau_hinh": {"seed": 7, "bootstrap": 200},
         "du_doan_sha256": tb.tinh_du_doan_hash(records)}
    m.update(override)
    return m


def ghi_nguon(thu_muc, bo, **cap_manifest):
    """bo: {mã: records}. Ghi `B1-<mã>_du-doan_PRIVATE.zip` và `_manifest.json` phẳng vào thu_muc."""
    thu_muc = Path(thu_muc)
    thu_muc.mkdir(parents=True, exist_ok=True)
    for ma, records in bo.items():
        (thu_muc / f"B1-{ma}_manifest.json").write_text(json.dumps(_manifest(ma, records, **cap_manifest.get(ma, {}))), encoding="utf-8")
        with zipfile.ZipFile(thu_muc / f"B1-{ma}_du-doan_PRIVATE.zip", "w") as z:
            z.writestr(f"B1-{ma}_du-doan.json", json.dumps(records, ensure_ascii=False))
    return thu_muc


def bo_vi_du(ma_list=("R", "B")):
    return {ma: [dict(r, pred=[dict(p) for p in r["pred"]], pred_tho=[dict(p) for p in r["pred"]]) for r in vi_du()] for ma in ma_list}


def test_verification_passes_on_consistent_sources(tmp_path):
    ghi_nguon(tmp_path, bo_vi_du())
    nguon, bao_cao = tb.khoi_phuc_nguon(tmp_path, ["R", "B"], tn.RUN_ID_CHUNG)
    assert bao_cao["ket_luan"] == "QUA" and bao_cao["so_tai_lieu"] == 3
    assert all(v["du_doan_sha256"]["khop"] for v in bao_cao["ma"].values())
    g = bao_cao["giua_cac_ma"]
    assert g["tap_id"] and g["bam_van_ban"] and g["bam_dap_an"]
    assert set(g["truong_da_so"]) >= {"payload_sha256", "nhan_sha256", "lock", "khoa_engine.tong"}
    assert len(nguon["R"]["zip_sha256"]) == 64 and nguon["R"]["manifest_sha256"] != nguon["R"]["zip_sha256"]


def test_verification_catches_a_modified_record(tmp_path):
    bo = bo_vi_du()
    ghi_nguon(tmp_path, bo)
    with zipfile.ZipFile(tmp_path / "B1-B_du-doan_PRIVATE.zip", "w") as z:         # sửa dự đoán sau khi manifest đã ghi băm
        sua = json.loads(json.dumps(bo["B"]))
        sua[0]["pred_tho"][0]["end"] = 3
        z.writestr("B1-B_du-doan.json", json.dumps(sua, ensure_ascii=False))
    with pytest.raises(tb.KiemTraLoi, match=r"B: du_doan_sha256 tính lại"):
        tb.khoi_phuc_nguon(tmp_path, ["R", "B"], tn.RUN_ID_CHUNG)


def test_verification_catches_mismatch_between_codes(tmp_path):
    cases = {
        "id": (lambda r: r.__setitem__("id", "khac"), "tập id"),
        "văn bản": (lambda r: r.__setitem__("text", r["text"] + "!"), "băm văn bản"),
        "đáp án": (lambda r: r["gold"].append(_g(0, 1, "MST")), "băm đáp án"),
    }
    for ten, (sua, khop) in cases.items():
        bo = bo_vi_du()
        sua(bo["B"][0])
        ghi_nguon(tmp_path / ten.replace(" ", "_"), bo)          # manifest B ghi băm của bản đã sửa: chỉ lệch giữa các mã
        with pytest.raises(tb.KiemTraLoi, match=khop):
            tb.khoi_phuc_nguon(tmp_path / ten.replace(" ", "_"), ["R", "B"], tn.RUN_ID_CHUNG)


@pytest.mark.parametrize("truong,gia_tri,khop", [
    ("lock", {"sha256": "khac", "epoch": 1}, "manifest.lock khác nhau"),
    ("nhan_sha256", "x" * 64, "manifest.nhan_sha256 khác nhau"),
    ("payload_sha256", "q" * 64, "manifest.payload_sha256 khác nhau"),
    ("run_id", "thuc_nghiem_9", "run_id"),
    ("khoa_engine", {"trang_thai": "khong_khop", "tong": "t" * 8}, "khóa engine"),
])
def test_verification_catches_manifest_mismatch(tmp_path, truong, gia_tri, khop):
    ghi_nguon(tmp_path, bo_vi_du(), B={truong: gia_tri})
    with pytest.raises(tb.KiemTraLoi, match=khop):
        tb.khoi_phuc_nguon(tmp_path, ["R", "B"], tn.RUN_ID_CHUNG)


def test_verification_reports_every_problem_and_notes_fields_absent_from_manifest(tmp_path):
    bo = bo_vi_du()
    ghi_nguon(tmp_path, bo, B={"run_id": "x", "nhan_sha256": "z" * 64})
    m = json.loads((tmp_path / "B1-R_manifest.json").read_text(encoding="utf-8"))
    del m["policy"]
    (tmp_path / "B1-R_manifest.json").write_text(json.dumps(m), encoding="utf-8")
    with pytest.raises(tb.KiemTraLoi) as info:
        tb.khoi_phuc_nguon(tmp_path, ["R", "B"], tn.RUN_ID_CHUNG)
    assert "run_id" in str(info.value) and "nhan_sha256" in str(info.value)       # liệt kê hết, không dừng ở lỗi đầu
    ghi_nguon(tmp_path / "ok", bo)
    m = json.loads((tmp_path / "ok" / "B1-R_manifest.json").read_text(encoding="utf-8"))
    del m["policy"]
    (tmp_path / "ok" / "B1-R_manifest.json").write_text(json.dumps(m), encoding="utf-8")
    _, bao_cao = tb.khoi_phuc_nguon(tmp_path / "ok", ["R", "B"], tn.RUN_ID_CHUNG)
    assert "policy" in bao_cao["giua_cac_ma"]["truong_khong_co_trong_manifest"]
    assert "policy" not in bao_cao["giua_cac_ma"]["truong_da_so"]


def test_missing_or_ambiguous_source_files_are_rejected(tmp_path):
    ghi_nguon(tmp_path, bo_vi_du(("R",)))
    with pytest.raises(FileNotFoundError, match="Thiếu B1-B_"):
        tb.khoi_phuc_nguon(tmp_path, ["R", "B"], tn.RUN_ID_CHUNG)
    ghi_nguon(tmp_path / "x", bo_vi_du(("R",)))
    ghi_nguon(tmp_path / "y", {"R": bo_vi_du(("R",))["R"][:2]})                       # hai bản R khác nhau trong cùng cây
    with pytest.raises(ValueError, match="nhiều bản khác nhau"):
        tb.tim_tep_nguon(tmp_path, ["R"])
    ghi_nguon(tmp_path / "dup" / "p", bo_vi_du(("R",)))
    ghi_nguon(tmp_path / "dup" / "q", bo_vi_du(("R",)))                                # hai bản y hệt từng byte: chấp nhận
    assert tb.tim_tep_nguon(tmp_path / "dup", ["R"])["R"]["_manifest.json"].name == "B1-R_manifest.json"
    with pytest.raises(FileNotFoundError):
        tb.tim_tep_nguon(tmp_path / "khong-co", ["R"])


def test_review_modes_are_recomputed_and_compared_with_the_stored_copy(tmp_path):
    text = "Ông Nguyễn Văn An gọi số 0912345678 tại Hà Nội và ông Lê Bình."
    g = lambda piece, t: _g(text.index(piece), text.index(piece) + len(piece), t)  # noqa: E731
    gold = [g("Nguyễn Văn An", "HO_TEN"), g("0912345678", "SDT"), g("Lê Bình", "HO_TEN")]
    pred = [_p(*(g("0912345678", "SDT")["start"], g("0912345678", "SDT")["end"], "SDT"))]
    sus = [{**g("Lê Bình", "HO_TEN"), "score": 0.6, "source": "openmed", "reason": "sot", "covered": 0.0, "source_labels": []},
           {**g("Hà Nội", "DIA_CHI"), "score": 0.6, "source": "openmed", "reason": "sot", "covered": 0.0, "source_labels": []}]
    rec = {"id": "a-1", "folder": "a", "family": "f", "text": text, "gold": gold, "pred": pred, "pred_tho": pred, "suspects": sus,
           "pred_b": tn.chap_nhan(pred, sus), "pred_c": tn.chap_nhan(pred, tn.cham_dap_an(text, gold, sus))}
    rec2 = {**rec, "id": "b-1", "folder": "b", "family": "g"}
    ghi_nguon(tmp_path, {"D": [rec, rec2]})
    _, bao_cao = tb.khoi_phuc_nguon(tmp_path, ["D"], tn.RUN_ID_CHUNG)
    assert bao_cao["ma"]["D"]["tinh_lai_b_c"] == {"(b)": {"co_ban_luu": True, "so_tai_lieu_co_ban_luu": 2, "so_khop": 2},
                                                   "(c)": {"co_ban_luu": True, "so_tai_lieu_co_ban_luu": 2, "so_khop": 2}}
    dong = dict(tb.dong_phu_tu_nguon("D", [rec, rec2]))
    assert [(p["start"], p["end"]) for p in dong["(c)"][0]["pred"]] == sorted(
        [(g("0912345678", "SDT")["start"], g("0912345678", "SDT")["end"]), (g("Lê Bình", "HO_TEN")["start"], g("Lê Bình", "HO_TEN")["end"])])
    assert len(dong["(b)"][0]["pred"]) == 3 and len(dong["(c)"][0]["pred"]) == 2 and len(rec["pred"]) == 1
    # bản lưu (b) khác bản tính lại: dừng
    sua = {**rec, "pred_b": rec["pred_b"][:1]}
    ghi_nguon(tmp_path / "sai", {"D": [sua, rec2]})
    with pytest.raises(tb.KiemTraLoi, match=r"D \(b\): tính lại khác bản lưu"):
        tb.khoi_phuc_nguon(tmp_path / "sai", ["D"], tn.RUN_ID_CHUNG)
    # thiếu suspects: không tính lại được
    thieu = {k: v for k, v in rec.items() if k != "suspects"}
    ghi_nguon(tmp_path / "thieu", {"D": [thieu, {**thieu, "id": "b-1", "folder": "b"}]})
    with pytest.raises(tb.KiemTraLoi, match="thiếu `suspects`"):
        tb.khoi_phuc_nguon(tmp_path / "thieu", ["D"], tn.RUN_ID_CHUNG)


# ------------------------------------------------------------------------- đầu-cuối trên Word giả (đường Bảng 1)

def _chay_b1(settings, run, monkeypatch=None):
    mh = FakeMoHinh()
    tn.du_doan_nhieu(settings, list(tn.MA_BANG1), mh=mh)
    tn.bang1_nhieu(settings, list(tn.MA_BANG1))
    return run / tn.THU_MUC_PHIEN


def _settings_b(tmp_path, nguon_dir, bang, **override):
    s = {"work": str(tmp_path / f"work{bang}"), "run_dir": str(tmp_path / f"run_b{bang}"), "nguon_dir": str(nguon_dir), "bang": bang,
         "ma_list": list(tn.MA_BANG1) + ["F", "I"], "run_id": tn.RUN_ID_CHUNG, "nguon_run_id": tn.RUN_ID_CHUNG,
         "bootstrap": BOOT, "seed": SEED, "payload_sha256": "b" * 64, "engine_lock_tong": None}
    s.update(override)
    return s


@pytest.fixture
def b1_xong(locked):
    settings, run = locked
    return settings, run, _chay_b1(settings, run)


def _bi_mat(run, nguon_dir):
    docs = json.loads((run / "inputs.json").read_text(encoding="utf-8"))
    return [d["text"][:25] for d in docs] + re.findall(r"09\d{8}", " ".join(d["text"] for d in docs))


def _noi_dung_khong_co(thu_muc, bi_mat):
    for path in Path(thu_muc).rglob("*"):
        if path.is_file() and path.suffix in (".json", ".csv"):
            content = path.read_text(encoding="utf-8-sig")
            assert not any(s in content for s in bi_mat), path.name


def test_table_2_end_to_end_reuses_table_1_predictions(b1_xong, tmp_path):
    settings, run, nguon_dir = b1_xong
    s = _settings_b(tmp_path, nguon_dir, 2)
    path = tmp_path / "s2.json"
    path.write_text(json.dumps(s), encoding="utf-8")
    assert tb.main(["tinh", "--settings", str(path)]) == 0
    out = Path(s["run_dir"])
    n_docs = len(json.loads((run / "inputs.json").read_text(encoding="utf-8")))
    for ma in tn.MA_BANG1:
        folder = tn.thu_muc_ket_qua(out, 2, ma)
        assert sorted(p.name for p in folder.iterdir()) == sorted(tn.ten_tep(2, ma, h) for h in ("_ket-qua.csv", "_ket-qua.json", "_manifest.json"))
        kq = json.loads((folder / f"B2-{ma}_ket-qua.json").read_text(encoding="utf-8"))
        b1 = json.loads((tn.thu_muc_ket_qua(run, 1, ma) / f"B1-{ma}_ket-qua.json").read_text(encoding="utf-8"))
        assert kq["n_tai_lieu"] == n_docs == b1["n_tai_lieu"] and kq["n_thuc_the_dap_an"] == b1["n_thuc_the_dap_an"]
        main = kq["dong_chinh"]
        assert main["che_kin"]["so"] + main["lo_mot_phan"]["so"] + main["lo_hoan_toan"]["so"] == main["n_dap_an"]
        # dự đoán ngoài bộ nhãn được tính vào bảo mật và được báo: khớp số B1 đã bỏ khi chấm Bảng 1
        assert main["du_doan_ngoai_bo_nhan"]["tong"] == b1["bo_ngoai_bo_nhan"]["tong"]
        assert [d["ma"] for d in kq["dong_phu"]] == {"C": ["B2-C_mac_dinh"], "D": ["B2-D (b)", "B2-D (c)"],
                                                        "Hp": ["B2-Hp (b)", "B2-Hp (c)"]}.get(ma, [])
        manifest = json.loads((folder / f"B2-{ma}_manifest.json").read_text(encoding="utf-8"))
        b1m = json.loads((tn.thu_muc_ket_qua(run, 1, ma) / f"B1-{ma}_manifest.json").read_text(encoding="utf-8"))
        assert manifest["kiem_tra"]["ket_luan"] == "QUA" and manifest["nguon"]["du_doan_sha256"] == b1m["du_doan_sha256"]
        assert manifest["nguon"]["lock"] == b1m["lock"] and manifest["nguon"]["payload_sha256"] == b1m["payload_sha256"]
        assert manifest["nguon"]["du_doan_private_zip_sha256"] and "kiem_tra_ban_xuat" in manifest["chua_do"]
        assert manifest["thiet_bi"]["dung_mo_hinh"] is False and manifest["nguon_run_id"] == tn.RUN_ID_CHUNG
        assert "CHƯA ĐO" in manifest["chua_do"]["kiem_tra_ban_xuat"] and manifest["dinh_nghia_chi_so"]["che_kin"]
        with (folder / f"B2-{ma}_ket-qua.csv").open(encoding="utf-8-sig", newline="") as f:
            rows = list(csv.reader(f))
        assert rows[0] == tb.COT_B2 and len(rows) == 1 + 1 + len(kq["dong_phu"]) and all(len(r) == len(tb.COT_B2) for r in rows)
    # tổng hợp: 10 dòng, F/I N/A
    run_id = tn.RUN_ID_CHUNG
    with (tn.thu_muc_tong_hop(out, 2) / f"B2_tong-hop_{run_id}.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    assert rows[0] == tb.COT_B2 + ["Trạng thái"] and [r[0] for r in rows[1:]] == [f"B2-{m}" for m in tn.THU_TU_BANG1]
    by = {r[0]: r for r in rows[1:]}
    assert set(by["B2-F"][2:]) == {"N/A"} and set(by["B2-I"][2:]) == {"N/A"} and by["B2-Hp"][-1] == "đã đo"
    tong = json.loads((tn.thu_muc_tong_hop(out, 2) / f"B2_tong-hop_{run_id}.json").read_text(encoding="utf-8"))
    assert "kiem_tra_ban_xuat" in tong["chua_do"] and [d["ma"] for d in tong["dong"]] == [f"B2-{m}" for m in tn.THU_TU_BANG1]
    # zip: đúng cây, không PRIVATE
    with zipfile.ZipFile(tn.thu_muc_tong_hop(out, 2) / f"B2_ket-qua_{run_id}.zip") as z:
        names = z.namelist()
    bang_dir = "Bảng 2 - Bảo mật"
    assert not any("PRIVATE" in n for n in names) and len(names) == 2 + 3 * len(tn.MA_BANG1)
    assert f"{bang_dir}/B2_tong-hop_{run_id}.csv" in names and f"{bang_dir}/B2_tong-hop_{run_id}.json" in names
    for ma in tn.MA_BANG1:
        for h in ("_ket-qua.json", "_ket-qua.csv", "_manifest.json"):
            assert f"{bang_dir}/{tn.duong_dan(2, ma)[1]}/ket-qua/{tn.ten_tep(2, ma, h)}" in names
    assert not any("B2-F" in n or "B2-I" in n for n in names)
    # không có chữ tài liệu ở đầu ra
    _noi_dung_khong_co(out, _bi_mat(run, nguon_dir))
    assert not list(out.rglob("*PRIVATE*"))
    # chạy lại cho cùng số
    first = json.loads((tn.thu_muc_ket_qua(out, 2, "E") / "B2-E_ket-qua.json").read_text(encoding="utf-8"))
    assert tb.main(["tinh", "--settings", str(path)]) == 0
    again = json.loads((tn.thu_muc_ket_qua(out, 2, "E") / "B2-E_ket-qua.json").read_text(encoding="utf-8"))
    assert again["dong_chinh"] == first["dong_chinh"]


def test_table_7_end_to_end_matrix_long_table_and_totals(b1_xong, tmp_path):
    settings, run, nguon_dir = b1_xong
    s = _settings_b(tmp_path, nguon_dir, 7)
    tong, zip_path = tb.tinh(s)
    out, run_id = Path(s["run_dir"]), tn.RUN_ID_CHUNG
    for ma in tn.MA_BANG1:
        kq = json.loads((tn.thu_muc_ket_qua(out, 7, ma) / f"B7-{ma}_ket-qua.json").read_text(encoding="utf-8"))
        b1 = json.loads((tn.thu_muc_ket_qua(run, 1, ma) / f"B1-{ma}_ket-qua.json").read_text(encoding="utf-8"))
        # Σ theo 14 loại = TP/FP/FN của Bảng 1 (cùng khớp chặt; loại ngoài 14 mã bị bỏ ở cả hai)
        assert (kq["tong_theo_loai"]["tp"], kq["tong_theo_loai"]["fp"], kq["tong_theo_loai"]["fn"]) == (b1["tp"], b1["fp"], b1["fn"])
        assert sum(d["support"] for d in kq["dong_chinh"]) == b1["n_thuc_the_dap_an"] == kq["n_thuc_the_dap_an"]
        assert [d["loai"] for d in kq["dong_chinh"]] == list(tb.NHAN_14)
        for phu in b1["dong_phu"]:                                       # (b), (c) của B1 = Σ theo loại của bảng dài
            if "mac_dinh" in phu["ma"]:
                continue
            ten = phu["ma"].replace("B1-", "B7-")
            tp = sum(d["tp"] for d in kq["dong_phu"] if d["ma"] == ten)
            fp = sum(d["fp"] for d in kq["dong_phu"] if d["ma"] == ten)
            assert (tp, fp) == (phu["tp"], phu["fp"]), ten
        manifest = json.loads((tn.thu_muc_ket_qua(out, 7, ma) / f"B7-{ma}_manifest.json").read_text(encoding="utf-8"))
        assert set(manifest["ho_tro"]) == set(tb.NHAN_14) and manifest["ho_tro"]["SDT"]["ho_tro"] == tb.ho_tro(ma, "SDT")[0] and "lat_cat" in manifest["chua_do"]
        with (tn.thu_muc_ket_qua(out, 7, ma) / f"B7-{ma}_ket-qua.csv").open(encoding="utf-8-sig", newline="") as f:
            rows = list(csv.reader(f))
        assert rows[0] == tb.COT_B7_DAI and len(rows) == 1 + 14 * (1 + (2 if ma in ("D", "Hp") else 0))
    # ma trận: 14 hàng × (Loại, Support + 10 cột cấu hình)
    with (tn.thu_muc_tong_hop(out, 7) / f"B7_ma-tran-recall_{run_id}.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    assert rows[0] == ["Loại", "Support", "R", "A", "B", "C", "D", "E", "F", "G", "H′", "I"] and len(rows) == 15
    assert [r[0] for r in rows[1:]] == [tb.TEN_LOAI[x] for x in tb.NHAN_14]
    assert all(len(r) == 12 for r in rows) and all(r[8] == "N/A" and r[11] == "N/A" for r in rows[1:])     # F, I
    support_rows = {r[0]: int(r[1]) for r in rows[1:]}
    b1_r = json.loads((tn.thu_muc_ket_qua(run, 1, "R") / "B1-R_ket-qua.json").read_text(encoding="utf-8"))
    assert sum(support_rows.values()) == b1_r["n_thuc_the_dap_an"]
    cot_ma = ["R", "A", "B", "C", "D", "E", "F", "G", "Hp", "I"]
    for r, loai in zip(rows[1:], tb.NHAN_14):
        for ma, cell in zip(cot_ma, r[2:]):
            if ma in tn.CHO_CHOT:
                assert cell == "N/A"
            elif support_rows[tb.TEN_LOAI[loai]] == 0:
                assert cell == "N/A"                                                     # support 0: không ghi 0 hay 1
            else:                                                                        # có số đo; * khi không hỗ trợ cấu hình
                assert cell.endswith("*") == (tb.ho_tro(ma, loai)[0] == tb.KHONG), (loai, ma, cell)
    assert support_rows["SĐT"] > 0 and support_rows["Họ tên"] > 0 and support_rows["Mã dự án/bí mật tùy biến"] == 0
    assert rows[1 + tb.NHAN_14.index("SDT")][4].endswith("*")                              # B (GLiNER) không hỗ trợ SĐT
    # bảng dài
    dai = json.loads((tn.thu_muc_tong_hop(out, 7) / f"B7_bang-dai_{run_id}.json").read_text(encoding="utf-8"))
    assert len(dai["bang_dai"]) == 14 * (len(tn.MA_BANG1) + 4) and "*" in dai["ky_hieu"]
    with (tn.thu_muc_tong_hop(out, 7) / f"B7_bang-dai_{run_id}.csv").open(encoding="utf-8-sig", newline="") as f:
        assert len(list(csv.reader(f))) == 1 + 14 * (len(tn.MA_BANG1) + 4)
    with zipfile.ZipFile(zip_path) as z:
        names = z.namelist()
    bang_dir = "Bảng 7 - Năng lực theo loại thực thể"
    assert not any("PRIVATE" in n for n in names) and len(names) == 3 + 3 * len(tn.MA_BANG1)
    for n in (f"B7_ma-tran-recall_{run_id}.csv", f"B7_bang-dai_{run_id}.csv", f"B7_bang-dai_{run_id}.json"):
        assert f"{bang_dir}/{n}" in names
    assert f"{bang_dir}/{tn.duong_dan(7, 'Hp')[1]}/ket-qua/B7-Hp_ket-qua.json" in names
    _noi_dung_khong_co(out, _bi_mat(run, nguon_dir))
    assert not list(out.rglob("*PRIVATE*"))


def test_tinh_stops_before_computing_when_a_source_was_tampered(b1_xong, tmp_path, capsys):
    settings, run, nguon_dir = b1_xong
    kho = tmp_path / "nguon"
    kho.mkdir()
    for ma in ("R", "E"):
        for h in tb.HAU_TO_NGUON:
            (kho / tn.ten_tep(1, ma, h)).write_bytes((tn.thu_muc_ket_qua(run, 1, ma) / tn.ten_tep(1, ma, h)).read_bytes())
    with zipfile.ZipFile(kho / "B1-E_du-doan_PRIVATE.zip") as z:
        records = json.loads(z.read("B1-E_du-doan.json").decode("utf-8"))
    records[0]["pred_tho"] = records[0]["pred_tho"][1:] if records[0]["pred_tho"] else records[0]["pred_tho"] + [_p(0, 1, "SDT")]
    with zipfile.ZipFile(kho / "B1-E_du-doan_PRIVATE.zip", "w") as z:
        z.writestr("B1-E_du-doan.json", json.dumps(records, ensure_ascii=False))
    s = _settings_b(tmp_path, kho, 2, ma_list=["R", "E"])
    path = tmp_path / "s.json"
    path.write_text(json.dumps(s), encoding="utf-8")
    assert tb.main(["tinh", "--settings", str(path)]) == 1
    assert "DỪNG: KiemTraLoi" in capsys.readouterr().out
    assert not (Path(s["run_dir"]) / tn.THU_MUC_PHIEN).exists()               # chưa tính, chưa ghi gì
    assert tb.main(["kiem", "--settings", str(path)]) == 1


def test_partial_ma_list_marks_the_rest_not_measured(b1_xong, tmp_path):
    settings, run, nguon_dir = b1_xong
    s = _settings_b(tmp_path, nguon_dir, 7, ma_list=["R", "G"])
    tong, _ = tb.tinh(s)
    assert [h["recall"]["R"] != "CHƯA ĐO" for h in tong["ma_tran_recall"]] == [True] * 14
    assert {h["recall"]["A"] for h in tong["ma_tran_recall"]} == {"CHƯA ĐO"}
    assert {h["recall"]["F"] for h in tong["ma_tran_recall"]} == {"N/A"}


# ------------------------------------------------------------------------- Drive (giả)

class ReadDrive:
    """Cây Drive giả chỉ để đọc: rows[id] = {name, mimeType, parents, content}; có lọc theo tên như API thật."""

    def __init__(self, rows):
        self.rows = rows
        self.calls = []

    def files(self):
        return self

    def list(self, q, **kwargs):
        self.calls.append(("list", q))
        parent = re.search(r"'([^']+)' in parents", q)[1]
        name = re.search(r"name = '([^']+)'", q)
        out = []
        for key, row in self.rows.items():
            if parent in row.get("parents", []) and (name is None or row["name"] == name[1]):
                item = {"id": key, "name": row["name"], "mimeType": row["mimeType"]}
                if "content" in row:
                    item.update(size=str(len(row["content"])), md5Checksum=hashlib.md5(row["content"]).hexdigest())
                out.append(item)

        class Request:
            def execute(self_inner):
                return {"files": out}
        return Request()

    def __getattr__(self, name):                     # mọi lời gọi ghi (create, update, delete, ...) bị cấm trong phần tải
        raise AssertionError(f"Lời gọi Drive không được phép khi chỉ đọc: {name}")


def cay_drive(run):
    from benchmark_drive import FOLDER

    rows = {"root": {"name": "cha", "mimeType": FOLDER},
            "g": {"name": "ViGuard-thuc-nghiem", "mimeType": FOLDER, "parents": ["root"]},
            "b": {"name": "Bảng 1 - Chất lượng nhận diện", "mimeType": FOLDER, "parents": ["g"]}}
    for ma in tn.MA_BANG1:
        rows[f"m{ma}"] = {"name": tn.duong_dan(1, ma)[1], "mimeType": FOLDER, "parents": ["b"]}
        rows[f"r{ma}"] = {"name": tn.RUN_ID_CHUNG, "mimeType": FOLDER, "parents": [f"m{ma}"]}
        for h in ("_du-doan_PRIVATE.zip", "_manifest.json", "_ket-qua.json", "_ket-qua.csv"):
            rows[f"{ma}{h}"] = {"name": tn.ten_tep(1, ma, h), "mimeType": "application/octet-stream", "parents": [f"r{ma}"],
                                "content": (tn.thu_muc_ket_qua(run, 1, ma) / tn.ten_tep(1, ma, h)).read_bytes()}
    return rows


def fake_fetch(service, file_id, stream):
    stream.write(service.rows[file_id]["content"])


def test_download_from_drive_reads_only_the_needed_files_and_passes_verification(b1_xong, tmp_path):
    settings, run, _ = b1_xong
    service = ReadDrive(cay_drive(run))
    dich = tmp_path / "tai"
    tb.tai_nguon_tu_drive(service, "root", ["R", "A", "D", "G"], tn.RUN_ID_CHUNG, dich, fetch=fake_fetch)
    names = sorted(p.relative_to(dich).as_posix() for p in dich.rglob("*") if p.is_file())
    assert names == sorted(f"{ma}/{tn.ten_tep(1, ma, h)}" for ma in ("R", "A", "D", "G") for h in tb.HAU_TO_NGUON)   # không tải _ket-qua
    assert not list(dich.rglob("*.part"))
    _, bao_cao = tb.khoi_phuc_nguon(dich, ["R", "A", "D", "G"], tn.RUN_ID_CHUNG)
    assert bao_cao["ket_luan"] == "QUA"
    # sai MD5 thì báo lỗi, thiếu mã trên Drive thì báo rõ
    service2 = ReadDrive(cay_drive(run))

    def fetch_sai(service, file_id, stream):
        stream.write(b"hong")
    with pytest.raises(OSError, match="MD5"):
        tb.tai_nguon_tu_drive(service2, "root", ["R"], tn.RUN_ID_CHUNG, tmp_path / "x", fetch=fetch_sai)
    thieu = cay_drive(run)
    del thieu["rR"]
    with pytest.raises(FileNotFoundError, match=tn.RUN_ID_CHUNG):
        tb.tai_nguon_tu_drive(ReadDrive(thieu), "root", ["R"], tn.RUN_ID_CHUNG, tmp_path / "y", fetch=fake_fetch)


def test_drive_upload_for_tables_2_and_7_uses_the_tree_path_and_is_repeatable(b1_xong, tmp_path):
    settings, run, nguon_dir = b1_xong
    for bang in (2, 7):
        s = _settings_b(tmp_path, nguon_dir, bang, ma_list=["R", "E"], run_dir=str(tmp_path / f"o{bang}"))
        tb.tinh(s)
        service = FakeDrive()
        r = tb.luu_drive_b2_b7(service, "chosen", bang, ["R", "E", "F"], tn.RUN_ID_CHUNG, s["run_dir"], media_factory=str)
        bang_dir = tn.thu_muc_bang_ten(bang)
        assert set(r["ma"]) == {"R", "E"} and r["bo_qua"] == []
        assert r["ma"]["E"]["path"] == f"ViGuard-thuc-nghiem/{bang_dir}/{tn.duong_dan(bang, 'E')[1]}/{tn.RUN_ID_CHUNG}"
        assert [f["name"] for f in r["ma"]["R"]["files"]] == [tn.ten_tep(bang, "R", h) for h in ("_ket-qua.json", "_ket-qua.csv", "_manifest.json")]
        assert r["tong_hop"]["path"] == f"ViGuard-thuc-nghiem/{bang_dir}/{tn.RUN_ID_CHUNG}"
        assert [f["name"] for f in r["tong_hop"]["files"]] == tb.tep_tong_hop(bang, tn.RUN_ID_CHUNG) + [tb.ten_zip(bang, tn.RUN_ID_CHUNG)]
        assert not any("PRIVATE" in row.get("name", "") for row in service.rows.values())
        n = len(service.rows)
        tb.luu_drive_b2_b7(service, "chosen", bang, ["R", "E"], tn.RUN_ID_CHUNG, s["run_dir"], media_factory=str)
        assert len(service.rows) == n                                                     # chạy lại không nhân bản
        with pytest.raises(PermissionError):
            tb.luu_drive_b2_b7(FakeDrive(writable=False), "chosen", bang, ["R"], tn.RUN_ID_CHUNG, s["run_dir"], media_factory=str)
    with pytest.raises(FileNotFoundError, match="tổng hợp"):
        tb.luu_drive_b2_b7(FakeDrive(), "chosen", 2, ["R"], "phien_khac", str(tmp_path / "o2"), media_factory=str)


# ------------------------------------------------------------------------- notebook

@pytest.fixture
def dest_b2_b7(tmp_path):
    root = tmp_path / "ViGuard-thuc-nghiem"
    for bang in (2, 7):
        (root / tn.thu_muc_bang_ten(bang)).mkdir(parents=True)
    return root


def _cells(path):
    nb = json.loads(path.read_text(encoding="utf-8"))
    return nb, [c for c in nb["cells"] if c["cell_type"] == "code"]


@pytest.mark.parametrize("bang", [2, 7])
def test_generator_writes_a_notebook_without_models(dest_b2_b7, bang):
    gen = _generator()
    assert gen.main(["--bang", str(bang), "--tat-ca", "--dich", str(dest_b2_b7)]) == 0
    path = dest_b2_b7 / tn.thu_muc_bang_ten(bang) / f"B{bang}.ipynb"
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
    assert f"BANG = {bang}" in text and 'MA_LIST = ["R", "A", "B", "C", "D", "E", "G", "Hp"]' in text
    assert 'NGUON_RUN_ID = "thuc_nghiem_2"' in text and "10nAwUDnwoSxJvzAi2xsaewhoAc0QvkIE" in text
    assert "NGUON_LOCAL_DIR" in text and "tb.kiem(" in text and "tb.tinh(" in text and "luu_drive_b2_b7" in text
    # không mô hình, không GPU, không venv, không cài gói (trừ ô mang mã nhúng, chỉ chứa chuỗi base64)
    ma_nguon = "\n".join("".join(c["source"]) for c in code if c["id"] != "tn-source").lower()
    for cam in ('step("models")', "nvidia-smi", "pip install", "venv", "presidio", "torch", "tai_mo_hinh", "gliner", "cuda",
                "subprocess"):
        assert cam not in ma_nguon, cam
    assert not any(i in ids for i in ("tn-gpu", "tn-presidio", "tn-models"))
    intro = "".join(nb["cells"][0]["source"])
    assert "không chạy mô hình" in intro and "thuc_nghiem_2" in intro and "F, I: chờ trưởng nhóm chốt" in intro
    assert not any(line.startswith("    ") for line in intro.splitlines())
    assert all(tb.DINH_NGHIA_B2[k][:30] in intro for k in tb.DINH_NGHIA_B2) if bang == 2 else all(
        tb.DINH_NGHIA_B7[k][:30] in intro for k in tb.DINH_NGHIA_B7)
    assert ("CHƯA ĐO" in intro and "ban_xuat" not in intro) if bang == 2 else "KHÔNG LÀM" in intro
    if bang == 7:
        assert "HO_TRO" in intro
    source = next("".join(c["source"]) for c in code if c["id"] == "tn-source")
    sha = source.split('PAYLOAD_SHA256 = "')[1].split('"')[0]
    raw = __import__("base64").b64decode(source.split('PAYLOAD_B64 = "')[1].split('"')[0])
    assert hashlib.sha256(raw).hexdigest() == sha
    archive = zipfile.ZipFile(io.BytesIO(raw))
    for needed in ("eval/thuc_nghiem_b2_b7.py", "eval/thuc_nghiem.py", "eval/kiem_dinh_b.py", "eval/benchmark_drive.py",
                   "eval/benchmark_stats.py", "eval/metrics.py", "eval/benchmark_session.py"):
        assert needed in archive.namelist()
    mine = (ROOT / "eval/thuc_nghiem_b2_b7.py").read_bytes().replace(b"\r\n", b"\n")
    assert json.loads(archive.read("embedded_manifest.json"))["files_sha256"]["eval/thuc_nghiem_b2_b7.py"] == hashlib.sha256(mine).hexdigest()


def test_the_embedded_source_of_tables_2_and_7_runs_with_the_standard_library_only(tmp_path):
    """Mô-đun phải import được khi chỉ có thư viện chuẩn (kernel Colab, không venv): kiểm bằng cách chặn các gói nặng."""
    import subprocess
    import sys

    chan = ("import sys\nfor name in ('numpy','torch','gliner','presidio_analyzer','spacy','lxml','google_re2','re2','transformers',"
            "'pymupdf'):\n    sys.modules[name] = None\nsys.path.insert(0, %r)\nimport thuc_nghiem_b2_b7 as tb\n"
            "assert tb.ho_tro('R','SDT')[0] == 'co'\nprint('OK')\n" % str(ROOT / "eval"))
    result = subprocess.run([sys.executable, "-I", "-X", "utf8", "-c", chan], capture_output=True, text=True, encoding="utf-8")
    assert result.returncode == 0 and "OK" in result.stdout, result.stderr[-500:]


def test_b1_embedded_payload_is_not_changed_by_adding_b2_b7():
    gen = _generator()
    for_b1 = zipfile.ZipFile(io.BytesIO(gen.source_payload())).namelist()
    for_b2 = zipfile.ZipFile(io.BytesIO(gen.source_payload(extra=("thuc_nghiem_b2_b7.py",)))).namelist()
    assert "eval/thuc_nghiem_b2_b7.py" not in for_b1 and "eval/thuc_nghiem_b2_b7.py" in for_b2
    assert set(for_b2) - set(for_b1) == {"eval/thuc_nghiem_b2_b7.py"}


def test_generator_does_not_overwrite_b2_with_outputs_and_refuses_other_tables(dest_b2_b7, tmp_path):
    gen = _generator()
    gen.main(["--bang", "2", "--tat-ca", "--dich", str(dest_b2_b7)])
    path = dest_b2_b7 / tn.thu_muc_bang_ten(2) / "B2.ipynb"
    nb = json.loads(path.read_text(encoding="utf-8"))
    next(c for c in nb["cells"] if c["cell_type"] == "code")["outputs"] = [{"output_type": "stream", "name": "stdout", "text": ["x"]}]
    path.write_text(json.dumps(nb), encoding="utf-8")
    with pytest.raises(SystemExit, match="ghi-de"):
        gen.main(["--bang", "2", "--tat-ca", "--dich", str(dest_b2_b7)])
    with pytest.raises(SystemExit, match="Bảng 1 đến 8"):
        gen.main(["--bang", "9", "--tat-ca", "--dich", str(dest_b2_b7)])
    with pytest.raises(SystemExit, match="không tồn tại"):
        gen.main(["--bang", "7", "--tat-ca", "--dich", str(tmp_path / "go-sai")])
    with pytest.raises(SystemExit, match="Từ chối"):
        gen.main(["--bang", "2", "--ma", "R", "--dich", str(dest_b2_b7)])
    assert not (tmp_path / "go-sai").exists()
