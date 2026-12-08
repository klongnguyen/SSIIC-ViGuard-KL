# Kết quả đánh giá ViGuard (VL03, VL19), lần đo 1, ngày 07/12/2026

Số liệu đầy đủ: [`eval/results/bang_so_lieu.md`](../eval/results/bang_so_lieu.md). Số liệu gốc: `eval/results/ket_qua.json`. Danh sách lỗi: `eval/results/loi_viguard.json`. Mọi con số dưới đây chạy lại được bằng một lệnh (xem mục 6).

## 1. Câu hỏi đánh giá

| | Câu hỏi |
|---|---|
| CH1 | ViGuard che được bao nhiêu phần dữ liệu nhạy cảm, so với cách dùng regex thuần hoặc mô hình AI thuần? |
| CH2 | Mỗi thành phần (regex có kiểm tra, mô hình, hậu xử lý, quy tắc theo nhãn) đóng góp bao nhiêu? |
| CH3 | Kết quả có giữ được khi văn bản bị biến đổi (dấu tổ hợp, không dấu) và khi xử lý tệp Word không? |
| CH4 | Chạy trên máy văn phòng thì nhanh tới đâu, tốn bao nhiêu RAM? |

## 2. Phương pháp

**Dữ liệu (VL03).**
- 12 tài liệu tiếng Việt và song ngữ, gồm 3.392 từ và **204 thực thể nhạy cảm thuộc 11 loại**. Toàn bộ là dữ liệu giả.
- Các thể loại: hợp đồng dịch vụ, hợp đồng song ngữ, email báo giá, danh sách khách hàng, bảng lương, CV, biên bản họp, đơn đề nghị, tin nhắn hỗ trợ viết không dấu và viết tắt, thông báo nội bộ chứa nhiều dãy số "bẫy", hợp đồng lao động, báo cáo sự cố bằng tiếng Anh.
- Mỗi tài liệu có bản .txt, bản .docx và tệp đáp án.

**Gán nhãn.**
- Gán theo [`eval/HUONG-DAN-GAN-NHAN.md`](../eval/HUONG-DAN-GAN-NHAN.md), viết trước khi soạn dữ liệu.
- Nhãn được đánh dấu ngay trong tài liệu nguồn (`eval/nguon/`), và được gán xong trước lần chạy hệ thống đầu tiên.
- Số định danh (CCCD, MST, SĐT, số thẻ…) được sinh giả, hợp lệ theo đúng quy tắc, với hạt giống cố định.
- Có test bảo đảm dữ liệu đã dựng đúng bằng bản dựng lại từ nguồn, nên không thể sửa tay đáp án mà không để lại dấu vết.

**Chỉ số.**
- **Precision, Recall, F1, F2** theo từng loại và gộp chung, theo hai cách khớp:
  - khớp chặt: đúng vị trí đầu, vị trí cuối và loại;
  - khớp chồng lấn: cùng loại, có ít nhất một ký tự chung.
- **F2 là chỉ số chính.** F2 coi Recall nặng gấp đôi Precision, vì bỏ sót một số CCCD (lộ dữ liệu) đắt hơn nhiều so với che thừa một từ.
- **Chỉ số bảo mật**, không xét loại, phản ánh đúng thứ người nhận bản che nhìn thấy:
  - *che kín*: mọi ký tự của thực thể đều bị che;
  - *lộ một phần*;
  - *lộ hoàn toàn*;
  - *che thừa*: tỉ lệ ký tự không nhạy cảm nhưng bị che.
- **Khoảng tin cậy 95%:** bootstrap 2000 lần, lấy mẫu lại theo tài liệu.

**Các cấu hình so sánh (ablation).**

| Cấu hình | Thành phần |
|---|---|
| Regex | Regex có kiểm tra hợp lệ (mã tỉnh CCCD, chữ số kiểm tra MST, Luhn, từ khóa ngữ cảnh) và nhãn của phòng ban |
| GLiNER thuần | Mô hình `gliner_multi-v2.1` được hỏi đủ 10 loại bằng tên tiếng Anh (zero-shot), không regex, không hậu xử lý |
| GLiNER + hậu xử lý | Mô hình cho họ tên, tổ chức, địa chỉ, cộng thêm: mở rộng viết tắt, cắt đoạn gối đầu, nối mảnh địa chỉ, lọc vai trò và cơ quan nhà nước |
| Regex + GLiNER | Kết hợp hai dòng trên, giải quyết chồng lấn |
| **ViGuard đầy đủ** | Thêm quy tắc địa chỉ theo nhãn ("Địa chỉ:", "Address:") và tên doanh nghiệp theo loại hình pháp lý |
| ViGuard, mô hình khác | Như trên, thay bằng `gliner_multi_pii-v1` |

**Môi trường đo.**
- Laptop AMD Ryzen 7 5800HS (8 nhân, 16 luồng), 15,4 GB RAM.
- Chỉ dùng CPU, chạy trong Docker với `--network none`. Như vậy mọi kết quả đều đạt được khi không có Internet.

## 3. Kết quả chính

| Cấu hình | F2 (KTC 95%) | Che kín | Lộ hoàn toàn | Che thừa |
|---|---|---|---|---|
| Regex | 0,459 (0,41–0,51) | 40,7% | 59,3% | 0,5% |
| GLiNER thuần | 0,387 (0,34–0,44) | 43,6% | 49,5% | 5,5% |
| GLiNER + hậu xử lý | 0,490 (0,45–0,53) | 47,1% | 47,1% | 3,2% |
| Regex + GLiNER | 0,851 (0,79–0,90) | 86,3% | 7,8% | 3,7% |
| **ViGuard đầy đủ** | **0,889 (0,83–0,93)** | **90,2%** | **6,9%** | 3,7% |
| ViGuard, `gliner_multi_pii-v1` | 0,705 (0,65–0,77) | 69,1% | 30,9% | 3,0% |

**CH1.** ViGuard che kín 90,2% thực thể. Con số tương ứng của regex thuần là 40,7%, của mô hình AI thuần là 43,6%. Tỉ lệ lộ hoàn toàn giảm từ khoảng 50–59% xuống **6,9%**. Khoảng tin cậy của ViGuard (0,83–0,93) không chồng lên khoảng tin cậy của các phương án đơn lẻ.

**CH2.**
- Regex và mô hình bổ sung cho nhau:
  - regex chính xác (Precision 0,94) nhưng chỉ bắt được số định danh;
  - mô hình bắt được tên và địa chỉ nhưng nhầm nhiều;
  - ghép hai phần nâng F2 từ khoảng 0,46–0,49 lên 0,851.
- Quy tắc theo nhãn và theo loại hình doanh nghiệp nâng tiếp lên 0,889, giảm tỉ lệ lộ hoàn toàn từ 7,8% xuống 6,9%. Khoảng tin cậy của hai cấu hình này còn chồng nhau, nên cần tập dữ liệu lớn hơn mới khẳng định được mức tăng này.
- Hậu xử lý cho mô hình (so với GLiNER thuần) tăng Precision từ 0,49 lên 0,70 và giảm che thừa từ 5,5% xuống 3,2%.
- Theo từng loại: các số định danh có kiểm tra hợp lệ (CCCD, CMND, MST, số thẻ, email) đạt **Precision = Recall = 1,00**. Số điện thoại đạt Recall 1,00. Nhãn tùy biến của phòng ban (mã dự án, tên mã viết không dấu) đạt 1,00.
- Mô hình `gliner_multi_pii-v1` chính xác hơn (Precision 0,88) nhưng bỏ sót gần hết địa chỉ, nên F2 thấp hơn hẳn. Đây là căn cứ số liệu để giữ `gliner_multi-v2.1` (quyết định Q10).

**Ngưỡng điểm của mô hình.**
- F2 gần như không đổi trong khoảng ngưỡng 0,30–0,50 (0,886–0,889), rồi giảm dần khi ngưỡng vượt 0,55.
- Ngưỡng 0,50 đang dùng cho F2 cao nhất trong khoảng này với mức che thừa thấp nhất, nên giữ nguyên.

**CH3.**

| Điều kiện | F2 | Che kín |
|---|---|---|
| Văn bản gốc | 0,889 | 90,2% |
| Dấu tổ hợp (NFD) | 0,889 | 90,2% |
| Không dấu | 0,672 | 75,0% |
| Không có chính sách phòng | 0,861 | 86,8% |

- Văn bản dấu tổ hợp cho kết quả **giống hệt** văn bản gốc. Đây là bằng chứng bước chuẩn hóa (quyết định Q1) hoạt động.
- Văn bản không dấu là điểm yếu: tỉ lệ che kín giảm còn 75%.
- Với tệp .docx: trong 189 giá trị nhạy cảm khác nhau, sau khi che còn 12 giá trị (6,3%) xuất hiện nguyên văn trong tệp xuất. Đó đúng là các chỗ bản văn bản cũng bỏ sót, nghĩa là bước xử lý Word không làm lộ thêm gì.

**CH4.**
- Nạp mô hình mất 8,8 giây, RAM sau khi nạp 2,7 GB.
- Một tài liệu khoảng 280 từ xử lý trong khoảng 2,3 giây.
- Thời gian tăng tuyến tính, khoảng 5–7 mili giây/từ: 1.000 từ mất 5,4 giây, 10.000 từ mất 70 giây.

## 4. Phân tích lỗi (ViGuard đầy đủ)

**Bỏ sót (vì sao còn 6,9% lộ hoàn toàn):**
- **Tên gọi ngắn**: 11/11 họ tên bị sót đều là tên gọi một chữ khi nhắc lại, như "chị Mai", "anh Khoa", "Ông Vinh báo cáo", "Ms Mitchell". **Mọi họ tên đầy đủ đều được che.**
- **Địa chỉ không có nhãn, nằm giữa câu hoặc trong bảng**: sót hoàn toàn 2/25 ("Căn hộ B-12.05, chung cư…", "thôn Trung Nghĩa, xã Hòa Ninh…"). Ngoài ra 6 địa chỉ được che gần hết nhưng sót tên tỉnh ở cuối khi không có chữ "tỉnh/thành phố" đứng trước (", Bình Dương", ", Cần Thơ", ", Ho Chi Minh City").
- **Tên tổ chức không có loại hình pháp lý**: sót 1/25 ("Ví điện tử PayGo Việt").

**Bắt thừa (che thừa 3,7% ký tự):**
- Tên ngân hàng (9 lần): theo hướng dẫn gán nhãn, đây không phải thông tin nhạy cảm.
- Tiêu đề và cụm chung bị nhận là tổ chức (9 lần): "ĐẠI DIỆN BÊN A", "CCCD", "Phòng Vận hành", "bảo hiểm xã hội".
- Cơ quan nhà nước chưa có trong danh sách lọc (2 lần).
- Số tiền như "14.250.000" bị nhận là số tài khoản (4 lần), vì đứng gần tên ngân hàng.
- Số hợp đồng trùng định dạng số di động (1 lần).
- Địa danh chung như "Hà Nội", "TP. Hồ Chí Minh" (3 lần).

## 5. Hạn chế và mối đe dọa tính hợp lệ

1. **Bộ dữ liệu nhỏ** (12 tài liệu), nên khoảng tin cậy còn rộng (±5 điểm F2). Kế hoạch CK03, CK04 mở rộng lên 40 tài liệu.
2. **Dữ liệu tự soạn, không phải tài liệu thật.** Văn phong có thể đều đặn hơn tài liệu thực tế.
3. **Một người soạn và gán nhãn**, cũng là bên phát triển các quy tắc. Các quy tắc địa chỉ và tên doanh nghiệp được viết trước khi soạn bộ dữ liệu này (cùng ngày 07/12), dựa trên một hợp đồng thật mà trưởng nhóm chạy thử, và không dùng bộ này để chỉnh. Dù vậy vẫn có thể có thiên lệch. Cần gán nhãn chéo (CK10) và một **tập giữ riêng** do người khác soạn.
4. **Lần đo này là số liệu chính thức.** Mọi cải tiến rút ra từ phân tích lỗi ở mục 4 phải được đo trên tập giữ riêng, không đo lại trên chính bộ này, để tránh "học thuộc đề".
5. Ngoài phạm vi Vòng Loại: ngày sinh, biển số xe, số điện thoại bàn chưa được nhận diện.
6. Đo trên một laptop. Tốc độ phụ thuộc CPU. Chưa đo trên máy thi.

## 6. Cách chạy lại

Hướng dẫn từng bước cho Windows (PowerShell), cách đo trên tập giữ riêng hoặc tài liệu thật: [huong-dan-do-luong.md](huong-dan-do-luong.md).

```bash
python eval/xay_du_lieu.py --docx          # dựng lại eval/data từ eval/nguon
docker run --rm --network none \
  -v "$PWD:/repo:ro" -v "<mo-hinh>:/models:ro" -v "$PWD/eval/results:/out" \
  -e HF_HUB_OFFLINE=1 -e HF_HUB_CACHE=/models/hf-cache -e VIGUARD_NO_NET=1 -e VIGUARD_COMMIT=$(git rev-parse --short HEAD) \
  --entrypoint python viguard-api:vl18 -X utf8 /repo/eval/chay_danh_gia.py --out /out
python eval/viet_bang.py --out eval/results/bang_so_lieu.md
```

Chạy hai lần liên tiếp cho cùng kết quả: mô hình chạy ở chế độ suy luận, và dữ liệu có hạt giống cố định.
