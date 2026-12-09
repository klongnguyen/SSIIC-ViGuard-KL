# Phương án: nhận tệp Excel (.xlsx) và PDF

> Soạn 08/12/2026. **Bản lưu lịch sử; dùng [phương án cập nhật 09/12/2026](phuong-an-nang-cap-pdf-excel-20261209.md) để lựa chọn.**
> Bản mới sửa các nhận định về số 0 đầu/định dạng `@`, công thức và bộ đệm, giới hạn an toàn của PDF ảnh,
> nghĩa vụ giấy phép và lịch triển khai. Các khẳng định tuyệt đối, ước lượng và khuyến nghị ở bản cũ dưới đây không còn là căn cứ triển khai.
> Hiện tại `/api/files` chỉ nhận .docx (trả 415 với loại khác). Bảng `audit_logs` đã có sẵn loại nguồn `xlsx`, `pdf`.

Nguyên tắc giữ nguyên như .docx (VL14, Q14, H3): **che trên máy, không ghi tệp tạm, không giữ giá trị gốc;
chỗ nào chưa che an toàn được thì từ chối, không xuất bản che thiếu.** Loại tệp xác định bằng nội dung
(chữ ký zip + `xl/workbook.xml`, đầu `%PDF-`), không tin đuôi tệp.

---

## 1. Excel (.xlsx)

.xlsx cũng là gói OOXML (zip + XML) như .docx, nên dùng lại được phần lớn `docx_mask.py`: kiểm tra zip
(bom zip, tên `../`), chặn DOCTYPE, xóa siêu dữ liệu, cơ chế "đơn vị chữ → vị trí → thay".

**Chỗ chứa dữ liệu cần che trong .xlsx** (đây là chỗ dễ sót nhất):

| Chỗ | Ghi chú |
|---|---|
| `xl/sharedStrings.xml` | phần lớn chữ trong ô |
| Ô chữ trực tiếp (`inlineStr`), công thức (`<f>`) | công thức có thể chứa chuỗi, ví dụ `="Gọi "&"0912…"` |
| **Ô số** | SĐT, CCCD, STK hay bị lưu dạng **số** (`<v>912345678</v>`, mất số 0 đầu). Phải quét cả ô số, khôi phục số 0 theo định dạng ô `@`/`0000000000` |
| Tên trang tính, tên vùng (`definedNames`), đầu/chân trang in | |
| Bình luận, ghi chú (`comments*.xml`, `threadedComments`, `persons`) | tên người bình luận |
| **Bộ đệm PivotTable** (`pivotCacheRecords`) | **bản sao toàn bộ dữ liệu nguồn**, xóa ô gốc vẫn còn ở đây |
| Bộ đệm biểu đồ (`c:strCache`, `c:numCache`) | bản sao giá trị ô |
| Liên kết ngoài (`externalLinks`), kết nối dữ liệu, truy vấn | đường dẫn máy, chuỗi kết nối có mật khẩu |
| Danh sách xác thực dữ liệu, bộ lọc, hàng/cột/trang **ẩn** | ẩn vẫn phải che |

### Phương án X

| | Cách làm | Ưu | Nhược |
|---|---|---|---|
| **X1** | Đọc thẳng XML bằng `lxml` (như .docx), mỗi ô là một đơn vị; **từ chối** pivot, biểu đồ, liên kết ngoài, macro, nhúng; công thức đổi thành giá trị (bỏ `<f>`, giữ kết quả đã che) kèm cảnh báo | Giữ nguyên định dạng, độ rộng cột, nhiều trang; kiểm soát từng phần như .docx; không thêm thư viện | Nhiều việc nhất (~1–1,5 ngày); công thức bị mất |
| X2 | Như X1 nhưng **xóa** bộ đệm pivot/biểu đồ (Excel dựng lại khi làm mới) thay vì từ chối | Nhận được nhiều tệp thật hơn | Pivot/biểu đồ có thể hỏng hiển thị; phải hiểu kỹ từng phần, dễ sót |
| X3 | `openpyxl` (MIT) đọc rồi ghi tệp mới | Nhanh làm (~0,5 ngày); phần lạ tự bị bỏ | Mất hình, biểu đồ, một phần định dạng; **không đọc bình luận luồng, đầu/chân trang đầy đủ**; khó chứng minh không sót |
| X4 | Chỉ xuất **CSV/văn bản** đã che, không xuất .xlsx | Đơn giản, an toàn nhất | Người dùng mất định dạng, nhiều trang thành nhiều tệp |

**Đề xuất: X1** (an toàn trước, cùng cách với .docx nên dễ thuyết trình), mở rộng sang X2 ở Beta nếu tệp
thật hay có pivot. Từ chối luôn .xls (định dạng nhị phân cũ) và .xlsm (macro), hướng dẫn lưu lại thành .xlsx.

Bản xem trước trên web: mỗi ô một dòng dạng `Trang1!B3: 0912 345 678`, để tô sáng và bỏ chọn như .docx.

---

## 2. PDF

PDF khó hơn hẳn vì PDF không lưu "chữ" mà lưu lệnh vẽ ký tự lên trang. Hai rủi ro lớn:

1. **Che giả:** vẽ ô đen đè lên chữ nhưng chữ vẫn nằm bên dưới, chọn/sao chép là ra (lỗi kinh điển ở
   nhiều vụ lộ tài liệu). Che thật nghĩa là xóa chữ khỏi dòng lệnh của trang.
2. **Chỗ ẩn:** siêu dữ liệu, XMP, ô biểu mẫu (AcroForm), chú thích, tệp đính kèm, JavaScript, đánh dấu
   trang, **bản cũ còn lại do lưu nối tiếp** (incremental update), lớp chữ OCR ẩn.

Thêm vấn đề tiếng Việt: nhiều PDF xuất từ phông TCVN3/VNI hoặc thiếu bảng `ToUnicode` nên trích ra chữ
sai dấu → nhận diện bỏ sót. PDF scan (chỉ có ảnh) không có chữ để trích, cần OCR.

### Phương án P

| | Cách làm | Thư viện (giấy phép) | Ưu | Nhược |
|---|---|---|---|---|
| **P1** | **Raster hóa:** trích chữ và tọa độ từng ký tự, nhận diện, người dùng duyệt; vẽ từng trang thành ảnh, tô đen vùng thực thể, ghép lại thành PDF **chỉ có ảnh** | `pypdfium2` (Apache-2.0/BSD-3) để trích chữ, tọa độ và vẽ trang; `Pillow` (MIT-CMU) | **An toàn nhất**: tệp xuất không còn lớp chữ, siêu dữ liệu, biểu mẫu, đính kèm, JS, bản cũ; mọi thứ ẩn tự mất; giấy phép thoáng | Mất khả năng chọn/tìm chữ; tệp to hơn (~200–500 KB/trang ở 150 dpi); công cụ AI phải OCR lại |
| P2 | Che thật trên dòng lệnh trang (xóa ký tự trong vùng, giữ phần còn lại là chữ) | `PyMuPDF` (**AGPL-3.0** hoặc mua bản thương mại) | Chất lượng tốt nhất, giữ chữ chọn được, tệp nhỏ | **Giấy phép AGPL**: nếu dùng, cả ViGuard phải công khai mã nguồn theo AGPL (liên quan C3, Điều 10 thể lệ); vẫn phải tự dọn siêu dữ liệu, đính kèm, biểu mẫu |
| P3 | Tự viết lại dòng lệnh trang | `pikepdf` (MPL-2.0) | Giấy phép ổn, giữ chữ | Rất khó và dễ sai với phông CID, chữ tiếng Việt, chữ xoay; nhiều ngày; rủi ro sót cao |
| P4 | Chỉ trích chữ, xuất **văn bản/.docx đã che** (không xuất PDF) | `pypdfium2` | Đơn giản, an toàn, giữ chữ | Mất bố cục, bảng; người dùng phải tự dàn lại |

Bổ sung chung cho mọi phương án:
- **Kiểm tra chất lượng chữ trích:** tỷ lệ ký tự lạ/ký tự thay thế cao, hoặc trang có ảnh nhưng không có
  chữ → cảnh báo "trang này có thể là bản scan / phông cũ, ViGuard không đọc được, hãy tự kiểm tra"
  (giống cảnh báo hình ảnh của .docx). Với P1, vùng bỏ sót vẫn hiện rõ trên ảnh, người dùng tự tô đen
  thêm trên trang xem trước.
- PDF có mật khẩu, PDF lỗi cấu trúc: từ chối. Giới hạn số trang (ví dụ 200) và độ phân giải để chặn tệp
  gây cạn RAM.
- OCR (Tesseract, Apache-2.0, có gói `vie`) cho PDF scan: để Chung kết.

**Đề xuất: P1**, đúng ưu tiên "bảo mật trước hết": tệp xuất không thể còn dữ liệu ẩn, giấy phép không
ràng buộc. Có thể thêm P4 làm lựa chọn thứ hai ("xuất kèm bản chữ") cho người cần dán vào công cụ AI.
Không chọn P2 trừ khi nhóm chấp nhận AGPL.

---

## 3. Thời điểm (T)

Hôm nay 08/12; hồ sơ Vòng Loại 11–12/12, còn VL20 (báo cáo, slide, video), VL21 (tổng duyệt).

| | Nội dung | Nhận xét |
|---|---|---|
| T1 | Cả hai để Beta (13–23/12) | Không ảnh hưởng hồ sơ; Vòng Loại chỉ demo .docx |
| **T2** | **.xlsx (X1) trước hồ sơ Vòng Loại, PDF (P1) ở Beta** | .xlsx gần với .docx nên ít rủi ro; slide ghi PDF là việc của Beta |
| T3 | Cả hai trước Vòng Loại | Rủi ro trễ VL20/VL21 |

**Đề xuất: T2**, với điều kiện VL20 không bị dồn; nếu thiếu thời gian thì T1.

---

## 4. So sánh nhanh

### Excel

| Tiêu chí | X1 lxml, từ chối phần khó | X2 lxml, xóa bộ đệm | X3 openpyxl | X4 chỉ CSV |
|---|---|---|---|---|
| Nguy cơ sót dữ liệu | Thấp | Trung bình | Trung bình (khó chứng minh) | Rất thấp |
| Giữ định dạng | Có | Có (pivot/biểu đồ có thể hỏng) | Một phần | Không |
| Tỷ lệ tệp thật nhận được | Trung bình | Cao | Cao | Cao |
| Công sức | 1–1,5 ngày | 2 ngày | 0,5 ngày | 0,5 ngày |
| Thư viện mới | Không | Không | openpyxl (MIT) | Không |

### PDF

| Tiêu chí | P1 raster hóa | P2 PyMuPDF | P3 pikepdf | P4 chỉ xuất chữ |
|---|---|---|---|---|
| Nguy cơ sót dữ liệu | Rất thấp | Thấp (phải tự dọn phần ẩn) | Cao | Rất thấp |
| Giữ bố cục | Có (dạng ảnh) | Có | Có | Không |
| Chọn/sao chép chữ ở tệp xuất | Không | Có | Có | Có (văn bản) |
| Giấy phép | Apache/BSD | **AGPL** | MPL-2.0 | Apache/BSD |
| Công sức | 2 ngày | 1,5 ngày | 4+ ngày | 1 ngày |

## 5. Phiếu chốt

Trưởng nhóm điền cột "Chọn" (có thể ghi chú thêm), Claude làm theo.

| Mã | Câu hỏi | Các phương án | Đề xuất | Chọn | Ghi chú |
|---|---|---|---|---|---|
| X | Che .xlsx thế nào? | X1 / X2 / X3 / X4 | X1 | | |
| P | Che PDF thế nào? | P1 / P2 / P3 / P4 / P1 + P4 | P1 (thêm P4 nếu cần) | | |
| T | Làm khi nào? | T1 / T2 / T3 | T2 | | |
| P-scan | PDF scan (không có chữ) ở Vòng Loại/Beta | (a) từ chối, (b) nhận và cảnh báo, người dùng tự tô đen | (b) nếu chọn P1, (a) nếu khác | | |
