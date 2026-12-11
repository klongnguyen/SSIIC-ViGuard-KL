"""Chấm thử nghiệm người duyệt (docs/thu-nghiem-nguoi-duyet.md): lớp 2 có giúp người duyệt bớt để lộ không, tốn thêm bao lâu.

Mỗi lượt: một người duyệt một tài liệu giả trên giao diện ViGuard ở một điều kiện (lop2_tat hoặc lop2_bat), bấm xuất,
người điều phối ghi thời gian vào phiếu. Script so bản Word xuất ra với bản gốc và nhãn đáp án:

  1. căn chữ của bản xuất với chữ của bản gốc theo từng từ (mã giữ chỗ là một từ), phần bị thay = vùng đã che;
  2. chấm như eval/metrics.protection: mỗi đáp án che kín / lộ một phần / lộ hoàn toàn, cộng ký tự che thừa;
  3. gộp theo điều kiện, và so cặp trong từng người (mỗi người làm cả hai điều kiện): hiệu trung bình, KTC bootstrap
     theo người, p hoán vị dấu chính xác (lật dấu mọi tổ hợp, n người ≤ 16).

Phiếu (CSV, UTF-8): nguoi,tai_lieu,dieu_kien,giay,tep_xuat
  nguoi     mã ẩn danh (P01...), không ghi tên thật
  tai_lieu  tên tài liệu giả trong --data (không đuôi), ví dụ 07_bien_ban_hop
  dieu_kien lop2_tat | lop2_bat
  giay      thời gian duyệt, từ lúc mở tệp tới lúc bấm xuất
  tep_xuat  đường dẫn bản .docx đã xuất (tương đối so với thư mục chứa phiếu)

Chỉ dùng tài liệu giả. Kết quả là số đếm, không có nội dung tài liệu.

    python eval/cham_nguoi_duyet.py phan-cong --nguoi 8 --tai-lieu 03_email_bao_gia 07_bien_ban_hop 09_tin_nhan_ho_tro 12_bao_cao_su_co --out phieu.csv
    python eval/cham_nguoi_duyet.py cham --phieu <thu-muc>/phieu.csv [--data eval/data] [--out <thu-muc>/ket_qua]
"""
from __future__ import annotations

import argparse
import csv
import difflib
import itertools
import json
import random
import re
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "engine"))
sys.path.insert(0, str(HERE))

from metrics import Span, protection  # noqa: E402

CONDITIONS = ("lop2_tat", "lop2_bat")
_TOKEN = re.compile(r"\[[A-Z][A-Z0-9_]*\]|\w+|\s+|[^\w\s]")


def _tokens(text):
    return [(m.group(0), m.start(), m.end()) for m in _TOKEN.finditer(text)]


def masked_spans(original, exported):
    """Vùng của bản gốc đã bị thay trong bản xuất (căn theo từ; mã giữ chỗ không bao giờ khớp chữ gốc)."""
    a, b = _tokens(original), _tokens(exported)
    sm = difflib.SequenceMatcher(None, [t[0] for t in a], [t[0] for t in b], autojunk=False)
    out = []
    for tag, i1, i2, _, _ in sm.get_opcodes():
        if tag in ("replace", "delete") and i2 > i1:
            out.append(Span(a[i1][1], a[i2 - 1][2], "CHE"))
    return out


def project_gold(labeled_text, target_text, gold):
    """Chuyển vị trí nhãn từ văn bản đã gán nhãn sang chữ trích từ .docx (chỉ khác khoảng trắng/siêu dữ liệu)."""
    sm = difflib.SequenceMatcher(None, labeled_text, target_text, autojunk=False)
    shift = {}
    for i, j, n in sm.get_matching_blocks():
        for k in range(n):
            shift[i + k] = j + k
    out = []
    for g in gold:
        inside = [shift[i] for i in range(g["start"], g["end"]) if i in shift]
        if not inside:
            raise ValueError(f"Không chuyển được nhãn {g['type']} tại {g['start']} sang chữ của .docx")
        out.append(Span(min(inside), max(inside) + 1, g["type"]))
    return out


def score_export(original_text, exported_text, gold_spans):
    p = protection(original_text, gold_spans, masked_spans(original_text, exported_text))
    return {"dap_an": p["so_thuc_the"], "che_kin": p["che_kin"], "lo_mot_phan": p["lo_mot_phan"],
            "lo_hoan_toan": p["lo_hoan_toan"], "ky_tu_che_thua": p["ky_tu_che_thua"],
            "ky_tu_ngoai_dap_an": p["ky_tu_ngoai_dap_an"]}


def load_reference(data_dir, name):
    from viguard_engine import docx_text, normalize
    meta = json.loads((Path(data_dir) / f"{name}.labels.json").read_text(encoding="utf-8"))
    labeled = normalize((Path(data_dir) / meta["document"]).read_text(encoding="utf-8"))
    original = docx_text((Path(data_dir) / f"{name}.docx").read_bytes())
    return original, project_gold(labeled, original, meta["entities"])


def _rate(rows, key):
    n = sum(r["dap_an"] for r in rows)
    return sum(r[key] for r in rows) / n if n else None


def _overmask(rows):
    n = sum(r["ky_tu_ngoai_dap_an"] for r in rows)
    return sum(r["ky_tu_che_thua"] for r in rows) / n if n else None


def per_person(rows, metric):
    """{người: {điều kiện: giá trị gộp}} để so cặp trong từng người."""
    by = defaultdict(lambda: defaultdict(list))
    for r in rows:
        by[r["nguoi"]][r["dieu_kien"]].append(r)
    out = {}
    for person, conds in by.items():
        out[person] = {c: (sum(x["giay"] for x in v) / len(v) if metric == "giay" else
                           _overmask(v) if metric == "che_thua" else _rate(v, metric)) for c, v in conds.items()}
    return out


def paired(rows, metric, a="lop2_tat", b="lop2_bat", repetitions=5000, seed=2026):
    diffs = [v[b] - v[a] for v in per_person(rows, metric).values()
             if v.get(a) is not None and v.get(b) is not None]
    if not diffs:
        return {"n_nguoi": 0}
    mean = sum(diffs) / len(diffs)
    rng = random.Random(seed)
    boots = sorted(sum(rng.choice(diffs) for _ in diffs) / len(diffs) for _ in range(repetitions))
    if len(diffs) <= 16:  # lật dấu chính xác
        flips = [sum(s * d for s, d in zip(signs, diffs)) / len(diffs) for signs in itertools.product((1, -1), repeat=len(diffs))]
    else:
        flips = [sum(rng.choice((1, -1)) * d for d in diffs) / len(diffs) for _ in range(repetitions)]
    p = sum(1 for f in flips if abs(f) >= abs(mean) - 1e-12) / len(flips)
    return {"n_nguoi": len(diffs), "hieu_trung_binh": mean,
            "ktc95": [boots[int(0.025 * (repetitions - 1))], boots[int(0.975 * (repetitions - 1))]], "p_hoan_vi": p}


def score_sheet(sheet, data_dir):
    base = Path(sheet).parent
    rows, refs = [], {}
    with open(sheet, encoding="utf-8-sig", newline="") as f:
        for line in csv.DictReader(f):
            if not line.get("tep_xuat"):
                continue
            if line["dieu_kien"] not in CONDITIONS:
                raise ValueError(f"Điều kiện lạ: {line['dieu_kien']}")
            from viguard_engine import docx_text
            name = line["tai_lieu"]
            if name not in refs:
                refs[name] = load_reference(data_dir, name)
            original, gold = refs[name]
            exported = docx_text((base / line["tep_xuat"]).read_bytes())
            rows.append({"nguoi": line["nguoi"], "tai_lieu": name, "dieu_kien": line["dieu_kien"],
                         "giay": float(line["giay"]), **score_export(original, exported, gold)})
    return rows


def summarize(rows):
    out = {"theo_dieu_kien": {}, "so_cap_trong_nguoi": {}}
    for c in CONDITIONS:
        sub = [r for r in rows if r["dieu_kien"] == c]
        out["theo_dieu_kien"][c] = {"luot": len(sub), "dap_an": sum(r["dap_an"] for r in sub),
                                    "lo_hoan_toan": _rate(sub, "lo_hoan_toan"), "lo_mot_phan": _rate(sub, "lo_mot_phan"),
                                    "che_kin": _rate(sub, "che_kin"), "che_thua": _overmask(sub),
                                    "giay_trung_binh": sum(r["giay"] for r in sub) / len(sub) if sub else None}
    for metric in ("lo_hoan_toan", "che_kin", "che_thua", "giay"):
        out["so_cap_trong_nguoi"][metric] = paired(rows, metric)
    return out


def assign(n_people, docs, seed=2026):
    """Phân công cân bằng: nửa số tài liệu ở mỗi điều kiện; người lẻ/chẵn đảo cặp tài liệu–điều kiện và thứ tự khối."""
    if len(docs) < 2 or len(docs) % 2:
        raise ValueError("Cần số tài liệu chẵn (ví dụ 4): mỗi điều kiện một nửa.")
    rng = random.Random(seed)
    half = len(docs) // 2
    rows = []
    for i in range(n_people):
        order = list(docs)
        rng.shuffle(order)
        first, second = (CONDITIONS if i % 2 == 0 else CONDITIONS[::-1])
        for k, d in enumerate(order):
            rows.append({"nguoi": f"P{i + 1:02d}", "thu_tu": k + 1, "tai_lieu": d,
                         "dieu_kien": first if k < half else second, "giay": "", "tep_xuat": ""})
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("phan-cong")
    a.add_argument("--nguoi", type=int, required=True)
    a.add_argument("--tai-lieu", nargs="+", required=True)
    a.add_argument("--seed", type=int, default=2026)
    a.add_argument("--out", required=True)
    c = sub.add_parser("cham")
    c.add_argument("--phieu", required=True)
    c.add_argument("--data", default=str(HERE / "data"))
    c.add_argument("--out")
    args = ap.parse_args(argv)
    if args.cmd == "phan-cong":
        rows = assign(args.nguoi, args.tai_lieu, args.seed)
        with open(args.out, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        print(f"Đã ghi {len(rows)} lượt vào {args.out}")
        return
    rows = score_sheet(args.phieu, args.data)
    result = {"luot": rows, "tong_hop": summarize(rows), "ghi_chu": "thăm dò, cỡ mẫu nhỏ; chỉ tài liệu giả"}
    out = Path(args.out or Path(args.phieu).parent / "ket_qua")
    out.mkdir(parents=True, exist_ok=True)
    (out / "ket_qua.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result["tong_hop"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
