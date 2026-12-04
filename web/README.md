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
| VL17, CK18 | Màn hình 3 cột: văn bản gốc, gói tin gửi đi, kết quả khôi phục |
| CK14 | Dashboard kiểm toán theo phòng ban |

Chỉ gọi API theo `docs/openapi.yaml`; không truy cập CSDL trực tiếp.
