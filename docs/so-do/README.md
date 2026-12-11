# Sơ đồ kiến trúc và luồng người dùng

Dựng từ mã nguồn hiện tại (không chứa tài liệu thật). Cập nhật 11/12/2026.

| Ảnh | Nội dung |
|---|---|
| [kien-truc.png](kien-truc.png) | Kiến trúc hệ thống: máy người dùng → nginx → FastAPI → engine → tài nguyên, kèm PostgreSQL, bí mật, lớp 2 (tùy chọn), hướng phát triển |
| [luong-tai-lieu.png](luong-tai-lieu.png) | Một tài liệu đi qua 8 bước (5b là lớp 2) |
| [luong-nhan-vien.png](luong-nhan-vien.png) | Luồng người dùng: nhân viên quét, duyệt, che, tải tài liệu |
| [luong-quan-tri.png](luong-quan-tri.png) | Luồng người dùng: quản trị chính sách soạn nháp, quét thử, áp dụng |
| [tong-quan-gon.png](tong-quan-gon.png) | Bản gọn cho slide |

Bản tương tác trên claude.ai (canvas Design): https://claude.ai/artifact/DLa6j3P5zZDu6kDDVWXsLm

## Dựng lại

```
python scripts/ve_so_do.py
```

- `html/*.html`: bản tĩnh; chụp ra PNG bằng Edge/Chrome không giao diện, ví dụ
  `msedge --headless=new --hide-scrollbars --window-size=2012,1620 --screenshot=kien-truc.png file:///.../html/Main.html`
- `canvas/project/*.dc.html` và `canvas.json`: bản để đăng lên canvas claude.ai.

Khi mã đổi (thêm module, endpoint, tệp compose), sửa nội dung thẻ trong `scripts/ve_so_do.py` rồi dựng lại; mũi tên được tính theo tọa độ thẻ nên không phải vẽ tay.
