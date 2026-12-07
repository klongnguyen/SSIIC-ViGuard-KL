# Phương án VL13: chính sách theo phòng ban (06/12/2026, đã chốt 07/12/2026)

VL13: quản trị viên thêm hoặc sửa nhãn bí mật của phòng ban, nhân viên quét lại thì nhãn mới được áp dụng ngay.
Tiêu chí nghiệm thu: thêm nhãn "Mã dự án mật" rồi quét lại thì nhãn mới được bắt.

Hạn VL13: 10/12. **Đã chốt 07/12/2026: D1 a, D2 g, D3 c; D4 thay bằng H3 (= a). Đã làm xong phần backend, xem mục "Đã làm theo lựa chọn".**

**Biểu mẫu chọn phương án:** https://claude.ai/artifact/LgKE76nV8qLWCHiik1gWKG (trang riêng tư của trưởng nhóm; chọn xong bấm sao chép câu trả lời).
Số ngày công là ước lượng của Claude cho backend và test, chưa tính giao diện.

## Đã làm, không phụ thuộc các điểm dưới (theo Q6, Q7 đã chốt)

- Khi quét, backend tự lấy chính sách đang bật theo `dept_id` trong vé đăng nhập; nhân viên không chọn được chính sách khác (Q6).
- PolicyAdmin được gửi `policy_id` để quét thử, nhưng chỉ chính sách của phòng mình (Q6 = c).
- API xem, thêm, sửa nhãn: chỉ PolicyAdmin của đúng phòng ban đó. Mỗi lần thêm hoặc sửa ghi một dòng nhật ký kiểm toán.
- Mã nhãn sinh từ tên tiếng Việt, giữ chữ số ("Mã dự án 2026" → `MA_DU_AN_2026`); trùng mã thì từ chối (Q7 = b). Không cho đặt trùng mã loại có sẵn (`HO_TEN`, `CCCD`...), để quản trị viên không vô tình làm yếu nhận diện mặc định.
- Nhãn loại "mô hình" chuyển cho GLiNER bằng tên tiếng Anh nếu có, không thì tên tiếng Việt.

API **từ chối** những gì không làm (chế độ che theo nhãn, H3) thay vì nhận rồi lặng lẽ bỏ qua: quản trị viên tưởng đã bật mà hệ thống không làm là lỗ hổng.

## Đã làm theo lựa chọn (07/12/2026)

- **D1 a:** nhãn loại regex chạy bằng `google-re2` (BSD-3), mẫu biên dịch thử ngay khi lưu. Từ chối mẫu sai, lookaround, tham chiếu ngược, mẫu khớp chuỗi rỗng, mẫu dài quá 500 ký tự; thông báo lỗi không nhắc lại mẫu (mẫu có thể chứa một phần bí mật), RE2 không ghi mẫu ra log. Mẫu `(a+)+$` chạy trên 50.000 ký tự vẫn xong ngay.
- **D2 g:** mỗi ví dụ là một từ khóa luôn bắt, không cần mô hình. So khớp nguyên từ, không phân biệt hoa thường, coi dấu cách, gạch nối, chấm là như nhau; bật `match_unaccented` (mặc định) thì khớp cả dạng bỏ dấu. Tối đa 2000 ví dụ mỗi nhãn, mỗi ví dụ 200 ký tự, tự bỏ trùng và khoảng trắng thừa. Tra bằng bảng băm theo cụm từ (thay cho Aho-Corasick, không thêm thư viện): 2000 từ khóa trên văn bản 8.000 từ dưới 2 giây. Khi lưu trả `warnings`: nhãn mô hình chưa có ví dụ, ví dụ ngắn dễ bắt nhầm khi khớp không dấu, ví dụ không khớp mẫu regex, nhãn không tự bắt được ví dụ của mình.
- **D3 c:** mọi chỉnh sửa diễn ra trên bản nháp (`/api/policies/{dept_id}/draft...`). Quản trị viên quét thử bằng `policy_id` của bản nháp, rồi `POST /draft/apply`; nhân viên chỉ thấy thay đổi sau bước này. Bản cũ giữ lại để truy vết. CSDL bảo đảm mỗi phòng tối đa một bản nháp và một bản đang bật, bản nháp không thể đang bật (migration `0002`).
- Khi làm D1 phát hiện **lỗi có sẵn**: regex email của engine chạy theo bình phương độ dài văn bản (50.000 ký tự mất khoảng 9,5 giây, có thể bị lợi dụng làm treo máy chủ). Đã sửa, xem nhật ký thay đổi 07/12.

## Tóm tắt

| Điểm | Câu hỏi | Đã chốt | Công ước lượng |
|---|---|---|---|
| D1 | Chạy regex do quản trị viên nhập bằng gì? | **a**: thư viện RE2 | 0,5 ngày |
| D2 | Trường "ví dụ" của nhãn dùng để làm gì? | **g**: từ khóa luôn bắt, tự sinh biến thể không dấu, nhập hàng loạt, tự kiểm nhãn | 1,25 ngày |
| D3 | Sửa tại chỗ hay có phiên bản? | **c**: bản nháp → quét thử → áp dụng | 1,5 ngày |
| D4 | Nhãn "che xóa" xử lý thế nào? | **Thay bằng H3** (hướng A, Q14) | xem `phuong-an-huong-a.md` |

Tổng D1 a, D2 g, D3 c khoảng 3,25 ngày theo ước lượng; thực tế đã làm xong backend và test ngày 07/12. Giao diện quản trị (VL06) còn phải làm màn hình bản nháp, quét thử, áp dụng.

---

## D1. Chạy regex do quản trị viên nhập bằng gì

Regex của quản trị viên chạy trên **mọi văn bản của cả phòng**. Thư viện `re` của Python dò ngược: một mẫu như `(a+)+$` có thể chạy hàng phút, treo cả backend (ReDoS). Một lần gõ nhầm hay một tài khoản quản trị bị chiếm là đủ.

| | Phương án | Ưu điểm | Nhược điểm | Công |
|---|---|---|---|---|
| **a** | Thư viện `google-re2` (BSD-3): thời gian chạy luôn tuyến tính | Không thể bị treo; có bản dựng sẵn cho Windows và Linux | Thêm thư viện; không có lookaround, tham chiếu ngược (báo lỗi khi lưu) | 0,5 |
| b | Thư viện `regex` (Apache-2.0) có giới hạn thời gian | Đủ cú pháp | Hết giờ phải chọn chặn yêu cầu hay để lọt; vẫn tốn CPU tới khi hết giờ | 0,5 |
| c | `re` chuẩn trong tiến trình con, quá giờ thì kết thúc | Đủ cú pháp, ngắt chắc chắn | Tốn thời gian khởi tạo mỗi lần quét; khó ổn định trên Windows | 1 |
| d | Mẫu dựng sẵn thay regex tự do ("tiền tố + số chữ số"), hệ thống tự dựng biểu thức | Người không biết regex vẫn dùng được; không thể tạo mẫu nguy hiểm | Chỉ bao các dạng có sẵn; cần thêm màn hình | 1 |
| e | Kết hợp a và d | Dễ dùng và linh hoạt, đều chạy trên RE2 | Nhiều việc nhất | 1,5 |
| f | Không có regex ở Vòng Loại | Không rủi ro, không tốn công | Mất tính năng đã hứa trong đề xuất | 0 |

**Đề xuất: a.** Kèm giới hạn: mẫu tối đa 500 ký tự, mỗi phòng tối đa 50 nhãn, biên dịch thử ngay khi lưu. Mẫu dựng sẵn (d) có thể thêm ở Chung kết.

## D2. Trường "ví dụ" (`examples`) của nhãn dùng để làm gì

Nhãn loại mô hình phụ thuộc GLiNER: có thể bỏ sót, và khi chạy không có mô hình thì không bắt được gì. Các ví dụ thường chính là bí mật của phòng.

| | Phương án | Ưu điểm | Nhược điểm | Công |
|---|---|---|---|---|
| a | Từ khóa bắt chính xác (không phân biệt hoa thường, sau chuẩn hóa NFC), nguồn `dictionary` | Chắc chắn bắt tên, mã đã biết; demo không phụ thuộc mô hình | Không bắt cách viết khác | 0,5 |
| b | Từ khóa bắt cả biến thể (bỏ dấu, khoảng trắng, gạch nối) | Bắt được cách viết khác | Dễ bắt nhầm từ thường; khó giải thích khi sai | 1 |
| c | Chỉ để hiển thị | Đơn giản | Không tăng khả năng bắt | 0 |
| d | Tự kiểm nhãn khi lưu: quét thử ví dụ, cảnh báo nếu nhãn không bắt được | Biết ngay nhãn có hoạt động | Tự nó không bắt thêm gì | 0,5 |
| **e** | Kết hợp a và d | Chắc chắn bắt và biết ngay nhãn có chạy | Chỉ PolicyAdmin của phòng được xem ví dụ | 0,75 |
| **g** | Như e, thêm: tự sinh biến thể không dấu khi lưu (bật theo từng nhãn), nhập hàng loạt (dán danh sách hoặc CSV), giới hạn số ví dụ mỗi nhãn | Công ty có hàng trăm tên dự án chỉ nhập một lần; tài liệu gõ không dấu vẫn bị bắt; bắt nhầm (lỗi an toàn) được kiểm soát bằng nút tắt và cảnh báo | Có thể bắt nhầm tên ngắn, trùng từ thường; cần thuật toán so khớp nhiều từ khóa cùng lúc; xử lý riêng chữ "đ" | 1,25 |
| f | Như e, thêm mã hóa danh sách ví dụ bằng KEK trước khi lưu | Người đọc trộm CSDL không thấy danh sách bí mật; đúng tinh thần CK05 | Giải mã mỗi lần quét; thêm việc | 1,25 |

**Đề xuất: g** (đổi từ e, 07/12/2026). Lý do: với e, từ khóa khớp chính xác và giữ dấu, nên công ty có hàng trăm tên dự án phải nhập thêm một bản không dấu cho từng tên, vừa tốn công vừa dễ sót (một tên sót là một bí mật lọt ra ngoài).

Nội dung phương án g:
- Khi lưu, hệ thống tự tạo bản không dấu của từng ví dụ và so khớp trên cả hai bản; người dùng chỉ nhập một lần. "đ" xử lý riêng vì không tách được bằng chuẩn hóa NFD.
- Nút "Khớp cả không dấu" bật theo **từng nhãn**, mặc định bật. Khi lưu, cảnh báo nếu ví dụ không dấu quá ngắn hoặc là từ rất thường (dễ bắt nhầm).
- Nhập hàng loạt: dán danh sách mỗi dòng một tên, hoặc nạp CSV.
- Giới hạn số ví dụ mỗi nhãn (đề xuất 2.000) để quét không chậm; so khớp nhiều từ khóa cùng lúc bằng Aho-Corasick thay vì lặp từng từ.
- Từ khóa chỉ bắt giá trị đã biết. Tên dự án có khuôn dạng (như `PH-2026-017`) nên bổ sung bằng regex (D1), vì regex bắt cả mã chưa tồn tại.

Mã hóa ví dụ (f) hợp lý nếu muốn bảo vệ cả trước người quản trị CSDL; danh sách càng dài thì giá trị bị lộ càng lớn. Làm g cùng f khoảng 1,75 ngày; có thể để f cho CK05.

## D3. Sửa chính sách: sửa tại chỗ hay có phiên bản

Lược đồ đã có `version` và `is_active`. Lưu ý: nếu sửa tại chỗ, "quét thử bằng `policy_id`" của Q6 chỉ quét được chính sách đang bật, tức chưa thật sự là quét thử.

| | Phương án | Ưu điểm | Nhược điểm | Công |
|---|---|---|---|---|
| **a** | Sửa tại chỗ, ghi nhật ký (ai, lúc nào, nhãn nào); phiên bản để CK13 | Đã làm xong; đủ tiêu chí "quét lại áp dụng ngay" | Không xem lại bản cũ; quét thử chưa có ý nghĩa thật | 0 |
| b | Mỗi lần sửa tạo phiên bản mới, sao chép toàn bộ nhãn | Truy vết đầy đủ, quay lại được | Giao diện phức tạp hơn | 1 |
| c | Bản nháp rồi áp dụng: sửa trên nháp, quét thử bằng `policy_id`, bấm "Áp dụng" thì nháp thành bản đang bật | Đúng tinh thần Q6 = c; demo thuyết phục | Thêm API và màn hình | 1,5 |
| d | Sửa tại chỗ, thêm bảng lịch sử thay đổi (chỉ trường không bí mật) | Xem được ai đổi gì | Cần migration; vẫn không có quét thử thật | 0,5 |

Đề xuất ban đầu là a. **Đã chốt: c** (07/12/2026), để quét thử của Q6 = c có ý nghĩa thật.

## D4. Nhãn đặt chế độ "che xóa" (`action_mode = redact`)

> **Không còn cần chốt (07/12/2026).** Theo Q14, Vòng Loại theo hướng A: che một chiều, không khôi phục, nên mọi nhãn đều không khôi phục và khác biệt "hai chiều hay che xóa" không còn. Điểm thay thế là **H3** trong [phuong-an-huong-a.md](phuong-an-huong-a.md). Phần dưới giữ lại để tham khảo khi làm CK08.

Mỗi nhãn có chế độ hai chiều hoặc che xóa. Engine hiện chỉ có một chế độ cho cả văn bản, nên API đang từ chối nhãn che xóa.

| | Phương án | Ưu điểm | Nhược điểm | Công |
|---|---|---|---|---|
| **a** | Che từng thực thể: thuộc nhãn che xóa thì luôn thành `[DA_CHE]`, không vào bảng ánh xạ; phần còn lại vẫn khôi phục được | Kiểm soát chính xác loại dữ liệu không bao giờ được khôi phục | Sửa engine, thêm test | 0,5 |
| b | Có một thực thể thuộc nhãn che xóa thì che xóa cả văn bản | Đơn giản, chắc chắn an toàn | Mất khả năng khôi phục cả văn bản vì một chi tiết | 0,25 |
| c | Thêm chế độ "chặn": văn bản chứa nhãn này không được gửi đi | Mạnh nhất cho tài liệu tối mật | Sửa lược đồ; phiền nếu bắt nhầm | 0,5 |
| d | Ba mức: hai chiều, che xóa, chặn (a và c) | Đủ dải bảo vệ, demo thuyết phục | Nhiều việc nhất | 1 |
| e | Để CK13, API tiếp tục từ chối | Không tốn công | Thiếu nút điều khiển bảo mật khi demo | 0 |

**Đề xuất: a.**

---

**Kết quả:** trưởng nhóm chốt "D1 a, D2 g, D3 c" và "H1 a, H2 a, H3 a" ngày 07/12/2026.
