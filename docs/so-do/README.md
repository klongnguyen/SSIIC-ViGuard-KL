# Sơ đồ kiến trúc và luồng người dùng

Dựng từ mã nguồn và đặc tả (không chứa tài liệu thật). Cập nhật 11/12/2026.

Có hai bộ sơ đồ:

- **Kiến trúc nhận diện lai (Q17)**: **kiến trúc chính thức**. Trưởng nhóm chốt ngày 11/12/2026 và quyết định triển khai hoàn toàn; đang chuẩn bị, chưa viết mã (CK07a–CK07g). Thẻ màu hồng là phần mới hoặc đổi vai trò; thẻ màu khác đã có trong mã. Sơ đồ kiến trúc hệ thống chỉ ghi tiêu đề thành phần, không ghi chú thích chi tiết hay tên tệp mã. Đặc tả: [`../phuong-an-lai-openmed-gliner.md`](../phuong-an-lai-openmed-gliner.md).
- **Trước Q17** (mã hiện tại, commit `0c71564`): luật + GLiNER tự che, OpenMed chỉ gợi ý ở lớp 2 (mặc định tắt). Ảnh nằm trong [`truoc-q17/`](truoc-q17/), giữ để đối chiếu cho tới khi kiến trúc lai thay xong (CK07f).

## Kiến trúc nhận diện lai (Q17, kiến trúc chính thức, đang triển khai)

| Ảnh | Nội dung |
|---|---|
| [lai-kien-truc.png](lai-kien-truc.png) | Kiến trúc hệ thống: ba nguồn nhận diện (luật, GLiNER, OpenMed) → Fusion → bộ luật ViGuard → định tuyến, cùng API, CSDL, tài nguyên, hướng phát triển |
| [lai-luong-tai-lieu.png](lai-luong-tai-lieu.png) | Một tài liệu đi qua 10 bước |
| [lai-fusion-bo-luat.png](lai-fusion-bo-luat.png) | Chi tiết Fusion và bộ luật: 4 trường hợp khi hai mô hình cùng ra kết quả, 6 tiêu chí chọn, 3 đường định tuyến |
| [lai-luong-nhan-vien.png](lai-luong-nhan-vien.png) | Luồng người dùng: nhân viên quét, duyệt (phần tự che kèm nguồn, mục gắn cờ, cần duyệt), che, tải |
| [lai-tong-quan-gon.png](lai-tong-quan-gon.png) | Bản gọn cho slide |

Luồng quản trị chính sách không đổi theo kiến trúc lai: dùng [luong-quan-tri.png](luong-quan-tri.png).

## Trước Q17 (mã hiện tại, commit `0c71564`, sẽ được thay)

| Ảnh | Nội dung |
|---|---|
| [truoc-q17/kien-truc.png](truoc-q17/kien-truc.png) | Kiến trúc hệ thống: máy người dùng → nginx → FastAPI → engine → tài nguyên, kèm PostgreSQL, bí mật, lớp 2 (tùy chọn), hướng phát triển |
| [truoc-q17/luong-tai-lieu.png](truoc-q17/luong-tai-lieu.png) | Một tài liệu đi qua 8 bước (5b là lớp 2) |
| [truoc-q17/luong-nhan-vien.png](truoc-q17/luong-nhan-vien.png) | Luồng người dùng: nhân viên quét, duyệt, che, tải tài liệu |
| [luong-quan-tri.png](luong-quan-tri.png) | Luồng người dùng: quản trị chính sách soạn nháp, quét thử, áp dụng (giữ ở thư mục chính vì không đổi theo Q17) |
| [truoc-q17/tong-quan-gon.png](truoc-q17/tong-quan-gon.png) | Bản gọn cho slide |

Bản tương tác trên claude.ai (canvas Design, đủ 10 sơ đồ): https://claude.ai/artifact/DLa6j3P5zZDu6kDDVWXsLm

## Dựng lại

```
python scripts/ve_so_do.py
```

- `html/*.html`: bản tĩnh; chụp ra PNG bằng Edge/Chrome không giao diện, ví dụ
  `msedge --headless=new --hide-scrollbars --window-size=2012,1230 --screenshot=lai-kien-truc.png file:///.../html/LaiMain.html`.
  Kích thước từng sơ đồ nằm trong `canvas/project/canvas.json`. Tệp HTML của sơ đồ lai có tiền tố `Lai`; ảnh của sơ đồ trước Q17 chụp vào `truoc-q17/`.
- `canvas/project/*.dc.html` và `canvas.json`: bản để đăng lên canvas claude.ai.

Khi mã đổi (thêm module, endpoint, tệp compose), sửa nội dung thẻ trong `scripts/ve_so_do.py` rồi dựng lại; mũi tên được tính theo tọa độ thẻ nên không phải vẽ tay. Script in `CẢNH BÁO` nếu chữ tràn thẻ hoặc thẻ chồng nhau.
