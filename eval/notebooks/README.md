> **Lưu ý (10/12/2026):** các tệp `.ipynb` trong thư mục này không còn nằm trong Git (đã gỡ theo yêu cầu, được `.gitignore` bỏ qua); chúng chỉ tồn tại trên máy trưởng nhóm cùng output. Các liên kết tới notebook bên dưới chỉ mở được ở máy đó. Notebook v2 nhúng bản sao mã nguồn tại thời điểm đồng bộ (chưa có W1 liên kết tên gọi ngắn).

# Benchmark trên Colab trong VS Code

**Tài liệu thực Hiền Phát: chuyển sang [ViGuard_HienPhat_Benchmark.ipynb](ViGuard_HienPhat_Benchmark.ipynb) — bản v2, môi trường riêng, mã nhúng, kiểm tra tokenizer/mô hình trước khi đọc dữ liệu.** Xem [hướng dẫn riêng](README_HienPhat.md). Các mục dưới mô tả notebook VL03 cũ, không phải luồng tài liệu thực v2.

Mở [ViGuard_Benchmark_Colab.ipynb](ViGuard_Benchmark_Colab.ipynb). Notebook có 45 ô giải thích và thao tác; mọi output được để trống. Bạn chạy từng ô và đọc kết quả trước khi tiếp tục. Đây là đánh giá mô hình đã có, chưa có bước huấn luyện.

## Dữ liệu và nơi lưu đã cấu hình

Dữ liệu **đã có trong ZIP**: 12 tệp `.txt` và 12 đáp án `.labels.json` trong `eval/data/`, tổng 204 thực thể giả, kèm `eval/chinh_sach.json`. Sau upload/giải nén trên Colab, dữ liệu nằm ở `/content/SSIIC-ViGuard-KL/eval/data/`. Ô “Dữ liệu đầu vào ở đâu?” liệt kê tài liệu, đếm nhãn và kiểm tra vị trí nhãn trước khi chạy mô hình.

Theo yêu cầu trưởng nhóm, `SAVE_TO_DRIVE=True`, `DRIVE_PARENT_ID=10nAwUDnwoSxJvzAi2xsaewhoAc0QvkIE`. Ô xác thực dùng tài khoản Google của người chạy để tạo/tìm `benchmark` trong [thư mục cha](https://drive.google.com/drive/folders/10nAwUDnwoSxJvzAi2xsaewhoAc0QvkIE). Ô cuối tải ảnh, CSV, báo cáo, protocol, checkpoint và ZIP vào `benchmark/<tên phiên>/`; đối chiếu MD5 từng tệp rồi in liên kết đã lưu. Chạy lại ô cuối cập nhật cùng phiên, không tạo bản trùng. Không đổi quyền chia sẻ.

Agent chưa xác thực/ghi vào Drive thật; tài khoản Colab phải có quyền thêm tệp vào thư mục cha. Khi kiểm thử local đặt `SAVE_TO_DRIVE=False`. Nếu kernel đang dùng ZIP cũ, mở runtime mới và upload ZIP mới để có `benchmark_drive.py`; file trên ổ D: không tự đồng bộ vào runtime.

## Kết nối và đưa tệp lên kernel

**Cách hiện hành:** ZIP đầu vào đã được trưởng nhóm upload lên Drive, ID `14c9vXHQ-4CKABH0qQgPPXDB8Q2ENXZro` ([liên kết](https://drive.google.com/file/d/14c9vXHQ-4CKABH0qQgPPXDB8Q2ENXZro/view)). Chạy ô “Nạp mã và dữ liệu từ Google Drive”; khi kernel chưa có repo/ZIP, ô xác thực tài khoản Google, tải trực tiếp theo ID, kiểm tra ZIP/checksum và hash nội dung rồi giải nén. Dùng tài khoản có quyền đọc tệp; không cần bật chia sẻ công khai. Nếu kernel đã có repo thì tiếp tục dùng repo đó. Các bước upload thủ công dưới đây là cách dự phòng.

1. Tiện ích chính thức `Google.colab` và Jupyter đã có trong VS Code của trưởng nhóm (kiểm tra 09/12).
2. Trong notebook chọn **Select Kernel → Colab → Auto Connect** và đăng nhập Google qua giao diện.
3. Chuẩn bị ZIP trên máy bằng PowerShell, chạy từ thư mục repo:

   ```powershell
   .\.venv\Scripts\python.exe -X utf8 scripts/dong_goi_colab.py --out eval/runs/colab/viguard_colab.zip
   ```

   Tệp đã tồn tại thì chọn tên/thư mục xuất khác. Script chỉ đóng danh sách mã nguồn và dữ liệu giả VL03 được cho phép; không đóng `.env`, khóa, mô hình, hồ sơ cá nhân hay tập giữ riêng.
4. Bấm phải tệp `viguard_colab.zip` trong Explorer → **Upload to Colab**. Notebook sẽ tìm `/content/viguard_colab.zip`, kiểm tra đường dẫn và mã băm rồi giải nén.
5. Kernel ở máy Google, nên đường dẫn Windows của máy bạn không dùng được ở đây. Kết quả nằm trong `eval/runs/` của repo trong kernel; dùng **Colab → Contents** để xem. Có thể mount Drive bằng lệnh của tiện ích để lưu bền. ZIP xuất không tự xuất hiện trên ổ D:.

Hướng dẫn chính thức: [quick start](https://github.com/googlecolab/colab-vscode#quick-start), [file upload và Contents](https://github.com/googlecolab/colab-vscode/wiki/User-Guide#working-with-files), [giới hạn một số API Colab trong VS Code](https://github.com/googlecolab/colab-vscode/wiki/Known-Issues-and-Workarounds).

## Chạy theo hai chế độ

| Chế độ | Việc thực hiện | Cần mô hình/GPU |
|---|---|---|
| `historical` (mặc định) | Đọc JSON chính thức ngày 07/12, tự kiểm tra P/R/F2; vẽ B1/B3/B4/B6/B7/B8 | Không cần |
| `new` | Chốt protocol; chạy từng cấu hình trên VL03, lưu checkpoint từng tài liệu; tính thống kê và vẽ B1/B2/B3/B4/B5/B10; đo tốc độ tùy chọn | Cần GLiNER; CPU hoặc CUDA do bạn chọn |

Mặc định 5 cấu hình dùng mô hình chính; bật `INCLUDE_PII=True` **trước khi tạo phiên** để thêm đối chứng thứ sáu. Tải mô hình bằng script sẵn có của dự án, giữ revision và kiểm tra SHA-256. Môi trường suy luận mặc định theo `constraints.txt`; nếu dùng gói khác trên Colab phải ghi rõ và giữ metadata. GPU Colab không dùng để suy ra tốc độ trên laptop CPU.

Kết quả mới không ghi đè `eval/results/ket_qua.json`. Mỗi phiên có `protocol.json` (commit, hash mã nguồn/dữ liệu/chính sách, phiên bản gói, seed, cấu hình), `model_info.json`, checkpoint `predictions_*.json`, bảng CSV, báo cáo Markdown và ảnh PNG 300 dpi/SVG. Chạy lại cấu hình đã có checkpoint bị chặn; tạo phiên mới khi cần chạy lại. Sau khi tính toán, lưu ZIP xuất ra nơi bền trước khi runtime bị thu hồi.

## Thống kê và giới hạn

- F2 micro tính từ số đếm gộp. Bootstrap cặp lấy mẫu lại nguyên tài liệu, cùng bộ chỉ số tài liệu cho hai hệ thống. KTC 95% dùng percentile bootstrap.
- p hai phía từ hoán vị đầu ra nguyên tài liệu: exact khi có tối đa 14 tài liệu, Monte Carlo với hiệu chỉnh +1 khi nhiều hơn; hiệu chỉnh Holm trên cả họ đối chứng đã chọn. Cần giả định tài liệu độc lập và tính hoán đổi dưới giả thuyết không.
- Không dùng đuôi bootstrap như p-value; không mặc định McNemar thường ở mức thực thể. Không suy khả năng tổng quát hóa từ p nhỏ trên 12 tài liệu tự soạn.
- Theo loại: báo số thực thể và số tài liệu chứa loại đó. KTC Recall không xuất nếu chỉ có một tài liệu chứa loại; các lượt bootstrap không có đáp án loại đó bị loại khỏi KTC Recall và có số đếm `recall_valid_draws`.
- Ma trận B5 là ghép chẩn đoán theo ranh giới/giao nhau, không thay thế điểm khớp chặt; lỗi ranh giới có thể nằm trên đường chéo. B10 phân loại lỗi kỹ thuật, chưa phải phân tích nguyên nhân thủ công.
- B6/B7 ở chế độ `historical` là số cũ, chưa phải lần chạy mới. B9 và độ đồng thuận nhãn cần dữ liệu/người duyệt độc lập nên chưa tự sinh. Notebook không tự tinh chỉnh ngưỡng trên tập kiểm tra.
- Tập giữ riêng chưa duyệt bị chặn; sự cố Q16/bảng vẫn phải công bố theo [README](../giu_rieng/README.md). ZIP mặc định chỉ có VL03.

Các hàm hỗ trợ nằm trong `eval/benchmark_stats.py`, `benchmark_session.py`, `benchmark_plots.py`; notebook trình bày công thức và luồng chạy trước khi gọi hàm. Agent chỉ kiểm tra notebook bằng số cũ và dữ liệu kiểm thử nhỏ, chưa chạy benchmark mô hình mới thay trưởng nhóm.
