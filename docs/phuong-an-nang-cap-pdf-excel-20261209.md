# Phương án nâng cấp che và xuất Excel, PDF

> **Tiếp nối ngày 10/12/2026:** xem [đánh giá công cụ và kế hoạch đa định dạng](de-xuat-da-dinh-dang-20261210.md) theo danh sách mới của trưởng nhóm (PyMuPDF, PaddleOCR, Surya, Granite-Docling, Vintern, openpyxl). Excel được mở lại ở mức đánh giá, chưa chốt triển khai. Bản dưới giữ lịch sử phương án 09/12.

> Codex cập nhật 09/12/2026 sau khi nạp ngữ cảnh và đối chiếu mã nguồn.
> **Đề xuất để trưởng nhóm lựa chọn; chưa chốt, chưa triển khai.**
> Bản này thay thế khuyến nghị trong `phuong-an-pdf-excel.md` ngày 08/12; giữ các mã X/P/T để chốt tiếp.

> **Điều chỉnh tiếp 09/12:** trưởng nhóm nhận định “không nên che dữ liệu trên tệp Excel”. Ghi nhận hướng hiện tại là **tạm đưa che–xuất Excel ra khỏi đợt nâng cấp**, tập trung đề xuất PDF. Mục Excel/công thức dưới đây giữ làm tham khảo, không còn là hạng mục đề xuất triển khai lần này. Chưa suy ra quyết định loại Excel vĩnh viễn hoặc bổ sung chế độ chỉ quét Excel; PDF và lịch vẫn chưa chốt.

## 1. Hiện trạng và mục tiêu

- `backend/app/main.py`: `_docx_form`, `/api/files/scan` và `/api/files` chỉ nhận, quét và xuất DOCX.
- `web/src/components/Workspace.tsx`: bộ chọn, kiểm tra tệp và tên tải về đều cố định DOCX.
- `engine/viguard_engine/docx_mask.py`: có thể tham khảo cách kiểm tra ZIP/XML, ánh xạ vị trí và thay chữ; không thể dùng nguyên bộ xử lý Word cho Excel.
- Notebook đã trích chữ XLSX phục vụ benchmark. Việc đó **chưa phải che và xuất lại XLSX an toàn**.

Mục tiêu nâng cấp: tải tệp → nhận diện theo chính sách hiện có → người dùng duyệt → xuất tệp đã che.
Giữ Q14/Q15: che một chiều, xử lý tại máy trạm, không gửi tài liệu ra dịch vụ ngoài; không lưu bảng khôi phục.
Không cần huấn luyện lại GLiNER để bổ sung định dạng tệp.

Phải phân biệt hai việc: **tìm đúng thông tin cần che** và **xóa hết bản sao của thông tin đã chọn khỏi tệp xuất**.
Làm tốt bước xuất không bảo đảm bộ nhận diện tìm được mọi PII. Giao diện phải cho biết phạm vi đã đọc và chỗ chưa xử lý.

## 2. Excel: phương án tham khảo, tạm ngoài phạm vi nâng cấp

| Mã | Phương án | Lợi ích | Đánh đổi |
|---|---|---|---|
| **X1 — đề xuất** | Xử lý OOXML trực tiếp bằng `lxml`; chỉ nhận các cấu trúc đã có bộ xử lý an toàn | Giữ nhiều trang tính, kiểu ô, ô gộp, độ rộng cột trong phạm vi hỗ trợ; phù hợp cách làm DOCX hiện có | Công triển khai và kiểm tra cao hơn; phải từ chối tệp có phần chưa hỗ trợ |
| X2 | Mở rộng X1: xử lý hoặc loại bỏ có kiểm soát pivot, biểu đồ, liên kết ngoài | Nhận thêm bảng tính phức tạp | Dễ sót bản sao dữ liệu, dễ hỏng quan hệ trong gói; không chỉ là xóa vài tệp bộ đệm |
| X3 | Dùng `openpyxl` để đọc, sửa và lưu workbook | API tiện, làm phần ô nhanh hơn | Không đọc hết mọi thành phần; việc thư viện bỏ một số phần không chứng minh tệp đã sạch |
| X4 | Xuất dữ liệu đã che thành CSV/TXT; nhiều sheet xuất riêng | Ít cấu trúc phụ phải xử lý; thích hợp cung cấp chữ cho AI | Mất bố cục, công thức, định dạng; CSV cần chống nội dung bị Excel diễn giải thành công thức |

`openpyxl` ghi rõ có thành phần bị mất khi đọc–ghi và có tùy chọn giữ dữ liệu liên kết ngoài.
Nếu chọn X3 vẫn phải kiểm tra gói OOXML và tệp xuất; không dùng thao tác load/save như cơ chế làm sạch.
Nguồn: [hướng dẫn openpyxl](https://openpyxl.readthedocs.io/en/stable/tutorial.html).

### Phạm vi X1 đề xuất cho bản đầu

- Nhận `.xlsx`; chưa nhận `.xls`, `.xlsb`, `.xlsm`, workbook mã hóa hoặc có phần không hiểu được.
- Quét cả ô chữ, ô số, chữ nhiều đoạn định dạng, sheet/hàng/cột ẩn, tên sheet, đầu/chân trang. Dùng tiêu đề cột và nhãn lân cận làm ngữ cảnh cho CCCD, STK, BHXH, hộ chiếu.
- Tên sheet có thông tin nhạy cảm có thể đổi thành tên trung tính; phải cập nhật các tham chiếu trong cấu trúc được hỗ trợ.
- Xóa bình luận/thông tin tác giả, liên kết, metadata và phần phụ không cần giữ; nếu chưa có cách xóa nhất quán thì từ chối. Phần còn giữ như bộ lọc, danh sách xác thực dữ liệu, tên vùng và kiểu số phải được kiểm tra vì cũng có thể chứa chuỗi gốc.
- Bản đầu từ chối pivot, biểu đồ, ảnh/hộp chữ, nhúng, macro, kết nối dữ liệu, truy vấn và liên kết workbook ngoài; từ chối cả phần lạ. Không nhận rồi âm thầm bỏ qua.
- Tạo lại `sharedStrings` từ các ô sau che, bỏ mục không còn tham chiếu. Chỉ đổi tham chiếu ô có thể để nguyên chuỗi nhạy cảm cũ trong ZIP.
- Ô số đã chọn che phải chuyển thành ô chữ chứa mã giữ chỗ; không giữ giá trị số gốc trong `<v>` hoặc bản sao khác.
- Không suy ra được số 0 đã mất nếu nguồn không còn thông tin. Định dạng `0000000000` có thể giúp dựng cách hiển thị; `@` không tự khôi phục số 0. Số dài đã bị Excel làm tròn không thể phục hồi chính xác; cảnh báo và cho phép chọn che toàn ô.
- Xem trước theo sheet, hàng, cột; cho phép chọn thêm một ô hoặc vùng ô. Không chỉ ghép mỗi ô thành một dòng rồi bỏ ngữ cảnh bảng.

### Công thức: quyết định kèm theo (F)

| Mã | Xử lý | Đánh đổi |
|---|---|---|
| **F1 — đề xuất** | Xuất bản tĩnh: bỏ công thức, dùng kết quả lưu sẵn rồi quét/che kết quả đó | Mất khả năng tính lại; kết quả lưu sẵn có thể cũ. Thiếu kết quả ở bất kỳ ô công thức nào thì từ chối, không tự tính hoặc coi là ô trống |
| F2 | Bản đầu từ chối mọi tệp có công thức | Dễ kiểm soát hơn nhưng loại nhiều bảng tính thực tế |
| F3 | Giữ công thức và xử lý quan hệ phụ thuộc | Phức tạp; công thức có thể chứa hoặc tái tạo PII, không đề xuất cho bản đầu |

Với F1 phải xử lý cả công thức dùng chung/mảng hoặc từ chối nếu chưa hỗ trợ; xóa chuỗi tính toán và các bản sao công thức.
Không chạy Excel/LibreOffice hay truy vấn ngoài để tính lại tài liệu đầu vào.
`data_only` của openpyxl lấy kết quả lần Excel lưu, không phải bảo đảm giá trị mới tính.
Nguồn: [load_workbook](https://openpyxl.readthedocs.io/en/3.1/api/openpyxl.reader.excel.html).

## 3. PDF: chọn cách xuất (P)

| Mã | Phương án | Lợi ích | Đánh đổi |
|---|---|---|---|
| **P1 — đề xuất** | Vẽ trang thành ảnh, thay thật các pixel trong vùng che, dựng PDF mới chỉ từ ảnh đã xử lý | Giữ hình thức trang, tránh mang lớp chữ và cấu trúc ẩn của PDF gốc sang tệp mới | Mất chọn/tìm chữ; dung lượng có thể tăng; AI đọc tài liệu phải xử lý ảnh/OCR |
| P2 | Xóa nội dung trong vùng bằng bộ xử lý redaction, giữ chữ ngoài vùng | Tiện nhất cho PDF có chữ, giữ khả năng tìm kiếm | Phải xử lý nội dung ẩn và cách lưu; dùng PyMuPDF cần chọn phương án tuân thủ AGPL hoặc giấy phép thương mại |
| P3 | Tự viết bộ sửa dòng lệnh PDF | Chủ động sâu về định dạng | Khó kiểm chứng với phông, chữ xoay, lớp và đối tượng dùng chung; không đề xuất |
| P4 | Trích chữ rồi xuất TXT/DOCX đã che | Dễ đưa tiếp vào công cụ AI | Mất bố cục; không giữ được nội dung chỉ có trong ảnh nếu chưa OCR |

P1 dùng `pypdfium2` để trích chữ/tọa độ và render, `Pillow` để xử lý pixel; dựng tài liệu mới từ ảnh sạch.
`pypdfium2` có giấy phép Apache-2.0 hoặc BSD-3-Clause; khi đóng gói còn phải kèm giấy phép PDFium và các phụ thuộc đi cùng.
Nguồn: [giấy phép pypdfium2/PDFium](https://pypdfium2.readthedocs.io/en/stable/readme.html#licensing).

PyMuPDF có lựa chọn AGPL hoặc thương mại. Nghĩa vụ cụ thể tùy cách tích hợp và phân phối, cần đối chiếu trước khi chọn P2;
không kết luận đơn giản rằng cứ dùng là phải công khai mọi mã của dự án.
Nguồn: [giấy phép PyMuPDF](https://pymupdf.readthedocs.io/en/latest/about.html#license-and-copyright).

### Điều kiện bắt buộc nếu chọn P1

1. Có bản xem trước từng trang, vùng được gợi ý che và công cụ vẽ thêm vùng. Ánh xạ thực thể sang đúng ký tự/tọa độ, có lề phủ nét chữ và dấu tiếng Việt; kiểm tra trang xoay, CropBox và chữ nhiều dòng.
2. Tô vùng che trực tiếp lên ảnh trước khi nhúng vào PDF mới. Không nhúng ảnh gốc rồi đặt hình chữ nhật phía trên; không sao chép trang gốc.
3. Không chép metadata, chú thích, tệp đính kèm, biểu mẫu, JavaScript, lớp chữ OCR hoặc lịch sử lưu của tệp gốc. Bản đầu từ chối biểu mẫu/XFA và cấu trúc tương tác chưa xử lý; tài liệu có chữ ký số không giữ được hiệu lực chữ ký ở bản che.
4. Trích được chữ không đồng nghĩa đọc hết trang: PII trong ảnh, con dấu, chữ ký hoặc ảnh chụp đính trong trang có chữ vẫn có thể bị bỏ sót. Trường hợp không xác định được phạm vi phải chặn tự động xuất, áp dụng lựa chọn P-scan bên dưới.
5. Có giới hạn dung lượng, số trang, kích thước trang, tổng pixel, thời gian và đầu ra; xử lý lần lượt để giới hạn RAM. Không mặc định cho 200 trang render cùng lúc. Thông số cụ thể chốt sau đo trên dữ liệu tổng hợp.

PDFium không an toàn khi nhiều luồng gọi đồng thời. Luồng FastAPI hiện dùng threadpool cho DOCX;
PDF phải có khóa riêng hoặc worker tiến trình có giới hạn, không đưa nguyên cách chạy DOCX sang.
Nguồn: [API và giới hạn threading của pypdfium2](https://pypdfium2.readthedocs.io/en/stable/python_api.html).

**P1 giảm rủi ro giữ bản sao ẩn, nhưng không sửa được lỗi nhận diện sót.** Kiểm tra “không còn chữ trích được” chỉ kiểm tra lớp chữ;
vẫn cần xem ảnh đầu ra và thử OCR trên mẫu tổng hợp để tìm PII còn hiện. Không tuyên bố an toàn tuyệt đối.

### PDF scan hoặc vùng ảnh chưa đọc được (P-scan)

| Chọn | Cách làm | Phù hợp |
|---|---|---|
| **a — đề xuất bản đầu** | Từ chối luồng tự động với scan/chữ lỗi hoặc vùng chưa đọc được, báo rõ lý do | Ưu tiên bảo mật, phạm vi ban đầu nhỏ |
| b | Cho phép người dùng che thủ công trên ảnh và xác nhận đã duyệt các trang có vấn đề | Cần scan sớm; phải làm công cụ che và trạng thái duyệt trước khi cho xuất |
| c | Bổ sung OCR tiếng Việt chạy tại máy, ánh xạ từ/vùng về ảnh, sau đó nhận diện và người dùng duyệt | Phạm vi rộng hơn, tốn công và tài nguyên; OCR vẫn có thể sai/sót |

Không chỉ hiện cảnh báo rồi cho tải bản “đã che” mặc dù chưa đọc được trang.
Nếu chọn c, ưu tiên khảo sát Tesseract với gói `vie` và kiểm tra giấy phép/bộ cài trước triển khai; chưa chọn phiên bản ở lượt này.

## 4. Tích hợp vào hệ thống

| Phần | Thay đổi dự kiến |
|---|---|
| Engine | Bộ xử lý theo định dạng: Word giữ luồng cũ, thêm `xlsx_mask.py`, `pdf_mask.py`; dùng chung bộ nhận diện và chính sách, tách ánh xạ vị trí của từng loại |
| API quét | Giữ `/api/files/scan`; thêm loại tệp, mã băm nguồn, vị trí sheet/ô hoặc trang/vùng, cảnh báo và lý do chặn xuất |
| API xuất | Giữ `/api/files`; ràng buộc lựa chọn đã duyệt với đúng nguồn và chính sách; kiểm tra lại giới hạn, vị trí/vùng, trả đúng MIME và tên tệp trung tính |
| Web | Nhận DOCX/XLSX/PDF theo tính năng đã bật; Excel xem theo ô, PDF xem theo trang; tải đúng đuôi; cho biết công thức thành giá trị, mất lớp chữ hoặc phần bị loại bỏ |
| Lưu trữ và audit | Nội dung chỉ trong bộ nhớ của máy xử lý; không log tên tệp, chữ, ảnh, tọa độ kèm nội dung gốc hoặc giá trị PII; chỉ log loại nguồn, số lượng, kết quả xử lý |
| Đóng gói | Ghim phiên bản sau kiểm tra trên Python 3.11/Windows và môi trường triển khai; kèm giấy phép; PDF/OCR chạy offline |

Nhận diện định dạng bằng cấu trúc nội dung và loại tài liệu bên trong, không chỉ đuôi tệp.
Tách lỗi loại không hỗ trợ, cấu trúc không an toàn, vượt giới hạn và vùng chưa xử lý để người dùng biết cách sửa.
Không lưu tài liệu trong localStorage/IndexedDB; giải phóng tham chiếu và URL ảnh khi kết thúc. Không hứa xóa vật lý RAM tuyệt đối.

## 5. Thứ tự triển khai (T)

Hôm nay **09/12/2026**; hồ sơ Vòng Loại theo kế hoạch là 11–12/12, VL20/VL21 còn việc.

| Mã | Lịch | Nhận xét |
|---|---|---|
| **T1 — đề xuất với lịch hiện tại** | Hoàn tất hồ sơ/demo DOCX; bổ sung PDF trong Beta 13–23/12; Excel tạm ngoài phạm vi | Giữ thời gian kiểm tra đầu ra và tránh tuyên bố hỗ trợ khi chưa nghiệm thu |
| T2 | Phương án cũ: Excel trước hồ sơ, PDF ở Beta | Không còn áp dụng cho phạm vi hiện tại |
| T3 | Phương án cũ: cả Excel và PDF trước Vòng Loại | Không còn áp dụng cho phạm vi hiện tại |

Ước lượng sơ bộ cho một người: PDF P1/P-scan a khoảng **3–5 ngày làm việc** gồm xem trước và kiểm tra đầu ra; P-scan b thêm **1–2 ngày**,
OCR cần khảo sát riêng. Đây là ước lượng lập kế hoạch, chưa phải kết quả đo hoặc cam kết tiến độ.

Làm tuần tự: chốt phạm vi PDF → hoàn chỉnh engine/API/web → nghiệm thu → đóng gói và cập nhật báo cáo. Các thay đổi Excel và tiêu chí nghiệm thu Excel chỉ áp dụng nếu sau này mở lại phạm vi.

## 6. Tiêu chí nghiệm thu trước khi công bố hỗ trợ

- Chỉ dùng dữ liệu giả mới để phát triển và kiểm thử; không đọc tài liệu thực bị cấm, không dùng tập giữ riêng chưa duyệt để chỉnh luật.
- Excel: mẫu có chuỗi dùng chung, chuỗi không tham chiếu, nhiều run, ô số/định dạng số, sheet ẩn, công thức/cached result và metadata; chọn che rồi giải ZIP kiểm tra mọi phần được phép còn lại không giữ giá trị gốc đã chọn. Tệp phức tạp ngoài phạm vi phải bị từ chối. Mở bản xuất bằng Excel để kiểm tra hiển thị và cấu trúc.
- PDF: mẫu tiếng Việt, xuống dòng, trang xoay/cắt, ảnh trộn chữ và cấu trúc ẩn. Kiểm tra vùng pixel đã bị thay, đối tượng xuất không mang tài liệu/ảnh gốc/lớp chữ, không còn đính kèm/JS/biểu mẫu; render lại bản xuất để duyệt và thử OCR tìm giá trị đã chọn trên mẫu tổng hợp. Các phép kiểm này bổ trợ nhau, không chứng minh nhận diện đạt 100%.
- Kiểm tra API/web, quyền chính sách, đầu vào lỗi/quá lớn, giới hạn tài nguyên, MIME/tên tải về; DOCX vẫn chạy đúng.
- Ghi riêng chất lượng nhận diện và chất lượng che/xuất; chưa đo PDF/XLSX thì chưa ghi số độ chính xác cho hai định dạng.

## 7. Phiếu chốt

| Mục | Lựa chọn | Đề xuất | Trưởng nhóm chốt |
|---|---|---|---|
| X — Excel | Tạm ngoài phạm vi đợt nâng cấp | Không triển khai lần này | Theo hướng điều chỉnh của trưởng nhóm; không kết luận loại vĩnh viễn |
| F — Công thức Excel | Chỉ xét nếu mở lại Excel | Không áp dụng lần này | Không cần chốt hiện tại |
| P — PDF | P1 / P2 / P3 / P4 / P1 + P4 | P1 | Chưa chốt |
| P-scan | a từ chối / b che thủ công / c OCR tại máy | a ở bản đầu, c ở giai đoạn sau | Chưa chốt |
| T — Thời điểm | T1 / T2 / T3 | T1 | Chưa chốt |

Ví dụ phản hồi: **“Chốt P1, P-scan b, T1; chưa làm Excel.”**
Nếu cần giữ PDF chọn/tìm chữ, cân nhắc P2. Chế độ chỉ quét/cảnh báo Excel là một phạm vi riêng, hiện chưa được yêu cầu hoặc chốt.
