"""Tải các mô hình dùng cho ViGuard từ Hugging Face, ghim đúng phiên bản (việc VL01).

Chỉ tải tệp .safetensors khi có (tránh định dạng pickle .bin), rồi tính SHA-256.
Nếu có tệp scripts/mo_hinh.sha256 thì đối chiếu và báo lỗi khi lệch.

    pip install huggingface_hub
    python scripts/tai_mo_hinh.py --dest ../ViGuard-tai-nguyen/mo-hinh
    python scripts/tai_mo_hinh.py --dest ... --only gliner_multi-v2.1 hf-cache/mdeberta-v3-base

Riêng mdeberta-v3-base được đặt trong <dest>/hf-cache theo định dạng cache của Hugging Face,
vì GLiNER đa ngôn ngữ đọc tokenizer và cấu hình bộ mã hóa theo tên "microsoft/mdeberta-v3-base".
Khi chạy không có mạng, đặt:  HF_HUB_CACHE=<dest>/hf-cache  HF_HUB_OFFLINE=1

Không commit thư mục mô hình vào repo (đã có trong .gitignore).
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

from huggingface_hub import snapshot_download

# (tên thư mục, repo, revision ghim, các tệp cần tải, ghi chú)
MODELS = [
    ("gliner_multi-v2.1", "urchade/gliner_multi-v2.1", "443d26d654e0324125a96bebd8e796c14ff2efe6",
     ["gliner_config.json", "model.safetensors", "README.md"], "Ứng viên chính, Apache 2.0"),
    ("gliner_multi_pii-v1", "urchade/gliner_multi_pii-v1", "1fcf13e85f4eef5394e1fcd406cf2ca9ea82351d",
     ["gliner_config.json", "pytorch_model.bin", "README.md"], "Chỉ có bản .bin (pickle), Apache 2.0"),
    ("gliner2-pii500k", "AITeamUIT/gliner2-pii500k-final-model", "e15225965c361fc4ec6e5681eaec5312c63b71a8",
     ["*.json", "encoder_config/*", "model.safetensors", "README.md"], "Dùng thư viện gliner2, Apache 2.0"),
    ("ner-vietnamese-electra-base", "NlpHUST/ner-vietnamese-electra-base", "0292941f879af923edf4acf5b082b41f7492b352",
     ["*.json", "vocab.txt", "model.safetensors", "README.md"], "Giấy phép chưa nêu rõ"),
    ("openmed-pii-vi", "OpenMed/OpenMed-PII-Vietnamese-SuperClinical-Base-184M-v1", "7960bf5842c314e7258b5873a02e7708443ed061",
     ["*.json", "*.txt", "model.safetensors", "README.md"], "Bộ dò thứ hai (tầng nghi ngờ), Apache 2.0; dữ liệu huấn luyện chưa kiểm giấy phép"),
    # GLiNER đa ngôn ngữ dựng bộ mã hóa từ mdeberta-v3-base: cần tokenizer và config, không cần trọng số.
    # Tên bắt đầu bằng "hf-cache/" nghĩa là tải vào cache Hugging Face thay vì thư mục thường.
    ("hf-cache/mdeberta-v3-base", "microsoft/mdeberta-v3-base", "a0484667b22365f84929a935b5e50a51f71f159d",
     ["config.json", "spm.model", "tokenizer_config.json", "README.md"], "Tokenizer cho GLiNER, MIT"),
]

SHA_FILE = Path(__file__).with_name("mo_hinh.sha256")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # console Windows (cp1258) không in được tiếng Việt
    ap = argparse.ArgumentParser()
    ap.add_argument("--dest", type=Path, required=True, help="Thư mục chứa mô hình")
    ap.add_argument("--only", nargs="*", help="Chỉ tải các mô hình có tên thư mục này")
    args = ap.parse_args()

    expected = {}
    if SHA_FILE.exists():
        for line in SHA_FILE.read_text(encoding="utf-8").splitlines():
            if line.strip():
                digest, rel = line.split(maxsplit=1)
                expected[rel] = digest

    lines, mismatched = [], []
    for name, repo, rev, patterns, note in MODELS:
        if args.only and name not in args.only:
            continue
        if name.startswith("hf-cache/"):
            cache = args.dest / "hf-cache"
            print(f"==> {repo}@{rev[:10]} -> {cache}  ({note})", flush=True)
            snapshot_download(repo, revision=rev, allow_patterns=patterns, cache_dir=cache)
            # Chế độ không mạng tra theo refs/main; tải theo revision cụ thể thì tệp này không được tạo
            refs = cache / f"models--{repo.replace('/', '--')}" / "refs"
            refs.mkdir(parents=True, exist_ok=True)
            (refs / "main").write_text(rev, encoding="utf-8")
            target = cache / f"models--{repo.replace('/', '--')}" / "snapshots" / rev
        else:
            target = args.dest / name
            print(f"==> {repo}@{rev[:10]} -> {target}  ({note})", flush=True)
            snapshot_download(repo, revision=rev, allow_patterns=patterns, local_dir=target)
        for f in sorted(p for p in target.rglob("*") if p.is_file() and ".cache" not in p.parts):
            rel = f.relative_to(args.dest).as_posix()
            digest = sha256(f)
            lines.append(f"{digest}  {rel}")
            if rel in expected and expected[rel] != digest:
                mismatched.append(rel)

    # newline="\n": để `sha256sum -c` đọc được cả trên Windows (mặc định Windows ghi CRLF)
    (args.dest / "SHA256SUMS.txt").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"Đã ghi {args.dest / 'SHA256SUMS.txt'}")
    if mismatched:
        print("LỆCH SHA-256 so với scripts/mo_hinh.sha256:", *mismatched, sep="\n  ")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
