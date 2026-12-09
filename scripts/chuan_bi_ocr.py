"""Tải 2 model Paddle chính thức; chỉ dùng lúc chuẩn bị, không gọi trong API xử lý tệp.

python scripts/chuan_bi_ocr.py --out ../ViGuard-tai-nguyen/mo-hinh/paddleocr
Lưu revision và SHA-256, không tải mã Python từ repository model.
"""
import argparse
import hashlib
import json
import re
import urllib.request
from pathlib import Path

MODELS = ("PP-OCRv5_server_det", "latin_PP-OCRv5_mobile_rec")
FILES = ("config.json", "inference.json", "inference.yml", "inference.pdiparams", "README.md")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--recognizer", choices=("latin_PP-OCRv5_mobile_rec", "latin_PP-OCRv3_mobile_rec"),
                        default="latin_PP-OCRv5_mobile_rec")
    args = parser.parse_args()
    root = args.out.resolve()
    root.mkdir(parents=True, exist_ok=True)
    manifest_path = root / "manifest.json"
    previous = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    manifest = {}
    for name in (MODELS[0], args.recognizer):
        repo = f"PaddlePaddle/{name}"
        with urllib.request.urlopen(f"https://huggingface.co/api/models/{repo}", timeout=45) as response:
            metadata = json.load(response)
        if metadata.get("cardData", {}).get("license") != "apache-2.0":
            raise RuntimeError("Giấy phép model đã đổi; cần kiểm tra trước khi tải.")
        revision = previous.get(name, {}).get("revision", metadata["sha"])
        if not re.fullmatch(r"[a-f0-9]{40}", revision):
            raise RuntimeError("Revision model không hợp lệ.")
        folder = root / name
        folder.mkdir(exist_ok=True)
        hashes = {}
        for filename in FILES:
            target = folder / filename
            expected = previous.get(name, {}).get("files", {}).get(filename)
            if target.exists() and expected and hashlib.sha256(target.read_bytes()).hexdigest() == expected:
                hashes[filename] = expected
                continue
            url = f"https://huggingface.co/{repo}/resolve/{revision}/{filename}"
            temp = target.with_suffix(target.suffix + ".part")
            total = 0
            digest = hashlib.sha256()
            with urllib.request.urlopen(url, timeout=90) as response, temp.open("wb") as stream:
                while chunk := response.read(1 << 20):
                    total += len(chunk)
                    if total > 150 << 20:
                        raise RuntimeError("Tệp model vượt giới hạn tải.")
                    digest.update(chunk)
                    stream.write(chunk)
            if expected and digest.hexdigest() != expected:
                raise RuntimeError("Checksum model không khớp; không thay bản đã ghim.")
            temp.replace(target)
            hashes[filename] = digest.hexdigest()
        manifest[name] = {"repo": repo, "revision": revision, "license": "apache-2.0", "files": hashes}
        # Ghi từng model để có thể tiếp tục nếu lần tải sau lỗi.
        manifest_path.write_text(json.dumps(previous | manifest, indent=2), encoding="utf-8")
        print(f"Đã chuẩn bị {name}, revision {revision}; manifest có SHA-256 từng tệp.")


if __name__ == "__main__":
    main()
