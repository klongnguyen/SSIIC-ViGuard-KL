# Kế hoạch phát triển model đọc tài liệu nâng cao

> Trưởng nhóm chốt 10/12/2026: đưa các model nâng cao vào kế hoạch phát triển, không tích hợp vào bản cơ sở Vòng Loại.
> Bộ cơ sở: PyMuPDF, PaddleOCR, openpyxl E1 và engine PII hiện có. Đây là kế hoạch, chưa nghiệm thu model nào bên dưới.

| Nhánh | Mục tiêu | Điều kiện trước tích hợp | Đầu ra cần có |
|---|---|---|---|
| Granite-Docling-258M | Thứ tự đọc, cấu trúc bảng/nhiều cột; cấp ngữ cảnh tốt hơn cho PII | Chạy cục bộ trong Docling; kiểm tra tiếng Việt, số định danh, vị trí DocTags; không dùng Markdown làm căn cứ tọa độ duy nhất | So sánh end-to-end với Paddle cơ sở, vùng nguồn đúng và tài nguyên đo thực tế |
| Surya | Bố cục, bảng và OCR cho trang khó | Môi trường/backend riêng, kiểm tra tokenizer/dấu; đối chiếu giấy phép trọng số với phạm vi triển khai | Chứng minh lợi ích PII/định vị thay vì chỉ chất lượng đọc trang |
| Vintern-1B-v3_5 | Nghiên cứu hiểu tài liệu tiếng Việt, chữ viết tay và trích xuất ngữ nghĩa | Nhánh phi thương mại theo model card hiện hành; kiểm tra mã remote, revision/hash và khả năng định vị; không dùng kết quả sinh để tự sửa số nguồn | Báo cáo bỏ sót/sinh sai/tọa độ; không đưa vào gói thương mại nếu chưa có quyền phù hợp |
| Paddle tiếng Việt đầy đủ ký tự | Sửa hạn chế mất dấu của recognizer Latin đã quan sát | Checkpoint có bộ ký tự đầy đủ và trọng số tương thích; không tự thay từ điển vào model đã huấn luyện với lớp đầu ra khác | Ca kiểm tra dấu tiếng Việt, họ tên/địa chỉ/định danh; kiểm định riêng trước đổi mặc định |

Nguồn: [Granite-Docling](https://huggingface.co/ibm-granite/granite-docling-258M),
[Surya](https://github.com/datalab-to/surya), [MODEL_LICENSE Surya](https://github.com/datalab-to/surya/blob/master/MODEL_LICENSE),
[Vintern](https://huggingface.co/5CD-AI/Vintern-1B-v3_5).

## Trình tự

1. Beta: hoàn thiện kiểm thử PDF/OCR cơ sở, thêm tập phát triển độc lập và dữ liệu tổng hợp có tọa độ. Ưu tiên checkpoint OCR hỗ trợ đủ dấu, vì thiếu ký tự có thể xảy ra ngay cả khi confidence cao.
2. Sau bộ cơ sở: so sánh Granite và Surya trên cùng bộ phát triển; chỉ chọn ứng viên vượt điều kiện chất lượng/chi phí và giấy phép. Không bắt buộc cài cả hai.
3. Chung kết hoặc nhánh nghiên cứu: thử Vintern nếu có phần cứng và điều kiện sử dụng phù hợp; có thể loại nếu không ánh xạ được nội dung về nguồn.

Mỗi đợt ghi revision/hash, phần cứng, CER/WER, recall/F2 PII end-to-end, độ phủ vùng che, thời gian/RAM/VRAM,
lỗi sinh/bỏ nội dung, số lần sửa tay. Tách phát triển/kiểm tra theo nguồn/mẫu, không dùng holdout chưa duyệt hoặc tài liệu thực bị cấm.
Chỉ đổi backend mặc định sau đánh giá và duyệt mã; giữ khả năng quay về bộ cơ sở. Không cam kết lịch khi chưa đo khả thi.
