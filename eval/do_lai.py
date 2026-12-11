"""Đo kiến trúc nhận diện lai (Q17, CK07a bảng bổ trợ + số đo cho CK07f) trên bộ giả VL03 (eval/data, 12 tài liệu giả).

Cấu hình (cùng dữ liệu, cùng bộ nhớ đệm mô hình):
  R   regex định danh + nhãn phòng ban            A   OpenMed đứng một mình (như bo_do_thu_hai_mot_minh)
  E   detect() hiện tại                           E_lop2_chap_nhan_het   luồng cũ + chấp nhận hết nghi ngờ (ngưỡng 0,5)
  H_lai@<sàn>   detect_hybrid(...).entities cho mỗi sàn ứng viên GLiNER, kèm hai cận người duyệt của H:
                chap_nhan_het (thêm mọi chỗ cần duyệt) và ly_tuong (chỉ thêm chỗ cần duyệt chạm đáp án).

Ngoài ra: bảng bổ trợ (CK07a), kiểm "tự che của H chứa tự che của E" theo ký tự, thời gian đầu-cuối và RAM.
Đây là số THĂM DÒ trên bộ giả do dự án tự sinh, không phải kiểm chứng độc lập, không thay số chính thức.
Đầu ra chỉ có số đếm, mã tài liệu, vị trí; không ghi văn bản tài liệu.

Chạy (cần gliner, torch, transformers, psutil, google-re2 theo constraints.txt; không cần mạng):

    HF_HUB_OFFLINE=1 HF_HUB_CACHE=<mo-hinh>/hf-cache python eval/do_lai.py --models <mo-hinh> --out eval/runs/lai
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "engine"))
sys.path.insert(0, str(HERE))

from chay_danh_gia import POLICY, CachedModel, cfg_regex, cpu_name, load_data, strip_accents  # noqa: E402
from do_bo_do_thu_hai import CachedWords, accept, add_status, spans_of, status_by_type, touches  # noqa: E402
from metrics import Span, detection_scores, protection, protection_summary  # noqa: E402
from viguard_engine import (  # noqa: E402
    GlinerModel,
    TokenClassifierModel,
    detect,
    detect_hybrid,
    find_suspects,
    gliner_candidates,
    normalize,
    openmed_candidates,
)
from viguard_engine.detect import _drop_excluded, _rule_entities  # noqa: E402
from viguard_engine.ner import BELOW_THRESHOLD_FLAG, labels_from_policy  # noqa: E402

OM_MIN = 0.5                                  # ngưỡng nguồn OpenMed (mặc định của engine, không đổi)
OM_KHONG_CHE = frozenset({"NGAY_SINH", "DINH_DANH"})   # loại OpenMed trả về nhưng ViGuard không che (Q5)
NGUONG_NHO = 0.02                             # "nhỏ" = dưới 2% số thực thể đáp án (Q13)
FLAG_DONG_THUAN, FLAG_XUNG_DOT = "dong_thuan", "xung_dot"

NHOM = ["chi_openmed", "chi_gliner_dat", "chi_gliner_duoi", "gliner_duoi_va_openmed", "ca_hai", "khong_mo_hinh"]
TEN_NHOM = {
    "chi_openmed": "Chỉ OpenMed",
    "chi_gliner_dat": "Chỉ GLiNER (đạt ngưỡng)",
    "chi_gliner_duoi": "Chỉ GLiNER dưới ngưỡng",
    "gliner_duoi_va_openmed": "GLiNER dưới ngưỡng + OpenMed (đồng thuận dưới ngưỡng)",
    "ca_hai": "Cả hai (GLiNER đạt ngưỡng + OpenMed)",
    "khong_mo_hinh": "Không mô hình nào",
}


# --- Bảng bổ trợ (CK07a) ---

def danh_dau_dap_an(text: str, gold: list[Span], rules, g_dat, g_duoi, om) -> list[dict]:
    """Với mỗi đáp án: nguồn nào chạm (>= 1 ký tự không phải khoảng trắng). Bản `_cl` chỉ tính ứng viên cùng loại đáp án."""
    om = [e for e in om if e.type not in OM_KHONG_CHE]   # chỉ loại ViGuard che
    rows = []
    for g in gold:
        row = {"start": g.start, "end": g.end, "loai": g.type}
        for hau_to, cung_loai in (("", False), ("_cl", True)):
            for key, items in (("luat", rules), ("g_dat", g_dat), ("g_duoi", g_duoi), ("om", om)):
                row[key + hau_to] = any(
                    touches(text, e.start, e.end, g) and (not cung_loai or e.type == g.type) for e in items)
        rows.append(row)
    return rows


def phan_nhom(row: dict, hau_to: str = "") -> str:
    """Sáu nhóm loại trừ nhau, đủ mọi trường hợp (GLiNER đạt ngưỡng ưu tiên hơn GLiNER dưới ngưỡng)."""
    dat, duoi, om = row["g_dat" + hau_to], row["g_duoi" + hau_to], row["om" + hau_to]
    if dat:
        return "ca_hai" if om else "chi_gliner_dat"
    if duoi:
        return "gliner_duoi_va_openmed" if om else "chi_gliner_duoi"
    return "chi_openmed" if om else "khong_mo_hinh"


def tong_hop_bo_tro(rows: list[dict], cung_loai: bool = False) -> dict:
    """Đếm theo nhóm, tách "luật đã bắt" / "luật không bắt"; tỉ lệ trên tổng đáp án; cờ "nhỏ" (< 2%)."""
    hau_to = "_cl" if cung_loai else ""
    tong = len(rows)
    out: dict = {"tong_dap_an": tong, "nguong_nho": NGUONG_NHO, "nhom": {}, "theo_loai": {}}
    for nhom in NHOM:
        sel = [r for r in rows if phan_nhom(r, hau_to) == nhom]
        bat = sum(1 for r in sel if r["luat" + hau_to])
        khong = len(sel) - bat
        out["nhom"][nhom] = {
            "tong": len(sel), "luat_bat": bat, "luat_khong_bat": khong,
            "ti_le_tong": len(sel) / tong if tong else 0.0,
            "ti_le_luat_bat": bat / tong if tong else 0.0,
            "ti_le_luat_khong_bat": khong / tong if tong else 0.0,
            "nho_tong": (len(sel) / tong if tong else 0.0) < NGUONG_NHO,
            "nho_luat_khong_bat": (khong / tong if tong else 0.0) < NGUONG_NHO,
        }
    for r in rows:
        d = out["theo_loai"].setdefault(r["loai"], {n: 0 for n in NHOM})
        d[phan_nhom(r, hau_to)] += 1
    return out


# --- Kiểm chứa phần cũ ---

def kiem_chua(text: str, cu: list, moi: list) -> dict:
    """Tập ký tự tự che của `moi` có chứa tập ký tự tự che của `cu` không. Trả số ký tự thiếu (tất cả / không phải khoảng trắng)."""
    chars_cu = {i for e in cu for i in range(e.start, e.end)}
    chars_moi = {i for e in moi for i in range(e.start, e.end)}
    thieu = chars_cu - chars_moi
    return {"thieu": len(thieu), "thieu_khong_khoang_trang": sum(1 for i in thieu if not text[i].isspace())}


# --- Chỉ số mỗi cấu hình ---

def chi_so(docs: list[dict], texts: list[str], preds: list[list[Span]]) -> dict:
    """F2 khớp chặt (micro), chồng lấn, che kín, lộ hoàn toàn (tỉ lệ và số), theo loại. Không xét văn bản ra ngoài."""
    pairs = [(d["gold"], p) for d, p in zip(docs, preds)]
    strict, overlap = detection_scores(pairs, "strict"), detection_scores(pairs, "overlap")
    bm = protection_summary([protection(t, d["gold"], p) for d, t, p in zip(docs, texts, preds)])
    status: dict = {}
    for d, t, p in zip(docs, texts, preds):
        add_status(status, status_by_type(t, d["gold"], p))
    theo_loai = {}
    for typ in sorted({g.type for d in docs for g in d["gold"]}):
        s, st = strict["theo_loai"].get(typ, {}), status.get(typ, {"kin": 0, "mot_phan": 0, "lo": 0})
        theo_loai[typ] = {"dap_an": st["kin"] + st["mot_phan"] + st["lo"], "kin": st["kin"], "mot_phan": st["mot_phan"],
                          "lo": st["lo"], "f2_chat": s.get("f2", 0.0), "recall_chat": s.get("recall", 0.0),
                          "precision_chat": s.get("precision", 0.0)}
    return {
        "f2_chat": strict["tong"]["f2"], "precision_chat": strict["tong"]["precision"],
        "recall_chat": strict["tong"]["recall"], "f2_chong_lan": overlap["tong"]["f2"],
        "che_kin": bm["che_kin"], "ti_le_che_kin": bm["ti_le_che_kin"],
        "lo_hoan_toan": bm["lo_hoan_toan"], "ti_le_lo_hoan_toan": bm["ti_le_lo_hoan_toan"],
        "lo_mot_phan": bm["lo_mot_phan"], "ti_le_lo_mot_phan": bm["ti_le_lo_mot_phan"],
        "ti_le_che_thua": bm["ti_le_che_thua"], "so_thuc_the": bm["so_thuc_the"], "theo_loai": theo_loai,
    }


def thong_ke_duyet(docs: list[dict], texts: list[str], sus_per_doc: list[list]) -> dict:
    """Số chỗ cần duyệt và độ chính xác (chỗ cần duyệt chạm đáp án ít nhất một ký tự, không xét loại)."""
    n = sum(len(s) for s in sus_per_doc)
    hit = sum(1 for d, t, ss in zip(docs, texts, sus_per_doc) for s in ss
              if any(touches(t, s.start, s.end, g) for g in d["gold"]))
    return {"so_cho": n, "cham_dap_an": hit, "do_chinh_xac": hit / n if n else None,
            "tb_moi_tai_lieu": n / len(docs) if docs else 0.0}


def hits_of(text: str, gold: list[Span], sus: list) -> list:
    return [s for s in sus if any(touches(text, s.start, s.end, g) for g in gold)]


# --- Chạy một biến thể văn bản ---

def chay_bien_the(docs: list[dict], text_of, gl, words, floors: list[float], policy: dict = POLICY) -> tuple[dict, dict]:
    """Trả (kết quả tổng hợp, chi tiết đáp án theo sàn). Mô hình truyền vào có thể là bản có bộ nhớ đệm."""
    texts = [text_of(d) for d in docs]
    for t in texts:
        assert normalize(t) == t, "văn bản phải là NFC để vị trí khớp đáp án"
    exclude = policy.get("exclude") or []
    labels = labels_from_policy(policy)

    e_ents = [detect(t, policy, gl) for t in texts]
    cfgs: dict = {
        "R": {"mo_ta": "Regex định danh + nhãn phòng ban",
              **chi_so(docs, texts, [spans_of(cfg_regex(t, None)) for t in texts])},
        "E": {"mo_ta": "detect() hiện tại (luồng cũ)", **chi_so(docs, texts, [spans_of(e) for e in e_ents])},
    }
    alone = [find_suspects(t, [], words, min_score=OM_MIN) for t in texts]
    cfgs["A"] = {"mo_ta": "OpenMed đứng một mình", **chi_so(docs, texts, [spans_of(a) for a in alone]),
                 "can_duyet": thong_ke_duyet(docs, texts, alone)}
    sus_e = [find_suspects(t, e, words, min_score=OM_MIN) for t, e in zip(texts, e_ents)]
    cfgs["E_lop2_chap_nhan_het"] = {
        "mo_ta": "Luồng cũ + lớp 2 chấp nhận hết nghi ngờ (0,5)",
        **chi_so(docs, texts, [accept(e, s) for e, s in zip(e_ents, sus_e)]),
        "can_duyet": thong_ke_duyet(docs, texts, sus_e)}

    om_all = [openmed_candidates(t, words, min_score=OM_MIN) for t in texts]
    rules_all = [_drop_excluded(_rule_entities(t, policy), exclude) for t in texts]
    bo_tro, chi_tiet, chua_cu = {}, {}, {}
    for floor in floors:
        key = f"{floor:.2f}"
        h = [detect_hybrid(t, policy, gl, words, candidate_floor=floor, second_min_score=OM_MIN) for t in texts]
        h_ents = [x.entities for x in h]
        sus = [x.suspects for x in h]
        hit = [hits_of(t, d["gold"], s) for d, t, s in zip(docs, texts, sus)]
        cduyet = thong_ke_duyet(docs, texts, sus)
        cduyet["dong_thuan"] = sum(1 for es in h_ents for e in es if FLAG_DONG_THUAN in e.flags)
        cduyet["xung_dot"] = sum(1 for es in h_ents for e in es if FLAG_XUNG_DOT in e.flags)
        cfgs[f"H_lai@{key}"] = {"mo_ta": f"Kiến trúc lai, sàn ứng viên GLiNER {floor:.2f} (phần tự che)",
                                **chi_so(docs, texts, [spans_of(e) for e in h_ents]), "can_duyet": cduyet}
        cfgs[f"H_lai@{key}_chap_nhan_het"] = {
            "mo_ta": f"H@{key} + người duyệt chấp nhận hết",
            **chi_so(docs, texts, [accept(e, s) for e, s in zip(h_ents, sus)])}
        cfgs[f"H_lai@{key}_ly_tuong"] = {
            "mo_ta": f"H@{key} + người duyệt lý tưởng (chỉ chỗ chạm đáp án)",
            **chi_so(docs, texts, [accept(e, h_) for e, h_ in zip(h_ents, hit)])}

        vi_pham = []
        for d, t, e, hh in zip(docs, texts, e_ents, h_ents):
            r = kiem_chua(t, e, hh)
            if r["thieu"]:
                vi_pham.append({"tai_lieu": d["ten"], **r})
        chua_cu[key] = {"so_tai_lieu": len(docs), "so_tai_lieu_vi_pham": len(vi_pham), "chi_tiet": vi_pham}

        rows = []
        for d, t, rules, om in zip(docs, texts, rules_all, om_all):
            cand = gliner_candidates(t, gl, labels, floor=floor)
            cand = _drop_excluded(cand, exclude)
            g_dat = [e for e in cand if BELOW_THRESHOLD_FLAG not in e.flags]
            g_duoi = [e for e in cand if BELOW_THRESHOLD_FLAG in e.flags]
            for r in danh_dau_dap_an(t, d["gold"], rules, g_dat, g_duoi, om):
                rows.append({"tai_lieu": d["ten"], **r})
        bo_tro[key] = {"cham": tong_hop_bo_tro(rows), "cham_cung_loai": tong_hop_bo_tro(rows, cung_loai=True)}
        chi_tiet[key] = rows
    return {"cau_hinh": cfgs, "bang_bo_tro": bo_tro, "kiem_chua_phan_cu": chua_cu}, chi_tiet


# --- Thời gian, RAM ---

def rss_mb() -> float:
    import psutil

    return psutil.Process().memory_info().rss / 2**20


def dinh_rss_mb() -> float | None:
    """Đỉnh RSS của tiến trình từ lúc khởi động (Windows: peak_wset; Linux: ru_maxrss)."""
    import psutil

    peak = getattr(psutil.Process().memory_info(), "peak_wset", None)
    if peak:
        return peak / 2**20
    try:
        import resource

        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    except ImportError:
        return None


def do_gio(texts: list[str], chay_e, chay_h) -> dict:
    """Giây mỗi tài liệu đầu-cuối của E và H, lượt riêng (E hết rồi tới H), mô hình KHÔNG có bộ nhớ đệm."""
    out: dict = {}
    for ten, fn in (("E", chay_e), ("H", chay_h)):
        secs, rss = [], []
        for t in texts:
            t0 = time.perf_counter()
            fn(t)
            secs.append(time.perf_counter() - t0)
            rss.append(rss_mb())
        out[ten] = {"s_moi_tai_lieu": sum(secs) / len(secs), "s_tong": sum(secs), "s_max": max(secs),
                    "rss_max_mb": max(rss), "tung_tai_lieu": secs}
    out["so_tu_tb"] = sum(len(t.split()) for t in texts) / len(texts)
    return out


# --- Báo cáo ---

def fmt(x, pct: bool = True) -> str:
    return "-" if x is None else (f"{100 * x:.1f}%" if pct else f"{x:.3f}")


def khoa_dong(k: dict | None) -> str:
    """Một dòng về trạng thái khóa cấu hình (eval/khoa_cau_hinh_lai.py): khop / khong_khop (+ tệp khác) / chua_khoa."""
    if not k:
        return "Khóa cấu hình: không xác định."
    if k["trang_thai"] == "khop":
        return f"Khóa cấu hình: **khop** (tong `{k['tong'][:16]}…`); engine, mô hình và tham số giống lúc khóa."
    if k["trang_thai"] == "chua_khoa":
        return "Khóa cấu hình: **chua_khoa** (chưa có eval/cau_hinh_lai.khoa.json)."
    return "Khóa cấu hình: **khong_khop**; khác: " + "; ".join(k["khac"])


def viet_bao_cao(rep: dict) -> str:
    L = ["# Đo kiến trúc lai (thăm dò, bộ giả VL03)", "",
         f"Dữ liệu: {rep['du_lieu']['so_tai_lieu']} tài liệu giả, {rep['du_lieu']['so_thuc_the']} thực thể. "
         f"Sàn ứng viên GLiNER: {', '.join(rep['giao_thuc']['san'])}; OpenMed: `first`, ngưỡng {rep['giao_thuc']['openmed_min']}. "
         "**Không phải kiểm chứng độc lập; không thay số chính thức.**", "", khoa_dong(rep.get("khoa")), ""]
    for var, r in rep["bien_the"].items():
        L += [f"## Văn bản {var}", "", "### So sánh cấu hình", "",
              "| Cấu hình | F2 chặt | F2 chồng lấn | Che kín | Lộ hoàn toàn | Che thừa | Cần duyệt/tài liệu | Độ chính xác chỗ cần duyệt |",
              "|---|---|---|---|---|---|---|---|"]
        for k, c in r["cau_hinh"].items():
            cd = c.get("can_duyet")
            L.append(f"| {k} | {c['f2_chat']:.3f} | {c['f2_chong_lan']:.3f} | {fmt(c['ti_le_che_kin'])} | "
                     f"{fmt(c['ti_le_lo_hoan_toan'])} ({c['lo_hoan_toan']}) | {fmt(c['ti_le_che_thua'])} | "
                     f"{'-' if not cd else format(cd['tb_moi_tai_lieu'], '.1f')} | "
                     f"{'-' if not cd else fmt(cd['do_chinh_xac'])} |")
        L += ["", "Cờ trên phần tự che của H: " + "; ".join(
            f"sàn {k.split('@')[1]}: {c['can_duyet']['dong_thuan']} đồng thuận, {c['can_duyet']['xung_dot']} xung đột"
            for k, c in r["cau_hinh"].items() if k.startswith("H_lai@") and "_" not in k.split("@")[1]), ""]

        L += ["### Theo loại (che kín / đáp án; F2 chặt): E so với H", ""]
        hk = next(k for k in r["cau_hinh"] if k.startswith("H_lai@") and "_" not in k.split("@")[1])
        L += [f"| Loại | Đáp án | E che kín | E F2 | {hk} che kín | {hk} F2 |", "|---|---|---|---|---|---|"]
        for typ, e in r["cau_hinh"]["E"]["theo_loai"].items():
            h = r["cau_hinh"][hk]["theo_loai"][typ]
            L.append(f"| {typ} | {e['dap_an']} | {e['kin']} | {e['f2_chat']:.3f} | {h['kin']} | {h['f2_chat']:.3f} |")

        for key, bt in r["bang_bo_tro"].items():
            for ten_bang, b in (("chạm bất kỳ loại ViGuard che", bt["cham"]), ("chạm cùng loại đáp án", bt["cham_cung_loai"])):
                L += ["", f"### Bảng bổ trợ, sàn GLiNER {key} ({ten_bang}; {b['tong_dap_an']} đáp án; nhỏ = dưới 2%)", "",
                      "| Nhóm | Tổng | % | Luật đã bắt | Luật không bắt | % (luật không bắt) |", "|---|---|---|---|---|---|"]
                for nhom in NHOM:
                    n = b["nhom"][nhom]
                    L.append(f"| {TEN_NHOM[nhom]} | {n['tong']} | {fmt(n['ti_le_tong'])}{' (nhỏ)' if n['nho_tong'] else ''} | "
                             f"{n['luat_bat']} | {n['luat_khong_bat']} | "
                             f"{fmt(n['ti_le_luat_khong_bat'])}{' (nhỏ)' if n['nho_luat_khong_bat'] else ''} |")
        L += ["", "### Kiểm tự che của H chứa tự che của E (theo ký tự)", "",
              "| Sàn | Tài liệu vi phạm / tổng | Chi tiết |", "|---|---|---|"]
        for key, c in r["kiem_chua_phan_cu"].items():
            chi = "; ".join("{}: thiếu {} ký tự ({} không phải khoảng trắng)".format(
                x["tai_lieu"], x["thieu"], x["thieu_khong_khoang_trang"]) for x in c["chi_tiet"]) or "-"
            L.append(f"| {key} | {c['so_tai_lieu_vi_pham']} / {c['so_tai_lieu']} | {chi} |")
        L.append("")

    g = rep.get("thoi_gian_ram")
    if g:
        L += ["## Thời gian đầu-cuối và RAM", "",
              f"Môi trường: {rep['moi_truong']['cpu']}, {rep['moi_truong']['so_luong']} luồng, CPU (không GPU), "
              f"torch {rep['moi_truong']['torch_threads']} luồng. Lượt riêng, mô hình không có bộ nhớ đệm, "
              f"trung bình {g['so_tu_tb']:.0f} từ/tài liệu (bản có dấu).", "",
              "| | Giây/tài liệu | Giây tổng | Lớn nhất | RSS lớn nhất sau mỗi tài liệu |", "|---|---|---|---|---|"]
        for k, ten in (("E", "E (detect)"), ("H", "H (detect_hybrid, sàn 0,30)")):
            L.append(f"| {ten} | {g[k]['s_moi_tai_lieu']:.2f} | {g[k]['s_tong']:.1f} | {g[k]['s_max']:.2f} | {g[k]['rss_max_mb']:.0f} MB |")
        L += ["", f"RSS sau khi nạp hai mô hình: {g['rss_sau_nap_mb']:.0f} MB; RSS trước khi nạp: {g['rss_truoc_nap_mb']:.0f} MB; "
              f"đỉnh của tiến trình: {g['rss_dinh_mb']:.0f} MB." if g.get("rss_dinh_mb") else "", ""]
    return "\n".join(L) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", required=True, help="thư mục mo-hinh (có gliner_multi-v2.1 và openmed-pii-vi)")
    ap.add_argument("--out", default=str(HERE / "runs" / "lai"))
    ap.add_argument("--floors", default="0.30,0.40,0.50", help="sàn ứng viên GLiNER, cách nhau bằng dấu phẩy")
    ap.add_argument("--limit", type=int, default=0, help="chỉ chạy N tài liệu đầu (kiểm tra nhanh)")
    ap.add_argument("--khong-do-gio", action="store_true", help="bỏ lượt đo thời gian không bộ nhớ đệm")
    args = ap.parse_args()
    floors = [float(x) for x in args.floors.split(",")]
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    import torch

    docs = load_data()
    if args.limit:
        docs = docs[: args.limit]
    rss0 = rss_mb()
    base = GlinerModel(Path(args.models) / "gliner_multi-v2.1")
    raw_words = TokenClassifierModel(Path(args.models) / "openmed-pii-vi")
    rss_nap = rss_mb()
    base.predict(["Khởi động mô hình."], ["person name"], 0.5)   # làm nóng
    raw_words.predict_words("Khởi động mô hình.")

    report: dict = {
        "moi_truong": {"cpu": cpu_name(), "so_luong": os.cpu_count(), "torch_threads": torch.get_num_threads(),
                       "python": platform.python_version(), "torch": torch.__version__, "ngay": time.strftime("%d/%m/%Y %H:%M")},
        "du_lieu": {"so_tai_lieu": len(docs), "so_thuc_the": sum(len(d["gold"]) for d in docs)},
        "giao_thuc": {"san": [f"{f:.2f}" for f in floors], "openmed_min": OM_MIN, "openmed_mode": "first"},
        "bien_the": {},
    }

    if not args.khong_do_gio:
        texts = [d["text"] for d in docs]
        g = do_gio(texts, lambda t: detect(t, POLICY, base),
                   lambda t: detect_hybrid(t, POLICY, base, raw_words, candidate_floor=0.30, second_min_score=OM_MIN))
        g.update(rss_truoc_nap_mb=rss0, rss_sau_nap_mb=rss_nap, rss_dinh_mb=dinh_rss_mb())
        report["thoi_gian_ram"] = g
        print("[thoi_gian] xong", flush=True)

    gl, words = CachedModel(base), CachedWords(raw_words)
    gl.predict(["Khởi động mô hình."], ["person name"], 0.5)
    chi_tiet_all = {}
    for label, text_of in (("goc", lambda d: d["text"]), ("khong_dau", lambda d: strip_accents(d["text"]))):
        res, ct = chay_bien_the(docs, text_of, gl, words, floors)
        report["bien_the"][label] = res
        chi_tiet_all[label] = ct
        print(f"[{label}] xong", flush=True)
    if "thoi_gian_ram" in report:
        report["thoi_gian_ram"]["rss_dinh_mb"] = dinh_rss_mb()

    import khoa_cau_hinh_lai
    report["khoa"] = khoa_cau_hinh_lai.trang_thai()
    (out / "ket_qua.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "bang_bo_tro_chi_tiet.json").write_text(json.dumps(chi_tiet_all, ensure_ascii=False, indent=1), encoding="utf-8")
    md = viet_bao_cao(report)
    (out / "bao_cao.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
