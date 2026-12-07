# extension – Tiện ích Chrome ViGuard (M8, TV3)

Việc CK08, Vòng Chung kết. Ở Vòng Loại chỉ trình bày như hướng phát triển (Q14, `docs/phuong-an-huong-a.md`).
Cần bật lại khôi phục ở backend trước (điểm H2).

- Manifest V3.
- Bắt sự kiện dán (Ctrl+V) trên ChatGPT, Gemini; gọi `POST /api/anonymize` rồi thay nội dung ô nhập bằng văn bản đã ẩn danh.
- Khi trang hiển thị câu trả lời, gọi `POST /api/restore` với `session_id` để hiển thị lại giá trị gốc cho người dùng.
- Gọi backend qua HTTPS nội bộ, dùng token của người dùng đã đăng nhập.
- Lưu `session_id` trong bộ nhớ của tab, không lưu bảng ánh xạ ở trình duyệt.

Lưu ý: giao diện các trang AI thay đổi thường xuyên, nên tách phần chọn phần tử (selector) cho từng trang ra một tệp cấu hình riêng.
