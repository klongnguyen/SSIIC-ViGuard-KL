# Kiểm tra bộ tài liệu thực bằng notebook

**Bản đang dùng:** [ViGuard_HienPhat_Benchmark.ipynb](ViGuard_HienPhat_Benchmark.ipynb) (v2, 26 ô). Bản [ViGuard_HienPhat_ThucTe.ipynb](ViGuard_HienPhat_ThucTe.ipynb) dưới đây giữ lại output cũ để đối chiếu, không tiếp tục chạy.

Trong v2, chạy lần lượt: cấu hình → khôi phục mã nguồn nhúng → cài venv CPU riêng → kiểm tra SentencePiece, AutoTokenizer, SHA và warm-up mô hình bằng câu tổng hợp → tải đầu vào từ Drive → trích chữ → 5 cấu hình do bạn tự chạy → bảng/biểu đồ → chấm khi có nhãn đã duyệt → lưu `benchmark/<phiên>` vào Drive. Không cần ZIP mã cũ. Mỗi ô báo trạng thái riêng và dừng khi chưa qua. Notebook chưa được chạy trên Colab của bạn; kiểm tra cục bộ chỉ dùng tokenizer công khai và tài liệu tổng hợp.

**Sửa lỗi Colab `ensurepip` (09/12):** mở lại notebook từ tệp đã lưu trên máy, chạy lại **bước 2** để nạp mã nhúng mới rồi chạy **bước 3**. Ô tạo venv giờ bỏ qua `ensurepip`, dùng pip của kernel với tùy chọn `--python` để cài pip vào venv. Thư mục venv dở dang từ lần lỗi được dùng tiếp sau khi pip được cài; không cần xóa runtime hay dữ liệu. Chưa có xác nhận bước này qua trên Colab của trưởng nhóm.

Kết quả Colab nằm trong `/content/viguard-benchmark-v2/results/<RUN_ID>`; bản xuất có thể chứa nội dung thật, giữ ngoài Git. Khi chưa có nhãn đã duyệt, chỉ số đếm và thời gian không phải Precision/Recall/F1/F2. Việc lưu Drive có checksum chưa đồng nghĩa tất cả cấu hình đã hoàn tất; xem `run_status.json`.

## Lưu trữ hướng dẫn bản cũ

Mở [ViGuard_HienPhat_ThucTe.ipynb](ViGuard_HienPhat_ThucTe.ipynb), chạy từng ô trên kernel Windows hoặc Colab đang chọn. Không dùng Docker. Notebook này độc lập với notebook số liệu VL03; không đọc dự đoán từ lượt Docker bị dừng trước đó.

**Cấu hình mới nhất:** trưởng nhóm đã đưa tệp lên Drive, ID `1xS8Rgw7JVx0ncj_thjtU6K0oODeFOQC4`, và yêu cầu agent không được đọc tài liệu. Notebook ưu tiên Drive (`USE_LOCAL_INPUTS=False`), dùng cache theo ID. Người dùng tự chạy ô để xác thực/tải/kiểm tra gói; agent không mở liên kết, tài liệu hoặc output dữ liệu. Loader hiện nhận **ZIP tài liệu gốc có thư mục con**, **gói JSON đã chuẩn bị có thể có thư mục bọc/README**, hoặc **một DOCX/XLSX trực tiếp** (Office cũng là ZIP). Không bắt người dùng chuyển sang ba tệp JSON. Các mô tả kiểm kê cũ bên dưới không xác nhận nội dung tệp Drive mới; số tệp và lỗi được hiển thị khi chính người dùng chạy.

Sau lỗi “Sai gói dữ liệu hoặc gói vượt 100 MB”, mở lại notebook để lấy ô dữ liệu đã sửa rồi chạy lại ô đó. Không cần agent đọc ZIP để sửa. Các hàm loader được nhúng sẵn trong ô, nên không cần upload lại gói mã engine để lấy helper mới. Tham số `INSTALL_READERS=True` cho phép kernel cài thư viện đọc nếu thiếu; `ALLOW_LEGACY_DOC=True` cho phép Linux cài antiword để đọc DOC cũ. Không dùng Docker. PDF không có lớp chữ chưa được OCR; tệp không hỗ trợ/đọc lỗi được ghi rõ trong manifest và console. Kích thước, mật khẩu, đường dẫn không an toàn và sai hash có thông báo riêng; không âm thầm coi tệp bị bỏ qua là đã kiểm tra thành công.

Khi bỏ biến thể trùng, chỉ loại PDF có Word cùng nhóm; PDF đứng riêng vẫn được giữ. Kết quả đọc được lưu trong thư mục đầu vào riêng mỗi lượt, có hash ZIP, tránh dùng nhầm JSON còn lại của lượt lỗi. Agent chỉ kiểm tra loader trên ZIP/DOCX/XLSX/PDF tổng hợp, không dùng dữ liệu thật.

## Dữ liệu được chọn

Nguồn cục bộ: `D:\Study\2026\SSIIC\ViGuard-tai-nguyen\du-lieu\hop-dong-hien-phat`.

Đã trích chữ từ 8 tệp hợp lệ, bỏ 1 tệp khóa Office: 3 DOCX, 3 PDF tương ứng, 1 DOC cũ và 1 XLSX. Mặc định chỉ chạy 5 nhóm tài liệu nguồn, ưu tiên Word; bật `INCLUDE_PDF_VARIANTS=True` để xem cả 8 biến thể nhưng không đếm các cặp Word/PDF như nguồn độc lập.

Bản trích chữ nằm ngoài Git tại `ViGuard-tai-nguyen/ket-qua-benchmark/hien-phat/20261209T100110Z/inputs.json`, kèm manifest/hash. DOC cũ được chuyển bằng Word thành một bản DOCX riêng, macro tắt, không sửa gốc. PDF/Excel là nhận diện trên chữ trích bằng pypdf/openpyxl, không phải chức năng che xuất nguyên tệp PDF/Excel. Gói đầu vào không chứa dự đoán.

- **Windows local:** notebook tự đọc bản trích chữ và kiểm tra các tệp gốc còn đúng hash. Nếu nguồn thêm/bớt/đổi nội dung, dừng để trích lại thay vì chạy trên dữ liệu cũ.
- **Colab:** người dùng tự chọn `ViGuard-tai-nguyen/ket-qua-benchmark/hien-phat/notebook_inputs/hien_phat_inputs.zip` bằng nút upload tại ô dữ liệu, rồi chạy lại ô đó. Gói có nội dung thật; việc upload vào kernel Google do người dùng quyết định và thao tác. Agent không upload dữ liệu thật.

## Luồng chạy

36 ô gồm: kiểm tra kernel → nạp mã → nạp đúng dữ liệu thực → chốt môi trường/chính sách/đối chứng → sửa TorchAudio nếu cần → chẩn đoán import → Regex → nạp mô hình → từng cấu hình GLiNER/ViGuard → bảng, biểu đồ số đếm → trang duyệt lỗi → chỉ số khi có nhãn → lưu kết quả.

**Lỗi môi trường đã xác định ngày 09/12:** traceback ô nạp mô hình báo Torch dùng CUDA 13.2, TorchAudio dùng CUDA 13.0. Transformers import thư viện âm thanh qua GLiNER và lỗi theo. Chạy riêng ô “Sửa xung đột TorchAudio/CUDA” để gỡ `torchaudio` khỏi kernel benchmark văn bản; không đổi Torch, mô hình hoặc constraints. Sau khi gỡ, **Restart Kernel** trong VS Code (không xóa runtime), đặt `INSTALL_PACKAGES=False` rồi chạy lại từ đầu. Ô sửa không làm gì nếu TorchAudio đã vắng; notebook chặn chạy tiếp trong kernel vừa gỡ để tránh bộ nhớ import cũ.

Ô “Chẩn đoán môi trường trước khi nạp mô hình” thử import trong tiến trình mới, không đọc tài liệu/nạp trọng số. Chỉ tiếp tục khi `KẾT LUẬN IMPORT: QUA trong tiến trình mới`. Log thư viện nằm tại đường dẫn tạm được in cuối ô, tên `viguard-env-diagnostics.txt`; nếu vẫn lỗi, gửi log đó thay vì output tài liệu. Chưa xác nhận lỗi đã hết trên Colab cho đến khi người dùng chạy lại. Pip check được hiển thị riêng; không tự sửa mọi gói khác có sẵn trong Colab.

Mặc định 5 cấu hình, chính sách rỗng `{}` (chưa có từ điển bí mật doanh nghiệp), mô hình chính đã có; không huấn luyện. Windows dùng mô hình cục bộ nếu có, Colab tải revision ghim nếu thiếu. Cài thư viện và chạy mô hình đều là các ô người dùng trực tiếp thực thi. Không chỉnh ngưỡng/luật giữa lần đo theo kết quả của tập này.

Khi chưa có nhãn đáp án, chỉ báo số dự đoán/thời gian/bảng duyệt; không gọi số đó là số bắt đúng hoặc P/R/F1/F2. Chỉ số và kiểm định nằm ở phần riêng, mặc định bỏ qua, cần `GOLD_DIR` và `GOLD_REVIEWED=True`. Nhãn phải khớp đúng văn bản trong checkpoint; ghi rõ người gán nhãn đã xem dự đoán hay chưa. Tài liệu âm tính đã duyệt được phép có danh sách nhãn rỗng. Mẫu 5 tài liệu cùng doanh nghiệp vẫn nhỏ và chưa đại diện cho nhiều doanh nghiệp.

Kết quả local ngoài repo ở `ViGuard-tai-nguyen/ket-qua-benchmark/hien-phat/notebook/<phiên>`; trên Colab ở `/content/hien-phat-results/<phiên>`. Ô cuối có thể lưu vào Drive cha đã chỉ định, `benchmark/<phiên>`, bằng tài khoản của người dùng. Bảng/trang duyệt/checkpoint có thể chứa thông tin thật: không commit hoặc cho là bản đã che an toàn trước khi duyệt.
