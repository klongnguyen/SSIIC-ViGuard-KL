#!/bin/sh
# Khởi động backend trong container (VL18): tạo hoặc nâng lược đồ CSDL, rồi chạy API.
# Một worker: chính sách giới hạn đăng nhập sai và nhật ký giữ trạng thái trong một tiến trình (Q8).
set -eu
cd /srv/backend
alembic upgrade head
# Trong container phải nghe 0.0.0.0 để cổng Docker chuyển vào được; phía máy chủ chỉ mở 127.0.0.1 (docker-compose.yml)
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1
