# ViGuard – Vietnamese Information Guard

Công cụ che dữ liệu cá nhân và bí mật kinh doanh tiếng Việt trong tài liệu, trước khi gửi cho đối tác hoặc công cụ AI.
Đề tài DT36, cuộc thi HUIT Smart Software and Information Systems Innovation Challenge 2026.

Nhân viên thường gửi hợp đồng, báo giá, bảng lương cho đối tác hoặc dán vào ChatGPT, Gemini. Các tài liệu này chứa họ tên, CCCD, số tài khoản, mã dự án. ViGuard phát hiện những dữ liệu đó, cho người dùng duyệt, rồi xuất **bản đã che**. Bản gốc vẫn nằm trên máy người dùng và ViGuard không giữ lại giá trị gốc sau khi che (hướng A, [`docs/phuong-an-huong-a.md`](docs/phuong-an-huong-a.md)).

## Kiến trúc

![Kiến trúc lai của ViGuard và luồng xử lý một tài liệu](docs/architecture.png)

ViGuard theo **kiến trúc lai**: tài liệu được xử lý ngay trên máy trạm của nhân viên. Máy chủ quản trị trong mạng nội bộ chỉ quản lý tài khoản, chính sách phòng ban và nhật ký số lượng, **không nhận nội dung tài liệu**. Ra khỏi doanh nghiệp chỉ có tài liệu đã che. Một tài liệu đi qua năm bước:

1. **Đọc tệp.** Word đọc theo cấu trúc XML, gồm cả phần ẩn (hộp chữ, chú thích, bình luận, thay đổi được theo dõi, siêu dữ liệu, ảnh chữ ký). PDF lấy lớp chữ kèm vị trí. Ảnh và bản quét đi qua OCR. Excel đọc ô, trang tính ẩn, ghi chú, công thức. Chữ được chuẩn hóa Unicode NFC.
2. **Nhận diện ba lớp.** (1) Luật kèm kiểm tra hợp lệ: CCCD (mã tỉnh), mã số thuế, số thẻ (Luhn), số điện thoại, email, số giấy tờ theo nhãn. (2) Mô hình GLiNER zero-shot cho họ tên, tổ chức, địa chỉ, cộng luật ngữ cảnh tiếng Việt và nhận họ tên không dấu. (3) Từ khóa, mẫu và nhãn riêng của phòng ban.
3. **Gộp kết quả.** Xử lý chồng lấn, ưu tiên kết quả đã qua kiểm tra hợp lệ, liên kết tên gọi ngắn với tên đầy đủ.
4. **Người dùng duyệt.** Bỏ chỗ bắt nhầm, thêm chỗ bị sót. Với PDF và ảnh thì xem từng trang, vẽ thêm vùng che, giữ hoặc bỏ vùng chữ ký được đề xuất. Nếu bật lớp 2 (tùy chọn, mặc định tắt), một mô hình thứ hai (OpenMed) chỉ đánh dấu các chỗ **nghi ngờ** lớp 1 đã bỏ sót; những chỗ này chưa được che cho tới khi người dùng bấm Che.
5. **Che và xuất.** Word: thay giá trị bằng mã giữ chỗ như `[HO_TEN_1]`, giữ bố cục. PDF và ảnh: tô kín vùng trên ảnh trang rồi dựng PDF mới. Excel: chỉ quét và cảnh báo, không xuất.

### Sơ đồ chi tiết

Dựng từ mã nguồn hiện tại, xem [`docs/so-do/`](docs/so-do/README.md) (bản tương tác: [canvas claude.ai](https://claude.ai/artifact/DLa6j3P5zZDu6kDDVWXsLm)).

**Kiến trúc hệ thống** (máy người dùng, nginx, FastAPI, engine, mô hình, PostgreSQL, bí mật, hướng phát triển):

![Kiến trúc hệ thống ViGuard](docs/so-do/kien-truc.png)

**Luồng xử lý một tài liệu** (8 bước, 5b là lớp 2):

![Luồng xử lý một tài liệu](docs/so-do/luong-tai-lieu.png)

**Luồng người dùng.** Nhân viên quét, duyệt, che, tải tài liệu; quản trị viên soạn nháp, quét thử, áp dụng chính sách:

![Luồng người dùng: nhân viên](docs/so-do/luong-nhan-vien.png)

![Luồng người dùng: quản trị chính sách](docs/so-do/luong-quan-tri.png)

## Trạng thái hiện tại

| Hạng mục | Trạng thái |
|---|---|
| Word (.docx) | Quét, duyệt, che và xuất. Từ chối tệp có macro, đối tượng nhúng, biểu đồ |
| PDF, ảnh | Xem từng trang, vẽ vùng, đề xuất vùng chữ ký, xuất PDF từ ảnh đã tô. OCR còn mất một số dấu tiếng Việt nên ảnh luôn phải duyệt tay |
| Excel (.xlsx) | Chỉ quét và cảnh báo, chưa xuất bản che |
| Chính sách phòng ban | Từ khóa, regex (RE2), nhãn riêng; quản trị viên đưa ví dụ để hệ thống gợi ý mẫu và tên nhãn, duyệt rồi mới áp dụng |
| Lớp 2 · bộ dò thứ hai (OpenMed) | Tùy chọn, mặc định tắt (`VIGUARD_SECOND_DETECTOR_PATH`, bật bằng `deploy/docker-compose.lop2.yml`). Chỉ gợi ý chỗ nghi ngờ, không tự che. Đo thăm dò: lộ hoàn toàn 6,3% → 0,5% nhưng F2 giảm 0,706 → 0,655 và 83% gợi ý là báo nhầm; chưa cứu được MST/CMND |
| Khôi phục giá trị gốc, tiện ích Chrome | Chưa làm, thuộc Vòng Chung kết (Q14). Mặc định tắt |
| Ứng dụng máy trạm độc lập (Tauri) | Chưa làm. Hiện chạy bằng Docker, giao diện mở trong trình duyệt |

Số đo chính thức trên bộ 12 tài liệu giả (204 thực thể): F2 0,889, che kín 90,2%, lộ hoàn toàn 6,9%. Đây là bộ nhỏ do nhóm soạn, chưa phải kết quả trên tài liệu thật; các cải tiến mới (liên kết tên gọi ngắn, họ tên không dấu, học từ ví dụ) chưa được đo riêng. Xem [`docs/ket-qua-danh-gia.md`](docs/ket-qua-danh-gia.md) và [`docs/tien-do.md`](docs/tien-do.md).

## Cấu trúc repo

| Thư mục | Nội dung |
|---|---|
| `engine/` | Python package `viguard_engine`: nhận diện (luật, GLiNER, luật ngữ cảnh), ẩn danh, đọc và che Word/PDF/ảnh, quét Excel, gợi ý mẫu từ ví dụ |
| `backend/` | FastAPI: REST API, tài khoản và vai trò, chính sách theo phòng ban, nhật ký kiểm toán, xem trước tài liệu trong RAM |
| `web/` | Giao diện React: quét, duyệt, xem trước PDF, quản lý chính sách |
| `eval/` | Bộ dữ liệu giả, script đo chỉ số, thống kê (bootstrap, hoán vị, Holm), notebook kiểm định |
| `deploy/` | Docker Compose (api, web, PostgreSQL), nginx, bản OCR |
| `extension/` | Tiện ích Chrome (Manifest V3), để dành cho Vòng Chung kết |
| `docs/` | Hợp đồng API ([`openapi.yaml`](docs/openapi.yaml)), phương án, kế hoạch, nhật ký thay đổi; [`docs/so-do/`](docs/so-do/README.md) là sơ đồ kiến trúc và luồng người dùng (dựng bằng `scripts/ve_so_do.py`) |

## Hợp đồng giữa các module

- **Trong engine:** `detect(text, policy) -> list[Entity]`, `anonymize(text, entities, mode) -> AnonymizeResult`. Hàm `restore` giữ lại cho Vòng Chung kết. Định nghĩa ở `engine/viguard_engine/entities.py`.
- **Giữa backend và giao diện:** REST API mô tả trong [`docs/openapi.yaml`](docs/openapi.yaml).

Mọi thay đổi hợp đồng phải được cả nhóm duyệt trong một Pull Request riêng.

## Chạy thử

Máy demo đã chuẩn bị sẵn: nhấp đúp [`Mo-ViGuard.cmd`](Mo-ViGuard.cmd) để mở bản hiện có, không build/tải lại.
Đây là launcher còn dùng Docker; xem [phân biệt build, demo và desktop](docs/phuong-an-desktop-demo.md).

Xem [cài đặt, phạm vi và giới hạn OCR](docs/huong-dan-da-dinh-dang.md), [thuật toán và công nghệ](docs/thuat-toan-va-cong-nghe.md) và [kế hoạch model nâng cao](docs/ke-hoach-model-nang-cao.md).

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
