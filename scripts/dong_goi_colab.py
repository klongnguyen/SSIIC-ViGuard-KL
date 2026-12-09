"""Gói mã benchmark + dữ liệu VL03 giả để Upload to Colab trong VS Code.

Chỉ lấy danh sách cho phép; không lấy .env, .git, mô hình, báo cáo cá nhân,
tập giữ riêng chưa duyệt hoặc kết quả chạy thử. Không chạy mô hình.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import zipfile
from pathlib import Path


def build_bundle(repo, output):
    repo, output = Path(repo).resolve(), Path(output).resolve()
    paths = {repo / "constraints.txt", repo / "engine" / "pyproject.toml",
             repo / "scripts" / "tai_mo_hinh.py", repo / "scripts" / "mo_hinh.sha256"}
    paths.update((repo / "engine" / "viguard_engine").glob("*.py"))
    paths.update((repo / "eval").glob("*.py"))
    paths.update((repo / "eval").glob("requirements-notebook.txt"))
    paths.add(repo / "eval" / "chinh_sach.json")
    for pattern in ("*.txt", "*.labels.json"):
        paths.update((repo / "eval" / "data").glob(pattern))
    paths.add(repo / "eval" / "results" / "ket_qua.json")
    paths.update((repo / "eval" / "notebooks").glob("*.ipynb"))
    missing = [p.relative_to(repo).as_posix() for p in paths if not p.is_file()]
    if missing:
        raise FileNotFoundError(str(missing))
    if any(p.is_symlink() or not p.resolve().is_relative_to(repo) for p in paths):
        raise ValueError("Không đóng liên kết tượng trưng hoặc tệp ngoài repo.")
    result = subprocess.run(["git", "-c", f"safe.directory={repo.as_posix()}", "-C", str(repo), "rev-parse", "HEAD"],
                            capture_output=True, text=True)
    provenance = {"git_commit": result.stdout.strip() if result.returncode == 0 else "unavailable",
                  "scope": "allowlisted benchmark source and synthetic VL03 only; no holdout",
                  "files_sha256": {p.relative_to(repo).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                                   for p in sorted(paths)}}
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for p in sorted(paths):
            archive.write(p, "SSIIC-ViGuard-KL/" + p.relative_to(repo).as_posix())
        archive.writestr("SSIIC-ViGuard-KL/bundle_provenance.json", json.dumps(provenance, ensure_ascii=False, indent=2))
    return provenance


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    info = build_bundle(Path(__file__).resolve().parent.parent, args.out)
    print(f"Đã đóng {len(info['files_sha256'])} tệp cho phép vào {args.out}")
