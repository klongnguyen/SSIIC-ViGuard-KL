"""Dựng tập giữ riêng từ eval/giu_rieng/nguon/*.txt (cùng cú pháp đánh dấu với eval/nguon).

Kết quả:
- eval/giu_rieng/data/<ten>.txt, <ten>.labels.json (và <ten>.docx nếu có --docx);
- eval/giu_rieng/duyet.html: trang để duyệt nhãn, mỗi thực thể tô màu theo loại, kèm bảng đếm theo loại.

Không chạy ViGuard trên tập này trước khi trưởng nhóm duyệt xong nhãn (docs/khung-tap-giu-rieng.md, mục 4).

    python eval/giu_rieng/xay_du_lieu.py [--docx]
"""

from __future__ import annotations

import html
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from xay_du_lieu import build, write_docx  # noqa: E402

MAU = {"HO_TEN": "#fde68a", "TO_CHUC": "#bfdbfe", "DIA_CHI": "#bbf7d0", "EMAIL": "#fbcfe8", "SDT": "#fed7aa",
       "CCCD": "#ddd6fe", "CMND": "#c7d2fe", "MST": "#a5f3fc", "STK": "#fecaca", "SO_THE": "#f5d0fe",
       "MA_DU_AN": "#d9f99d", "HO_CHIEU": "#fef08a", "BHXH": "#99f6e4", "BHYT": "#e9d5ff"}
TEN = {"HO_TEN": "Họ tên", "TO_CHUC": "Tổ chức", "DIA_CHI": "Địa chỉ", "EMAIL": "Email", "SDT": "SĐT",
       "CCCD": "CCCD", "CMND": "CMND", "MST": "MST", "STK": "STK", "SO_THE": "Số thẻ", "MA_DU_AN": "Mã dự án",
       "HO_CHIEU": "Hộ chiếu", "BHXH": "BHXH", "BHYT": "BHYT"}


def to_mau(text: str, entities: list[dict]) -> str:
    out, pos = [], 0
    for e in entities:
        out.append(html.escape(text[pos:e["start"]]))
        out.append(f'<mark style="background:{MAU[e["type"]]}" title="{e["type"]}">{html.escape(e["text"])}'
                   f'<sub>{TEN[e["type"]]}</sub></mark>')
        pos = e["end"]
    out.append(html.escape(text[pos:]))
    return "".join(out)


def main() -> None:
    data = HERE / "data"
    data.mkdir(exist_ok=True)
    tong: Counter[str] = Counter()
    phan: list[str] = []
    dong_bang: list[str] = []
    for src in sorted((HERE / "nguon").glob("*.txt")):
        text, entities = build(src)
        (data / f"{src.stem}.txt").write_text(text, encoding="utf-8", newline="\n")
        (data / f"{src.stem}.labels.json").write_text(
            json.dumps({"document": f"{src.stem}.txt", "entities": entities}, ensure_ascii=False, indent=1) + "\n",
            encoding="utf-8", newline="\n")
        if "--docx" in sys.argv:
            write_docx(text, data / f"{src.stem}.docx")
        c = Counter(e["type"] for e in entities)
        tong.update(c)
        dong_bang.append(f"<tr><td><a href='#{src.stem}'>{src.stem}</a></td><td>{len(text.split())}</td>"
                         f"<td>{len(entities)}</td><td>{', '.join(f'{TEN[k]} {v}' for k, v in c.most_common())}</td></tr>")
        phan.append(f"<h2 id='{src.stem}'>{src.stem}</h2><pre>{to_mau(text, entities)}</pre>")
        print(f"{src.stem}: {len(text.split())} từ, {len(entities)} thực thể")
    chu_giai = " ".join(f'<mark style="background:{MAU[k]}">{TEN[k]}</mark>' for k in MAU)
    trang = f"""<!DOCTYPE html><html lang="vi"><head><meta charset="utf-8"><title>Duyệt nhãn tập giữ riêng</title>
<style>body{{font:15px/1.5 system-ui,sans-serif;max-width:1100px;margin:2rem auto;padding:0 1rem;color:#111}}
pre{{white-space:pre-wrap;font:14px/1.7 Consolas,monospace;background:#fafafa;border:1px solid #ddd;padding:1rem}}
mark{{padding:0 2px;border-radius:3px}} sub{{font-size:9px;color:#555;margin-left:2px}}
table{{border-collapse:collapse}} td,th{{border:1px solid #ccc;padding:3px 8px;text-align:left}}</style></head><body>
<h1>Duyệt nhãn tập giữ riêng ({len(phan)} tài liệu, {sum(tong.values())} thực thể)</h1>
<p>Dữ liệu hoàn toàn giả. Soát theo <code>eval/HUONG-DAN-GAN-NHAN.md</code>: chỗ thiếu nhãn, nhãn thừa, sai loại, sai ranh giới.
Sửa trong <code>eval/giu_rieng/nguon/*.txt</code> rồi chạy lại script này.</p>
<p>{chu_giai}</p>
<p><b>Theo loại:</b> {', '.join(f'{TEN[k]} {v}' for k, v in sorted(tong.items(), key=lambda kv: -kv[1]))}</p>
<table><tr><th>Tài liệu</th><th>Số từ</th><th>Thực thể</th><th>Theo loại</th></tr>{''.join(dong_bang)}</table>
{''.join(phan)}</body></html>"""
    (HERE / "duyet.html").write_text(trang, encoding="utf-8", newline="\n")
    print("Tổng theo loại:", dict(sorted(tong.items())), "=", sum(tong.values()))
    print("Trang duyệt:", HERE / "duyet.html")


if __name__ == "__main__":
    main()
