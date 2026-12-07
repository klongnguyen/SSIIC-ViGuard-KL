"""Tạo bí mật cho docker compose (VL18): deploy/.env và deploy/secrets/viguard_kek.

    cd deploy && python tao_bi_mat.py

Không ghi đè tệp đã có: đổi KEK làm chuỗi nhật ký cũ không kiểm tra được nữa, đổi mật khẩu CSDL
làm api không kết nối được CSDL đã tạo. Hai tệp này đã có trong .gitignore; không bao giờ commit.
Không in bí mật ra màn hình.
"""

from __future__ import annotations

import os
import secrets
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENV_FILE = HERE / ".env"
KEK_FILE = HERE / "secrets" / "viguard_kek"


def _write_private(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)  # O_EXCL: không ghi đè
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)


def main() -> int:
    # Cửa sổ dòng lệnh Windows có thể dùng bảng mã cp1258: in tiếng Việt không được thì thay ký tự, không dừng
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    made = []
    if ENV_FILE.exists():
        print(f"Giữ nguyên {ENV_FILE.name} (đã có)")
    else:
        _write_private(ENV_FILE, (
            "# Tạo bởi tao_bi_mat.py. Không commit tệp này.\n"
            f"POSTGRES_PASSWORD={secrets.token_urlsafe(24)}\n"
            f"JWT_SECRET={secrets.token_urlsafe(48)}\n"
            "# Thư mục mô hình (mặc định ../../ViGuard-tai-nguyen/mo-hinh, tính từ thư mục deploy/)\n"
            "# VIGUARD_MODEL_DIR=\n"
        ))
        made.append(ENV_FILE.name)
    if KEK_FILE.exists():
        print("Giữ nguyên secrets/viguard_kek (đã có)")
    else:
        _write_private(KEK_FILE, secrets.token_hex(32) + "\n")  # 256 bit dạng hex, như audit.py yêu cầu
        made.append("secrets/viguard_kek")
    if made:
        print("Đã tạo: " + ", ".join(made) + ". Sao lưu KEK ở nơi an toàn: mất KEK thì không kiểm tra được nhật ký cũ.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
