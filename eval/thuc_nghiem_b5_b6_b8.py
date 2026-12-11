"""Bảng 5 (ma trận từng thực thể), Bảng 6 (trước và sau luật), Bảng 8 (bổ trợ và phần còn thiếu): dùng lại dự đoán Bảng 1.

KHÔNG chạy mô hình, không GPU. Nguồn là `B1-<mã>_du-doan_PRIVATE.zip` + `B1-<mã>_manifest.json` của Bảng 1 (từ Drive, chỉ đọc, hoặc từ
một thư mục trên máy); khôi phục và KIỂM nguồn bằng đúng hàm của `thuc_nghiem_b2_b7` (sai thì dừng, chưa tính gì). Mỗi thực thể đáp án
được gán một trạng thái với từng mã:
    OK     đúng đầu, cuối, loại (ghép một-một);
    N/S    loại đáp án không được cấu hình hỗ trợ (HO_TRO khai tĩnh của Bảng 7), vẫn là FN;
    LABEL  có dự đoán chưa ghép cùng đầu cùng cuối nhưng khác loại;
    PART   có dự đoán chưa ghép chồng lên đáp án (sai biên);
    MISS   không có dự đoán chưa ghép nào chồng.
Cột che (KIN / MOT_PHAN / LO) tính không xét loại, trên mọi dự đoán thô, đúng như `metrics.protection`.
Chỉ dùng thư viện chuẩn (và các mô-đun eval sẵn có): chạy được bằng Python của kernel Colab.

Dùng:
    python eval/thuc_nghiem_b5_b6_b8.py kiem --settings s.json --bang 5
    python eval/thuc_nghiem_b5_b6_b8.py tinh --settings s.json --bang 6
Tệp công khai chỉ có mã ẩn danh (T01, N1, F01), vị trí ký tự, loại, điểm, nguồn, cờ; KHÔNG có chữ tài liệu, chữ thực thể hay id/folder/family
gốc. Ánh xạ mã ẩn danh → id gốc và chữ của thực thể nằm ở `B<n>_bang-chung_<RUN_ID>_PRIVATE.csv` (chỉ lên Drive, không vào zip).
"""
from __future__ import annotations

import argparse
import json
import platform
import sys
import traceback
import zipfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT / "eval"))

import thuc_nghiem as tn  # noqa: E402
import thuc_nghiem_b2_b7 as tb  # noqa: E402
from benchmark_session import write_json  # noqa: E402
from benchmark_stats import aggregate, counts  # noqa: E402

KiemTraLoi = tb.KiemTraLoi
CAC_BANG = (5, 6, 8)
OK, NS, LABEL, PART, MISS = "OK", "N/S", "LABEL", "PART", "MISS"
TRANG_THAI = (OK, PART, LABEL, MISS, NS)
KIN, MOT_PHAN, LO = "KIN", "MOT_PHAN", "LO"
CHE = (KIN, MOT_PHAN, LO)
NGOAI = "NGOAI_BO_NHAN"
FP_LOAI = ("LABEL", "PART", "FP_THUAN")
KHONG_CO = "—"
NA = tn.KY_HIEU_KHONG_AP_DUNG

MA_B5 = ("A", "B", "C")
MA_NGUON = {5: MA_B5, 6: tb.MA_MAC_DINH, 8: tb.MA_MAC_DINH}
# Mã kết quả (thư mục mã của bảng) chạy được; mã chờ chốt không ghi thư mục.
MA_KET_QUA = {5: ("A", "B", "C"), 6: ("A-D", "B-E", "G-Hp"), 8: ("AB", "G-Hp", "Hp-sot")}
MA_CHO_CHOT = {5: (), 6: ("C-F", "Hp-I"), 8: ("Hp-I",)}
CHUYEN_B6 = {"A-D": ("A", "D"), "B-E": ("B", "E"), "G-Hp": ("G", "Hp")}
THU_TU_B6_TOM_TAT = ("A-D", "B-E", "C-F", "G-Hp", "Hp-I")
CAC_MA_KHAC_DUNG = ("R", "A", "B", "C", "D", "E", "G")


def ma_can(bang):
    """Các mã của Bảng 1 phải tải và kiểm (B5: A, B, C; B6, B8: R A B C D E G Hp)."""
    if bang not in CAC_BANG:
        raise KeyError(f"Mô-đun này chỉ tính Bảng 5, 6 và 8 (không phải Bảng {bang}).")
    return list(MA_NGUON[bang])


# --------------------------------------------------------------------------------------- định nghĩa (ghi nguyên văn)

DINH_NGHIA_TRANG_THAI = {
    "chung": ("Mọi dự đoán của một mã lấy từ bản ghi đã lưu của Bảng 1 (không chạy lại). `nhan_dien` = dự đoán thuộc 14 mã nhãn đánh giá "
              "(đúng như Bảng 1 chấm); `tho` = mọi dự đoán, kể cả loại ngoài 14 mã (đúng như Bảng 2). D, Hp: chỉ phần tự che (`pred`), "
              "không gộp chỗ cần duyệt; `suspects` của Hp chỉ dùng ở Bảng 8 (cột `trong_can_duyet`)."),
    "ghep": ("Ghép một-một khớp chặt (đúng đầu, cuối, loại) giữa đáp án và `nhan_dien`; đáp án duyệt theo thứ tự (start, end, type); "
             "nhiều dự đoán trùng khoảng thì dự đoán điểm cao hơn được ghép trước."),
    OK: "có dự đoán ghép khớp chặt.",
    NS: ("loại của đáp án không được cấu hình hỗ trợ (`HO_TRO`, khai tĩnh trong thuc_nghiem_b2_b7.py, không suy từ kết quả); vẫn là FN. "
         "Cột `chi_tiet` ghi trạng thái nền (xét như thể loại được hỗ trợ): `nen=MISS`, `nen=PART:<dạng>`, `nen=LABEL:<loại>`. "
         "Nếu loại không hỗ trợ mà vẫn OK thì giữ OK và đếm vào `ho_tro_mau_thuan`. `chua_xac_dinh` coi như được hỗ trợ."),
    LABEL: ("có dự đoán CHƯA ghép trong `nhan_dien` cùng đầu, cùng cuối, khác loại; `chi_tiet` = loại của dự đoán đó. "
            "Là FN cho đáp án và FP cho dự đoán (theo khớp chặt)."),
    PART: ("có dự đoán chưa ghép trong `nhan_dien` chồng ≥ 1 ký tự với đáp án (mọi loại, chưa phải LABEL). `chi_tiet` = một trong "
           "`thieu` (mọi dự đoán chồng nằm trong đáp án), `rong` (có dự đoán phủ trọn đáp án nhưng rộng hơn), `lech` (còn lại), "
           "kèm `cung_loai` hoặc `khac_loai` theo dự đoán chồng nhiều ký tự nhất (hòa thì dự đoán đứng trước)."),
    MISS: "không có dự đoán chưa ghép nào chồng lên đáp án.",
    "che": ("KIN / MOT_PHAN / LO: mọi / một số / không ký tự nào (trừ khoảng trắng) của đáp án nằm trong vùng bị che bởi một dự đoán "
            "BẤT KỲ trong `tho`, không xét loại (như metrics.protection)."),
    "truy_vet": ("`du_doan_*` là dự đoán liên quan: dự đoán ghép (OK), dự đoán cùng khoảng (LABEL), dự đoán chồng nhiều ký tự nhất "
                 "(PART hoặc trạng thái nền của N/S); trống nếu không có. `du_doan_id` chỉ có khi đó là dự đoán chưa ghép "
                 "(tra chữ ở tệp bằng chứng PRIVATE)."),
}
DINH_NGHIA_FP = {
    "chua_ghep": "Mọi dự đoán của mã không ghép được: một dòng với vị trí, loại, điểm, nguồn, cờ và `quan_he`.",
    "LABEL": "`LABEL <entity_id>`: cùng khoảng với một đáp án, khác loại (ưu tiên đáp án chưa OK).",
    "PART": "`PART <entity_id>`: chồng một đáp án (nhiều đáp án thì đáp án chồng nhiều ký tự nhất).",
    "FP_THUAN": "không chồng đáp án nào.",
    NGOAI: ("dự đoán có loại ngoài 14 mã nhãn: dòng riêng, KHÔNG tính FP chặt (như Bảng 1), vẫn tính vào che. "
            "`trang_thai` = NGOAI_BO_NHAN."),
}
DINH_NGHIA_ANH_DANH = (
    "`doc_key` T01… theo thứ tự id tài liệu đã sắp; `nguon_an` N1… theo thứ tự folder đã sắp; `ho_an` F01… theo thứ tự họ mẫu đã sắp. "
    "`entity_id` = `<doc_key>-e<số thứ tự 3 chữ số theo (start, end, type)>`; dự đoán chưa ghép `<doc_key>-<mã>-p<3 chữ số>`; dòng FP "
    "gộp nhiều mã `<doc_key>-n<3 chữ số>` theo (start, end, type) (chỉ có nghĩa trong cùng một bảng).")
DOI_CHUNG_AM = "không có nhãn đối chứng âm; mọi dự đoán chưa ghép đã liệt kê"
CHUA_RULE_ID = ("chưa truy vết được rule_id: dự đoán đã lưu không có mã luật; dùng `nguon` + `co` của dự đoán thay "
                "(truy vết luật cần sửa engine, thuộc Bảng 4).")
NGUYEN_NHAN_HP_SOT = {
    "khong_ho_tro": "N/S: loại đáp án không được cấu hình hỗ trợ.",
    "sai_loai": "LABEL: có dự đoán cùng khoảng nhưng khác loại.",
    "sai_bien_thieu": "PART/thieu: dự đoán chồng nằm trong đáp án (che thiếu).",
    "sai_bien_rong": "PART/rong: có dự đoán phủ trọn đáp án nhưng rộng hơn.",
    "sai_bien_lech": "PART/lech: dự đoán chồng lệch một phía.",
    "bo_sot_co_nguon_bat": "MISS nhưng R, A hoặc B có OK: nguồn bắt được mà kết quả lai không giữ.",
    "bo_sot_moi_nguon": "MISS và không nguồn nào (R, A, B) có OK.",
}
GHI_CHU_NGUYEN_NHAN = ("chưa xác định được từ dự đoán đã lưu: không đặt nguyên nhân không có bằng chứng (ví dụ 'lỗi ngữ cảnh', "
                       "'luật loại nhầm'); chỉ phân loại theo trạng thái nhận diện và nguồn nào có OK.")
GHI_CHU_DU_LIEU = "Dữ liệu đã dùng ở đợt kiểm định 10/12: số là thăm dò, không phải CK07g. Chưa có kiểm định thống kê cặp."
CHUA_DO = {"chua_ban": "F, I chờ trưởng nhóm chốt: C-F, Hp-I ghi N/A, không tạo thư mục mã.",
           "kiem_dinh": "Chưa có kiểm định thống kê cặp giữa các mã."}


# --------------------------------------------------------------------------------------- mã ẩn danh

def an_danh(records):
    """{doc_key: {id gốc → T01…}, nguon: {folder → N1…}, ho: {family → F01…}} theo thứ tự đã sắp (cùng bộ tài liệu → cùng mã)."""
    ids = sorted(r["id"] for r in records)
    folders = sorted({r["folder"] for r in records})
    families = sorted({r.get("family", r["id"]) for r in records})
    w_doc, w_ho = max(2, len(str(len(ids)))), max(2, len(str(len(families))))
    return {"doc_key": {i: f"T{k:0{w_doc}d}" for k, i in enumerate(ids, 1)},
            "nguon": {f: f"N{k}" for k, f in enumerate(folders, 1)},
            "ho": {f: f"F{k:0{w_ho}d}" for k, f in enumerate(families, 1)}}


# --------------------------------------------------------------------------------------- phân tích một mã

def _khoa_pred(p):
    return (p["start"], p["end"], p["type"], -(p["score"] or 0.0), str(p["source"]), tuple(p["flags"]))


def _chuan_pred(p, dai):
    s, e = int(p["start"]), int(p["end"])
    if not 0 <= s <= e <= dai:
        raise KiemTraLoi("Có dự đoán nằm ngoài văn bản (vị trí ký tự sai).")
    score = p.get("score")
    return {"start": s, "end": e, "type": p["type"], "score": None if score is None else float(score),
            "source": p.get("source"), "flags": [str(x) for x in (p.get("flags") or [])]}


def _tom(p, pid=None):
    return {"id": pid, "start": p["start"], "end": p["end"], "loai": p["type"], "diem": p["score"], "nguon": p["source"],
            "co": "|".join(p["flags"])}


def _ghep(gold, nhan):
    dung, khop = set(), {}
    for gi, g in enumerate(gold):
        for pi, p in enumerate(nhan):
            if pi not in dung and (p["start"], p["end"], p["type"]) == (g["start"], g["end"], g["type"]):
                dung.add(pi)
                khop[gi] = pi
                break
    return khop, dung


def _nen(g, nhan, chua):
    """(trạng thái nền, chi tiết, chỉ số dự đoán liên quan) cho đáp án chưa có dự đoán ghép chặt."""
    nhan_cung_khoang = [pi for pi in chua if (nhan[pi]["start"], nhan[pi]["end"]) == (g["start"], g["end"])
                        and nhan[pi]["type"] != g["type"]]
    if nhan_cung_khoang:
        pi = nhan_cung_khoang[0]
        return LABEL, nhan[pi]["type"], pi
    chong = [(min(nhan[pi]["end"], g["end"]) - max(nhan[pi]["start"], g["start"]), pi) for pi in chua
             if nhan[pi]["start"] < g["end"] and g["start"] < nhan[pi]["end"]]
    if chong:
        trong = all(nhan[pi]["start"] >= g["start"] and nhan[pi]["end"] <= g["end"] for _n, pi in chong)
        phu = any(nhan[pi]["start"] <= g["start"] and nhan[pi]["end"] >= g["end"] for _n, pi in chong)
        dang = "thieu" if trong else ("rong" if phu else "lech")
        tot_nhat = max(chong, key=lambda t: (t[0], -t[1]))[1]
        loai = "cung_loai" if nhan[tot_nhat]["type"] == g["type"] else "khac_loai"
        return PART, f"{dang}|{loai}", tot_nhat
    return MISS, "", None


def _che(text, mask, g):
    chars = [i for i in range(g["start"], g["end"]) if not text[i].isspace()]
    phu = sum(mask[i] for i in chars)
    return KIN if phu == len(chars) else (LO if phu == 0 else MOT_PHAN)


def _quan_he(p, gold, dk, khop):
    cung = [gi for gi, g in enumerate(gold) if (g["start"], g["end"]) == (p["start"], p["end"]) and g["type"] != p["type"]]
    if cung:
        gi = ([x for x in cung if x not in khop] or cung)[0]
        return "LABEL", f"{dk}-e{gi + 1:03d}"
    chong = [(min(p["end"], g["end"]) - max(p["start"], g["start"]), gi) for gi, g in enumerate(gold)
             if p["start"] < g["end"] and g["start"] < p["end"]]
    if chong:
        gi = max(chong, key=lambda t: (t[0], -t[1]))[1]
        return "PART", f"{dk}-e{gi + 1:03d}"
    return "FP_THUAN", None


def _phan_tich_tai_lieu(r, ma, dk, an):
    codes = set(tb.NHAN_14)
    text = r["text"]
    gold = sorted(({"start": int(g["start"]), "end": int(g["end"]), "type": g["type"]} for g in r["gold"]),
                  key=lambda g: (g["start"], g["end"], g["type"]))
    for g in gold:
        if g["type"] not in codes:
            raise KiemTraLoi(f"Đáp án có loại ngoài 14 mã nhãn ({g['type']!r}).")
        if not 0 <= g["start"] <= g["end"] <= len(text):
            raise KiemTraLoi("Có đáp án nằm ngoài văn bản (vị trí ký tự sai).")
    tho = [_chuan_pred(p, len(text)) for p in r["pred"]]
    nhan = sorted((p for p in tho if p["type"] in codes), key=_khoa_pred)
    ngoai = sorted((p for p in tho if p["type"] not in codes), key=_khoa_pred)
    mask = bytearray(len(text))
    for p in tho:
        mask[p["start"]:p["end"]] = b"\x01" * (p["end"] - p["start"])
    khop, dung = _ghep(gold, nhan)
    chua = [pi for pi in range(len(nhan)) if pi not in dung]
    moi = sorted([(nhan[pi], pi) for pi in chua] + [(p, None) for p in ngoai], key=lambda t: _khoa_pred(t[0]))
    pid = {}
    fps = []
    for k, (p, pi) in enumerate(moi, 1):
        id_ = f"{dk}-{ma}-p{k:03d}"
        if pi is not None:
            pid[pi] = id_
            loai_qh, eid = _quan_he(p, gold, dk, khop)
            quan_he = f"{loai_qh} {eid}" if eid else loai_qh
        else:
            loai_qh, quan_he = NGOAI, NGOAI
        fps.append({"doc_id": r["id"], "doc_key": dk, "nguon_an": an["nguon"][r["folder"]],
                    "ho_an": an["ho"][r.get("family", r["id"])], "id": id_, "start": p["start"], "end": p["end"], "type": p["type"],
                    "score": p["score"], "source": p["source"], "co": "|".join(p["flags"]), "quan_he": quan_he,
                    "quan_he_loai": loai_qh})
    rows, mau_thuan = [], 0
    for gi, g in enumerate(gold):
        state_ho_tro = tb.ho_tro(ma, g["type"])[0]
        if gi in khop:
            tt, chi, dd = OK, "", _tom(nhan[khop[gi]])
            if state_ho_tro == tb.KHONG:
                mau_thuan += 1
        else:
            nen, chi_nen, pi = _nen(g, nhan, chua)
            dd = None if pi is None else _tom(nhan[pi], pid[pi])
            if state_ho_tro == tb.KHONG:
                tt, chi = NS, "nen=" + nen + (":" + chi_nen if chi_nen else "")
            else:
                tt, chi = nen, chi_nen
        rows.append({"doc_id": r["id"], "doc_key": dk, "nguon_an": an["nguon"][r["folder"]],
                     "ho_an": an["ho"][r.get("family", r["id"])], "entity_id": f"{dk}-e{gi + 1:03d}", "start": g["start"],
                     "end": g["end"], "loai": g["type"], "trang_thai": tt, "chi_tiet": chi, "che": _che(text, mask, g),
                     "du_doan": dd})
    return rows, fps, mau_thuan


def phan_tich_ma(records, ma, an):
    """Trạng thái của từng thực thể đáp án và danh sách dự đoán chưa ghép của mã `ma`. Giữ `doc_id` (gốc) chỉ trong bộ nhớ."""
    dap_an, fp, mt = [], [], 0
    for r in sorted(records, key=lambda x: x["id"]):
        rows, fps, mau_thuan = _phan_tich_tai_lieu(r, ma, an["doc_key"][r["id"]], an)
        dap_an += rows
        fp += fps
        mt += mau_thuan
    return {"ma": ma, "dap_an": dap_an, "fp": fp, "ho_tro_mau_thuan": mt, "n_tai_lieu": len(records)}


def can_chinh(kq, ma_list):
    """Mọi mã phải có cùng danh sách đáp án (entity_id, vị trí, loại): không thì dừng."""
    ref = [(d["entity_id"], d["start"], d["end"], d["loai"]) for d in kq[ma_list[0]]["dap_an"]]
    for ma in ma_list[1:]:
        cur = [(d["entity_id"], d["start"], d["end"], d["loai"]) for d in kq[ma]["dap_an"]]
        if cur != ref:
            raise KiemTraLoi(f"Danh sách đáp án của {ma} khác {ma_list[0]} (nguồn không nhất quán).")


def kiem_khop(ma, kq, records):
    """So số đếm của phân tích với `benchmark_stats.counts`/`metrics` tính lại từ bản ghi: OK = TP chặt, số dòng FP = số dự đoán - TP,
    KIN/MOT_PHAN/LO = protection trên `tho`. Sai thì dừng."""
    codes = set(tb.NHAN_14)
    nhan_rec = [{**r, "pred": [p for p in r["pred"] if p["type"] in codes]} for r in records]
    c_nhan = aggregate([counts(r) for r in nhan_rec])
    c_tho = aggregate([counts(r) for r in records])
    n_ok = sum(1 for d in kq["dap_an"] if d["trang_thai"] == OK)
    n_fp = sum(1 for f in kq["fp"] if f["quan_he_loai"] != NGOAI)
    n_ngoai = sum(1 for f in kq["fp"] if f["quan_he_loai"] == NGOAI)
    che = Counter(d["che"] for d in kq["dap_an"])
    tinh_lai = {"tp": c_nhan[0], "so_du_doan_nhan_dien": c_nhan[1], "so_dap_an": c_nhan[2], "che_kin": c_tho[4],
                "lo_mot_phan": c_tho[5], "lo_hoan_toan": c_tho[6]}
    phan_tich = {"tp": n_ok, "so_du_doan_nhan_dien": n_ok + n_fp, "so_dap_an": len(kq["dap_an"]), "che_kin": che[KIN],
                 "lo_mot_phan": che[MOT_PHAN], "lo_hoan_toan": che[LO]}
    loi = [f"{ma}: {k} = {phan_tich[k]} nhưng tính lại bằng counts() ra {tinh_lai[k]}." for k in tinh_lai if tinh_lai[k] != phan_tich[k]]
    n_tho = sum(len(r["pred"]) for r in records)
    if n_ok + n_fp + n_ngoai != n_tho:
        loi.append(f"{ma}: OK + FP + ngoài bộ nhãn = {n_ok + n_fp + n_ngoai}, số dự đoán thô là {n_tho}.")
    if loi:
        raise KiemTraLoi("Phép kiểm khớp không qua:\n- " + "\n- ".join(loi))
    return {"ket_luan": "KHỚP", "phan_tich": phan_tich, "tinh_lai_bang_counts": tinh_lai, "so_fp_chat": n_fp,
            "so_du_doan_ngoai_bo_nhan": n_ngoai, "so_du_doan_tho": n_tho}


def thong_ke_ma(kq):
    """Đếm theo trạng thái, theo loại × trạng thái, theo che, theo quan hệ của dự đoán chưa ghép."""
    theo_loai = {loai: {"support": 0, **{t: 0 for t in TRANG_THAI}} for loai in tb.NHAN_14}
    theo_tt, theo_che, che_x_tt = Counter(), Counter(), defaultdict(Counter)
    part, nen_ns = Counter(), Counter()
    for d in kq["dap_an"]:
        theo_loai[d["loai"]]["support"] += 1
        theo_loai[d["loai"]][d["trang_thai"]] += 1
        theo_tt[d["trang_thai"]] += 1
        theo_che[d["che"]] += 1
        che_x_tt[d["trang_thai"]][d["che"]] += 1
        if d["trang_thai"] == PART:
            part[d["chi_tiet"]] += 1
        if d["trang_thai"] == NS:
            nen_ns[d["chi_tiet"]] += 1
    fp_quan_he, fp_loai, ngoai_loai = Counter(), defaultdict(Counter), Counter()
    for f in kq["fp"]:
        fp_quan_he[f["quan_he_loai"]] += 1
        if f["quan_he_loai"] == NGOAI:
            ngoai_loai[f["type"]] += 1
        else:
            fp_loai[f["type"]][f["quan_he_loai"]] += 1
    return {"dem_theo_trang_thai": {t: theo_tt[t] for t in TRANG_THAI},
            "theo_loai": theo_loai,
            "theo_che": {c: theo_che[c] for c in CHE},
            "che_theo_trang_thai": {t: {c: che_x_tt[t][c] for c in CHE} for t in TRANG_THAI},
            "chi_tiet_part": dict(sorted(part.items())), "nen_cua_ns": dict(sorted(nen_ns.items())),
            "fp": {"tong_chat": sum(v for k, v in fp_quan_he.items() if k != NGOAI),
                   "theo_quan_he": {k: fp_quan_he[k] for k in (*FP_LOAI, NGOAI)},
                   "theo_loai": {t: {k: c[k] for k in FP_LOAI} for t, c in sorted(fp_loai.items())},
                   "ngoai_bo_nhan": {"tong": sum(ngoai_loai.values()), "theo_loai": dict(sorted(ngoai_loai.items()))}}}


# --------------------------------------------------------------------------------------- tiện ích ghi

def _f(x):
    if x is None:
        return ""
    return f"{x:.6f}" if isinstance(x, float) else x


def fp_gop(kq, ma_list):
    """{(doc_key, start, end, type): '<doc_key>-n###'} cho mọi FP chặt (không kể NGOAI_BO_NHAN) của các mã trong `ma_list`."""
    keys = sorted({(f["doc_key"], f["start"], f["end"], f["type"]) for ma in ma_list for f in kq[ma]["fp"]
                   if f["quan_he_loai"] != NGOAI})
    dem, out = Counter(), {}
    for key in keys:
        dem[key[0]] += 1
        out[key] = f"{key[0]}-n{dem[key[0]]:03d}"
    return out


def _du_doan_cot(dd):
    if not dd:
        return ["", "", "", "", "", "", ""]
    return [dd["id"] or "", dd["start"], dd["end"], dd["loai"], _f(dd["diem"]), dd["nguon"] if dd["nguon"] is not None else "",
            dd["co"]]


def _manifest(settings, nguon, kiem, bang, ma, ma_nguon, kiem_khop_ma, extra):
    return {
        "schema": 1, "ma": tn.ma_day_du(bang, ma), "phuong_an": tn.mo_ta(bang, ma), "bang": bang,
        "run_id": settings.get("run_id", tb.RUN_ID_NGUON), "nguon_run_id": settings.get("nguon_run_id", tb.RUN_ID_NGUON),
        "tao_luc_utc": datetime.now(timezone.utc).isoformat(), "ma_nguon": list(ma_nguon),
        "nguon": {m: {"ma": nguon[m]["manifest"].get("ma"), "du_doan_private_zip": nguon[m]["zip_name"],
                      "du_doan_private_zip_sha256": nguon[m]["zip_sha256"], "manifest_sha256": nguon[m]["manifest_sha256"],
                      "du_doan_sha256": nguon[m]["manifest"].get("du_doan_sha256"),
                      "payload_sha256": nguon[m]["manifest"].get("payload_sha256"), "lock": nguon[m]["manifest"].get("lock"),
                      "nhan_sha256": nguon[m]["manifest"].get("nhan_sha256"), "khoa_engine": nguon[m]["manifest"].get("khoa_engine"),
                      "cau_hinh": nguon[m]["manifest"].get("cau_hinh"), "policy": nguon[m]["manifest"].get("policy")}
                  for m in ma_nguon},
        "kiem_tra_nguon": {"ket_luan": kiem["ket_luan"], "ma": {m: kiem["ma"][m] for m in ma_nguon},
                           "giua_cac_ma": kiem["giua_cac_ma"], "canh_bao": kiem["canh_bao"]},
        "kiem_tra_khop": kiem_khop_ma,
        "payload_sha256": settings.get("payload_sha256"),
        "khoa_engine_khi_dung_notebook": settings.get("engine_lock_tong"),
        "khoa_engine_nguon_trung_notebook": (settings.get("engine_lock_tong") == kiem["giua_cac_ma"]["khoa_engine_tong"]
                                             if settings.get("engine_lock_tong") else None),
        "dinh_nghia_trang_thai": DINH_NGHIA_TRANG_THAI, "dinh_nghia_fp": DINH_NGHIA_FP, "anh_danh": DINH_NGHIA_ANH_DANH,
        "ho_tro": {m: tb.bang_ho_tro([m])[m] for m in ma_nguon},
        "thiet_bi": {"python": platform.python_version(), "he_dieu_hanh": platform.system(), "dung_mo_hinh": False,
                     "dung_gpu": False},
        **extra}


def _khung_ket_qua(settings, bang, ma):
    return {"schema": 1, "ma": tn.ma_day_du(bang, ma), "phuong_an": tn.mo_ta(bang, ma), "bang": bang,
            "run_id": settings.get("run_id", tb.RUN_ID_NGUON), "nguon_run_id": settings.get("nguon_run_id", tb.RUN_ID_NGUON),
            "dinh_nghia_trang_thai": DINH_NGHIA_TRANG_THAI, "dinh_nghia_fp": DINH_NGHIA_FP, "anh_danh": DINH_NGHIA_ANH_DANH,
            "doi_chung_am": DOI_CHUNG_AM, "ghi_chu": GHI_CHU_DU_LIEU}


# --------------------------------------------------------------------------------------- Bảng 5

COT_B5 = ["dong", "entity_id", "doc_key", "nguon_an", "ho_an", "start", "end", "loai_chuan", "trang_thai", "chi_tiet", "che",
          "du_doan_id", "du_doan_start", "du_doan_end", "du_doan_loai", "diem", "nguon", "co", "quan_he"]


def dong_b5(kq):
    rows = []
    for d in kq["dap_an"]:
        rows.append(["DAP_AN", d["entity_id"], d["doc_key"], d["nguon_an"], d["ho_an"], d["start"], d["end"], d["loai"],
                     d["trang_thai"], d["chi_tiet"], d["che"]] + _du_doan_cot(d["du_doan"]) + [""])
    for f in sorted(kq["fp"], key=lambda f: (f["doc_key"], f["id"])):
        rows.append(["DU_DOAN", f["id"], f["doc_key"], f["nguon_an"], f["ho_an"], f["start"], f["end"], "",
                     NGOAI if f["quan_he_loai"] == NGOAI else "FP", "", ""] +
                    [f["id"], f["start"], f["end"], f["type"], _f(f["score"]), f["source"] if f["source"] is not None else "",
                     f["co"], f["quan_he"]])
    return rows


KEYS_TOM_TAT_B5 = (*TRANG_THAI, "FP_LABEL", "FP_PART", "FP_THUAN", NGOAI)


def tom_tat_b5(kq, ma_list):
    """Hàng = 14 loại + Tổng; mỗi mã: OK, PART, LABEL, MISS, N/S (support 0 → N/A), số FP theo quan hệ."""
    stats = {ma: thong_ke_ma(kq[ma]) for ma in ma_list}
    hang = []
    for loai in tb.NHAN_14:
        r = {"loai": loai, "ten_loai": tb.TEN_LOAI[loai], "support": stats[ma_list[0]]["theo_loai"][loai]["support"]}
        for ma in ma_list:
            st = stats[ma]["theo_loai"][loai]
            fp = stats[ma]["fp"]["theo_loai"].get(loai, {k: 0 for k in FP_LOAI})
            r[ma] = {**{t: (st[t] if r["support"] else NA) for t in TRANG_THAI},
                     "FP_LABEL": fp["LABEL"], "FP_PART": fp["PART"], "FP_THUAN": fp["FP_THUAN"], NGOAI: NA}
        hang.append(r)
    tong = {"loai": "TONG", "ten_loai": "Tổng", "support": sum(h["support"] for h in hang)}
    for ma in ma_list:
        s = stats[ma]
        tong[ma] = {**{t: s["dem_theo_trang_thai"][t] for t in TRANG_THAI},
                    "FP_LABEL": s["fp"]["theo_quan_he"]["LABEL"], "FP_PART": s["fp"]["theo_quan_he"]["PART"],
                    "FP_THUAN": s["fp"]["theo_quan_he"]["FP_THUAN"], NGOAI: s["fp"]["ngoai_bo_nhan"]["tong"]}
    hang.append(tong)
    cot = ["Loại", "Tên loại", "Support"] + [f"{ma} {k}" for ma in ma_list for k in KEYS_TOM_TAT_B5]
    csv_rows = [[h["loai"], h["ten_loai"], h["support"]] + [h[ma][k] for ma in ma_list for k in KEYS_TOM_TAT_B5] for h in hang]
    return {"cot": cot, "hang": hang}, csv_rows


def fp_theo_khoa(kq, ma_list):
    """{(doc_key, start, end, type): {mã: dự đoán chưa ghép}} cho FP chặt (không kể NGOAI_BO_NHAN)."""
    out = defaultdict(dict)
    for ma in ma_list:
        for f in kq[ma]["fp"]:
            if f["quan_he_loai"] != NGOAI:
                out[(f["doc_key"], f["start"], f["end"], f["type"])].setdefault(ma, f)
    return out


def ma_tran_b5(kq, ma_list, nid):
    cot = ["dong", "entity_id", "doc_key", "nguon_an", "ho_an", "loai", "start", "end", *ma_list, *[f"che_{m}" for m in ma_list]]
    rows = []
    for i, d in enumerate(kq[ma_list[0]]["dap_an"]):
        rows.append(["DAP_AN", d["entity_id"], d["doc_key"], d["nguon_an"], d["ho_an"], d["loai"], d["start"], d["end"]]
                    + [kq[m]["dap_an"][i]["trang_thai"] for m in ma_list] + [kq[m]["dap_an"][i]["che"] for m in ma_list])
    co = fp_theo_khoa(kq, ma_list)
    for key, id_ in nid.items():
        f = next(iter(co[key].values()))
        rows.append(["FP", id_, f["doc_key"], f["nguon_an"], f["ho_an"], f["type"], f["start"], f["end"]]
                    + ["FP" if m in co[key] else KHONG_CO for m in ma_list] + [""] * len(ma_list))
    return cot, rows


def tinh_b5(settings, nguon, kiem, kq, khop, an):
    bang, ma_list = 5, list(MA_B5)
    can_chinh(kq, ma_list)
    nid = fp_gop(kq, ma_list)
    for ma in ma_list:
        stats = thong_ke_ma(kq[ma])
        ket_qua = {**_khung_ket_qua(settings, bang, ma), "n_tai_lieu": kq[ma]["n_tai_lieu"], "n_dap_an": len(kq[ma]["dap_an"]),
                   "n_du_doan_nhan_dien": khop[ma]["phan_tich"]["so_du_doan_nhan_dien"],
                   "n_du_doan_tho": khop[ma]["so_du_doan_tho"], **stats,
                   "ho_tro": tb.bang_ho_tro([ma])[ma], "ho_tro_mau_thuan": kq[ma]["ho_tro_mau_thuan"], "phep_kiem": khop[ma]}
        manifest = _manifest(settings, nguon, kiem, bang, ma, [ma], khop[ma], {"dinh_nghia_chi_so": DINH_NGHIA_TRANG_THAI})
        tb._ghi_ma(settings, bang, ma, ket_qua, COT_B5, dong_b5(kq[ma]), manifest)
        d, fp = stats["dem_theo_trang_thai"], stats["fp"]
        print(f"{tn.ma_day_du(bang, ma)} · {tn.mo_ta(bang, ma)}: " + " ".join(f"{t} {d[t]}" for t in TRANG_THAI)
              + f" | FP chặt {fp['tong_chat']} (LABEL {fp['theo_quan_he']['LABEL']}, PART {fp['theo_quan_he']['PART']}, "
              f"FP_THUAN {fp['theo_quan_he']['FP_THUAN']}), ngoài bộ nhãn {fp['ngoai_bo_nhan']['tong']}", flush=True)
    return {"nid": nid}


def tong_hop_b5(settings, kq):
    bang, ma_list, run_id = 5, list(MA_B5), settings.get("run_id", tb.RUN_ID_NGUON)
    folder = tn.thu_muc_tong_hop(settings["run_dir"], bang)
    folder.mkdir(parents=True, exist_ok=True)
    nid = fp_gop(kq, ma_list)
    cot, rows = ma_tran_b5(kq, ma_list, nid)
    tn._ghi_csv(folder / tb.ten_tong(bang, run_id, "ma-tran", ".csv"), cot, rows)
    tt, csv_rows = tom_tat_b5(kq, ma_list)
    tn._ghi_csv(folder / tb.ten_tong(bang, run_id, "tom-tat", ".csv"), tt["cot"], csv_rows)
    tong = {"schema": 1, "bang": bang, "ten_bang": tn.BANG[bang][0], "run_id": run_id,
            "nguon_run_id": settings.get("nguon_run_id", tb.RUN_ID_NGUON), "tao_luc_utc": datetime.now(timezone.utc).isoformat(),
            "ma": ma_list, **tt, "ky_hieu": {NA: "support = 0 (trạng thái không xác định)", KHONG_CO: "mã không có dự đoán này"},
            "so_dong_ma_tran": len(rows), "doi_chung_am": DOI_CHUNG_AM,
            "dinh_nghia_trang_thai": DINH_NGHIA_TRANG_THAI, "dinh_nghia_fp": DINH_NGHIA_FP, "anh_danh": DINH_NGHIA_ANH_DANH,
            "ghi_chu": GHI_CHU_DU_LIEU}
    write_json(folder / tb.ten_tong(bang, run_id, "tom-tat", ".json"), tong)
    return tong


# --------------------------------------------------------------------------------------- chuyển đổi trước/sau (Bảng 6, 8)

def _hanh_dong(truoc, sau):
    if truoc == OK and sau != OK:
        return "REMOVE"
    if truoc != OK and sau == OK:
        return "ADD" if truoc in (MISS, NS) else "CORRECT"
    return "KEEP"


def chuyen_doi(truoc, sau, nid):
    """So hai mã trên cùng đáp án và dự đoán chưa ghép. Trả {dap_an: [...], fp: [...], tom_tat: {...}}; hai đẳng thức tổng được kiểm."""
    if [d["entity_id"] for d in truoc["dap_an"]] != [d["entity_id"] for d in sau["dap_an"]]:
        raise KiemTraLoi("Hai mã có danh sách đáp án khác nhau; không so được.")
    dap_an = []
    for dt, ds in zip(truoc["dap_an"], sau["dap_an"]):
        hd = _hanh_dong(dt["trang_thai"], ds["trang_thai"])
        dap_an.append({"hanh_dong": hd, "entity_id": dt["entity_id"], "doc_key": dt["doc_key"], "nguon_an": dt["nguon_an"],
                       "ho_an": dt["ho_an"], "loai": dt["loai"], "start": dt["start"], "end": dt["end"],
                       "trang_thai_truoc": dt["trang_thai"], "trang_thai_sau": ds["trang_thai"],
                       "doi_trang_thai": dt["trang_thai"] != ds["trang_thai"], "che_truoc": dt["che"], "che_sau": ds["che"],
                       "doi_che": dt["che"] != ds["che"], "chi_tiet_truoc": dt["chi_tiet"], "chi_tiet_sau": ds["chi_tiet"],
                       "truoc": dt["du_doan"], "sau": ds["du_doan"], "doc_id": dt["doc_id"]})
    tr, sa = defaultdict(list), defaultdict(list)
    for f in truoc["fp"]:
        if f["quan_he_loai"] != NGOAI:
            tr[(f["doc_key"], f["start"], f["end"], f["type"])].append(f)
    for f in sau["fp"]:
        if f["quan_he_loai"] != NGOAI:
            sa[(f["doc_key"], f["start"], f["end"], f["type"])].append(f)
    fp = []
    for key in sorted(set(tr) | set(sa)):
        giu = min(len(tr[key]), len(sa[key]))
        for k in range(len(tr[key])):
            fp.append(("FP_GIU" if k < giu else "FP_GIAM", key, tr[key][k], sa[key][k] if k < giu else None))
        for k in range(giu, len(sa[key])):
            fp.append(("FP_TANG", key, None, sa[key][k]))
    fp_rows = []
    for hd, key, ft, fs in fp:
        base = fs or ft
        fp_rows.append({"hanh_dong": hd, "entity_id": nid.get(key, ""), "doc_key": key[0], "nguon_an": base["nguon_an"],
                        "ho_an": base["ho_an"], "loai": key[3], "start": key[1], "end": key[2], "truoc": ft, "sau": fs,
                        "doc_id": base["doc_id"]})
    return {"dap_an": dap_an, "fp": fp_rows, "tom_tat": tom_tat_chuyen(truoc, sau, dap_an, fp_rows)}


def _nguon_cua(x):
    return None if not x else (x.get("nguon") if "nguon" in x else x.get("source"))


def tom_tat_chuyen(truoc, sau, dap_an, fp_rows):
    hd = Counter(d["hanh_dong"] for d in dap_an)
    fh = Counter(f["hanh_dong"] for f in fp_rows)
    tp_t = sum(1 for d in truoc["dap_an"] if d["trang_thai"] == OK)
    tp_s = sum(1 for d in sau["dap_an"] if d["trang_thai"] == OK)
    fp_t = sum(1 for f in truoc["fp"] if f["quan_he_loai"] != NGOAI)
    fp_s = sum(1 for f in sau["fp"] if f["quan_he_loai"] != NGOAI)
    tp_tang, tp_mat = hd["ADD"] + hd["CORRECT"], hd["REMOVE"]
    loi = []
    if tp_s - tp_t != tp_tang - tp_mat:
        loi.append(f"TP sau - TP trước = {tp_s - tp_t} khác tăng - mất = {tp_tang - tp_mat}")
    if fp_s - fp_t != fh["FP_TANG"] - fh["FP_GIAM"]:
        loi.append(f"FP sau - FP trước = {fp_s - fp_t} khác FP tăng - FP giảm = {fh['FP_TANG'] - fh['FP_GIAM']}")
    if loi:
        raise KiemTraLoi("Chuyển đổi không nhất quán: " + "; ".join(loi))
    theo_loai = {loai: {k: 0 for k in ("ADD", "CORRECT", "REMOVE", "KEEP")} for loai in tb.NHAN_14}
    fp_theo_loai = defaultdict(lambda: Counter())
    theo_nguon = defaultdict(lambda: Counter())
    che = {t: {s: 0 for s in CHE} for t in CHE}
    sau_cua_remove = Counter()
    for d in dap_an:
        theo_loai[d["loai"]][d["hanh_dong"]] += 1
        che[d["che_truoc"]][d["che_sau"]] += 1
        if d["hanh_dong"] in ("ADD", "CORRECT"):
            theo_nguon[d["hanh_dong"]][str(_nguon_cua(d["sau"]))] += 1
        elif d["hanh_dong"] == "REMOVE":
            theo_nguon["REMOVE"][str(_nguon_cua(d["truoc"]))] += 1
            sau_cua_remove[d["trang_thai_sau"]] += 1
    for f in fp_rows:
        fp_theo_loai[f["hanh_dong"]][f["loai"]] += 1
        if f["hanh_dong"] == "FP_TANG":
            theo_nguon["FP_TANG"][str(_nguon_cua(f["sau"]))] += 1
        elif f["hanh_dong"] == "FP_GIAM":
            theo_nguon["FP_GIAM"][str(_nguon_cua(f["truoc"]))] += 1
    return {"truoc": truoc["ma"], "sau": sau["ma"], "tp_truoc": tp_t, "tp_sau": tp_s, "fp_truoc": fp_t, "fp_sau": fp_s,
            "dap_an": {k: hd[k] for k in ("ADD", "CORRECT", "REMOVE", "KEEP")}, "doi_trang_thai": sum(1 for d in dap_an if d["doi_trang_thai"]),
            "fp": {k: fh[k] for k in ("FP_GIAM", "FP_TANG", "FP_GIU")},
            "tp_tang": tp_tang, "tp_mat": tp_mat, "fp_giam": fh["FP_GIAM"], "fp_tang": fh["FP_TANG"],
            "lo_truoc": sum(1 for d in dap_an if d["che_truoc"] == LO), "lo_sau": sum(1 for d in dap_an if d["che_sau"] == LO),
            "theo_loai": theo_loai, "fp_theo_loai": {k: dict(sorted(v.items())) for k, v in sorted(fp_theo_loai.items())},
            "theo_nguon": {k: dict(sorted(v.items())) for k, v in sorted(theo_nguon.items())},
            "nguon_ghi_chu": ("ADD, CORRECT, FP_TANG: nguồn của dự đoán SAU; REMOVE, FP_GIAM: nguồn của dự đoán TRƯỚC "
                              "(dự đoán đã lưu không có rule_id)."),
            "trang_thai_sau_cua_remove": dict(sorted(sau_cua_remove.items())),
            "ma_tran_che": che, "kiem": {"tp": "TP sau − TP trước = ADD + CORRECT − REMOVE: đúng",
                                         "fp": "FP sau − FP trước = FP_TANG − FP_GIAM: đúng"},
            "rule_id": CHUA_RULE_ID}


# --------------------------------------------------------------------------------------- Bảng 6

COT_B6_CHUYEN = ["dong", "hanh_dong", "entity_id", "doc_key", "nguon_an", "ho_an", "loai", "start", "end",
                 "trang_thai_truoc", "trang_thai_sau", "doi_trang_thai", "che_truoc", "che_sau", "doi_che",
                 "chi_tiet_truoc", "chi_tiet_sau",
                 "truoc_id", "truoc_start", "truoc_end", "truoc_loai", "truoc_diem", "truoc_nguon", "truoc_co",
                 "sau_id", "sau_start", "sau_end", "sau_loai", "sau_diem", "sau_nguon", "sau_co"]


def dong_b6_chuyen(ct):
    rows = []
    for d in ct["dap_an"]:
        rows.append(["DAP_AN", d["hanh_dong"], d["entity_id"], d["doc_key"], d["nguon_an"], d["ho_an"], d["loai"], d["start"], d["end"],
                     d["trang_thai_truoc"], d["trang_thai_sau"], "có" if d["doi_trang_thai"] else "không", d["che_truoc"],
                     d["che_sau"], f"{d['che_truoc']}→{d['che_sau']}" if d["doi_che"] else "không",
                     d["chi_tiet_truoc"], d["chi_tiet_sau"]] + _du_doan_cot(d["truoc"]) + _du_doan_cot(d["sau"]))
    for f in ct["fp"]:
        def cot(x):
            return _du_doan_cot(None if not x else {"id": x["id"], "start": x["start"], "end": x["end"], "loai": x["type"],
                                                    "diem": x["score"], "nguon": x["source"], "co": x["co"]})
        rows.append(["FP", f["hanh_dong"], f["entity_id"], f["doc_key"], f["nguon_an"], f["ho_an"], f["loai"], f["start"], f["end"],
                     "", "", "", "", "", "", "", ""] + cot(f["truoc"]) + cot(f["sau"]))
    return rows


def _o_g_hp(ct_g_hp, i):
    d = ct_g_hp["dap_an"][i]
    ten = d["hanh_dong"]
    if ten in ("ADD", "CORRECT"):
        nguon = _nguon_cua(d["sau"])
    elif ten == "REMOVE":
        nguon = _nguon_cua(d["truoc"])
    else:
        nguon = None
    return ten + (f" · {nguon}" if nguon else "")


def ma_tran_b6(kq, nid, ct_g_hp):
    """(cột, dòng) ma trận trạng thái và ma trận che: cột R A B C D E F G Hp I (F, I = N/A), cột cuối G→Hp."""
    ma_hang = list(tn.THU_TU_BANG1)
    ten_cot = [tb.TEN_COT_MA_TRAN.get(m, m) for m in ma_hang]
    cot_tt = ["dong", "entity_id", "doc_key", "nguon_an", "ho_an", "loai", "start", "end", *ten_cot, "G→Hp"]
    cot_che = ["dong", "entity_id", "doc_key", "nguon_an", "ho_an", "loai", "start", "end", *[f"che_{c}" for c in ten_cot],
               "G→Hp (che)"]
    ma_co = [m for m in ma_hang if m not in tn.CHO_CHOT]
    rows_tt, rows_che = [], []
    for i, d in enumerate(kq[ma_co[0]]["dap_an"]):
        goc = ["DAP_AN", d["entity_id"], d["doc_key"], d["nguon_an"], d["ho_an"], d["loai"], d["start"], d["end"]]
        rows_tt.append(goc + [kq[m]["dap_an"][i]["trang_thai"] if m in ma_co else NA for m in ma_hang] + [_o_g_hp(ct_g_hp, i)])
        dg = ct_g_hp["dap_an"][i]
        rows_che.append(goc + [kq[m]["dap_an"][i]["che"] if m in ma_co else NA for m in ma_hang]
                        + [f"{dg['che_truoc']}→{dg['che_sau']}" if dg["doi_che"] else "không đổi"])
    co = fp_theo_khoa(kq, ma_co)
    for key, id_ in nid.items():
        f = next(iter(co[key].values()))
        rows_tt.append(["FP", id_, f["doc_key"], f["nguon_an"], f["ho_an"], f["type"], f["start"], f["end"]]
                       + [(("FP" if m in co[key] else KHONG_CO) if m in ma_co else NA) for m in ma_hang] + [""])
    return (cot_tt, rows_tt), (cot_che, rows_che)


COT_B6_TOM_TAT = ["Chuyển đổi", "Trước", "Sau", "TP trước", "TP sau", "ADD", "CORRECT", "REMOVE", "KEEP", "FP trước", "FP sau",
                  "FP_GIAM", "FP_TANG", "FP_GIU", "Lộ hoàn toàn trước", "Lộ hoàn toàn sau", "Trạng thái"]


def tinh_b6(settings, nguon, kiem, kq, khop, an):
    bang, ma_list = 6, list(MA_NGUON[6])
    can_chinh(kq, ma_list)
    nid = fp_gop(kq, ma_list)
    ct_ket = {}
    for ten, (truoc, sau) in CHUYEN_B6.items():
        ct = chuyen_doi(kq[truoc], kq[sau], nid)
        ct_ket[ten] = ct
        ket_qua = {**_khung_ket_qua(settings, bang, ten), "truoc": truoc, "sau": sau, "n_tai_lieu": kq[truoc]["n_tai_lieu"],
                   "n_dap_an": len(ct["dap_an"]), **ct["tom_tat"], "phep_kiem": {truoc: khop[truoc], sau: khop[sau]},
                   "ho_tro_mau_thuan": {truoc: kq[truoc]["ho_tro_mau_thuan"], sau: kq[sau]["ho_tro_mau_thuan"]}}
        manifest = _manifest(settings, nguon, kiem, bang, ten, [truoc, sau], {truoc: khop[truoc], sau: khop[sau]},
                             {"rule_id": CHUA_RULE_ID})
        tb._ghi_ma(settings, bang, ten, ket_qua, COT_B6_CHUYEN, dong_b6_chuyen(ct), manifest)
        t = ct["tom_tat"]
        print(f"{tn.ma_day_du(bang, ten)} · {tn.mo_ta(bang, ten)}: TP {t['tp_truoc']} → {t['tp_sau']} "
              f"(ADD {t['dap_an']['ADD']}, CORRECT {t['dap_an']['CORRECT']}, REMOVE {t['dap_an']['REMOVE']}); FP {t['fp_truoc']} → "
              f"{t['fp_sau']} (giảm {t['fp_giam']}, tăng {t['fp_tang']}); lộ hoàn toàn {t['lo_truoc']} → {t['lo_sau']}", flush=True)
    return {"nid": nid, "chuyen": ct_ket}


def tong_hop_b6(settings, kq, ct_ket, nid):
    bang, run_id = 6, settings.get("run_id", tb.RUN_ID_NGUON)
    folder = tn.thu_muc_tong_hop(settings["run_dir"], bang)
    folder.mkdir(parents=True, exist_ok=True)
    (cot_tt, rows_tt), (cot_che, rows_che) = ma_tran_b6(kq, nid, ct_ket["G-Hp"])
    tn._ghi_csv(folder / tb.ten_tong(bang, run_id, "ma-tran", ".csv"), cot_tt, rows_tt)
    tn._ghi_csv(folder / tb.ten_tong(bang, run_id, "ma-tran-che", ".csv"), cot_che, rows_che)
    dong, csv_rows = [], []
    for ten in THU_TU_B6_TOM_TAT:
        mo_ta = tn.mo_ta(bang, ten)
        if ten in ct_ket:
            t = ct_ket[ten]["tom_tat"]
            dong.append({"chuyen": tn.ma_day_du(bang, ten), "phuong_an": mo_ta, "trang_thai": "đã đo", **t})
            csv_rows.append([tn.ma_day_du(bang, ten), t["truoc"], t["sau"], t["tp_truoc"], t["tp_sau"], t["dap_an"]["ADD"],
                             t["dap_an"]["CORRECT"], t["dap_an"]["REMOVE"], t["dap_an"]["KEEP"], t["fp_truoc"], t["fp_sau"],
                             t["fp"]["FP_GIAM"], t["fp"]["FP_TANG"], t["fp"]["FP_GIU"], t["lo_truoc"], t["lo_sau"], "đã đo"])
        else:
            dong.append({"chuyen": tn.ma_day_du(bang, ten), "phuong_an": mo_ta, "trang_thai": NA, "ghi_chu": tn.THONG_BAO_CHO_CHOT})
            csv_rows.append([tn.ma_day_du(bang, ten)] + [NA] * (len(COT_B6_TOM_TAT) - 1))
    tn._ghi_csv(folder / tb.ten_tong(bang, run_id, "tom-tat", ".csv"), COT_B6_TOM_TAT, csv_rows)
    tong = {"schema": 1, "bang": bang, "ten_bang": tn.BANG[bang][0], "run_id": run_id,
            "nguon_run_id": settings.get("nguon_run_id", tb.RUN_ID_NGUON), "tao_luc_utc": datetime.now(timezone.utc).isoformat(),
            "cot": COT_B6_TOM_TAT, "dong": dong, "so_dong_ma_tran": len(rows_tt), "so_dong_ma_tran_che": len(rows_che),
            "ky_hieu": {NA: "không áp dụng (F, I chờ trưởng nhóm chốt)", KHONG_CO: "mã không có dự đoán này"},
            "hanh_dong": {"ADD": "MISS hoặc N/S → OK", "CORRECT": "PART hoặc LABEL → OK", "REMOVE": "OK → không OK", "KEEP": "còn lại",
                          "FP_GIAM": "dự đoán chưa ghép ở trước, không còn ở sau", "FP_TANG": "chưa ghép ở sau, trước không có",
                          "FP_GIU": "chưa ghép ở cả hai"},
            "rule_id": CHUA_RULE_ID, "doi_chung_am": DOI_CHUNG_AM, "chua_do": CHUA_DO,
            "dinh_nghia_trang_thai": DINH_NGHIA_TRANG_THAI, "anh_danh": DINH_NGHIA_ANH_DANH, "ghi_chu": GHI_CHU_DU_LIEU}
    write_json(folder / tb.ten_tong(bang, run_id, "tom-tat", ".json"), tong)
    return tong


# --------------------------------------------------------------------------------------- Bảng 8

TOI_DA_VI_DU = 5
NHOM_AB = {(True, False): "chi_openmed_dung", (False, True): "chi_gliner_dung", (True, True): "ca_hai_dung",
           (False, False): "ca_hai_bo_sot"}
TEN_NHOM_AB = {"chi_openmed_dung": "Chỉ OpenMed đúng", "chi_gliner_dung": "Chỉ GLiNER đúng", "ca_hai_dung": "Cả hai đúng",
               "ca_hai_bo_sot": "Cả hai bỏ sót"}
NHOM_CHE_AB = {(True, False): "chi_A_kin", (False, True): "chi_B_kin", (True, True): "ca_hai_kin", (False, False): "ca_hai_khong_kin"}
COT_B8_AB = ["entity_id", "doc_key", "nguon_an", "ho_an", "loai", "start", "end", "trang_thai_A", "trang_thai_B", "nhom",
             "trang_thai_G", "G_con_OK", "che_A", "che_B", "nhom_che"]


def phan_hoach_ab(kq):
    a, b, g = kq["A"]["dap_an"], kq["B"]["dap_an"], kq["G"]["dap_an"]
    rows, nhom, che = [], defaultdict(list), defaultdict(list)
    for i, d in enumerate(a):
        oa, ob = d["trang_thai"] == OK, b[i]["trang_thai"] == OK
        ten, ten_che = NHOM_AB[(oa, ob)], NHOM_CHE_AB[(d["che"] == KIN, b[i]["che"] == KIN)]
        nhom[ten].append(i)
        che[ten_che].append(i)
        rows.append([d["entity_id"], d["doc_key"], d["nguon_an"], d["ho_an"], d["loai"], d["start"], d["end"], d["trang_thai"],
                     b[i]["trang_thai"], ten, g[i]["trang_thai"], "có" if g[i]["trang_thai"] == OK else "không", d["che"],
                     b[i]["che"], ten_che])

    def tom(chi_so):
        theo_loai = Counter(a[i]["loai"] for i in chi_so)
        return {"so": len(chi_so), "theo_loai": {k: theo_loai[k] for k in tb.NHAN_14 if theo_loai[k]},
                "g_con_ok": sum(1 for i in chi_so if g[i]["trang_thai"] == OK),
                "vi_du": [a[i]["entity_id"] for i in chi_so[:TOI_DA_VI_DU]]}
    ket = {"nhom": {ten: tom(nhom[ten]) for ten in NHOM_AB.values()},
           "che_kin_A_x_B": {ten: tom(che[ten]) for ten in NHOM_CHE_AB.values()}}
    tong, tong_che = sum(v["so"] for v in ket["nhom"].values()), sum(v["so"] for v in ket["che_kin_A_x_B"].values())
    if tong != len(a) or tong_che != len(a):
        raise KiemTraLoi(f"Phân hoạch A × B không đủ: {tong} và {tong_che} khác support {len(a)}.")
    ket["tong_bang_support"] = len(a)
    return ket, rows


COT_B8_GHP = ["nhom", "hanh_dong", "entity_id", "doc_key", "loai", "start", "end", "trang_thai_truoc", "trang_thai_sau",
              "nguon_truoc", "nguon_sau", "co_truoc", "co_sau", "diem_truoc", "diem_sau"]


def _dong_nhom_ghp(ct):
    rows = []
    ten = {"ADD": "luat_khoi_phuc_FN", "CORRECT": "luat_khoi_phuc_FN", "REMOVE": "luat_lam_mat_TP"}
    for d in ct["dap_an"]:
        if d["hanh_dong"] == "KEEP":
            continue
        t, s = d["truoc"] or {}, d["sau"] or {}
        rows.append([ten[d["hanh_dong"]], d["hanh_dong"], d["entity_id"], d["doc_key"], d["loai"], d["start"], d["end"],
                     d["trang_thai_truoc"], d["trang_thai_sau"], t.get("nguon") or "", s.get("nguon") or "", t.get("co", ""),
                     s.get("co", ""), _f(t.get("diem")), _f(s.get("diem"))])
    for f in ct["fp"]:
        if f["hanh_dong"] == "FP_GIU":
            continue
        t, s = f["truoc"] or {}, f["sau"] or {}
        rows.append(["luat_loai_FP" if f["hanh_dong"] == "FP_GIAM" else "luat_them_FP", f["hanh_dong"], f["entity_id"], f["doc_key"],
                     f["loai"], f["start"], f["end"], "", "", t.get("source") or "", s.get("source") or "", t.get("co", ""),
                     s.get("co", ""), _f(t.get("score")), _f(s.get("score"))])
    return rows


def nhom_g_hp(ct):
    """Bốn nhóm tác động của luật (G → H′): khôi phục FN, loại FP, làm mất TP, thêm FP; theo loại và nguồn; ví dụ là entity_id."""
    t = ct["tom_tat"]

    def ids(hanh_dong):
        return [d["entity_id"] for d in ct["dap_an"] if d["hanh_dong"] == hanh_dong]
    fp_ids = lambda hd: [f["entity_id"] for f in ct["fp"] if f["hanh_dong"] == hd]  # noqa: E731
    theo_loai_dap_an = lambda hds: {k: sum(v[h] for h in hds) for k, v in t["theo_loai"].items() if sum(v[h] for h in hds)}  # noqa: E731
    return {
        "luat_khoi_phuc_FN": {"so": t["dap_an"]["ADD"] + t["dap_an"]["CORRECT"], "ADD": t["dap_an"]["ADD"],
                              "CORRECT": t["dap_an"]["CORRECT"], "theo_loai": theo_loai_dap_an(("ADD", "CORRECT")),
                              "theo_nguon_sau": {"ADD": t["theo_nguon"].get("ADD", {}), "CORRECT": t["theo_nguon"].get("CORRECT", {})},
                              "vi_du": (ids("ADD") + ids("CORRECT"))[:TOI_DA_VI_DU]},
        "luat_loai_FP": {"so": t["fp_giam"], "theo_loai": t["fp_theo_loai"].get("FP_GIAM", {}),
                         "theo_nguon_truoc": t["theo_nguon"].get("FP_GIAM", {}), "vi_du": fp_ids("FP_GIAM")[:TOI_DA_VI_DU]},
        "luat_lam_mat_TP": {"so": t["tp_mat"], "theo_loai": theo_loai_dap_an(("REMOVE",)),
                            "trang_thai_sau": t["trang_thai_sau_cua_remove"], "theo_nguon_truoc": t["theo_nguon"].get("REMOVE", {}),
                            "vi_du": ids("REMOVE")[:TOI_DA_VI_DU]},
        "luat_them_FP": {"so": t["fp_tang"], "theo_loai": t["fp_theo_loai"].get("FP_TANG", {}),
                         "theo_nguon_sau": t["theo_nguon"].get("FP_TANG", {}), "vi_du": fp_ids("FP_TANG")[:TOI_DA_VI_DU]}}


COT_B8_SOT = ["entity_id", "doc_key", "nguon_an", "ho_an", "loai", "start", "end", "trang_thai", "chi_tiet", "che", "trong_can_duyet",
              "ma_khac_dung", "nguyen_nhan", "du_doan_id", "du_doan_start", "du_doan_end", "du_doan_loai", "diem", "nguon", "co"]


def _trong_can_duyet(g_text, gold, suspects):
    if any((s["start"], s["end"], s["type"]) == (gold["start"], gold["end"], gold["loai"]) for s in suspects):
        return "trung_khop"
    if any(tn.cham(g_text, s["start"], s["end"], {"start": gold["start"], "end": gold["end"]}) for s in suspects):
        return "cham"
    return "khong"


def _nguyen_nhan(d, khac_dung):
    if d["trang_thai"] == NS:
        return "khong_ho_tro"
    if d["trang_thai"] == LABEL:
        return "sai_loai"
    if d["trang_thai"] == PART:
        return "sai_bien_" + d["chi_tiet"].split("|")[0]
    return "bo_sot_co_nguon_bat" if any(m in khac_dung for m in ("R", "A", "B")) else "bo_sot_moi_nguon"


def hp_sot(kq, records_hp):
    """Mọi đáp án Hp không OK, kèm nguyên nhân (theo bằng chứng), chỗ cần duyệt, mã khác đúng. Kiểm số LO = lộ hoàn toàn của Hp."""
    rec = {r["id"]: r for r in records_hp}
    rows, dem_nn, nn_x_loai, theo_che, theo_cd = [], Counter(), defaultdict(Counter), Counter(), Counter()
    ds_hp = kq["Hp"]["dap_an"]
    for i, d in enumerate(ds_hp):
        if d["trang_thai"] == OK:
            continue
        r = rec[d["doc_id"]]
        khac = [m for m in CAC_MA_KHAC_DUNG if kq[m]["dap_an"][i]["trang_thai"] == OK]
        cd = _trong_can_duyet(r["text"], d, r.get("suspects", []))
        nn = _nguyen_nhan(d, khac)
        dem_nn[nn] += 1
        nn_x_loai[nn][d["loai"]] += 1
        theo_che[d["che"]] += 1
        theo_cd[cd] += 1
        rows.append([d["entity_id"], d["doc_key"], d["nguon_an"], d["ho_an"], d["loai"], d["start"], d["end"], d["trang_thai"],
                     d["chi_tiet"], d["che"], cd, "|".join(khac), nn] + _du_doan_cot(d["du_doan"]))
    n_lo = aggregate([counts(r) for r in records_hp])[6]            # lộ hoàn toàn của Hp tính lại độc lập bằng counts()/protection
    if theo_che[LO] != n_lo:
        raise KiemTraLoi(f"Hp-sot: số dòng che = LO ({theo_che[LO]}) khác số đáp án lộ hoàn toàn của Hp ({n_lo}).")
    ket = {"so_dap_an_hp_khong_ok": len(rows), "so_dap_an": len(ds_hp), "so_ok": len(ds_hp) - len(rows),
           "theo_nguyen_nhan": {k: dem_nn[k] for k in NGUYEN_NHAN_HP_SOT},
           "nguyen_nhan_x_loai": {k: {l: v[l] for l in tb.NHAN_14 if v[l]} for k, v in nn_x_loai.items()},
           "theo_che": {c: theo_che[c] for c in CHE}, "theo_trong_can_duyet": {k: theo_cd[k] for k in ("trung_khop", "cham", "khong")},
           "kiem_lo_hoan_toan": {"so_dong_che_LO": theo_che[LO], "lo_hoan_toan_hp": n_lo, "khop": True},
           "dinh_nghia_nguyen_nhan": NGUYEN_NHAN_HP_SOT, "nguyen_nhan_khac": GHI_CHU_NGUYEN_NHAN,
           "trong_can_duyet": ("trung_khop: có chỗ cần duyệt khớp chặt (đầu, cuối, loại); cham: chạm ≥ 1 ký tự không phải khoảng trắng "
                               "(không xét loại); khong: còn lại. Chỉ tính `suspects` của Hp (chưa chấp nhận).")}
    return ket, rows


def tom_tat_b8(ab, ghp, sot):
    ve = lambda x: "|".join(x)  # noqa: E731
    dong = []
    for ten in ("chi_openmed_dung", "chi_gliner_dung", "ca_hai_dung", "ca_hai_bo_sot"):
        n = ab["nhom"][ten]
        dong.append({"nhom": TEN_NHOM_AB[ten], "so": n["so"], "so_phu": "", "don_vi": "đáp án",
                     "vi_du": n["vi_du"], "ghi_chu": f"G còn OK: {n['g_con_ok']}; theo loại: {json.dumps(n['theo_loai'], ensure_ascii=False)}"})
    kp, lf, lm, tf = ghp["luat_khoi_phuc_FN"], ghp["luat_loai_FP"], ghp["luat_lam_mat_TP"], ghp["luat_them_FP"]
    dong += [
        {"nhom": "G → H′: luật khôi phục FN", "so": kp["so"], "so_phu": "", "don_vi": "đáp án",
         "vi_du": kp["vi_du"], "ghi_chu": f"ADD {kp['ADD']}; CORRECT {kp['CORRECT']}"},
        {"nhom": "G → H′: luật loại FP", "so": lf["so"], "so_phu": "", "don_vi": "dự đoán", "vi_du": lf["vi_du"], "ghi_chu": ""},
        {"nhom": "G → H′: luật làm mất TP / thêm FP", "so": lm["so"], "so_phu": tf["so"], "don_vi": "đáp án (mất TP); dự đoán (thêm FP)",
         "vi_du": lm["vi_du"] + tf["vi_du"], "ghi_chu": f"mất TP {lm['so']}; thêm FP {tf['so']}"},
        {"nhom": "H′ → I: TP mới / TP mất / FP thay đổi", "so": NA, "so_phu": NA, "don_vi": "", "vi_du": [],
         "ghi_chu": tn.THONG_BAO_CHO_CHOT},
        {"nhom": "H′ vẫn bỏ sót", "so": sot["so_dap_an_hp_khong_ok"], "so_phu": "", "don_vi": "đáp án", "vi_du": [],
         "ghi_chu": "; ".join(f"{k} {v}" for k, v in sot["theo_nguyen_nhan"].items() if v)}]
    csv_rows = [[d["nhom"], d["so"], d["so_phu"], d["don_vi"], ve(d["vi_du"]), d["ghi_chu"]] for d in dong]
    return dong, csv_rows


COT_B8_TOM_TAT = ["Nhóm kết quả", "Số", "Số phụ", "Đơn vị", "Ví dụ (entity_id)", "Ghi chú"]


def tinh_b8(settings, nguon, kiem, kq, khop, an, records):
    bang, ma_list = 8, list(MA_NGUON[8])
    can_chinh(kq, ma_list)
    nid = fp_gop(kq, ma_list)
    ab, rows_ab = phan_hoach_ab(kq)
    ket_ab = {**_khung_ket_qua(settings, bang, "AB"), "n_tai_lieu": kq["A"]["n_tai_lieu"], "n_dap_an": len(kq["A"]["dap_an"]), **ab,
              "g": "G = hợp A và B đã bỏ chồng lấn (đã lưu); cột `G_con_OK` cho biết G còn OK ở nhóm đó.",
              "phep_kiem": {m: khop[m] for m in ("A", "B", "G")}}
    manifest = _manifest(settings, nguon, kiem, bang, "AB", ["A", "B", "G"], {m: khop[m] for m in ("A", "B", "G")}, {})
    tb._ghi_ma(settings, bang, "AB", ket_ab, COT_B8_AB, rows_ab, manifest)
    ct = chuyen_doi(kq["G"], kq["Hp"], nid)
    ghp = nhom_g_hp(ct)
    ket_ghp = {**_khung_ket_qua(settings, bang, "G-Hp"), "truoc": "G", "sau": "Hp", "n_tai_lieu": kq["G"]["n_tai_lieu"],
               "n_dap_an": len(ct["dap_an"]), "nhom": ghp, "tom_tat_chuyen_doi": ct["tom_tat"],
               "phep_kiem": {m: khop[m] for m in ("G", "Hp")}, "rule_id": CHUA_RULE_ID,
               "ho_tro_mau_thuan": {m: kq[m]["ho_tro_mau_thuan"] for m in ("G", "Hp")}}
    manifest = _manifest(settings, nguon, kiem, bang, "G-Hp", ["G", "Hp"], {m: khop[m] for m in ("G", "Hp")},
                         {"rule_id": CHUA_RULE_ID})
    tb._ghi_ma(settings, bang, "G-Hp", ket_ghp, COT_B8_GHP, _dong_nhom_ghp(ct), manifest)
    sot, rows_sot = hp_sot(kq, records["Hp"])
    ket_sot = {**_khung_ket_qua(settings, bang, "Hp-sot"), "n_tai_lieu": kq["Hp"]["n_tai_lieu"], **sot,
               "phep_kiem": khop["Hp"], "ho_tro_mau_thuan": kq["Hp"]["ho_tro_mau_thuan"]}
    ma_khac = list(CAC_MA_KHAC_DUNG) + ["Hp"]
    manifest = _manifest(settings, nguon, kiem, bang, "Hp-sot", ma_khac, {m: khop[m] for m in ma_khac}, {})
    tb._ghi_ma(settings, bang, "Hp-sot", ket_sot, COT_B8_SOT, rows_sot, manifest)
    print(f"B8-AB: " + ", ".join(f"{TEN_NHOM_AB[k]} {v['so']} (G còn OK {v['g_con_ok']})" for k, v in ab["nhom"].items()), flush=True)
    print(f"B8-G-Hp: khôi phục FN {ghp['luat_khoi_phuc_FN']['so']}, loại FP {ghp['luat_loai_FP']['so']}, "
          f"làm mất TP {ghp['luat_lam_mat_TP']['so']}, thêm FP {ghp['luat_them_FP']['so']}", flush=True)
    print(f"B8-Hp-sot: {sot['so_dap_an_hp_khong_ok']}/{sot['so_dap_an']} đáp án Hp không OK; nguyên nhân "
          + ", ".join(f"{k} {v}" for k, v in sot["theo_nguyen_nhan"].items() if v), flush=True)
    return {"ab": ab, "ghp": ghp, "sot": sot, "nid": nid}


def tong_hop_b8(settings, res):
    bang, run_id = 8, settings.get("run_id", tb.RUN_ID_NGUON)
    folder = tn.thu_muc_tong_hop(settings["run_dir"], bang)
    folder.mkdir(parents=True, exist_ok=True)
    dong, csv_rows = tom_tat_b8(res["ab"], res["ghp"], res["sot"])
    tn._ghi_csv(folder / tb.ten_tong(bang, run_id, "tom-tat", ".csv"), COT_B8_TOM_TAT, csv_rows)
    tong = {"schema": 1, "bang": bang, "ten_bang": tn.BANG[bang][0], "run_id": run_id,
            "nguon_run_id": settings.get("nguon_run_id", tb.RUN_ID_NGUON), "tao_luc_utc": datetime.now(timezone.utc).isoformat(),
            "cot": COT_B8_TOM_TAT, "dong": dong, "ky_hieu": {NA: "không áp dụng (F, I chờ trưởng nhóm chốt)"},
            "rule_id": CHUA_RULE_ID, "nguyen_nhan_khac": GHI_CHU_NGUYEN_NHAN, "chua_do": CHUA_DO,
            "dinh_nghia_trang_thai": DINH_NGHIA_TRANG_THAI, "anh_danh": DINH_NGHIA_ANH_DANH, "ghi_chu": GHI_CHU_DU_LIEU}
    write_json(folder / tb.ten_tong(bang, run_id, "tom-tat", ".json"), tong)
    return tong


# --------------------------------------------------------------------------------------- tệp bằng chứng (PRIVATE)

COT_BANG_CHUNG = ["loai_dong", "entity_id", "doc_key", "ma", "start", "end", "loai", "nguon_an", "ho_an", "id_goc", "folder_goc",
                  "family_goc", "chu"]


def ten_bang_chung(bang, run_id):
    return f"B{bang}_bang-chung_{run_id}_PRIVATE.csv"


def ghi_bang_chung(settings, bang, records_by_ma, kq, an, ma_list, nid):
    """Ánh xạ doc_key → id/folder/family gốc và chữ của đáp án, dự đoán chưa ghép, FP gộp (chỉ khoảng chữ của thực thể, không ngữ cảnh).
    CHỈ lưu Drive cho trưởng nhóm, không vào zip."""
    run_id = settings.get("run_id", tb.RUN_ID_NGUON)
    folder = tn.thu_muc_tong_hop(settings["run_dir"], bang)
    folder.mkdir(parents=True, exist_ok=True)
    recs = {r["id"]: r for r in records_by_ma[ma_list[0]]}
    rows = []
    for rid in sorted(recs):
        r = recs[rid]
        rows.append(["TAI_LIEU", "", an["doc_key"][rid], "", "", "", "", an["nguon"][r["folder"]], an["ho"][r.get("family", rid)], rid,
                     r["folder"], r.get("family", rid), ""])
    for d in kq[ma_list[0]]["dap_an"]:
        rows.append(["DAP_AN", d["entity_id"], d["doc_key"], "", d["start"], d["end"], d["loai"], d["nguon_an"], d["ho_an"], "", "",
                     "", recs[d["doc_id"]]["text"][d["start"]:d["end"]]])
    for ma in ma_list:
        for f in kq[ma]["fp"]:
            rows.append(["DU_DOAN", f["id"], f["doc_key"], ma, f["start"], f["end"], f["type"], f["nguon_an"], f["ho_an"], "", "", "",
                         recs[f["doc_id"]]["text"][f["start"]:f["end"]]])
    doc_id_theo_key = {v: k for k, v in an["doc_key"].items()}
    for (dk, s, e, t), id_ in nid.items():
        rows.append(["FP_GOP", id_, dk, "", s, e, t, "", "", "", "", "", recs[doc_id_theo_key[dk]]["text"][s:e]])
    path = folder / ten_bang_chung(bang, run_id)
    tn._ghi_csv(path, COT_BANG_CHUNG, rows)
    return path


# --------------------------------------------------------------------------------------- zip, Drive

def tep_tong_hop(bang, run_id):
    n = tb.ten_tong
    if bang == 5:
        return [n(5, run_id, "ma-tran", ".csv"), n(5, run_id, "tom-tat", ".csv"), n(5, run_id, "tom-tat", ".json")]
    if bang == 6:
        return [n(6, run_id, "ma-tran", ".csv"), n(6, run_id, "ma-tran-che", ".csv"), n(6, run_id, "tom-tat", ".csv"),
                n(6, run_id, "tom-tat", ".json")]
    return [n(8, run_id, "tom-tat", ".csv"), n(8, run_id, "tom-tat", ".json")]


def tao_zip(settings, bang):
    """Zip mọi tệp không PRIVATE xếp sẵn đúng cây `Bảng n - .../B<n>-<mã> - <mô tả>/ket-qua/...` + tệp tổng hợp ở gốc thư mục bảng."""
    run, run_id = Path(settings["run_dir"]), settings.get("run_id", tb.RUN_ID_NGUON)
    folder = tn.thu_muc_tong_hop(run, bang)
    zip_path = folder / tb.ten_zip(bang, run_id)
    bang_dir = tn.thu_muc_bang_ten(bang)
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in tep_tong_hop(bang, run_id):
            archive.write(folder / name, f"{bang_dir}/{name}")
        for ma in MA_KET_QUA[bang]:
            src = tn.thu_muc_ket_qua(run, bang, ma)
            if not src.is_dir():
                continue
            for path in sorted(src.iterdir()):
                if path.is_file() and "PRIVATE" not in path.name:
                    archive.write(path, f"{bang_dir}/{tn.duong_dan(bang, ma)[1]}/{tn.THU_MUC_KET_QUA}/{path.name}")
    return zip_path


def luu_drive(service, parent_id, bang, run_id, run_dir, *, media_factory=None):
    """Một lần đăng nhập: mỗi mã kết quả đã có lên `<parent>/ViGuard-thuc-nghiem/<bảng>/<B<n>-mã - mô tả>/<run_id>/` (ba tệp, không có
    PRIVATE); tệp tổng hợp, zip VÀ tệp bằng chứng PRIVATE lên `.../<bảng>/<run_id>/`. Kiểm MD5. Chỉ thêm/cập nhật tệp cùng tên."""
    from benchmark_drive import ensure_folder

    media_factory = tn._media(media_factory)
    tn._kiem_cha(service, parent_id)
    run = Path(run_dir)
    receipts, bo_qua = {}, []
    for ma in MA_KET_QUA[bang]:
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
    files = [folder_bang / n for n in tep_tong_hop(bang, run_id)] + [folder_bang / tb.ten_zip(bang, run_id),
                                                                     folder_bang / ten_bang_chung(bang, run_id)]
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


# --------------------------------------------------------------------------------------- điều phối

def kiem(settings, bang=None):
    """Đọc nguồn và kiểm (chính hàm của Bảng 2, 7); ghi `kiem_tra_nguon_b<n>.json`. Trả (nguon, báo cáo)."""
    bang = bang or settings["bang"]
    return tb.kiem({**settings, "bang": bang, "ma_list": ma_can(bang)})


def tinh(settings, bang=None):
    """Kiểm nguồn rồi tính Bảng 5, 6 hoặc 8; ghi tệp từng mã, tệp tổng hợp, tệp bằng chứng PRIVATE và zip. Trả (tổng hợp, đường dẫn zip)."""
    bang = bang or settings["bang"]
    settings = {**settings, "bang": bang, "ma_list": ma_can(bang)}
    nguon, bao_cao = kiem(settings, bang)
    ma_list = ma_can(bang)
    records = {m: sorted(nguon[m]["records"], key=lambda r: r["id"]) for m in ma_list}
    an = an_danh(records[ma_list[0]])
    kq = {m: phan_tich_ma(records[m], m, an) for m in ma_list}
    khop = {m: kiem_khop(m, kq[m], records[m]) for m in ma_list}
    print("PHÉP KIỂM KHỚP QUA (OK = TP chặt, FP = dự đoán − TP, KIN/MOT_PHAN/LO = protection):", ", ".join(
        f"{m} TP {khop[m]['phan_tich']['tp']} FP {khop[m]['so_fp_chat']} LO {khop[m]['phan_tich']['lo_hoan_toan']}" for m in ma_list),
        flush=True)
    if bang == 5:
        res = tinh_b5(settings, nguon, bao_cao, kq, khop, an)
        tong = tong_hop_b5(settings, kq)
    elif bang == 6:
        res = tinh_b6(settings, nguon, bao_cao, kq, khop, an)
        tong = tong_hop_b6(settings, kq, res["chuyen"], res["nid"])
    else:
        res = tinh_b8(settings, nguon, bao_cao, kq, khop, an, records)
        tong = tong_hop_b8(settings, res)
    chung = ghi_bang_chung(settings, bang, records, kq, an, ma_list, res["nid"])
    zip_path = tao_zip(settings, bang)
    print("Tổng hợp:", ", ".join(tep_tong_hop(bang, settings.get("run_id", tb.RUN_ID_NGUON))), flush=True)
    print("Zip kết quả (không có PRIVATE):", zip_path, flush=True)
    print("Tệp bằng chứng PRIVATE (chỉ lưu Drive, không chia sẻ):", chung.name, flush=True)
    return tong, zip_path


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("step", choices=["kiem", "tinh"])
    ap.add_argument("--settings", type=Path, required=True)
    ap.add_argument("--bang", type=int, choices=list(CAC_BANG))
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
