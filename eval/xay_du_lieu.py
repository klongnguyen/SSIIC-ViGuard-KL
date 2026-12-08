"""Dựng bộ dữ liệu đánh giá (VL03) từ tài liệu nguồn soạn tay có đánh dấu.

Tài liệu nguồn nằm trong eval/nguon/*.txt. Mỗi chỗ nhạy cảm được đánh dấu ngay trong văn bản:

    ⟦HO_TEN|Nguyễn Văn An⟧      giá trị viết tay
    ⟦$CCCD#a⟧                   giá trị sinh giả, hợp lệ theo quy tắc; cùng khóa #a thì cùng giá trị trong tài liệu
    ⟦$SDT#a:cach⟧               kèm kiểu viết: cach (0912 345 678), cham (0912.345.678), quocte (+84 912 345 678)

Số định danh được sinh bằng bộ sinh số ngẫu nhiên có hạt giống theo tên tệp, nên chạy lại ra đúng dữ liệu cũ.
Toàn bộ dữ liệu là giả. Số sinh ra đúng định dạng nên có thể tình cờ trùng số của một người thật; chúng không
gắn với tên hay địa chỉ thật nào.

Kết quả: eval/data/<ten>.txt, <ten>.labels.json, <ten>.docx (mỗi dòng một đoạn văn).

    python eval/xay_du_lieu.py
"""

from __future__ import annotations

import hashlib
import json
import random
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "engine"))

from viguard_engine import validators as v  # noqa: E402

MARK = re.compile(r"⟦(\$?)([A-Z_]+)(?:\|([^⟧]*)|#(\w+)(?::(\w+))?)⟧")
TYPES = {"HO_TEN", "TO_CHUC", "DIA_CHI", "EMAIL", "SDT", "CCCD", "CMND", "MST", "STK", "SO_THE", "MA_DU_AN"}

_PROVINCES = sorted(v.CCCD_PROVINCE_CODES)
_MOBILE = ("090", "091", "093", "094", "096", "097", "098", "086", "088", "089", "070", "076", "077", "079",
           "081", "083", "085", "032", "033", "035", "037", "038", "039", "056", "058")


def _digits(rng: random.Random, n: int) -> str:
    return "".join(rng.choice("0123456789") for _ in range(n))


def _gen(kind: str, rng: random.Random) -> str:
    while True:
        if kind == "SDT":
            value = rng.choice(_MOBILE) + _digits(rng, 7)
        elif kind == "CCCD":
            century = rng.choice("0011122")  # nhiều người sinh thế kỷ 20 hơn
            year = rng.randint(60, 99) if century in "01" else rng.randint(0, 8)
            value = rng.choice(_PROVINCES) + century + f"{year:02d}" + _digits(rng, 6)
        elif kind == "CMND":
            value = rng.choice(("02", "18", "19", "24", "27", "36")) + _digits(rng, 7)
        elif kind == "MST":
            value = rng.choice(("01", "03", "03", "04", "06", "31", "36", "41")) + _digits(rng, 7)
            total = sum(w * int(d) for w, d in zip(v._MST_WEIGHTS, value))
            check = 10 - total % 11
            if check >= 10:
                continue
            value += str(check)
        elif kind == "STK":
            value = _digits(rng, rng.choice((10, 12, 13, 14)))
            value = str(rng.randint(1, 9)) + value[1:]
        elif kind == "SO_THE":
            body = rng.choice("45") + _digits(rng, 14)
            total = 0
            for i, ch in enumerate(reversed(body + "0")):
                d = int(ch) * (2 if i % 2 else 1)
                total += d - 9 if d > 9 else d
            value = body + str((10 - total % 10) % 10)
        else:
            raise ValueError(f"Không sinh được loại {kind}")
        if not v.is_dummy_number(value):
            return value


def _fmt(kind: str, value: str, style: str | None) -> str:
    if not style:
        return " ".join(value[i:i + 4] for i in range(0, 16, 4)) if kind == "SO_THE" else value
    if kind == "SDT":
        a, b, c = value[:4], value[4:7], value[7:]
        return {"cach": f"{a} {b} {c}", "cham": f"{a}.{b}.{c}", "quocte": f"+84 {value[1:4]} {b} {c}"}[style]
    if kind == "MST" and style == "chinhanh":
        return value + "-001"
    if kind == "CCCD" and style == "cach":
        return " ".join(value[i:i + 3] for i in range(0, 12, 3))
    raise ValueError(f"Không có kiểu viết {style} cho {kind}")


def build(src: Path) -> tuple[str, list[dict]]:
    raw = unicodedata.normalize("NFC", src.read_text(encoding="utf-8")).replace("\r\n", "\n").strip() + "\n"
    rng = random.Random(int(hashlib.sha256(src.stem.encode()).hexdigest()[:8], 16))
    keyed: dict[tuple[str, str], str] = {}
    out: list[str] = []
    entities: list[dict] = []
    pos = 0
    length = 0
    for m in MARK.finditer(raw):
        generated, kind, written, key, style = m.groups()
        if kind not in TYPES:
            raise ValueError(f"{src.name}: loại lạ {kind}")
        out.append(raw[pos:m.start()])
        length += m.start() - pos
        if generated:
            value = keyed.setdefault((kind, key), _gen(kind, rng))
            text = _fmt(kind, value, style)
        else:
            text = written
        if not text or text != text.strip():
            raise ValueError(f"{src.name}: giá trị rỗng hoặc thừa khoảng trắng ở {m.group()}")
        entities.append({"start": length, "end": length + len(text), "type": kind, "text": text})
        out.append(text)
        length += len(text)
        pos = m.end()
    out.append(raw[pos:])
    text = "".join(out)
    if "⟦" in text or "⟧" in text:
        raise ValueError(f"{src.name}: đánh dấu sai cú pháp")
    for e in entities:
        assert text[e["start"]:e["end"]] == e["text"]
    return text, entities


def write_docx(text: str, path: Path) -> None:
    from docx import Document

    import io
    import zipfile
    from datetime import datetime

    doc = Document()
    for line in text.rstrip("\n").split("\n"):
        doc.add_paragraph(line)
    # Siêu dữ liệu và thời gian trong gói zip cố định, để dựng lại ra đúng từng byte như cũ
    fixed = datetime(2026, 1, 1)
    props = doc.core_properties
    props.author = props.last_modified_by = "ViGuard eval"
    props.created = props.modified = fixed
    props.revision = 1
    buf = io.BytesIO()
    doc.save(buf)
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(buf.getvalue())) as src, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as dst:
        for name in sorted(src.namelist()):
            dst.writestr(zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0)), src.read(name), zipfile.ZIP_DEFLATED)
    path.write_bytes(out.getvalue())


def main() -> None:
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--nguon", default=str(ROOT / "nguon"), help="thư mục tài liệu nguồn có đánh dấu")
    ap.add_argument("--dich", default=str(ROOT / "data"), help="thư mục ghi .txt, .labels.json, .docx")
    ap.add_argument("--docx", action="store_true", help="ghi thêm bản .docx")
    args = ap.parse_args()
    out_dir = Path(args.dich)
    out_dir.mkdir(parents=True, exist_ok=True)
    sources = sorted(Path(args.nguon).glob("*.txt"))
    if not sources:
        sys.exit(f"Không có tệp .txt nào trong {args.nguon}")
    total = {}
    for src in sources:
        text, entities = build(src)
        (out_dir / f"{src.stem}.txt").write_text(text, encoding="utf-8", newline="\n")
        (out_dir / f"{src.stem}.labels.json").write_text(
            json.dumps({"document": f"{src.stem}.txt", "entities": entities}, ensure_ascii=False, indent=1) + "\n",
            encoding="utf-8", newline="\n",
        )
        if args.docx:
            write_docx(text, out_dir / f"{src.stem}.docx")
        for e in entities:
            total[e["type"]] = total.get(e["type"], 0) + 1
        print(f"{src.stem}: {len(text.split())} từ, {len(entities)} thực thể")
    print("Tổng theo loại:", dict(sorted(total.items())), "=", sum(total.values()))


if __name__ == "__main__":
    main()
