# Gán nhãn tài liệu: hướng dẫn nhanh cho nhóm

> Bản nháp 10/12/2026. Mục [CHỜ CHỐT] do trưởng nhóm quyết định. Bản đầy đủ: [`ke-hoach-gan-nhan.md`](ke-hoach-gan-nhan.md). Quy tắc từng loại nhãn: [`eval/HUONG-DAN-GAN-NHAN.md`](../eval/HUONG-DAN-GAN-NHAN.md).

## Mục đích

Tạo đáp án chuẩn cho khoảng 30 tài liệu tự thu thập, để đo ViGuard bắt đúng hay sót bao nhiêu. Nhãn sai hoặc thiếu làm số đo sai, nên **gán đủ và gán cẩn thận quan trọng hơn gán nhanh**.

## 5 điều không được làm

1. **Không chạy ViGuard, GLiNER hay bất kỳ công cụ che nào** trên tài liệu đang gán. Phải gán trước khi biết hệ thống dự đoán gì.
2. **Không sửa chữ trong tài liệu**, kể cả lỗi chính tả. Chỉ thêm comment. Sửa chữ làm lệch vị trí nhãn.
3. **Không đưa tài liệu thật vào repo**, không dán nội dung vào công cụ AI hay trang web.
4. **Không bàn nhãn với người gán khác** trước khi cả hai gán xong phần chồng.
5. **Không đổi cách gán giữa chừng.** Gặp ca khó thì ghi vào sổ ca khó (xem dưới), đừng tự quyết mỗi lần một kiểu.

## Cách gán (comment Word)

1. Làm trên **bản sao** của tệp, đặt tên theo mã tài liệu (ví dụ `TL-007.docx`).
2. Bôi đen **đúng phần giá trị** cần che.
3. Thêm comment (Review → New Comment), nội dung comment **chỉ ghi mã nhãn**, ví dụ `HO_TEN`.
4. Gán ở **mọi lần xuất hiện** của cùng một giá trị, kể cả trong bảng, hộp chữ, header, footer, chú thích.
5. Tài liệu không có gì để che: không thêm comment, ghi "không có" ở bảng theo dõi.

Ví dụ: "SĐT: 0912 345 678" → chỉ bôi đen `0912 345 678`, comment `SDT`. "anh Hùng" → chỉ bôi đen `Hùng`, comment `HO_TEN`.

## Bảng mã nhãn

| Mã          | Gán                                                                                                 | Không gán                                                                             |
| ------------ | ---------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------- |
| `HO_TEN`   | Họ tên, tên gọi ngắn ("Hùng" trong "anh Hùng"), tên không dấu, tên IN HOA                 | Danh xưng, chức danh, "Bên A", "người lao động"                                  |
| `TO_CHUC`  | Tên riêng doanh nghiệp, tổ chức, trường, bệnh viện liên quan tới các bên                | Cơ quan nhà nước, ngân hàng chỉ là nơi mở tài khoản, từ chung ("Công ty") |
| `DIA_CHI`  | Địa chỉ tới mức đường, thôn, ấp, lấy trọn từ số nhà tới đơn vị hành chính cuối | Địa danh đứng một mình ("ký tại Hà Nội")                                      |
| `EMAIL`    | Mọi địa chỉ email                                                                                |                                                                                         |
| `SDT`      | Số di động                                                                                        | Tổng đài, số bàn của tổ chức                                                    |
| `CCCD`     | Căn cước 12 số                                                                                   |                                                                                         |
| `CMND`     | Chứng minh 9 số                                                                                    |                                                                                         |
| `MST`      | Mã số thuế 10 số, hoặc 13 số kèm chi nhánh                                                   |                                                                                         |
| `STK`      | Số tài khoản ngân hàng                                                                          |                                                                                         |
| `SO_THE`   | Số thẻ thanh toán                                                                                 |                                                                                         |
| `HO_CHIEU` | Số hộ chiếu                                                                                       | Loại, nơi cấp, ngày cấp                                                            |
| `BHXH`     | Mã hoặc số sổ BHXH (thường 10 số). Nếu là số định danh 12 số thì gán `CCCD`         | Số tiền, tỉ lệ đóng                                                               |
| `BHYT`     | Trọn số thẻ BHYT (15 ký tự)                                                                     | Mã nơi khám chữa bệnh ban đầu                                                    |
| `MA_DU_AN` | Tên mã, mã số dự án mật (chỉ khi trưởng nhóm có chính sách cho tập này)              |                                                                                         |

**Không gán:** ngày sinh, số tiền, biển số xe, số hợp đồng, mã đơn hàng, chức danh, tên sản phẩm công khai.

## Sổ ca khó

Gặp trường hợp không chắc: ghi vào bảng chung gồm mã tài liệu, đoạn văn, điều nghi vấn, quyết định. Trưởng nhóm chốt một lần, mọi người áp dụng cho tất cả tài liệu.

## Trước khi nộp một tài liệu, tự kiểm tra

- [ ] Mọi lần xuất hiện của mỗi giá trị đều có comment.
- [ ] Vùng bôi đen chỉ chứa giá trị, không dính "SĐT:", danh xưng hay dấu câu cuối.
- [ ] Đã rà tên từng người ở mọi dạng nhắc lại (đầy đủ, ngắn, IN HOA, không dấu).
- [ ] Đã rà bảng, hộp chữ, header, footer.
- [ ] Số CCCD, MST, STK... đủ chữ số, không sót hay thừa ký tự.

## Kiểm tra bằng script

Quy ước để script đọc được: comment chỉ ghi **một mã** ở bảng trên (không phân biệt hoa thường; không ghi chú thêm); mỗi comment nằm trong **một đoạn hoặc một ô bảng**, giá trị nằm ở hai ô thì tạo hai comment. Ghi chú cho người khác thì ghi vào sổ ca khó, không ghi vào comment.

```
python eval/comment_sang_nhan.py <thư mục chứa các tệp .docx đã gán> --ra <thư mục nhãn>
```

Comment **không phải mã nhãn chính thức** (nhãn dư, ghi chú tự do) được **bỏ qua**: script không coi là lỗi, chỉ liệt kê số lượng ở phần cảnh báo (thêm `--nghiem-ngat` nếu muốn coi là lỗi). Script báo lỗi (không ghi nhãn) khi: vùng bôi đen vắt qua nhiều đoạn, comment không bôi đen chữ nào, hai nhãn chồng nhau. Script cảnh báo khi giá trị đã gán còn xuất hiện ở chỗ khác mà chưa có nhãn, hoặc vùng bôi đen dính dấu câu ở đầu/cuối. Chạy lại sau mỗi lần sửa cho tới khi hết lỗi. Tài liệu không có thực thể nào phải được khai riêng, nếu không script bỏ qua tệp đó (xem đầu file `eval/comment_sang_nhan.py`).

## Gán nhãn trên PDF

PDF riêng (không có bản Word) gán bằng **vùng bôi vàng kèm comment**: bôi vàng đúng phần giá trị (không dính "SĐT:", danh xưng hay dấu câu), rồi thêm comment vào chính vùng bôi đó, chỉ ghi **một mã nhãn** như ở bảng trên. Mỗi giá trị một vùng bôi. Quy tắc: không bôi qua hai cột, không để vùng bôi trống comment (script báo lỗi), PDF phải có chữ chọn được (PDF ảnh/scan chưa hỗ trợ). Comment không phải mã nhãn bị bỏ qua. PDF cùng tên với Word đã gán nhãn thì không cần bôi lại, notebook dùng bản Word.

Nếu gán nhãn ngay trong khung xem PDF của Google Drive (chọn chữ rồi "Thêm nhận xét"): nhận xét nằm ở Drive, không nằm trong tệp. Notebook lấy bằng Drive API và tìm đoạn chữ đã chọn trong PDF, nên **chọn đúng phần giá trị** (đủ để tìm lại, không dính nhãn hay dấu câu), nội dung nhận xét chỉ là mã nhãn, và mỗi lần xuất hiện của giá trị có một nhận xét. Nếu hai giá trị khác loại có cùng chữ (ví dụ một từ vừa là tên riêng vừa nằm trong tên công ty), chọn đoạn dài hơn cho sát ngữ cảnh.
