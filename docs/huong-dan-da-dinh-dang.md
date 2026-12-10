# Chạy và kiểm tra PDF, ảnh, Excel E1

Quyết định trưởng nhóm 10/12/2026: PyMuPDF, PaddleOCR cơ sở, PDF R1 và Excel E1.
Model nâng cao ở [kế hoạch phát triển](ke-hoach-model-nang-cao.md).

## Khả năng hiện có trên nhánh công việc

- DOCX giữ luồng trước. PDF chữ/ảnh PNG/JPEG có xem trước từng trang, chọn thêm vùng, xác nhận trang và xuất PDF mới chỉ có ảnh đã sửa pixel. Dòng có PII bị che cả dòng; mất chọn/tìm chữ, metadata gốc và hiệu lực chữ ký số.
- PDF có biểu mẫu/chú thích, mật khẩu/lỗi cấu trúc bị từ chối. Tối đa 40 trang, 10 triệu pixel/trang, tổng 60 triệu pixel, chữ 200.000 ký tự và ảnh PNG nén 32 MiB mỗi phiên; upload vẫn tối đa 20 MiB.
- Trang có ảnh, không có chữ hoặc chữ lỗi sẽ yêu cầu OCR. Thiếu/lỗi OCR hoặc vùng đọc điểm thấp thì không cho xuất, trừ che kín cả trang.
- Model Latin v5 chính thức đã thử còn thiếu một số ký tự tiếng Việt có thanh điệu. Trả cảnh báo `ocr_limited`, người dùng phải đọc ảnh gốc và tự vẽ vùng bỏ sót trước khi xác nhận. Không tuyên bố scan tiếng Việt đã được nhận diện đầy đủ. Không chỉ thay từ điển vì phải khớp lớp đầu ra/trọng số.
- XLSX chỉ quét: ô chữ/số/chuỗi công thức, sheet ẩn, ghi chú/liên kết ô và đầu/chân trang. Định dạng số `000...` được dùng khi có căn cứ. Không thực thi công thức, không sửa nguồn, không xuất workbook. Từ chối macro, pivot, ảnh/biểu đồ, nhúng, nguồn ngoài hoặc workbook quá lớn; phần phụ khác chưa chứng nhận đã quét hết, cảnh báo trên UI.

## Cài bộ API

Dùng Python 3.11 và môi trường riêng theo hướng dẫn repo:

```powershell
python -m pip install -c constraints.txt -e "engine[files]"
# Từ backend/:
python -m pip install -c ../constraints.txt -r requirements.txt
```

PyMuPDF dùng lựa chọn miễn phí AGPL, lưu thông báo/giấy phép khi phân phối theo điều kiện tương ứng. Không có quyết định mua giấy phép thương mại.

## Chuẩn bị OCR một lần, khi có mạng

```powershell
python -m venv .venv-ocr
.\.venv-ocr\Scripts\python.exe -m pip install -r engine/requirements-ocr.txt
python scripts/chuan_bi_ocr.py --out ../ViGuard-tai-nguyen/mo-hinh/paddleocr
```

Script chỉ tải model chính thức và cấu hình, không tải mã Python từ model repository.
`manifest.json` ngoài repo ghi revision và SHA-256 từng tệp; lần chạy tiếp dùng revision/hash đó.
Giữ giấy phép Apache-2.0 và thông báo đi kèm model. Không commit trọng số/cache vào repo.

PowerShell, trước khi khởi động backend trên cùng máy:

```powershell
$env:VIGUARD_OCR_PYTHON = (Resolve-Path '.venv-ocr/Scripts/python.exe').Path
$env:VIGUARD_OCR_DET_DIR = (Resolve-Path '../ViGuard-tai-nguyen/mo-hinh/paddleocr/PP-OCRv5_server_det').Path
$env:VIGUARD_OCR_REC_DIR = (Resolve-Path '../ViGuard-tai-nguyen/mo-hinh/paddleocr/latin_PP-OCRv5_mobile_rec').Path
```

Tùy chọn `VIGUARD_OCR_CACHE` chỉ thư mục cache runtime không có tài liệu; mặc định dùng thư mục tạm của hệ điều hành.
Worker truyền PNG và kết quả qua pipe RAM, tắt model orientation/unwarp phụ, tắt MKLDNN do lỗi Paddle CPU đã quan sát,
không gọi hàm lưu ảnh/JSON. Worker chặn kết nối socket Python; model phải có sẵn, không tự tải khi xử lý tệp.
Mỗi yêu cầu OCR có timeout 120 giây, dùng hai luồng CPU; bản đầu khởi tạo lại worker theo trang, chưa tối ưu độ trễ.

Docker API build lại sẽ có PDF/XLSX từ requirements. OCR cần venv riêng **bên trong container** và mount model chỉ đọc,
đặt `VIGUARD_OCR_PYTHON/DET_DIR/REC_DIR` đúng đường dẫn trong container; không dùng đường dẫn Windows cho container Linux.
Có override `deploy/docker-compose.ocr.yml` để build venv OCR và đặt đường dẫn nêu trên:

```powershell
# Từ deploy/, sau khi chuẩn bị model trên host:
docker compose -f docker-compose.yml -f docker-compose.ocr.yml build api
docker compose -f docker-compose.yml -f docker-compose.ocr.yml up -d
```

Đã build/chạy override này ngày 10/12/2026, health GLiNER/PostgreSQL tốt và smoke dữ liệu giả trong container qua PDF R1/OCR CPU/XLSX E1.
Chưa tổng duyệt tắt Wi-Fi VL21 hoặc đánh giá tài liệu thực. Dùng cả hai file compose ở các lần khởi động tiếp để giữ OCR;
chỉ dùng file cơ sở có thể làm mất cấu hình OCR. Thiếu cấu hình thì trang cần OCR bị chặn như mô tả trên.

## Phiên xem trước và API

- `POST /api/files/scan`: nhận định dạng bằng nội dung, không tin đuôi. Với PDF/ảnh/XLSX trả `file_type`, `scan_id`, `source_hash`, `units`, `pages`, `can_export` và cảnh báo.
- `GET /api/files/preview/{scan_id}/{page}`: ảnh PNG trang, cần đăng nhập và đúng chủ phiên; `Cache-Control: no-store`.
- `DELETE /api/files/preview/{scan_id}`: giải phóng phiên của người dùng.
- `POST /api/files`: DOCX như trước. PDF/ảnh gửi lại cùng tệp với `scan_id`, `entities`, `regions` và `reviewed_pages` là chuỗi JSON. Vùng dạng `{page: 0, box: [x0,y0,x1,y1]}` trong [0,1], trang đánh số từ 0. Phải duyệt mọi trang; kiểm tra hash tệp và chính sách trước xuất. XLSX luôn bị từ chối xuất.

Phiên giữ chữ và ảnh xem trước trong RAM tối đa 5 phút, tối đa hai phiên/người dùng và tổng 64 MiB dữ liệu nén;
không giữ byte tệp gốc. Xóa sau khi xuất hoặc xóa/rời giao diện; TTL tự giải phóng kể cả không có yêu cầu tiếp theo.
Chỉ chạy một worker API cho kho RAM này. Không log tên tệp, ảnh hoặc giá trị PII. Không lưu browser storage.
Kiểu ảnh/vị trí/chính sách mới trong OpenAPI cần cả nhóm duyệt trước khi gộp theo CONTRIBUTING.

## Kiểm tra

Ca tự động dùng dữ liệu giả ở `engine/tests/test_documents.py` và `backend/tests/test_file_documents.py`.
Kiểm tra render/pixel, trang xoay, metadata/đính kèm bị bỏ, nguồn/chính sách/chủ phiên, danh sách vùng lỗi, XML/macro và E1 không xuất.
Một ảnh tiếng Việt tự sinh đã chạy Paddle thật: đọc đúng số điện thoại, mất một số dấu; không dùng mẫu này để báo độ chính xác tổng quát.
Chưa đánh giá trên tài liệu thực hoặc holdout. Benchmark/GLiNER và số liệu VL03 không thay đổi.


## Chữ ký và ảnh trong khối ký (10/12/2026)

- **Word:** ảnh nằm trong khối chữ ký (gần dòng "ĐẠI DIỆN BÊN A", "(Ký, ghi rõ họ tên)", "Ký tên, đóng dấu"...) được thay bằng khối đặc khi xuất; ảnh gốc bị xóa khỏi tệp. Hình ở chỗ khác chỉ được cảnh báo để tự kiểm tra.
- **PDF/ảnh quét:** hệ thống đề xuất vùng chữ ký (tô xanh) quanh các dòng điểm neo. Bạn giữ, bỏ hoặc vẽ thêm vùng rồi duyệt từng trang; không có vùng nào tự che khi chưa duyệt.
- Phát hiện dựa trên chữ đi kèm và vết mực, không phải mô hình nhìn ảnh; chữ ký không có dòng chú thích gần đó có thể bị sót. Con dấu chưa được xử lý riêng.
