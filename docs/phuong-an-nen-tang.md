# Phương án Q15: ViGuard chạy ở đâu, web hay ứng dụng trên máy (07/12/2026)

> **Đã chốt 07/12/2026: Q15 = c (lai), giao diện g1 (trình duyệt) cho Vòng Loại.** Tài liệu tự xử lý trên máy trạm; máy chủ quản trị chỉ giữ tài khoản, chính sách, nhật ký số lượng. Vòng Loại chạy cùng một máy ở `127.0.0.1`; tách máy chủ quản trị và đóng gói tệp cài đặt ở Beta.

> **Đối chiếu 10/12:** đã có launcher `Mo-ViGuard.cmd` không build/pull/recreate, vẫn cần Docker; chưa phải app desktop độc lập. Chưa có quyết định đổi lịch Tauri Beta. Xem [phương án demo/desktop hiện hành](phuong-an-desktop-demo.md); các ước lượng tài nguyên bên dưới là bản 07/12, chưa gồm OCR mới.

## Câu hỏi

Trưởng nhóm muốn ViGuard được doanh nghiệp tin dùng để bảo vệ thông tin, và nghiêng về **ứng dụng chạy trực tiếp trên máy** thay vì web. Câu hỏi: kiến trúc nào bảo mật nhất mà vẫn quản trị được trong doanh nghiệp, và có kịp Vòng Loại (hồ sơ 11/12) không?

**Hạn chốt đề xuất: 08/12**, vì hai việc sắp bắt đầu phụ thuộc vào câu trả lời: VL06 (TV3 khởi tạo giao diện, hạn 08/12) và VL18 (đóng gói chạy ngoại tuyến, hạn 10/12). Báo cáo .docx cũng phải mô tả đúng kiến trúc trước 11/12.

## Tách hai câu hỏi thường bị gộp làm một

"Web hay ứng dụng" thật ra gồm hai câu hỏi độc lập:

1. **Nội dung tài liệu được xử lý ở đâu?** Trên chính máy nhân viên, hay gửi qua mạng nội bộ tới một máy chủ của công ty. Câu hỏi này **quyết định bảo mật**.
2. **Giao diện hiển thị bằng gì?** Trình duyệt, hay một cửa sổ ứng dụng riêng (.exe). Câu hỏi này chủ yếu ảnh hưởng **trải nghiệm và cảm nhận tin cậy**, ít ảnh hưởng bảo mật.

Một ứng dụng .exe vẫn có thể gửi tài liệu lên máy chủ. Ngược lại, giao diện mở trong trình duyệt vẫn có thể xử lý hoàn toàn trên máy, nếu backend chạy ở `127.0.0.1` của chính máy đó. Cấu hình demo Vòng Loại hiện tại chính là kiểu này.

## "Web" ở đây không phải dịch vụ đám mây

Thiết kế hiện tại **không** gửi dữ liệu ra Internet: máy chủ ViGuard đặt trong mạng nội bộ của doanh nghiệp, chạy không cần Internet (VL18). Điều doanh nghiệp e ngại nhất ở "ứng dụng web" là dữ liệu lên máy chủ của bên thứ ba. ViGuard không làm việc đó ở phương án nào dưới đây.

Rủi ro còn lại của web nội bộ:
- Tài liệu gốc **đi qua mạng LAN** tới máy chủ. Cần TLS (CK17), nếu không thì nghe lén được trong LAN.
- **Máy chủ ViGuard bị chiếm** thì kẻ tấn công thấy được tài liệu của **mọi nhân viên** đang gửi lên. Máy chủ thành mục tiêu giá trị cao. H2 giúp máy chủ không giữ giá trị gốc sau khi che, nhưng không giúp được tài liệu đang được xử lý.
- Phải tin quản trị viên máy chủ.

## Các phương án

| | Phương án | Nội dung tài liệu | Quản trị tập trung (tài khoản, chính sách, nhật ký) |
|---|---|---|---|
| a | **Web tập trung trong mạng nội bộ** (thiết kế hiện tại) | Gửi qua LAN tới máy chủ ViGuard | Có, trên máy chủ |
| b | **Ứng dụng trên máy, tự chạy độc lập** | Không rời máy | Không: mỗi máy tự giữ chính sách và nhật ký |
| c | **Lai: ứng dụng trên máy xử lý tài liệu, máy chủ quản trị trung tâm** | Không rời máy | Có: máy chủ chỉ giữ tài khoản, chính sách, nhật ký **số lượng** (không có nội dung) |
| d | Web tập trung, nhưng nhận diện chạy ngay trong trình duyệt | Không rời máy | Có |

### So sánh theo mối đe dọa

| Mối đe dọa | a. Web tập trung | b. Ứng dụng độc lập | c. Lai | d. Xử lý trong trình duyệt |
|---|---|---|---|---|
| Nghe lén trong LAN thấy tài liệu | Có, nếu chưa có TLS | Không | Không (chỉ chính sách và số lượng đi qua mạng) | Không |
| Một máy chủ bị chiếm lộ tài liệu của cả công ty | **Có** | Không có máy chủ | Không: máy chủ không bao giờ thấy nội dung | Không |
| Nhân viên tự sửa chính sách trên máy để lách | Không | **Có** (là quản trị viên máy mình) | Khó hơn: chính sách tải về có ký số từ máy chủ; vẫn không chặn được người là quản trị viên máy | Không |
| Nhân viên sửa hoặc xóa nhật ký kiểm toán | Không (nhật ký trên máy chủ, chuỗi HMAC) | **Có** (nhật ký nằm trên máy họ) | Không: nhật ký gửi lên máy chủ ngay | Không |
| Máy nhân viên nhiễm mã độc đọc được tài liệu | Có (tài liệu vốn đã ở trên máy) | Có | Có | Có |

Dòng cuối như nhau ở mọi phương án: tài liệu gốc vốn nằm trên máy nhân viên. Phương án b, c **không làm tăng** rủi ro ở điểm này.

### So sánh theo chi phí và khả năng làm

| | a. Web tập trung | b. Ứng dụng độc lập | c. Lai | d. Xử lý trong trình duyệt |
|---|---|---|---|---|
| Tài nguyên mỗi máy nhân viên | Chỉ cần trình duyệt | Mô hình GLiNER 1,1 GB + Python + torch: ước lượng 2–3 GB đĩa, khoảng 2 GB RAM; nạp mô hình 6–14 s mỗi lần mở | Như b | Trình duyệt phải tải 1,1 GB mô hình |
| Cập nhật mô hình, regex, bản vá | Một chỗ | Từng máy | Phần mềm từng máy; chính sách tự đồng bộ từ máy chủ | Một chỗ |
| Chính sách phòng ban (VL13), đăng nhập (VL15) đã làm | Dùng nguyên | Phải bỏ hoặc làm lại dạng cục bộ | Dùng nguyên ở máy chủ, thêm API cho máy trạm tải chính sách | Dùng nguyên |
| Nhận diện bằng mô hình | Có | Có | Có | **Không khả thi**: GLiNER + torch không chạy được trong trình duyệt ở quy mô này |
| Kịp Vòng Loại | Có (đang làm) | Phải làm lại phần quản trị | Có, nếu Vòng Loại chạy dạng "máy chủ và máy trạm cùng một máy" (như demo hiện tại) | Không |

## Giao diện: trình duyệt hay cửa sổ ứng dụng

Áp dụng khi chọn b hoặc c. Phần xử lý vẫn là engine và backend Python đã có; chỉ khác cách hiển thị.

| | Cách | Ưu điểm | Nhược điểm |
|---|---|---|---|
| g1 | Mở giao diện React trong trình duyệt, gọi backend ở `127.0.0.1` của chính máy đó | Không tốn thêm công; giống cấu hình demo hiện tại | Người dùng thấy "một trang web", dễ tưởng dữ liệu lên mạng; cổng localhost mà không có kiểm soát thì ứng dụng khác trên máy cũng gọi được |
| g2 | **pywebview** (BSD): Python mở một cửa sổ riêng hiển thị giao diện React | Cửa sổ ứng dụng thật; cùng ngôn ngữ với backend; đóng gói một lần | Đóng gói Python + torch thành tệp cài đặt nặng |
| g3 | **Tauri** (MIT/Apache): vỏ ứng dụng nhẹ bọc giao diện React, backend Python chạy kèm | Tệp cài đặt .msi chuyên nghiệp, có ký số, tự cập nhật; vỏ nhẹ | Thêm Rust vào chuỗi công cụ; nhiều việc hơn g2 |
| g4 | Electron | Phổ biến | Nặng (kèm cả Chromium), bề mặt tấn công lớn |
| g5 | Viết lại giao diện bằng PySide6/Qt | Hoàn toàn bản địa | Phải viết lại toàn bộ giao diện; TV3 đang chuẩn bị làm React |

Giao diện React (VL06, VL11, VL16, VL17) dùng lại được ở g1, g2, g3, g4. **TV3 bắt đầu VL06 bằng React không bị phí công** dù chọn phương án nào, trừ g5.

## Điều làm doanh nghiệp tin, không phụ thuộc web hay ứng dụng

- Chạy hoàn toàn trong công ty, **không gửi gì ra Internet**, không thu thập số liệu sử dụng (telemetry).
- **Không giữ giá trị gốc** sau khi che (H2, đã làm).
- Nhật ký kiểm toán chống sửa (chuỗi HMAC, đã làm), chỉ ghi số lượng, không ghi nội dung.
- Mã nguồn kiểm tra được (C3: công khai repo), thư viện ghim phiên bản, danh sách thành phần phần mềm (SBOM).
- Tệp cài đặt **có ký số** (với b, c): người dùng biết phần mềm không bị sửa.
- Mã hóa đường truyền nội bộ (TLS, CK17) cho mọi kết nối qua mạng.

## Đề xuất: c (lai), làm theo hai bước

**Vì sao không chọn b (ứng dụng độc lập hoàn toàn):** trực giác "tài liệu không rời máy" của trưởng nhóm là đúng và c giữ được điều đó. Nhưng b bỏ mất thứ doanh nghiệp cần nhất để tin một công cụ bảo mật: **kiểm soát tập trung**. Ở b, chính sách phòng ban và nhật ký kiểm toán nằm trên máy nhân viên, nên chính nhân viên sửa được. Quản trị viên không biết ai đã che gì, không áp chính sách chung được. Phần VL13, VL15 đã làm cũng phải bỏ.

**Vì sao không giữ a:** máy chủ tập trung thấy tài liệu của cả công ty nên là mục tiêu giá trị cao. Với một sản phẩm bán cho doanh nghiệp bằng lời hứa bảo mật, "tài liệu không bao giờ rời máy bạn" là thông điệp mạnh hơn hẳn.

**Bước 1, Vòng Loại (không đổi lịch):**
- Engine, backend và giao diện chạy **trên cùng một máy** ở `127.0.0.1`, đúng cấu hình demo hiện tại. Đây chính là "máy trạm và máy chủ quản trị cùng một máy".
- Giao diện: **g1** (trình duyệt) cho kịp. Nếu còn thời gian sau VL18 thì thêm **g2** (pywebview) để demo có cửa sổ ứng dụng riêng.
- Hồ sơ trình bày kiến trúc lai: tài liệu không rời máy, máy chủ chỉ giữ chính sách và nhật ký số lượng.

**Bước 2, Beta và Chung kết:**
- Tách máy chủ quản trị (tài khoản, chính sách, nhật ký) khỏi phần máy trạm (engine, che, xuất tệp).
- Máy trạm tải chính sách có ký số, gửi nhật ký số lượng lên máy chủ qua TLS.
- Đóng gói tệp cài đặt bằng **g3** (Tauri) hoặc g2, có ký số.
- Thay việc "Docker Compose cho cả hệ thống" (VL18) bằng: Docker cho máy chủ quản trị, tệp cài đặt cho máy trạm.

## Ảnh hưởng nếu chọn c

| Mục | Thay đổi |
|---|---|
| VL06, VL11, VL16, VL17 (TV3) | Không đổi: vẫn làm React |
| VL18 | Vòng Loại vẫn Docker Compose một máy; ghi rõ đây là bản "cùng một máy" |
| CK17 (Caddy TLS) | Vẫn cần, cho kết nối máy trạm ↔ máy chủ quản trị |
| Việc mới ở Beta | API cho máy trạm tải chính sách (ký số) và gửi nhật ký; đóng gói, ký số tệp cài đặt |
| Báo cáo .docx, trang kiến trúc | Vẽ lại kiến trúc thành máy trạm + máy chủ quản trị (cùng đợt sửa theo Q14) |
| Tài nguyên mỗi máy trạm | Ghi vào yêu cầu hệ thống: ước lượng 2–3 GB đĩa, khoảng 2 GB RAM; cần đo lại ở CK19 (ONNX INT8 sẽ giảm) |

**Đã chốt:** Q15 c, g1 (07/12/2026).
