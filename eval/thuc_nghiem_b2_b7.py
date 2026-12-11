"""Bảng 2 (Bảo mật) và Bảng 7 (Năng lực theo loại thực thể): dùng lại dự đoán Bảng 1, KHÔNG chạy mô hình.

Mỗi mã (R, A, B, C, D, E, G, Hp) đã có `B1-<mã>_du-doan_PRIVATE.zip` (bản ghi từng tài liệu: văn bản, đáp án, dự đoán thô, chỗ cần
duyệt) và `B1-<mã>_manifest.json` từ Bảng 1. Mô-đun này khôi phục hai tệp đó (từ Drive, chỉ đọc, hoặc từ một thư mục trên máy),
KIỂM trước khi tính (sai thì dừng), rồi tính:
  - Bảng 2: che kín, lộ một phần, lộ hoàn toàn, che thừa, tài liệu còn lộ; KHÔNG xét loại; dùng mọi dự đoán thô của mã.
  - Bảng 7: theo từng loại trong 14 mã: support, TP, FP, FN, Precision, Recall, F1, F2 (khớp chặt theo loại) + Recall KTC 95%
    + tỉ lệ che theo loại đáp án so với MỌI dự đoán; kèm `HO_TRO` (loại không hỗ trợ theo cấu hình, khai tĩnh).
Chỉ dùng thư viện chuẩn (không cần numpy, torch, GLiNER, Presidio, lxml): chạy được bằng Python của kernel Colab.

Dùng:
    python eval/thuc_nghiem_b2_b7.py kiem --settings s.json     kiểm nguồn, in kết quả các phép kiểm
    python eval/thuc_nghiem_b2_b7.py tinh --settings s.json     kiểm rồi tính, ghi tệp từng mã, tệp tổng hợp và zip kết quả
Tệp kết quả không có chữ tài liệu (không có tệp PRIVATE mới). Chữ chỉ nằm trong `_PRIVATE.zip` nguồn của Bảng 1.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import platform
import sys
import traceback
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT / "eval"))

import kiem_dinh_b as kd  # noqa: E402
import thuc_nghiem as tn  # noqa: E402
from benchmark_session import file_sha256, write_json  # noqa: E402
from benchmark_stats import aggregate, counts, scores, spans  # noqa: E402
from metrics import protection  # noqa: E402

BANG_NGUON = 1                                  # Bảng 1 là nơi có dự đoán
RUN_ID_NGUON = "thuc_nghiem_2"
MA_MAC_DINH = ("R", "A", "B", "C", "D", "E", "G", "Hp")
HAU_TO_NGUON = ("_du-doan_PRIVATE.zip", "_manifest.json")
MIN_MAU = 10                                    # support dưới mức này: ghi "mẫu nhỏ", không xếp hạng chắc chắn
TOI_DA_BYTE_GIAI_NEN = 500_000_000

# 14 mã nhãn đánh giá, đúng thứ tự comment_sang_nhan.CODES (test giữ hai bản trùng nhau, vì mô-đun này không nạp comment_sang_nhan
# để chạy được không cần lxml/engine).
NHAN_14 = ("HO_TEN", "TO_CHUC", "DIA_CHI", "EMAIL", "SDT", "CCCD", "CMND", "MST", "STK", "SO_THE",
           "HO_CHIEU", "BHXH", "BHYT", "MA_DU_AN")
TEN_LOAI = {"HO_TEN": "Họ tên", "TO_CHUC": "Tổ chức", "DIA_CHI": "Địa chỉ", "EMAIL": "Email", "SDT": "SĐT", "CCCD": "CCCD",
            "CMND": "CMND", "MST": "MST", "STK": "STK", "SO_THE": "Số thẻ", "HO_CHIEU": "Hộ chiếu", "BHXH": "BHXH",
            "BHYT": "BHYT", "MA_DU_AN": "Mã dự án/bí mật tùy biến"}
TEN_COT_MA_TRAN = {"Hp": "H′"}                  # tiêu đề cột ma trận; tên tệp vẫn dùng Hp


class KiemTraLoi(ValueError):
    """Nguồn không qua phép kiểm: không tính gì."""


# --------------------------------------------------------------------------------------- định nghĩa chỉ số (nguyên văn)

DINH_NGHIA_B2 = {
    "pham_vi": ("Đo trên văn bản trích ra, theo ký tự của thực thể đáp án, KHÔNG xét loại: một chỗ che đúng vị trí nhưng sai loại "
                "vẫn là che (sản phẩm che theo vị trí). Dùng mọi dự đoán thô của mã, kể cả loại ngoài 14 mã nhãn."),
    "che_kin": "mọi ký tự (trừ khoảng trắng) của thực thể đáp án nằm trong vùng bị che bởi một dự đoán nào đó (metrics.protection).",
    "lo_mot_phan": "thực thể đáp án có ít nhất một ký tự không phải khoảng trắng bị che, nhưng chưa che hết (metrics.protection).",
    "lo_hoan_toan": "thực thể đáp án không có ký tự nào (trừ khoảng trắng) bị che (metrics.protection).",
    "che_thua": ("tỉ lệ ký tự không thuộc đáp án mà bị che: ký tự bị che nằm ngoài mọi thực thể đáp án / tổng ký tự ngoài đáp án "
                 "(đều không tính khoảng trắng); đo mức làm hỏng văn bản (metrics.protection)."),
    "tai_lieu_con_lo": ("số và tỉ lệ tài liệu có ít nhất một thực thể đáp án lộ hoàn toàn; thêm: có ít nhất một thực thể lộ một "
                        "phần hoặc hoàn toàn. Mẫu số là mọi tài liệu của phiên (tài liệu không có đáp án không thể lộ)."),
    "ktc95": ("bootstrap phân tầng theo nguồn, lấy mẫu theo họ mẫu (kiem_dinh_b.strat_bootstrap), như Bảng 1; áp dụng cho che kín, "
              "lộ hoàn toàn, che thừa."),
    "nhom_dinh_danh": ("lộ hoàn toàn theo nhóm định danh của M11 (kiem_dinh_b.IDENTIFIER_GROUPS): trực tiếp = " +
                       ", ".join(kd.IDENTIFIER_GROUPS["truc_tiep"]) + "; gián tiếp = " + ", ".join(kd.IDENTIFIER_GROUPS["gian_tiep"]) +
                       ". Bảng này tính KHÔNG xét loại (che bởi dự đoán bất kỳ); `theo_loai_nhu_M11` là cách tính của M11 (chỉ "
                       "tính dự đoán cùng loại), để đối chiếu. Khoảng Wilson không tính cụm tài liệu."),
}
CHUA_DO_B2 = {"kiem_tra_ban_xuat": ("CHƯA ĐO: kiểm tra bản xuất (che DOCX rồi trích chữ lại) cần tệp gốc và ánh xạ vị trí "
                                     "trích chữ ↔ DOCX; Bảng 2 ở đây đo trên văn bản trích ra.")}

DINH_NGHIA_B7 = {
    "pham_vi": ("Mỗi loại trong 14 mã nhãn; mỗi cấu hình. Khớp chặt THEO LOẠI: chỉ so đáp án và dự đoán cùng loại (như "
                "benchmark_stats.counts(record, loai)): TP = đúng đầu, cuối, loại; FP = dự đoán loại này không trúng; "
                "FN = đáp án loại này không được dự đoán đúng."),
    "support_0": "support = 0: Recall ghi N/A (không phải 0% hay 100%). Precision/F1/F2 theo quy ước mẫu số 0 của Bảng 1.",
    "quy_uoc_mau_so_0": ("Recall null khi không có đáp án; Precision null khi không có cả dự đoán lẫn đáp án, 0,0 khi không có "
                         "dự đoán nhưng có đáp án; F1, F2 null khi không có cả dự đoán lẫn đáp án. Trong CSV null ghi là N/A."),
    "ktc95": "Recall KTC 95%: bootstrap phân tầng theo nguồn, lấy mẫu theo họ mẫu (kiem_dinh_b.strat_bootstrap), như Bảng 1.",
    "che_theo_loai": ("che kín / lộ một phần / lộ hoàn toàn của đáp án thuộc loại đó so với MỌI dự đoán thô của cấu hình, không "
                      "xét loại (như Bảng 2): cho thấy 'nhận sai loại nhưng vẫn che'."),
    "mau_nho": f"support < {MIN_MAU}: đánh dấu 'mẫu nhỏ', không xếp hạng chắc chắn.",
    "khong_ho_tro": ("Loại không hỗ trợ theo cấu hình (HO_TRO, khai tĩnh trong mã theo nhãn/ánh xạ/luật của từng nguồn, không suy từ "
                     "kết quả): ô Recall vẫn ghi số đo được nhưng gắn dấu *; dấu † = chưa xác định."),
}
CHUA_DO_B7 = {"lat_cat": ("KHÔNG LÀM: lát cắt (tên không dấu, tên ngắn, vị trí bảng/header/footer, định dạng số, đối chứng âm) vì "
                           "chưa có nhãn phù hợp.")}


# --------------------------------------------------------------------------------------- HO_TRO (khai tĩnh)

CO, KHONG, CHUA_XAC_DINH = "co", "khong", "chua_xac_dinh"
TEN_TRANG_THAI = {CO: "có", KHONG: "không", CHUA_XAC_DINH: "chưa xác định"}

# Nguồn cơ sở. Với POLICY = {} (không nhãn phòng ban) nên MA_DU_AN không nguồn nào hỗ trợ.
# R: luật engine detect() không mô hình, đọc từ detect.py (_RULES), labeled_ids.py, address.py, org.py, names_unaccented.py (W2),
#    coref.py (W1). Số bàn/tổng đài mặc định tắt (landline_numbers).
_R_CO = {
    "HO_TEN": "W2 họ tên không dấu (names_unaccented.py) và W1 tên gọi ngắn (coref.py); KHÔNG bắt họ tên có dấu · phạm vi hẹp",
    "TO_CHUC": "org.py: tên doanh nghiệp có loại hình pháp lý (Công ty TNHH, CP...) · phạm vi hẹp",
    "DIA_CHI": "address.py: địa chỉ đứng sau nhãn ('Địa chỉ:', 'Trụ sở:', 'Address:') · phạm vi hẹp",
    "EMAIL": "detect.py _RULES: EMAIL",
    "SDT": "detect.py _RULES: số di động có kiểm tra hợp lệ (số bàn/tổng đài mặc định tắt)",
    "CCCD": "detect.py _RULES: CCCD có kiểm tra mã tỉnh, giới tính, thế kỷ",
    "CMND": "detect.py _RULES: CMND 9/12 số, cần từ khóa ngữ cảnh",
    "MST": "detect.py _RULES: MST có chữ số kiểm tra; labeled_ids.py: MST theo nhãn",
    "STK": "detect.py _RULES: STK, cần 'STK'/tên ngân hàng",
    "SO_THE": "detect.py _RULES: số thẻ qua Luhn",
    "HO_CHIEU": "labeled_ids.py: số hộ chiếu theo nhãn trường/tiêu đề cột",
    "BHXH": "labeled_ids.py: mã số BHXH theo nhãn trường/tiêu đề cột",
    "BHYT": "labeled_ids.py: số thẻ BHYT theo nhãn trường/tiêu đề cột",
}
_R_KHONG = "không có luật cho loại này khi POLICY = {} (cần regex/từ khóa chính sách phòng ban)"
# A: second_detector.DEFAULT_LABEL_MAP (openmed_candidates), loại thuộc 14 mã. SSIN → DINH_DANH, DATEOFBIRTH → NGAY_SINH nằm
#    ngoài 14 mã nên CCCD/CMND không được OpenMed hỗ trợ ở mức loại.
_A_CO = {
    "HO_TEN": "DEFAULT_LABEL_MAP: FIRSTNAME, MIDDLENAME, LASTNAME → HO_TEN",
    "SDT": "DEFAULT_LABEL_MAP: PHONE → SDT",
    "EMAIL": "DEFAULT_LABEL_MAP: EMAIL → EMAIL",
    "STK": "DEFAULT_LABEL_MAP: BANKACCOUNT, IBAN → STK",
    "SO_THE": "DEFAULT_LABEL_MAP: CREDITCARD → SO_THE",
    "DIA_CHI": "DEFAULT_LABEL_MAP: STREET, BUILDINGNUMBER, CITY, COUNTY, STATE, SECONDARYADDRESS, ZIPCODE → DIA_CHI",
    "TO_CHUC": "DEFAULT_LABEL_MAP: ORGANIZATION → TO_CHUC",
}
_A_KHONG = ("DEFAULT_LABEL_MAP (second_detector.py) không có nhãn OpenMed ánh xạ tới loại này "
            "(SSN → DINH_DANH và DATEOFBIRTH → NGAY_SINH nằm ngoài 14 mã nhãn)")
# B: ner.DEFAULT_LABELS (labels_from_policy với POLICY = {}).
_B_CO = {
    "HO_TEN": "ner.py DEFAULT_LABELS: 'person name'",
    "TO_CHUC": "ner.py DEFAULT_LABELS: 'organization'",
    "DIA_CHI": "ner.py DEFAULT_LABELS: 'address'",
}
_B_KHONG = "DEFAULT_LABELS (ner.py) chỉ có họ tên, tổ chức, địa chỉ; không có nhãn chính sách khi POLICY = {}"
# C: Presidio tiếng Việt của mã C (thuc_nghiem.tao_presidio_C): VN_PATTERNS (do_presidio.py) + EmailRecognizer + CreditCardRecognizer
#    + spaCy PERSON/ORGANIZATION/LOCATION (thuc_nghiem.MAP_C).
_C_CO = {
    "SDT": "do_presidio.VN_PATTERNS: SDT", "CCCD": "do_presidio.VN_PATTERNS: CCCD", "CMND": "do_presidio.VN_PATTERNS: CMND",
    "MST": "do_presidio.VN_PATTERNS: MST", "STK": "do_presidio.VN_PATTERNS: STK",
    "HO_CHIEU": "do_presidio.VN_PATTERNS: HO_CHIEU", "BHXH": "do_presidio.VN_PATTERNS: BHXH",
    "EMAIL": "EmailRecognizer của Presidio → EMAIL",
    "SO_THE": "CreditCardRecognizer của Presidio (Luhn) → SO_THE",
    "HO_TEN": "spaCy en_core_web_lg PERSON → HO_TEN (thuc_nghiem.MAP_C)",
    "TO_CHUC": "spaCy ORGANIZATION → TO_CHUC",
    "DIA_CHI": "spaCy LOCATION/GPE/LOC/FAC → DIA_CHI",
}
_C_KHONG = "không có mẫu VN_PATTERNS, nhận diện có sẵn hay ánh xạ spaCy cho loại này"

# Mỗi nguồn cơ sở: {loại: (trạng thái, căn cứ)}. CHUA_XAC_DINH để trống: mọi loại hiện đã xác định được từ mã.
_CHUA_XAC_DINH: dict[str, dict[str, str]] = {"R": {}, "A": {}, "B": {}, "C": {}}


def _nguon(co, khong):
    return {loai: ((CO, co[loai]) if loai in co else (KHONG, khong)) for loai in NHAN_14}


HO_TRO_NGUON: dict[str, dict[str, tuple[str, str]]] = {
    "R": _nguon(_R_CO, _R_KHONG), "A": _nguon(_A_CO, _A_KHONG), "B": _nguon(_B_CO, _B_KHONG), "C": _nguon(_C_CO, _C_KHONG)}
for _ma, _extra in _CHUA_XAC_DINH.items():
    for _loai, _ly_do in _extra.items():
        HO_TRO_NGUON[_ma][_loai] = (CHUA_XAC_DINH, _ly_do)
# D = R ∪ A; E = R ∪ B; G = A ∪ B; Hp = R ∪ A ∪ B (cùng nguồn Fusion/định tuyến không thêm loại mới)
THANH_PHAN = {"R": ("R",), "A": ("A",), "B": ("B",), "C": ("C",), "D": ("R", "A"), "E": ("R", "B"), "G": ("A", "B"),
              "Hp": ("R", "A", "B")}


def ho_tro(ma, loai):
    """(trạng thái, căn cứ) của loại `loai` trong cấu hình `ma`: co / khong / chua_xac_dinh. Khai tĩnh, không suy từ kết quả."""
    if ma not in THANH_PHAN:
        raise KeyError(f"Không có HO_TRO cho mã {ma!r}.")
    if loai not in NHAN_14:
        raise KeyError(f"Loại {loai!r} không thuộc 14 mã nhãn.")
    parts = [(src, HO_TRO_NGUON[src][loai]) for src in THANH_PHAN[ma]]
    co = [(src, ly_do) for src, (state, ly_do) in parts if state == CO]
    if co:
        return CO, "; ".join(f"{src}: {ly_do}" if len(THANH_PHAN[ma]) > 1 else ly_do for src, ly_do in co)
    unknown = [(src, ly_do) for src, (state, ly_do) in parts if state == CHUA_XAC_DINH]
    if unknown:
        return CHUA_XAC_DINH, "; ".join(f"{src}: {ly_do}" for src, ly_do in unknown)
    return KHONG, "; ".join(f"{src}: {ly_do}" for src, (_s, ly_do) in parts)


def bang_ho_tro(ma_list=MA_MAC_DINH):
    return {ma: {loai: dict(zip(("ho_tro", "can_cu"), ho_tro(ma, loai))) for loai in NHAN_14} for ma in ma_list}


# --------------------------------------------------------------------------------------- khôi phục nguồn

def ten_nguon(ma, hau_to):
    return tn.ten_tep(BANG_NGUON, ma, hau_to)


def tim_tep_nguon(thu_muc, ma_list):
    """{mã: {hậu tố: đường dẫn}} tìm đệ quy trong một thư mục (phẳng, hoặc cây giống Drive/ViGuard-thuc-nghiem).
    Nhiều bản cùng tên chỉ chấp nhận khi giống hệt từng byte."""
    thu_muc = Path(thu_muc)
    if not thu_muc.is_dir():
        raise FileNotFoundError(f"Thư mục nguồn không tồn tại: {thu_muc}")
    out = {}
    for ma in ma_list:
        found = {}
        for hau in HAU_TO_NGUON:
            name = ten_nguon(ma, hau)
            hits = sorted(p for p in thu_muc.rglob(name) if p.is_file())
            if not hits:
                raise FileNotFoundError(f"Thiếu {name} trong {thu_muc}.")
            if len({file_sha256(p) for p in hits}) > 1:
                raise ValueError(f"Có nhiều bản khác nhau của {name} trong {thu_muc}; để lại đúng một bản.")
            found[hau] = hits[0]
        out[ma] = found
    return out


def doc_nguon(thu_muc, ma_list):
    """{mã: {manifest, records (theo id), zip_sha256, manifest_sha256, ...}}; chưa kiểm gì."""
    files = tim_tep_nguon(thu_muc, ma_list)
    out = {}
    for ma in ma_list:
        zip_path, manifest_path = files[ma]["_du-doan_PRIVATE.zip"], files[ma]["_manifest.json"]
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        inner = ten_nguon(ma, "_du-doan.json")
        with zipfile.ZipFile(zip_path) as archive:
            info = {i.filename: i for i in archive.infolist()}
            if inner not in info:
                raise KiemTraLoi(f"{zip_path.name} không có {inner}.")
            if info[inner].file_size > TOI_DA_BYTE_GIAI_NEN:
                raise KiemTraLoi(f"{inner} quá lớn ({info[inner].file_size} byte).")
            records = json.loads(archive.read(inner).decode("utf-8"))
        if not isinstance(records, list) or not all(isinstance(r, dict) for r in records):
            raise KiemTraLoi(f"{inner} không phải danh sách bản ghi.")
        out[ma] = {"manifest": manifest, "records": records, "zip_name": zip_path.name, "zip_sha256": file_sha256(zip_path),
                   "manifest_sha256": file_sha256(manifest_path)}
    return out


def tinh_du_doan_hash(records):
    """Cùng công thức với thuc_nghiem._tinh_ma (băm vị trí của dự đoán thô và chỗ cần duyệt, theo id); test giữ hai công thức khớp."""
    return kd.canonical_hash([[r["id"], [(p["start"], p["end"], p["type"]) for p in r["pred_tho"]],
                               [(s["start"], s["end"], s["type"]) for s in r.get("suspects", [])]]
                              for r in sorted(records, key=lambda x: x["id"])])


def dong_phu_tu_nguon(ma, records):
    """Dòng phụ tính lại từ `pred` + `suspects` (D, Hp: (b), (c) bằng chap_nhan/cham_dap_an của thuc_nghiem) hoặc `pred_mac_dinh` (C).
    Trả [(nhãn, từng bản ghi có `pred` thay bằng dự đoán của dòng)]; bản ghi giữ nguyên các trường khác."""
    if ma in ("D", "Hp"):
        b = [{**r, "pred": tn.chap_nhan(r["pred"], r["suspects"])} for r in records]
        c = [{**r, "pred": tn.chap_nhan(r["pred"], tn.cham_dap_an(r["text"], r["gold"], r["suspects"]))} for r in records]
        return [("(b)", b), ("(c)", c)]
    if ma == "C" and all("pred_mac_dinh" in r for r in records):
        return [("C_mac_dinh", [{**r, "pred": r["pred_mac_dinh"]} for r in records])]
    return []


TRUONG_SO_SANH = ("payload_sha256", "nhan_sha256", "lock", "kiem_ke", "policy", "cau_hinh")


def kiem_nguon(nguon, nguon_run_id):
    """Kiểm trước khi tính; trả báo cáo, sai thì raise KiemTraLoi (liệt kê mọi lỗi). Báo cáo không có chữ tài liệu."""
    loi, canh_bao = [], []
    ma_list = list(nguon)
    if not ma_list:
        raise KiemTraLoi("Danh sách mã rỗng.")
    theo_ma = {}
    for ma, item in nguon.items():
        manifest, records = item["manifest"], item["records"]
        info = {"zip": item["zip_name"], "zip_sha256": item["zip_sha256"], "manifest_sha256": item["manifest_sha256"],
                "n_tai_lieu": len(records)}
        if manifest.get("ma") != f"B{BANG_NGUON}-{ma}":
            loi.append(f"{ma}: manifest.ma = {manifest.get('ma')!r}, cần {f'B{BANG_NGUON}-{ma}'!r}.")
        info["run_id"] = manifest.get("run_id")
        if manifest.get("run_id") != nguon_run_id:
            loi.append(f"{ma}: manifest.run_id = {manifest.get('run_id')!r}, phiên nguồn là {nguon_run_id!r}.")
        khoa = (manifest.get("khoa_engine") or {}).get("trang_thai")
        info["khoa_engine"] = khoa
        if khoa != "khop":
            loi.append(f"{ma}: khóa engine = {khoa!r}, cần 'khop'.")
        thieu = [k for k in ("id", "folder", "family", "text", "gold", "pred", "pred_tho") if any(k not in r for r in records)]
        if thieu:
            loi.append(f"{ma}: bản ghi thiếu trường {thieu}.")
            theo_ma[ma] = info
            continue
        if len({r["id"] for r in records}) != len(records):
            loi.append(f"{ma}: có id tài liệu trùng.")
        tinh_lai = tinh_du_doan_hash(records)
        info["du_doan_sha256"] = {"manifest": manifest.get("du_doan_sha256"), "tinh_lai": tinh_lai,
                                  "khop": tinh_lai == manifest.get("du_doan_sha256")}
        if not info["du_doan_sha256"]["khop"]:
            loi.append(f"{ma}: du_doan_sha256 tính lại ({tinh_lai[:12]}…) khác manifest "
                       f"({str(manifest.get('du_doan_sha256'))[:12]}…): bản ghi đã bị sửa hoặc lệch tệp.")
        n_ke = (manifest.get("kiem_ke") or {}).get("n_tai_lieu")
        if n_ke is not None and n_ke != len(records):
            canh_bao.append(f"{ma}: kiem_ke.n_tai_lieu = {n_ke} nhưng gói có {len(records)} tài liệu.")
        if ma in ("D", "Hp"):
            if any("suspects" not in r for r in records):
                loi.append(f"{ma}: thiếu `suspects`, không tính lại được (b), (c).")
            else:
                ket = {}
                for nhan, key, tinh in (("(b)", "pred_b", lambda r: tn.chap_nhan(r["pred"], r["suspects"])),
                                        ("(c)", "pred_c", lambda r: tn.chap_nhan(
                                            r["pred"], tn.cham_dap_an(r["text"], r["gold"], r["suspects"])))):
                    luu = [r for r in records if key in r]
                    khop = sum(1 for r in luu if r[key] == tinh(r))
                    ket[nhan] = {"co_ban_luu": len(luu) == len(records), "so_tai_lieu_co_ban_luu": len(luu), "so_khop": khop}
                    if len(luu) not in (0, len(records)):
                        loi.append(f"{ma} {nhan}: chỉ {len(luu)}/{len(records)} tài liệu có bản lưu `{key}`.")
                    elif khop != len(luu):
                        loi.append(f"{ma} {nhan}: tính lại khác bản lưu ở {len(luu) - khop}/{len(luu)} tài liệu.")
                info["tinh_lai_b_c"] = ket
        if ma == "C" and any("pred_mac_dinh" not in r for r in records):
            canh_bao.append("C: thiếu `pred_mac_dinh` ở một số tài liệu: không có dòng phụ C_mac_dinh.")
        theo_ma[ma] = info

    # Giữa các mã
    giua = {"tap_id": True, "bam_van_ban": True, "bam_dap_an": True, "bam_folder_family": True}
    tham_chieu = next((m for m in ma_list if "du_doan_sha256" in theo_ma[m]), None)
    if tham_chieu is not None:
        ref = {r["id"]: r for r in nguon[tham_chieu]["records"]}
        for ma in ma_list:
            if ma == tham_chieu or "du_doan_sha256" not in theo_ma[ma]:
                continue
            cur = {r["id"]: r for r in nguon[ma]["records"]}
            if cur.keys() != ref.keys():
                giua["tap_id"] = False
                loi.append(f"{ma}: tập id tài liệu khác {tham_chieu} (thiếu {len(ref.keys() - cur.keys())}, "
                           f"thừa {len(cur.keys() - ref.keys())}).")
                continue
            text_khac = sum(1 for i in ref if kd.sha_text(ref[i]["text"]) != kd.sha_text(cur[i]["text"]))
            gold_khac = sum(1 for i in ref if kd.canonical_hash(ref[i]["gold"]) != kd.canonical_hash(cur[i]["gold"]))
            nhom_khac = sum(1 for i in ref if (ref[i]["folder"], ref[i]["family"]) != (cur[i]["folder"], cur[i]["family"]))
            if text_khac:
                giua["bam_van_ban"] = False
                loi.append(f"{ma}: băm văn bản khác {tham_chieu} ở {text_khac} tài liệu.")
            if gold_khac:
                giua["bam_dap_an"] = False
                loi.append(f"{ma}: băm đáp án khác {tham_chieu} ở {gold_khac} tài liệu.")
            if nhom_khac:
                giua["bam_folder_family"] = False
                loi.append(f"{ma}: nguồn/họ mẫu khác {tham_chieu} ở {nhom_khac} tài liệu.")
    da_so, khong_co = [], []
    for truong in TRUONG_SO_SANH:
        co = {m: nguon[m]["manifest"].get(truong) for m in ma_list if truong in nguon[m]["manifest"]}
        if len(co) < len(ma_list):
            khong_co.append(truong)
            continue
        da_so.append(truong)
        if len({kd.canonical_hash(v) for v in co.values()}) > 1:
            loi.append(f"manifest.{truong} khác nhau giữa các mã: " + ", ".join(sorted(co)) + ".")
    tong_khoa = {m: (nguon[m]["manifest"].get("khoa_engine") or {}).get("tong") for m in ma_list}
    da_so.append("khoa_engine.tong")
    if len({v for v in tong_khoa.values()}) > 1:
        loi.append("manifest.khoa_engine.tong khác nhau giữa các mã.")
    giua.update(truong_da_so=da_so, truong_khong_co_trong_manifest=khong_co,
                khoa_engine_tong=next(iter(tong_khoa.values())))
    bao_cao = {"nguon_run_id": nguon_run_id, "ma": theo_ma, "giua_cac_ma": giua, "canh_bao": canh_bao,
               "so_tai_lieu": len(nguon[ma_list[0]]["records"]), "ket_luan": "QUA" if not loi else "KHÔNG QUA"}
    if loi:
        raise KiemTraLoi("Nguồn không qua phép kiểm, dừng (chưa tính gì):\n- " + "\n- ".join(loi))
    return bao_cao


def khoi_phuc_nguon(thu_muc, ma_list, nguon_run_id):
    """Đọc + kiểm. Trả (nguon, báo cáo kiểm)."""
    nguon = doc_nguon(thu_muc, ma_list)
    return nguon, kiem_nguon(nguon, nguon_run_id)


def tai_nguon_tu_drive(service, parent_id, ma_list, nguon_run_id, dich, *, fetch=None):
    """Tải `_PRIVATE.zip` và `_manifest.json` của Bảng 1 từ Drive (CHỈ ĐỌC: không tạo thư mục, không đổi quyền, không xóa) vào
    `dich/<mã>/`. Đường dẫn: <parent>/ViGuard-thuc-nghiem/<Bảng 1>/<B1-mã - mô tả>/<phiên nguồn>/. Kiểm MD5 nếu Drive có."""
    from benchmark_drive import FOLDER, _children, _fetch, _find

    fetch = fetch or _fetch

    def vao(folder, *names):
        for name in names:
            row = _find(service, folder, name)
            if row is None:
                raise FileNotFoundError(f"Không thấy {name!r} trên Drive (trong thư mục chứa kết quả Bảng 1).")
            if row["mimeType"] != FOLDER:
                raise ValueError(f"{name!r} trên Drive không phải thư mục.")
            folder = row["id"]
        return folder

    goc = vao(parent_id, tn.THU_MUC_GOC, tn.thu_muc_bang_ten(BANG_NGUON))
    dich = Path(dich)
    for ma in ma_list:
        folder = vao(goc, tn.duong_dan(BANG_NGUON, ma)[1], nguon_run_id)
        tep = {}
        for row in _children(service, folder):
            if row["name"] in tep:
                raise ValueError(f"Thư mục Drive của {ma} có hai tệp trùng tên {row['name']!r}.")
            tep[row["name"]] = row
        for hau in HAU_TO_NGUON:
            name = ten_nguon(ma, hau)
            if name not in tep:
                raise FileNotFoundError(f"Thiếu {name} trong phiên {nguon_run_id} trên Drive.")
            buffer = io.BytesIO()
            fetch(service, tep[name]["id"], buffer)
            data = buffer.getvalue()
            md5 = tep[name].get("md5Checksum")
            if md5 and hashlib.md5(data).hexdigest() != md5:
                raise OSError(f"Tải {name} về nhưng MD5 không khớp Drive.")
            target = dich / ma / name
            target.parent.mkdir(parents=True, exist_ok=True)
            temp = target.with_suffix(target.suffix + ".part")
            temp.write_bytes(data)
            temp.replace(target)
            print(f"Drive → {ma}/{name} ({len(data)} byte) ✓", flush=True)
    return dich


# --------------------------------------------------------------------------------------- Bảng 2

COT_B2 = ["Mã", "Phương án", "Số thực thể đáp án",
          "Che kín (số)", "Che kín", "Che kín KTC95 thấp", "Che kín KTC95 cao",
          "Lộ một phần (số)", "Lộ một phần",
          "Lộ hoàn toàn (số)", "Lộ hoàn toàn", "Lộ hoàn toàn KTC95 thấp", "Lộ hoàn toàn KTC95 cao",
          "Ký tự che thừa", "Ký tự ngoài đáp án", "Che thừa", "Che thừa KTC95 thấp", "Che thừa KTC95 cao",
          "Số tài liệu", "Tài liệu còn lộ hoàn toàn (số)", "Tài liệu còn lộ hoàn toàn",
          "Tài liệu còn lộ một phần hoặc hoàn toàn (số)", "Tài liệu còn lộ một phần hoặc hoàn toàn",
          "Dự đoán ngoài bộ nhãn đã tính", "Tổng dự đoán",
          "Trực tiếp: đáp án", "Trực tiếp: lộ hoàn toàn (số)", "Trực tiếp: lộ hoàn toàn",
          "Gián tiếp: đáp án", "Gián tiếp: lộ hoàn toàn (số)", "Gián tiếp: lộ hoàn toàn"]


def _tl(k, n):
    return k / n if n else None


def nhom_dinh_danh(records):
    """Lộ hoàn toàn theo nhóm định danh (M11), KHÔNG xét loại (che bởi dự đoán bất kỳ), và theo loại như M11 để đối chiếu."""
    out = {}
    for ten, kinds in kd.IDENTIFIER_GROUPS.items():
        che = mot = lo = 0
        for r in records:
            gold = [g for g in spans(r["gold"]) if g.type in kinds]
            if gold:
                p = protection(r["text"], gold, spans(r["pred"]))
                che, mot, lo = che + p["che_kin"], mot + p["lo_mot_phan"], lo + p["lo_hoan_toan"]
        n = che + mot + lo
        low, high = kd.wilson(lo, n)
        c = aggregate([counts(r, k) for r in records for k in kinds])
        out[ten] = {"loai": list(kinds), "dap_an": n, "che_kin": che, "lo_mot_phan": mot, "lo_hoan_toan": lo,
                    "ti_le_lo_hoan_toan": _tl(lo, n), "wilson95_thap": low, "wilson95_cao": high,
                    "theo_loai_nhu_M11": {"dap_an": c[2], "che_kin": c[4], "lo_mot_phan": c[5], "lo_hoan_toan": c[6],
                                          "ti_le_lo_hoan_toan": _tl(c[6], c[2])}}
    return out


def tinh_dong_b2(records, ten, phuong_an, bootstrap, seed):
    """Một dòng Bảng 2 từ các bản ghi (`pred` là mọi dự đoán thô của dòng, kể cả loại ngoài 14 mã)."""
    codes = set(NHAN_14)
    rows = [counts(r) for r in records]
    c = aggregate(rows)
    s = scores(c)
    n = c[2]
    ci = kd.strat_bootstrap(rows, [r["folder"] for r in records], bootstrap, seed,
                            [r.get("family", r["id"]) for r in records], keys=("che_kin", "lo_hoan_toan", "che_thua"))
    ngoai = {}
    for r in records:
        for p in r["pred"]:
            if p["type"] not in codes:
                ngoai[p["type"]] = ngoai.get(p["type"], 0) + 1
    tong_du_doan = sum(len(r["pred"]) for r in records)
    lo_het = sum(1 for row in rows if row[6] > 0)
    lo_mot = sum(1 for row in rows if row[5] + row[6] > 0)

    def khoang(key):
        return {"thap": ci[key]["low"], "cao": ci[key]["high"], "so_luot_hop_le": ci[key]["valid_draws"]}

    return {"ma": ten, "phuong_an": phuong_an, "n_dap_an": n,
            "che_kin": {"so": c[4], "ti_le": s["che_kin"], "ktc95": khoang("che_kin")},
            "lo_mot_phan": {"so": c[5], "ti_le": s["lo_mot_phan"]},
            "lo_hoan_toan": {"so": c[6], "ti_le": s["lo_hoan_toan"], "ktc95": khoang("lo_hoan_toan")},
            "che_thua": {"ky_tu_che_thua": c[7], "ky_tu_ngoai_dap_an": c[8], "ti_le": s["che_thua"], "ktc95": khoang("che_thua")},
            "tai_lieu_con_lo": {"n_tai_lieu": len(records), "n_tai_lieu_co_dap_an": sum(1 for row in rows if row[2] > 0),
                                "lo_hoan_toan": {"so": lo_het, "ti_le": _tl(lo_het, len(records))},
                                "lo_mot_phan_hoac_hoan_toan": {"so": lo_mot, "ti_le": _tl(lo_mot, len(records))}},
            "du_doan_ngoai_bo_nhan": {"tong": sum(ngoai.values()), "theo_loai": dict(sorted(ngoai.items())),
                                      "tong_du_doan": tong_du_doan},
            "nhom_dinh_danh": nhom_dinh_danh(records)}


def dong_csv_b2(d):
    ci = lambda k: [tn._so(d[k]["ktc95"]["thap"]), tn._so(d[k]["ktc95"]["cao"])]  # noqa: E731
    t, g = d["nhom_dinh_danh"]["truc_tiep"], d["nhom_dinh_danh"]["gian_tiep"]
    lo = d["tai_lieu_con_lo"]
    return ([d["ma"], d["phuong_an"], d["n_dap_an"], d["che_kin"]["so"], tn._so(d["che_kin"]["ti_le"])] + ci("che_kin")
            + [d["lo_mot_phan"]["so"], tn._so(d["lo_mot_phan"]["ti_le"]), d["lo_hoan_toan"]["so"],
               tn._so(d["lo_hoan_toan"]["ti_le"])] + ci("lo_hoan_toan")
            + [d["che_thua"]["ky_tu_che_thua"], d["che_thua"]["ky_tu_ngoai_dap_an"], tn._so(d["che_thua"]["ti_le"])] + ci("che_thua")
            + [lo["n_tai_lieu"], lo["lo_hoan_toan"]["so"], tn._so(lo["lo_hoan_toan"]["ti_le"]),
               lo["lo_mot_phan_hoac_hoan_toan"]["so"], tn._so(lo["lo_mot_phan_hoac_hoan_toan"]["ti_le"]),
               d["du_doan_ngoai_bo_nhan"]["tong"], d["du_doan_ngoai_bo_nhan"]["tong_du_doan"],
               t["dap_an"], t["lo_hoan_toan"], tn._so(t["ti_le_lo_hoan_toan"]),
               g["dap_an"], g["lo_hoan_toan"], tn._so(g["ti_le_lo_hoan_toan"])])


# --------------------------------------------------------------------------------------- Bảng 7

COT_B7_DAI = ["Mã", "Phương án", "Loại", "Tên loại", "Hỗ trợ theo cấu hình", "Support", "Số tài liệu có đáp án",
              "TP", "FP", "FN", "Precision", "Recall", "F1", "F2", "Recall KTC95 thấp", "Recall KTC95 cao",
              f"Mẫu nhỏ (support < {MIN_MAU})",
              "Che kín (mọi loại, số)", "Che kín (mọi loại)", "Lộ một phần (mọi loại, số)",
              "Lộ hoàn toàn (mọi loại, số)", "Lộ hoàn toàn (mọi loại)", "Ghi chú"]


def tinh_loai(records, loai, ten, phuong_an, ma_cau_hinh, bootstrap, seed):
    """Một dòng của bảng dài: loại `loai` trong cấu hình `ma_cau_hinh` (dòng phụ dùng cấu hình của mã gốc)."""
    folders = [r["folder"] for r in records]
    clusters = [r.get("family", r["id"]) for r in records]
    rows = [counts(r, loai) for r in records]
    c = aggregate(rows)
    s = scores(c)
    tp, support = s["tp"], s["dap_an"]
    ci = (kd.strat_bootstrap(rows, folders, bootstrap, seed, clusters, keys=("recall",))["recall"] if support
          else {"low": None, "high": None, "valid_draws": 0})
    che = mot = lo = 0
    for r in records:
        gold = [g for g in spans(r["gold"]) if g.type == loai]
        if gold:
            p = protection(r["text"], gold, spans(r["pred"]))          # MỌI dự đoán, không xét loại
            che, mot, lo = che + p["che_kin"], mot + p["lo_mot_phan"], lo + p["lo_hoan_toan"]
    state, can_cu = ho_tro(ma_cau_hinh, loai)
    ghi_chu = []
    if state == KHONG:
        ghi_chu.append("không hỗ trợ theo cấu hình")
    elif state == CHUA_XAC_DINH:
        ghi_chu.append("chưa xác định hỗ trợ")
    if 0 < support < MIN_MAU:
        ghi_chu.append("mẫu nhỏ")
    if support == 0:
        ghi_chu.append("support = 0")
    return {"ma": ten, "phuong_an": phuong_an, "ma_cau_hinh": ma_cau_hinh, "loai": loai, "ten_loai": TEN_LOAI[loai],
            "ho_tro": state, "can_cu_ho_tro": can_cu, "support": support,
            "n_tai_lieu_co_dap_an": sum(1 for row in rows if row[2] > 0),
            "tp": tp, "fp": s["du_doan"] - tp, "fn": support - tp,
            "precision": s["precision"], "recall": s["recall"], "f1": s["f1"], "f2": s["f2"],
            "recall_ktc95": {"thap": ci["low"], "cao": ci["high"], "so_luot_hop_le": ci["valid_draws"]},
            "mau_nho": 0 < support < MIN_MAU,
            "che_moi_loai": {"che_kin": che, "lo_mot_phan": mot, "lo_hoan_toan": lo,
                             "ti_le_che_kin": _tl(che, support), "ti_le_lo_hoan_toan": _tl(lo, support)},
            "ghi_chu": "; ".join(ghi_chu)}


def dong_csv_b7(d):
    return [d["ma"], d["phuong_an"], d["loai"], d["ten_loai"], TEN_TRANG_THAI[d["ho_tro"]], d["support"],
            d["n_tai_lieu_co_dap_an"], d["tp"], d["fp"], d["fn"], tn._so(d["precision"]), tn._so(d["recall"]), tn._so(d["f1"]),
            tn._so(d["f2"]), tn._so(d["recall_ktc95"]["thap"]), tn._so(d["recall_ktc95"]["cao"]),
            "có" if d["mau_nho"] else "không", d["che_moi_loai"]["che_kin"], tn._so(d["che_moi_loai"]["ti_le_che_kin"]),
            d["che_moi_loai"]["lo_mot_phan"], d["che_moi_loai"]["lo_hoan_toan"], tn._so(d["che_moi_loai"]["ti_le_lo_hoan_toan"]),
            d["ghi_chu"]]


def o_ma_tran(d):
    """Ô ma trận Recall: số đo (3 chữ số), N/A khi support = 0, gắn * khi không hỗ trợ theo cấu hình, † khi chưa xác định."""
    if d["support"] == 0 or d["recall"] is None:
        return tn.KY_HIEU_KHONG_AP_DUNG
    return f"{d['recall']:.3f}" + {CO: "", KHONG: "*", CHUA_XAC_DINH: "†"}[d["ho_tro"]]


# --------------------------------------------------------------------------------------- tính cho một mã

def _manifest_ma(settings, nguon_ma, kiem, bang, ma, extra):
    nm = nguon_ma["manifest"]
    return {
        "schema": 1, "ma": tn.ma_day_du(bang, ma), "phuong_an": tn.mo_ta(bang, ma), "bang": bang,
        "run_id": settings.get("run_id", RUN_ID_NGUON), "nguon_run_id": settings.get("nguon_run_id", RUN_ID_NGUON),
        "tao_luc_utc": datetime.now(timezone.utc).isoformat(),
        "nguon": {"ma": nm.get("ma"), "du_doan_private_zip": nguon_ma["zip_name"], "du_doan_private_zip_sha256": nguon_ma["zip_sha256"],
                  "manifest_sha256": nguon_ma["manifest_sha256"], "du_doan_sha256": nm.get("du_doan_sha256"),
                  "payload_sha256": nm.get("payload_sha256"), "lock": nm.get("lock"), "nhan_sha256": nm.get("nhan_sha256"),
                  "kiem_ke": nm.get("kiem_ke"), "khoa_engine": nm.get("khoa_engine"), "cau_hinh": nm.get("cau_hinh"),
                  "policy": nm.get("policy"), "dinh_nghia_ma": nm.get("dinh_nghia"), "chuan_hoa_chung": nm.get("chuan_hoa_chung"),
                  "tham_so": nm.get("tham_so"), "thiet_bi": nm.get("thiet_bi")},
        "kiem_tra": {"ket_luan": kiem["ket_luan"], "ma": kiem["ma"][ma], "giua_cac_ma": kiem["giua_cac_ma"],
                     "canh_bao": kiem["canh_bao"]},
        "payload_sha256": settings.get("payload_sha256"),
        "khoa_engine_khi_dung_notebook": settings.get("engine_lock_tong"),
        "khoa_engine_nguon_trung_notebook": (settings.get("engine_lock_tong") == kiem["giua_cac_ma"]["khoa_engine_tong"]
                                             if settings.get("engine_lock_tong") else None),
        "tham_so": {"bootstrap": settings["bootstrap"], "seed": settings["seed"]},
        "thiet_bi": {"python": platform.python_version(), "he_dieu_hanh": platform.system(), "dung_mo_hinh": False,
                     "dung_gpu": False, "thu_vien": tn._phien_ban("numpy")},
        **extra}


def _ghi_ma(settings, bang, ma, ket_qua_json, header, rows, manifest):
    out = tn.thu_muc_ket_qua(settings["run_dir"], bang, ma)
    out.mkdir(parents=True, exist_ok=True)
    write_json(out / tn.ten_tep(bang, ma, "_ket-qua.json"), ket_qua_json)
    tn._ghi_csv(out / tn.ten_tep(bang, ma, "_ket-qua.csv"), header, rows)
    write_json(out / tn.ten_tep(bang, ma, "_manifest.json"), manifest)
    return out


def tinh_b2_ma(settings, nguon, kiem, ma):
    bang = 2
    records = sorted(nguon[ma]["records"], key=lambda r: r["id"])
    boot, seed = settings["bootstrap"], settings["seed"]
    chinh = tinh_dong_b2(records, tn.ma_day_du(bang, ma), tn.mo_ta(bang, ma), boot, seed)
    phu = []
    for nhan, recs in dong_phu_tu_nguon(ma, records):
        ten = f"B{bang}-C_mac_dinh" if nhan == "C_mac_dinh" else f"{tn.ma_day_du(bang, ma)} {nhan}"
        phu.append(tinh_dong_b2(recs, ten, f"{tn.mo_ta(bang, ma)} · {tn.TEN_DONG_PHU[nhan]}", boot, seed))
    ket_qua = {"schema": 1, "ma": tn.ma_day_du(bang, ma), "phuong_an": tn.mo_ta(bang, ma), "bang": bang,
               "run_id": settings.get("run_id", RUN_ID_NGUON), "nguon_run_id": settings.get("nguon_run_id", RUN_ID_NGUON),
               "dinh_nghia_chi_so": DINH_NGHIA_B2, "chua_do": CHUA_DO_B2,
               "n_tai_lieu": len(records), "n_thuc_the_dap_an": chinh["n_dap_an"],
               "n_ho_mau": len({r.get("family", r["id"]) for r in records}),
               "ktc95_cach_tinh": f"bootstrap phân tầng theo nguồn, lấy mẫu theo họ mẫu, {boot} lượt, seed {seed}",
               "dong_chinh": chinh, "dong_phu": phu,
               "ghi_chu": "Dữ liệu đã dùng ở đợt kiểm định 10/12: số là thăm dò, không phải CK07g."}
    manifest = _manifest_ma(settings, nguon[ma], kiem, bang, ma,
                            {"dinh_nghia_chi_so": DINH_NGHIA_B2, "chua_do": CHUA_DO_B2})
    out = _ghi_ma(settings, bang, ma, ket_qua, COT_B2, [dong_csv_b2(d) for d in [chinh] + phu], manifest)
    print(f"{chinh['ma']} · {chinh['phuong_an']}: che kín {tn._so(chinh['che_kin']['ti_le'])} "
          f"({tn._so(chinh['che_kin']['ktc95']['thap'])}–{tn._so(chinh['che_kin']['ktc95']['cao'])}), "
          f"lộ hoàn toàn {chinh['lo_hoan_toan']['so']}/{chinh['n_dap_an']} = {tn._so(chinh['lo_hoan_toan']['ti_le'])}, "
          f"che thừa {tn._so(chinh['che_thua']['ti_le'])}, tài liệu còn lộ {chinh['tai_lieu_con_lo']['lo_hoan_toan']['so']}/"
          f"{len(records)}, dự đoán ngoài bộ nhãn {chinh['du_doan_ngoai_bo_nhan']['tong']}", flush=True)
    return ket_qua, out


def tinh_b7_ma(settings, nguon, kiem, ma):
    bang = 7
    records = sorted(nguon[ma]["records"], key=lambda r: r["id"])
    boot, seed = settings["bootstrap"], settings["seed"]
    dong_chinh = [tinh_loai(records, loai, tn.ma_day_du(bang, ma), tn.mo_ta(bang, ma), ma, boot, seed) for loai in NHAN_14]
    dong_phu = []
    for nhan, recs in dong_phu_tu_nguon(ma, records):
        if nhan == "C_mac_dinh":
            continue                                    # Bảng 7 chỉ có (b), (c) làm dòng phụ
        dong_phu += [tinh_loai(recs, loai, f"{tn.ma_day_du(bang, ma)} {nhan}", f"{tn.mo_ta(bang, ma)} · {tn.TEN_DONG_PHU[nhan]}",
                               ma, boot, seed) for loai in NHAN_14]
    tong_gold = sum(len(r["gold"]) for r in records)
    tong_support = sum(d["support"] for d in dong_chinh)
    if tong_support != tong_gold:
        raise KiemTraLoi(f"{ma}: tổng support theo 14 loại ({tong_support}) khác tổng đáp án ({tong_gold}): có loại ngoài 14 mã.")
    ket_qua = {"schema": 1, "ma": tn.ma_day_du(bang, ma), "phuong_an": tn.mo_ta(bang, ma), "bang": bang,
               "run_id": settings.get("run_id", RUN_ID_NGUON), "nguon_run_id": settings.get("nguon_run_id", RUN_ID_NGUON),
               "dinh_nghia_chi_so": DINH_NGHIA_B7, "chua_do": CHUA_DO_B7, "n_tai_lieu": len(records),
               "n_thuc_the_dap_an": tong_gold, "n_ho_mau": len({r.get("family", r["id"]) for r in records}),
               "ktc95_cach_tinh": f"bootstrap phân tầng theo nguồn, lấy mẫu theo họ mẫu, {boot} lượt, seed {seed}",
               "tong_theo_loai": {"tp": sum(d["tp"] for d in dong_chinh), "fp": sum(d["fp"] for d in dong_chinh),
                                  "fn": sum(d["fn"] for d in dong_chinh),
                                  "ghi_chu": "tổng 14 loại; phải bằng TP/FP/FN của B1-<mã> (dự đoán ngoài 14 mã bị bỏ khi chấm)"},
               "dong_chinh": dong_chinh, "dong_phu": dong_phu,
               "ghi_chu": "Dữ liệu đã dùng ở đợt kiểm định 10/12: số là thăm dò, không phải CK07g."}
    manifest = _manifest_ma(settings, nguon[ma], kiem, bang, ma,
                            {"dinh_nghia_chi_so": DINH_NGHIA_B7, "chua_do": CHUA_DO_B7,
                             "ho_tro": bang_ho_tro([ma])[ma], "support_theo_loai": {d["loai"]: d["support"] for d in dong_chinh}})
    out = _ghi_ma(settings, bang, ma, ket_qua, COT_B7_DAI, [dong_csv_b7(d) for d in dong_chinh + dong_phu], manifest)
    thieu = [d["loai"] for d in dong_chinh if d["support"] == 0]
    print(f"{ket_qua['ma']} · {ket_qua['phuong_an']}: {tong_support} thực thể đáp án / 14 loại, TP {ket_qua['tong_theo_loai']['tp']} "
          f"FP {ket_qua['tong_theo_loai']['fp']} FN {ket_qua['tong_theo_loai']['fn']}; loại không hỗ trợ: "
          f"{sum(1 for d in dong_chinh if d['ho_tro'] == KHONG)}; support 0: {thieu or 'không'}", flush=True)
    return ket_qua, out


# --------------------------------------------------------------------------------------- tổng hợp cấp bảng, zip

def ten_tong(bang, run_id, ten, duoi):
    return f"B{bang}_{ten}_{run_id}{duoi}"


def _doc_ket_qua(run, bang, ma):
    path = tn.thu_muc_ket_qua(run, bang, ma) / tn.ten_tep(bang, ma, "_ket-qua.json")
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def tong_hop_b2(settings):
    bang, run, run_id = 2, Path(settings["run_dir"]), settings.get("run_id", RUN_ID_NGUON)
    dong, dong_csv_ = [], []
    cot = COT_B2 + ["Trạng thái"]
    for ma in tn.THU_TU_BANG1:
        kq = _doc_ket_qua(run, bang, ma) if ma not in tn.CHO_CHOT else None
        if ma in tn.CHO_CHOT:
            dong.append({"ma": tn.ma_day_du(bang, ma), "phuong_an": tn.mo_ta(bang, ma), "trang_thai": tn.KY_HIEU_KHONG_AP_DUNG,
                         "ghi_chu": tn.THONG_BAO_CHO_CHOT})
            dong_csv_.append([tn.ma_day_du(bang, ma), tn.mo_ta(bang, ma)] + [tn.KY_HIEU_KHONG_AP_DUNG] * (len(COT_B2) - 2)
                             + [tn.KY_HIEU_KHONG_AP_DUNG])
        elif kq is None:
            dong.append({"ma": tn.ma_day_du(bang, ma), "phuong_an": tn.mo_ta(bang, ma), "trang_thai": tn.KY_HIEU_CHUA_DO})
            dong_csv_.append([tn.ma_day_du(bang, ma), tn.mo_ta(bang, ma)] + [tn.KY_HIEU_CHUA_DO] * (len(COT_B2) - 2)
                             + [tn.KY_HIEU_CHUA_DO])
        else:
            dong.append({**kq["dong_chinh"], "trang_thai": "đã đo", "dong_phu": kq["dong_phu"]})
            dong_csv_.append(dong_csv_b2(kq["dong_chinh"]) + ["đã đo"])
    folder = tn.thu_muc_tong_hop(run, bang)
    folder.mkdir(parents=True, exist_ok=True)
    tong = {"schema": 1, "bang": bang, "ten_bang": tn.BANG[bang][0], "run_id": run_id,
            "nguon_run_id": settings.get("nguon_run_id", RUN_ID_NGUON), "tao_luc_utc": datetime.now(timezone.utc).isoformat(),
            "cot": cot, "ky_hieu": {tn.KY_HIEU_KHONG_AP_DUNG: "không áp dụng (F, I chờ trưởng nhóm chốt)",
                                    tn.KY_HIEU_CHUA_DO: "chưa có kết quả trong phiên này (không phải 0)"},
            "dinh_nghia_chi_so": DINH_NGHIA_B2, "chua_do": CHUA_DO_B2, "dong": dong,
            "ghi_chu": "Dữ liệu đã dùng ở đợt kiểm định 10/12: số là thăm dò, không phải CK07g. Chưa có kiểm định cặp giữa các mã."}
    write_json(folder / ten_tong(bang, run_id, "tong-hop", ".json"), tong)
    tn._ghi_csv(folder / ten_tong(bang, run_id, "tong-hop", ".csv"), cot, dong_csv_)
    return tong


def ma_tran_b7(settings):
    """(hàng ma trận, bảng dài) từ kết quả từng mã đã có trên đĩa."""
    bang, run = 7, Path(settings["run_dir"])
    co = {ma: _doc_ket_qua(run, bang, ma) for ma in tn.THU_TU_BANG1 if ma not in tn.CHO_CHOT}
    tham_chieu = next((kq for kq in co.values() if kq is not None), None)
    hang = []
    for loai in NHAN_14:
        support = None
        o = {}
        for ma in tn.THU_TU_BANG1:
            if ma in tn.CHO_CHOT:
                o[ma] = tn.KY_HIEU_KHONG_AP_DUNG
            elif co[ma] is None:
                o[ma] = tn.KY_HIEU_CHUA_DO
            else:
                d = next(x for x in co[ma]["dong_chinh"] if x["loai"] == loai)
                if support is not None and d["support"] != support:
                    raise KiemTraLoi(f"Support của {loai} khác nhau giữa các mã ({support} và {d['support']}).")
                support = d["support"]
                o[ma] = o_ma_tran(d)
        hang.append({"loai": loai, "ten_loai": TEN_LOAI[loai], "support": support, "recall": o})
    dai = [d for ma in tn.THU_TU_BANG1 if co.get(ma) for d in co[ma]["dong_chinh"] + co[ma]["dong_phu"]]
    return hang, dai, tham_chieu


def tong_hop_b7(settings):
    bang, run, run_id = 7, Path(settings["run_dir"]), settings.get("run_id", RUN_ID_NGUON)
    hang, dai, tham_chieu = ma_tran_b7(settings)
    cot_ma_tran = ["Loại", "Support"] + [TEN_COT_MA_TRAN.get(ma, ma) for ma in tn.THU_TU_BANG1]
    rows = [[h["ten_loai"], tn.KY_HIEU_CHUA_DO if h["support"] is None else h["support"]] + [h["recall"][ma] for ma in tn.THU_TU_BANG1]
            for h in hang]
    folder = tn.thu_muc_tong_hop(run, bang)
    folder.mkdir(parents=True, exist_ok=True)
    tn._ghi_csv(folder / ten_tong(bang, run_id, "ma-tran-recall", ".csv"), cot_ma_tran, rows)
    tn._ghi_csv(folder / ten_tong(bang, run_id, "bang-dai", ".csv"), COT_B7_DAI, [dong_csv_b7(d) for d in dai])
    tong = {"schema": 1, "bang": bang, "ten_bang": tn.BANG[bang][0], "run_id": run_id,
            "nguon_run_id": settings.get("nguon_run_id", RUN_ID_NGUON), "tao_luc_utc": datetime.now(timezone.utc).isoformat(),
            "cot_ma_tran": cot_ma_tran, "ma_tran_recall": hang,
            "ky_hieu": {tn.KY_HIEU_KHONG_AP_DUNG: "support = 0 (Recall không xác định), hoặc F, I chờ trưởng nhóm chốt",
                        tn.KY_HIEU_CHUA_DO: "chưa có kết quả trong phiên này (không phải 0)",
                        "*": "loại KHÔNG hỗ trợ theo cấu hình (HO_TRO): số đo vẫn ghi",
                        "†": "chưa xác định hỗ trợ"},
            "ho_tro": bang_ho_tro(), "dinh_nghia_chi_so": DINH_NGHIA_B7, "chua_do": CHUA_DO_B7,
            "bang_dai": dai,
            "ghi_chu": "Dữ liệu đã dùng ở đợt kiểm định 10/12: số là thăm dò, không phải CK07g. Chưa có kiểm định cặp giữa các mã."}
    write_json(folder / ten_tong(bang, run_id, "bang-dai", ".json"), tong)
    return tong


def tep_tong_hop(bang, run_id):
    if bang == 2:
        return [ten_tong(2, run_id, "tong-hop", ".csv"), ten_tong(2, run_id, "tong-hop", ".json")]
    return [ten_tong(7, run_id, "ma-tran-recall", ".csv"), ten_tong(7, run_id, "bang-dai", ".csv"),
            ten_tong(7, run_id, "bang-dai", ".json")]


def ten_zip(bang, run_id):
    return f"B{bang}_ket-qua_{run_id}.zip"


def tao_zip(settings, bang):
    """Zip mọi tệp không PRIVATE xếp sẵn đúng cây `Bảng n - .../B<n>-<mã> - <mô tả>/ket-qua/...` + tệp tổng hợp ở gốc thư mục bảng."""
    run, run_id = Path(settings["run_dir"]), settings.get("run_id", RUN_ID_NGUON)
    folder = tn.thu_muc_tong_hop(run, bang)
    zip_path = folder / ten_zip(bang, run_id)
    bang_dir = tn.thu_muc_bang_ten(bang)
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in tep_tong_hop(bang, run_id):
            archive.write(folder / name, f"{bang_dir}/{name}")
        for ma in tn.THU_TU_BANG1:
            src = tn.thu_muc_ket_qua(run, bang, ma)
            if ma in tn.CHO_CHOT or not src.is_dir():
                continue
            for path in sorted(src.iterdir()):
                if path.is_file() and "PRIVATE" not in path.name:
                    archive.write(path, f"{bang_dir}/{tn.duong_dan(bang, ma)[1]}/{tn.THU_MUC_KET_QUA}/{path.name}")
    return zip_path


# --------------------------------------------------------------------------------------- điều phối

def ma_hop_le(ma_list):
    """Bỏ F, I (chờ chốt), sắp theo thứ tự chạy, kiểm mã có trong Bảng 1."""
    for ma in ma_list:
        tn.mo_ta(BANG_NGUON, ma)
    if any(m in tn.CHO_CHOT for m in ma_list):
        print(tn.THONG_BAO_CHO_CHOT + " (bỏ qua, không tạo tệp).", flush=True)
    return [m for m in tn._thu_tu(ma_list) if m not in tn.CHO_CHOT]


def kiem(settings):
    """Đọc nguồn và kiểm; ghi `kiem_tra_nguon.json` (không có chữ tài liệu). Trả (nguon, báo cáo)."""
    ma_list = ma_hop_le(settings["ma_list"])
    nguon, bao_cao = khoi_phuc_nguon(settings["nguon_dir"], ma_list, settings.get("nguon_run_id", RUN_ID_NGUON))
    run = Path(settings["run_dir"])
    run.mkdir(parents=True, exist_ok=True)
    write_json(run / f"kiem_tra_nguon_b{settings.get('bang', '')}.json", bao_cao)
    g = bao_cao["giua_cac_ma"]
    print(f"KIỂM NGUỒN QUA: {len(ma_list)} mã ({', '.join(ma_list)}), {bao_cao['so_tai_lieu']} tài liệu, phiên nguồn "
          f"{bao_cao['nguon_run_id']}.", flush=True)
    print("  du_doan_sha256 tính lại khớp manifest:", all(v["du_doan_sha256"]["khop"] for v in bao_cao["ma"].values()), flush=True)
    print("  cùng tập id / băm văn bản / băm đáp án / nguồn-họ mẫu:", g["tap_id"], g["bam_van_ban"], g["bam_dap_an"],
          g["bam_folder_family"], flush=True)
    print("  trường manifest đã so giữa các mã:", ", ".join(g["truong_da_so"]), flush=True)
    if g["truong_khong_co_trong_manifest"]:
        print("  trường manifest KHÔNG có (không so):", ", ".join(g["truong_khong_co_trong_manifest"]), flush=True)
    for w in bao_cao["canh_bao"]:
        print("  CẢNH BÁO:", w, flush=True)
    return nguon, bao_cao


def tinh(settings, bang=None):
    """Kiểm rồi tính Bảng 2 hoặc 7 cho mọi mã trong `ma_list`; ghi tệp từng mã, tệp tổng hợp và zip. Trả (tổng hợp, đường dẫn zip)."""
    bang = bang or settings["bang"]
    if bang not in (2, 7):
        raise KeyError(f"Mô-đun này chỉ tính Bảng 2 và Bảng 7 (không phải Bảng {bang}).")
    settings = {**settings, "bang": bang}
    nguon, bao_cao = kiem(settings)
    for ma in nguon:
        (tinh_b2_ma if bang == 2 else tinh_b7_ma)(settings, nguon, bao_cao, ma)
    tong = (tong_hop_b2 if bang == 2 else tong_hop_b7)(settings)
    zip_path = tao_zip(settings, bang)
    print("Tổng hợp:", ", ".join(tep_tong_hop(bang, settings.get("run_id", RUN_ID_NGUON))), flush=True)
    print("Zip kết quả (không có PRIVATE):", zip_path, flush=True)
    if bang == 7:
        print(f"{' | '.join(tong['cot_ma_tran'])}", flush=True)
        for h in tong["ma_tran_recall"]:
            print(" | ".join([h["ten_loai"], str(h["support"])] + [h["recall"][m] for m in tn.THU_TU_BANG1]), flush=True)
        print("* = loại không hỗ trợ theo cấu hình; † = chưa xác định; N/A = support 0 hoặc chờ chốt.", flush=True)
    return tong, zip_path


# --------------------------------------------------------------------------------------- Drive (lưu)

def luu_drive_b2_b7(service, parent_id, bang, ma_list, run_id, run_dir, *, media_factory=None):
    """Một lần đăng nhập: mỗi mã đã có kết quả lên `<parent>/ViGuard-thuc-nghiem/<bảng>/<B<n>-mã - mô tả>/<run_id>/` (ba tệp, không
    có PRIVATE); tệp tổng hợp và zip lên `.../<bảng>/<run_id>/`. Kiểm MD5. Chỉ thêm/cập nhật tệp cùng tên, không xóa, không đổi quyền."""
    from benchmark_drive import ensure_folder

    media_factory = tn._media(media_factory)
    tn._kiem_cha(service, parent_id)
    run = Path(run_dir)
    receipts, bo_qua = {}, []
    for ma in [m for m in tn._thu_tu(ma_list) if m not in tn.CHO_CHOT]:
        src = tn.thu_muc_ket_qua(run, bang, ma)
        files = [src / tn.ten_tep(bang, ma, h) for h in ("_ket-qua.json", "_ket-qua.csv", "_manifest.json")]
        if not all(f.is_file() for f in files):
            bo_qua.append(ma)
            print(f"{ma}: chưa có kết quả, không tải.", flush=True)
            continue
        bang_dir, ma_dir = tn.duong_dan(bang, ma)
        folder = parent_id
        for name in (tn.THU_MUC_GOC, bang_dir, ma_dir, run_id):
            folder = ensure_folder(service, folder, name)
        receipts[ma] = {"folder_id": folder, "url": f"https://drive.google.com/drive/folders/{folder}",
                        "path": "/".join((tn.THU_MUC_GOC, bang_dir, ma_dir, run_id)),
                        "files": tn._tai_len(service, folder, files, media_factory)}
    folder_bang = tn.thu_muc_tong_hop(run, bang)
    files = [folder_bang / n for n in tep_tong_hop(bang, run_id)] + [folder_bang / ten_zip(bang, run_id)]
    absent = [f.name for f in files if not f.is_file()]
    if absent:
        raise FileNotFoundError("Chưa có tệp tổng hợp: " + ", ".join(absent) + ". Chạy bước tính trước.")
    bang_dir = tn.thu_muc_bang_ten(bang)
    folder = parent_id
    for name in (tn.THU_MUC_GOC, bang_dir, run_id):
        folder = ensure_folder(service, folder, name)
    tong = {"folder_id": folder, "url": f"https://drive.google.com/drive/folders/{folder}",
            "path": "/".join((tn.THU_MUC_GOC, bang_dir, run_id)), "files": tn._tai_len(service, folder, files, media_factory)}
    return {"ma": receipts, "bo_qua": bo_qua, "tong_hop": tong}


# --------------------------------------------------------------------------------------- CLI

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("step", choices=["kiem", "tinh"])
    ap.add_argument("--settings", type=Path, required=True)
    ap.add_argument("--bang", type=int, choices=[2, 7])
    args = ap.parse_args(argv)
    settings = json.loads(args.settings.read_text(encoding="utf-8"))
    if args.bang:
        settings["bang"] = args.bang
    try:
        kiem(settings) if args.step == "kiem" else tinh(settings)
    except Exception as error:  # noqa: BLE001
        log = Path(settings.get("work", ".")) / "private_last_error.txt"
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text(traceback.format_exc(), encoding="utf-8")
        shown = isinstance(error, (KiemTraLoi, ValueError, FileNotFoundError, KeyError))
        print("DỪNG:", type(error).__name__, "·", error if shown else "", flush=True)
        print("Chi tiết kỹ thuật ở", log, "(không gửi log dữ liệu cho agent; chỉ báo tên bước và loại lỗi).", flush=True)
        return 1
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
