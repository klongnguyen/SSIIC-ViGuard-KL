# Kiểm định thống kê: thông số và biểu đồ cần có

> **Mở rộng 10/12/2026:** xem [kế hoạch kiểm định đa định dạng](ke-hoach-kiem-dinh-da-dinh-dang.md) cho PDF/ảnh/OCR/XLSX và hồi quy DOCX. Kế hoạch bổ sung nhãn/vị trí nguồn, nhóm nguồn, CER, chất lượng bản xuất và biểu đồ M1–M12; chưa có kết quả đo mới. Nội dung bên dưới vẫn mô tả phiên VL03 và bộ công cụ đã có.

> Soạn 08/12/2026, phục vụ báo cáo Vòng Loại (12/12). Số liệu "đã có" lấy từ lần đo 1
> (`eval/results/ket_qua.json`, commit `a3b1be7`, 07/12/2026). Cột **Trạng thái**: ✅ đã có · 🟡 tính được
> ngay từ số liệu hiện có · 🔴 cần chạy lại lần đo (lưu dự đoán từng tài liệu) · ⚪ cần thêm dữ liệu/người gán nhãn.

> **Cập nhật 09/12:** đã có [notebook Colab trong VS Code](../eval/notebooks/ViGuard_Benchmark_Colab.ipynb) và [hướng dẫn](../eval/notebooks/README.md). Code đã hỗ trợ lưu dự đoán, micro/macro F2, KTC theo tài liệu, ΔF2 cặp, hoán vị theo tài liệu, Holm, ma trận chẩn đoán, bảng CSV và hình PNG/SVG. Trưởng nhóm trực tiếp chạy phần suy luận mới; chưa có kết quả kiểm định mới trên VL03/giữ riêng. Các trạng thái bên dưới mô tả dữ liệu lần đo 1, không phải tất cả đều còn thiếu code.

## 1. Các câu hỏi hội đồng sẽ hỏi

| # | Câu hỏi | Thông số trả lời |
|---|---|---|
| H1 | Hệ thống chính xác đến đâu? | P, R, F2 kèm KTC 95% |
| H2 | Chênh lệch với đối chứng lớn tới đâu, độ bất định ra sao? | Bootstrap cặp ΔF2, hoán vị theo tài liệu, hiệu chỉnh Holm |
| H3 | Loại dữ liệu nào tốt, loại nào yếu? | P/R theo loại + KTC Wilson, ma trận nhầm lẫn |
| H4 | Còn bao nhiêu dữ liệu bị lộ? (quan trọng nhất với bài toán bảo mật) | Che kín / lộ một phần / lộ hoàn toàn, tỉ lệ lộ trong .docx |
| H5 | Gặp văn bản xấu (không dấu, dấu tổ hợp) thì sao? | Độ bền; khi có dự đoán cặp có thể so sánh theo tài liệu |
| H6 | Có "học tủ" bộ dữ liệu không? | Kết quả trên tập giữ riêng |
| H7 | Nhãn đáp án có đáng tin không? | Gán nhãn độc lập, báo đồng thuận span; nếu dùng kappa phải chốt đơn vị gán nhãn trước |
| H8 | Chạy được trên máy văn phòng không? | Thời gian theo độ dài (hồi quy tuyến tính), RAM |

## 2. Thông số

### 2.1. Độ chính xác nhận diện (H1)

| Thông số | Định nghĩa | Vì sao cần | Trạng thái |
|---|---|---|---|
| Precision (P) | đúng / số hệ thống bắt | đo che thừa, ảnh hưởng tính dùng được | ✅ |
| Recall (R) | đúng / số đáp án | đo bỏ sót, **rủi ro lộ dữ liệu** | ✅ |
| **F2** | (1+2²)·P·R / (2²·P + R) | chỉ số chính: coi Recall nặng gấp 4 lần Precision, vì bỏ sót nguy hiểm hơn che thừa | ✅ |
| F1 | 2PR/(P+R) | để so với các bài báo NER khác | ✅ |
| Khớp chặt / chồng lấn | chặt: đúng vị trí đầu, cuối, loại; chồng lấn: có giao nhau, đúng loại | chặt cho học thuật, chồng lấn sát thực tế che | ✅ |
| Micro / **macro F2** | micro gộp mọi thực thể; macro trung bình các loại | micro bị Họ tên (71/204) chi phối; macro cho thấy loại hiếm | 🟡 |
| KTC 95% bootstrap của F2, che kín | lấy mẫu lại **theo tài liệu** 2000 lần, phân vị 2,5–97,5 | thực thể trong cùng tài liệu không độc lập, nên lấy mẫu theo tài liệu | ✅ |
| KTC 95% của P, R | như trên | | 🔴 |

**Số đã có (ViGuard đầy đủ):** P 0,840; R 0,902; **F2 0,889 (KTC 0,83–0,93)**; che kín 90,2% (KTC 82,7–96,3%).

### 2.2. So sánh với đối chứng (H2)

| Thông số | Cách tính | Trạng thái |
|---|---|---|
| **ΔF2 bootstrap cặp** | Lấy mẫu lại cùng bộ chỉ số tài liệu cho hai cấu hình, gộp TP/FP/FN rồi tính lại micro F2 và chênh lệch; báo KTC 95%. Không dùng đuôi bootstrap làm p-value | Code có; chờ trưởng nhóm chạy |
| **Hoán vị cặp theo tài liệu** | Đổi cả đầu ra A/B trong từng tài liệu; p hai phía. Exact khi n ≤ 14, lớn hơn dùng Monte Carlo có hiệu chỉnh +1. Giả định các tài liệu độc lập và hệ thống có thể hoán đổi dưới H0 | Code có; chờ trưởng nhóm chạy |
| Hiệu chỉnh **Holm–Bonferroni** | Họ so sánh ViGuard với các đối chứng được chốt trước phiên chạy; mặc định 4, bật mô hình phụ thì 5 phép so sánh. Giữ cả kết quả không có ý nghĩa | Code có; chờ trưởng nhóm chạy |
| Cỡ hiệu ứng | ΔF2 kèm KTC; không suy tương đương từ p lớn hoặc tổng quát hóa từ p nhỏ | Code có; chờ trưởng nhóm chạy |

McNemar thường trên từng thực thể không phải kiểm định mặc định: các thực thể trong cùng tài liệu có thể phụ thuộc. Nếu dùng cần thiết kế xử lý phân cụm thích hợp. Wilson theo số thực thể ở bảng dưới chỉ là tham chiếu theo mô hình Bernoulli, chưa điều chỉnh phân cụm; notebook ưu tiên KTC theo tài liệu và ghi rõ loại hiếm.

**Vì sao bắt buộc:** KTC của ViGuard (0,83–0,93) **chồng lên** KTC của Regex + GLiNER + hậu xử lý (0,79–0,90).
Chỉ nhìn hai khoảng tin cậy thì không kết luận được quy tắc địa chỉ, tên doanh nghiệp có giúp thật hay không.
Bootstrap cặp xét chênh lệch trên **cùng** tài liệu nên nhạy hơn nhiều. Với các đối chứng yếu (regex 0,41–0,51,
GLiNER thuần 0,34–0,44) thì khoảng cách đã rõ.

### 2.3. Theo từng loại (H3)

KTC Wilson 95% cho Recall (khớp chặt, tính từ số đã có 🟡):

| Loại | Đúng / đáp án | R | KTC Wilson 95% | Đánh giá |
|---|---|---|---|---|
| Họ tên | 60/71 | 0,85 | 0,74–0,91 | yếu nhất về số lượng bỏ sót |
| Địa chỉ | 17/25 (chồng lấn 23/25) | 0,68 (0,92) | 0,48–0,83 (0,75–0,98) | lệch ranh giới, không phải bỏ sót |
| Tổ chức | 24/25 | 0,96 | 0,80–0,99 | P chỉ 0,55: che thừa |
| Số điện thoại | 24/24 | 1,00 | 0,86–1,00 | |
| Email | 21/21 | 1,00 | 0,85–1,00 | |
| Số tài khoản | 12/12 | 1,00 | 0,76–1,00 | |
| CCCD | 9/9 | 1,00 | 0,70–1,00 | **mẫu nhỏ** |
| Mã dự án | 7/7 | 1,00 | 0,65–1,00 | **mẫu nhỏ** |
| Mã số thuế | 6/6 | 1,00 | 0,61–1,00 | **mẫu nhỏ** |
| CMND | 2/2 | 1,00 | 0,34–1,00 | **không kết luận được** |
| Số thẻ | 2/2 | 1,00 | 0,34–1,00 | **không kết luận được** |

| Thông số khác | Trạng thái |
|---|---|
| Ma trận nhầm lẫn giữa các loại (gồm cột "bỏ sót", hàng "bắt thừa") | 🔴 |
| Danh sách lỗi đã phân loại (tên ngắn, đuôi tỉnh, tên ngân hàng...) | ✅ `eval/results/loi_viguard.json` |

### 2.4. Bảo mật (H4)

| Thông số | Giá trị | Trạng thái |
|---|---|---|
| Che kín | 184/204 = 90,2% | ✅ |
| Lộ một phần | 6/204 = 2,9% | ✅ |
| **Lộ hoàn toàn** | 14/204 = 6,9% (KTC Wilson 4,1–11,2%) | ✅ / 🟡 |
| Che thừa (ký tự ngoài đáp án bị che) | 367/9806 = 3,7% | ✅ |
| Lộ trong tệp .docx xuất | 12/189 giá trị = 6,3% (KTC Wilson 3,7–10,8%) | ✅ / 🟡 |

### 2.5. Độ bền (H5)

| Điều kiện | F2 | Che kín | Cần thêm |
|---|---|---|---|
| Gốc | 0,889 | 90,2% | |
| Dấu tổ hợp (NFD) | 0,889 | 90,2% | |
| Không dấu | 0,672 | 75,0% | KTC 🔴, McNemar gốc ↔ không dấu 🔴 |
| Không có chính sách phòng | 0,861 | 86,8% | KTC 🔴 |
| Dò ngưỡng 0,20–0,70 | F2 0,855–0,889 | | ✅ (ngưỡng 0,5 nằm ở vùng phẳng, kết quả không nhạy với ngưỡng) |

### 2.6. Tính tổng quát và độ tin cậy của nhãn (H6, H7)

| Thông số | Cách làm | Trạng thái |
|---|---|---|
| **F2 trên tập giữ riêng** | 18–20 tài liệu mới; chốt commit trước, đo một lần, không sửa theo kết quả | ⚪ |
| Chênh lệch phát triển ↔ giữ riêng | Báo mô tả cùng KTC và nguồn dữ liệu; việc một điểm nằm trong KTC tập khác không chứng minh không quá khớp | ⚪ |
| **Đồng thuận nhãn** | Hai người gán nhãn độc lập; báo đồng thuận span. Nếu tính kappa cần đơn vị chung (ví dụ token/BIO) và lưu ý nhãn ngoài thực thể chiếm ưu thế | ⚪ |

Tập giữ riêng hiện có 20 tài liệu/448 thực thể, chưa được trưởng nhóm duyệt. Phần Q16/bảng đã bị ảnh hưởng tính độc lập; xem [README](../eval/giu_rieng/README.md). Notebook/gói Colab mặc định chỉ dùng VL03, không tự tạo B9 hay số đồng thuận nhãn.

### 2.7. Hiệu năng (H8)

| Thông số | Giá trị | Trạng thái |
|---|---|---|
| Thời gian/tài liệu | TB 2,27 s, lâu nhất 4,17 s | ✅ |
| Thời gian theo độ dài | 250–10 000 từ: 2,3–70 s | ✅ |
| **Hồi quy tuyến tính** thời gian ~ số từ | hệ số góc (ms/từ), R²: cho thấy tăng tuyến tính, không bùng nổ | 🟡 |
| RAM | 2,7 GB sau khi nạp, đỉnh 4,1 GB | ✅ |
| Nạp mô hình | 8,8 s | ✅ |

## 3. Biểu đồ

| # | Biểu đồ | Dạng | Trục / nội dung | Trả lời | Trạng thái | Dùng ở |
|---|---|---|---|---|---|---|
| B1 | **So sánh cấu hình** | thanh ngang + thanh sai số KTC 95% | 6 cấu hình × F2, sắp từ thấp đến cao | H1, H2 | 🟡 | **Slide** |
| B2 | **Forest plot ΔF2** | điểm + đoạn KTC, đường dọc tại 0 | ViGuard − từng đối chứng; ghi p sau hiệu chỉnh Holm | H2 | 🔴 | **Slide** |
| B3 | **Recall theo loại** | điểm + KTC Wilson, ghi n cạnh tên loại | 11 loại | H3 | 🟡 | **Slide** |
| B4 | **Mức độ bảo vệ** | thanh xếp chồng 100% | che kín / lộ một phần / lộ hoàn toàn, theo cấu hình | H4 | 🟡 | **Slide** |
| B5 | Ma trận nhầm lẫn | bản đồ nhiệt | đáp án × dự đoán (+ bỏ sót / bắt thừa) | H3 | 🔴 | Báo cáo |
| B6 | Dò ngưỡng | đường | ngưỡng × F2, che kín, che thừa | chọn ngưỡng | 🟡 | Báo cáo |
| B7 | Độ bền | thanh nhóm + KTC | gốc / NFD / không dấu / không chính sách | H5 | 🟡 (KTC 🔴) | Báo cáo |
| B8 | Thời gian theo độ dài | điểm + đường hồi quy | số từ × giây, ghi ms/từ và R² | H8 | 🟡 | Báo cáo |
| B9 | Phát triển ↔ giữ riêng | hai thanh + KTC | F2, che kín trên hai tập | H6 | ⚪ | **Slide** (nếu kịp) |
| B10 | Lỗi theo nguyên nhân | thanh ngang | số lỗi theo nhóm (tên ngắn, đuôi tỉnh...) | hướng cải tiến | 🟡 | Báo cáo |

Quy ước chung: thống nhất định dạng số trong báo cáo; notebook hiện dùng dấu chấm theo đầu ra Python; mọi biểu đồ ghi n (số tài liệu, số thực thể) ở chú thích;
không cắt trục y của F2 (bắt đầu từ 0) để không phóng đại chênh lệch; cùng một màu cho ViGuard trên mọi biểu đồ;
xuất PNG 300 dpi (báo cáo .docx) và SVG (slide). Notebook dùng `eval/benchmark_plots.py`: B1/B3/B4/B6/B7/B8 từ số cũ ở chế độ historical; B1/B2/B3/B4/B5/B10 từ dự đoán mới. Độ trễ mới là bước tùy chọn; B6/B7 mới và B9 chưa tự thực hiện.

## 4. Cách viết kết luận (mẫu)

> Trên 12 tài liệu giả (204 thực thể), số chính thức lần đo 1 là F2 = 0,889 (KTC 95% bootstrap: 0,83–0,93), che kín 90,2%.
> Khi có lần chạy lưu đầy đủ dự đoán: báo ΔF2 = ..., KTC ..., p hai phía sau Holm = ... đúng theo kết quả thực tế.
> Kết quả trên tập phát triển mang tính thăm dò; tập kiểm tra cần mô tả nguồn, việc duyệt nhãn và giới hạn tính độc lập.

**Hạn chế phải nêu:** dữ liệu là tài liệu giả do nhóm soạn; mẫu nhỏ nên KTC rộng; CMND, Số thẻ (n = 2) chưa
kết luận được; một người gán nhãn (nếu chưa có kappa); văn bản không dấu giảm mạnh (F2 0,672).

## 5. Việc cần làm

**Phân công thay thế từ 09/12:** agent đã chuẩn bị notebook và hàm phân tích; trưởng nhóm tự chạy suy luận mới, đọc từng bước, lưu kết quả rồi cùng agent diễn giải. Bảng dưới là kế hoạch gốc 08/12, không còn là giao việc tự động cho Claude. Chưa coi VL19 có kiểm định mới khi người dùng chưa chạy.

| Bước | Việc | Ai | Hạn |
|---|---|---|---|
| 1 | Sửa `eval/chay_danh_gia.py`: lưu dự đoán theo tài liệu cho mọi cấu hình; thêm bootstrap cặp, McNemar, Holm, Wilson, ma trận nhầm lẫn, macro F2, hồi quy thời gian | Claude | 09/12 |
| 2 | Chạy lại lần đo (Docker, không mạng); đối chiếu số khớp lần 1 (bằng chứng tái lập) | Claude + trưởng nhóm | 09/12 |
| 3 | `eval/ve_bieu_do.py`: B1–B8, B10 | Claude | 10/12 |
| 4 | Soạn 18–20 tài liệu giữ riêng, dồn loại hiếm; trưởng nhóm duyệt nhãn | Claude soạn, trưởng nhóm duyệt | 10/12 |
| 5 | Chốt commit, đo tập giữ riêng một lần, vẽ B9 | Claude | 10/12 tối |
| 6 | Gán nhãn chéo khoảng 5 tài liệu, tính kappa | Trưởng nhóm + 1 thành viên | 11/12 (tùy chọn) |
| 7 | Đưa B1–B4 (+B9) vào slide; bảng 2.1–2.5 và B5–B8 vào báo cáo | Trưởng nhóm | 11/12 |
