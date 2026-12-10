# Kế hoạch cải tiến không đụng tới trọng số mô hình (10/12/2026)

Trạng thái: **W1 (`5377fda`), W2 (`39f03ca`), W3 (`9d48bcd`) đã commit; P1 + gợi ý tên tiếng Anh trên giao diện (10/12, chưa commit) đã viết mã và test; P2 (phần quét thử âm) có trong P1, P3 chưa làm; chưa đo hiệu quả.** Chưa thay kết quả chính thức VL03 và chưa tăng số việc VL/CK hoàn tất.

## 1. Mục tiêu và căn cứ

Hai mục tiêu:

1. **Tính thông minh (tiêu chí 2.1):** hệ thống bắt đầu *đề xuất* và *hỗ trợ ra quyết định* cho quản trị viên, chứ không chỉ phát hiện.
2. **Tính mới (tiêu chí 2.2):** biến khoảng trống G2 (chính sách bí mật theo phòng ban) thành quy trình có thể trình diễn và đo được.

Ba cải tiến sửa đúng các lỗi đã ghi ở mục 4 của [`ket-qua-danh-gia.md`](ket-qua-danh-gia.md), cộng một tính năng chính sách (P). Không cải tiến nào đổi trọng số `gliner_multi-v2.1`.

| Mã | Cải tiến | Lỗi/khoảng trống nhắm tới | Chạm tới |
|---|---|---|---|
| W1 | Liên kết tên gọi ngắn trong cùng tài liệu | 11/11 họ tên bị sót là tên gọi một chữ ("anh Khoa", "Ms Mitchell") | engine |
| W2 | Nhận diện họ tên khi văn bản không dấu | Che kín giảm còn 75% khi bỏ dấu (F2 0,672) | engine |
| W3 | Tự chọn tên nhãn (prompt) GLiNER từ ví dụ | Nhãn mới của phòng ban bắt chưa tốt; ngưỡng đã phẳng (F2 0,886–0,889 trong 0,30–0,50) nên không chỉnh ngưỡng | engine, backend |
| P | Chính sách học từ ví dụ, có người duyệt (#2) | G2: quản trị phải tự viết regex/từ khóa | engine, backend, web |

P gồm bốn phần: P1 sinh regex từ ví dụ, P2 quét thử có tài liệu âm tính, P3 gợi ý cụm lặp, P4 giao diện. W3 là phần gắn P với mô hình.

**Điều không làm:** không chỉnh ngưỡng (đã đo, không có lợi); không gọi các luật này là "AI dự đoán"; không lưu giá trị gốc ngoài chuỗi quản trị viên chủ động chấp nhận (Q14).

## 2. Thiết kế từng việc

### W1. Liên kết tên gọi ngắn

- Mô-đun mới `engine/viguard_engine/coref.py`, gọi ở cuối `detect()`, sau khi đã có kết quả của mô hình.
- Với mỗi `HO_TEN` từ hai từ trở lên, lấy **từ cuối** (tên gọi trong tiếng Việt, họ trong tên phương Tây). Tìm `danh xưng + từ đó` trong cùng tài liệu: anh, chị, ông, bà, cô, chú, bác, em, Mr, Mrs, Ms, Dr. Mỗi lần khớp thêm một thực thể `HO_TEN` chỉ phủ phần tên (không phủ danh xưng), đúng quy tắc gán nhãn.
- **Bắt buộc có danh xưng đứng trước** để tránh bắt nhầm từ thường trùng tên (Mai, Hoa, Lan). Trùng tên hai người khác nhau trong một tài liệu sẽ che thừa; chấp nhận vì ưu tiên giảm bỏ sót.
- Nguồn thực thể: dùng giá trị `dictionary` đã có trong `entities.py`, **không đổi hợp đồng dữ liệu** (tệp này cần cả nhóm duyệt). Nếu muốn nguồn riêng `link` thì phải sửa thêm `openapi.yaml` và web.
- Test `engine/tests/test_coref.py` bằng câu giả; kiểm tra không phát sinh thực thể khi thiếu danh xưng.

### W2. Họ tên khi văn bản không dấu

- Mô-đun `engine/viguard_engine/names_unaccented.py`. Chỉ chạy trên đoạn mà tỉ lệ ký tự có dấu tiếng Việt rất thấp.
- Quy tắc: một họ phổ biến (danh sách ngắn tự viết, không chép từ nguồn có bản quyền) + 1–3 từ viết hoa liền sau, **và** có nhãn ngữ cảnh ("Ho ten:", "Nguoi lao dong:") hoặc danh xưng đứng trước.
- Rủi ro chính là báo nhầm; ngưỡng chấp nhận phải đặt trước khi đo (mục 4).

### W3. Tự chọn tên nhãn cho GLiNER

- Mô-đun `engine/viguard_engine/label_tuning.py`. Nhận: tên và mô tả nhãn, các ví dụ dương, một ít câu/tài liệu âm. Sinh vài cách đặt tên (tiếng Anh, tiếng Việt, mô tả dài), chạy mô hình trên **đoạn câu chứa ví dụ** (không chạy cả tài liệu), xếp hạng theo F2 và số báo nhầm.
- Giới hạn tính toán: tối đa 6 cách đặt tên, 5 tài liệu mẫu, tổng thời gian dưới 180 giây (khớp nginx `proxy_read_timeout`). Quá giới hạn thì trả cảnh báo, không treo.
- Cảnh báo rõ khi chỉ có ít ví dụ: kết quả có thể là ngẫu nhiên.

### P. Chính sách học từ ví dụ

- **P1** `pattern_induction.py`: tách mỗi ví dụ thành các đoạn lớp ký tự (chữ hoa, chữ thường, chữ số, dấu phân cách). Đoạn giống hệt ở mọi ví dụ giữ nguyên, đoạn thay đổi thành lớp ký tự có độ dài nhỏ nhất–lớn nhất (ví dụ `PRJ-ALPHA-26`, `PRJ-BETA-26` → `PRJ-[A-Z]{4,5}-\d{2}`). Cấu trúc quá khác nhau thì từ chối, không đoán. Đầu ra phải qua kiểm tra RE2 sẵn có trong `custom.py` (từ chối lookaround, tối đa 500 ký tự).
- **P2** endpoint mới `POST /api/policies/{dept}/draft/suggest` trong `backend/app/policy.py`/`main.py`: chỉ `PolicyAdmin` của đúng phòng, trả quy tắc đề xuất, biến thể không dấu, kết quả xếp hạng W3, số ví dụ bắt được, và danh sách chỗ báo nhầm trên tài liệu âm. Tài liệu mẫu chỉ ở RAM, không ghi đĩa, không ghi giá trị vào nhật ký (nhật ký chỉ ghi số lượng).
- **P3** `repeat_candidates.py`: tìm chuỗi 1–4 từ viết hoa hoặc dạng mã lặp từ 3 lần trong một tài liệu hoặc xuất hiện trong từ 2 tài liệu, chưa bị che, không nằm trong danh sách loại trừ. Xếp theo tần suất. Đây là **heuristic có thể giải thích**, không phải mô hình.
- **P4** `web/src/components/PolicyPage.tsx`: hộp thoại "Thêm từ ví dụ" (mỗi dòng một ví dụ) hiển thị đề xuất và kết quả quét thử; nút "Chấp nhận" ghi vào bản nháp bằng các endpoint nháp hiện có. Không áp dụng tự động.

## 3. Dữ liệu và việc cần trưởng nhóm

- Trưởng nhóm đang tự thu thập tài liệu thật. **Mỗi tài liệu dùng để đo cần được gán đủ nhãn** theo [`eval/HUONG-DAN-GAN-NHAN.md`](../eval/HUONG-DAN-GAN-NHAN.md): mọi thực thể thuộc các loại trong phạm vi, ở mọi lần xuất hiện. Nhãn gán dở làm Precision thấp giả. Ít tài liệu gán đủ hơn nhiều tài liệu gán dở.
- Gán **trước khi** xem dự đoán của hệ thống, như hướng dẫn hiện hành. Một người thứ hai gán độc lập một phần (khoảng 20–30%) để có độ đồng thuận.
- **Chia hai tập theo tài liệu, trước khi chạy bất kỳ cải tiến nào:** tập phát triển (để chỉnh luật W1–W3/P) và tập kiểm thử khóa (chỉ đo một lần). Các tài liệu cùng nguồn hoặc cùng mẫu phải nằm cùng một tập.
- VL03 12 tài liệu chỉ dùng để kiểm tra **không tụt** (hồi quy), không dùng để chọn quy tắc rồi báo lại số. Số chính thức VL03 giữ nguyên.
- Tài liệu có PII thật: không commit, nhãn lưu ngoài repo, chỉ thay giá trị giữ cấu trúc nếu cần đưa vào Colab. Agent không đọc tài liệu thực; trưởng nhóm tự chạy đo.

## 4. Cách đo và tiêu chí đạt

Đặt ngưỡng **trước khi** chạy trên tập kiểm thử.

| Việc | Chỉ số | Tiêu chí đạt (đề xuất, trưởng nhóm chốt) |
|---|---|---|
| W1 | Tỉ lệ che kín `HO_TEN` dạng tên gọi ngắn; số thực thể thừa mới | Che kín tăng; không có thực thể mới ở nơi thiếu danh xưng |
| W2 | Che kín `HO_TEN` trên phiên bản không dấu; báo nhầm/1.000 từ | Che kín tăng; báo nhầm không vượt mức đặt trước |
| W3 | F2 trên nhãn tùy biến giữ riêng so với tên nhãn mặc định | Cách chọn tự động không kém tên nhãn viết tay |
| P | Thời gian từ ví dụ đến quy tắc chạy được; Recall nhãn giữ riêng; số báo nhầm trên tài liệu âm | Có số đo kèm quy trình thử với người dùng thật |

Thống kê: dùng `eval/benchmark_stats.py` sẵn có (bootstrap cặp theo tài liệu, hoán vị, Holm). Mô hình so sánh: gốc → +W1 → +W1+W2 (ablation). Các kết quả ghi rõ mẫu nhỏ và giới hạn độc lập.

## 5. Lịch đề xuất

| Khi | Việc | Ghi chú |
|---|---|---|
| 10–11/12 | W1 + test | Nhanh nhất, sửa trực tiếp 11 lỗi đã biết |
| 11–12/12 (hồ sơ) | Hoàn thiện W1, bắt đầu W2; cập nhật hồ sơ | Chỉ ghi "đang thực hiện" với phần chưa xong và chưa đo |
| 13–16/12 (Beta) | P1, P2, W3 | Cần model chạy cục bộ để thử W3 |
| 17–20/12 | P3, P4, giao diện | |
| 21–23/12 | Đo trên tập kiểm thử khóa, ghi kết quả | Phụ thuộc trưởng nhóm thu thập và gán nhãn xong |

Nếu thiếu thời gian, thứ tự cắt: P3 trước, rồi W2; giữ W1, P1, P2.

## 6. Rủi ro và quyết định còn mở

| # | Vấn đề | Đề xuất |
|---|---|---|
| 1 | Nguồn thực thể của W1 | Dùng `dictionary`, không đổi hợp đồng dữ liệu |
| 2 | Che thừa do trùng tên (W1) | Chấp nhận, ghi trong hạn chế |
| 3 | Tập kiểm thử bị lộ vì dùng để chỉnh | Khóa tập kiểm thử trước khi viết luật |
| 4 | W3 chậm trên CPU | Chạy trên đoạn câu ví dụ, có hạn thời gian |
| 5 | P3 làm lộ chuỗi bí mật trên giao diện | Chỉ quản trị đúng phòng, chỉ trong RAM, không ghi nhật ký |
| 6 | Gọi luật là AI | Mô tả đúng bản chất: luật có thể giải thích; "thông minh" nằm ở đề xuất và hỗ trợ quyết định |

Còn chờ trưởng nhóm chốt: tiêu chí đạt ở mục 4, tỉ lệ chia tập phát triển/kiểm thử, và có đưa P3 vào Beta hay không.
