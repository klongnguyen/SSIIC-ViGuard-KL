# Kế hoạch triển khai ViGuard theo giai đoạn

Nguồn: Chương 4 (Bảng 4.1) và Chương 6 (Bảng 6.1, 6.2, 6.3) của báo cáo đề xuất, cùng các mã việc đã ghi trong code khung.

Tiến độ đối chiếu ngày **10/12/2026** ở [tien-do.md](tien-do.md) (bổ sung Q17 ngày 11/12). Q16 và sửa hộp chữ Word nằm trên `fix/docx-hop-chu-trung`, chưa gộp vào `dev`; image Docker đã build/chạy lại cùng đa định dạng và OCR để test, chưa tổng duyệt VL21. Từ 07/12 trưởng nhóm phụ trách toàn bộ Vòng Loại với công cụ AI hỗ trợ; các cột TV1–TV3 dưới đây giữ chuyên môn ban đầu và nhu cầu duyệt độc lập.

- **TV1**: AI và nhận diện (`engine/`, `eval/`)
- **Chốt 11/12 (Q17):** [kiến trúc nhận diện lai OpenMed + GLiNER + bộ luật ViGuard](phuong-an-lai-openmed-gliner.md), trưởng nhóm quyết định **triển khai hoàn toàn**: kiến trúc lai thay lớp 1 + lớp 2 làm đường chạy chính, qua CK07a–CK07g. **CK07a–CK07f xong 11/12:** kiến trúc lai là đường chạy mặc định, lớp 2 cũ đã gỡ khỏi sản phẩm, sàn ứng viên chốt 0,30, cấu hình đã khóa; CK07g chờ tập kiểm thử sạch. Số đã báo cáo (kiến trúc cũ) không đổi; số đo của kiến trúc lai là thăm dò trên bộ giả VL03, cấu hình khác.
- **Bổ sung đã chốt 10/12:** [PDF R1, PaddleOCR và Excel E1](huong-dan-da-dinh-dang.md); [Granite/Surya/Vintern trong kế hoạch phát triển](ke-hoach-model-nang-cao.md). Triển khai trên nhánh công việc, chưa gộp/nghiệm thu toàn cụm; không tăng số việc VL hoàn tất.
- **TV2**: Backend, CSDL, triển khai (`backend/`, `deploy/`)
- **TV3**: Frontend, dữ liệu, sản phẩm (`web/`, `extension/`, báo cáo, slide)
- Mã có dấu `*` chưa xuất hiện trong repo, được gán thêm để lấp chỗ trống. Nếu nhóm đã có bảng mã gốc thì đối chiếu và sửa lại.
- Cột **Trạng thái**: `Chưa làm` / `Đang làm` / `Bị chặn` / `Xong` (theo [CONTRIBUTING.md](../CONTRIBUTING.md)).

## Tổng quan

| Giai đoạn | Thời gian | Mục tiêu | Mốc kết thúc |
|---|---|---|---|
| GĐ0. Chốt nền tảng | 05/12 – 06/12 | Chọn mô hình, chốt ERD và hợp đồng API | Hợp đồng API được cả nhóm duyệt |
| GĐ1. Lõi xử lý | 07/12 – 08/12 | Quét, che chạy qua API; nộp đăng ký | Đã nộp đơn đăng ký; API lõi chạy với engine thật |
| GĐ2. MVP | 09/12 – 10/12 | Giao diện đầu cuối, .docx, Docker ngoại tuyến | MVP chạy trên máy demo, không cần Internet |
| GĐ3. Hồ sơ Vòng Loại | 11/12 – 12/12 | Đo chỉ số, báo cáo, slide, video | **Thi Vòng Loại 12/12** |
| GĐ4. Bản Beta | 13/12 – 23/12 | Bảo mật, phân quyền, Gateway, .xlsx/.pdf | Bản Beta |
| GĐ5. Hoàn thiện và thực nghiệm | 24/12 – 31/12 | Tiện ích Chrome, dữ liệu giả, dashboard, số liệu thực nghiệm | Đủ chức năng; có số liệu |
| GĐ6. Đóng băng và Chung kết | 01/01 – 08/01 | Dừng tính năng 03/01, sửa lỗi, tập demo | **Thi Chung kết 08/01** |
| GĐ7. Sau cuộc thi | 2027 | NCKH, mở rộng sản phẩm | — |

Đường găng (chậm là kéo theo cả nhóm): **VL02 → VL09 → VL12* → VL18 → VL19** cho Vòng Loại, và **CK05 → CK11 → CK08** cho Chung kết (chỉ khi làm phần khôi phục, Q14).

---

## GĐ0. Chốt nền tảng (05/12 – 06/12)

| Mã | Việc | Phụ trách | Hạn | Tiêu chí xong | Trạng thái |
|---|---|---|---|---|---|
| VL01* | Chạy thử 4 mô hình (gliner_multi-v2.1, gliner_multi_pii-v1, GLiNER2 của AITeamUIT, NER của NlpHUST) trên tài liệu mẫu; thử cách đặt tên nhãn và ngưỡng 0,40–0,55 | TV1 | 06/12 | Bảng so sánh Recall/độ trễ, chọn được mô hình và ngưỡng cho từng nhãn | Đang làm: đã chọn gliner_multi-v2.1, có đối chứng hai mô hình GLiNER ở VL19; GLiNER2 không nạp được, NlpHUST/underthesea chưa đo đầy đủ; Q13 còn mở |
| VL02 | Chốt ERD (7 bảng, Mục 3.5), `docs/openapi.yaml`, `engine/viguard_engine/entities.py` | Trưởng nhóm duyệt (07/12) | 06/12 | Trưởng nhóm duyệt (đổi 07/12 theo phân công mới; TV1, TV2 góp ý nếu muốn) | **Xong (07/12)**: 7 bảng + migration 0001, 0002; openapi khớp API đang chạy. Giữ nguyên hai bảng khôi phục (`anonymization_sessions`, `encrypted_mappings`): Vòng Loại không ghi dữ liệu vào (H2), mở lại khi phát triển khôi phục (CK08) |
| VL03 | Soạn 10 tài liệu mẫu (khoảng 150 thực thể) và tệp `.labels.json` | TV3 (TV1 gán nhãn chéo) | 10/12 | 10 cặp `.txt` + `.labels.json` trong `eval/data/` | **Xong (07/12)**, trưởng nhóm (Claude soạn): 12 tài liệu, 3.392 từ, 204 thực thể, 11 loại; bản .txt, .docx, đáp án (`eval/`). Gán nhãn chéo ở CK10 |
| VL04* | Chốt đề tài với giảng viên; ký phiếu duyệt nội bộ; lập lịch thi cuối kỳ của từng người | Trưởng nhóm | 06/12 | GV duyệt; lịch bận của 3 người có trong nhóm chat | **Xong** — trưởng nhóm xác nhận đã hoàn tất trong trao đổi ngày 09/12 |

**Điều kiện sang GĐ1:** hợp đồng API và `entities.py` đã gộp vào `dev`; đã chọn mô hình.

## GĐ1. Lõi xử lý (07/12 – 08/12)

| Mã | Việc | Phụ trách | Hạn | Tiêu chí xong | Trạng thái |
|---|---|---|---|---|---|
| VL05 | Lược đồ PostgreSQL theo ERD, migration, kết nối từ backend | TV2 | 08/12 | Bảng tạo được bằng một lệnh; backend đọc/ghi được | Xong 06/12 (PR #3) |
| VL06 | Khởi tạo `web/` (Vite + React + Tailwind), định tuyến, màn hình đăng nhập | Trưởng nhóm (Claude làm) | 08/12 | `npm run dev` chạy, gọi được `/api/auth/login` | Xong 07/12: Vite 8 + React 19 + Tailwind 4, đăng nhập, vé chỉ trong bộ nhớ, tự đăng xuất khi hết hạn |
| VL07 | Regex CCCD (mã tỉnh, chữ số thứ 4), STK theo từ khóa ngữ cảnh | TV1 | 08/12 | Test cho trường hợp hợp lệ và dãy 12 số giả CCCD | Xong 06/12 (PR #3) |
| VL08* | Nộp đơn đăng ký dự thi | Trưởng nhóm | **08/12, 23:59** | Có email/xác nhận của BTC | **Xong** — trưởng nhóm xác nhận đã hoàn tất trong trao đổi ngày 09/12 |
| VL09 | Chuẩn hóa NFC, mở rộng viết tắt (P., Q., TP.), GLiNER, cắt đoạn gối đầu, giải quyết xung đột | TV1 | 10/12 | `detect()` trả họ tên, tổ chức, địa chỉ, nhãn tùy biến; có test | Xong 06/12 (PR #3) |
| VL10 | Chạy suy luận trong threadpool, nạp mô hình một lần khi khởi động | TV2 | 08/12 | Hai yêu cầu đồng thời không chặn server | Xong 06/12 (PR #3) |

**Điều kiện sang GĐ2:** `/api/scan`, `/api/anonymize` chạy với engine có regex đầy đủ (`/api/restore` không dùng ở Vòng Loại, Q14); GLiNER đã tích hợp hoặc sắp xong.

### Quyết định cần chốt cho GĐ1 (hạn tối 06/12, cùng VL02)

Điền kết quả vào cột **Quyết định**. Mục đã có code theo đề xuất thì ghi "Đã làm, cần xác nhận"; nếu nhóm chọn khác thì sửa lại code.
Q4–Q10 và các thuật toán mã hóa M1–M7 được chốt ngày 05/12/2026 theo [phuong-an-quyet-dinh.md](phuong-an-quyet-dinh.md) (Phần D).

| # | Vấn đề | Đề xuất | Việc liên quan | Quyết định |
|---|---|---|---|---|
| Q1 | Văn bản dấu tổ hợp (NFD) làm lệch vị trí, lộ một phần dữ liệu ra ngoài | Backend chuẩn hóa NFC ngay khi nhận; `/api/scan` trả thêm `text` đã chuẩn hóa để giao diện tô sáng đúng; `anonymize` từ chối thực thể lệch hoặc chồng lấn (HTTP 422) | VL02, VL06, VL11 | Đã làm; giữ nguyên (07/12). Lần đo 1: văn bản NFD cho kết quả giống hệt văn bản gốc |
| Q2 | Mọi dãy 12 số đều bị nhận là CCCD | Kiểm tra mã tỉnh (63 mã), chữ số thế kỷ 0–3, năm sinh không ở tương lai. **Cần đối chiếu danh sách mã tỉnh với phụ lục Thông tư 07/2016/TT-BCA** | VL07 | **Xong (07/12)**: trưởng nhóm đối chiếu đủ 63 mã tỉnh, khớp phụ lục (`docs/doi-chieu-ma-tinh-cccd.md`) |
| Q3 | Hai loại regex trùng một đoạn (9% số di động cũng đúng chữ số kiểm tra MST) | Loại có từ khóa ngữ cảnh trong 40 ký tự phía trước thắng; nếu không có thì EMAIL > CCCD > SO_THE > SDT > MST | VL07 | **Trưởng nhóm xác nhận (07/12)** |
| Q4 | CCCD viết cách (`079 203 001 234`), CMND cũ 9 số, số điện thoại bàn (02x) có trong phạm vi không? | Nhận CCCD viết cách theo nhóm 3 số; CMND 9 số chỉ nhận khi có từ khóa "CMND"; số bàn để sau Vòng Loại | VL07 | Chốt **b** (05/12): CCCD viết cách nhóm 3 hoặc 4 số; CMND 9 số chỉ khi có từ khóa; thêm thuật toán bổ sung. Số bàn để sau |
| Q5 | `/api/auth/login` chưa có đặc tả, VL06 cần ngay | Gửi JSON `{username, password}`, nhận `{access_token, expires_in, user: {id, username, role, dept_id}}`; web giữ token trong bộ nhớ; refresh token để sang CK01 | VL02, VL06, VL15 | Chốt 06/12 theo đề xuất: mật khẩu qua TLS + Argon2id (Passkey tùy chọn ở CK); chỉ nghe 127.0.0.1 tới khi có TLS (CK17); biểu mẫu OAuth2; token giữ trong bộ nhớ; 9 biện pháp bắt buộc ở mục Q5 của phuong-an-quyet-dinh.md |
| Q6 | API dùng `policy_id` hay `dept_id`? | Giao diện không gửi; backend lấy chính sách đang bật theo `dept_id` trong JWT. Giữ `policy_id` tùy chọn cho quản trị viên quét thử | VL02, VL13 | Chốt **c**: theo `dept_id` trong JWT; PolicyAdmin được gửi `policy_id` để quét thử |
| Q7 | Mã loại của nhãn tùy biến: mã có chữ số (`[MA_DU_AN_2026_1]`) không được khôi phục và cũng không bị báo | Sinh mã từ `label_vi`: bỏ dấu, viết hoa, thay khoảng trắng bằng `_`, bỏ chữ số; hoặc sửa mẫu nhận diện mã ở `anonymize.py` cho phép chữ số | VL02, VL13 | Chốt **b**: cho phép chữ số, mẫu khôi phục `[A-Z][A-Z0-9_]*_\d+`; kiểm tra trùng mã khi tạo nhãn |
| Q8 | Vòng Loại lưu bảng ánh xạ ở đâu? | Giữ trong RAM như bản khung, uvicorn 1 worker; **không** ghi dạng rõ vào PostgreSQL. Bảng `Encrypted_Mappings` làm ở CK05 | VL05, VL10 | Chốt **a**: RAM, 1 worker; chuyển sang PostgreSQL mã hóa ở CK05. **Theo Q14, Vòng Loại không có bảng ánh xạ**; Q8 chỉ áp dụng lại khi bật khôi phục ở CK08 |
| Q9 | Công cụ CSDL, kiểu ID, bảng phản hồi bắt dư/bỏ sót | SQLAlchemy + Alembic; UUID; thêm bảng phản hồi ở CK13 | VL05 | Chốt **a**: SQLAlchemy 2 + Alembic, UUID v4 (`gen_random_uuid()`), bảng phản hồi ở CK13 |
| Q10 | Mô hình: chọn mô hình nào, để tệp ở đâu, chạy ngoại tuyến thế nào | Theo kết quả VL01; tệp ngoài repo, ghi SHA-256 trong cấu hình, bật `HF_HUB_OFFLINE=1`, nạp một lần khi khởi động. Tránh mô hình có giấy phép chưa rõ (NlpHUST) | VL01, VL09, VL10 | Chốt **a**: `gliner_multi-v2.1` sau một giao diện chung; NlpHUST xét ở CK07 |
| Q11 | Phiên bản thư viện không ghim: FastAPI 0.165 lỗi khi xử lý request, Docker build sẽ dính | Ghim `fastapi==0.115.14`; Dockerfile cài theo `requirements.txt` | VL10, VL18 | **Trưởng nhóm xác nhận (07/12)**; quét lỗ hổng thư viện trước khi nộp hồ sơ |
| Q12 | Thông tin đăng ký và công khai repo | Gom họ tên, MSSV, lớp, khoa, trường, email, SĐT của 3 người và thông tin GVHD trước 07/12. Hồ sơ cần liên kết mã nguồn; repo đang công khai, nhóm quyết định giữ hay chuyển riêng tư | VL08 | |
| Q14 | Hướng sản phẩm: có khôi phục giá trị gốc không? | Xem [phuong-an-huong-a.md](phuong-an-huong-a.md) | VL12, VL17, CK05, CK08, CK11 | Chốt **A** (07/12): che một chiều, xuất bản che, không khôi phục; tiện ích Chrome và khôi phục để Chung kết. H1 a, H2 a, H3 a (07/12). Làm xong che và xuất tài liệu rồi mới tới giai đoạn LLM |
| Q15 | Web tập trung hay ứng dụng trên máy? | c: lai, máy trạm xử lý tài liệu, máy chủ quản trị chỉ giữ chính sách và nhật ký số lượng; xem [phuong-an-nen-tang.md](phuong-an-nen-tang.md) | VL06, VL18, CK17 | Chốt **c, g1** (07/12): Vòng Loại chạy cùng một máy, giao diện trong trình duyệt; tách máy chủ quản trị và tệp cài đặt ở Beta |
| Q16 | Nhận số hộ chiếu, mã BHXH, số thẻ BHYT | Xem [phuong-an-ho-chieu-bhxh.md](phuong-an-ho-chieu-bhxh.md) | VL07, VL11, VL14, VL19 | Chốt **b** (09/12), đã triển khai trên `fix/docx-hop-chu-trung`: nhận theo nhãn và cột bảng chữ (cả STK/CMND), 27 test mới; image đã build/chạy 10/12, còn chờ gộp. Bảng Word nhiều cột chưa hỗ trợ đầy đủ; giới hạn tính độc lập của tập giữ riêng ở `eval/giu_rieng/README.md` |
| Q17 | Kết hợp OpenMed và GLiNER thế nào: giữ OpenMed chỉ gợi ý, gộp rồi lọc để tự che hết, hay gom rồi để luật chọn và định tuyến? | Xem [phuong-an-lai-openmed-gliner.md](phuong-an-lai-openmed-gliner.md) | CK07, CK07a–CK07g, CK16, CK19 | Chốt **kiến trúc lai** (11/12): ba nguồn → Fusion (chỉ gom, ghi nguồn) → bộ luật chấm, chọn, quét bổ sung → định tuyến tự che/gắn cờ/cần duyệt; phần tự che cũ giữ nguyên. **Triển khai hoàn toàn: CK07a–CK07f xong 11/12** (mặc định bật, sàn 0,30). Còn chờ: Base-184M hay Small-44M, tập kiểm thử sạch (CK07g), bỏ cấu hình F/I |

## GĐ2. MVP (09/12 – 10/12)

| Mã | Việc | Phụ trách | Hạn | Tiêu chí xong | Trạng thái |
|---|---|---|---|---|---|
| VL11 | Màn hình quét: dán văn bản/tải .docx, tô sáng theo loại, bỏ chọn thực thể bắt dư | Trưởng nhóm (Claude làm) | 10/12 | Ảnh chụp màn hình với tài liệu mẫu | Xong 07/12: dán văn bản hoặc tải .docx, tô sáng, bỏ chọn, bôi đen để tự che chỗ bị sót; ảnh trong `ViGuard-tai-nguyen/anh-demo/` |
| VL12* | Tích hợp đầu cuối engine ↔ backend ↔ web: quét → che → xuất (sao chép, tải tệp) (Q14) | Trưởng nhóm (Claude làm) | 10/12 | Chạy hết luồng trên 3 tài liệu mẫu, không lỗi | Xong 07/12: backend và web, sao chép/tải .txt/.docx; demo đầu cuối trên Edge với GLiNER thật đã qua, gộp qua PR #9/#11 |
| VL13 | Chính sách: thêm/sửa nhãn bí mật, quét lại áp dụng ngay | TV2 (Claude làm, TV2 duyệt; C8 = a) | 10/12 | Thêm nhãn "Mã dự án mật" rồi quét lại thì nhãn mới được bắt | Xong backend và web 07/12 theo D1 a (RE2), D2 g (từ khóa, không dấu), D3 c (bản nháp → quét thử → áp dụng); demo thêm nhãn rồi quét đã qua, đã gộp. Còn nhu cầu TV2 duyệt độc lập |
| VL14 | Xử lý .docx: đoạn văn, bảng, đầu/chân trang, gộp run bị tách | Trưởng nhóm (Claude làm) | 10/12 | Tệp xuất ra giữ bố cục; thực thể vắt qua nhiều run vẫn được thay | Xong 07/12 (`engine/viguard_engine/docx_mask.py`): thêm hộp chữ, chú thích, bình luận, thay đổi được theo dõi, liên kết, chữ thay thế, siêu dữ liệu; từ chối macro, đối tượng nhúng, biểu đồ; Word mở lại được |
| VL15 | Đăng nhập JWT, nhật ký thao tác cơ bản | TV2 (Claude làm, TV2 duyệt; C8 = a) | 10/12 | Không có token thì bị từ chối; mỗi lần quét ghi một dòng nhật ký | Xong 06/12, chờ TV2 duyệt (thêm chuỗi HMAC của M3 sớm hơn CK09) |
| VL16 | Màn hình quản trị chính sách: thêm, sửa, bật/tắt nhãn | Trưởng nhóm (Claude làm) | 10/12 | Ảnh chụp màn hình | Xong 07/12: bản nháp, thêm/sửa/xóa/bật tắt nhãn, cảnh báo tự kiểm, quét thử, áp dụng |
| VL17 | Màn hình so sánh: văn bản gốc (tô sáng) và bản đã che, nút sao chép/tải về (Q14) | Trưởng nhóm (Claude làm) | 10/12 | Ảnh chụp màn hình với một hợp đồng mẫu | Xong 07/12: so sánh bản gốc và bản che, sao chép, tải .txt, tải .docx đã che |
| VL18 | Docker Compose đủ db + api + web, chạy ngoại tuyến, mô hình gắn chỉ đọc (không đóng gói vào image) | Trưởng nhóm (Claude/Codex hỗ trợ) | 10/12 | Tắt Wi-Fi, bản đã chuẩn bị chạy hết luồng | Đang làm: image hiện hành đã build/chạy 10/12 với Word/Q16, PDF/ảnh, Excel E1 và OCR; smoke Linux qua. Còn tổng duyệt cả cụm khi tắt Wi-Fi ở VL21; không cần build khi mở demo |

**Điều kiện sang GĐ3:** MVP chạy ngoại tuyến trên máy demo. Nếu trễ, cắt theo Bảng 6.3: chỉ giữ văn bản + .docx, bỏ mã hóa và phân quyền đầy đủ.

## GĐ3. Hồ sơ Vòng Loại (11/12 – 12/12)

| Mã | Việc | Phụ trách | Hạn | Tiêu chí xong | Trạng thái |
|---|---|---|---|---|---|
| VL19 | `eval/metrics.py`: Precision, Recall, F2 theo từng loại; độ trễ, RAM trên 10 tài liệu | TV1 | 11/12 | Bảng kết quả trong `eval/results/`, ghi cấu hình máy | **Xong lần đo 1 (07/12)**: ViGuard F2 0,889, che kín 90,2%; so sánh 6 cấu hình, dò ngưỡng, độ bền, độ trễ (`docs/ket-qua-danh-gia.md`). Cải tiến sau này đo trên tập giữ riêng |
| VL20* | Báo cáo ngắn, slide, video demo dự phòng | Trưởng nhóm (AI hỗ trợ; cả nhóm duyệt) | 11/12 | Đủ hồ sơ theo thể lệ | Đang chuẩn bị: có báo cáo đề xuất v2, tờ giới thiệu, đề cương và tổng quan nghiên cứu; chưa hoàn tất báo cáo ngắn, slide, video dự phòng |
| VL21* | Tổng duyệt demo trên máy thi, không Internet | Cả nhóm | 11/12 | Chạy trọn kịch bản trong thời gian quy định | Chưa làm |

**12/12: Thi Vòng Loại.**

## GĐ4. Bản Beta (13/12 – 23/12)

| Mã | Việc | Phụ trách | Tiêu chí xong | Trạng thái |
|---|---|---|---|---|
| CK01 | Phân quyền 3 vai trò: Staff, PolicyAdmin, SysAdmin | TV2 | Test cho từng vai trò; SysAdmin không xem được dữ liệu gốc | Chưa làm |
| CK02 | XLSX E1: quét/cảnh báo theo sheet/ô, không sửa/xuất workbook | Trưởng nhóm (Codex hỗ trợ) | Quét cả ô số/ẩn, cảnh báo công thức; không xuất nhầm bản che | Đang làm trên nhánh công việc theo chốt 10/12; E2 xuất bản tĩnh mới để sau |
| CK03 | Soạn thêm 10 tài liệu tay (đủ 20: hợp đồng, danh sách KH, báo giá, email, bảng lương) | TV3 | Có `.labels.json`, gồm ca khó (không dấu, viết tắt, số giống CCCD) | Chưa làm |
| CK04 | Sinh 20 tài liệu tổng hợp bằng Faker vi_VN + LLM | TV3 (TV1 hỗ trợ script) | Vị trí thực thể ghi tự động khi chèn | Chưa làm |
| CK05 | Mã hóa bảng ánh xạ AES-256-GCM (khóa phiên bọc bởi KEK), tự hủy sau 24 giờ. Chỉ cần khi làm CK08 hoặc CK11 (Q14) | TV2 | Bản sao CSDL không đọc được giá trị gốc; phiên hết hạn thì bị xóa | Chưa làm |
| CK06 | PDF/ảnh R1 bằng PyMuPDF và PaddleOCR cục bộ | Trưởng nhóm (Codex hỗ trợ) | Thay pixel trước dựng PDF mới; kiểm tra vùng che, duyệt trang và dữ liệu ẩn | Đang làm theo chốt 10/12; OCR Latin còn giới hạn dấu tiếng Việt, cần duyệt tay; chưa gộp/nghiệm thu toàn cụm |
| CK07 | Kết hợp mô hình NER tiếng Việt + GLiNER, từ điển họ, danh mục hành chính (cũ và mới 2025), mẫu ngữ cảnh | TV1 → trưởng nhóm (Claude hỗ trợ) | Recall nhóm phi cấu trúc tăng so với VL19 | Phần kết hợp mô hình làm theo **Q17** (OpenMed thay NER tiếng Việt), tách thành CK07a–CK07g bên dưới. Từ điển họ, danh mục hành chính chưa làm |
| CK07a* | Đo nền khoảng bổ trợ trên VL03 có dấu và không dấu: GLiNER ngưỡng 0,30 + OpenMed; bảng chỉ OpenMed đúng / chỉ GLiNER đúng / cả hai / không ai (hạn 13/12) | Trưởng nhóm (Claude hỗ trợ) | Có bảng bổ trợ, dùng để chọn ngưỡng ứng viên và ưu tiên nguồn. Nếu "chỉ OpenMed đúng" và "đồng thuận dưới ngưỡng" đều nhỏ thì phần thêm đi vào "cần duyệt" thay vì tự che | Xong 11/12 |
| CK07b* | Nguồn và ứng viên: thêm nguồn GLiNER/OpenMed vào thực thể; GLiNER trả ứng viên dưới ngưỡng; OpenMed trả mọi dự đoán (hạn 15/12) | Trưởng nhóm (Claude hỗ trợ) | Mặc định không đổi kết quả: test hồi quy giống hệt engine cũ | Xong 11/12 |
| CK07c* | Fusion: gom cụm chồng nhau, bỏ trùng y hệt, cờ đồng thuận, không loại phương án (hạn 17/12) | Trưởng nhóm (Claude hỗ trợ) | Test bốn trường hợp trên câu giả | Xong 11/12 |
| CK07d* | Bộ luật chọn trong cụm (6 tiêu chí) + định tuyến, sau cờ cấu hình trong lúc phát triển (hạn 19/12) | Trưởng nhóm (Claude hỗ trợ) | Test thứ tự tiêu chí; phần tự che chứa phần tự che cũ (theo ký tự) | Xong 11/12 |
| CK07e* | Backend + web: trả nguồn và cờ; khung "Lớp 2" đổi thành "Cần bạn xem lại" theo định tuyến; sửa `openapi.yaml` (hạn 22/12) | Trưởng nhóm (Claude hỗ trợ), TV2 duyệt | Test backend/web qua; TV2 duyệt hợp đồng API | Xong 11/12; TV2 duyệt hợp đồng API còn chờ |
| CK09 | Nhật ký kiểm toán dạng chuỗi băm | TV2 | Sửa/xóa một dòng ở giữa thì hàm kiểm tra báo đứt chuỗi | Đã làm sớm phần HMAC-SHA256 ở VL15; còn nghiệm thu phạm vi Chung kết |
| CK11 | LLM Gateway `/v1/chat/completions` tương thích OpenAI, áp chính sách theo khóa API. Cần khôi phục, xếp cùng nhóm CK08 (Q14) | TV2 | Client OpenAI chỉ đổi `base_url` là chạy qua bộ lọc | Chưa làm |
| CK13 | Chính sách theo phòng ban, danh sách loại trừ, lưu phản hồi bắt dư/bỏ sót | TV2 (API) + TV3 (giao diện) | Hai phòng ban cho kết quả quét khác nhau | Đã có chính sách cơ bản theo dept_id ở VL13; danh sách loại trừ và lưu phản hồi chưa làm |
| CK15* | Xuất GLiNER sang ONNX INT8 | TV1 | Độ trễ giảm, Recall không giảm quá mức đã thống nhất | Chưa làm |

**Mốc: Bản Beta.** Xem lưu ý về ngày ở cuối tài liệu.

## GĐ5. Hoàn thiện chức năng và thực nghiệm (24/12 – 31/12)

| Mã | Việc | Phụ trách | Tiêu chí xong | Trạng thái |
|---|---|---|---|---|
| CK07f* | Đo kiến trúc lai trên tập phát triển; chốt ngưỡng ứng viên, thứ tự tiêu chí; khóa cấu hình, ghi hash; bật kiến trúc lai làm mặc định, gỡ lớp 2 cũ và `docker-compose.lop2.yml` (hạn 27/12) | Trưởng nhóm (Claude hỗ trợ) | Báo cáo thăm dò gồm F2, mức lộ, số chỗ cần duyệt, thời gian, RAM; tệp cấu hình khóa; toàn bộ test qua với mặc định mới | Xong 11/12 (thăm dò trên bộ giả VL03; khóa ở `eval/cau_hinh_lai.khoa.json`) |
| CK07g* | Đo một lần trên tập kiểm thử sạch, đưa số vào báo cáo Chung kết (hạn 31/12) | Trưởng nhóm | Kết quả kèm khoảng tin cậy, không sửa sau khi xem | Chưa làm; chờ chốt tập kiểm thử sạch |
| CK08 | Tiện ích Chrome (Manifest V3): bắt sự kiện dán trên ChatGPT/Gemini, ẩn danh tại chỗ, khôi phục câu trả lời. Hướng phát triển nêu ở hồ sơ Vòng Loại; kéo theo bật lại khôi phục (H2) (Q14) | TV3 | Video quay lại luồng dán → ẩn danh → khôi phục | Chưa làm |
| CK10 | Gán nhãn chéo 40 tài liệu (khoảng 600 thực thể), đối chiếu chỗ bất đồng | TV1 + TV3 | Bộ nhãn cuối cùng đã chốt | Chưa làm |
| CK12 | Kiểu dữ liệu giả hợp lý (cùng giới tính, CCCD có mã tỉnh hợp lệ); khôi phục bền vững với biến thể mã (phần này đi theo CK08) | TV1 | Dữ liệu giả đúng định dạng; nếu làm CK08: tỷ lệ khôi phục đúng ≥ 98% trên bộ thử | Chưa làm |
| CK14 | Dashboard kiểm toán theo phòng ban (chỉ thống kê, không có giá trị gốc) | TV3 | Ảnh chụp màn hình với quyền PolicyAdmin | Chưa làm |
| CK16 | Chạy 3 phương án đối chứng B1 (Regex), B2 (Presidio mặc định), B3 (GLiNER thuần) | TV1 | Bảng so sánh 4 phương án, cùng dữ liệu, cùng máy | Chưa làm |
| CK17 | Caddy HTTPS nội bộ, Ollama làm LLM cục bộ dự phòng | TV2 | Demo Gateway và 3 cột chạy được khi mất mạng | Chưa làm |
| CK18 | Màn hình so sánh hoàn chỉnh: chọn kiểu mã/dữ liệu giả; cảnh báo mã chưa khôi phục nếu làm CK08 | TV3 | Ảnh chụp màn hình | Chưa làm |
| CK19* | Đo hiệu năng: GLiNER gốc so với ONNX INT8, độ trễ theo độ dài, RAM | TV1 | Bảng số liệu có cấu hình máy | Chưa làm |
| CK20 | Thực nghiệm chất lượng tác vụ AI: gốc, che "***", che bằng mã theo loại (H1); 2 người chấm mù | TV3 (TV1 chuẩn bị dữ liệu) | Bảng điểm trung bình 3 điều kiện (+ tỷ lệ khôi phục nếu làm CK08) | Chưa làm |
| (tùy chọn) | Tinh chỉnh GLiNER trên dữ liệu tiếng Việt | TV1 | Chỉ làm khi mọi việc ở trên đã xong | — |

**Điều kiện sang GĐ6:** mọi chức năng trong cột "Vòng Chung kết" của Bảng 4.1 đã có; có đủ số liệu cho Chương 4.

## GĐ6. Đóng băng và Chung kết (01/01 – 08/01)

**Từ 03/01 không thêm tính năng.** Ý tưởng mới ghi vào mục "Định hướng" thay vì làm.

| Mã | Việc | Phụ trách | Hạn | Tiêu chí xong | Trạng thái |
|---|---|---|---|---|---|
| CK21* | Sửa lỗi, kiểm thử hồi quy toàn hệ thống trên máy demo không Internet | Cả nhóm | 05/01 | Không còn lỗi chặn demo | Chưa làm |
| CK22* | Báo cáo hoàn chỉnh, slide, video demo dự phòng | TV3 (cả nhóm viết phần mình) | 06/01 | Hồ sơ nộp theo thể lệ | Chưa làm |
| CK23* | Tập demo theo kịch bản Mục 4.2 (7–10 phút) và vấn đáp; soạn câu trả lời từ các hạn chế ở Chương 5 | Cả nhóm | 07/01 | Ít nhất 3 lần chạy thử đủ giờ | Chưa làm |

**08/01: Thi Chung kết.**

## GĐ7. Sau cuộc thi (2027)

- **NCKH 2027:** bộ dữ liệu chuẩn tiếng Việt, tinh chỉnh GLiNER, so sánh trước/sau tinh chỉnh.
- **Sản phẩm:** Folder Watcher, add-in Outlook/Teams, cảnh báo định danh gián tiếp, lưu giá trị băm nhật ký ra nơi độc lập.
- **Thương mại hóa:** quản lý khóa bằng HSM/KMS, xử lý giấy phép AGPL của PyMuPDF, đăng ký sở hữu trí tuệ.

---

## Lưu ý cần nhóm chốt

1. **Ngày Bản Beta lệch nhau:** báo cáo (Bảng 6.1) để Beta xong ở 23/12, còn [README.md](../README.md) ghi 27/12. Gợi ý: 23/12 là hạn code các việc GĐ4, 27/12 là ngày gắn tag Beta sau khi đã sửa lỗi tích hợp.
2. **VL09 kéo dài sang GĐ2** (hạn 10/12) vì GLiNER là phần khó nhất. Trong lúc chờ, backend và web dùng engine bản khung (chỉ regex) để không bị chặn.
3. Mỗi việc cần có **người thứ hai nắm được** (Bảng 6.3): TV2 đọc code VL09, TV1 đọc code VL18, TV3 xem lại CK11.
