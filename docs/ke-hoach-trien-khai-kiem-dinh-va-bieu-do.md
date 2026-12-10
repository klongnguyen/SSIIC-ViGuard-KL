# Kế hoạch triển khai kiểm định: thông số và biểu đồ

Ngày lập: 10/12/2026. Nối tiếp `ke-hoach-chia-du-lieu-va-kiem-dinh.md` (phương án B, tiêu chí C1–C8) và notebook `eval/notebooks/ViGuard_KiemDinh_ThongKe.ipynb`. Tài liệu này trả lời: **đo những thông số nào, vẽ những biểu đồ nào, làm theo thứ tự nào, ai làm gì, và cái gì được phép chia sẻ**.

Ràng buộc giữ nguyên: trưởng nhóm tự chạy notebook; agent không đọc tài liệu, nhãn, dự đoán hay output chứa chữ của tài liệu; tập kiểm thử đo một lần; số VL03 (F2 0,889) không đổi.

## 1. Thông số

Cột "Nguồn" là tài liệu trong đề cương v4 dùng thông số đó (ba bài Bland, PaddleOCR, Bartoli tôi chưa đối chiếu toàn văn). "Hiện trạng" tính theo mã trong `eval/kiem_dinh_b.py`.

| ID | Thông số | Định nghĩa ngắn | Nguồn | Vai trò | Hiện trạng |
|---|---|---|---|---|---|
| M1 | micro F2 khớp chặt | P, R gộp mọi thực thể; F2 = 5PR/(4P+R) | NER (GLiNER, PhoNER, VLSP), Dernoncourt | **Chính** | Có |
| M2 | Tỉ lệ lộ hoàn toàn | thực thể mà không ký tự nào được che | Dernoncourt, TAB (tinh thần recall) | **Chính** | Có |
| M3 | P, R, F1 | cùng cách khớp với M1 | mọi bài | Phụ | Có |
| M4 | Recall theo loại + KTC Wilson | từng loại trong 14 mã, ghi n; loại < 10 thực thể chỉ báo số đếm | PhoNER, TAB | Phụ (C8) | Có |
| M5 | Khác biệt cặp ΔF2 | bootstrap cặp, p hoán vị, Holm cho 3 phép | Efron, Holm | **Khẳng định** (C5–C7) | Có |
| M6 | F2 từng nguồn, bỏ lần lượt từng nguồn | kiểm tra không phụ thuộc một doanh nghiệp | Efron | Phụ (C3) | Có |
| M7 | Che kín tên gọi ngắn (W1) | tỉ lệ che kín của HO_TEN một token | riêng dự án | Phụ | Có |
| M8 | Độ bền không dấu (W2) | cùng tài liệu bỏ dấu, so cặp | riêng dự án | Phụ (C7) | Có |
| M9 | macro F2 | trung bình F2 các loại đủ thực thể | NER | Phụ | **Đã làm 10/12** |
| M10 | **Recall theo thực thể qua mọi lần nhắc** | một giá trị chỉ tính là được che khi mọi lần xuất hiện đều bị che | TAB | Thăm dò → nên đưa vào báo cáo | **Đã làm 10/12** |
| M11 | **Recall định danh trực tiếp / gián tiếp** | nhóm mã: trực tiếp (CCCD, MST, SĐT, email, STK...), gián tiếp (họ tên, địa chỉ, tổ chức, mã dự án...). Cách nhóm cần trưởng nhóm duyệt trước khóa | TAB, Lison | Thăm dò | **Đã làm 10/12** |
| M12 | Che thừa | tỉ lệ ký tự ngoài đáp án bị che (`che_thua` trong bộ chấm) | TAB (precision có trọng số), Lison (độ hữu dụng) | Thăm dò | **Đã có**, in trong báo cáo (định nghĩa của dự án, không sao chép bài) |
| M13 | Sót lại sau xuất | tải bản xuất, trích mọi lớp chữ (cả hộp chữ, chú thích, siêu dữ liệu), đếm giá trị đáp án còn nguyên | Bland (tinh thần) | Chung kết hoặc nếu kịp | Chưa có |
| M14 | Thời gian, RAM theo độ dài | ms/từ, R² | PaddleOCR (tốc độ) | Phụ | Có ở notebook v2, cần nối vào bản B |
| M15 | Lỗi theo nguyên nhân | người gán mã nguyên nhân cho từng lỗi trong `errors_PRIVATE.csv` | riêng dự án | Phụ | Làm tay, cần sổ ca khó |

Không báo: kappa giữa hai người (người thứ hai mới rà soát, chưa gán độc lập); chỉ ghi "đã rà soát bởi 2 người".

## 2. Biểu đồ

ID dùng tiền tố K để không nhầm với B1–B10 trong `kiem-dinh-thong-ke.md`. Mọi biểu đồ có KTC (nếu là ước lượng), ghi n, đánh dấu loại/nguồn ít mẫu, màu phân biệt được khi in đen trắng, xuất PNG 300 dpi và SVG. Không vẽ p-value thành cột.

| ID | Biểu đồ | Hình thức | Dữ liệu | Dùng ở | Hiện trạng |
|---|---|---|---|---|---|
| K1 | So sánh cấu hình | thanh ngang + KTC 95% | M1 của 7 cấu hình | **Slide** | Có (`B1_so_sanh_f2`) |
| K2 | F2 theo nguồn | thanh nhóm theo nguồn | M6 | **Slide** | Có (`B2_f2_theo_nguon`) |
| K3 | Forest ΔF2 | điểm + KTC, đường dọc tại 0, ghi p Holm | M5 (C5–C7) | **Slide** | Có (`B3_forest_delta_f2`) |
| K4 | Recall theo loại | điểm + Wilson, ghi n, loại ít mẫu xám | M4 | Slide | **Đã làm** |
| K5 | Mức bảo vệ | thanh xếp chồng 100%: che kín / lộ một phần / lộ hoàn toàn | M2 theo cấu hình | **Slide** | **Đã làm** |
| K6 | Ma trận nhầm lẫn theo loại | bản đồ nhiệt, hàng/cột là mã loại + "bỏ sót"/"bắt thừa" | `confusion.json` (chỉ số đếm) | Báo cáo | **Đã làm** |
| K7 | Độ bền | thanh nhóm: gốc / không dấu, A1 và A2 | M8 | Báo cáo | **Đã làm** |
| K8 | Tác dụng W1 và W2 | thanh: che kín tên ngắn A0/A1/A2; ΔF2 không dấu | M7, C6, C7 | Slide | **Đã làm** |
| K9 | Bỏ lần lượt từng nguồn | điểm ΔF2 theo nguồn bị bỏ | M6 | Báo cáo | **Đã làm** |
| K10 | Trực tiếp so với gián tiếp | hai thanh + KTC | M11 | Báo cáo | **Đã làm** |
| K11 | Thực thể qua mọi lần nhắc | điểm + Wilson so với tỉ lệ từng lần nhắc | M10 | Slide | **Đã làm** |
| K12 | Thời gian theo độ dài | điểm + đường hồi quy | M14 | Báo cáo | Cần nối (ngoài P2) |
| K13 | Lỗi theo nguyên nhân | thanh ngang | M15 | Báo cáo | Làm tay |

Quy tắc ẩn danh khi đưa biểu đồ ra ngoài: tên nguồn trong biểu đồ đổi thành N1, N2, N3 (có thể là tên doanh nghiệp), chỉ giữ bảng đối chiếu trên máy trưởng nhóm. Biểu đồ chỉ chứa số đếm, tỉ lệ và mã loại, không chứa chữ lấy từ tài liệu.

## 3. Các giai đoạn

| Giai đoạn | Việc | Ai | Cổng chặn (qua mới đi tiếp) | Khi |
|---|---|---|---|---|
| G0 Chốt | Chốt tiêu chí C1–C8, phương án thông số (mục 4), nhóm trực tiếp/gián tiếp cho M11, tên nguồn ẩn danh | Trưởng nhóm | Có chữ ký quyết định trong nhật ký | 10–11/12 |
| G1 Viết công cụ | Thêm M9–M12 và K4–K10 vào `kiem_dinh_b.py`/`plot_results`; thêm test trên dữ liệu giả; dựng lại notebook | Agent | Test eval qua, mã nhúng đổi hash | 11–13/12 |
| G2 Chạy thử | Chạy cả notebook trên Colab bằng vài tài liệu Word **giả** (agent sinh, đưa lên thư mục Drive riêng): kiểm tải/lưu Drive, chia tập, thời gian, mọi biểu đồ ra đúng | Trưởng nhóm chạy, agent xem số đếm | Mọi ô qua, biểu đồ đọc được, không lộ chữ vào log | 13–15/12 |
| G3 Gán nhãn | Gán comment Word, người thứ hai rà soát, chạy `comment_sang_nhan.py`, đặt `GOLD_REVIEWED` | Nhóm | 0 lỗi, báo cáo số đếm theo loại đủ để C8 | 13–19/12 |
| G4 Khóa | Chạy ô kiểm kê, nhãn, **khóa** | Trưởng nhóm | Tập kiểm thử ≥ 15 nhóm nguồn, nếu không thì chuyển phương án A | 19–20/12 |
| G5 Phát triển | Chạy 9 cấu hình trên nguồn phát triển, đọc lỗi; chỉ khi cần chỉnh luật thì dựng lại notebook và khóa lại | Trưởng nhóm, agent hỗ trợ trên số đếm | Không có dự đoán kiểm thử nào trước bước này | 20–21/12 |
| G6 Kiểm thử khóa | Chạy 9 ô kiểm thử (mỗi ô một lần), ô phân tích, lưu Drive | Trưởng nhóm | Đủ 9 dự đoán, hash khớp khóa | 21–23/12 |
| G7 Viết kết quả | Chọn biểu đồ, điền mẫu kết luận, nêu giới hạn | Nhóm, agent soạn | Mọi con số đối chiếu `results.json` | 23/12 trở đi |

Nếu thiếu thời gian, cắt theo thứ tự: bỏ K10 và K12, rồi M13, rồi biến thể không dấu (W2 chỉ còn kiểm hồi quy). **Không cắt** khóa giao thức và đo kiểm thử một lần.

## 4. Phương án phạm vi thông số

| | Gồm | Công | Phù hợp khi |
|---|---|---|---|
| **P1 Tối thiểu** | M1–M8, M14; K1–K3 (đã có) | Không viết thêm, chỉ chạy | Gần sát hạn, ưu tiên chắc chắn |
| **P2 Đề xuất** | P1 + M9–M12, M15; K4–K10 | Viết thêm mã và test cho M9–M12, K4–K10 (khoảng 1–2 ngày) | Có thời gian tới 13/12; trả lời được "che thừa" và "lộ một phần" |
| P3 Đầy đủ | P2 + M13 (quét sót sau xuất), OCR (độ chính xác ký tự), thử tái định danh | Lớn, cần dữ liệu và quy trình mới | Dành cho Chung kết |

Đề xuất P2: M10 và M11 là chỗ đề cương đã dẫn (TAB, Lison) mà kiểm định hiện tại chưa có, và M10 nhắm đúng điều W1 cố cải thiện. Hiện chưa có K4 và K5 trong bộ chạy nên slide Vòng Loại chỉ được K1–K3 nếu chọn P1.

## 5. Quy tắc chống thiên lệch

1. Mọi định nghĩa M và ngưỡng khóa trước khi đo; thông số thêm sau khi nhìn kết quả đánh dấu "thăm dò" và không được dùng làm tiêu chí đạt.
2. Tập phát triển chỉ để học lỗi; không dùng để báo hiệu quả. `hop-dong-hien-phat` đã bị chạy mô hình một lần nên không là kiểm thử.
3. Ba so sánh khẳng định (C5–C7) là họ Holm; mọi cặp khác ghi "thăm dò, p chưa hiệu chỉnh".
4. Ít nguồn thì p chỉ mô tả; bằng chứng tính nhất quán là dấu của ΔF2 từng nguồn và khi bỏ lần lượt từng nguồn.
5. Loại hay nguồn có ít hơn ngưỡng thực thể chỉ báo số đếm, không kết luận.

## 6. Cái gì được chia sẻ

| An toàn gửi cho agent | **Chỉ trưởng nhóm xem, không gửi** |
|---|---|
| `results.json`, `criteria_verdict.json`, `confusion.json` (chỉ số đếm), biểu đồ K1–K11 đã đổi tên nguồn | `errors_PRIVATE.csv`, các tệp dự đoán, văn bản trích, nhãn, tên tệp thật, tài liệu gốc |

Bản lưu lên Drive có văn bản và dự đoán thật: chia sẻ riêng, không đưa vào Git. Log thao tác chỉ ghi số đếm và tên bước.

## 7. Cách báo trong hồ sơ

Hồ sơ nộp 11–12/12 chỉ ghi quy trình kiểm định và tiêu chí đã chốt là **đang thực hiện**; con số duy nhất được công bố vẫn là VL03 giả (kèm giới hạn: 12 tài liệu giả, chưa đo tài liệu thật). Sau 23/12 mới điền mẫu kết luận ở `ke-hoach-chia-du-lieu-va-kiem-dinh.md` mục 7, không dùng chữ "chứng minh" hay "vượt trội" khi KTC của ΔF2 chứa 0.

## 8. Cần trưởng nhóm chốt

1. Phạm vi thông số: P1, **P2 (đề xuất)** hay P3.
2. Nhóm trực tiếp/gián tiếp cho M11 (đề xuất ở mục 1, cần duyệt trước khóa).
3. Có cho phép agent sinh vài tài liệu Word giả để chạy thử notebook trên Colab (G2) không.
4. Cách đặt tên nguồn ẩn danh (N1..N3) trong biểu đồ đưa ra ngoài.
5. Ngưỡng C1–C8 (đang là đề xuất).

## 9. Rủi ro

| # | Rủi ro | Cách giảm |
|---|---|---|
| 1 | Notebook chưa chạy trên Colab thật, có thể lỗi ở tải Drive hoặc môi trường | G2 chạy thử bằng dữ liệu giả trước khi gán nhãn thật |
| 2 | Quá ít nguồn kiểm thử nên KTC rộng, C5–C7 ra "chưa đủ bằng chứng" | Nêu trước; báo ΔF2 từng nguồn; không ép kết luận |
| 3 | Thêm thông số sau khi thấy kết quả | Mục 5.1; ghi "thăm dò" |
| 4 | Lộ thông tin qua biểu đồ hay log | Mục 2 (ẩn danh) và mục 6 |
| 5 | M12 là định nghĩa của dự án, không phải của TAB | Ghi rõ trong báo cáo, không viện dẫn như thông số chuẩn |

## 10. Tiến độ G1 (10/12)

Đã viết và có test (dữ liệu giả, 10 test của `test_kiem_dinh_b.py` qua; eval 63 qua): M9 macro F2, M10 recall theo thực thể qua mọi lần nhắc, M11 nhóm trực tiếp/gián tiếp (`IDENTIFIER_GROUPS`, chốt cùng mã nguồn nên nằm trong băm khóa), M12 in trong báo cáo; biểu đồ K4–K11 (PNG 300 dpi + SVG); nguồn trong biểu đồ đổi thành N1..., bảng đối chiếu ghi `source_alias_PRIVATE.json` (chỉ ở máy). M14/K12 và M15/K13 chưa làm. Đã dựng lại notebook với mã mới. Chưa chạy trên Colab.

## 11. Quyết định 10/12 và bước chạy thử (G2)

- Trưởng nhóm chốt: nhóm trực tiếp/gián tiếp giữ như `IDENTIFIER_GROUPS`; tên nguồn ẩn danh N1, N2... theo thứ tự chữ cái. Nhãn đã gán bằng comment Word, các tệp trên Drive đã có comment; Drive có cả `.docx` và `.pdf`.
- **PDF (cập nhật cùng ngày):** PDF riêng có vùng bôi vàng kèm comment mã nhãn nay được đọc (`eval/pdf_sang_nhan.py`, PyMuPDF). Chữ PDF trích đúng như `read_document` của engine (`get_text("dict", sort=True)`, mỗi dòng NFC + "\n"), nên đo đúng đường PDF của sản phẩm; chú thích không đổi chữ. PDF cùng tên với `.docx` trong cùng thư mục vẫn tự bị bỏ (giữ bản Word). Bản PDF của một Word nhưng **khác tên** sẽ thành tài liệu riêng không có nhãn: bước nhãn dừng và liệt kê tài liệu thiếu nhãn (kèm đường dẫn), khi đó cho tên tệp vào `EXCLUDE` (loại khỏi phiên) hoặc `NEGATIVES` (nếu thật sự không có thực thể). Tệp Excel/DOC/TXT vẫn bị loại và báo ở bước kiểm kê. Giới hạn: trang xoay, PDF ảnh (cần OCR), vùng bôi qua hai cột hoặc không liền mạch (báo lỗi); vùng bôi không có comment là lỗi; comment không phải mã nhãn bị bỏ qua như nhãn dư.
- **Dữ liệu giả để chạy thử:** `python scripts/sinh_du_lieu_gia_kiem_dinh.py --ra eval/runs/du_lieu_gia_kiem_dinh` tạo 23 `.docx` giả có comment (4 nguồn `nguon-gia-1..4`, `nguon-gia-1` là tập phát triển, 19 nhóm kiểm thử, có nhãn dư `NGAY_KY` và một biên bản âm tính). Đã kiểm kê và chuyển nhãn thành công trên bộ này. Cách chạy thử: tải thư mục lên Drive riêng, **dùng `RUN_ID` khác** (ví dụ `thu_nghiem_1`, không dùng `kiem_dinh_b_1` để không khóa/đo nhầm phiên thật), đặt `DATA_DRIVE_FOLDER_ID` là thư mục giả, `DEV_SOURCES=["nguon-gia-1"]`, `NEGATIVES=["bien-ban-trong.docx"]`, `GOLD_REVIEWED=True`. Kết quả chỉ để kiểm quy trình và biểu đồ, không phải số đo.

## 12. Nhãn PDF gán bằng "Thêm nhận xét" trong Drive

Trưởng nhóm làm nhãn PDF trên Drive: chọn chữ ("bôi đen") rồi "Thêm nhận xét". Đó là **nhận xét của Google Drive, không nằm trong tệp PDF**; tệp PDF tải về không có chú thích, nên bộ đọc vùng bôi vàng (mục 11) không thấy gì. Bản sửa:

- `download_folder(..., with_comments=True)` gọi Drive API (`comments.list`) cho từng PDF và lưu `<tệp>.pdf.drive_comments.json` cạnh tệp: nội dung nhận xét (mã nhãn), đoạn chữ đã chọn (`quotedFileContent.value`), `anchor`, trạng thái; bỏ tên và email người viết.
- `pdf_sang_nhan` tìm đoạn chữ đã chọn trong chữ trích PDF để đổi thành vị trí ký tự: xử lý đoạn dài trước đoạn ngắn (để "An" không đè lên "Nguyễn Văn An"); khoảng trắng và xuống dòng khác nhau không ảnh hưởng; nếu một giá trị xuất hiện m lần mà có k nhận xét thì gán cả m lần và cảnh báo (đúng hướng dẫn "gán ở mọi lần nhắc"); nhận xét không có đoạn trích, đoạn không tìm thấy, hoặc một đoạn có nhiều nhãn khác nhau là lỗi. Cùng lúc vẫn đọc vùng bôi vàng nhúng trong PDF (nếu có).
- Notebook có `READ_DRIVE_COMMENTS = True` và in **tóm tắt cấu trúc** sau khi tải (số PDF, số nhận xét, bao nhiêu nhận xét có đoạn trích, số nhận xét theo nhãn, tên các khóa của `anchor`), không in chữ.

**Chưa kiểm chứng với Drive thật:** việc Drive có trả `quotedFileContent` cho nhận xét trên PDF, và định dạng `anchor`, tôi không xác nhận được (không mở dữ liệu của trưởng nhóm). Bản tóm tắt ở trên sẽ cho biết ngay. Nếu phần lớn nhận xét không có đoạn trích thì không xác định được vị trí; khi đó phương án dự phòng là bôi vàng bằng công cụ PDF (Adobe/Edge/Foxit, chú thích nằm trong tệp) rồi tải lại. Kết quả phụ thuộc quyền: tài khoản Colab phải xem được nhận xét của tệp (chủ sở hữu hoặc được chia sẻ). Muốn tải lại nhận xét sau khi đã tải dữ liệu: xóa thư mục dữ liệu của phiên rồi chạy lại ô tải.

## 13. Quyết định 10/12: phương án A, kiểm kê dữ liệu cập nhật

- **Trưởng nhóm chốt: không chia tập nhỏ, toàn bộ tài liệu làm kiểm thử (phương án A, không chỉnh luật).** Notebook mặc định `PLAN="A"`, không có tập phát triển; đổi tên thành `eval/notebooks/ViGuard_KiemDinh_ThongKe.ipynb` (30 ô). `hop-dong-hien-phat` đã từng bị chạy mô hình dựng sẵn một lần (09/12) nên phải nêu khi báo cáo.
- **Họ mẫu độc lập:** `ten`, `ten(1)`, `ten(2)` là biến thể của cùng một mẫu. Bootstrap nay lấy mẫu theo họ mẫu trong từng nguồn; hoán vị đổi nhãn nguyên họ mẫu (exact khi ≤ 14 họ, nếu nhiều hơn dùng Monte Carlo); ngưỡng `min_test_groups` tính theo họ mẫu.
- **customXML:** 21 tệp Word có `customXML` (19 xuất từ Google Docs, 2 là danh mục tài liệu tham khảo; phần Google Docs là chuỗi base64/ASCII không có chữ Việt hay chuỗi số dài). Notebook có `DROP_CUSTOM_XML=True`: bỏ phần này khi đọc (chỉ cho đo đạc; sản phẩm vẫn từ chối loại tệp này, cần ghi trong giới hạn).
- **Kiểm kê (số đếm, 10/12 sau khi trưởng nhóm bổ sung dữ liệu):** 54 tài liệu, **24 họ mẫu** (SFSV 18 tài liệu/6 họ, hien-phat 9/9, tay-a 25/7, ca-nhan 2/2). Nhãn đọc ra cho 51/54; thiếu 3 (2 PDF có vùng bôi không liền mạch, 1 Word có vùng bôi vắt qua nhiều đoạn hoặc ô bảng). Thực thể 596: HO_TEN 147, DIA_CHI 132, TO_CHUC 109, SDT 75, MST 73, CCCD 34, CMND 12, STK 11, EMAIL 3 (EMAIL dưới 10 nên chỉ báo số đếm). Chưa chạy dự đoán.
