"""Tạo tài khoản bằng lệnh (biện pháp 9 của Q5: hệ thống không có mật khẩu mặc định).

    cd backend
    python -m app.cli tao-tai-khoan --ten quantri --vai-tro SysAdmin
    python -m app.cli tao-tai-khoan --ten an --vai-tro Staff --phong-ban "Kế toán" --sinh-mat-khau

Không có --sinh-mat-khau thì nhập mật khẩu hai lần (không hiện trên màn hình).
Có --sinh-mat-khau thì in mật khẩu ngẫu nhiên đúng một lần: giao tận tay, không lưu ra tệp.
Cần DATABASE_URL và đã chạy `alembic upgrade head`.
"""

from __future__ import annotations

import argparse
import getpass
import sys

from sqlalchemy import select

from . import auth, db
from .models import ROLES, Department, User


def _read_password() -> str:
    first = getpass.getpass("Mật khẩu (12–128 ký tự): ")
    if getpass.getpass("Nhập lại: ") != first:
        raise ValueError("Hai lần nhập không khớp")
    return first


def create_user(username: str, role: str, dept_name: str | None, password: str) -> None:
    password_hash = auth.hash_password(password)  # kiểm tra độ dài trước khi chạm CSDL
    if db.get_engine() is None or db._sessions is None:
        raise RuntimeError("Chưa đặt DATABASE_URL")
    with db._sessions() as s, s.begin():
        if s.scalars(select(User).where(User.username == username)).first():
            raise ValueError(f"Tên đăng nhập '{username}' đã có")
        dept_id = None
        if dept_name:
            dept = s.scalars(select(Department).where(Department.dept_name == dept_name)).first()
            if dept is None:
                dept = Department(dept_name=dept_name)
                s.add(dept)
                s.flush()
            dept_id = dept.dept_id
        s.add(User(username=username, role=role, dept_id=dept_id, password_hash=password_hash))


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m app.cli", description="Quản lý tài khoản ViGuard")
    sub = p.add_subparsers(dest="lenh", required=True)
    c = sub.add_parser("tao-tai-khoan", help="Tạo một tài khoản mới")
    c.add_argument("--ten", required=True, help="Tên đăng nhập (tối đa 100 ký tự)")
    c.add_argument("--vai-tro", required=True, choices=ROLES)
    c.add_argument("--phong-ban", help="Tên phòng ban; chưa có thì tạo mới")
    c.add_argument("--sinh-mat-khau", action="store_true", help="Sinh mật khẩu ngẫu nhiên và in ra một lần")
    a = p.parse_args(argv)

    username = a.ten.strip()
    try:
        if not 0 < len(username) <= 100:
            raise ValueError("Tên đăng nhập phải dài 1–100 ký tự")
        password = auth.generate_password() if a.sinh_mat_khau else _read_password()
        create_user(username, a.vai_tro, a.phong_ban, password)
    except (ValueError, RuntimeError) as exc:
        print(f"Lỗi: {exc}", file=sys.stderr)
        return 1
    print(f"Đã tạo tài khoản '{username}' ({a.vai_tro}).")
    if a.sinh_mat_khau:
        print(f"Mật khẩu (chỉ hiện một lần): {password}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
