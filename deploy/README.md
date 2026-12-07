# deploy – Chạy ViGuard bằng Docker (VL18)

Theo Q15 = c, g1 ([docs/phuong-an-nen-tang.md](../docs/phuong-an-nen-tang.md)): ở Vòng Loại, máy trạm và máy chủ quản trị chạy **trên cùng một máy**, chỉ mở cho `127.0.0.1`, không cần Internet khi chạy.

## Cần có

- Docker Desktop (Windows cần WSL2).
- Thư mục mô hình `ViGuard-tai-nguyen/mo-hinh/` nằm cạnh repo (tải theo [docs/tai-nguyen.md](../docs/tai-nguyen.md)), gồm `gliner_multi-v2.1/` và `hf-cache/`. Để ở chỗ khác thì đặt `VIGUARD_MODEL_DIR` trong `deploy/.env`.

## Lần đầu (cần mạng)

```bash
cd deploy
python tao_bi_mat.py      # tạo .env (mật khẩu CSDL, JWT_SECRET) và secrets/viguard_kek; không ghi đè nếu đã có
docker compose build      # tải postgres:16, python:3.11-slim, torch bản CPU và thư viện
```

Sao lưu `secrets/viguard_kek` ở nơi an toàn: mất KEK thì không kiểm tra được chuỗi nhật ký cũ. Không commit `.env` và `secrets/`.

Máy demo không có mạng: build ở máy có mạng, rồi chuyển image bằng `docker save` / `docker load`.

## Chạy (không cần mạng)

```bash
docker compose up -d
docker compose ps                         # chờ api "healthy" (nạp mô hình khoảng 10–30 giây)
docker compose exec api python -m app.cli tao-tai-khoan --ten quantri --vai-tro PolicyAdmin --phong-ban "Kế hoạch" --sinh-mat-khau
```

- API và tài liệu Swagger: http://127.0.0.1:8000/docs. Kiểm tra: http://127.0.0.1:8000/health phải trả `"model": "gliner_multi-v2.1"` và `"db": "ok"`.
- Giao diện web thêm vào khi có VL06 (TV3).
- Dừng: `docker compose down`. Dữ liệu CSDL nằm trong volume `viguard_pgdata`; xóa hẳn: `docker compose down -v`.

## Bảo mật đã áp dụng

| Biện pháp | Ở đâu |
|---|---|
| Không gửi gì ra Internet khi chạy: `HF_HUB_OFFLINE=1`, tắt telemetry của Hugging Face | `docker-compose.yml` |
| Khôi phục tắt, không giữ giá trị gốc sau khi che (Q14, H2) | `VIGUARD_ENABLE_RESTORE=false` |
| API chỉ mở cho `127.0.0.1`; CSDL không mở cổng nào ra máy chủ | `ports` |
| Mô hình gắn chỉ đọc, không đóng gói vào image | `volumes: ...:/models:ro` |
| Container api: không chạy bằng root, không leo quyền, bỏ mọi capability, hệ thống tệp chỉ đọc | `api.Dockerfile`, `security_opt`, `cap_drop`, `read_only` |
| KEK truyền bằng Docker secret, không nằm trong biến môi trường | `secrets` |
| Bí mật sinh ngẫu nhiên, tệp quyền 600, không in ra màn hình | `tao_bi_mat.py` |
| Build chỉ nhận đúng các thư mục cần (`engine/`, `backend/`); `.env`, khóa, `.venv` không bao giờ vào image | `.dockerignore` |
| Lược đồ CSDL tự tạo hoặc nâng khi khởi động | `api-entrypoint.sh` (`alembic upgrade head`) |

## Còn lại

- Service `web` khi có VL06: phục vụ bản build tĩnh và chuyển `/api` tới api (cùng nguồn, không cần CORS).
- Beta (Q15 bước 2): tách máy chủ quản trị; Caddy TLS khi máy khác trong LAN kết nối (CK17); tệp cài đặt máy trạm có ký số.
