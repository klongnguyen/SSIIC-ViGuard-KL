# Kế hoạch chia dữ liệu và kiểm định thống kê cho bộ tài liệu tự thu thập

> Soạn 10/12/2026 cho trưởng nhóm. Trạng thái: **đề xuất, chờ chốt mục 8**. Chưa đọc tài liệu nào, chưa mở thư mục Drive, chưa chạy đo.
> Liên quan: [`ke-hoach-gan-nhan.md`](ke-hoach-gan-nhan.md) (cách gán nhãn; mục 2.1 của file đó chia 10/20 theo tài liệu, **được kế hoạch này thay bằng chia theo nguồn**), [`kiem-dinh-thong-ke.md`](kiem-dinh-thong-ke.md) (thông số và biểu đồ), [`ke-hoach-kiem-dinh-da-dinh-dang.md`](ke-hoach-kiem-dinh-da-dinh-dang.md) (PDF/OCR/XLSX), [`ke-hoach-cai-tien-khong-dung-trong-so.md`](ke-hoach-cai-tien-khong-dung-trong-so.md) (W1–W3).

## 1. Vấn đề cần giải

VL03 (12 tài liệu giả, 204 thực thể) cho số đẹp nhưng chưa đủ sức thuyết phục: dữ liệu do nhóm soạn, loại hiếm chỉ 2 đến 9 mẫu. Bộ mới gồm hợp đồng, hóa đơn, chứng từ của bốn nguồn: `hop-dong-hien-phat`, `hop-dong-sfsv`, `hop-dong-tay-a`, `thong-tin-hoa-don`. Để số đo mới có giá trị, phải trả lời được ba câu:

1. Hệ thống chính xác và **bảo vệ** được đến đâu trên tài liệu thật, kèm khoảng tin cậy?
2. Các cải tiến W1 (tên gọi ngắn) và W2 (họ tên không dấu) có giúp thật hay chỉ là may mắn?
3. Số đo này có đúng với một doanh nghiệp **chưa từng thấy** không?

## 2. Điều kiện ràng buộc đã biết

- **Chỉ có 4 nguồn.** Tài liệu cùng một doanh nghiệp dùng chung mẫu, tên công ty, người ký, định dạng. Chúng **không độc lập** dù là tệp khác nhau. Vì vậy cỡ mẫu hiệu dụng nhỏ hơn số tệp, và KTC theo từng tài liệu sẽ **quá hẹp** nếu không xét nguồn.
- **Cùng một văn bản, nhiều bản** (Word và PDF) chỉ tính một lần. Bộ chấm hiện từ chối nhóm trùng (`reviewed_gold`).
- **`hop-dong-hien-phat` đã bị chạy mô hình một lần** (ngày 09/12, 5 tài liệu; chỉ xem số đếm tổng hợp, chưa có nhãn). Coi nguồn này là **đã lộ**: không dùng làm tập kiểm thử khóa.
- **W1, W2, W3 được thiết kế từ phân tích lỗi VL03, không từ bộ này.** Điều đó cho phép đo chúng như kiểm chứng ngoài, miễn là không sửa gì sau khi nhìn kết quả.
- Mô hình không huấn luyện: dữ liệu chỉ dùng để **đo** và để **chỉnh luật** (nếu quyết định chỉnh).
- Chưa biết: số tệp, số nhóm nguồn sau khi loại trùng, số thực thể mỗi loại ở từng nguồn. Cần kiểm kê (mục 4, bước 0).

## 3. Phương án chia

Quyết định phải chốt **trước khi xem dự đoán nào**.

| Phương án | Cách chia | Ưu | Nhược |
|---|---|---|---|
| **A. Đo ngoài, không chỉnh luật** | Toàn bộ là tập kiểm thử, đo một lần với mã đã khóa | Cỡ mẫu lớn nhất, kết luận sạch, đơn giản | Không dùng dữ liệu để cải thiện; nếu lộ điểm yếu lớn thì không sửa được mà vẫn công bố |
| **B. Chia theo nguồn (đề xuất)** | Phát triển = `hop-dong-hien-phat` (đã lộ). Kiểm thử khóa = ba nguồn còn lại | Đo được khả năng sang doanh nghiệp mới; dùng nguồn đã lộ đúng vai trò; kiểm thử không bị rò rỉ mẫu | Tập phát triển nhỏ (khoảng 5 nhóm nguồn); kiểm thử chỉ có 3 cụm nên phương sai giữa nguồn lớn; hóa đơn khác hợp đồng nên so sánh gộp có thể trộn hai loại văn bản |
| **C. Chia ngẫu nhiên phân tầng theo nguồn** | Mỗi nguồn chia theo nhóm nguồn vào cả hai tập | Cả hai tập có đủ loại tài liệu; sức mạnh thống kê cao hơn B | Cùng doanh nghiệp ở cả hai tập: chỉnh luật theo mẫu hợp đồng của họ sẽ làm tập kiểm thử đẹp giả; chỉ đo được "doanh nghiệp đã thấy" |

**Đề xuất B**, vì câu hỏi (3) chỉ trả lời được khi tập kiểm thử có doanh nghiệp chưa thấy. Nếu sau kiểm kê ba nguồn kiểm thử có **dưới khoảng 15 nhóm nguồn** gộp lại, chuyển sang A (đo ngoài toàn bộ, không chỉnh luật) thay vì chia nhỏ hơn: chia nhỏ làm KTC rộng đến mức không kết luận được gì.

Quy tắc chung mọi phương án:
- Đơn vị chia là **nhóm nguồn** (một văn bản và các bản Word/PDF của nó, hoặc các bản cùng họ mẫu). Không bao giờ tách bản Word và bản PDF của cùng văn bản.
- Chia, khóa danh sách và băm (SHA-256 của danh sách) **trước** khi chạy bất kỳ dự đoán nào trên tập kiểm thử. Nếu có bốc thăm, ghi hạt giống.
- Tập kiểm thử chỉ được chạy **một lần** với mã nguồn đã chốt commit, chính sách và ngưỡng đã chốt.
- Báo cáo luôn kèm kết quả **từng nguồn** bên cạnh số gộp.

## 4. Quy trình

| Bước | Việc | Đầu ra | Ai |
|---|---|---|---|
| 0 | Kiểm kê chỉ bằng số đếm: số tệp theo nguồn và định dạng, số nhóm nguồn sau khi loại trùng, có bản Word/PDF trùng không. Không ghi nội dung | Bảng theo dõi (ngoài repo) | Trưởng nhóm; Claude có thể viết script chỉ in số đếm và hash |
| 1 | Chọn phương án (mục 3), khóa danh sách chia và băm | `chia_tap.json` có hash | Trưởng nhóm |
| 2 | Gán nhãn theo [`ke-hoach-gan-nhan.md`](ke-hoach-gan-nhan.md) và [`HUONG-DAN-GAN-NHAN.md`](../eval/HUONG-DAN-GAN-NHAN.md); chuyển comment sang `.labels.json` bằng `eval/comment_sang_nhan.py` | Gold đã duyệt, khóa hash | Người gán; người thứ hai gán độc lập 20–30% |
| 3 | Đồng bộ mã mới (W1, W2) vào notebook chạy đo. **Hiện notebook v2 vẫn nhúng mã cũ chưa có W1/W2**; việc này cần bạn cho phép đồng bộ | Notebook chạy đúng mã đã khóa | Trưởng nhóm cho phép; Claude đồng bộ |
| 4 | Viết tệp giao thức đo (mục 5), khóa commit và hash trước khi chạy | `protocol` đã băm | Trưởng nhóm duyệt |
| 5 | Chạy phát triển (nếu có), xem lỗi, chỉnh luật. Sau đó khóa lại mã | Mã khóa | Trưởng nhóm |
| 6 | Chạy tập kiểm thử một lần cho mọi cấu hình, lưu dự đoán từng tài liệu | Dự đoán, checkpoint | Trưởng nhóm tự chạy |
| 7 | Tính chỉ số, KTC, kiểm định, biểu đồ; viết kết luận theo mẫu ở mục 7 | Bảng, hình, đoạn văn | Cùng đọc kết quả |

## 5. Giao thức đo (chốt trước khi chạy)

**Cấu hình so sánh.**
- Đối chứng: Regex; GLiNER thuần; GLiNER cộng hậu xử lý; Regex + GLiNER.
- ViGuard hiện hành (W1 và W2 bật).
- Cắt bỏ từng phần (ablation) bằng công tắc đã có trong `detect()`: A0 = tắt `link_names` và `unaccented_names`; A1 = bật `link_names`; A2 = bật cả hai (chính là ViGuard hiện hành). Lưu ý A0 không phải số VL03 chính thức, vì từ đó mã còn thay đổi những chỗ khác.

**Chỉ số chính, chốt trước:** micro F2 khớp chặt trên toàn tập kiểm thử (cùng định nghĩa với số chính thức VL03) và **tỉ lệ thực thể lộ hoàn toàn** (chỉ số bảo mật). Chỉ số phụ: P, R, F1, F2 theo loại, khớp chồng lấn, che thừa, macro F2, thời gian và RAM.

**Họ so sánh khẳng định (hiệu chỉnh Holm, 3 phép):**
1. A2 so với Regex + GLiNER hậu xử lý (cấu hình gần nhất, KTC trước đây chồng lên nhau).
2. A1 so với A0 (tác dụng của W1).
3. A2 so với A1 (tác dụng của W2).

Mọi so sánh khác (so với Regex, GLiNER thuần, từng loại, từng nguồn) là **thăm dò**: báo giá trị, không dùng p để kết luận, ghi rõ không hiệu chỉnh.

**Tác dụng riêng của W1 và W2.** F2 toàn tập loãng đi vì họ tên chỉ là một phần thực thể. Hai chỉ số hẹp hơn, cũng chốt trước:
- W1: tỉ lệ che kín của `HO_TEN` dạng tên gọi ngắn (nhãn gán theo hướng dẫn: "anh Hùng" thì nhãn là "Hùng").
- W2: cần văn bản không dấu. Bộ thật nhiều khả năng có dấu, nên tạo **biến thể không dấu của chính các tài liệu đó** bằng script (bỏ dấu, tính lại vị trí nhãn). Cặp gốc và không dấu của cùng tài liệu là **ghép cặp**, không độc lập.

## 6. Kiểm định thống kê

Dùng lại bộ công cụ có sẵn: `eval/benchmark_stats.py` (`scores`, `summarize`, `by_type`, `paired_comparison`, `compare_family`, `holm`, `diagnostics`), `eval/benchmark_session.py`, `eval/benchmark_plots.py`.

| Việc | Cách làm | Ghi chú |
|---|---|---|
| Khoảng tin cậy của F2, che kín | Bootstrap lấy mẫu lại **nhóm nguồn**, phân tầng theo nguồn (giữ nguyên số nhóm của mỗi nguồn trong mỗi lần lấy mẫu) | Mã hiện lấy mẫu theo tài liệu; sau khi loại trùng một nhóm nguồn là một tài liệu nên khớp. Cần thêm phân tầng theo nguồn: **việc phải viết** |
| Khác biệt giữa hai cấu hình | ΔF2 bootstrap cặp trên cùng tài liệu; p bằng hoán vị đổi nhãn A/B nguyên tài liệu; hiệu chỉnh Holm cho họ khẳng định | Đúng exact khi số tài liệu không quá 14, lớn hơn thì Monte Carlo (đã có) |
| Nhất quán giữa các nguồn | Báo ΔF2 riêng từng nguồn, và kết quả khi **bỏ lần lượt từng nguồn** (leave-one-source-out) | **Việc phải viết.** Đây là bằng chứng chính để nói cải tiến "không chỉ đúng với một doanh nghiệp" |
| Theo loại thực thể | Recall và Precision kèm KTC Wilson, ghi n cạnh tên loại | Loại có dưới khoảng 10 thực thể trên tập kiểm thử: chỉ báo số đếm, không kết luận |
| Độ bền | So gốc với biến thể không dấu và NFD trên cùng tài liệu bằng hiệu cặp theo tài liệu | Trả lời H5 |
| Đồng thuận nhãn | F1 span giữa hai người gán (khớp chặt), kèm danh sách bất đồng; kappa chỉ khi chốt trước đơn vị token/BIO | Trên 20–30% tài liệu gán hai lần |
| Thời gian | Hồi quy tuyến tính thời gian theo số từ, ms/từ và R² | Trả lời H8 |

**Giới hạn phải nêu trong mọi kết luận.** Với 3–4 nguồn, giả định "tài liệu độc lập" của bootstrap và hoán vị chỉ đúng xấp xỉ, nên **p là chỉ số mô tả, không phải bằng chứng tổng quát hóa**; bằng chứng tổng quát hóa là sự nhất quán qua các nguồn. KTC theo thực thể (Wilson) chưa xét phân cụm nên thấp hơn độ bất định thật.

**Độ rộng KTC cần kỳ vọng** (Wilson 95%, tính theo thực thể, chỉ để hình dung):

| Số thực thể của một loại | Nếu bắt đúng 100%, cận dưới | Nếu bắt đúng khoảng 90%, KTC |
|---|---|---|
| 10 | 0,72 | không tính |
| 20 | 0,84 | 0,70–0,97 (rộng 0,27) |
| 30 | 0,89 | 0,74–0,97 (rộng 0,22) |
| 50 | 0,93 | 0,79–0,96 (rộng 0,17) |
| 100 | 0,96 | 0,83–0,94 (rộng 0,12) |
| 200 | 0,98 | 0,85–0,93 (rộng 0,08) |

Nghĩa là muốn nói "Recall của một loại trên 0,9" thì cần khoảng 50 thực thể loại đó trở lên; với khoảng 20 thực thể chỉ nói được "không thấp hơn khoảng 0,8". Số tài liệu cần để thấy một ΔF2 cụ thể phải tính sau khi có độ lệch chuẩn của hiệu cặp từ tập phát triển (công thức n bằng bình phương của (z của alpha cộng z của beta) nhân sigma_d chia delta); chưa tính được lúc này.

## 7. Cách viết kết luận (mẫu)

> Trên [N] tài liệu thuộc [k] nguồn doanh nghiệp chưa dùng để chỉnh luật, ViGuard đạt micro F2 = [..] (KTC 95% bootstrap theo nhóm nguồn [..–..]) và [..]% thực thể được che kín. So với Regex + GLiNER hậu xử lý, ΔF2 = [..] (KTC [..–..]), p sau Holm = [..]; hiệu này cùng dấu ở [x]/[k] nguồn. Mẫu nhỏ và chỉ có [k] nguồn nên kết quả mô tả, chưa chứng minh tổng quát hóa.

Không dùng từ "chứng minh" hay "vượt trội" khi KTC của ΔF2 chứa 0 hoặc khi chỉ đúng ở một nguồn. Hồ sơ nộp 11–12/12 chỉ ghi phần này là **đang thực hiện**, không ghi số chưa đo.

## 8. Cần trưởng nhóm chốt

1. Phương án chia (mục 3): **B (đề xuất)**, A hoặc C.
2. Nếu chọn B: xác nhận `hop-dong-hien-phat` là tập phát triển, ba nguồn còn lại là kiểm thử khóa. Chấp nhận việc hóa đơn và hợp đồng khác loại văn bản (báo cáo cả số gộp lẫn số từng nguồn).
3. Chỉ số chính và họ so sánh khẳng định (mục 5); tiêu chí "đạt": xem bảng C1–C8 ở mục 8b, chờ trưởng nhóm sửa ngưỡng.
4. (Notebook mới đã nhúng mã hiện hành có W1, W2; notebook v2 cũ không đổi.)
5. (Đã rà soát bởi người thứ hai, không gán độc lập: không có chỉ số đồng thuận.) Có cần thêm người gán độc lập một phần không.
6. (Đã viết notebook và `kiem_dinh_b.py` gồm kiểm kê, chia tập, phân tầng, từng nguồn, leave-one-source-out, biến thể không dấu.) Công cụ còn thiếu: script kiểm kê chỉ in số đếm, `chia_tap.py`, phân tầng theo nguồn trong bootstrap, báo cáo từng nguồn và leave-one-source-out, tạo biến thể không dấu.

## 8b. Đã làm 10/12: notebook phương án B, tiêu chí đạt đề xuất

**Notebook** `eval/notebooks/ViGuard_KiemDinh_ThongKe.ipynb` (dựng bằng `scripts/tao_notebook_kiem_dinh_b.py`, đã gitignore; mã nhúng `eval/kiem_dinh_b.py` + `comment_sang_nhan.py`). Thứ tự: cấu hình → mã nhúng → venv CPU → mô hình → tải Drive (chỉ đọc) → kiểm kê/chia tập (chỉ in số đếm) → chuyển comment thành nhãn → **khóa** → dự đoán tập phát triển → dự đoán tập kiểm thử (mỗi cấu hình×biến thể **một lần**) → kiểm định → lưu Drive. Agent không chạy notebook và không đọc tài liệu.

**Nhãn dư bỏ qua:** comment không thuộc 14 mã chính thức bị loại khỏi văn bản trích và chỉ báo số lượng (ví dụ "NGAY_KY ×1"), nên không đổi hash chữ trích và không thành thực thể. Người thứ hai mới *rà soát* nhãn của người thứ nhất, chưa gán độc lập, nên **không** báo hệ số đồng thuận (kappa/F1 giữa hai người); chỉ ghi "đã rà soát bởi 2 người".

**Tiêu chí đạt đề xuất** (trong `CRITERIA`, khóa trước khi đo; mỗi tiêu chí có 4 kết luận: ĐẠT / CHƯA ĐẠT / CHƯA ĐỦ BẰNG CHỨNG / KHÔNG KẾT LUẬN khi mẫu quá ít):

| | Tiêu chí | Ngưỡng |
|---|---|---|
| C1 | Tỉ lệ thực thể lộ hoàn toàn (ViGuard A2), cận trên KTC 95% | ≤ 0,10 |
| C2 | micro F2 khớp chặt (A2), cận dưới KTC 95% | ≥ 0,80 |
| C3 | F2 từng nguồn kiểm thử có ≥ 10 thực thể | mỗi nguồn ≥ 0,70 |
| C4 | Không kém đối chứng: ΔF2 (A2 − Regex+GLiNER), cận dưới | ≥ −0,02 |
| C5 | Tốt hơn đối chứng (khẳng định, Holm): cận dưới ΔF2 > 0, p Holm < 0,05 | |
| C6 | W1 có tác dụng (A1 − A0), như C5, không nguồn nào giảm quá 0,01 | |
| C7 | W2 có tác dụng trên văn bản không dấu (A2 − A1), như C6 | |
| C8 | Recall chồng lấn mỗi loại có ≥ 10 thực thể | ≥ 0,80 |

Cơ sở: VL03 giả cho F2 0,889 (KTC 0,83–0,93), lộ hoàn toàn 6,9%; tài liệu thật khó hơn nên nới nhẹ. Hai ngưỡng C1/C2 là "đạt cho một công cụ che trước khi người duyệt", không phải đủ để bỏ qua bước duyệt. Với 3 nguồn kiểm thử, C5–C7 rất dễ ra "chưa đủ bằng chứng"; đó là kết quả trung thực, hãy báo ΔF2 từng nguồn. Đây là **gợi ý**; trưởng nhóm sửa ngưỡng trước khi khóa. Dừng nếu tập kiểm thử dưới 15 nhóm nguồn (chuyển phương án A).

**Nhật ký kiểm kê trong sản phẩm (ý kiến trưởng nhóm):** ghi ai, lúc nào, thao tác nào, số đếm thực thể theo loại, lỗi bị từ chối; quản trị viên **không** xem được nội dung tài liệu người dùng đã tải lên. Đối chiếu mã hiện có: `backend/app/audit.py` đã ghi `user_id`, `dept_id`, hành động, thời điểm, số đếm theo loại, quyết định, chuỗi HMAC, không giữ giá trị gốc; tài liệu chỉ nằm RAM theo chủ sở hữu. **Còn thiếu:** (1) chưa có API/giao diện cho quản trị đọc nhật ký; (2) bị từ chối/lỗi (DocxRejected, dữ liệu lệch...) chưa thành dòng nhật ký, chỉ có đăng nhập sai; (3) chưa ghi tên tệp/băm/kích thước (nên ghi băm chứ không ghi tên nếu tên có thể lộ thông tin); (4) hiển thị phải có tên người dùng thay vì UUID. Chưa sửa mã; chờ trưởng nhóm cho phép (xem mục 8).

## 9. Việc kế tiếp và lịch

| Khi | Việc |
|---|---|
| 10–11/12 | Chốt mục 8; kiểm kê bằng số đếm; chọn phương án chia |
| 11–13/12 | Viết công cụ còn thiếu trên dữ liệu giả; gán thử 2–3 tài liệu để lấy tốc độ |
| 13–19/12 | Gán nhãn, người thứ hai gán phần chồng, khóa gold |
| 19–20/12 | Chốt mã, giao thức đo, băm |
| 21–23/12 | Chạy tập kiểm thử một lần, tính kiểm định, viết kết luận |

Nếu thiếu thời gian, thứ tự cắt: bỏ biến thể không dấu (W2 chỉ còn kiểm tra hồi quy), giảm phần người thứ hai, nhưng **không bỏ** việc khóa tập kiểm thử và hash.

## 10. Rủi ro

| # | Rủi ro | Cách giảm |
|---|---|---|
| 1 | Tập kiểm thử chỉ có 3 cụm nên phương sai giữa nguồn lớn | Báo từng nguồn; leave-one-source-out; không kết luận tổng quát từ p |
| 2 | Nguồn phát triển đã lộ và quá nhỏ để chỉnh luật có ý nghĩa | Nếu không đủ lỗi để học thì chuyển sang A, không sửa luật |
| 3 | Gán nhãn thiếu, làm Precision thấp giả | Gán đủ mọi lần xuất hiện; script cảnh báo giá trị lặp chưa gán |
| 4 | Một người gán, thiên lệch | Người thứ hai gán phần chồng; nếu không có thì ghi giới hạn |
| 5 | Notebook chạy mã cũ, kết quả không phản ánh W1, W2 | Đồng bộ trước khi đo; ghi hash mã trong giao thức |
| 6 | Tài liệu thật có PII rò vào repo hoặc log | Nhãn và tài liệu ngoài repo; agent chỉ làm việc với dữ liệu giả và số đếm |
| 7 | Hóa đơn và hợp đồng khác nhau làm số gộp khó diễn giải | Báo từng nguồn và từng loại văn bản |
