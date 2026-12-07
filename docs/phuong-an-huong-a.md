# Hướng sản phẩm A: che một chiều ở Vòng Loại (Q14, chốt 07/12/2026)

## Quyết định đã chốt

Trưởng nhóm chốt ngày 07/12/2026: **ViGuard ở Vòng Loại theo hướng A**.

- Người dùng đưa tài liệu gốc vào ViGuard, nhận **bản đã che**, rồi tự mang bản đó đi (gửi đối tác, phòng ban khác, dán vào công cụ AI).
- **Không khôi phục.** Bản gốc đã nằm sẵn trên máy người dùng trước khi bản che được xuất ra, nên không ai cần dựng lại bản gốc từ bản che.
- Vì không khôi phục, ViGuard **không cần giữ giá trị gốc** sau khi trả bản che. Không còn bảng ánh xạ phải bảo vệ.
- **Tiện ích Chrome** (CK08: che khi dán vào trang AI, khôi phục câu trả lời) là **hướng phát triển**: trình bày ở hồ sơ Vòng Loại để thu hẹp phạm vi, làm ở Chung kết. Khi làm CK08 mới cần bật lại khôi phục.

**H1 a, H2 a, H3 a: chốt 07/12/2026** theo đề xuất. **Thứ tự làm:** hoàn thành phần che và xuất tài liệu trước (văn bản, .docx, chính sách, giao diện, Docker ngoại tuyến), rồi mới tới giai đoạn LLM (tiện ích Chrome, Gateway, khôi phục, mã hóa bảng ánh xạ). Công nghệ theo từng giai đoạn: [cong-nghe-theo-giai-doan.md](cong-nghe-theo-giai-doan.md).

**H2 đã làm (07/12/2026):** `VIGUARD_ENABLE_RESTORE` mặc định tắt; khi tắt, `/api/restore` không được đăng ký và `/api/anonymize` không lưu giá trị gốc. Xem nhật ký thay đổi.

## So sánh hai hướng

| | Hướng A (đã chọn cho Vòng Loại) | Hướng B (để CK08) |
|---|---|---|
| Luồng | Tài liệu gốc → ViGuard che → người dùng mang bản che đi | Người dùng gõ → ViGuard che → AI trả lời → ViGuard thay giá trị thật vào câu trả lời |
| Đầu ra | Bản đã che (văn bản, tệp .docx) | Câu trả lời của AI đã khôi phục |
| Giữ giá trị gốc | Chỉ trong lúc xử lý một yêu cầu | Trong bảng ánh xạ suốt phiên (hiện là RAM, 24 giờ) |
| Rủi ro lộ từ ViGuard | Không còn gì để lộ sau khi trả kết quả | Lộ bảng ánh xạ là lộ giá trị gốc |
| Cần Q8, M1, M2, CK05 | Không | Có |

## Ảnh hưởng tới các việc và quyết định đã có

| Mục | Trước | Theo hướng A |
|---|---|---|
| GĐ1, VL12 | Quét → ẩn danh → khôi phục | Quét → che → xuất (sao chép văn bản, tải tệp) |
| VL17 | Màn hình 3 cột: gốc, gói tin gửi đi, kết quả khôi phục | Màn hình so sánh: văn bản gốc (tô sáng) và bản đã che, nút sao chép/tải về |
| `/api/restore` | Có, đã chạy | Không dùng ở Vòng Loại; xử lý theo H2 |
| Q8 (bảng ánh xạ trong RAM, 1 worker) | Áp dụng | Vòng Loại không có bảng ánh xạ; Q8 chỉ áp dụng lại khi bật khôi phục ở CK08 |
| M1, M2, CK05 (mã hóa bảng ánh xạ) | Làm ở GĐ4 | Chỉ cần nếu làm CK08 hoặc CK11; giữ phương án đã chốt để dùng khi đó |
| CK08 (tiện ích Chrome) | GĐ5 | Hướng phát triển, làm ở Chung kết, kéo theo bật lại khôi phục |
| CK11 (LLM Gateway) | Ẩn danh, chuyển tiếp, khôi phục | Cũng cần khôi phục; xếp cùng nhóm với CK08 |
| CK12 | Dữ liệu giả hợp lý; khôi phục bền vững với biến thể mã | Phần dữ liệu giả vẫn có ích cho bản che; phần khôi phục đi theo CK08 |
| CK18 | Cảnh báo mã chưa khôi phục | Đi theo CK08 |
| CK20 | Gốc, che "***", ẩn danh hai chiều; tỷ lệ khôi phục | Gốc, che "***", che bằng mã theo loại (H1); bỏ tỷ lệ khôi phục trừ khi làm CK08 |
| D4 của VL13 (chế độ che xóa theo nhãn) | Hai chiều hay che xóa | Mất ý nghĩa ở Vòng Loại vì không có gì để khôi phục; thay bằng H3 |
| Hồ sơ ngoài repo | Báo cáo .docx, trang kiến trúc, trang mô phỏng mô tả khôi phục | Cần sửa trước khi nộp hồ sơ 11/12 (xem cuối tài liệu) |

---

## Các điểm đã chốt (07/12/2026)

| Điểm | Câu hỏi | Quyết định | Công |
|---|---|---|---|
| H1 | Bản che trông như thế nào? | **a**: mã theo loại có đánh số, `[HO_TEN_1]` | 0 |
| H2 | Làm gì với code khôi phục đang có? | **a**: tắt mặc định bằng `VIGUARD_ENABLE_RESTORE` | 0,5 ngày |
| H3 | Thay D4: nhãn có cần chế độ xử lý riêng không? | **a**: không, mọi nhãn che như nhau; để CK08 | 0 |

### H1. Bản che trông như thế nào

Hướng A không khôi phục, nhưng người nhận bản che (đối tác, công cụ AI) vẫn phải **đọc hiểu** được nó.

| | Phương án | Ví dụ | Ưu điểm | Nhược điểm | Công |
|---|---|---|---|---|---|
| **a** | Mã theo loại, có đánh số, đồng nhất trong một tài liệu | "Anh `[HO_TEN_1]` gửi anh `[HO_TEN_2]`... `[HO_TEN_1]` ký" | Người đọc và AI biết đây là tên người, phân biệt được hai người; engine đang làm sẵn (chế độ `reversible`) | Lộ **số lượng** người, loại dữ liệu có trong tài liệu | 0 |
| b | Một nhãn chung | "Anh `[DA_CHE]` gửi anh `[DA_CHE]`" | Lộ ít nhất | Mất nghĩa: không biết ai là ai, AI trả lời kém; engine có sẵn (chế độ `redact`) | 0 |
| c | Mã theo loại, không đánh số | "Anh `[HO_TEN]` gửi anh `[HO_TEN]`" | Biết loại, không lộ số lượng | Không phân biệt được hai người | 0,25 |
| d | Dữ liệu giả hợp lý | "Anh Trần Văn An gửi anh Lê Minh Đức" | Đọc tự nhiên nhất | Là việc CK12; người nhận có thể tưởng là dữ liệu thật | CK12 |

Mã đánh số chỉ đồng nhất **trong một lần che**: cùng một người ở hai tài liệu khác nhau có thể nhận hai mã khác nhau, nên bên nhận không liên kết được các tài liệu (giống lý do chọn M7 = a).

**Đề xuất: a.** Dễ đọc nhất trong các phương án có sẵn, không tốn công. Có thể cho người dùng chọn b khi tài liệu cần lộ ít nhất (ở CK18).

### H2. Làm gì với code khôi phục đang có

Hiện tại: chế độ mặc định của `/api/anonymize` là `reversible`. **Mỗi lần che, backend giữ giá trị gốc trong RAM 24 giờ** để phục vụ `/api/restore`. Theo hướng A, việc giữ này không phục vụ ai mà vẫn là chỗ có thể lộ dữ liệu (lỗi trong backend, bản dump bộ nhớ, máy chủ bị chiếm).

Dù chọn phương án nào: ở Vòng Loại, `/api/anonymize` **không lưu** giá trị gốc sau khi trả kết quả, không trả `session_id`. Bảng ánh xạ chỉ tồn tại trong lúc xử lý một yêu cầu.

| | Phương án | Ưu điểm | Nhược điểm | Công |
|---|---|---|---|---|
| **a** | Tắt bằng biến cấu hình, mặc định tắt (`VIGUARD_ENABLE_RESTORE=false`). Khi tắt: không đăng ký route `/api/restore`, `/api/anonymize` không lưu phiên. Bật lại ở CK08 | Code đã viết và đã test vẫn dùng lại được ở CK08; có test chứng minh khi tắt thì route không tồn tại và không có phiên nào được lưu | Code khôi phục vẫn nằm trong repo; cấu hình sai thì bật lại được | 0,5 |
| b | Xóa khỏi backend (`/api/restore`, `_SESSIONS`, `session_id`); giữ hàm `restore()` và test trong engine | Không còn bề mặt tấn công nào liên quan tới khôi phục; code backend gọn | CK08 phải viết lại endpoint và phần lưu phiên (khi đó làm luôn bản mã hóa của CK05) | 0,5 |
| c | Giữ nguyên, chỉ đổi chế độ mặc định sang không lưu phiên | Ít sửa nhất | Ai gửi `mode=reversible` vẫn khiến giá trị gốc nằm trong RAM 24 giờ; trái hướng A | 0,25 |

**Đề xuất: a.** Giữ được công đã bỏ ra cho CK08 mà mặc định vẫn an toàn. Nếu muốn chặt hơn (không để code khôi phục chạy được ở bản nộp Vòng Loại dù cấu hình thế nào) thì chọn **b**.

### H3. Thay D4: nhãn có cần chế độ xử lý riêng không

D4 hỏi "nhãn che xóa (không khôi phục) xử lý thế nào". Theo hướng A thì **mọi nhãn đều không khôi phục**, nên khác biệt "hai chiều hay che xóa" không còn. Câu hỏi còn lại: có loại dữ liệu nào cần xử lý **mạnh hơn** việc che không?

| | Phương án | Ví dụ | Ưu điểm | Nhược điểm | Công |
|---|---|---|---|---|---|
| **a** | Không: mọi nhãn che như nhau. Trường `action_mode` giữ trong lược đồ cho CK08; API chỉ nhận giá trị mặc định, giá trị khác trả 422 | | Không tốn công; không có tùy chọn nào bị lặng lẽ bỏ qua | Không có nút điều khiển bảo mật riêng khi demo | 0 |
| b | Thêm mức **chặn**: tài liệu chứa nhãn này không được xuất bản che, người dùng nhận thông báo | Nhãn "Hồ sơ tối mật": tài liệu có nhãn này không được mang ra ngoài dù đã che | Mạnh nhất cho tài liệu tối mật; vẫn có ý nghĩa ở hướng A; demo thuyết phục | Bắt nhầm thì chặn oan; cần sửa lược đồ và thông báo trên giao diện | 0,5 |
| c | Thêm mức **che không lộ loại**: nhãn này luôn thành `[DA_CHE]` thay vì `[MA_DU_AN_MAT_1]` | Phòng không muốn người nhận biết tài liệu có nhắc tới "mã dự án mật" | Tên loại cũng không lộ | Ít khi cần nếu đặt tên nhãn chung chung (đã hướng dẫn ở `openapi.yaml`) | 0,25 |
| d | b + c | | Đủ dải | Nhiều việc nhất | 0,75 |

Lưu ý cho b: chặn chỉ có tác dụng khi nhãn **bắt được** giá trị. Với tài liệu tối mật nên dùng nhãn có từ khóa (D2) hoặc regex (D1), không chỉ dựa vào mô hình.

**Đề xuất: a** cho Vòng Loại. Nếu còn ngày công sau D1, D2 và H2 thì làm **b**, vì đây là nút bảo mật duy nhất còn ý nghĩa ở hướng A.

---

## Tổng công

| Theo đề xuất | Công |
|---|---|
| D1 a + D2 g + D3 a | 1,75 ngày |
| H1 a + H2 a + H3 a | 0,5 ngày |
| **Tổng** | **2,25 ngày** (bằng tổng cũ khi D4 = a: phần D4 cũ chuyển thành H2) |

## Việc ngoài repo cần sửa trước khi nộp hồ sơ (11/12)

Các tài liệu này đang mô tả luồng có khôi phục. Chưa sửa, chờ trưởng nhóm giao:

- Báo cáo đề xuất `BaoCao_DeXuat_DeTai_DT17_HUIT_SSIIC_2026.docx` (TV1): phần mô tả giải pháp, kiến trúc, chức năng; chuyển khôi phục và tiện ích Chrome sang "hướng phát triển".
- Trang kiến trúc (`ViGuard-kien-truc`) và trang mô phỏng (`ViGuard-mo-phong`).
- Slide và video demo (VL20).

**Đã chốt:** H1 a, H2 a, H3 a (07/12/2026). D1–D3 của VL13 vẫn chờ chốt ở [phuong-an-vl13.md](phuong-an-vl13.md).
