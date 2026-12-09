# ViGuard – Vietnamese Information Guard

Cổng kiểm duyệt và ẩn danh dữ liệu nhạy cảm cho doanh nghiệp khi sử dụng công cụ AI.
Đề tài DT-17, cuộc thi HUIT Smart Software and Information Systems Innovation Challenge 2026.

ViGuard chạy hoàn toàn trong mạng nội bộ doanh nghiệp. Hệ thống phát hiện dữ liệu cá nhân (CCCD, số điện thoại, email, số tài khoản, họ tên, địa chỉ) và bí mật kinh doanh do doanh nghiệp tự định nghĩa trong văn bản và tệp Office, rồi xuất **bản đã che** để người dùng gửi tới công cụ AI bên ngoài hoặc chia sẻ cho đối tác. Bản gốc vẫn nằm trên máy người dùng; ViGuard không giữ lại giá trị gốc sau khi che (hướng A, [`docs/phuong-an-huong-a.md`](docs/phuong-an-huong-a.md)). Khôi phục giá trị gốc trong câu trả lời của AI qua tiện ích Chrome là hướng phát triển ở Vòng Chung kết.

![Kiến trúc tổng thể](docs/architecture.png)

## Cấu trúc repo

| Thư mục | Module | Phụ trách | Nội dung |
|---|---|---|---|
| `engine/` | M1, M2, M3 | TV1 | Python package `viguard_engine`: nhận diện, ẩn danh, xử lý tệp Office (hàm khôi phục giữ cho CK08) |
| `backend/` | M4, M5, M6 | TV2 | FastAPI: REST API, CSDL, chính sách, bảo mật, LLM Gateway |
| `web/` | M7 | TV3 | Giao diện React: quét, chính sách, so sánh bản gốc và bản che, dashboard |
| `extension/` | M8 | TV3 | Tiện ích Chrome (Manifest V3), Vòng Chung kết |
| `eval/` | M9 | TV1 | Bộ dữ liệu, script đo chỉ số, kết quả thực nghiệm |
| `deploy/` | M10 | TV2 | Docker Compose, HTTPS nội bộ, LLM cục bộ dự phòng |
| `docs/` | M0, M11 | Cả nhóm | Hợp đồng API (`openapi.yaml`), sơ đồ, tài liệu |

## Hợp đồng giữa các module

Các module giao tiếp qua hai giao diện đã thống nhất, để mỗi người làm song song mà không chờ nhau:

- **Trong engine** (M1 → M2 → M3): `detect(text, policy) -> list[Entity]`, `anonymize(text, entities, mode) -> AnonymizeResult`, `restore(text, mapping) -> RestoreResult` (chỉ dùng khi làm CK08). Định nghĩa ở `engine/viguard_engine/entities.py`.
- **Giữa backend và giao diện** (M4 ↔ M7, M8): REST API mô tả trong [`docs/openapi.yaml`](docs/openapi.yaml). Backend bản khung đã chạy được với engine bản khung (nhận diện email, số điện thoại, mã số thuế, số thẻ bằng regex), nên giao diện tích hợp được ngay từ đầu.

Mọi thay đổi hợp đồng phải được cả nhóm duyệt trong một Pull Request riêng.

## Chạy thử

Máy demo đã chuẩn bị sẵn: nhấp đúp [`Mo-ViGuard.cmd`](Mo-ViGuard.cmd) để mở bản hiện có, không build/tải lại.
Đây là launcher còn dùng Docker; xem [phân biệt build, demo và desktop](docs/phuong-an-desktop-demo.md).

Đa định dạng chốt 10/12: DOCX, PDF/ảnh xuất PDF R1 và Excel E1 chỉ quét/cảnh báo.
Xem [cài đặt, phạm vi và giới hạn OCR](docs/huong-dan-da-dinh-dang.md) và [kế hoạch model nâng cao](docs/ke-hoach-model-nang-cao.md).

```bash
# Engine
cd engine && pip install -e ".[dev]" && pytest

# Backend
cd backend && pip install -r requirements.txt && uvicorn app.main:app --reload
# Mở http://localhost:8000/docs để xem Swagger
```

Chạy toàn bộ hệ thống bằng Docker, không cần mạng: xem [`deploy/README.md`](deploy/README.md) (việc VL18).

## Mốc thời gian

| Mốc | Ngày |
|---|---|
| Chốt mô hình, ERD và hợp đồng API | 06/12/2026 |
| Hạn đăng ký dự thi | 08/12/2026 |
| Vòng Loại | 12/12/2026 |
| Bản Beta | 27/12/2026 |
| Dừng thêm tính năng | 03/01/2027 |
| Vòng Chung kết | 08/01/2027 |

Quy ước nhánh, commit và quy trình làm việc: xem [`CONTRIBUTING.md`](CONTRIBUTING.md).
