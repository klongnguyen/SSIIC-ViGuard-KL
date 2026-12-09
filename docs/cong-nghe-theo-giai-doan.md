# Công nghệ đã chốt, theo giai đoạn (07/12/2026)

Thứ tự làm theo Q14 (hướng A, [phuong-an-huong-a.md](phuong-an-huong-a.md)): **hoàn thành phần che và xuất tài liệu trước, rồi mới tới giai đoạn LLM.**

Trạng thái trong bảng:

| Ký hiệu                        | Nghĩa                                                                            |
| -------------------------------- | --------------------------------------------------------------------------------- |
| **Đang dùng**            | Đã có trong code và có test                                                  |
| **Che–xuất, chưa làm** | Thuộc giai đoạn hiện tại (che, xuất tài liệu), chưa viết code           |
| **Giai đoạn LLM**        | Chỉ cần khi làm tiện ích Chrome, Gateway, khôi phục (sau phần che–xuất) |
| **Đo, đối chứng**      | Chỉ dùng để đo chỉ số, so sánh; không nằm trong sản phẩm              |
| **Chờ chốt**             | Đã đề xuất, chưa có quyết định                                          |

Phiên bản lấy từ `constraints.txt` và [tai-nguyen.md](tai-nguyen.md).

Trạng thái đối chiếu ngày 10/12/2026 theo [tiến độ hiện hành](tien-do.md). Q16 và đa định dạng nằm trên `fix/docx-hop-chu-trung`, chưa gộp; image API/web đã build/chạy với OCR. Đã chốt PyMuPDF/PaddleOCR/PDF R1/Excel E1; xem [hướng dẫn hiện hành](huong-dan-da-dinh-dang.md). Launcher không build đã có; desktop Tauri độc lập vẫn ở kế hoạch Beta theo Q15, chưa đổi lịch.

## 1. Nền tảng, backend, CSDL

| Công nghệ                     | Phiên bản              | Chốt ở               | Dùng cho                                                                                       | Trạng thái          |
| ------------------------------- | ------------------------ | ---------------------- | ----------------------------------------------------------------------------------------------- | --------------------- |
| Python                          | 3.11                     | Kế hoạch             | Engine, backend, eval                                                                           | **Đang dùng** |
| FastAPI, Starlette, Pydantic    | 0.115.14, 0.46.2, 2.14.4 | Q11 (ghim phiên bản) | REST API                                                                                        | **Đang dùng** |
| Uvicorn, 1 worker               | 0.55.0                   | Q8, Q11                | Chạy API. Theo Q14 lý do "1 worker" (bảng ánh xạ trong RAM) chỉ còn khi bật khôi phục | **Đang dùng** |
| PostgreSQL                      | 16                       | ERD (VL02)             | Người dùng, chính sách, nhật ký kiểm toán                                              | **Đang dùng** |
| SQLAlchemy 2 + Alembic, UUID v4 | 2.1.9, 1.20.1            | Q9 = a                 | ORM, migration                                                                                  | **Đang dùng** |
| psycopg                         | 3.3.9                    | Q9                     | Driver PostgreSQL                                                                               | **Đang dùng** |
| pytest, httpx                   | 9.2.0, 0.29.0            | Kế hoạch             | Kiểm thử (`scripts/kiem_thu.sh`)                                                            | **Đang dùng** |

## 2. Bảo mật

| Công nghệ                                               | Phiên bản                             | Chốt ở         | Dùng cho                                          | Trạng thái                                                                 |
| --------------------------------------------------------- | --------------------------------------- | ---------------- | -------------------------------------------------- | ---------------------------------------------------------------------------- |
| Argon2id (`argon2-cffi`), 19 MiB, t=2, p=1              | 25.1.0                                  | M4 = a, Q5       | Băm mật khẩu                                    | **Đang dùng**                                                        |
| JWT HS256 (`pyjwt`), 30 phút                           | 2.15.1                                  | M5 = a, Q5       | Vé đăng nhập                                   | **Đang dùng**                                                        |
| `python-multipart`                                      | 0.0.34                                  | Q5.3 = b         | Biểu mẫu đăng nhập OAuth2                     | **Đang dùng**                                                        |
| Chuỗi HMAC-SHA256, khóa dẫn xuất từ KEK bằng HKDF   | thư viện chuẩn `hmac`, `hashlib` | M3 = b           | Nhật ký kiểm toán chống sửa                  | **Đang dùng** (làm sớm hơn CK09)                                  |
| Chỉ nghe 127.0.0.1                                       |                                         | Q5.2             | API và CSDL tới khi có TLS                      | **Đang dùng**                                                        |
| Tắt khôi phục mặc định (`VIGUARD_ENABLE_RESTORE`) |                                         | H2 = a           | Không giữ giá trị gốc sau khi che             | **Đang dùng** (07/12)                                                |
| Caddy, TLS 1.3, CA nội bộ                               |                                         | M6 = a           | HTTPS khi nhiều máy trong LAN dùng chung (CK17) | **Che–xuất, chưa làm** (Beta; cần khi demo nhiều máy)           |
| Phân quyền 3 vai trò                                   |                                         | CK01             | Staff, PolicyAdmin, SysAdmin                       | **Che–xuất, chưa làm** (Beta)                                      |
| AES-256-GCM + AAD (`cryptography`)                      | 50.0.2                                  | M1 = a           | Mã hóa bảng ánh xạ (CK05)                     | **Giai đoạn LLM**. Thư viện đã ghim nhưng chưa code nào dùng |
| Mã hóa phong bì, AES Key Wrap, tự hủy 24 giờ        | `cryptography` 50.0.2                 | M2 = c           | Khóa riêng cho từng phiên khôi phục (CK05)   | **Giai đoạn LLM**                                                    |
| Passkey (WebAuthn)                                        |                                         | Q5.1, tùy chọn | Đăng nhập không mật khẩu                     | Tùy chọn ở Chung kết                                                     |

## 3. Nhận diện và che (engine)

| Công nghệ                                                                 | Phiên bản                                            | Chốt ở               | Dùng cho                                                                                          | Trạng thái                                                                                                     |
| --------------------------------------------------------------------------- | ------------------------------------------------------ | ---------------------- | -------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| Regex (thư viện chuẩn `re`) + kiểm tra hợp lệ tự viết             |                                                        | Q2, Q3, Q4             | CCCD (mã tỉnh), SĐT, email, MST, STK, số thẻ (VL07)                                           | **Đang dùng**. `python-stdnum` chỉ dùng để đối chiếu thuật toán MST, không phải phụ thuộc |
| Luật nhãn trường và tiêu đề cột (`labeled_ids.py`) | Thư viện chuẩn `re` | Q16 = b | Hộ chiếu, BHXH, BHYT; cột bảng chữ `|`/tab gồm cả STK, CMND | **Đã triển khai trên nhánh công việc** (09/12), 27 test; chưa đọc cấu trúc bảng Word đầy đủ |
| Chuẩn hóa Unicode NFC                                                     | thư viện chuẩn `unicodedata`                      | Q1                     | Tránh lệch vị trí, lọt dữ liệu                                                              | **Đang dùng**                                                                                            |
| GLiNER `gliner_multi-v2.1` (+ tokenizer `mdeberta-v3-base`)             | gliner 0.2.30, torch 2.15.0, transformers 5.22.2       | Q10 = a                | Họ tên, địa chỉ, tổ chức, nhãn tùy biến (VL09); chạy ngoại tuyến `HF_HUB_OFFLINE=1` | **Đang dùng**                                                                                            |
| Mã theo loại có đánh số `[HO_TEN_1]`                                |                                                        | H1 = a                 | Dạng bản che                                                                                     | **Đang dùng** (chế độ `reversible` của engine; backend không lưu bảng ánh xạ theo H2)         |
| Chính sách theo phòng ban, mã nhãn từ tên, bản nháp rồi áp dụng |                                                        | Q6 = c, Q7 = b, D3 = c | Nhãn bí mật tùy biến (VL13)                                                                   | **Đang dùng**                                                                                            |
| RE2 (`google-re2` 1.1.20251105, BSD-3)                                    |                                                        | D1 = a                 | Regex do quản trị viên nhập, chống ReDoS                                                      | **Đang dùng**                                                                                            |
| Từ khóa + biến thể không dấu, tra bảng băm theo cụm từ            | Tự viết, không thêm thư viện (thay Aho-Corasick) | D2 = g                 | Danh sách ví dụ của nhãn                                                                      | **Đang dùng**                                                                                            |
| NER của underthesea + luật, từ điển họ, danh mục hành chính 2025   |                                                        | Q13, đề xuất a + b  | Tăng Recall họ tên, địa chỉ (CK07)                                                           | **Chờ chốt** Q13 (C5, trước 13/12)                                                                     |
| ONNX Runtime, GLiNER INT8                                                   | 1.32.0                                                 | Kế hoạch (CK15)      | Giảm độ trễ                                                                                    | **Che–xuất, chưa làm** (Beta)                                                                          |
| Dữ liệu giả hợp lý (`faker`)                                         | 40.69.0                                                | Kế hoạch (CK12)      | Phần dữ liệu giả cho bản che                                                                  | **Che–xuất, chưa làm** (GĐ5). Phần "khôi phục bền vững" của CK12 thuộc giai đoạn LLM         |

## 4. Tệp tài liệu

| Công nghệ      | Phiên bản              | Chốt ở          | Dùng cho                                                                                                                                                                                                     | Trạng thái                                                                                      |
| ---------------- | ------------------------ | ----------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------- |
| `lxml` (BSD-3) | 6.2.1                    | VL14              | Đọc, ghi thẳng XML của .docx (thấy cả hộp chữ, chú thích, bình luận, thay đổi được theo dõi, siêu dữ liệu mà python-docx không thấy); parser không nạp DTD, không giải thực thể | **Đang dùng**                                                                             |
| `python-docx`  | 1.2.0                    | Kế hoạch (VL14) | Thay bằng lxml; chỉ dùng trong test để mở lại tệp đã che                                                                                                                                            | Chỉ dùng trong test                                                                             |
| `openpyxl` | 3.1.5 | Chốt E1 10/12 (CK02) | Quét/cảnh báo XLSX theo sheet/ô; không sửa hoặc xuất workbook | **Đã triển khai và chạy test** trên nhánh, chưa gộp/nghiệm thu toàn bộ |
| PyMuPDF | 2.2 (**AGPL-3.0**) | Chốt R1 10/12 (CK06) | PDF/ảnh mới từ pixel đã che; xem trước và duyệt từng trang | **Đã triển khai và smoke Linux**, chưa gộp/nghiệm thu toàn bộ |
| PaddleOCR / PaddleX / PaddlePaddle CPU | 3.8.0 / 3.8.0 / 3.3.1 | Chốt OCR cơ sở 10/12 | Worker venv riêng, model cục bộ có revision/hash | **Đã chạy offline dữ liệu giả**; Latin v5 còn thiếu dấu tiếng Việt, bắt buộc duyệt tay |
| Granite-Docling / Surya / Vintern | Chưa ghim bản triển khai | Chốt đưa vào roadmap 10/12 | Đọc tài liệu nâng cao; [kế hoạch](ke-hoach-model-nang-cao.md) | **Kế hoạch phát triển**, chưa tích hợp |

## 5. Giao diện và triển khai

| Công nghệ                                                                       | Phiên bản                         | Chốt ở          | Dùng cho                                                                                   | Trạng thái                                         |
| --------------------------------------------------------------------------------- | ----------------------------------- | ----------------- | ------------------------------------------------------------------------------------------- | ---------------------------------------------------- |
| Vite + React + TypeScript + Tailwind | 8.4.1, 19.3.1, 7.0.2, 4.3.5 | Kế hoạch (VL06) | Đăng nhập, quét, chính sách, so sánh bản gốc và bản che; chưa dùng react-router trong package hiện tại | **Đang dùng**; đã thêm PDF/ảnh và Excel E1 ngày 10/12 trên nhánh công việc |
| recharts                                                                          | 3.11.3                              | Kế hoạch (CK14) | Dashboard thống kê kiểm toán                                                            | **Che–xuất, chưa làm** (GĐ5)              |
| Docker Compose: db + api + web | Docker 29.9.3 | Kế hoạch | Chạy hệ thống, nginx ở 127.0.0.1:8080 | **Đang dùng** (07/12) |
| Mô hình gắn chỉ đọc, torch bản CPU; OCR venv riêng | Kích thước image cần đo lại sau bổ sung OCR | Kế hoạch (VL18) | Demo dùng bản đã chuẩn bị | **Đã build/chạy 10/12**, còn tổng duyệt toàn cụm tắt Wi-Fi VL21 |
| Launcher PowerShell + CMD | `Mo-ViGuard.cmd` | Demo Vòng Loại | Mở bản có sẵn, không build/pull/recreate | **Đã kiểm tra khi dịch vụ sẵn**, chưa phải desktop độc lập |
| Git hook pre-commit, GitGuardian                                                  |                                     | Quy trình nhóm  | Bắt buộc ghi nhật ký; chặn chuỗi bí mật                                             | **Đang dùng**                                |

## 6. Giai đoạn LLM (làm sau phần che–xuất)

| Công nghệ                                                               | Chốt ở           | Dùng cho                                                        | Trạng thái                                                                     |
| ------------------------------------------------------------------------- | ------------------ | ---------------------------------------------------------------- | -------------------------------------------------------------------------------- |
| Khôi phục giá trị gốc (`restore()` trong engine, `/api/restore`) | Q14, H2 = a        | Thay mã giả trong câu trả lời của AI bằng giá trị thật | **Giai đoạn LLM**. Code đã có, tắt mặc định (H2)                  |
| Bảng ánh xạ mã hóa trong PostgreSQL (`Encrypted_Mappings`)         | Q8 → CK05, M1, M2 | Lưu phiên khôi phục an toàn                                 | **Giai đoạn LLM**                                                        |
| Tiện ích Chrome, Manifest V3                                            | CK08               | Che khi dán vào ChatGPT/Gemini, khôi phục câu trả lời     | **Giai đoạn LLM** (nêu là hướng phát triển ở hồ sơ Vòng Loại) |
| LLM Gateway tương thích OpenAI (`/v1/chat/completions`)              | CK11               | Ứng dụng nội bộ chỉ đổi `base_url`                      | **Giai đoạn LLM**                                                        |
| Ollama (LLM cục bộ)                                                     | CK17               | LLM dự phòng khi mất mạng                                    | **Giai đoạn LLM** (chưa cài)                                           |

## 7. Đo chỉ số và đối chứng (không nằm trong sản phẩm)

| Công nghệ                                      | Phiên bản     | Việc                               | Trạng thái                                        |
| ------------------------------------------------ | --------------- | ----------------------------------- | --------------------------------------------------- |
| Script đo Precision, Recall, F2, độ trễ, RAM | Python | VL19 | **Đã dùng** cho lần đo 1 (07/12), giữ nguyên số liệu chính thức; tập giữ riêng chờ duyệt nhãn, có giới hạn tính độc lập |
| `faker` vi_VN                                  | 40.69.0         | CK04: sinh 20 tài liệu tổng hợp | **Đo, đối chứng** (Beta)                  |
| Presidio + spaCy `en_core_web_lg`              | 2.2.366, 3.8.18 | CK16: phương án đối chứng B2  | **Đo, đối chứng** (GĐ5)                  |

## 8. Đã cân nhắc và không dùng

| Công nghệ                                                | Lý do                                                  | Nguồn        |
| ---------------------------------------------------------- | ------------------------------------------------------- | ------------- |
| passlib, bcrypt                                            | Giới hạn 72 byte; chọn Argon2id                      | M4            |
| `NlpHUST/ner-vietnamese-electra-base`                    | Không ghi giấy phép                                  | Q10, Q13      |
| `vinai/phobert-base-v2`, VnCoreNLP                       | AGPL-3.0; không khai báo giấy phép                  | Q13           |
| `AITeamUIT/gliner2-pii500k-final-model`                  | Không nạp được                                     | VL01          |
| `gliner_multi_pii-v1`                                    | Bỏ sót toàn bộ địa chỉ                           | Q10           |
| Redis                                                      | Thêm dịch vụ cần vận hành                         | Q8            |
| Vault, HSM                                                 | Quá sức trong thời gian thi; để thương mại hóa | M2            |
| Mã giả danh HMAC, FPE (FF1)                              | Công cụ AI liên kết được các phiên             | M7 (để sau) |
| Thư viện `regex` có giới hạn giờ, tiến trình con | Không chặn được ReDoS chắc chắn (nếu D1 = a)    | D1            |
