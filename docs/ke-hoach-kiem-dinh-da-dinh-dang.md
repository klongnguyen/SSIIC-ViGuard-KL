# Kế hoạch kiểm định chất lượng ViGuard đa định dạng

Ngày lập: 10/12/2026. Phạm vi: DOCX, PDF chữ, PDF scan, PNG/JPEG và XLSX E1 trên bản cơ sở PyMuPDF/PaddleOCR/GLiNER hiện hành. Đây là kế hoạch cho phiên đánh giá mới; kết quả VL03 và tiến độ 17/21 giữ nguyên.

Mục tiêu là đo đúng khả năng nhận diện PII và mức bảo vệ tài liệu sau mở rộng định dạng. Đánh giá riêng chất lượng đọc chữ, nhận diện thực thể, định vị và bản xuất để xác định lỗi nằm ở khâu nào. Kết quả tự động và kết quả có người sửa tay phải có bảng riêng.

## 1. Câu hỏi và phạm vi kết luận

| Câu hỏi | Bằng chứng cần thu |
|---|---|
| ViGuard nhận diện PII tốt đến đâu trên từng định dạng? | Precision, Recall, F1, F2, micro/macro, KTC 95%, số nguồn và số thực thể |
| ViGuard đầy đủ có tốt hơn các cấu hình thành phần? | Chênh lệch F2 trên cùng nguồn, KTC cặp, p hoán vị và p sau Holm |
| OCR mất dấu ảnh hưởng bao nhiêu? | CER, độ chính xác nguyên chuỗi PII và chênh lệch với văn bản chuẩn trên cùng nguồn |
| Vùng che có thật sự phủ hết PII? | Che kín/lộ một phần/lộ hoàn toàn trên nguồn gốc và pixel bản xuất |
| Hệ thống có né tài liệu khó bằng cách chặn hoặc che cả trang? | Tỷ lệ đọc thành công, chặn xuất, xuất được, che cả trang và giữ nội dung hữu ích |
| XLSX có bắt đúng dữ liệu và đúng nơi? | Recall/F2 theo ô và loại vùng; độ chính xác sheet/ô/ghi chú, kiểm tra nguồn không bị sửa |
| Bản mới có làm giảm chất lượng DOCX? | So sánh bản mới với bản tham chiếu trên cùng bộ DOCX mới, báo ΔF2 và Δche kín |

Phần mở rộng hiện tại chủ yếu bổ sung đường đọc tài liệu và OCR; chưa có bằng chứng GLiNER đã được huấn luyện lại hay đổi trọng số. Báo cáo dùng tên “chuỗi xử lý đa định dạng”. Granite, Surya và Vintern là đợt nghiên cứu sau, không đưa vào danh sách model đã nghiệm thu.

## 2. Thiết kế dữ liệu và đơn vị độc lập

### 2.1. Bộ dữ liệu đề xuất

Phương án khởi đầu là **60 nguồn độc lập: 20 phát triển và 40 kiểm tra**, phân bổ như sau. Đây là ngân sách thu thập, chưa phải cỡ mẫu đã bảo đảm lực kiểm định.

| Luồng chính của nguồn | Phát triển | Kiểm tra | Trường hợp phải có |
|---|---:|---:|---|
| DOCX | 5 | 10 | Đoạn/bảng, header/footer, hộp chữ, chú thích, metadata |
| PDF chữ | 5 | 10 | Một/nhiều cột, bảng, trang xoay, PDF có cả chữ và ảnh |
| PDF scan và PNG/JPEG | 5 | 10 | Có dấu, chữ nhỏ, scan sạch/xấu, số định danh, ảnh xoay |
| XLSX E1 | 5 | 10 | Sheet/hàng/cột ẩn, số 0 đầu, công thức, ghi chú/liên kết, header/footer |
| **Tổng nguồn** | **20** | **40** | |

Nguồn là một nội dung độc lập; nhiều trang, bản DOCX/PDF/ảnh và bản giảm chất lượng của cùng nguồn không làm tăng số nguồn. Nếu các nội dung dùng chung mẫu gần như giống hệt, gộp thành `group_id` theo họ mẫu/nguồn và dùng nhóm lớn hơn này khi chia tập, bootstrap và hoán vị. Báo cả số tệp, nguồn và nhóm độc lập; 40 nguồn có thể còn ít hơn 40 nhóm.

Trong tập PDF/scan, tạo cặp cùng nội dung ở dạng văn bản chuẩn, PDF chữ và scan khi hợp lý. Chọn trước một bản điều kiện chính cho mỗi nguồn; các biến thể khác phục vụ phân tích độ bền. Không gộp mọi biến thể vào điểm tổng rồi xem chúng là các quan sát mới. Bộ đối chứng cùng nội dung và tập đa dạng tự nhiên được trình bày riêng.

Không chuyển bảng tính sang DOCX rồi coi đó là đối chứng tương đương cho toàn bộ chức năng Excel. Với XLSX, đối chiếu cùng workbook và đáp án theo vị trí nguồn.

### 2.2. Độ phủ và tính độc lập

- Bao phủ các loại nhãn mà bản chốt hỗ trợ: họ tên, tổ chức, địa chỉ, điện thoại, email, STK, CCCD, CMND, MST, số thẻ, mã dự án và Q16 hộ chiếu/BHXH/BHYT. Công bố danh sách nhãn chính thức trong protocol.
- Mục tiêu thu thập cho loại thường gặp: ít nhất 30 lần xuất hiện trên ít nhất 10 nhóm kiểm tra. Với loại hiếm, cố gắng có ít nhất 10 lần trên 5 nhóm; đây vẫn chỉ là phân tích thăm dò khi KTC rộng. Không coi 30 thực thể trong một bảng là 30 mẫu độc lập.
- Khoảng 20% nguồn kiểm tra không có PII thuộc phạm vi chính sách, phân bố qua các luồng. Đo báo động giả trên tài liệu âm tính; không tự chấm tài liệu rỗng thành F2 = 1.
- Tách theo nguồn/họ mẫu trước khi tạo các biến thể; không để một bản PDF trong phát triển và ảnh của nó trong kiểm tra. Kiểm tra trùng nội dung và gần trùng theo quy tắc đã chốt.
- VL03 chỉ là bộ hồi quy/phát triển đã biết. Tập giữ riêng 20 tài liệu/448 thực thể chưa duyệt và đã có giới hạn độc lập Q16/bảng không tự động trở thành tập kiểm tra độc lập mới.
- Dùng dữ liệu giả có cấu trúc thực tế và thông tin xuất xứ. Người soạn dữ liệu mới ưu tiên khác người chỉnh luật. Không mở tài liệu thực, output hoặc holdout bị cấm. Tài liệu thực chỉ có thể tham gia trong một phạm vi được trưởng nhóm cho phép riêng, do trưởng nhóm thao tác.

### 2.3. Nhãn đáp án

Hai người gán nhãn độc lập toàn bộ tập kiểm tra trước khi xem dự đoán; phân xử bất đồng thành đáp án cuối. Nếu chỉ đủ người để gán nhãn chéo một phần, chốt trước một mẫu phân tầng ít nhất 25% nguồn, báo rõ tỷ lệ thực tế; phần còn lại được một người gán và người khác duyệt.

Mỗi thực thể cần `entity_id`, loại, giá trị chuẩn, vị trí bắt đầu/kết thúc trong bản chép chuẩn và vị trí nguồn. PDF/ảnh dùng trang cùng vùng chữ hoặc mặt nạ nét chữ; XLSX dùng sheet, ô và loại nội dung như giá trị/ghi chú/liên kết. Một thực thể có thể có nhiều vùng. Thông tin không đọc được được đánh dấu theo hướng dẫn trước khi chạy, thống kê riêng và giữ nguyên trong mẫu số hoàn tất tác vụ.

Đáp án OCR phải được chép từ nguồn gốc, không lấy chuỗi OCR làm đáp án. Đặc biệt kiểm tra dấu tiếng Việt, chữ số, số 0 đầu, giá trị Excel đã bị làm tròn và công thức có kết quả động. Bộ E1 chỉ cam kết quét chuỗi công thức được lưu, không tính lại kết quả.

Báo đồng thuận khớp chặt span bằng Precision/Recall/F1 và số bất đồng theo loại trước phân xử. Với vùng ảnh, báo mức giao/độ phủ theo quy tắc cố định. Kappa chỉ bổ sung khi đã xác định đơn vị token/BIO hoặc vùng chung; không tính từ hai danh sách span có số phần tử khác nhau.

### 2.4. Cỡ mẫu và lịch sát hạn

Chạy thử kỹ thuật trên 20 nguồn phát triển để ước lượng thời gian và biến thiên giữa nhóm. Trước khi mở tập kiểm tra, dùng phân bố chênh lệch theo nhóm để mô phỏng lực kiểm định cho ΔF2 mục tiêu 0,03, α sau hiệu chỉnh và power mục tiêu 80%; khảo sát các mức 10/20/30/50 nhóm cho mỗi luồng. Tính lại toàn bộ micro F2 trong mỗi lần mô phỏng, giữ phụ thuộc trong nhóm và kiểm tra độ nhạy với các giả định. Kết quả pilot nhỏ chỉ hỗ trợ lập ngân sách.

Nếu 40 nguồn chưa đủ lực, tăng số nhóm trước khi chạy kiểm tra hoặc công bố đây là đánh giá thăm dò. Không kiểm tra p nhiều lần rồi thu thập đến khi p < 0,05. Với mốc hồ sơ 11–12/12, ưu tiên một bộ nhỏ đã duyệt đầy đủ và báo KTC/giới hạn; không hứa có kiểm định xác nhận đủ lực trong thời gian này.

## 3. Cấu hình và phép so sánh

### 3.1. Nhận diện PII

Giữ năm cấu hình tương ứng bộ benchmark hiện có: Regex, GLiNER thuần, GLiNER hậu xử lý, Regex + GLiNER và ViGuard đầy đủ. Ghi chính xác hàm thực thi, tập nhãn, ngưỡng, quy tắc và chính sách từng cấu hình. Quy tắc regex/từ khóa phòng ban có trong đối chứng nào phải được công bố; tên cấu hình không thay thế mô tả mã.

Trên từng tệp, mọi cấu hình dùng cùng bản trích/OCR và cùng protocol chuẩn hóa. So sánh này đo phần nhận diện sau đường đọc chung. Chạy thêm ViGuard với bản chép chuẩn của cùng nguồn để đo mức giảm do trích xuất/OCR; gọi đây là điều kiện tham chiếu có chữ đúng, không phải hệ thống có thể triển khai tự động.

Trên DOCX, so sánh bản mới với snapshot tham chiếu `0d85c89` nếu snapshot đó được xác minh là bản trước thay đổi cần đo. Bản cũ chưa hỗ trợ PDF/scan không được chấm 0 rồi dùng làm bằng chứng model mới tốt hơn. Báo khả năng hỗ trợ file và chất lượng nhận diện thành hai kết quả khác nhau.

### 3.2. OCR và đọc tài liệu

Phiên đầu đánh giá Paddle Latin v5 hiện hành, giữ revision/hash trong manifest model đã có. Điều kiện scan đề xuất: ảnh sạch tương đương 300 dpi, mức giảm 150 dpi, xoay ±3 độ và JPEG nén; thông số tái tạo phải được chốt trên phát triển và phù hợp giới hạn pixel của ứng dụng. Không thay đổi ngưỡng trên tập kiểm tra.

Nếu thử checkpoint đủ dấu hoặc Granite/Surya/Vintern sau này, thực hiện một protocol mới, so với bản cơ sở trên cùng nhóm nguồn còn phù hợp và có vị trí gốc. Đầu ra sinh chữ không ánh xạ được về trang không được xem là đã giải quyết bài toán che dữ liệu.

### 3.3. Tự động và có người duyệt

1. **Tự động:** chấm dự đoán và vùng che do hệ thống tự đề xuất, không thêm/bỏ vùng tay. Tài liệu có thể bị chặn xuất; ghi trạng thái đó. Có thể lưu mặt nạ đề xuất để phân tích bảo vệ, nhưng không gọi đó là bản xuất thành công.
2. **Quy trình người dùng:** người duyệt xem ảnh gốc, sửa vùng rồi xuất theo ứng dụng. Đo chất lượng bản xuất, thời gian, số thực thể/vùng thêm, sửa, bỏ và số lần che cả trang. Người duyệt không nhìn đáp án kiểm tra; nếu chính người biết đáp án thực hiện, kết quả chỉ là thăm dò khả năng thao tác.

Không dùng số liệu sau duyệt để tuyên bố Recall/F2 tự động của model. Kiểm tra chức năng “chặn xuất” cũng không thay thế đo chất lượng nhận diện.

## 4. Chỉ số và quy tắc chấm

### 4.1. Chất lượng đọc chữ

| Chỉ số | Cách tính và diễn giải |
|---|---|
| CER | `(S + D + I) / N` trên ký tự chuẩn; gộp số lỗi và ký tự trước khi chia. CER có thể lớn hơn 1 khi nhiều ký tự chèn |
| WER theo token cách trắng | Cùng công thức trên token; tiếng Việt có từ nhiều âm tiết nên ghi rõ cách tách, không gọi đây là phân đoạn từ ngôn ngữ học |
| Đúng nguyên chuỗi PII | Số thực thể có toàn bộ chuỗi được đọc đúng / tất cả thực thể nguồn; chữ bị mất cũng là sai |
| Độ phủ nội dung nguồn | Số vùng chữ/thực thể nguồn được trích và định vị / số vùng/thực thể chuẩn |
| Lỗi dấu và chữ số | Tỷ lệ thay/xóa/chèn trên ký tự có dấu và trên chữ số, tách tên/địa chỉ với các định danh |

Chấm chính sau NFC, giữ dấu và chữ số; chỉ chuẩn hóa xuống dòng/khoảng trắng theo quy tắc cố định. Phụ lục có thể thêm kết quả không dấu để chẩn đoán, nhưng không dùng nó thay kết quả tiếng Việt có dấu. Chốt thứ tự đọc chuẩn trước; báo riêng lỗi đảo thứ tự cột/bảng. CER/WER không thay thế Recall/F2 PII. Định nghĩa CER theo [Hugging Face Evaluate](https://huggingface.co/spaces/evaluate-metric/cer/blob/main/README.md).

### 4.2. Chất lượng nhận diện

Với TP đúng, FP bắt thừa, FN bỏ sót:

`Precision = TP/(TP+FP)`; `Recall = TP/(TP+FN)`; `F1 = 2TP/(2TP+FP+FN)`; **`F2 = 5TP/(5TP+FP+4FN)`**.

F2 ưu tiên bỏ sót qua hệ số 4 của FN trong công thức; không diễn giải nó thành một chi phí tiền tệ hay cam kết bảo mật. Công thức tham chiếu [scikit-learn](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.fbeta_score.html).

Phải có hai cách chấm:

- **NER trên chữ đầu vào:** khớp chặt đầu/cuối/loại trên bản chữ mà các cấu hình cùng nhận; đáp án chiếu sang bản chữ bằng quy tắc cố định. Báo tỷ lệ đáp án chiếu được. Đây là chỉ số có điều kiện, không tự bao gồm PII đã mất hoàn toàn khi đọc file.
- **Từ file gốc đến nhận diện:** mẫu số giữ mọi PII gốc thuộc phạm vi. Dự đoán phải đúng loại, đúng lần xuất hiện/vị trí nguồn và đúng nguyên chuỗi sau chuẩn hóa đã chốt. OCR làm mất/sai PII dẫn đến FN; dự đoán không khớp dẫn đến FP. Chỉ số này là **F2 chính** khi so sánh chất lượng toàn chuỗi.

PDF/ảnh không so trực tiếp offset của hai bản OCR khác nhau. Cần bộ căn chỉnh văn bản/vùng về nguồn chung, không dựa vào nhãn PII để chọn kết quả thuận lợi. Chốt thuật toán, ngưỡng và cách phá hòa trên tập phát triển; ghép tối đa một-một giữa dự đoán và đáp án. Trường hợp không căn chỉnh được giữ thành FP/FN và lỗi định vị, không bỏ tài liệu. Với XLSX ghép theo sheet/ô/loại nội dung và vị trí bên trong, tránh ghép nhầm cùng một số xuất hiện ở nhiều ô.

Báo thêm khớp chồng lấn có điều kiện trên chữ để phân tích ranh giới; nó không chứng minh đã che hết. Với ảnh có thể báo phụ chỉ số phát hiện đúng loại/đúng vùng dù đọc sai chuỗi; đặt tên riêng, không trộn với F2 khớp chặt. Độ phủ vùng tham khảo không dùng IoU làm thước đo duy nhất vì bản hiện tại che cả dòng.

Xuất micro P/R/F1/F2; macro F1/F2 theo danh sách loại có đáp án được chốt; từng loại và từng định dạng kèm TP/FP/FN, số thực thể và số nhóm có loại đó. Loại không có đáp án là N/A, kèm số FP, không chấm 100%. Chỉ số không xác định báo N/A và quy tắc xử lý; không bỏ FP trên nguồn âm tính khỏi micro.

### 4.3. Bảo vệ và tính dùng được

| Chỉ số | Mẫu số và quy tắc |
|---|---|
| Che kín tự động | Mọi ký tự/nét chữ PII nguồn được phủ bởi hợp các vùng tự đề xuất / mọi PII nguồn; không xét loại |
| Lộ một phần và lộ hoàn toàn | Còn một phần nét chữ; hoặc không nét chữ nào bị che. Ba nhóm cùng che kín phải cộng thành 100% |
| Tài liệu xuất còn lộ | Bản xuất có ít nhất một PII còn đọc được / số bản xuất thực sự, kèm số trên toàn bộ đầu vào |
| Tỷ lệ xuất và chặn | Đầu vào được xuất, bị chặn, bị từ chối, timeout/lỗi, chia rõ lý do; báo toàn bộ mẫu số |
| Thành công tác vụ | Tài liệu xuất đủ trang, mọi PII thuộc phạm vi được che kín và mức che thừa không quá ngưỡng hữu dụng đã chốt / tất cả đầu vào thuộc phạm vi |
| Che thừa nội dung | Ký tự/nét chữ ngoài đáp án bị che / mọi ký tự/nét chữ ngoài đáp án; báo thêm diện tích ngoài vùng PII bị che |
| Công duyệt tay | Thời gian, số vùng thêm/sửa/bỏ, tỷ lệ tài liệu cần sửa và tỷ lệ trang bị che toàn bộ |
| XLSX đúng vị trí | TP có đúng sheet/ô/loại vùng; báo riêng ghi chú, ẩn, công thức, metadata |

Với dữ liệu sinh, lưu mặt nạ nét chữ chuẩn và đối chiếu vùng đã thay pixel; với tài liệu có nhãn vùng, kiểm tra hình học và kiểm tra thị giác trên bản render. Bounding box rộng chỉ là chỉ số thay thế, không chứng minh từng nét chữ đã biến mất. Dùng cùng ngưỡng/tolerance cố định cho mọi cấu hình. Nguồn bị chặn không được tự tính là đã che kín hoặc đã xuất an toàn.

Che cả dòng có thể làm tăng che kín và che thừa cùng lúc; phải đặt hai chỉ số cạnh nhau. Trang che đen toàn bộ không đủ để chứng minh chất lượng tốt. XLSX E1 không có chỉ số “workbook đã che sạch” vì không xuất workbook.

Bản PDF xuất được kiểm tra lớp chữ, ảnh nguồn có thể phục hồi, metadata/đính kèm và pixel; OCR lại chỉ là phép kiểm tra bổ sung vì OCR không đọc ra không có nghĩa người đọc không thấy. Kiểm tra DOCX bao gồm các phần XML thuộc phạm vi hỗ trợ. Kiểm tra nguồn XLSX không đổi hash và hành vi từ chối phần chưa hỗ trợ. Đây là các tiêu chí kiểm chứng chức năng riêng với F2.

### 4.4. Thời gian và tài nguyên

Đo riêng đọc/render, OCR, NER, định vị/xuất và toàn chuỗi; thời gian người duyệt tách khỏi thời gian máy. Báo median, p95, RAM đỉnh và VRAM nếu có, số trang/độ phân giải/số ký tự. Tách nạp lạnh và các lượt sau nạp; worker OCR hiện khởi tạo theo trang nên phần đó vẫn nằm trong độ trễ thực tế. Chạy thứ tự cấu hình được cân bằng/ngẫu nhiên, ít nhất 3 lượt thời gian trên cùng máy khi khả thi; các lượt lặp không tăng cỡ mẫu chất lượng. Với ít nguồn, p95 chỉ là ước lượng mô tả chưa ổn định.

## 5. Kiểm định thống kê

### 5.1. KTC và so sánh cặp

- KTC 95% bằng bootstrap **theo nhóm nguồn**, 10.000 lượt, seed cố định. Lấy lại cả nhóm cùng mọi biến thể, nhãn và dự đoán; giữ phân tầng luồng chính khi ước lượng điểm tổng. Tính lại tỷ số gộp TP/FP/FN trong từng lượt, không lấy trung bình F2 tài liệu thay micro F2.
- Báo ΔF2, ΔRecall, Δche kín và ΔCER bằng điểm phần trăm khi là tỷ lệ; ghi rõ chiều tốt hơn. Khi so A/B, dùng cùng chỉ số nhóm ở mỗi lượt bootstrap. KTC theo loại phải báo số nhóm có hỗ trợ và số lượt hợp lệ.
- Với tỷ lệ toàn đúng hoặc toàn sai, bootstrap có thể cho KTC suy biến. Báo rõ hạn chế; không suy “chắc chắn 100%”. Nếu dùng Wilson/nhị thức, chỉ áp dụng trên các đơn vị thực sự độc lập phù hợp, không thay nhóm bằng từng thực thể.
- p hai phía từ hoán vị cặp: hoán đổi **toàn bộ đầu ra A/B trong một nhóm** rồi tính lại micro F2. Exact khi số nhóm ≤14; nếu lớn hơn, 99.999 lượt Monte Carlo, hiệu chỉnh `(b+1)/(B+1)`. Giả định nhóm độc lập và đầu ra có thể hoán đổi dưới H0 phải được nêu. Không dùng tỷ lệ đuôi bootstrap làm p-value.
- Bộ CER/F2, dữ liệu nhiều trang và nhiều biến thể đều dùng cùng đơn vị nhóm; không dùng McNemar độc lập trên mọi thực thể hoặc t-test mọi trang làm mặc định. Cách chọn kiểm định cần phù hợp thiết kế, theo [Dror và cộng sự](https://aclanthology.org/P18-1128/).

### 5.2. Họ giả thuyết xác nhận

Chốt một họ chính gồm **12 so sánh**: ViGuard đầy đủ với 4 cấu hình còn lại, ở 3 luồng mở rộng PDF chữ, scan/ảnh và XLSX. Đích là F2 từ nguồn gốc đã định nghĩa ở mục 4.2. H0 là không có khác biệt theo giả định hoán đổi; kiểm định hai phía, α của họ = 0,05. Hiệu chỉnh Holm trên cả 12 p, kể cả kết quả bất lợi; không chỉ hiệu chỉnh những hàng đẹp. Cách hiệu chỉnh tham chiếu [statsmodels](https://www.statsmodels.org/stable/generated/statsmodels.stats.multitest.multipletests.html).

Các KTC 95% trên biểu đồ là KTC từng so sánh, không phải KTC đồng thời đã hiệu chỉnh. Kết luận ưu thế xác nhận cần p sau Holm <0,05, dấu Δ đúng chiều và độ lớn có ý nghĩa thực tế. ΔF2 = +0,03 là mức tăng đáng quan tâm ban đầu để lập cỡ mẫu, không phải kết quả đã có hay quy chuẩn ngành.

Các phân tích theo nhãn, điều kiện scan, tương quan CER–Recall và chữ chuẩn so với OCR là phân tích phụ/thăm dò. Nếu muốn đưa chúng thành tuyên bố xác nhận, khai báo thêm giả thuyết và hiệu chỉnh toàn bộ họ liên quan **trước** phiên chạy, không tách họ sau khi biết p.

Đối chiếu DOCX cũ/mới trước hết báo Δ và KTC như kiểm tra hồi quy. p lớn không chứng minh tương đương. Nếu cần tuyên bố không kém hơn, lập protocol riêng trước đo với biên suy giảm tối đa đề xuất 0,01 F2, kiểm định một phía và cỡ mẫu phù hợp; biên này cần trưởng nhóm quyết định trước khi xem tập kiểm tra.

### 5.3. Gộp và diễn giải

Luôn ưu tiên kết quả từng luồng; điểm tổng chỉ bổ sung. Khi gộp, định trước trọng số các luồng và dùng một điều kiện chính/nguồn; không để số bản scan sinh thêm quyết định trọng số. Không gộp chất lượng bản xuất của PDF với khả năng cảnh báo XLSX thành một tỷ lệ an toàn chung.

Báo cả mức cải thiện, KTC, p gốc, p Holm, số nhóm và số thực thể. p ≥0,05 nghĩa là chưa có đủ bằng chứng trong thiết kế này; không có nghĩa hai cấu hình như nhau. Chênh lệch hai điểm trên hai tập khác nhau, hoặc hai KTC chồng nhau, không thay cho so sánh cặp. Kết quả trên dữ liệu giả chỉ hỗ trợ phạm vi dữ liệu đã mô tả.

## 6. Bộ biểu đồ cần xuất

| Mã | Biểu đồ | Nội dung và mục đích | Ưu tiên |
|---|---|---|---|
| M1 | Điểm F2 và KTC theo định dạng | Panel DOCX/PDF chữ/scan/XLSX; 5 cấu hình, kèm n nhóm/thực thể | Slide |
| M2 | Forest plot ΔF2 | 12 so sánh chính, đường 0, KTC cặp và p Holm; ghi KTC chưa hiệu chỉnh đồng thời | Slide |
| M3 | Recall theo loại PII | Điểm + KTC nhóm, ghi số thực thể và số nhóm; tách tên/địa chỉ với định danh | Slide |
| M4 | Thanh 100% mức bảo vệ | Che kín/lộ một phần/lộ hoàn toàn trên mặt nạ tự động; kết quả sau duyệt ở panel riêng | Slide |
| M5 | CER và đúng chuỗi PII | Theo ảnh sạch, giảm độ phân giải, xoay, nén; có điểm từng nhóm | Báo cáo |
| M6 | Ma trận nhầm lẫn PII | Đáp án × dự đoán, có bỏ sót/bắt thừa; chú thích sai ranh giới không phải TP chặt | Báo cáo |
| M7 | Mất chất lượng qua từng khâu | Điểm cặp chữ chuẩn → trích/OCR → nhận diện → mặt nạ/bản xuất; không coi các metric khác đơn vị là một thang | Slide |
| M8 | Phân bố kết quả tác vụ | Xuất đạt tiêu chí, xuất còn lộ/che thừa quá mức, bị chặn, lỗi; kèm tỷ lệ che cả trang | Slide |
| M9 | Mức giảm khi scan xấu | ΔF2/Δche kín và KTC so với ảnh sạch trên cùng nguồn | Báo cáo |
| M10 | Chất lượng và chi phí | Scatter F2–giây/trang, kích thước điểm là RAM; panel thời gian theo khâu | Báo cáo |
| M11 | Công duyệt tay | Điểm/boxplot thời gian và số vùng sửa theo định dạng; kèm số người và thiết kế duyệt | Báo cáo |
| M12 | Excel theo vị trí nội dung | Recall/F2 và số lỗi định vị cho ô thường/ẩn/ghi chú/liên kết/công thức/metadata | Báo cáo |

M1–M4, M7–M8 là bộ tối thiểu cho trình bày; M5 và M12 phải có trong phụ lục vì trực tiếp liên quan phần mới. Không tạo số hay biểu đồ kết quả trước khi có nhãn đã duyệt và dự đoán hợp lệ. Nếu dùng hình bố cục minh họa, ghi rõ chưa có dữ liệu đo.

Mọi hình ghi phiên bản, tập dữ liệu, tự động hay sau duyệt, số nhóm và mẫu số. Dùng màu cấu hình nhất quán, điểm gốc bên cạnh phân bố khi mẫu ít, tỷ lệ F2/Recall hiển thị toàn thang 0–1. Xuất PNG 300 dpi, SVG/PDF vector và CSV số gốc. Tệp công bố chỉ chứa số tổng hợp và ví dụ giả được duyệt.

Không đặt ROC/AUC hay accuracy ký tự “không phải PII” làm chỉ số chính: số âm tính áp đảo và hệ thống lai không có thang xác suất chung. PR/ngưỡng chỉ vẽ trên phát triển khi có cách tạo ứng viên và score thống nhất; không trộn confidence OCR, GLiNER và regex thành một xác suất. Nếu khảo sát score OCR, có thể vẽ score so với tỷ lệ đọc đúng theo nhóm để kiểm tra mất dấu dù score cao.

## 7. Phần mã cần bổ sung trước khi chạy

| Đã có | Cần bổ sung cho đa định dạng |
|---|---|
| `eval/metrics.py`: P/R/F1/F2 span, mức bảo vệ trên chữ | Đáp án theo nguồn, CER/WER, mặt nạ và kiểm tra bản xuất, vị trí XLSX |
| `eval/benchmark_stats.py`: bootstrap/cặp/hoán vị/Holm | Đơn vị `group_id`, phân tầng, nhiều biến thể, nhiều thước đo và bảng đếm nguồn chung |
| `eval/benchmark_session.py`: protocol, model hash, checkpoint | Runner gọi đúng adapter hiện hành và ghi từng khâu, cảnh báo/chặn/lỗi, vùng nguồn |
| `eval/benchmark_plots.py`: biểu đồ từ bảng | M1–M12 theo luồng, dữ liệu nguồn và trạng thái tự động/sau duyệt |
| Notebook hiện có phục vụ dữ liệu chữ | Notebook đa định dạng riêng, không ghi đè notebook/output trưởng nhóm |

`align_records()` hiện yêu cầu văn bản và gold giống nhau. Vì thế không thể đưa thẳng hai đầu ra OCR khác nhau vào phép so sánh cặp hiện có. Cần chấm mỗi đầu ra về cùng nguồn trước rồi so các số đếm/đơn vị nguồn; giữ phép so sánh trên chữ chung cho thí nghiệm NER thuần.

Runner phải dùng đúng PyMuPDF/Paddle và quy tắc ứng dụng hiện hành, kể cả chuẩn hóa, dòng che, cảnh báo và giới hạn tài nguyên. Với XLSX cần ghi ranh giới `units`/vị trí, không nối chữ tùy ý rồi tuyên bố có ngữ cảnh bảng đầy đủ. Kiểm thử bộ chấm bằng dữ liệu giả có đáp án biết trước, đặc biệt OCR mất cả PII, số lặp ở nhiều ô, dòng có nhiều PII, che cả trang và tệp bị chặn. Đây là hạng mục triển khai tiếp theo, chưa phải tính năng đã viết trong lượt lập kế hoạch.

## 8. Trình tự chạy và hồ sơ bàn giao

| Bước | Người thực hiện | Điều kiện hoàn tất |
|---|---|---|
| 1. Chốt thiết kế | Trưởng nhóm và người duyệt độc lập | Chọn nguồn, nhãn, số nhóm, họ giả thuyết, chuẩn hóa, matching và tiêu chí hữu dụng |
| 2. Chuẩn bị notebook/bộ chấm | Agent hỗ trợ | Chạy test dữ liệu giả, hướng dẫn từng ô, không truy cập dữ liệu cấm |
| 3. Thu thập và duyệt nhãn | Người soạn và người duyệt | Chia nhóm phát triển/kiểm tra, hash nguồn/nhãn, lưu đồng thuận và phân xử |
| 4. Pilot và chốt bản chạy | Trưởng nhóm chạy, agent hướng dẫn | Khả thi trên phát triển, ngân sách cỡ mẫu, snapshot mã và protocol khóa |
| 5. Suy luận kiểm tra | Trưởng nhóm tự chạy notebook | Đủ cấu hình/nguồn, checkpoint hoàn chỉnh, mọi lỗi có trạng thái; không chỉnh luật theo test |
| 6. Chấm và vẽ | Trưởng nhóm chạy ô phân tích | Bảng số, KTC, p/hiệu chỉnh, biểu đồ và kiểm tra tổng/mẫu số nhất quán |
| 7. Duyệt tay và kiểm tra xuất | Người duyệt đã chỉ định | Kết quả sau duyệt, thời gian sửa, render/pixel và kiểm tra thành phần ẩn |
| 8. Viết kết luận | Trưởng nhóm và agent cùng đọc số tổng hợp | Nêu định dạng/loại yếu, giới hạn độc lập và điều kiện sử dụng bản mới |

Snapshot cần lưu commit nền **và mã thực tế đã sửa chưa commit**, không chỉ ghi HEAD `0d85c89`. Có thể commit sau khi trưởng nhóm yêu cầu hoặc lưu patch/hash và bản sao các tệp mới trong gói chạy ngoài Git. Không tự commit/push hay gộp nhánh để lập kế hoạch.

Mỗi phiên có protocol/hash, seed, revision/SHA model và từ điển, dependencies, phần cứng, cấu hình luồng CPU, chính sách/ngưỡng, manifest nhóm/nguồn/nhãn, checkpoint và bảng trạng thái từng tệp. Thiếu cấu hình thì chỉ phân tích phần cặp đủ và báo phần thiếu; lỗi file của một cấu hình không được âm thầm loại khỏi phép so sánh toàn chuỗi. Chốt cách ghi FN/FP và thất bại tác vụ trước chạy.

Đề xuất thư mục kết quả ngoài repo: `ViGuard-tai-nguyen/ket-qua-benchmark/da-dinh-dang/<phien>/`; đây là đích dự kiến, chưa tạo dữ liệu. Tách checkpoint có nội dung nguồn khỏi bảng số/biểu đồ công bố. Không tự upload dữ liệu hoặc thay đích Drive đã dùng cho notebook cũ.

Hồ sơ tối thiểu gồm protocol, hướng dẫn nhãn, báo cáo đồng thuận, manifest/hash; bảng P/R/F1/F2 theo luồng và loại; bảng CER/PII/định vị; bảng bảo vệ/chặn/xuất/công duyệt; bảng Δ/KTC/p/Holm; M1–M12 phù hợp dữ liệu; và phần giới hạn. Dùng tên phiên mới để không ghi đè số chính thức VL03.

## 9. Quy tắc quyết định sau đo

Chỉ kết luận “tốt hơn đối chứng” tại các luồng/phép so sánh đáp ứng mục 5; kết quả thăm dò dùng để hình thành phiên sau. Với scan, thiếu dấu và vị trí không chắc tiếp tục yêu cầu người dùng duyệt. Không bỏ cảnh báo chỉ vì F2 trung bình tăng.

Trước phiên đo, trưởng nhóm chốt mức Recall/che kín tối thiểu theo nhóm PII quan trọng, tỷ lệ chặn chấp nhận được và giới hạn che thừa. Nếu chưa có các ngưỡng này, kết quả là báo cáo chất lượng chứ chưa đủ để chứng nhận tự động xuất an toàn. Bất kỳ phát hiện PII còn phục hồi trong một bản xuất đều phải được ghi nhận và xử lý, không bù bằng điểm trung bình cao.

Không quan sát thấy lộ trong mẫu không chứng minh rủi ro bằng 0. Muốn chứng nhận một tỷ lệ rò rỉ rất thấp cần thiết kế cỡ mẫu riêng trên đơn vị phù hợp; không suy từ vài chục tài liệu giả. Khi sửa hệ thống theo lỗi tập kiểm tra, chuyển tập đó thành dữ liệu phát triển và dùng một tập mới cho tuyên bố độc lập tiếp theo.
