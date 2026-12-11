# Tiến độ ViGuard (cập nhật 11/12/2026: Q17 CK07a–f xong; các mục khác đối chiếu 10/12)

## Kiến trúc nhận diện lai (Q17): đường chạy mặc định, CK07a–f xong, CK07g chờ

- **Đã chốt:** trưởng nhóm chọn kiến trúc lai OpenMed + GLiNER + bộ luật ViGuard. Ba nguồn (luật, GLiNER, OpenMed) → Fusion gom cụm, ghi nguồn → bộ luật chấm, chọn, quét bổ sung → định tuyến tự che hoặc người duyệt. Đặc tả, lý do và số đo làm căn cứ: [phương án Q17](phuong-an-lai-openmed-gliner.md). Sơ đồ: `docs/so-do/lai-*.png`.
- **Triển khai hoàn toàn** (trưởng nhóm quyết định 11/12): kiến trúc lai thay lớp 1 + lớp 2 làm đường chạy chính. **CK07a–CK07f xong 11/12:** engine (`fusion.py`, `chon_ket_qua.py`, `dinh_tuyen.py`, `detect_hybrid`), backend/web/openapi, công cụ đo `eval/do_lai.py`, khóa cấu hình `eval/cau_hinh_lai.khoa.json`. Kiến trúc lai bật mặc định (`VIGUARD_HYBRID`, `=0` là đường dự phòng); lớp 2 cũ và hai tệp `docker-compose.lop2.yml`, `docker-compose.lai.yml` đã gỡ khỏi sản phẩm; sàn ứng viên GLiNER chốt 0,30. Số đã báo cáo (của kiến trúc cũ) không đổi. Số đo thăm dò trên bộ giả VL03 (cấu hình khác, không thay số chính thức 0,889 / 0,706; E hiện 0,914 vì engine đã có W1/W2): lộ hoàn toàn E 3,9% (8/204), H sàn 0,30 3,4% (7/204), chấp nhận hết 0,5%; 3,8 chỗ cần duyệt mỗi tài liệu, độ chính xác 28,3%; thời gian khoảng 1,8–2,0 → 3,3–3,6 giây mỗi tài liệu (hai lượt đo). Chưa đo trên tài liệu thật. Sau khi cập nhật mã, phải `docker compose build api` rồi `up -d` một lần (launcher không build và không tạo lại container).
- **Việc tiếp theo:** CK07g đo một lần trên tập kiểm thử sạch (hạn 31/12, chờ tập đó); TV2 duyệt hợp đồng API; build lại Docker. Xem [kế hoạch](ke-hoach-trien-khai.md) và [phương án Q17](phuong-an-lai-openmed-gliner.md).
- **Chờ trưởng nhóm chốt:** OpenMed Base-184M hay Small-44M; tập kiểm thử sạch; bỏ cấu hình F, I khỏi kế hoạch đo; cách nêu trong hồ sơ Vòng Loại (đề xuất: chỉ ở mục hướng phát triển).
- Các việc khác ngày 11/12 (kiểm định thật, lớp 2, 7 việc sau đánh giá tổng thể) ghi ở [nhật ký thay đổi](nhat-ky-thay-doi.md) và README; mục này chỉ thêm Q17.

## Cải tiến nhận diện và che chữ ký 10/12 (đối chiếu lại tiến độ)

- **Đã commit/push lên `origin/fix/docx-hop-chu-trung`:** `5377fda` (W1 liên kết tên gọi ngắn; sửa bắt thừa "ĐẠI DIỆN BÊN A/B"; S1 thay ảnh chữ ký trong Word bằng khối đặc và xóa ảnh gốc khỏi gói; S2 đề xuất vùng chữ ký trên PDF/ảnh quét; gỡ 3 notebook khỏi Git), `39f03ca` (W2 họ tên không dấu), `9d48bcd` (W3 xếp hạng tên nhãn cho mô hình, API `draft/label-prompts`). **Chưa commit:** P1 sinh regex từ ví dụ và gợi ý tên tiếng Anh trên giao diện chính sách (kèm 2 API `draft/suggest-regex`, `draft/label-names`).
- **Kiểm thử (môi trường QA đầy đủ, 10/12):** engine **297 qua/1 bỏ qua**, eval **47 qua/3 bỏ qua**, backend **109 qua/3 bỏ qua**, web typecheck và 6 test qua. Hook commit chạy bằng Python hệ thống (thiếu pymupdf/Pillow) nên số ca bỏ qua nhiều hơn. Docker api/web đã build lại và chạy bản mới nhất (health `ok`).
- **Chưa đo hiệu quả:** W1, W2, W3, S1, S2, P1 mới có kiểm thử tự động trên dữ liệu giả, một lần chạy GLiNER thật trên ca giả và một lần trưởng nhóm tự thử giao diện (W3: 1/4 mã + 1 báo nhầm → 4/4 không báo nhầm, một nhãn). Chưa có số đo trên tập kiểm thử khóa; chưa thay số VL03 (nay chạy lại VL03 mặc định bật W1, W2 nên ra số khác lần đo 1; tái lập cần tắt `link_names` và `unaccented_names`). Chưa tăng số việc VL/CK hoàn tất (17/21).
- **Ba notebook không còn nằm trong Git** (tệp và output giữ trên máy, `.gitignore`); các liên kết tới notebook trong tài liệu chỉ mở được trên máy trưởng nhóm. Notebook v2 vẫn nhúng mã trước W1.
- **Chưa có PR vào `dev`** (máy không có `gh`): nhánh hơn `origin/dev` 12 commit, chưa gộp. Không đọc được lần chạy CI nào cho các commit hôm nay qua API; cần xem tab Actions/PR trên GitHub.

## Kiểm định đa định dạng và lưu phiên làm việc 10/12

- Đã sửa và push `5704c67` cho lỗi GitHub Actions PR #16 thiếu matplotlib: khai báo requirements kiểm thử bảng/biểu đồ và cài trong workflow. Môi trường QA sạch đã qua engine 186, eval 40, backend 100 và web 6; số bỏ qua local 1/1/3. Workflow có PostgreSQL service [run 48405567837](https://github.com/klongnguyen/SSIIC-ViGuard-KL/actions/runs/48405567837) đã `completed/success` trên đúng bản vá. Chưa có kết quả kiểm định model mới.
- Chưa triển khai bộ chấm/notebook đa định dạng mới hoặc có kết quả kiểm định mới. Trưởng nhóm tiếp tục trực tiếp chạy benchmark; giữ nguyên số VL03 và 17/21 việc hoàn tất.
- Theo yêu cầu trưởng nhóm, đã commit và push **`afee8b5`** (55 tệp) lên `origin/fix/docx-hop-chu-trung`. Notebook trên máy giữ output; bản Git chỉ lưu mã và nội dung hướng dẫn, không lưu output/metadata phiên chạy. Chưa gộp vào `dev`/`main`. Commit tài liệu tiếp theo ghi lại kết quả lưu Git này.
- Kiểm tra trước commit: engine 186 qua/1 bỏ qua, eval 40 qua/1 bỏ qua (gồm test payload LF/CRLF mới), backend 100 qua/3 bỏ qua, web 6 qua, TypeScript/build qua. Đồng bộ payload notebook theo mã hiện hành và giữ nguyên output trên máy; đây là kiểm thử tổng hợp, không phải kết quả kiểm định đa định dạng mới.
- Hook pre-commit đã chạy lại đầy đủ và qua cùng số ca trên khi tạo `afee8b5`, không dùng `--no-verify`. Các notebook có thể tiếp tục hiện thay đổi cục bộ vì output/metadata người dùng được giữ ngoài bản Git; không coi những output này là mã chưa được push.

## Nâng cấp đa định dạng được chốt 10/12

- Trưởng nhóm đã chốt PyMuPDF, PaddleOCR cơ sở, PDF R1 ảnh sạch, Excel E1 chỉ quét/cảnh báo; Granite/Surya/Vintern đưa vào [kế hoạch phát triển](ke-hoach-model-nang-cao.md). Không còn chờ chốt X/P/T/bộ công cụ ở phạm vi này.
- Đã có mã engine/API/web trên nhánh công việc: xem trước PDF/ảnh, duyệt trang, tự thêm vùng, xuất PDF từ pixel đã che; XLSX hiển thị sheet/ô và không xuất workbook. Kho xem trước RAM có TTL/chủ sở hữu/quota và ràng buộc nguồn/chính sách.
- OCR chạy trong venv riêng, model chính thức ngoài repo có revision/SHA-256. Thử trên ảnh giả đọc đúng số điện thoại nhưng thiếu một số dấu tiếng Việt dù confidence cao; UI cảnh báo và bắt buộc duyệt ảnh. Không coi là đã nghiệm thu nhận diện tự động tên/địa chỉ trên scan.
- [Hướng dẫn chạy và giới hạn](huong-dan-da-dinh-dang.md); override Docker OCR đã build/chạy và smoke dữ liệu giả, còn tổng duyệt VL21. Chưa gộp vào dev/main, không tăng số việc VL/CK hoàn tất hoặc thay benchmark VL03.
- Kiểm thử cục bộ mới nhất 10/12 (Python 3.11.15, dữ liệu giả): engine **186 qua/1 bỏ qua**, backend **100 qua/3 bỏ qua**, web **6 qua**, TypeScript/build qua; kiểm tra browser Edge PDF/Excel E1 qua. Không xác nhận GLiNER/PostgreSQL thật, eval hoặc Docker trong lần này.
- **Khởi chạy test tiếp theo 10/12:** Docker API/web đã build với override OCR, db giữ nguyên; health xác nhận GLiNER và PostgreSQL hoạt động. Smoke dữ liệu giả trong container qua PDF R1/OCR CPU/XLSX E1, browser thấy bundle mới; mở http://127.0.0.1:8080 cho trưởng nhóm test. Chưa tổng duyệt tắt Wi-Fi VL21, không thay benchmark hoặc trạng thái gộp nhánh.
- **Mở demo/desktop:** `Mo-ViGuard.cmd` dùng bản có sẵn, không build/pull/recreate; kiểm tra không mở cửa sổ khoảng 4,3 giây khi dịch vụ đã sẵn. Chưa đo khởi động nguội; chưa có app desktop độc lập. Q15 Tauri ở Beta chưa đổi; xem [phương án desktop/demo](phuong-an-desktop-demo.md).

Đây là tiến độ hiện hành, đối chiếu với mã nguồn, lịch sử Git và kiểm thử ngày 09/12. Bảng việc chi tiết ở [kế hoạch triển khai](ke-hoach-trien-khai.md); lịch sử ở [nhật ký thay đổi](nhat-ky-thay-doi.md).

## Trạng thái mã nguồn và kiểm thử

- GitHub đã được kiểm tra ngày 09/12: `dev` ở `3e4302c`, `main` ở `37aed65`. Hai nhánh có cùng nội dung sau PR #13 hoàn tác PR #12. Hướng dẫn đo lường trên `feat/huong-dan-do-luong` chưa có trong hai nhánh này.
- Đợt cập nhật hiện tại nằm trên `fix/docx-hop-chu-trung`, tách từ `dev`: sửa hộp chữ Word bị đọc hai lần, Q16 = b, tập giữ riêng, tài liệu nghiên cứu và tiến độ. Chưa gộp vào `dev`/`main`.
- `sh scripts/kiem_thu.sh` ngày 09/12: **engine 170 qua, 1 bỏ qua; eval 5 qua; backend 90 qua, 3 bỏ qua; web TypeScript sạch, 6 test qua**. Các ca bỏ qua cần GLiNER thật hoặc PostgreSQL thử; lần này không xác nhận lại hai phần đó hay demo trên trình duyệt.
- Image Docker đang chạy **đã build lại 10/12** với mã hiện hành, gồm sửa hộp chữ Word/Q16 và đa định dạng. Chưa tổng duyệt toàn cụm khi tắt Wi-Fi.
- **Notebook benchmark (09/12):** đã chuẩn bị [45 ô cho Colab trong VS Code](../eval/notebooks/ViGuard_Benchmark_Colab.ipynb) và [hướng dẫn](../eval/notebooks/README.md), hỗ trợ bảng/biểu đồ, bootstrap cặp, hoán vị theo tài liệu và Holm. Có kiểm kê dữ liệu VL03 trong ZIP và lưu kết quả vào `benchmark/<phiên>` trong thư mục Drive trưởng nhóm chỉ định; người chạy phải xác thực và có quyền ghi. Đã kiểm tra phần tính toán bằng số cũ/API giả/dữ liệu QA; trưởng nhóm sẽ trực tiếp chạy suy luận mới. Chưa có bộ kết quả kiểm định mô hình mới để thay số chính thức.
- **Notebook tài liệu thực v2 (09/12):** theo yêu cầu xây lại sau lỗi import/tokenizer, đã tạo [26 ô mới](../eval/notebooks/ViGuard_HienPhat_Benchmark.ipynb): mã nhúng, venv CPU riêng, SentencePiece/AutoTokenizer và warm-up trước dữ liệu, 5 cấu hình do trưởng nhóm tự chạy, bảng/biểu đồ và kiểm định chỉ khi có nhãn đã duyệt, lưu Drive có checksum/trạng thái. Bản cũ giữ nguyên để bảo toàn output, không dùng tiếp. Tokenizer công khai đã qua kiểm tra trong môi trường QA sạch; luồng/checkpoint/thống kê kiểm tra bằng dữ liệu tổng hợp. Chưa xác nhận lần chạy Colab mới hoặc kết quả tài liệu thật hoàn tất; không đổi số liệu chính thức hay tăng số việc VL hoàn tất.
- **Lần chạy Colab v2 do trưởng nhóm thực hiện:** 5/5 cấu hình đã hoàn tất trên 5 nhóm nguồn/4069 từ, 0 tệp trích lỗi và lưu Drive đã xác minh checksum. Số dự đoán Regex 13, GLiNER thuần 109, GLiNER hậu xử lý 63, Regex+GLiNER 76, ViGuard 76; thời gian CPU mô tả tương ứng ~0,017/80,02/75,49/75,26/74,94 giây. Chưa có nhãn đáp án được duyệt, nên **chưa có chỉ số chất lượng hoặc kiểm định trên dữ liệu thật**. Đây là suy luận, không huấn luyện; không thay số VL03.

## Vòng Loại

**17/21 việc đã hoàn tất:** 15 việc đã có triển khai gộp vào `dev` và kiểm chứng chức năng; VL04 và VL08 được trưởng nhóm xác nhận đã hoàn tất trong trao đổi ngày 09/12. VL18 đã có cụm Docker nhưng còn kiểm tra ngoại tuyến toàn cụm; 3 việc khác đang làm hoặc chưa hoàn tất. Việc kỹ thuật được tính theo tiêu chí của [CONTRIBUTING.md](../CONTRIBUTING.md).

| Nhóm | Việc đã có |
|---|---|
| Tổ chức và đăng ký | VL04 (chốt đề tài với GVHD và việc nội bộ), VL08 (đăng ký dự thi): trưởng nhóm xác nhận đã hoàn tất |
| Thiết kế và dữ liệu | VL02 (ERD, API), VL03 (12 tài liệu giả, 204 thực thể) |
| Lõi và CSDL | VL05, VL07, VL09, VL10 |
| Giao diện | VL06, VL11, VL16, VL17 |
| Tính năng | VL12 (quét → duyệt → che → xuất), VL13 (chính sách), VL14 (.docx), VL15 (đăng nhập, nhật ký) |
| Đánh giá | VL19: lần đo 1; số liệu chính thức giữ nguyên |

| Việc còn lại | Trạng thái thực tế | Mốc theo kế hoạch |
|---|---|---|
| VL01: so sánh mô hình | Đã đo hai mô hình GLiNER và các cấu hình trên VL03; NlpHUST/underthesea chưa đo đầy đủ | 10/12 |
| VL18: triển khai ngoại tuyến | Image hiện hành đã build/chạy cùng OCR; còn thử toàn cụm khi tắt Wi-Fi cùng VL21 | 10–11/12 |
| VL20: hồ sơ Vòng Loại | Có báo cáo đề xuất v2, tờ giới thiệu, tài liệu nghiên cứu; chưa hoàn tất báo cáo ngắn, slide, video dự phòng | 11/12 |
| VL21: tổng duyệt | Có kịch bản tự động đã chạy trước đây; chưa tổng duyệt khi tắt Wi-Fi | 11/12 |

## Q16 và dữ liệu đánh giá

- **Q16 = b đã triển khai trên nhánh công việc:** nhận số hộ chiếu, BHXH, BHYT theo nhãn cùng dòng/dòng trước; theo cột bảng chữ `|`/tab, gồm cả STK, CMND. Có 27 test mới; backend, web, OpenAPI và hướng dẫn gán nhãn đã cập nhật.
- **Giới hạn Word:** luật cột chưa đọc cấu trúc bảng `.docx`; hiện chỉ dùng được nhãn và giá trị ở hai dòng liền nhau. Đề xuất xử lý đầy đủ ở Chung kết, chưa triển khai.
- **VL03:** giữ số liệu lần đo 1: F2 0,889 (KTC 95% 0,83–0,93), che kín 90,2%; xem [kết quả đánh giá](ket-qua-danh-gia.md). Lần đồng bộ này không đo lại để thay số chính thức.
- **Tập giữ riêng:** 20 tài liệu giả, **448 thực thể**; chờ trưởng nhóm duyệt tại `eval/giu_rieng/duyet.html`. Kiểm tra cấu trúc nhãn ngày 09/12: đúng số đếm, không có lỗi vị trí. Không chạy bộ nhận diện trong lần kiểm tra này.
- **Giới hạn tính độc lập:** Claude đã chạy module Q16 trên tập giữ riêng trước khi duyệt; ý tưởng theo cột có tham khảo bảng D3. Kết quả STK/CMND ở A5, C4, D3 và HO_CHIEU/BHXH không coi là độc lập. Chi tiết trong [README tập giữ riêng](../eval/giu_rieng/README.md) và [nhật ký nhãn](../eval/nhat-ky-nhan.md).
- HO_CHIEU 1, BHXH 3, BHYT 0: chỉ báo số đếm, chưa đủ tính chỉ số theo loại. Cần tài liệu có bảng do người độc lập soạn nếu muốn đánh giá sạch phần này.

## Việc tiếp theo và quyết định còn mở

Trưởng nhóm tiếp tục phụ trách Vòng Loại với công cụ AI hỗ trợ theo phân công đã chốt 07/12. TV2 còn cần duyệt các phần backend; dữ liệu bổ sung độc lập có thể giao TV3, chưa coi là đã giao hoặc đã hoàn thành.

1. Trưởng nhóm duyệt nhãn tập giữ riêng và các biểu mẫu nguồn còn thiếu. VL04 và VL08 đã được xác nhận hoàn tất; C2 (quy định dùng AI) vẫn là mục riêng chưa có kết luận được ghi lại.
   Phần benchmark: trưởng nhóm tự chạy notebook từ chế độ `historical` để hiểu số liệu, rồi chuyển `new` khi sẵn sàng; agent giải thích và cùng đọc kết quả từng bước.
2. Image hiện hành đã build/chạy; không build lại khi chỉ mở demo. Còn tổng duyệt VL21 ngoại tuyến, nghiệm thu tính năng và hoàn tất VL20. Thay đổi mới chưa commit/push/gộp.
3. Nghiệm thu/gộp nâng cấp đa định dạng đã chốt theo [hướng dẫn hiện hành](huong-dan-da-dinh-dang.md); C3 (công khai repo), C5/Q13 (NER tiếng Việt), C7 (ngày Beta) vẫn còn mở. Quét lỗ hổng thư viện theo Q11 trước khi nộp hồ sơ.
4. Chuẩn bị tập bảng độc lập; chỉ đo sau khi nhãn được duyệt và mã đo được chốt. Không sửa engine theo lỗi trên tập giữ riêng rồi gọi đó là kết quả độc lập.

Chung kết chưa được nghiệm thu trọn việc nào trong CK01–CK23. Nhật ký HMAC của CK09 và chính sách phòng ban cơ bản của CK13 đã làm sớm ở Vòng Loại; phần còn lại theo [kế hoạch](ke-hoach-trien-khai.md). Khôi phục, tiện ích Chrome và Gateway vẫn để sau che–xuất theo Q14.
