# Demo không build và hướng desktop ViGuard

> Cập nhật 10/12/2026 sau khi trưởng nhóm lo ngại thời gian build khi trình diễn.
> Q15 trước đó đã chốt kiến trúc lai, trình duyệt cho Vòng Loại; desktop/tách quản trị ở Beta.
> Chưa có quyết định mới về chuyển lịch desktop lên trước Vòng Loại.

## 1. Phân biệt ba loại thời gian

| Việc | Khi nào thực hiện | Có cần làm trước mặt hội đồng? |
|---|---|---|
| Build/cài thư viện/đóng gói | Máy phát triển, khi chuẩn bị phiên bản mới | Không; làm trước, đem bản đã kiểm tra tới demo |
| Khởi động dịch vụ và nạp model | Sau khi mở máy/ứng dụng hoặc khi tiến trình đã tắt | Có thể chuẩn bị trước lượt trình bày; chưa đo thời gian khởi động nguội |
| Nhận diện/che từng tệp | Khi người dùng quét/xuất | Có; cần đo và chọn tài liệu demo phù hợp |

Lần build vừa rồi bổ sung model runtime OCR, thư viện Linux và image mới, không phải mỗi lần dùng ViGuard đều cần build.
Desktop cũng cần build bản phát hành trước; đổi giao diện desktop không tự giảm thời gian nạp model hoặc suy luận.
OCR hiện tạo worker theo trang nên còn chi phí nạp lặp; cải thiện bằng worker có vòng đời dài và quota là việc riêng cần kiểm thử.

## 2. Cách dùng ngay cho Vòng Loại

- Nhấp đúp `Mo-ViGuard.cmd` ở thư mục repo. Launcher tìm Docker, chờ engine nếu cần, dùng image đã có, chờ health và mở giao diện.
- Lệnh dùng `--no-build --no-recreate --pull never`, không cài thư viện/model, cập nhật mã hoặc thay container đang chạy khi mở. Thiếu image thì báo lỗi để chuẩn bị trước; cập nhật phiên bản là bước triển khai riêng.
- Có Edge thì mở chế độ cửa sổ app; nếu không có thì mở trình duyệt mặc định. **Đây là launcher demo còn dùng Docker, chưa phải bản desktop độc lập.**
- Giữ nguyên PostgreSQL, tài khoản, model và tài liệu nguồn; không có thao tác xóa volume hoặc reset mật khẩu.
- Chuẩn bị trước buổi thi: kiểm tra đúng phiên bản, model có sẵn, tắt mạng thử, mở sẵn ứng dụng và quét thử dữ liệu giả đã duyệt. Không coi checklist là bằng chứng đã tổng duyệt VL21.

Kiểm tra launcher mà không mở cửa sổ:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/mo_demo.ps1 -KhongMoCuaSo
```

Nguồn về các cờ `--no-build`, `--pull never`, `--wait`: [Docker Compose up](https://docs.docker.com/reference/cli/docker/compose/up/).

## 3. Các lựa chọn desktop

| Mã | Cách làm | Lợi ích | Giới hạn |
|---|---|---|---|
| **D0 — trước mắt đề xuất** | Launcher không build + cửa sổ Edge app | Dùng được bản đã kiểm tra, ít thay đổi sát Vòng Loại | Vẫn cần Docker trên máy demo |
| D1 | Tauri bọc web, vẫn gọi cụm Docker hiện tại | Có cửa sổ/icon/cài đặt riêng | Vẫn phụ thuộc Docker; chưa đạt mục tiêu bỏ Docker trên máy trạm |
| **D2 — desktop đích đến** | Tauri + React hiện có + Python backend/worker đi kèm | Người dùng cài và mở app; máy trạm không cần Docker/Python cài riêng | Phải đóng gói runtime/AI, quản lý tiến trình, bảo vệ IPC và kiểm tra trên Windows sạch |

Tauri hỗ trợ chạy binary đi kèm và tạo bộ cài Windows; việc gói Python/GLiNER/Paddle vẫn phải thực hiện riêng.
Nguồn: [sidecar](https://v2.tauri.app/develop/sidecar/), [Windows installer](https://v2.tauri.app/distribute/windows-installer/).

## 4. Phạm vi D2 cần thực hiện

1. Dùng lại React; thêm vỏ Tauri, màn hình khởi động và báo model sẵn sàng.
2. Gói Python/backend và worker OCR riêng, kèm model đã ghim; chạy từ thư mục cài đặt, không tải/cài khi mở app.
3. Tài liệu ở máy trạm; tiến trình chỉ nghe loopback hoặc IPC riêng, xác thực giữa app và backend, giới hạn tiến trình và dọn RAM khi đóng.
4. Theo Q15, Docker/PostgreSQL có thể ở máy chủ quản trị cho tài khoản/chính sách/audit. Phải tách API quản trị khỏi API xử lý tệp; không chỉ bỏ PostgreSQL rồi mất đăng nhập/chính sách/audit.
5. Muốn demo desktop hoàn toàn không có máy chủ thì cần chốt chế độ quản trị cục bộ/cache chính sách và cách đăng nhập ngoại tuyến riêng; không tự thay đổi dữ liệu hay bỏ xác thực.
6. Kiểm tra cài–mở–đóng–mở lại trên Windows sạch, WebView2, hoạt động không mạng, CPU/RAM, giấy phép, bộ cài và nâng cấp. Ký số là giai đoạn phân phối, chưa có chứng thư trong dự án.

Khuyến nghị: giữ D0 cho Vòng Loại, thực hiện D2 ở Beta như Q15. Nếu trưởng nhóm đổi ưu tiên sang D2 ngay,
ghi lại thay đổi lịch/phạm vi và triển khai từng mốc; không cam kết tệp cài hoàn chỉnh chỉ bằng một lần bọc web.
