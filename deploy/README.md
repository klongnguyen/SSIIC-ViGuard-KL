# deploy – Chạy ViGuard bằng Docker (VL18)

Theo Q15 = c, g1 ([docs/phuong-an-nen-tang.md](../docs/phuong-an-nen-tang.md)): ở Vòng Loại, máy trạm và máy chủ quản trị chạy **trên cùng một máy**, chỉ mở cho `127.0.0.1`, không cần Internet khi chạy.

## Cần có

- Docker Desktop (Windows cần WSL2).
- Thư mục mô hình `ViGuard-tai-nguyen/mo-hinh/` nằm cạnh repo (tải theo [docs/tai-nguyen.md](../docs/tai-nguyen.md)), gồm `gliner_multi-v2.1/` và `hf-cache/`. Để ở chỗ khác thì đặt `VIGUARD_MODEL_DIR` trong `deploy/.env`.

## Lần đầu (cần mạng)

```bash
cd deploy
python tao_bi_mat.py      # tạo .env (mật khẩu CSDL, JWT_SECRET) và secrets/viguard_kek; không ghi đè nếu đã có
docker compose build      # tải postgres:16, python:3.11-slim, node:22, nginx, torch bản CPU và thư viện
```

Sao lưu `secrets/viguard_kek` ở nơi an toàn: mất KEK thì không kiểm tra được chuỗi nhật ký cũ. Không commit `.env` và `secrets/`.

Máy demo không có mạng: build ở máy có mạng, rồi chuyển image bằng `docker save` / `docker load`.

## Chạy (không cần mạng)

```bash
docker compose up -d
docker compose ps                         # chờ api "healthy" (nạp mô hình khoảng 10–30 giây)
docker compose exec api python -m app.cli tao-tai-khoan --ten quantri --vai-tro PolicyAdmin --phong-ban "Kế hoạch" --sinh-mat-khau
docker compose exec api python -m app.cli tao-tai-khoan --ten nhanvien --vai-tro Staff --phong-ban "Kế hoạch" --sinh-mat-khau
```

Mật khẩu sinh ra chỉ in một lần: ghi lại ngay.

- API và tài liệu Swagger: http://127.0.0.1:8000/docs. Kiểm tra: http://127.0.0.1:8000/health phải trả `"model": "gliner_multi-v2.1"` và `"db": "ok"`.
- **Giao diện: http://127.0.0.1:8080** (nhân viên: che văn bản và tệp Word, PDF, ảnh, quét Excel; quản trị viên chính sách: thêm tab Chính sách phòng).
- Bản đa định dạng 10/12 có PDF R1, ảnh và XLSX E1 chỉ quét. Để giữ OCR, dùng `docker compose -f docker-compose.yml -f docker-compose.ocr.yml up -d`; lần đầu build thêm `build api web` với cùng hai file. Xem [hướng dẫn và giới hạn](../docs/huong-dan-da-dinh-dang.md). Bản hiện đang chạy cho trưởng nhóm test đã dùng override OCR.
- **Kiến trúc nhận diện lai (Q17) là đường chạy mặc định từ CK07f.** Luật, GLiNER và OpenMed cùng chạy, rồi gom, chọn và định tuyến: chỗ chắc được tự che, chỗ hai nguồn không thống nhất được che kèm cờ, chỗ chưa chắc hiện ở khung "Cần bạn xem lại" (chưa che). Lớp 2 cũ (bộ dò thứ hai chỉ gợi ý) và hai tệp `docker-compose.lop2.yml`, `docker-compose.lai.yml` đã gỡ. Cần mô hình OpenMed ngoài GLiNER: `python scripts/tai_mo_hinh.py --dest ../ViGuard-tai-nguyen/mo-hinh --only openmed-pii-vi` (chạy từ thư mục gốc repo; tải đầy đủ cả hai mô hình thì bỏ `--only`). `docker-compose.yml` đặt `VIGUARD_HYBRID=1`, `VIGUARD_SECOND_DETECTOR_PATH=/models/openmed-pii-vi`, `VIGUARD_CANDIDATE_FLOOR=0.30` (sàn điểm ứng viên GLiNER) và `VIGUARD_SECOND_MIN_SCORE=0.5` (ngưỡng OpenMed); đổi trong `deploy/.env` được. Thiếu OpenMed, hoặc giá trị cờ/ngưỡng sai, thì api dừng khởi động. Kiểm tra: `/health` có `"hybrid": true`.
- **Đường dự phòng cho demo:** đặt `VIGUARD_HYBRID=0` trong `deploy/.env` rồi tạo lại container api. Khi đó chỉ chạy luật và GLiNER như bản trước (không nạp OpenMed, không có chỗ cần duyệt, `/health` trả `"hybrid": false`). Thời gian xử lý của đường lai chậm hơn (thăm dò trên bộ giả VL03: khoảng 1,8–2,0 lên 3,3–3,6 giây mỗi tài liệu, hai lượt đo).
- **Sau khi cập nhật mã lên bản có kiến trúc lai:** phải chạy một lần `docker compose build api` rồi `docker compose up -d` (tạo lại container) để có biến môi trường và mã mới. Launcher `Mo-ViGuard.cmd` dùng `--no-build --no-recreate` nên không tự làm việc này; nếu không, container cũ vẫn chạy bản trước.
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
| Giao diện chỉ mở cho `127.0.0.1:8080`; nginx không chạy root, chỉ đọc; CSP chỉ cho mã của chính trang, chặn nhúng khung | `web.Dockerfile`, `nginx.conf` |
| Tài liệu tải lên giữ trong RAM ở cả nginx và api, không ghi tệp tạm ra đĩa | `client_body_buffer_size`, `proxy_max_temp_file_size 0`, `MultiPartParser.spool_max_size` |
| Vé đăng nhập chỉ giữ trong bộ nhớ trang, không lưu trình duyệt; hết hạn thì tự đăng xuất | `web/src/api.ts`, `App.tsx` |

## Tổng duyệt demo tự động (VL21)

Chạy hết kịch bản (quản trị viên thêm nhãn, quét thử, áp dụng; nhân viên che văn bản, che tệp .docx) trên Edge có sẵn, chụp ảnh từng bước:

```bash
cd web && npm ci
VG_ADMIN=quantri VG_ADMIN_PASS=... VG_STAFF=nhanvien VG_STAFF_PASS=... VG_DOCX=tep-thu.docx VG_OUT=anh-demo node e2e/demo.mjs
```

## Còn lại

- Giới hạn đăng nhập theo IP: sau nginx mọi yêu cầu cùng một IP nội bộ. Ở Vòng Loại chỉ một máy nên không ảnh hưởng; giới hạn theo tài khoản vẫn hoạt động. Bật `--proxy-headers` khi có Caddy (CK17).
- Beta (Q15 bước 2): tách máy chủ quản trị; Caddy TLS khi máy khác trong LAN kết nối (CK17); tệp cài đặt máy trạm có ký số.
