# Tiến độ ViGuard (cập nhật 09/12/2026)

Đây là tiến độ hiện hành, đối chiếu với mã nguồn, lịch sử Git và kiểm thử ngày 09/12. Bảng việc chi tiết ở [kế hoạch triển khai](ke-hoach-trien-khai.md); lịch sử ở [nhật ký thay đổi](nhat-ky-thay-doi.md). [Phương án đợt 2](phuong-an-can-chot-dot-2.md) ghi trạng thái ngày 06/12, không dùng để đọc tiến độ hiện tại.

## Trạng thái mã nguồn và kiểm thử

- GitHub đã được kiểm tra ngày 09/12: `dev` ở `3e4302c`, `main` ở `37aed65`. Hai nhánh có cùng nội dung sau PR #13 hoàn tác PR #12. Hướng dẫn đo lường trên `feat/huong-dan-do-luong` chưa có trong hai nhánh này.
- Đợt cập nhật hiện tại nằm trên `fix/docx-hop-chu-trung`, tách từ `dev`: sửa hộp chữ Word bị đọc hai lần, Q16 = b, tập giữ riêng, tài liệu nghiên cứu và tiến độ. Chưa gộp vào `dev`/`main`.
- `sh scripts/kiem_thu.sh` ngày 09/12: **engine 170 qua, 1 bỏ qua; eval 5 qua; backend 90 qua, 3 bỏ qua; web TypeScript sạch, 6 test qua**. Các ca bỏ qua cần GLiNER thật hoặc PostgreSQL thử; lần này không xác nhận lại hai phần đó hay demo trên trình duyệt.
- Image Docker đang chạy **chưa build lại** với sửa hộp chữ Word và Q16. Chưa tổng duyệt toàn cụm khi tắt Wi-Fi.

## Vòng Loại

15/21 việc đã có triển khai gộp vào `dev` và kiểm chứng chức năng. VL18 đã có cụm Docker nhưng còn kiểm tra ngoại tuyến toàn cụm; 5 việc khác đang làm hoặc chưa xác nhận hoàn tất. Chỉ tính hoàn tất theo tiêu chí của [CONTRIBUTING.md](../CONTRIBUTING.md), không tính một bản nháp hay việc đã viết code là xong toàn bộ.

| Nhóm | Việc đã có |
|---|---|
| Thiết kế và dữ liệu | VL02 (ERD, API), VL03 (12 tài liệu giả, 204 thực thể) |
| Lõi và CSDL | VL05, VL07, VL09, VL10 |
| Giao diện | VL06, VL11, VL16, VL17 |
| Tính năng | VL12 (quét → duyệt → che → xuất), VL13 (chính sách), VL14 (.docx), VL15 (đăng nhập, nhật ký) |
| Đánh giá | VL19: lần đo 1; số liệu chính thức giữ nguyên |

| Việc còn lại | Trạng thái thực tế | Mốc theo kế hoạch |
|---|---|---|
| VL01: so sánh mô hình | Đã đo hai mô hình GLiNER và các cấu hình trên VL03; NlpHUST/underthesea chưa đo đầy đủ | 10/12 |
| VL04: chốt đề tài với GVHD, quy định dùng AI (C2) | Đã có đề cương; chưa có xác nhận GVHD hoặc kết luận C2 trong ngữ cảnh | Cần trưởng nhóm xác nhận |
| VL08: đăng ký dự thi | Chưa có xác nhận đã nộp; hạn trong kế hoạch đã qua | 08/12, 23:59 |
| VL18: triển khai ngoại tuyến | Có db + api + web; cần build lại image hiện hành và thử toàn cụm khi tắt Wi-Fi cùng VL21 | 10–11/12 |
| VL20: hồ sơ Vòng Loại | Có báo cáo đề xuất v2, tờ giới thiệu, tài liệu nghiên cứu; chưa hoàn tất báo cáo ngắn, slide, video dự phòng | 11/12 |
| VL21: tổng duyệt | Có kịch bản tự động đã chạy trước đây; chưa tổng duyệt khi tắt Wi-Fi | 11/12 |

## Q16 và dữ liệu đánh giá

- **Q16 = b đã triển khai trên nhánh công việc:** nhận số hộ chiếu, BHXH, BHYT theo nhãn cùng dòng/dòng trước; theo cột bảng chữ `|`/tab, gồm cả STK, CMND. Có 27 test mới; backend, web, OpenAPI và hướng dẫn gán nhãn đã cập nhật.
- **Giới hạn Word:** luật cột chưa đọc cấu trúc bảng `.docx`; hiện chỉ dùng được nhãn và giá trị ở hai dòng liền nhau. Đề xuất xử lý đầy đủ ở Chung kết, chưa triển khai.
- **VL03:** giữ số liệu lần đo 1: F2 0,889 (KTC 95% 0,83–0,93), che kín 90,2%; xem [kết quả đánh giá](ket-qua-danh-gia.md). Lần đồng bộ này không đo lại để thay số chính thức.
- **Tập giữ riêng:** 20 tài liệu giả, **448 thực thể**; chờ trưởng nhóm duyệt tại `eval/giu_rieng/duyet.html`. Kiểm tra cấu trúc nhãn ngày 09/12: đúng số đếm, không có lỗi vị trí. Không chạy bộ nhận diện trong lần kiểm tra này.
- **Giới hạn tính độc lập:** Claude đã chạy module Q16 trên tập giữ riêng trước khi duyệt; ý tưởng theo cột có tham khảo bảng D3. Kết quả STK/CMND ở A5, C4, D3 và HO_CHIEU/BHXH không coi là độc lập. Chi tiết trong [README tập giữ riêng](../eval/giu_rieng/README.md) và [nhật ký nhãn](../eval/nhat-ky-nhan.md).
- HO_CHIEU 1, BHXH 3, BHYT 0: chỉ báo số đếm, chưa đủ tính chỉ số theo loại. Cần tài liệu có bảng do người độc lập soạn nếu muốn đánh giá sạch phần này.

## Việc tiếp theo và quyết định còn mở

Trưởng nhóm tiếp tục phụ trách Vòng Loại với công cụ AI hỗ trợ theo phân công đã chốt 07/12. TV2 còn cần duyệt các phần backend; dữ liệu bổ sung độc lập có thể giao TV3, chưa coi là đã giao hoặc đã hoàn thành.

1. Trưởng nhóm xác nhận VL08, làm việc với GVHD về VL04/C2; duyệt nhãn tập giữ riêng và các biểu mẫu nguồn còn thiếu.
2. Build lại image hiện hành; tổng duyệt VL21 ngoại tuyến; hoàn tất VL20. Chưa thực hiện build Docker trong đợt cập nhật Git này.
3. Chốt X/P/T trong [phương án PDF/Excel](phuong-an-pdf-excel.md), C3 (công khai repo), C5/Q13 (NER tiếng Việt), C7 (ngày Beta); quét lỗ hổng thư viện theo Q11 trước khi nộp hồ sơ.
4. Chuẩn bị tập bảng độc lập; chỉ đo sau khi nhãn được duyệt và mã đo được chốt. Không sửa engine theo lỗi trên tập giữ riêng rồi gọi đó là kết quả độc lập.

Chung kết chưa được nghiệm thu trọn việc nào trong CK01–CK23. Nhật ký HMAC của CK09 và chính sách phòng ban cơ bản của CK13 đã làm sớm ở Vòng Loại; phần còn lại theo [kế hoạch](ke-hoach-trien-khai.md). Khôi phục, tiện ích Chrome và Gateway vẫn để sau che–xuất theo Q14.
