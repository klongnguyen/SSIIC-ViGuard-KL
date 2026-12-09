# Đánh giá công cụ và kế hoạch mở rộng định dạng ViGuard

> Codex soạn 10/12/2026 theo danh sách công cụ của trưởng nhóm; đã đối chiếu nguồn chính thức cùng ngày.
> **Đã chốt 10/12:** bộ A (PyMuPDF), PaddleOCR cơ sở, PDF R1, Excel E1; các model nâng cao đưa vào kế hoạch phát triển. Đang triển khai trên nhánh công việc, chưa gộp/nghiệm thu toàn cụm. Bản dưới giữ đánh giá và các lựa chọn để tham khảo.
> Hướng dẫn hiện hành: [đa định dạng](huong-dan-da-dinh-dang.md). Roadmap: [model nâng cao](ke-hoach-model-nang-cao.md).
> Trưởng nhóm chưa cung cấp cấu hình máy; kế hoạch lấy máy thông thường chạy CPU làm điểm xuất phát, GPU là tùy chọn cần đo sau.
> Đề xuất `openpyxl` mới được xem là mở lại việc đánh giá Excel, không tự suy ra đã chốt che/xuất XLSX hay cho phép đọc tài liệu thực.

## 1. Kết luận đề xuất

### Ưu tiên cụ thể cho Vòng Loại, cập nhật theo trao đổi 10/12

Trưởng nhóm muốn ưu tiên nghiên cứu/demo ở Vòng Loại, chưa lập phương án thương mại. Đề xuất bộ công cụ gọn:
**giữ DOCX/lxml + engine Regex/GLiNER hiện có; PyMuPDF cho PDF; PaddleOCR PP-OCRv5 Latin/vi cho scan/ảnh; openpyxl cho Excel E1 nếu còn thời gian**.
Đây vẫn là khuyến nghị, chưa phải trưởng nhóm đã chốt triển khai. Không mua giấy phép/dịch vụ trong giai đoạn này;
ghi nhận và tuân thủ giấy phép của bản dùng, không coi mục đích phi thương mại là bỏ qua mọi điều kiện.

Thứ tự làm khi được chốt: PDF chữ end-to-end trước, rồi PaddleOCR cho scan in rõ/PNG/JPEG;
Excel chỉ quét/cảnh báo, chưa ưu tiên che/xuất workbook. Granite-Docling, Surya và Vintern để sau Vòng Loại vì chưa có nhu cầu bắt buộc và chưa đo lợi ích so với bộ cơ sở.
Hạn hồ sơ 11–12/12 đang sát: chọn bộ công cụ không đồng nghĩa kịp tích hợp mọi định dạng trước nộp.
Bản demo DOCX đã có vẫn là nền; chỉ công bố PDF/scan/Excel được hỗ trợ sau khi luồng tương ứng đã hoàn tất và nghiệm thu.

**Không tích hợp cả bốn công cụ đọc ảnh vào luồng mặc định.** Chọn một bộ cơ sở, có giao diện thay thế để thử công cụ khác:

- DOCX: giữ bộ xử lý XML hiện có.
- PDF có chữ: ưu tiên PyMuPDF về kỹ thuật, có điều kiện hoàn tất lựa chọn giấy phép; nếu không phù hợp thì dùng nhánh pypdfium2 và xuất ảnh sạch.
- PDF scan, PDF trộn chữ/ảnh, PNG/JPEG: PaddleOCR là ứng viên mặc định đầu tiên để kiểm thử tiếng Việt và tọa độ.
- Surya và Granite-Docling-258M: ứng viên thử nghiệm cho bố cục, bảng và trang khó; chỉ nâng thành mặc định khi tốt hơn trên bộ đánh giá ViGuard và phù hợp điều kiện triển khai.
- Vintern-1B-v3_5: nhánh nghiên cứu phi thương mại; không đưa vào gói sản phẩm mặc định với điều kiện giấy phép hiện tại.
- Excel: dùng openpyxl để quét/cảnh báo trước. Nếu cần che/xuất, đề xuất dựng bản XLSX tĩnh mới từ dữ liệu đã che trong phạm vi rõ ràng; không cam kết giữ đầy đủ workbook gốc.

Các công cụ trên đọc/chuyển đổi tài liệu; chúng không thay thế bộ nhận diện PII Regex + GLiNER + chính sách ViGuard.

### Làm rõ: dùng miễn phí và điều kiện giấy phép

Trưởng nhóm hỏi lại ngày 10/12 về chi phí: các lưu ý giấy phép không có nghĩa phải mua các công cụ mới thử được.
PaddleOCR, openpyxl và Granite-Docling có lựa chọn dùng miễn phí theo giấy phép tương ứng, kể cả mục đích thương mại.
PyMuPDF cũng có lựa chọn miễn phí theo AGPL, không mặc định phải mua khi dùng thương mại; cần đáp ứng nghĩa vụ AGPL về mã nguồn và thông báo khi áp dụng.
Giấy phép thương mại là lựa chọn khi cách tích hợp/phân phối không đáp ứng AGPL.
Nguồn: [Artifex licensing](https://artifex.com/licensing).
Vintern hiện cho dùng phi thương mại theo CC BY-NC 4.0; Surya có điều kiện riêng cho trọng số. Không coi “nghiên cứu/thi sinh” tự động miễn mọi điều kiện.
Chi phí thuê máy/GPU hoặc dịch vụ inference là khoản khác với phí bản quyền phần mềm/model; chạy cục bộ không mặc định phát sinh phí API.
Chưa có quyết định mua giấy phép hay dịch vụ nào.

## 2. Đối chiếu hiện trạng

- Ứng dụng hiện có `/api/files/scan`, `/api/files`, `docx_mask.py` và giao diện nhận/xuất DOCX; chưa có luồng PDF/Excel hoàn chỉnh.
- `engine/pyproject.toml` đã liệt kê `openpyxl`, `pymupdf` trong extra `files`; `constraints.txt` ghim `openpyxl==3.1.5`, `pymupdf==2.2`. Có tên dependency không chứng minh đã tích hợp hoặc đã kiểm chứng API hiện hành.
- Bộ ghim đang có `transformers==5.22.2`. Không cài OCR/VLM mới vào môi trường GLiNER rồi giả định tương thích, đặc biệt sau các xung đột notebook đã gặp.
- Giữ Q14/Q15: che một chiều, tài liệu ở máy trạm; không dùng dịch vụ OCR/Hugging Face Inference bên ngoài cho nội dung tài liệu. Notebook trích XLSX là công cụ benchmark riêng.

## 3. Đánh giá từng công cụ

### 3.1. PyMuPDF — phù hợp cao cho PDF chữ, có điều kiện giấy phép

Đọc chữ và tọa độ, render trang, có API xóa nội dung vùng che. Dùng `add_redact_annot()` rồi `apply_redactions()`;
chỉ vẽ hình chữ nhật hoặc thêm annotation chưa thực hiện xóa. Thích hợp giữ chữ ngoài vùng che để người dùng tiếp tục tìm kiếm/copy.
Nguồn: [API redaction](https://pymupdf.readthedocs.io/en/latest/classes/page/redaction.html).

Yêu cầu ViGuard tự bổ sung: ánh xạ ký tự tiếng Việt, trang xoay/cắt, quét mọi lần xuất hiện, dọn metadata/chú thích/liên kết/tệp nhúng,
xử lý ảnh dùng chung, lưu đầy đủ sang bytes mới và kiểm tra lại. Không lưu nối tiếp `incremental` cho bản che; chọn thu gom đối tượng không tham chiếu.
Không cho rằng `garbage=4` tự làm sạch mọi loại nội dung nhạy cảm.
Nguồn: [cách lưu](https://pymupdf.readthedocs.io/en/latest/classes/document/saving.html).

Mã/trình máy MuPDF có lựa chọn AGPL hoặc thương mại. Cần quyết định mô hình tuân thủ trước khi đóng gói/phân phối;
repo công khai đơn thuần chưa đủ để kết luận tuân thủ, còn repo riêng không phải kết luận duy nhất về mọi trường hợp sử dụng.
Nguồn: [giấy phép PyMuPDF](https://pymupdf.readthedocs.io/en/latest/about.html#license-and-copyright).

**Đề xuất:** chọn làm backend PDF nếu nhóm chấp nhận phương án giấy phép phù hợp. Không nâng phiên bản hoặc sửa dependency trong lượt lập kế hoạch.

### 3.2. PaddleOCR — phù hợp cao nhất để làm OCR cơ sở

Có pipeline CPU/GPU, kết quả chữ, điểm nhận dạng và polygon. Tài liệu đa ngôn ngữ hiện có tiếng Việt `vi` trong mô hình Latin PP-OCRv5;
phải chọn đúng mô hình ngôn ngữ, không dùng mặc định Trung/Anh rồi coi là đã hỗ trợ tiếng Việt.
Nguồn: [mô hình đa ngôn ngữ](https://github.com/PaddlePaddle/PaddleOCR/blob/main/docs/version3.x/algorithm/PP-OCRv5/PP-OCRv5_multi_languages.en.md),
[đầu ra và thiết bị](https://github.com/PaddlePaddle/PaddleOCR/blob/main/docs/version3.x/pipeline_usage/OCR.en.md).

Mã nguồn Apache-2.0; khi chọn checkpoint phải ghi riêng nguồn/giấy phép/hash của trọng số và phụ thuộc.
Nguồn: [LICENSE PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR/blob/main/LICENSE).

Không giả định polygon là tọa độ từng ký tự. Nếu kết quả chỉ định vị theo dòng, che cả dòng có PII ở bản đầu hoặc thêm bộ căn chỉnh đã kiểm chứng.
Giữ cả vùng phát hiện nhưng đọc không được/điểm thấp để người dùng duyệt; không bỏ chúng khỏi giao diện bằng ngưỡng confidence.
Chưa có căn cứ kết luận đọc tốt chữ viết tay hoặc mọi scan tiếng Việt; cần đánh giá riêng.

**Đề xuất:** thử PP-OCRv5 Latin/vi trên CPU, một trang/lần; worker riêng dùng bộ ghim riêng. Tăng tốc GPU sau khi đo, không bắt người dùng phải mua GPU ngay.

### 3.3. Surya — phù hợp thử nghiệm bố cục, chưa chọn mặc định

README hiện mô tả Surya 2.5 là VLM 689M, có OCR/layout/table, trả block cùng polygon/bbox/confidence;
backend gồm vLLM, llama.cpp và nhánh MLX. Đây là kiến trúc khác các hướng dẫn Surya v1 cũ; tọa độ block không đồng nghĩa tọa độ ký tự.
Nguồn: [Surya README](https://github.com/datalab-to/surya).

Mã nguồn hiện Apache-2.0, **trọng số dùng giấy phép riêng có hạn chế**. MODEL_LICENSE có điều kiện về doanh thu/vốn 5 triệu USD,
ngoại lệ nêu cho nghiên cứu/cá nhân ở các điều khoản tương ứng và điều khoản cạnh tranh. Không dùng nhãn “miễn phí dưới 5 triệu USD” làm kết luận đủ điều kiện cho sản phẩm.
Nguồn: [LICENSE mã nguồn](https://github.com/datalab-to/surya/blob/master/LICENSE), [MODEL_LICENSE](https://github.com/datalab-to/surya/blob/master/MODEL_LICENSE).

README còn cảnh báo Transformers từ 5.18 gây lỗi tokenizer/dấu và hướng dẫn backend tương thích. Bộ ghim ViGuard là 5.22.2,
nên có xung đột cần kiểm tra trong môi trường riêng. Không hạ Transformers của hệ thống chính để thử Surya.
Không lấy thông lượng benchmark H100 của tác giả làm tốc độ dự kiến cho laptop.

**Đề xuất:** ứng viên so sánh có điều kiện giấy phép; chỉ giữ nếu cải thiện khả năng đọc/định vị PII trên tài liệu khó với chi phí chấp nhận được.

### 3.4. ibm-granite/granite-docling-258M — phù hợp phân tích cấu trúc, cần kiểm chứng tiếng Việt

Mô hình 258M cho chuyển trang tài liệu thành DocTags, có chỉ dẫn cho bảng, công thức và vị trí; model card ghi Apache-2.0,
ngôn ngữ English và khuyến nghị dùng trong Docling. Đây không phải bằng chứng model không thể đọc tiếng Việt, nhưng cũng không xác nhận chất lượng PII tiếng Việt.
Nguồn: [model card Granite-Docling](https://huggingface.co/ibm-granite/granite-docling-258M).

Định dạng cấu trúc hữu ích cho thứ tự đọc và ngữ cảnh bảng. Cần chuyển vị trí DocTags về đúng trang/ảnh;
không dùng chỉ Markdown vì mất căn cứ để tô che. Đầu ra sinh có thể sai, bỏ dòng hoặc bị cắt bởi giới hạn token;
số tham số nhỏ không chứng minh nhẹ RAM, nhanh trên CPU hay đọc chính xác chuỗi định danh.
Docling là thư viện điều phối, mô hình Granite-Docling là một thành phần; phải kiểm tra giấy phép các model thực tế mà pipeline tải.
Nguồn: [Docling](https://github.com/docling-project/docling).

**Đề xuất:** ưu tiên thử cho bảng/bố cục sau khi luồng OCR cơ sở hoạt động. Có thể cấp ngữ cảnh cho PII, nhưng mọi giá trị/vị trí che phải đối chiếu được về nguồn.

### 3.5. 5CD-AI/Vintern-1B-v3_5 — có giá trị nghiên cứu tiếng Việt, không làm mặc định

Mô hình hướng tới OCR/hiểu ảnh tài liệu tiếng Việt. Ví dụ sử dụng sinh Markdown với ảnh chia tile;
không có bảo đảm mỗi chuỗi đầu ra kèm tọa độ đủ chính xác để che. Có nguy cơ bỏ sót, tự sửa chữ/số hoặc sinh nội dung không có trên trang.

**Điểm mới quan trọng:** model card hiện ghi **CC BY-NC 4.0, chỉ phi thương mại từ tháng 11/2026, trước đó MIT**,
đồng thời nêu ràng buộc dữ liệu chữ viết tay HANDS-VNOnDB. Không lấy giấy phép MIT của base InternVL để kết luận Vintern hiện dùng thương mại được.
Ví dụ còn dùng `trust_remote_code=True` và CUDA; phải kiểm tra mã, ghim revision trước khi thử cục bộ, không nạp mã từ nhánh main thay đổi liên tục.
Nguồn: [Vintern model card](https://huggingface.co/5CD-AI/Vintern-1B-v3_5), [metadata/README hiện hành](https://huggingface.co/5CD-AI/Vintern-1B-v3_5/raw/main/README.md).

**Đề xuất:** nhánh nghiên cứu phi thương mại, nếu điều kiện áp dụng cho nhóm cho phép; không đưa vào bản phân phối mặc định. Chưa chứng minh tốt hơn PaddleOCR trên PII của ViGuard.

### 3.6. openpyxl — phù hợp cao cho dữ liệu ô, có giới hạn với toàn workbook

Tên thư viện đúng là **openpyxl**. Giấy phép MIT; dùng cho OOXML `.xlsx`, không phải bộ đọc mọi định dạng Excel cũ/nhị phân.
Nguồn: [trang dự án/PyPI](https://pypi.org/project/openpyxl/).

Không tự tính công thức; chế độ `data_only` lấy kết quả lưu sẵn. Tài liệu cảnh báo không đọc hết mọi phần và có thể mất shape khi load/save.
Nguồn: [công thức](https://openpyxl.readthedocs.io/en/stable/simple_formulae.html), [đọc/ghi workbook](https://openpyxl.readthedocs.io/en/stable/tutorial.html).

Ba mức phạm vi có thể chọn:

| Mã | Cách hỗ trợ Excel | Đề xuất |
|---|---|---|
| E0 | Chưa nhận Excel trong ứng dụng | Giữ nếu trưởng nhóm vẫn muốn loại Excel khỏi nâng cấp |
| **E1** | Quét/cảnh báo theo sheet/ô, không xuất XLSX đã che | Bước đầu phù hợp ý kiến tránh sửa dữ liệu Excel trước đó |
| E2 | Dựng workbook tĩnh mới chỉ từ dữ liệu đã che được phép xuất | Bước sau nếu cần chia sẻ tài liệu; mất công thức và các tính năng không được tái dựng |
| E3 | Sửa workbook gốc và cố giữ mọi tính năng | Không đề xuất cho đợt này |

E1 phải kiểm tra OOXML trước, đọc sheet/hàng/cột ẩn, ô số và định dạng, chuỗi/công thức có thể chứa PII; cảnh báo phần không quét được.
E2 tạo workbook mới với danh sách cấu trúc được phép, không sao chép tùy ý ZIP/phần phụ từ nguồn.
Nguồn có macro, nhúng, pivot, query, liên kết ngoài hoặc cấu trúc chưa hiểu thì từ chối; ảnh không được đọc không được coi là đã sạch.
Với công thức, chỉ xuất kết quả lưu sẵn đã quét; thiếu kết quả thì dừng, không tự tính. Không giữ công thức có thể tái tạo PII.
Định danh đã mất số 0 hoặc bị Excel làm tròn không thể khôi phục tùy ý; cho phép che cả ô.

## 4. Kiến trúc đề xuất

```mermaid
flowchart TD
    A[Tệp tại máy trạm] --> B[Kiểm tra loại và giới hạn]
    B --> C[DOCX: XML hiện có]
    B --> D[PDF chữ: trích chữ và tọa độ]
    B --> E[Scan hoặc ảnh: OCR và vùng]
    B --> F[XLSX: dữ liệu và vị trí ô]
    C --> G[Chữ, vị trí nguồn, phần chưa đọc]
    D --> G
    E --> G
    F --> G
    G --> H[Regex + GLiNER + chính sách]
    H --> I[Người dùng duyệt và thêm vùng che]
    I --> J[Xuất theo định dạng đã hỗ trợ]
    J --> K[Kiểm tra lại tệp xuất]
```

Đề xuất thêm lớp adapter, chưa tạo các tệp này trong lượt lập kế hoạch:

- `DocumentAdapter`: nhận diện cấu trúc, kiểm tra, trích nguồn, dựng bản xem trước và xuất theo khả năng.
- `OcrBackend`: Paddle mặc định, các backend thử nghiệm được bật riêng.
- Mỗi đơn vị có ID, chữ nguyên dạng, chữ chuẩn hóa và ánh xạ ngược, trang/ô, polygon, hệ tọa độ, nguồn trích và trạng thái chưa đọc.
- Mỗi PDF phân loại theo từng trang/vùng: chữ đọc được, scan, trộn hoặc chữ lỗi; không chỉ dùng “có lớp chữ” để bỏ qua ảnh.
- Không suy ra tọa độ bằng tìm lại chuỗi đơn thuần: chuỗi trùng, dấu Unicode và thứ tự đọc có thể khác. Thiếu ánh xạ thì che cả dòng/block có căn cứ hoặc yêu cầu duyệt, không đoán vùng.
- Nếu xoay/cắt/unwarp ảnh trước OCR, phải lưu phép biến đổi ngược. Bản đầu nên tránh unwarp phi tuyến; có thể dùng chính ảnh đã hiệu chỉnh làm nền bản xuất sạch.
- Giữ dữ liệu chữ gốc và dấu phân cách theo nguồn; không dùng chữ VLM tự sửa làm giá trị nguồn chính thức. Không coi prompt trên tài liệu là chỉ dẫn cho hệ thống.

### Hai cách xuất PDF cần chốt riêng

| Mã | Cách xuất | Điều kiện |
|---|---|---|
| **R1 — bản đầu đề xuất** | PDF mới từ ảnh trang đã thay pixel vùng che | Dùng cho scan/trộn và có thể cả PDF chữ; mất chọn/tìm chữ, giảm phạm vi cấu trúc ẩn phải giữ |
| R2 | Redaction nội dung PDF chữ, giữ phần chữ còn lại | Chỉ mở khi kiểm tra được toàn bộ cấu trúc và giấy phép; không âm thầm chuyển scan sang R2 |

R1 không nhúng ảnh/trang gốc rồi phủ hình chữ nhật; phải nhúng ảnh đã sửa pixel. Không tự thêm lại lớp OCR chưa che.
R2 phải kiểm tra ảnh dùng chung và đối tượng còn tham chiếu; xóa chữ trên một trang không chứng minh mọi bản sao đã mất.
Cả hai không giữ chữ ký số gốc có hiệu lực; biểu mẫu/XFA/đối tượng không xử lý được phải bị chặn hoặc có luồng chuyển đổi được kiểm chứng.

### API, web và vận hành

- Giữ endpoint DOCX tương thích; mở rộng API quét với `file_type`, hash nguồn, đơn vị nguồn, kích thước trang và vùng cần duyệt. Xuất phải khớp hash nguồn, phiên bản chính sách/backend và các vị trí đã duyệt.
- Trả `scan_id` khó đoán, gắn người dùng; trạng thái trong RAM có TTL/quota và xóa khi kết thúc. Mẫu quét/xuất không tự tạo bộ sưu tập tài liệu lâu dài.
- UI PDF xem từng trang, cho thêm/sửa vùng; Excel xem sheet/ô; hiện trang/vùng chưa đọc và chặn xuất đến khi xử lý hoặc duyệt thủ công phù hợp. E1 chỉ hiển thị cảnh báo, không gắn nhãn “tệp đã che”.
- Chạy OCR/VLM trong tiến trình và môi trường riêng trên cùng máy trạm, dùng IPC trong RAM; giới hạn timeout, RAM, số trang/pixel và số tác vụ. Không cho công cụ tự ghi ảnh, Markdown, cache nội dung hoặc debug có tài liệu ra đĩa.
- Tải model một lần theo revision/hash đã duyệt; chuẩn bị trước khi dùng offline. Kiểm tra riêng hành vi tự tải, telemetry và mã model; không gọi dịch vụ đám mây mẫu trong README.
- Không log tên tệp/giá trị PII; audit chỉ loại nguồn, số lượng và kết quả. Không lưu ảnh/tài liệu trong localStorage hoặc IndexedDB.

### Hai lựa chọn bộ công cụ

| Mã | Bộ cơ sở | Khuyến nghị |
|---|---|---|
| A | PyMuPDF + PaddleOCR + openpyxl + engine hiện có | Ưu tiên về kỹ thuật, có điều kiện giấy phép PyMuPDF |
| B | pypdfium2 + PaddleOCR + openpyxl + engine hiện có; PDF xuất R1 | Phương án nếu nhóm muốn tránh nghĩa vụ AGPL/chi phí thương mại PyMuPDF |

Tách PyMuPDF ra extra riêng nếu chọn B; dependency hiện có vẫn cần được rà soát khi đóng gói.
pypdfium2 dùng Apache-2.0/BSD-3-Clause, PDFium và phụ thuộc có thông báo riêng phải kèm theo; PDFium cần tránh gọi đồng thời từ nhiều luồng.
Nguồn: [giấy phép](https://pypdfium2.readthedocs.io/en/stable/readme.html#licensing), [API/threading](https://pypdfium2.readthedocs.io/en/stable/python_api.html).

## 5. Kế hoạch theo giai đoạn

Ước lượng dưới đây là **ngày công một người**, chưa phải tốc độ đo hoặc cam kết lịch; cần điều chỉnh sau khi biết cấu hình máy và hoàn thành khảo sát.
Ngày 10/12 đang sát hạn hồ sơ 11–12/12. Không gắn trạng thái hoàn tất PDF/Excel trong hồ sơ khi chưa nghiệm thu.

| Giai đoạn | Thời lượng dự kiến | Việc làm | Kết quả kiểm tra được |
|---|---|---|---|
| G0 — thử khả thi | 1–2 ngày | Chọn A/B và revision, môi trường CPU riêng, dựng tập phát triển tổng hợp; thử Paddle vi và kiểm tra tọa độ; thử các model nghiên cứu chỉ khi điều kiện cho phép | Bảng chữ/PII/tọa độ, thời gian và RAM theo cấu hình thực; quyết định công cụ trước tích hợp |
| G1 — PDF chữ | 3–4 ngày | Adapter, ánh xạ ký tự, UI duyệt, API quét/xuất R1; kiểm tra metadata và đầu ra | PDF chữ có thể duyệt/che/xuất hoàn chỉnh; DOCX không hồi quy |
| G2 — scan và ảnh | 3–5 ngày | Paddle worker, PDF scan/trộn, PNG/JPEG, chọn vùng thủ công, trạng thái lỗi/điểm thấp, giới hạn tài nguyên | Một luồng end-to-end scan/ảnh, đánh giá PII gồm lỗi OCR và vùng chưa đọc |
| G3 — Excel tùy chọn | E1: 1–2 ngày; E2: thêm 3–5 ngày | E1 quét theo ô; nếu chốt E2 thì dựng workbook tĩnh mới và kiểm tra OOXML đầu ra | Phạm vi Excel thể hiện đúng trên UI; không sửa nguồn; E2 có kiểm chứng bản xuất riêng |
| G4 — thử bố cục nâng cao | 2–4 ngày cho đợt so sánh, chưa gồm tích hợp backend thay thế | Granite-Docling/Surya trên trang khó; Vintern nhánh phi thương mại nếu đủ điều kiện | Giữ hoặc loại từng ứng viên dựa trên PII/vị trí/tài nguyên, không dựa riêng điểm quảng bá |
| G5 — nghiệm thu/đóng gói | 2–3 ngày | Kiểm tra độc lập, offline, giới hạn tài nguyên, kịch bản lỗi, tài liệu phạm vi và giấy phép | Bản phát hành có kết quả kiểm tra và giới hạn công bố rõ |

Thứ tự đề xuất: **G0 → G1 → G2 → G5** trước, Excel E1 và G4 làm sau nếu nguồn lực còn.
Phạm vi PDF/ảnh cơ sở vào khoảng **9–14 ngày công**, không ép toàn bộ vào Beta 13–23/12 khi một người còn làm hồ sơ.
Beta ưu tiên PDF chữ và bản scan giới hạn; phần còn lại theo nghiệm thu thực tế. PPTX, XLS/XLSB, email/HTML và OCR chữ viết tay chưa nằm trong đợt này;
TIFF/WebP chỉ thêm sau khi có kiểm tra decoder, nhiều khung hình và giới hạn pixel.

## 6. Đánh giá và tiêu chí nghiệm thu

Chuẩn bị khoảng 80–120 trang tổng hợp theo các nhóm: PDF chữ tiếng Việt, scan rõ, scan nghiêng/mờ, trộn chữ/ảnh,
bảng/nhiều cột, trang xoay/cắt; có số điện thoại/CCCD/STK dài, dấu tổ hợp, chuỗi trùng, ảnh PII và phần ẩn có kiểm soát.
Chữ viết tay là nhóm thăm dò riêng, không mặc định công bố hỗ trợ. Excel dùng workbook tổng hợp riêng có sheet ẩn/công thức/kiểu số/bản sao dữ liệu.
Đây là quy mô đề xuất, chưa tạo hoặc chạy trong lượt này.

Tách tập phát triển và tập kiểm tra theo mẫu/nguồn, không chỉ tách trang cùng một mẫu; gold gồm chữ, nhãn PII và vùng/ô.
Không dùng tập giữ riêng chưa duyệt, VL03 chính thức hoặc tài liệu thực bị cấm để chỉnh OCR/luật.

| Đo lường | Ý nghĩa |
|---|---|
| CER/WER, độ đúng nguyên chuỗi định danh | Đọc chữ/số; OCR đẹp nhưng sai một chữ số vẫn có thể gây lộ PII |
| Recall/F2 end-to-end, PII bị bỏ sót theo nhóm | Tính cả lỗi OCR trước detector; không chỉ chấm NER trên bản chép đã sửa |
| Độ phủ nét chữ/dấu trong vùng che và phần che dư | Tọa độ phải che đủ, đồng thời theo dõi mức mất nội dung ngoài PII |
| Giá trị đã chọn còn trong lớp chữ/đối tượng/ảnh/bản sao hay không | Kiểm tra xuất an toàn độc lập với nhận diện |
| p50/p95 thời gian toàn luồng/trang, nạp model riêng; đỉnh RAM/VRAM | Đo trên máy thật; không suy ra từ tham số model hoặc benchmark GPU của tác giả |
| Số lần người dùng phải sửa vùng, số trang bị chặn | Tính khả dụng và phạm vi thực sự hỗ trợ |

Điều kiện phát hành tối thiểu: không còn giá trị PII đã chọn trong các vị trí/bản sao của tập kiểm tra xuất;
mọi trang được kiểm kê trạng thái, phần không đọc được không âm thầm bỏ qua; lỗi/timeout không trả tệp mang nhãn đã che;
API phân quyền/nguồn duyệt đúng; DOCX không hỏng; offline và không ghi nội dung ra đĩa được kiểm tra.
Render lại đầu ra, kiểm tra cấu trúc và dùng OCR độc lập khi có thể; kết quả OCR không thấy PII không phải chứng minh tuyệt đối ảnh không còn PII.
Ngưỡng chất lượng OCR/PII và giới hạn thời gian cụ thể phải chốt sau G0; chưa có số đo thì không tuyên bố backend nào chính xác nhất.

## 7. Các quyết định cần chốt

| Mục | Đề xuất | Trạng thái |
|---|---|---|
| Bộ công cụ | A: PyMuPDF, lựa chọn miễn phí theo AGPL | Đã chốt 10/12 |
| OCR cơ sở | PaddleOCR, tách môi trường; checkpoint Latin v5 có giới hạn dấu, phải duyệt ảnh | Đã chốt; chưa chứng nhận nhận dạng đầy đủ tiếng Việt |
| PDF xuất | R1 trước; R2 sau nếu cần giữ chữ | R1 đã chốt |
| Excel | E1 quét/cảnh báo, không xuất workbook | E1 đã chốt; E2 chưa thuộc phạm vi |
| Model nâng cao | Granite/Surya/Vintern ở kế hoạch phát triển | Đã chốt đưa vào roadmap |
| Tiến độ | Theo giai đoạn, PDF chữ rồi scan/ảnh; chưa yêu cầu mua GPU | Chưa chốt |

Phần khảo sát ban đầu chỉ đọc nguồn công khai. Sau khi trưởng nhóm chốt đã bắt đầu triển khai và kiểm thử dữ liệu giả;
không đọc tài liệu thực/output, không chạy benchmark trên tài liệu thực hoặc holdout, không commit/push.
