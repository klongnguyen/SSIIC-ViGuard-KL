## Môi trường đo

- CPU: AMD Ryzen 7 5800HS with Radeon Graphics, 16 luồng (PyTorch dùng 8); Python 3.11.18, PyTorch 2.15.0+cpu; mạng: không (docker --network none); commit `a3b1be7`; ngày 07/12/2026 13:35.
- Dữ liệu (thư mục `data`): 12 tài liệu, 3392 từ, 204 thực thể: Họ tên 71, Địa chỉ 25, Tổ chức 25, Số điện thoại 24, Email 21, Số tài khoản 12, CCCD 9, Mã dự án (nhãn phòng) 7, Mã số thuế 6, CMND 2, Số thẻ 2.

## Bảng 1. So sánh cấu hình (ablation)

| Cấu hình | Precision | Recall | F2 (KTC 95%) | Che kín | Lộ hoàn toàn | Che thừa |
|---|---|---|---|---|---|---|
| Regex định danh + nhãn phòng ban | 0,943 | 0,407 | **0,459** (0,41–0,51) | 40,7% | 59,3% | 0,5% |
| GLiNER thuần (10 nhãn zero-shot) | 0,493 | 0,368 | **0,387** (0,34–0,44) | 43,6% | 49,5% | 5,5% |
| GLiNER + hậu xử lý (3 nhãn) | 0,699 | 0,456 | **0,490** (0,45–0,53) | 47,1% | 47,1% | 3,2% |
| Regex + GLiNER + hậu xử lý | 0,807 | 0,863 | **0,851** (0,79–0,90) | 86,3% | 7,8% | 3,7% |
| ViGuard đầy đủ (thêm quy tắc địa chỉ, tên doanh nghiệp) | 0,840 | 0,902 | **0,889** (0,83–0,93) | 90,2% | 6,9% | 3,7% |
| ViGuard đầy đủ, mô hình gliner_multi_pii-v1 | 0,878 | 0,672 | **0,705** (0,65–0,77) | 69,1% | 30,9% | 3,0% |

Precision, Recall, F2: khớp chặt (đúng vị trí đầu, cuối và loại), gộp mọi loại. Che kín / lộ hoàn toàn: tỉ lệ thực thể đáp án được che hết / không được che ký tự nào, không xét loại. Che thừa: tỉ lệ ký tự ngoài đáp án bị che. KTC 95%: khoảng tin cậy bootstrap 2000 lần trên tài liệu.

## Bảng 2. ViGuard đầy đủ theo từng loại

| Loại | Số thực thể | P (chặt) | R (chặt) | P (chồng lấn) | R (chồng lấn) | F2 (chồng lấn) |
|---|---|---|---|---|---|---|
| Họ tên | 71 | 1,00 | 0,85 | 1,00 | 0,85 | 0,87 |
| Địa chỉ | 25 | 0,63 | 0,68 | 0,85 | 0,92 | 0,91 |
| Tổ chức | 25 | 0,55 | 0,96 | 0,55 | 0,96 | 0,83 |
| Số điện thoại | 24 | 0,96 | 1,00 | 0,96 | 1,00 | 0,99 |
| Email | 21 | 1,00 | 1,00 | 1,00 | 1,00 | 1,00 |
| Số tài khoản | 12 | 0,75 | 1,00 | 0,75 | 1,00 | 0,94 |
| CCCD | 9 | 1,00 | 1,00 | 1,00 | 1,00 | 1,00 |
| Mã dự án (nhãn phòng) | 7 | 1,00 | 1,00 | 1,00 | 1,00 | 1,00 |
| Mã số thuế | 6 | 1,00 | 1,00 | 1,00 | 1,00 | 1,00 |
| CMND | 2 | 1,00 | 1,00 | 1,00 | 1,00 | 1,00 |
| Số thẻ | 2 | 1,00 | 1,00 | 1,00 | 1,00 | 1,00 |

## Bảng 3. Dò ngưỡng điểm của mô hình (ViGuard đầy đủ)

| Ngưỡng | F2 (chặt) | Che kín | Che thừa | Họ tên R | Tổ chức P | Địa chỉ R |
|---|---|---|---|---|---|---|
| 0,20 | 0,887 | 90,7% | 4,8% | 0,85 | 0,48 | 0,96 |
| 0,25 | 0,888 | 90,7% | 4,6% | 0,85 | 0,49 | 0,96 |
| 0,30 | 0,889 | 90,7% | 4,1% | 0,85 | 0,51 | 0,96 |
| 0,35 | 0,886 | 90,2% | 3,9% | 0,85 | 0,52 | 0,96 |
| 0,40 | 0,887 | 90,2% | 3,9% | 0,85 | 0,52 | 0,92 |
| 0,45 | 0,888 | 90,2% | 3,9% | 0,85 | 0,53 | 0,92 |
| 0,50 | 0,889 | 90,2% | 3,7% | 0,85 | 0,55 | 0,92 |
| 0,55 | 0,878 | 88,7% | 3,4% | 0,82 | 0,56 | 0,92 |
| 0,60 | 0,869 | 87,3% | 3,3% | 0,79 | 0,55 | 0,80 |
| 0,65 | 0,855 | 85,3% | 3,2% | 0,75 | 0,57 | 0,76 |
| 0,70 | 0,855 | 85,3% | 3,2% | 0,75 | 0,57 | 0,76 |

## Bảng 4. Độ bền

| Điều kiện | F2 (chặt) | Che kín |
|---|---|---|
| Văn bản gốc | 0,889 | 90,2% |
| Văn bản dấu tổ hợp (NFD) | 0,889 | 90,2% |
| Văn bản không dấu | 0,672 | 75,0% |
| Không có chính sách phòng (bỏ nhãn tùy biến) | 0,861 | 86,8% |

Tệp .docx (12 tệp): 189 giá trị nhạy cảm khác nhau, sau khi che còn 12 giá trị xuất hiện nguyên văn trong tệp xuất (6,3%). Thời gian che trung bình 2,07 giây/tệp.

## Bảng 5. Tốc độ và tài nguyên

- Nạp mô hình: 8,8 giây; RAM tiến trình sau khi nạp: 2,7 GB; đỉnh trong cả buổi đo (gồm cả mô hình thứ hai): 4,1 GB.
- Trên bộ dữ liệu: trung bình 2,27 giây/tài liệu, lâu nhất 4,17 giây.

| Số từ | Số ký tự | Thời gian (giây) | Mili giây/từ |
|---|---|---|---|
| 250 | 1119 | 2,29 | 9,1 |
| 500 | 2362 | 3,31 | 6,6 |
| 1000 | 5061 | 5,39 | 5,4 |
| 2000 | 10076 | 12,82 | 6,4 |
| 5000 | 25267 | 31,11 | 6,2 |
| 10000 | 50416 | 70,18 | 7,0 |
