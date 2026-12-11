# Thử nghiệm người duyệt: lớp 2 có giúp bớt để lộ không

Lập 11/12/2026. Trạng thái: **giao thức và công cụ chấm đã có, chưa chạy với người thật.** Việc tuyển người, xin đồng ý
và điều phối do nhóm làm.

## 1. Câu hỏi

Số đo hiện có của lớp 2 (bộ dò thứ hai OpenMed, tầng "nghi ngờ") chỉ có hai cận: "người duyệt chấp nhận hết" và
"người duyệt lý tưởng". Người duyệt thật nằm giữa hai cận đó. Trên dữ liệu thật, lộ hoàn toàn giảm từ 6,3% xuống 0,5%
nếu chấp nhận hết, nhưng mỗi tài liệu có khoảng 11 nghi ngờ và chỉ 17,3% là đúng. Câu hỏi cần trả lời:

- **Chính:** khi người dùng thật duyệt bản che, bật lớp 2 có làm giảm tỉ lệ đáp án **lộ hoàn toàn** trong bản xuất không?
- **Phụ:** bật lớp 2 làm tăng bao nhiêu thời gian duyệt, và có làm tăng che thừa (người bấm "Che tất cả" cho nhanh) không?

## 2. Thiết kế

- **Trong từng người, đối trọng:** mỗi người làm cả hai điều kiện `lop2_tat` và `lop2_bat`, mỗi điều kiện một nửa số tài liệu.
  Người số lẻ làm khối `lop2_tat` trước, người số chẵn làm `lop2_bat` trước. Cặp tài liệu–điều kiện được xáo theo từng người
  (`phan-cong` trong `eval/cham_nguoi_duyet.py`).
- **Cỡ mẫu:** 6–10 người, 4 tài liệu mỗi người (2 + 2). Cỡ này chỉ đủ cho **thăm dò**: báo hiệu số kèm KTC, không kết luận
  "có ý nghĩa thống kê" nếu KTC chạm 0.
- **Tài liệu:** chỉ dùng tài liệu **giả** có nhãn đáp án. Đề xuất 4 tài liệu VL03 có nhiều loại thực thể:
  `03_email_bao_gia`, `07_bien_ban_hop`, `09_tin_nhan_ho_tro`, `12_bao_cao_su_co`. Người tham gia không được xem đáp án
  hay danh sách lỗi trước đó.
- **Người tham gia:** người chưa làm trong dự án (sinh viên, nhân viên văn phòng). Thành viên nhóm biết đáp án, không tính.

## 3. Chuẩn bị máy

Cùng một máy, cùng bản build. Giữa hai khối, người điều phối chỉ khởi động lại dịch vụ `api` (khoảng 1 phút):

```powershell
# khối lop2_tat
docker compose -f deploy/docker-compose.yml -f deploy/docker-compose.ocr.yml up -d api
# khối lop2_bat
docker compose -f deploy/docker-compose.yml -f deploy/docker-compose.ocr.yml -f deploy/docker-compose.lop2.yml up -d api
```

Tài khoản thử loại Staff, phòng "Kế hoạch". Ngưỡng lớp 2 giữ như tệp compose (`VIGUARD_SECOND_MIN_SCORE` 0,75) và
**không đổi giữa các người tham gia**. Ghi lại ngưỡng đã dùng vào biên bản.

## 4. Quy trình một người (khoảng 30 phút)

1. Đọc và ký phiếu đồng ý (mục 7). Ghi mã ẩn danh P01, P02...; không ghi tên vào phiếu kết quả.
2. Làm quen 3 phút trên một tài liệu mẫu không tính điểm: bấm vào chỗ tô để bỏ chọn, bôi đen một đoạn rồi bấm "Che đoạn này" để thêm chỗ bị sót, nút xuất. Với khối `lop2_bat`, giải thích
   khung "Lớp 2 · cần bạn xem lại" bằng **cùng một câu cho mọi người**: "Đây là những chỗ máy nghi là thông tin cá nhân nhưng
   không chắc. Bạn tự quyết định che hay bỏ qua."
3. Lời dặn chung: "Hãy duyệt như khi bạn sắp gửi tài liệu này cho một công cụ AI bên ngoài. Che những gì bạn cho là thông
   tin cá nhân hoặc bí mật của công ty. Không có giới hạn thời gian."
4. Với mỗi tài liệu theo thứ tự trong phiếu: người điều phối bấm giờ từ lúc tải tệp lên tới lúc tệp xuất về máy; lưu bản xuất
   vào `xuat/<P..>/<tai_lieu>__<dieu_kien>.docx`; ghi giây và đường dẫn vào phiếu.
5. Sau cùng, hỏi 2 câu (ghi tay, không bắt buộc): khung lớp 2 có giúp không; có lúc nào bấm "Che tất cả" cho nhanh không.

Người điều phối không gợi ý, không trả lời câu hỏi về nội dung tài liệu.

## 5. Chấm

```powershell
# tạo phiếu phân công trước buổi thử
python eval/cham_nguoi_duyet.py phan-cong --nguoi 8 --tai-lieu 03_email_bao_gia 07_bien_ban_hop 09_tin_nhan_ho_tro 12_bao_cao_su_co --out <thu-muc>/phieu.csv
# sau buổi thử, khi phiếu đã có giay, tep_xuat
python eval/cham_nguoi_duyet.py cham --phieu <thu-muc>/phieu.csv
```

Script căn chữ của bản xuất với bản gốc theo từng từ (mã giữ chỗ là một từ). Phần bị thay là vùng đã che. Sau đó chấm
giống `eval/metrics.protection`: mỗi đáp án được tính là che kín, lộ một phần hay lộ hoàn toàn, và đếm ký tự che thừa.

| Chỉ số | Vai trò |
|---|---|
| Tỉ lệ lộ hoàn toàn (theo đáp án, không xét loại) | Chính |
| Tỉ lệ che kín, tỉ lệ lộ một phần | Phụ |
| Che thừa (ký tự ngoài đáp án bị che / ký tự ngoài đáp án) | Phụ |
| Thời gian duyệt mỗi tài liệu | Phụ |

So sánh: lấy hiệu `lop2_bat − lop2_tat` trong từng người, rồi tính trung bình các hiệu. KTC 95% bằng bootstrap theo người.
Giá trị p tính bằng hoán vị dấu chính xác. Báo cáo các số này kèm số người, không gộp với số đo tự động. Kết quả chỉ
là thăm dò. Không chỉnh ngưỡng hay giao diện giữa chừng. Nếu buộc phải sửa lỗi thì dừng thử nghiệm và bắt đầu lại từ đầu.

## 6. Giới hạn đã biết

- Tài liệu VL03 là tài liệu giả và ngắn. Người tham gia biết mình đang bị quan sát, nên có thể duyệt kỹ hơn bình thường.
- Đáp án lấy từ nhãn VL03. Nhãn này do dự án tự gán, chưa có người thứ hai gán độc lập.
- Cỡ mẫu nhỏ, nên chỉ phát hiện được khác biệt lớn.
- Bản xuất chỉ được chấm trên phần chữ của tài liệu. Các phần ẩn trong gói Word đã có bước kiểm tra sau khi che của engine lo.

## 7. Đạo đức và dữ liệu

- Chỉ dùng tài liệu giả, không có dữ liệu cá nhân thật.
- Người tham gia được báo mục đích thử nghiệm và thời lượng, được dừng bất kỳ lúc nào, và không bị chấm điểm cá nhân.
- Không quay màn hình, không ghi âm. Phiếu chỉ có mã ẩn danh. Bảng nối mã với tên (nếu cần để cảm ơn) giữ riêng và xóa
  sau khi tổng hợp.
- Kết quả (`ket_qua.json`) chỉ có số đếm và thời gian, được phép commit. Thư mục `xuat/` không commit.
