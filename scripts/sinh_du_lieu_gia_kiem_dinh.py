"""Sinh bộ tài liệu Word GIẢ đã gán comment nhãn, để chạy thử notebook kiểm định B trước khi dùng dữ liệu thật.

Mọi tên, số điện thoại, email, công ty đều bịa; không lấy từ tài liệu thật. Bố cục như thư mục Drive thật:
    <ra>/<nguồn>/<tệp>.docx   (comment nhãn gán tại chỗ, mã nhãn thuộc 14 mã chính thức, kèm một nhãn dư NGAY_KY)
Dùng: python scripts/sinh_du_lieu_gia_kiem_dinh.py --ra eval/runs/du_lieu_gia_kiem_dinh
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "eval"))
from test_comment_sang_nhan import docx, mark, para, run_  # noqa: E402  (bộ dựng .docx tối thiểu dùng cho test)

HO = ["Nguyễn", "Trần", "Lê", "Phạm", "Võ", "Đặng", "Bùi", "Hoàng"]
DEM = ["Văn", "Thị", "Minh", "Quốc", "Thanh", "Hữu"]
TEN = ["An", "Bình", "Cường", "Dũng", "Hà", "Khánh", "Lan", "Phúc", "Quang", "Sơn", "Trang", "Việt"]
SOURCES = {"nguon-gia-1": 4, "nguon-gia-2": 6, "nguon-gia-3": 6, "nguon-gia-4": 6}  # nguon-gia-1 làm tập phát triển
EMPTY = "Biên bản họp nội bộ, nội dung chung, không có thông tin cá nhân hay tổ chức cụ thể."


def person(i):
    full = f"{HO[i % len(HO)]} {DEM[(i // 2) % len(DEM)]} {TEN[i % len(TEN)]}"
    return full, TEN[i % len(TEN)], f"09000{i:05d}", f"nguoi{i}@example.com"


def build(i, nguon):
    full, short, phone, mail = person(i)
    company = f"Công ty TNHH Mẫu Giả {nguon[-1]}{i}"
    addr = f"số {10 + i} đường Mẫu, phường Một, quận Hai, Thành phố Giả"
    plan = [
        ["HỢP ĐỒNG DỊCH VỤ SỐ ", f"{i:03d}/2026"],
        ["Bên A: ", ("TO_CHUC", company), ", địa chỉ ", ("DIA_CHI", addr), "."],
        ["Đại diện: ông ", ("HO_TEN", full), ", điện thoại ", ("SDT", phone), ", email ", ("EMAIL", mail), "."],
        ["Anh ", ("HO_TEN", short), " phụ trách theo dõi hợp đồng và ký nhận vào ", ("NGAY_KY", f"ngày {i}/12/2026"), "."],
        [f"Điều khoản thanh toán áp dụng cho hợp đồng số {i}."],
    ]
    comments, body, cid = {}, "", 0
    for line in plan:
        items = []
        for part in line:
            if isinstance(part, tuple):
                comments[cid] = part[0]
                items.append(mark(cid, run_(part[1])))
                cid += 1
            else:
                items.append(run_(part))
        body += para(*items)
    return docx(body, comments)


def build_pdf(i, nguon, annotate=True):
    """PDF giả: dùng cùng nội dung như build() nhưng bôi vàng + comment mã nhãn (annotate=True) hoặc để trống."""
    import pymupdf

    full, short, phone, mail = person(i)
    company = f"Công ty TNHH Mẫu Giả {nguon[-1]}{i}"
    addr = f"số {10 + i} đường Mẫu, phường Một, quận Hai, Thành phố Giả"
    lines = [f"HỢP ĐỒNG DỊCH VỤ SỐ {i:03d}/2026", f"Bên A: {company}, địa chỉ {addr}.",
             f"Đại diện: ông {full}, điện thoại {phone}, email {mail}.",
             f"Anh {short} phụ trách theo dõi hợp đồng và ký nhận vào ngày {i}/12/2026."]
    marks = [(company, "TO_CHUC"), (addr, "DIA_CHI"), (full, "HO_TEN"), (phone, "SDT"), (mail, "EMAIL"),
             (f"ngày {i}/12/2026", "NGAY_KY")]
    font = _font()
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_font(fontname="dj", fontfile=font)
    for k, line in enumerate(lines):
        page.insert_text((40, 100 + 26 * k), line, fontname="dj", fontsize=10)
    if annotate:
        for needle, label in marks:
            annot = page.add_highlight_annot(quads=page.search_for(needle, quads=True)[:1])
            annot.set_info(content=label)
            annot.update()
        short_hits = page.search_for(f"Anh {short}", quads=True)[:1]
        if short_hits:  # tên gọi ngắn: chỉ bôi phần tên, không bôi "Anh"
            hit = page.search_for(short, quads=True)
            annot = page.add_highlight_annot(quads=[q for q in hit if q.rect.y0 > 150][:1] or hit[-1:])
            annot.set_info(content="HO_TEN")
            annot.update()
    data = doc.tobytes()
    doc.close()
    return data


def _font():
    import matplotlib

    return str(Path(matplotlib.get_data_path()) / "fonts/ttf/DejaVuSans.ttf")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--ra", type=Path, required=True)
    args = ap.parse_args(argv)
    n = 0
    for nguon, count in SOURCES.items():
        folder = args.ra / nguon
        folder.mkdir(parents=True, exist_ok=True)
        for k in range(count):
            (folder / f"tai-lieu-{k + 1:02d}.docx").write_bytes(build(n, nguon))
            n += 1
    (args.ra / "nguon-gia-4" / "bien-ban-trong.docx").write_bytes(docx(para(run_(EMPTY))))
    try:  # PDF: hai tài liệu PDF riêng có vùng bôi vàng; một bản PDF xuất của Word cùng tên (sẽ tự bị bỏ)
        folder = args.ra / "nguon-gia-4"
        for k in range(2):
            (folder / f"rieng-{k + 1:02d}.pdf").write_bytes(build_pdf(100 + k, "nguon-gia-4"))
            n += 1
        (folder / "tai-lieu-01.pdf").write_bytes(build_pdf(0, "nguon-gia-4", annotate=False))
    except ImportError:
        print("Không có PyMuPDF/matplotlib: bỏ qua phần PDF giả.")
    print("Đã sinh", n + 1, "tệp (.docx và .pdf) tại", args.ra)


if __name__ == "__main__":
    main()
