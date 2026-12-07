# web – Giao diện ViGuard (M7, TV3)

Khởi tạo ở việc VL06:

```bash
npm create vite@latest . -- --template react-ts
npm install
npm install -D tailwindcss
npm run dev   # http://localhost:5173, backend đã mở CORS cho địa chỉ này
```

Màn hình cần có:

| Việc | Màn hình |
|---|---|
| VL06 | Khung, định tuyến, đăng nhập |
| VL11 | Quét: dán văn bản hoặc tải .docx, tô sáng theo loại, bỏ chọn thực thể bắt dư |
| VL16 | Quản trị chính sách: thêm, sửa, bật/tắt nhãn |
| VL17, CK18 | Màn hình so sánh: văn bản gốc (tô sáng) và bản đã che, nút sao chép/tải về. Cột kết quả khôi phục chỉ thêm nếu làm CK08 (Q14) |
| CK14 | Dashboard kiểm toán theo phòng ban |

Chỉ gọi API theo `docs/openapi.yaml`; không truy cập CSDL trực tiếp.
