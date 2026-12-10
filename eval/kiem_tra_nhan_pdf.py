"""Kiểm tra nhanh nhãn nằm trong các PDF: chỉ in SỐ ĐẾM, không in chữ của tài liệu và không in tên tệp (trừ khi bạn bật --ten).

Trả lời các câu hỏi: PDF có chú thích nhúng trong tệp không? loại gì (vùng bôi, ghi chú, ô chữ...)? bao nhiêu cái có nội dung là
mã nhãn? script chuyển nhãn đọc ra được bao nhiêu thực thể mỗi loại và gặp bao nhiêu lỗi/cảnh báo (đếm theo loại lỗi)?

Dùng:  python eval/kiem_tra_nhan_pdf.py <thư mục hoặc tệp PDF> [--ten]
Chạy trên máy bạn; kết quả có thể gửi cho người hỗ trợ vì không chứa chữ của tài liệu.
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pdf_sang_nhan as ps  # noqa: E402
from comment_sang_nhan import CODES, _canon  # noqa: E402

TYPES = {0: "ghi chú (Text)", 1: "liên kết", 2: "ô chữ (FreeText)", 3: "đường thẳng", 4: "hình chữ nhật", 5: "ellipse",
         6: "đa giác", 7: "đường gấp khúc", 8: "bôi vàng (Highlight)", 9: "gạch chân", 10: "lượn sóng", 11: "gạch ngang",
         12: "dấu (Stamp)", 13: "dấu mũ", 14: "mực (Ink)", 15: "cửa sổ nổi (Popup)", 16: "tệp đính kèm", 19: "biểu mẫu"}


def _kind_of(message: str) -> str:
    """Gom thông báo thành loại, bỏ phần có thể chứa chữ của tài liệu."""
    return re.sub(r"«.*?»|\(\d+ ký tự\)|…\(\d+ ký tự\)|#\d+|\b\w{0,3}…", "…", message).split(":")[0][:90]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("vao", type=Path)
    ap.add_argument("--ten", action="store_true", help="In tên tệp (mặc định ẩn vì tên có thể là tên đối tác)")
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    fitz = ps._pymupdf()
    files = sorted(args.vao.rglob("*.pdf")) if args.vao.is_dir() else [args.vao]
    total = Counter()
    for n, path in enumerate(files, 1):
        data = path.read_bytes()
        label = f"PDF {n}" + (f" ({path.name})" if args.ten else "")
        try:
            doc = fitz.open(stream=data, filetype="pdf")
        except Exception:
            print(f"{label}: không mở được")
            total["không mở được"] += 1
            continue
        kinds, coded, uncoded, empty, pages, chars = Counter(), 0, 0, 0, len(doc), 0
        for page in doc:
            chars += len(page.get_text("text"))
            for annot in page.annots() or []:
                kinds[TYPES.get(annot.type[0], f"loại {annot.type[0]}")] += 1
                if annot.type[0] in ps._MARKUP:
                    content = (annot.info.get("content") or "").strip()
                    if not content:
                        empty += 1
                    elif _canon(content) in CODES:
                        coded += 1
                    else:
                        uncoded += 1
        doc.close()
        c = ps.convert_pdf(data)
        by_type = Counter(e["type"] for e in c.entities)
        problems = Counter(_kind_of(m) for m in c.errors)
        notes = Counter(_kind_of(m) for m in c.warnings)
        print(f"{label}: {pages} trang, {chars} ký tự chữ chọn được" + ("  [CÓ THỂ LÀ ẢNH/SCAN]" if chars < 20 * pages else ""))
        print(f"   chú thích nhúng: {dict(kinds) or 'không có'}; vùng bôi có mã nhãn {coded}, có comment khác {uncoded}, không comment {empty}")
        print(f"   đọc ra: {sum(by_type.values())} thực thể {dict(sorted(by_type.items())) or ''}; lỗi {dict(problems) or 'không'}; cảnh báo {dict(notes) or 'không'}")
        total.update({"tệp": 1, "có chú thích nhúng": 1 if kinds else 0, "có nhãn đọc ra": 1 if c.entities else 0,
                      "vùng bôi có mã nhãn": coded})
    print("TỔNG:", dict(total))
    if total.get("tệp") and not total.get("có chú thích nhúng"):
        print("Không tệp nào có chú thích nhúng: nhận xét nếu có đang nằm ở Google Drive (không nằm trong tệp), hãy dùng "
              "READ_DRIVE_COMMENTS trong notebook.")


if __name__ == "__main__":
    main()
