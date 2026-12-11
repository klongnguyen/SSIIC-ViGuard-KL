# Thuật toán và công nghệ ViGuard đang sử dụng

Cập nhật 10/12/2026, lập từ mã nguồn nhánh `fix/docx-hop-chu-trung` (HEAD `39f03ca` cùng phần W3 chưa commit) và `constraints.txt`. Chỉ liệt kê thứ **đang có trong mã**. Mục nào mới ở mức kế hoạch hoặc chưa nối vào luồng chạy thì nằm riêng ở mục 8.

---

## 1. Tổng quan luồng xử lý

```
Trình duyệt (React) → nginx → FastAPI → engine (viguard_engine) → mô hình / OCR cục bộ
                                  └→ PostgreSQL (tài khoản, chính sách, nhật ký số lượng)
```

1. Tải tệp lên, nhận dạng loại theo **nội dung** (không theo đuôi tệp).
2. Trích chữ (DOCX / PDF / ảnh qua OCR / XLSX), chuẩn hóa Unicode NFC.
3. Nhận diện thực thể: regex có kiểm tra hợp lệ + quy tắc ngữ cảnh + GLiNER + nhãn tùy biến của phòng ban.
4. Giải quyết chồng lấn giữa các thực thể.
5. Người dùng duyệt thực thể, vùng che.
6. Che và xuất (DOCX sửa XML trực tiếp; PDF/ảnh xuất lại từ pixel đã che; XLSX chỉ quét).

Tài liệu giữ trong RAM, không ghi đĩa. Hướng A (Q14): che một chiều, không khôi phục.

---

## 2. Thuật toán nhận diện (engine)

### 2.1 Regex có kiểm tra hợp lệ — `detect.py`, `validators.py`

| Loại | Cách nhận | Thuật toán kiểm tra |
|---|---|---|
| EMAIL | Regex, có điều kiện lùi `(?<![\w.+-])` để tránh quét bình phương độ dài | không |
| SDT | Regex di động VN, chấp nhận `+84`/`84`/`0` và dấu ngăn | Đầu số 03, 05, 07, 08, 09; đúng 10 số |
| SDT (di động đầu cũ, 11/12) | 11 số đầu 012x, 016x, 0186, 0188, 0199 (trước khi chuyển sang 10 số năm 2018) | Đúng đầu số, loại dãy điền cho có; **cần từ khóa** |
| SDT (bàn, tổng đài, 11/12) | **Mặc định tắt**, bật bằng `policy["landline_numbers"] = True`: theo hướng dẫn gán nhãn, số bàn/tổng đài của tổ chức là thông tin liên hệ công khai. Khi bật: `02x` 11 số (kể cả `(024)`, `+84 24`), số `0` 10–11 chữ số khác (mã vùng cũ), tổng đài `1800`/`1900` | Số `02x`: mã vùng thuộc 63 mã sau chuyển đổi 2017 (**danh sách chưa đối chiếu tay với văn bản gốc**). Mã vùng cũ, tổng đài: **cần từ khóa** ("điện thoại", "tel", "fax", "tổng đài"…) |
| MST | 10 số, hoặc 10 + 3 số chi nhánh; từ 11/12 thêm dạng nhóm 4-3-3 cùng dấu ngăn | Chữ số kiểm tra theo trọng số (31, 29, 23, 19, 17, 13, 7, 5, 3), `check = 10 − (tổng mod 11)`; loại chi nhánh `000` |
| CCCD | 12 số, liền hoặc nhóm 3-3-3-3 / 4-4-4 cùng dấu ngăn | Mã tỉnh nằm trong 63 mã (Thông tư 07/2016/TT-BCA, đối chiếu tay 63/63), chữ số giới tính/thế kỷ hợp lệ, năm sinh không ở tương lai, loại dãy điền cho có |
| CMND | 9 số; từ 11/12 thêm 12 số và dạng nhóm 3-3-3(-3)/4-4-4 | Loại dãy điền cho có; 12 số phải hợp lệ như CCCD; **bắt buộc có từ khóa ngữ cảnh** ("cmnd" không còn là từ khóa của CCCD, nên số 12 chữ số sau nhãn CMND giữ loại CMND) |
| SO_THE | 12–19 số | **Luhn** (ISO/IEC 7812-1) |
| STK | 8–19 số | Loại dãy điền cho có; **bắt buộc có "STK" hoặc tên ngân hàng** |

- **Dãy điền cho có** (`is_dummy_number`): toàn một chữ số hoặc tăng/giảm liên tiếp (123456789).
- **Từ khóa ngữ cảnh hai phía** (cửa sổ 40 ký tự): từ khóa trước thực thể, từ khóa sau ("… tại Vietcombank") và từ khóa phủ định ("mã đơn hàng" ngăn nhận nhầm CCCD).
- **Không dính vào dãy số dài hơn** ở trước/sau (kể cả dãy viết cách bằng dấu cách, chấm, gạch).

### 2.2 Số định danh theo nhãn trường — `labeled_ids.py` (Q16 = b)

Hộ chiếu, BHXH, BHYT không có chữ số kiểm tra, nên nhận theo ngữ cảnh:
1. Nhãn đứng trước trên cùng dòng (≤ 40 ký tự, giữa nhãn và số không có chữ số khác);
2. Nhãn chiếm trọn dòng ngay trước (ô nhãn / ô giá trị của bảng Word);
3. Cột bảng chữ (ngăn bằng `|` hoặc tab) có tiêu đề là nhãn (áp dụng cả STK, CMND).

Chặn số tiền, tỉ lệ (`%`, "đồng", dấu ngăn hàng nghìn). BHXH 12 số hợp lệ như CCCD thì nhường luật CCCD.

**MST theo nhãn (11/12):** nhãn "MST", "mã số thuế", "mã số doanh nghiệp", "tax code"… Giá trị 10 hoặc 13 số, viết liền,
cách từng chữ số (ô mẫu biểu) hoặc có gạch chi nhánh. Khi nhãn đứng **sát** giá trị, cột bảng có tiêu đề MST, hoặc số
có đúng chữ số kiểm tra, thì nhận dù sai chữ số kiểm tra (gõ sai vẫn là MST cần che). Riêng số 12 chữ số sau nhãn MST
phải hợp lệ như CCCD và giữ loại MST: từ 01/7/2025 mã số thuế cá nhân là số định danh 12 số (Thông tư 86/2024/TT-BTC).

### 2.3 Quy tắc không cần mô hình

| Module | Thuật toán |
|---|---|
| `address.py` | Bắt địa chỉ **sau nhãn** ("Địa chỉ:", "Trụ sở:", "Address:"…) tới hết trường; điểm dừng là xuống dòng, chấm phẩy, chấm hết câu (trừ "TP.", "P.", "Q."), hoặc nhãn trường khác; quá dài thì cắt ở dấu phẩy gần nhất |
| `org.py` | Bắt tên doanh nghiệp theo **loại hình pháp lý** ("Công ty TNHH…", "… CO., LTD"); lấy các từ viết hoa/số/từ ngành nghề, dừng ở từ lạ hoặc dấu câu |
| `coref.py` (W1) | **Liên kết tên gọi ngắn** với họ tên đầy đủ trong cùng tài liệu: danh xưng (anh, chị, ông, bà, Mr, Ms…) + 1–2 từ cuối của họ tên đã nhận; phải viết hoa; tối đa 500 họ tên nguồn |
| `names_unaccented.py` (W2) | **Họ tên không dấu** theo cấu trúc HỌ + đệm* + TÊN (ASCII); họ không nhập nhằng bắt mọi nơi, họ nhập nhằng (Le, Do, Ho, Mai…) chỉ bắt khi có danh xưng/nhãn; loại tên đường, chức danh, nhãn trường |
| `signature_anchors.py` | Điểm neo khối chữ ký ("ĐẠI DIỆN BÊN", "Ký, ghi rõ họ tên"…) sau khi **bỏ dấu + hạ chữ thường** (`fold`) |

### 2.4 Mô hình GLiNER — `ner.py`

- **GLiNER `gliner_multi-v2.1`** (Apache-2.0), nhận diện **zero-shot**: họ tên (`person name`, ngưỡng 0,50), tổ chức (`organization`, 0,50), địa chỉ (`address`, 0,45). Không huấn luyện thêm.
- Chạy một lần nạp, **khóa luồng** (`threading.Lock`), CPU, theo lô 4.
- Quy trình cho một văn bản (đã NFC):
  1. **Mở rộng tạm viết tắt** (P., Q., TP., TX., Cty) chỉ khi chắc là địa chỉ, giữ **bảng quy đổi vị trí** về văn bản gốc.
  2. **Cắt đoạn trượt** 250 từ, **gối đầu** 50 từ, chạy theo lô.
  3. Quy đổi vị trí, gộp kết quả trùng ở vùng gối đầu, **lọc theo ngưỡng từng nhãn**.
  4. **Nối mảnh địa chỉ** bị mô hình cắt rời và mở rộng tới hết đơn vị hành chính phía sau.
  5. Lọc cụm là vai trò hợp đồng (Party A, ĐẠI DIỆN BÊN…) ra khỏi tổ chức/họ tên.
- Giao diện `NerModel` (Protocol) để thay/thêm mô hình khác mà không sửa `detect()`.

### 2.5 Nhãn tùy biến của phòng ban — `custom.py`

- **Regex của quản trị viên chạy bằng RE2** (`google-re2`): thời gian tuyến tính theo độ dài văn bản, **chống ReDoS**; từ chối lookaround/tham chiếu ngược, giới hạn 500 ký tự.
- **Từ khóa từ danh sách ví dụ** (tối đa 2000/nhãn): tra **bảng băm các cụm từ**, mỗi vị trí thử tối đa 12 từ, nên thời gian không phụ thuộc số từ khóa. So khớp theo từ, không phân biệt hoa thường, coi dấu cách/gạch/chấm là như nhau; `match_unaccented` khớp thêm dạng bỏ dấu.
- **Danh sách loại trừ** (tên công ty mình, sản phẩm công khai) bị lọc khỏi kết quả.

### 2.6 Tự chọn tên nhãn GLiNER — `label_tuning.py` (W3, chưa commit)

Thử tối đa 6 cách đặt tên nhãn trên **đoạn quanh ví dụ** (cửa sổ 250 ký tự), xếp hạng theo: recall tìm lại ví dụ, báo nhầm trên tài liệu âm, bắt thêm ở tài liệu dương (trọng số 0,25), điểm **F2**. Có ngân sách thời gian; ít ví dụ thì cảnh báo. Chỉ **gợi ý**, không tự áp. Hiện chưa có giao diện.

### 2.7 Giải quyết chồng lấn — `_resolve_overlaps`

**Bước 0 (11/12): tách định danh ra khỏi thực thể khác.** Luật địa chỉ, luật tên doanh nghiệp (`address.py`, `org.py`)
cũng mang nguồn REGEX, nên trước đây có thể "nuốt" một số điện thoại hay mã số thuế đã kiểm tra hợp lệ nằm trong
cùng dòng. Nay mỗi định danh nguồn REGEX (SĐT, CCCD, CMND, MST, STK, thẻ, email, hộ chiếu, BHXH, BHYT) cắt thực thể
loại khác chồng lên nó thành các mảnh. Chỉ giữ mảnh có ít nhất 2 chữ cái và không phải tên trường trơn
("ĐT", "MST", "Email"…). Thực thể nằm trọn trong định danh thì bỏ.

Sau đó, khi hai thực thể còn chồng nhau, giữ theo thứ tự ưu tiên (sắp giảm dần rồi chọn tham lam):
1. nguồn regex hơn mô hình;
2. đoạn dài hơn;
3. có từ khóa ngữ cảnh;
4. từ khóa gần hơn;
5. thứ hạng loại (`_TYPE_RANK`: EMAIL 9 > BHYT/HO_CHIEU 8 > CCCD 6 > CMND 5 > BHXH 4,5 > STK 4 > SO_THE 3…);
6. điểm mô hình cao hơn.

### 2.7b Lan che theo giá trị — `propagate.py` (11/12)

Sau W1, mỗi giá trị đã nhận được tìm lại ở mọi chỗ khác trong tài liệu chưa bị phủ, rồi thêm thực thể cùng loại,
cùng điểm, cùng nguồn. Ví dụ: tên viết IN HOA ở khối chữ ký mà mô hình bỏ sót, hay số tài khoản viết lại với dấu ngăn
khác. Điều kiện để tránh che nhầm:

- loại số: giá trị từ 8 chữ số trở lên, dấu ngăn được phép khác nhau;
- email: không phân biệt hoa thường;
- loại chữ: từ 2 từ và 6 ký tự trở lên, không phân biệt hoa thường, nhưng chỗ khớp phải có chữ hoa (để "an bình"
  trong câu thường không bị che theo tên "An Bình").

Giá trị dài được xét trước, tối đa 2000 giá trị. Tắt bằng `policy["propagate_values"] = False`.

### 2.8 Ẩn danh — `anonymize.py`

- Mã giữ chỗ `[LOAI_n]`; **cùng một giá trị nhận cùng một mã** trên toàn tài liệu.
- Loại chỉ gồm chữ số (SDT, CCCD, CMND, MST, SO_THE, STK, BHXH) được **chuẩn hóa chỉ giữ chữ số** để "0912.345.678" và "0912345678" là một.
- Chế độ `redact`: thay bằng `[DA_CHE]`, không lưu ánh xạ. Chế độ `reversible` có mã nhưng khôi phục **tắt mặc định** (`VIGUARD_ENABLE_RESTORE=false`).

---

## 3. Xử lý tệp

| Định dạng | Cách làm | Thư viện |
|---|---|---|
| **DOCX** (`docx_mask.py`) | Đọc thẳng gói OOXML (zip + XML) bằng lxml, che cả thân bài, bảng, hộp chữ, đầu/chân trang, chú thích, bình luận, mã trường/liên kết, chữ thay thế, siêu dữ liệu; thực thể vắt nhiều run vẫn thay được; chấp nhận thay đổi theo dõi; xóa tác giả/công ty/thuộc tính/ảnh thu nhỏ. **Từ chối** macro, nhúng, biểu đồ, SmartArt, ActiveX, DOCTYPE (chặn XXE, bom thực thể), zip quá lớn/tên lạ (chặn bom zip, `../`) | `lxml` |
| **Chữ ký trong Word** (S1) | Ảnh trong khối chữ ký thay bằng khối đặc và xóa ảnh gốc khỏi gói | `lxml` |
| **PDF** (R1, `document.py`) | Trích chữ + vị trí, vẽ **hộp đen lên pixel** (lề 3 px), dựng **PDF mới chỉ chứa ảnh** đã che (không phủ lên lớp chữ gốc nên không để sót); bắt buộc duyệt từng trang; trang chưa đọc đầy đủ phải che kín | `pymupdf`, `Pillow` |
| **Ảnh PNG/JPEG** | Qua OCR rồi che pixel như PDF | `Pillow`, PaddleOCR |
| **OCR** (`ocr_worker.py`) | **PaddleOCR PP-OCRv5** (detector server + recognizer Latin mobile), chạy **tiến trình riêng** trong venv riêng, model cục bộ, offline; có cảnh báo `ocr_limited` do Latin v5 mất một số dấu tiếng Việt | `paddleocr 3.8.0`, `paddlepaddle 3.3.1` |
| **XLSX** (E1, `xlsx_scan.py`) | **Chỉ quét/cảnh báo** ô, ẩn, ghi chú, công thức; **không xuất** workbook; dùng chung giới hạn zip với DOCX | `openpyxl` |
| **Đề xuất vùng chữ ký** (S2, `signature.py`) | Tìm **vết mực** quanh dòng điểm neo: lưới 300 ô ngang, ngưỡng mực 220, xóa vùng chữ đã đọc chắc, loại **nét kẻ mảnh** (đoạn liền ≥ 24 ô, hai bên trống), gộp thành hộp (≤ 10% trang); PDF có ảnh nhúng thì dùng ảnh gần điểm neo. Chỉ đề xuất, người duyệt giữ/bỏ | `Pillow` |

**DOCX, bổ sung 11/12:**

- **Kho customXML** (`customXml/`, `customXML/` của Google Docs, kể cả mã hóa UTF-16) trước đây làm tệp bị từ chối. Nay
  kho bị **bỏ hẳn** khỏi gói, cùng quan hệ, khai báo kiểu, và mọi `w:dataBinding` trong vùng nội dung (để Word không
  điền lại từ kho). Chỉ cảnh báo khi kho có chữ; kho rỗng của mẫu Word mặc định thì bỏ không báo. Nội dung hiển thị không đổi.
- **Kiểm tra sau khi che (fail-closed):** sau khi lưu, engine đọc lại **mọi phần XML** của gói, kể cả phần không đọc khi
  che như `styles.xml`, và **bỏ qua** `mc:Fallback`, theme, fontTable, `[Content_Types].xml`, tên ứng dụng trong `app.xml`.
  Với mỗi giá trị đã che, engine đếm số lần nó còn xuất hiện; so khớp sau khi bỏ khoảng trắng, còn số thì chỉ so phần
  chữ số. Nếu số lần còn lại nhiều hơn số lần người dùng chủ động giữ trong bản xem trước, engine **không xuất** và báo
  tên phần còn sót. Trên 12 tệp VL03 và 4 tệp Word đề cương/báo cáo của chính nhóm (không phải tài liệu kiểm định), bước này không từ
  chối nhầm tệp nào và tốn dưới 1,1 giây mỗi tệp.

Giới hạn an toàn: ≤ 40 trang, 10 triệu pixel/trang, 60 triệu pixel tổng, 32 MiB bộ nhớ, 200.000 ký tự, 50.000 đơn vị; nhận dạng loại theo **magic bytes**; tệp tối đa 20 MB.

---

## 4. Backend

| Mảng | Thuật toán / công nghệ |
|---|---|
| API | **FastAPI 0.115.14** + Starlette 0.46.2, **Uvicorn**, **Pydantic 2**; hợp đồng `docs/openapi.yaml` |
| CSDL | **PostgreSQL 16**, **SQLAlchemy 2.1.9** (ORM kiểu `DeclarativeBase`), **Alembic 1.20.1** (migration 0001, 0002), **psycopg 3** |
| Mật khẩu | **Argon2id** (19 MiB, t=2, p=1) qua `argon2-cffi`; băm giả cho tài khoản không tồn tại (chống dò tài khoản), một thông báo lỗi chung; mật khẩu 12–128 ký tự |
| Chống dò mật khẩu | `LoginLimiter`: cửa sổ 15 phút, **5 lần sai theo tài khoản và theo IP**, chờ 60 s rồi **gấp đôi mỗi lần**, tối đa 15 phút → 429 |
| Phiên | **JWT HS256** (`pyjwt`), hạn 30 phút, `JWT_SECRET` ≥ 32 byte, `Cache-Control: no-store` |
| Phân quyền | Vai trò `Staff` / `PolicyAdmin`, chính sách theo `dept_id` trong vé |
| Nhật ký kiểm toán | `audit_logs` chỉ lưu **số lượng thực thể**; **chuỗi HMAC-SHA256** `hash_i = HMAC(K_audit, hash_{i−1} ‖ dòng_i)`; `K_audit` dẫn xuất từ KEK bằng **HKDF-SHA256 (RFC 5869)**; so sánh `hmac.compare_digest`; **khóa advisory PostgreSQL** để ghi tuần tự, chuỗi không rẽ nhánh |
| Phiên xem trước | Giữ trong **RAM** có TTL 300 s (`threading.Timer`), hạn mức, kiểm tra chủ sở hữu; không giữ byte tệp đầu vào; `spool_max_size` đặt cao hơn giới hạn tải để multipart không ghi tệp tạm ra đĩa |
| Chính sách | Bản nháp riêng, `POST /draft/apply` để áp dụng; quét thử bằng chính sách nháp (Q6 = c); mã nhãn sinh từ tên, giữ chữ số (Q7 = b) |
| Mã hóa | `cryptography 50.0.2` đã ghim trong constraints, nhưng AES-256-GCM cho bảng ánh xạ **chưa dùng** (khôi phục tắt, mục CK05) |

Endpoint chính: `/health`, `/api/auth/login`, `/api/scan`, `/api/anonymize`, `/api/files/scan`, `/api/files`, `/api/files/preview/{scan_id}/{page}`, `/api/policies/{dept}/rules|draft|draft/rules|draft/label-prompts|draft/apply`.

---

## 5. Giao diện web

React 19.3.1, TypeScript 7.0.2, Vite 8.4.1, Tailwind CSS 4.3.5, Vitest 5.1.2 (6 test), Playwright-core 1.65.2 (kịch bản demo e2e trên Edge). Vé chỉ giữ trong bộ nhớ trình duyệt. Thành phần: đăng nhập, không gian làm việc, xem trước tài liệu (vẽ vùng, duyệt từng trang, tô vùng chữ ký đề xuất), danh sách thực thể, trang quản lý chính sách.

---

## 6. Hạ tầng, triển khai, an toàn

| Thành phần | Công nghệ / biện pháp |
|---|---|
| Container | **Docker Compose** (`db` PostgreSQL 16, `api`, `web`); override `docker-compose.ocr.yml` bật OCR |
| Image API | `python:3.11-slim`, **torch 2.15.0 bản CPU**, chạy bằng người dùng không phải root, HEALTHCHECK |
| Image web | Build Node 22 (alpine) → **nginx-unprivileged 1.29**, không chạy root |
| Chạy offline | Mô hình gắn **chỉ đọc** (`/models:ro`), `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, tắt telemetry; mạng DB nội bộ, không mở cổng |
| nginx | CSP chặt (`default-src 'self'`, `frame-ancestors 'none'`…), `X-Content-Type-Options`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `COOP`, `Permissions-Policy`; **không ghi tệp tạm** (`proxy_max_temp_file_size 0`); chỉ nghe 127.0.0.1 |
| Bí mật | `tao_bi_mat.py` sinh `.env` và KEK (`deploy/secrets`), không commit; Docker secrets |
| Thư viện đối chiếu | `python-stdnum` (đối chiếu MST), `faker`, `presidio-analyzer/anonymizer` + `spacy` (phương án đối chứng CK16) |
| Launcher | `Mo-ViGuard.cmd` → `scripts/mo_demo.ps1` (dùng image sẵn, `--no-build --pull never`) |
| CI/CD | GitHub Actions `kiem-thu.yml` (Python 3.11, PostgreSQL 16 thật, Node 22); hook `pre-commit` chạy `scripts/kiem_thu.sh` và chặn commit code thiếu nhật ký |
| Kiểm thử | pytest 9.2 (engine, backend, eval), Vitest (web); ghim phiên bản bằng `constraints.txt` |

---

## 7. Đánh giá và thống kê (`eval/`)

| Việc | Thuật toán |
|---|---|
| Chỉ số nhận diện | Khớp chặt (đúng đầu, cuối, loại): Precision, Recall, F1, **F2** (Recall nặng gấp đôi Precision vì bỏ sót đắt hơn che thừa), micro theo loại và gộp; "che kín", "lộ hoàn toàn" |
| Khoảng tin cậy | **Bootstrap theo tài liệu** (lấy mẫu lại có hoàn lại, 2000 lượt, hạt giống 2026) |
| So sánh cặp | **ΔF2 bootstrap cặp** + **kiểm định hoán vị theo tài liệu** (chính xác nếu ít tài liệu, Monte Carlo 9999 lượt nếu nhiều) |
| Hiệu chỉnh | **Holm** cho nhiều so sánh |
| Dữ liệu | 12 tài liệu giả/204 thực thể (VL03, số chính thức F2 0,889); 20 tài liệu/448 thực thể tập giữ riêng (chờ duyệt nhãn) |
| Công cụ | Notebook Colab (suy luận 5 cấu hình, không huấn luyện), `comment_sang_nhan.py` (comment Word → `.labels.json`), bộ nạp đầu vào thực, lưu Drive |
| Bổ sung 11/12 (chưa có số) | `phan_tich_khong_xet_loai.py` (hậu kiểm: định danh trực tiếp lộ bao nhiêu khi không xét loại, gộp CMND/CCCD/MST 12 số), `do_tien_ich_ai.py` (LLM cục bộ trả lời trên bản gốc và bản che: chrF, token F1, giữ dữ kiện; mã nhất quán so với `[DA_CHE]`), `cham_nguoi_duyet.py` (thử nghiệm người duyệt có/không lớp 2, `docs/thu-nghiem-nguoi-duyet.md`), `do_presidio.py` (đối chứng Presidio) |

---

## 8. Có trong dự án nhưng chưa vào luồng chạy chính

- **Nhận diện lai (Q17, chốt 11/12; CK07a–CK07f xong và là đường chạy mặc định, CK07g chờ tập kiểm thử sạch):** ba nguồn (luật, GLiNER kể cả ứng viên dưới ngưỡng, OpenMed) → Fusion gom cụm, ghi nguồn → bộ luật chọn kết quả khi hai mô hình cùng thấy (kiểm hợp lệ → đồng thuận → ranh giới sạch → nhãn trường → ưu tiên nguồn theo loại → không quyết được thì che cả hai và gắn cờ) → định tuyến tự che, tự che kèm cờ hoặc cần duyệt, qua hàm `detect_hybrid`. Backend gọi hàm này mặc định (`VIGUARD_HYBRID`; `=0` là đường dự phòng chỉ luật và GLiNER). Sàn ứng viên GLiNER 0,30 và ngưỡng OpenMed 0,5 đã khóa bằng băm ở `eval/cau_hinh_lai.khoa.json`. Lớp 2 cũ (OpenMed chỉ gợi ý, `find_suspects`) đã gỡ khỏi sản phẩm; engine giữ hàm đó chỉ cho công cụ đo so sánh. Đặc tả: [`phuong-an-lai-openmed-gliner.md`](phuong-an-lai-openmed-gliner.md).
- **Khôi phục (`restore`)** và bảng ánh xạ mã hóa AES-256-GCM/AES Key Wrap (CK05, CK08): có hàm, **tắt mặc định** theo Q14; chưa nối bảng mã hóa.
- **NlpHUST NER** (NER tiếng Việt, CK07): chưa có giấy phép, chỉ dùng nội bộ; Q13 thay thế chưa chốt.
- **Presidio** (CK16): chỉ làm phương án đối chứng (`eval/do_presidio.py`: cấu hình mặc định và cấu hình tiếng Việt + GLiNER như ViGuard).
- **Granite-Docling, Surya, Vintern** (`docs/ke-hoach-model-nang-cao.md`): kế hoạch phát triển, chưa tích hợp.
- **Tiện ích Chrome** (`extension/`), **desktop Tauri** (Q15 Beta), **Caddy TLS** (CK17): chưa làm.
- **Con dấu** (S3), **Excel xuất** (E2): chưa làm.
- **Thu hồi vé/refresh token** (CK01): chưa làm.

## 9. Giới hạn đã biết

- OCR Latin mất một số dấu tiếng Việt dù điểm cao; chưa nghiệm thu tự động tên/địa chỉ trên bản quét, bắt buộc duyệt ảnh.
- GLiNER chạy CPU, khoảng 5–7 ms/từ, RAM khoảng 2,7 GB; mô hình hạ điểm tên IN HOA trong văn bản dài, nên có `org.py` bù.
- Ngưỡng mô hình chưa chỉnh (F2 phẳng trong 0,30–0,50); W1, W2, W3 và S1, S2 chưa đo trên dữ liệu thật.
- Tập đánh giá VL03 nhỏ và là dữ liệu giả; kết quả 100% ở vài loại phản ánh mẫu ít, không chứng minh tổng quát hóa.
