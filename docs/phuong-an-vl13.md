# Phương án cần chốt cho VL13: chính sách theo phòng ban (06/12/2026)

VL13: quản trị viên thêm hoặc sửa nhãn bí mật của phòng ban, nhân viên quét lại thì nhãn mới được áp dụng ngay.
Tiêu chí nghiệm thu: thêm nhãn "Mã dự án mật" rồi quét lại thì nhãn mới được bắt.

Hạn VL13: 10/12. Chốt 4 điểm dưới đây trước **08/12** để kịp làm và test.

## Đã làm, không phụ thuộc các điểm dưới (theo Q6, Q7 đã chốt)

- Khi quét, backend tự lấy chính sách đang bật theo `dept_id` trong vé đăng nhập; nhân viên không chọn được chính sách khác (Q6).
- PolicyAdmin được gửi `policy_id` để quét thử, nhưng chỉ chính sách của phòng mình (Q6 = c).
- API xem, thêm, sửa nhãn: chỉ PolicyAdmin của đúng phòng ban đó. Mỗi lần thêm hoặc sửa ghi một dòng nhật ký kiểm toán.
- Mã nhãn sinh từ tên tiếng Việt, giữ chữ số ("Mã dự án 2026" → `MA_DU_AN_2026`); trùng mã thì từ chối (Q7 = b). Không cho đặt trùng mã loại có sẵn (`HO_TEN`, `CCCD`...), để quản trị viên không vô tình làm yếu nhận diện mặc định.
- Nhãn loại "mô hình" chuyển cho GLiNER bằng tên tiếng Anh nếu có, không thì tên tiếng Việt.

Tới khi chốt, API **từ chối** những gì chưa làm (nhãn loại regex, chế độ che xóa theo nhãn) thay vì nhận rồi lặng lẽ bỏ qua: quản trị viên tưởng đã bật che xóa mà hệ thống không làm là lỗ hổng.

## Tóm tắt

| Điểm | Câu hỏi | Đề xuất |
|---|---|---|
| D1 | Chạy biểu thức regex do quản trị viên nhập bằng gì? | **a**: thư viện RE2 (thời gian chạy tuyến tính) |
| D2 | Trường "ví dụ" của nhãn dùng để làm gì? | **a**: là danh sách từ khóa luôn bắt chính xác |
| D3 | Sửa chính sách: sửa tại chỗ hay tạo phiên bản mới? | **a**: sửa tại chỗ, ghi nhật ký; phiên bản để CK13 |
| D4 | Nhãn đặt chế độ "che xóa" thì làm ngay hay để sau? | **a**: làm ngay |

---

## D1. Chạy regex do quản trị viên nhập bằng gì

Regex của quản trị viên chạy trên **mọi văn bản của mọi nhân viên** trong phòng. Thư viện `re` của Python dò ngược (backtracking): một mẫu như `(a+)+$` gặp chuỗi dài có thể chạy hàng phút, treo cả backend (ReDoS). Tài khoản quản trị viên bị chiếm hay chỉ một lần gõ nhầm là đủ.

| | Phương án | Ưu điểm | Nhược điểm |
|---|---|---|---|
| **a** | Dùng `google-re2` (BSD-3, có bản dựng sẵn cho Windows và Linux): thời gian chạy tuyến tính theo độ dài văn bản, không thể bị ReDoS | An toàn theo thiết kế, không cần đoán mẫu nào nguy hiểm | Thêm một thư viện; RE2 không hỗ trợ tham chiếu ngược và lookaround (`(?=...)`), quản trị viên dùng mẫu đó sẽ bị báo lỗi khi lưu |
| b | Dùng thư viện `regex` (Apache-2.0) với giới hạn thời gian cho mỗi lần chạy | Hỗ trợ đủ cú pháp | Hết giờ thì văn bản đó không được quét nhãn này: phải chọn giữa chặn yêu cầu hay để lọt; vẫn tốn CPU tới khi hết giờ |
| c | Vòng Loại không cho regex tùy biến, chỉ nhãn mô hình và từ khóa (D2) | Không thêm gì, không rủi ro | Mất một tính năng đề xuất đã hứa (nhãn mã dự án dạng `PRJ-\d{4}`) |

**Đề xuất: a.** Kèm giới hạn: mẫu tối đa 500 ký tự, mỗi phòng tối đa 50 nhãn, kiểm tra biên dịch được ngay khi lưu.

## D2. Trường "ví dụ" (`examples`) của nhãn dùng để làm gì

Lược đồ có cột `examples` nhưng chưa ai định nghĩa cách dùng. Nhãn mô hình phụ thuộc GLiNER: mô hình có thể bỏ sót, và khi chạy không có mô hình thì nhãn mô hình không bắt được gì.

| | Phương án | Ưu điểm | Nhược điểm |
|---|---|---|---|
| **a** | Mỗi ví dụ là một từ khóa: xuất hiện trong văn bản (không phân biệt hoa thường, sau chuẩn hóa NFC) thì luôn bị bắt, nguồn `dictionary` | Chắc chắn bắt được tên dự án, mã nội bộ đã biết; demo "Mã dự án mật" không phụ thuộc mô hình | Các ví dụ chính là bí mật: chỉ PolicyAdmin của phòng đó được xem, không ghi vào nhật ký |
| b | Ví dụ chỉ để hiển thị, giúp người khác hiểu nhãn | Đơn giản | Không tăng khả năng bắt |
| c | Ví dụ dùng để chỉnh mô hình (few-shot) | Có thể bắt được biến thể chưa biết | GLiNER không hỗ trợ few-shot trực tiếp; tốn công nghiên cứu, không kịp Vòng Loại |

**Đề xuất: a.**

## D3. Sửa chính sách: sửa tại chỗ hay tạo phiên bản mới

Lược đồ có `version` và `is_active` cho phép giữ nhiều phiên bản chính sách.

| | Phương án | Ưu điểm | Nhược điểm |
|---|---|---|---|
| **a** | Vòng Loại sửa thẳng chính sách đang bật; mỗi lần sửa ghi nhật ký (ai, lúc nào, nhãn nào). Phiên bản, bản nháp và khôi phục bản cũ để CK13 | Nhanh, đủ cho tiêu chí "quét lại áp dụng ngay" | Không xem lại được chính sách cũ trông thế nào |
| b | Mỗi lần sửa tạo phiên bản mới, sao chép toàn bộ nhãn | Truy vết đầy đủ, quay lại được | Gấp đôi công sức, giao diện phức tạp hơn; chưa cần cho Vòng Loại |

**Đề xuất: a.**

## D4. Nhãn đặt chế độ "che xóa" (`action_mode = redact`)

Mỗi nhãn có cột chế độ: hai chiều (khôi phục được) hoặc che xóa (thay bằng `[DA_CHE]`, không lưu giá trị gốc). Hiện engine chỉ có một chế độ cho cả văn bản.

| | Phương án | Ưu điểm | Nhược điểm |
|---|---|---|---|
| **a** | Làm ngay: thực thể thuộc nhãn che xóa luôn bị che, không vào bảng ánh xạ, kể cả khi nhân viên chọn chế độ hai chiều | Quản trị viên kiểm soát được loại dữ liệu không bao giờ được khôi phục; dễ trình bày trong demo | Sửa engine `anonymize()`, thêm test |
| b | Để CK13; tới đó API từ chối nhãn che xóa | Không tốn công bây giờ | Thiếu một nút điều khiển bảo mật quan trọng khi demo chính sách |

**Đề xuất: a.**

---

**Cách trả lời:** ghi "D1 a, D2 a, D3 a, D4 a" (hoặc phương án khác) là đủ.
