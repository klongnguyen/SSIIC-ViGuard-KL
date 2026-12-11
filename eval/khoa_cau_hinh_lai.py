"""Khóa cấu hình kiến trúc nhận diện lai (CK07f): ghi băm của tham số, mô hình và mã nguồn engine, rồi kiểm sau này.

  python eval/khoa_cau_hinh_lai.py --ghi    # ghi eval/cau_hinh_lai.khoa.json (làm SAU CÙNG, khi engine đã xong)
  python eval/khoa_cau_hinh_lai.py --kiem   # so với tệp khóa, in phần khác, mã thoát 1 nếu khác

Phần được băm (không có thời gian):
  tham_so   hằng của engine: sàn ứng viên GLiNER, ngưỡng OpenMed, chế độ gộp token, bảng nhãn OpenMed, nhãn GLiNER mặc định,
            cách cắt đoạn. Đọc từ chính mã engine, không gõ lại.
  mo_hinh   SHA-256 từng tệp của gliner_multi-v2.1 và openmed-pii-vi lấy từ scripts/mo_hinh.sha256 (nguồn: tệp đó);
            kèm revision ghim trong scripts/tai_mo_hinh.py (nguồn: tệp đó).
  ma_nguon  SHA-256 từng tệp engine/viguard_engine/**/*.py (sắp xếp, bỏ __pycache__) và constraints.txt. Kết thúc dòng CRLF
            được đổi thành LF trước khi băm, vì Git trên Windows có thể đổi kết thúc dòng.
  tong      SHA-256 của danh sách "đường_dẫn:băm" (ma_nguon, mo_hinh, tham_so) đã sắp xếp.
Ngoài phần băm: ngay_khoa và ghi_chu. Khóa trước CK07g: sửa engine sau khi khóa thì phải khóa lại và ghi nhật ký.
Không tải mô hình, không chạy mô hình; chỉ đọc tệp.
"""

from __future__ import annotations

import argparse
import hashlib
import inspect
import json
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
GOC = HERE.parent
sys.path.insert(0, str(GOC / "engine"))

TEP_KHOA = HERE / "cau_hinh_lai.khoa.json"
MO_HINH_KHOA = ("gliner_multi-v2.1", "openmed-pii-vi")
GHI_CHU = "Khóa trước CK07g; sửa engine sau khi khóa thì phải khóa lại và ghi nhật ký."


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha_tep(path: Path) -> str:
    """SHA-256 sau khi đổi CRLF thành LF (chỉ dùng cho tệp văn bản)."""
    return sha_bytes(path.read_bytes().replace(b"\r\n", b"\n"))


def doc_tham_so() -> dict:
    """Tham số đọc từ hằng của engine."""
    from viguard_engine import ner, second_detector

    return {
        "san_ung_vien_gliner": ner.CANDIDATE_FLOOR,
        "nguong_openmed": second_detector.DEFAULT_MIN_SCORE,
        "che_do_gop_token_openmed": inspect.signature(second_detector.TokenClassifierModel.__init__).parameters["word_mode"].default,
        "bang_nhan_openmed": dict(sorted(second_detector.DEFAULT_LABEL_MAP.items())),
        "nhan_gliner_mac_dinh": [[lb.code, lb.prompt, lb.threshold] for lb in ner.DEFAULT_LABELS],
        "cat_doan_gliner": {"tu_moi_doan": ner.CHUNK_WORDS, "gac_dau": ner.OVERLAP_WORDS},
    }


def doc_mo_hinh(goc: Path) -> dict:
    sha_file = goc / "scripts" / "mo_hinh.sha256"
    dong: dict[str, str] = {}
    for line in sha_file.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^([0-9a-f]{64})\s+\*?(\S+)$", line.strip())
        if m and m.group(2).split("/")[0] in MO_HINH_KHOA:
            dong[m.group(2)] = m.group(1)
    thieu = [n for n in MO_HINH_KHOA if not any(k.startswith(n + "/") for k in dong)]
    if thieu:
        raise SystemExit(f"scripts/mo_hinh.sha256 không có dòng băm của: {', '.join(thieu)}")
    tai = (goc / "scripts" / "tai_mo_hinh.py").read_text(encoding="utf-8")
    revision = {n: m.group(1) for n in MO_HINH_KHOA
                if (m := re.search(r'\(\s*"' + re.escape(n) + r'"\s*,\s*"[^"]+"\s*,\s*"([0-9a-f]{40})"', tai))}
    return {"nguon": "scripts/mo_hinh.sha256 (băm từng tệp); scripts/tai_mo_hinh.py (revision ghim)",
            "tep": dict(sorted(dong.items())), "revision": dict(sorted(revision.items()))}


def doc_ma_nguon(goc: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for p in sorted((goc / "engine" / "viguard_engine").rglob("*.py")):
        if "__pycache__" in p.parts:
            continue
        out[p.relative_to(goc).as_posix()] = sha_tep(p)
    out["constraints.txt"] = sha_tep(goc / "constraints.txt")
    return out


def tinh_khoa(goc: Path = GOC) -> dict:
    """Phần được băm cùng `tong` (không có thời gian)."""
    tham_so, mo_hinh, ma = doc_tham_so(), doc_mo_hinh(goc), doc_ma_nguon(goc)
    muc = [f"ma_nguon/{k}:{v}" for k, v in ma.items()]
    muc += [f"mo_hinh/{k}:{v}" for k, v in mo_hinh["tep"].items()]
    muc += [f"mo_hinh_revision/{k}:{v}" for k, v in mo_hinh["revision"].items()]
    muc.append("tham_so:" + sha_bytes(json.dumps(tham_so, ensure_ascii=False, sort_keys=True).encode("utf-8")))
    return {"tham_so": tham_so, "mo_hinh": mo_hinh, "ma_nguon": ma,
            "tong": sha_bytes("\n".join(sorted(muc)).encode("utf-8"))}


def so_sanh(cu: dict, moi: dict) -> list[str]:
    """Danh sách khác biệt dễ đọc giữa khóa đã ghi và trạng thái hiện tại."""
    kq: list[str] = []
    for k in sorted(set(cu["tham_so"]) | set(moi["tham_so"])):
        if cu["tham_so"].get(k) != moi["tham_so"].get(k):
            kq.append(f"tham_so.{k}: {cu['tham_so'].get(k)!r} -> {moi['tham_so'].get(k)!r}")
    for phan in ("tep", "revision"):
        a, b = cu["mo_hinh"].get(phan, {}), moi["mo_hinh"].get(phan, {})
        for k in sorted(set(a) | set(b)):
            if a.get(k) != b.get(k):
                kq.append(f"mo_hinh.{phan}: {k}")
    a, b = cu["ma_nguon"], moi["ma_nguon"]
    for k in sorted(set(a) | set(b)):
        if k not in b:
            kq.append(f"ma_nguon: {k} (đã bị xóa)")
        elif k not in a:
            kq.append(f"ma_nguon: {k} (tệp mới)")
        elif a[k] != b[k]:
            kq.append(f"ma_nguon: {k} (đã sửa)")
    if not kq and cu.get("tong") != moi["tong"]:
        kq.append("tong: khác nhưng không chỉ ra được tệp (khóa bị sửa tay?)")
    return kq


def trang_thai(tep: Path = TEP_KHOA, goc: Path = GOC) -> dict:
    """Trạng thái khóa cho công cụ đo: {'trang_thai': 'khop'|'khong_khop'|'chua_khoa', 'khac': [...], 'tong': ...}."""
    if not tep.exists():
        return {"trang_thai": "chua_khoa", "khac": [], "tong": None}
    cu = json.loads(tep.read_text(encoding="utf-8"))
    moi = tinh_khoa(goc)
    khac = so_sanh(cu["khoa"], moi)
    return {"trang_thai": "khop" if not khac else "khong_khop", "khac": khac, "tong": cu["khoa"].get("tong"),
            "tong_hien_tai": moi["tong"]}


def main(argv: list[str] | None = None) -> int:
    # Console Windows (cp1258) không in được chữ có dấu: không đổi thì --kiem lỗi và thoát 1 dù khóa khớp
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--ghi", action="store_true", help="ghi tệp khóa (làm sau cùng)")
    g.add_argument("--kiem", action="store_true", help="so với tệp khóa; thoát 1 nếu khác")
    ap.add_argument("--tep", type=Path, default=TEP_KHOA)
    ap.add_argument("--goc", type=Path, default=GOC, help="thư mục gốc repo (mặc định: repo chứa tệp này)")
    args = ap.parse_args(argv)
    if args.ghi:
        khoa = tinh_khoa(args.goc)
        args.tep.write_text(json.dumps({"khoa": khoa, "ngay_khoa": time.strftime("%d/%m/%Y"), "ghi_chu": GHI_CHU},
                                       ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"Đã ghi {args.tep}\ntong = {khoa['tong']}")
        return 0
    tt = trang_thai(args.tep, args.goc)
    if tt["trang_thai"] == "chua_khoa":
        print(f"Chưa có {args.tep}: chưa khóa.")
        return 1
    if tt["trang_thai"] == "khop":
        print(f"KHỚP. tong = {tt['tong']}")
        return 0
    print("KHÔNG KHỚP với tệp khóa:")
    for d in tt["khac"]:
        print("  -", d)
    return 1


if __name__ == "__main__":
    sys.exit(main())
