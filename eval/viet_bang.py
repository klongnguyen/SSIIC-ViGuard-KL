"""Sinh bảng số liệu Markdown từ kết quả đo (dán vào báo cáo, slide).

    python eval/viet_bang.py --out eval/results/bang_so_lieu.md
    python eval/viet_bang.py --vao <thư mục kết quả>/ket_qua.json --out <thư mục kết quả>/bang_so_lieu.md

Dùng --out thay cho dấu ">": trên Windows PowerShell 5, dấu ">" ghi tệp UTF-16 nên mở ra bị lỗi font.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_ap = argparse.ArgumentParser()
_ap.add_argument("--vao", default=str(Path(__file__).resolve().parent / "results" / "ket_qua.json"))
_ap.add_argument("--out", help="tệp .md để ghi; bỏ trống thì in ra màn hình")
_args = _ap.parse_args()
R = json.loads(Path(_args.vao).read_text(encoding="utf-8"))
_lines: list[str] = []
TEN_LOAI = {"HO_TEN": "Họ tên", "TO_CHUC": "Tổ chức", "DIA_CHI": "Địa chỉ", "EMAIL": "Email", "SDT": "Số điện thoại",
            "CCCD": "CCCD", "CMND": "CMND", "MST": "Mã số thuế", "STK": "Số tài khoản", "SO_THE": "Số thẻ",
            "MA_DU_AN": "Mã dự án (nhãn phòng)"}


def pct(x: float) -> str:
    return f"{100 * x:.1f}".replace(".", ",")


def num(x: float, d: int = 3) -> str:
    return f"{x:.{d}f}".replace(".", ",")


def out(line: str = "") -> None:
    _lines.append(line)


env, data = R["moi_truong"], R["du_lieu"]
out("## Môi trường đo")
out()
out(f"- CPU: {env['cpu']}, {env['so_luong']} luồng (PyTorch dùng {env['torch_threads']}); Python {env['python']}, "
    f"PyTorch {env['torch']}; mạng: {env['mang']}; commit `{env['commit']}`; ngày {env['ngay']}.")
out(f"- Dữ liệu (thư mục `{data.get('thu_muc', 'data')}`): {data['so_tai_lieu']} tài liệu, {data['so_tu']} từ, {data['so_thuc_the']} thực thể: "
    + ", ".join(f"{TEN_LOAI.get(k, k)} {v}" for k, v in sorted(data["theo_loai"].items(), key=lambda kv: -kv[1])) + ".")
out()

out("## Bảng 1. So sánh cấu hình (ablation)")
out()
out("| Cấu hình | Precision | Recall | F2 (KTC 95%) | Che kín | Lộ hoàn toàn | Che thừa |")
out("|---|---|---|---|---|---|---|")
for k, name in R["cau_hinh"].items():
    v = R["so_sanh"][k]
    s, b = v["chat"]["tong"], v["bao_mat"]
    lo, hi = v["ci95_f2_chat"]
    out(f"| {name} | {num(s['precision'])} | {num(s['recall'])} | **{num(s['f2'])}** ({num(lo, 2)}–{num(hi, 2)}) "
        f"| {pct(b['ti_le_che_kin'])}% | {pct(b['ti_le_lo_hoan_toan'])}% | {pct(b['ti_le_che_thua'])}% |")
out()
out("Precision, Recall, F2: khớp chặt (đúng vị trí đầu, cuối và loại), gộp mọi loại. Che kín / lộ hoàn toàn: tỉ lệ "
    "thực thể đáp án được che hết / không được che ký tự nào, không xét loại. Che thừa: tỉ lệ ký tự ngoài đáp án bị che. "
    "KTC 95%: khoảng tin cậy bootstrap 2000 lần trên tài liệu.")
out()

v = R["so_sanh"]["viguard"]
out("## Bảng 2. ViGuard đầy đủ theo từng loại")
out()
out("| Loại | Số thực thể | P (chặt) | R (chặt) | P (chồng lấn) | R (chồng lấn) | F2 (chồng lấn) |")
out("|---|---|---|---|---|---|---|")
for t, s in sorted(v["chat"]["theo_loai"].items(), key=lambda kv: -kv[1]["dap_an"]):
    o = v["chong_lan"]["theo_loai"][t]
    out(f"| {TEN_LOAI.get(t, t)} | {s['dap_an']} | {num(s['precision'], 2)} | {num(s['recall'], 2)} "
        f"| {num(o['precision'], 2)} | {num(o['recall'], 2)} | {num(o['f2'], 2)} |")
out()

out("## Bảng 3. Dò ngưỡng điểm của mô hình (ViGuard đầy đủ)")
out()
out("| Ngưỡng | F2 (chặt) | Che kín | Che thừa | Họ tên R | Tổ chức P | Địa chỉ R |")
out("|---|---|---|---|---|---|---|")
for row in R["do_nguong"]:
    out(f"| {num(row['nguong'], 2)} | {num(row['f2_chat'])} | {pct(row['che_kin'])}% | {pct(row['che_thua'])}% "
        f"| {num(row['HO_TEN']['r'], 2)} | {num(row['TO_CHUC']['p'], 2)} | {num(row['DIA_CHI']['r'], 2)} |")
out()

rb = R["do_ben"]
base = R["so_sanh"]["viguard"]
out("## Bảng 4. Độ bền")
out()
out("| Điều kiện | F2 (chặt) | Che kín |")
out("|---|---|---|")
for key, name in (("", "Văn bản gốc"), ("nfd", "Văn bản dấu tổ hợp (NFD)"), ("khong_dau", "Văn bản không dấu"),
                  ("khong_chinh_sach", "Không có chính sách phòng (bỏ nhãn tùy biến)")):
    x = base if not key else rb[key]
    out(f"| {name} | {num(x['chat']['tong']['f2'])} | {pct(x['bao_mat']['ti_le_che_kin'])}% |")
out()
dx = rb["docx"]
if dx:
    total = sum(d["gia_tri"] for d in dx)
    left = sum(d["con_nguyen_van"] for d in dx)
    out(f"Tệp .docx ({len(dx)} tệp): {total} giá trị nhạy cảm khác nhau, sau khi che còn {left} giá trị xuất hiện "
        f"nguyên văn trong tệp xuất ({pct(left / total)}%). Thời gian che trung bình "
        f"{num(sum(d['thoi_gian_s'] for d in dx) / len(dx), 2)} giây/tệp.")
else:
    out("Không có tệp .docx trong thư mục dữ liệu, bỏ qua thực nghiệm che tệp.")
out()

out("## Bảng 5. Tốc độ và tài nguyên")
out()
m = R["mo_hinh"]
d = R["do_tre_viguard"]
out(f"- Nạp mô hình: {num(m['nap_s'], 1)} giây; RAM tiến trình sau khi nạp: {num(m['ram_sau_nap_mb'] / 1024, 1)} GB; "
    f"đỉnh trong cả buổi đo (gồm cả mô hình thứ hai): {num(m['ram_dinh_mb'] / 1024, 1)} GB.")
out(f"- Trên bộ dữ liệu: trung bình {num(d['tb_tai_lieu'], 2)} giây/tài liệu, lâu nhất {num(d['max'], 2)} giây.")
out()
if "do_tre_theo_do_dai" in R:
    out("| Số từ | Số ký tự | Thời gian (giây) | Mili giây/từ |")
    out("|---|---|---|---|")
    for row in R["do_tre_theo_do_dai"]:
        out(f"| {row['so_tu']} | {row['so_ky_tu']} | {num(row['thoi_gian_s'], 2)} | {num(1000 * row['thoi_gian_s'] / row['so_tu'], 1)} |")

text = "\n".join(_lines) + "\n"
if _args.out:
    Path(_args.out).write_text(text, encoding="utf-8", newline="\n")
    print("Đã ghi", _args.out)
else:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stdout.write(text)
