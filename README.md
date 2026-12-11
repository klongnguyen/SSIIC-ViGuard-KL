# ViGuard – Vietnamese Information Guard

Công cụ che dữ liệu cá nhân và bí mật kinh doanh tiếng Việt trong tài liệu, trước khi gửi cho đối tác hoặc công cụ AI.
Đề tài DT36, cuộc thi HUIT Smart Software and Information Systems Innovation Challenge 2026.

Nhân viên thường gửi hợp đồng, báo giá, bảng lương cho đối tác hoặc dán vào ChatGPT, Gemini. Các tài liệu này chứa họ tên, CCCD, số tài khoản, mã dự án. ViGuard phát hiện những dữ liệu đó, cho người dùng duyệt, rồi xuất **bản đã che**. Bản gốc vẫn nằm trên máy người dùng và ViGuard không giữ lại giá trị gốc sau khi che (hướng A, [`docs/phuong-an-huong-a.md`](docs/phuong-an-huong-a.md)).

## Kiến trúc

![Kiến trúc lai của ViGuard và luồng xử lý một tài liệu](docs/architecture.png)

ViGuard theo **kiến trúc lai**: tài liệu được xử lý ngay trên máy trạm của nhân viên. Máy chủ quản trị trong mạng nội bộ chỉ quản lý tài khoản, chính sách phòng ban và nhật ký số lượng, **không nhận nội dung tài liệu**. Ra khỏi doanh nghiệp chỉ có tài liệu đã che. Một tài liệu đi qua năm bước:

1. **Đọc tệp.** Word đọc theo cấu trúc XML, gồm cả phần ẩn (hộp chữ, chú thích, bình luận, thay đổi được theo dõi, siêu dữ liệu, ảnh chữ ký). PDF lấy lớp chữ kèm vị trí. Ảnh và bản quét đi qua OCR. Excel đọc ô, trang tính ẩn, ghi chú, công thức. Chữ được chuẩn hóa Unicode NFC.
2. **Nhận diện (lớp 1) từ ba nguồn.** (1) Luật kèm kiểm tra hợp lệ: CCCD (mã tỉnh), mã số thuế, số thẻ (Luhn), số điện thoại, email, số giấy tờ theo nhãn. (2) Mô hình GLiNER zero-shot cho họ tên, tổ chức, địa chỉ, cộng luật ngữ cảnh tiếng Việt và nhận họ tên không dấu. (3) Từ khóa, mẫu và nhãn riêng của phòng ban.
3. **Gộp kết quả.** Xử lý chồng lấn, ưu tiên kết quả đã qua kiểm tra hợp lệ, liên kết tên gọi ngắn với tên đầy đủ.
4. **Người dùng duyệt.** Bỏ chỗ bắt nhầm, thêm chỗ bị sót. Với PDF và ảnh thì xem từng trang, vẽ thêm vùng che, giữ hoặc bỏ vùng chữ ký được đề xuất. Nếu bật lớp 2 (tùy chọn, mặc định tắt), một mô hình thứ hai (OpenMed) chỉ đánh dấu các chỗ **nghi ngờ** lớp 1 đã bỏ sót; những chỗ này chưa được che cho tới khi người dùng bấm Che.
5. **Che và xuất.** Word: thay giá trị bằng mã giữ chỗ như `[HO_TEN_1]`, giữ bố cục. PDF và ảnh: tô kín vùng trên ảnh trang rồi dựng PDF mới. Excel: chỉ quét và cảnh báo, không xuất.

### Kiến trúc nhận diện lai (Q17): kiến trúc chính thức, đang triển khai

Ngày 11/12/2026 nhóm chốt và quyết định **triển khai hoàn toàn** kiến trúc nhận diện lai. Kiến trúc này thay bước 2–4 ở trên (lớp 1 tự che + lớp 2 gợi ý). Ba nguồn nhận diện (luật, GLiNER, OpenMed) đưa kết quả vào **Fusion** để gom cụm và ghi nguồn. **Bộ luật ViGuard** chấm và chọn kết quả tốt hơn khi hai mô hình cùng thấy một chỗ, rồi quét bổ sung chỗ cả hai sót. **Định tuyến** quyết định chỗ nào tự che (luật, kiểm tra hợp lệ, hai mô hình đồng thuận, GLiNER đạt ngưỡng) và chỗ nào cần người duyệt (chỉ một mô hình thấy). Phần tự che hiện tại giữ nguyên, chỉ thêm.

Lịch: CK07a–CK07g, từ 13/12 đến 31/12/2026. Trong lúc phát triển, kiến trúc lai nằm sau cờ cấu hình. Tới CK07f nó thành mặc định và thay lớp 2. **Mã hiện tại vẫn chạy luồng 5 bước ở trên**, và các số ở mục "Kết quả đo" là của luồng đó. Đặc tả, danh sách tệp sẽ sửa và kế hoạch: [`docs/phuong-an-lai-openmed-gliner.md`](docs/phuong-an-lai-openmed-gliner.md).

![Kiến trúc hệ thống ViGuard · nhận diện lai](docs/so-do/lai-kien-truc.png)

#### Luồng xử lý một tài liệu (kiến trúc lai)

![Luồng xử lý một tài liệu · nhận diện lai](docs/so-do/lai-luong-tai-lieu.png)

1. **Tải tệp lên** (DOCX, PDF, ảnh, XLSX, tối đa 20 MB), chọn chính sách phòng ban.
2. **Cổng vào API**: kiểm tra vé đăng nhập và phòng ban; nội dung chỉ giữ trong RAM.
3. **Đọc và kiểm tra tệp**: từ chối macro, đối tượng nhúng, bom zip; PDF dựng ảnh trang; ảnh và bản quét qua OCR cục bộ.
4. **Nhận diện ba nguồn song song**, trên văn bản đã chuẩn hóa NFC:
   - Nguồn 1, luật và regex: định danh có kiểm tra hợp lệ (CCCD, MST, số thẻ, SĐT, email, giấy tờ theo nhãn).
   - Nguồn 2, GLiNER: họ tên, tổ chức, địa chỉ, nhãn riêng; giữ cả ứng viên dưới ngưỡng.
   - Nguồn 3, OpenMed: 54 loại thông tin cá nhân, ánh xạ sang mã ViGuard.
   - Nhãn của phòng ban (từ khóa, regex) dùng cho luật và GLiNER.
5. **Fusion**: gom các kết quả chồng nhau, bỏ trùng y hệt, ghi nguồn, đánh dấu chỗ hai mô hình cùng thấy. Không loại phương án nào.
6. **Bộ luật ViGuard**: kiểm tra hợp lệ, ngữ cảnh, sửa ranh giới; chọn kết quả tốt hơn trong mỗi cụm theo 6 tiêu chí; quét bổ sung chỗ cả hai mô hình sót.
7. **Định tuyến**: chỗ có căn cứ thì tự che; xung đột chưa quyết thì che và gắn cờ; chỗ chỉ một mô hình thấy thì chuyển người duyệt.
8. **Người dùng duyệt**: xem nguồn của phần tự che, xem trước các mục gắn cờ, bấm Che hoặc Bỏ qua ở mục cần duyệt; ảnh và bản quét duyệt từng trang.
9. **Che, xuất, kiểm tra**: Word thay chữ trong XML; PDF và ảnh thay pixel rồi dựng PDF mới; lan che mọi lần xuất hiện; còn rò rỉ thì từ chối trả tệp.
10. **Trả tệp, ghi nhật ký**: phiên trong RAM tự hết hạn; nhật ký chỉ ghi số lượng theo loại, không lưu giá trị gốc.

Các bước 4 (Nguồn 2 giữ ứng viên dưới ngưỡng, Nguồn 3), 5, 6 (chọn trong cụm), 7 và phần nguồn, cờ ở bước 8 là phần mới, **chưa triển khai**.

Sơ đồ khác ([`docs/so-do/`](docs/so-do/README.md), bản tương tác trên [canvas claude.ai](https://claude.ai/artifact/DLa6j3P5zZDu6kDDVWXsLm)): [tổng quan gọn](docs/so-do/lai-tong-quan-gon.png), [Fusion và bộ luật](docs/so-do/lai-fusion-bo-luat.png), [luồng nhân viên](docs/so-do/lai-luong-nhan-vien.png), [luồng quản trị chính sách](docs/so-do/luong-quan-tri.png) (không đổi theo Q17).

Sơ đồ của luồng hiện tại (trước Q17, sẽ được thay) nằm ở [`docs/so-do/truoc-q17/`](docs/so-do/truoc-q17/): [kiến trúc hệ thống](docs/so-do/truoc-q17/kien-truc.png), [luồng xử lý một tài liệu](docs/so-do/truoc-q17/luong-tai-lieu.png), [luồng nhân viên](docs/so-do/truoc-q17/luong-nhan-vien.png), [tổng quan gọn](docs/so-do/truoc-q17/tong-quan-gon.png).

## Trạng thái hiện tại

| Hạng mục | Trạng thái |
|---|---|
| Word (.docx) | Quét, duyệt, che và xuất. Từ chối tệp có macro, đối tượng nhúng, biểu đồ |
| PDF, ảnh | Xem từng trang, vẽ vùng, đề xuất vùng chữ ký, xuất PDF từ ảnh đã tô. OCR còn mất một số dấu tiếng Việt nên ảnh luôn phải duyệt tay |
| Excel (.xlsx) | Chỉ quét và cảnh báo, chưa xuất bản che |
| Chữ ký | Word: ảnh trong khối chữ ký được thay bằng khối đặc (S1). PDF, ảnh: đề xuất vùng chữ ký để người duyệt giữ hoặc bỏ (S2). Chưa đo trên chữ ký thật; con dấu (S3) chưa làm |
| Chính sách phòng ban | Từ khóa, regex (RE2), nhãn riêng; quản trị viên đưa ví dụ để hệ thống gợi ý mẫu và tên nhãn, duyệt rồi mới áp dụng |
| Lớp 2 · bộ dò thứ hai (OpenMed) | Tùy chọn, mặc định tắt (`VIGUARD_SECOND_DETECTOR_PATH`, bật bằng `deploy/docker-compose.lop2.yml`). Chỉ gợi ý chỗ nghi ngờ, không tự che. Đo thăm dò: lộ hoàn toàn 6,3% → 0,5% nhưng F2 giảm 0,706 → 0,655 và 83% gợi ý là báo nhầm; chưa cứu được MST/CMND. Theo Q17 sẽ được thay bằng Nguồn 3 + định tuyến của kiến trúc lai (đang triển khai, CK07) |
| Khôi phục giá trị gốc, tiện ích Chrome | Chưa làm, thuộc Vòng Chung kết (Q14). Mặc định tắt |
| Ứng dụng máy trạm độc lập (Tauri) | Chưa làm. Hiện chạy bằng Docker, giao diện mở trong trình duyệt |

### Kết quả đo

Hai nguồn số liệu, khác nhau về độ tin cậy. Tài liệu thật và nhãn của chúng **không nằm trong repo**; chỉ có mã đo và số tổng hợp.

| | Bộ giả VL03 (07/12) | Tài liệu thật (kiểm định 10/12) |
|---|---|---|
| Quy mô | 12 tài liệu, 204 thực thể, do nhóm soạn | 49 nhóm nguồn, 19 họ mẫu, 589 thực thể |
| ViGuard, F2 khớp chặt | 0,889 (KTC95 0,83–0,93) | 0,706 (KTC95 0,63–0,78) |
| Che kín / lộ hoàn toàn | 90,2% / 6,9% | 82,9% / 6,3% |
| So với đối chứng | Regex 0,459; GLiNER thuần 0,387 | Hơn Regex (+0,40) và GLiNER thuần (+0,38); **không hơn Regex + GLiNER hậu xử lý** (ΔF2 −0,010, p 0,55) |

Những điều cần đọc kèm các số trên:
- Trên tài liệu thật, định danh trực tiếp (CMND, mã số thuế) còn lộ khoảng 27%; đây là điểm yếu lớn nhất hiện nay.
- W1 (tên gọi ngắn) và W2 (họ tên không dấu) chưa cho thấy tác dụng đo được trên bộ thật. W3 và P1 (học từ ví dụ) mới có kiểm thử tự động và thử tay trên ca giả, chưa đo trên bộ thật.
- Bộ dò thứ hai (lớp 2) giảm lộ hoàn toàn từ 6,3% xuống 0,5% khi chấp nhận hết gợi ý, nhưng F2 giảm 0,706 → 0,655 và độ chính xác của gợi ý chỉ 17,3%. Vì vậy nó chỉ là tầng gợi ý cho người duyệt. 0,5% là cận trên, chưa đo người duyệt thật.
- Nhóm không đặt ngưỡng "đạt" trước; báo cáo chỉ nêu ước lượng và khoảng tin cậy.

Chi tiết: [`docs/ket-qua-danh-gia.md`](docs/ket-qua-danh-gia.md), [`docs/kiem-dinh-thong-ke.md`](docs/kiem-dinh-thong-ke.md), [`docs/tien-do.md`](docs/tien-do.md).

## Cấu trúc repo

| Thư mục | Nội dung |
|---|---|
| `engine/` | Python package `viguard_engine`: nhận diện (luật, GLiNER, luật ngữ cảnh), ẩn danh, đọc và che Word/PDF/ảnh, quét Excel, gợi ý mẫu từ ví dụ |
| `backend/` | FastAPI: REST API, tài khoản và vai trò, chính sách theo phòng ban, nhật ký kiểm toán, xem trước tài liệu trong RAM |
| `web/` | Giao diện React: quét, duyệt, xem trước PDF, quản lý chính sách |
| `eval/` | Bộ dữ liệu giả, script đo chỉ số, thống kê (bootstrap theo họ mẫu, hoán vị, Holm), mã kiểm định trên tài liệu thật (`kiem_dinh_b.py`), đo bộ dò thứ hai. Notebook Colab chạy bằng tay và giữ ngoài Git |
| `deploy/` | Docker Compose (api, web, PostgreSQL), nginx; tệp xếp chồng cho OCR (`docker-compose.ocr.yml`) và lớp 2 (`docker-compose.lop2.yml`) |
| `scripts/` | Tải và kiểm mô hình (`tai_mo_hinh.py`), mở demo (`mo_demo.ps1`), chạy toàn bộ kiểm thử (`kiem_thu.sh`), dựng sơ đồ (`ve_so_do.py`), dựng notebook kiểm định |
| `extension/` | Tiện ích Chrome (Manifest V3), để dành cho Vòng Chung kết |
| `docs/` | Hợp đồng API ([`openapi.yaml`](docs/openapi.yaml)), phương án, kế hoạch, nhật ký thay đổi; [`docs/so-do/`](docs/so-do/README.md) là sơ đồ kiến trúc và luồng người dùng (dựng bằng `scripts/ve_so_do.py`) |

## Hợp đồng giữa các module

- **Trong engine:** `detect(text, policy) -> list[Entity]`, `anonymize(text, entities, mode) -> AnonymizeResult`, và tùy chọn `find_suspects(text, entities, model) -> list[Suspect]` cho lớp 2 (không đổi `detect()` hay `Entity`). Hàm `restore` giữ lại cho Vòng Chung kết. Định nghĩa ở `engine/viguard_engine/entities.py`.
- **Giữa backend và giao diện:** REST API mô tả trong [`docs/openapi.yaml`](docs/openapi.yaml).

Mọi thay đổi hợp đồng phải được cả nhóm duyệt trong một Pull Request riêng.

## Chạy thử

Máy demo đã chuẩn bị sẵn: nhấp đúp [`Mo-ViGuard.cmd`](Mo-ViGuard.cmd) để mở bản hiện có, không build/tải lại.
Đây là launcher còn dùng Docker; xem [phân biệt build, demo và desktop](docs/phuong-an-desktop-demo.md).

Xem [cài đặt, phạm vi và giới hạn OCR](docs/huong-dan-da-dinh-dang.md), [thuật toán và công nghệ](docs/thuat-toan-va-cong-nghe.md) và [kế hoạch model nâng cao](docs/ke-hoach-model-nang-cao.md).

```bash
# Engine
cd engine && pip install -e ".[dev]" && pytest

# Backend
cd backend && pip install -r requirements.txt && uvicorn app.main:app --reload
# Mở http://localhost:8000/docs để xem Swagger
```

Chạy toàn bộ hệ thống bằng Docker, không cần mạng: xem [`deploy/README.md`](deploy/README.md) (việc VL18). Có thể xếp chồng ba tệp compose:

```bash
cd deploy
# Cơ sở + OCR (PDF/ảnh quét)
docker compose -f docker-compose.yml -f docker-compose.ocr.yml up -d
# Thêm lớp 2 (cần tải mô hình trước: python scripts/tai_mo_hinh.py --only openmed-pii-vi)
docker compose -f docker-compose.yml -f docker-compose.ocr.yml -f docker-compose.lop2.yml up -d
```

Chạy toàn bộ kiểm thử (engine, eval, backend, web): `sh scripts/kiem_thu.sh`.

## Mốc thời gian

| Mốc | Ngày |
|---|---|
| Hạn đăng ký dự thi | 08/12/2026 |
| Vòng Loại (hồ sơ nộp 11–12/12) | sáng 12/12/2026 |
| Bản Beta | 13–23/12/2026 (ngày chốt cụ thể chưa quyết) |
| Vòng Chung kết | sáng 08/01/2027 |

Mốc đăng ký, Vòng Loại và Chung kết theo thể lệ của ban tổ chức; mốc Beta là kế hoạch nội bộ của nhóm.

Quy ước nhánh, commit và quy trình làm việc: xem [`CONTRIBUTING.md`](CONTRIBUTING.md).
