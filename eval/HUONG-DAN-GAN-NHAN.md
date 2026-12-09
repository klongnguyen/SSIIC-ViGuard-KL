# Hướng dẫn gán nhãn bộ dữ liệu đánh giá

Nhãn được gán **trước khi** chạy hệ thống trên tài liệu. Người gán không xem kết quả của hệ thống. Sau khi đã chạy đo, chỉ được sửa nhãn khi nhãn sai so với hướng dẫn này. Mọi lần sửa phải ghi vào `eval/nhat-ky-nhan.md`, kèm lý do.

## Nguyên tắc chung

- Gán nhãn **mọi thông tin mà một người cẩn thận sẽ che** trước khi gửi tài liệu ra ngoài, nếu thông tin đó thuộc các loại dưới đây.
- Lấy **đúng phần giá trị**, không lấy nhãn đứng trước ("SĐT:", "Địa chỉ:"), danh xưng ("ông", "Mr") hay dấu câu ở cuối.
- Cùng một giá trị xuất hiện nhiều lần thì gán ở mọi lần xuất hiện.

## Các loại

| Mã | Gán | Không gán |
|---|---|---|
| `HO_TEN` | Họ tên người, kể cả tên gọi ngắn chỉ một người cụ thể ("anh Hùng" → `Hùng`), tên viết không dấu, tên IN HOA | Danh xưng; chức danh ("Giám đốc"); vai trò ("Bên A", "Party B", "người lao động") |
| `TO_CHUC` | Tên riêng của doanh nghiệp, tổ chức, trường học, bệnh viện có liên quan tới các bên (đối tác, khách hàng, nơi làm việc, nơi học), kể cả tên tiếng Anh và tên viết tắt | Cơ quan nhà nước (Bộ, Tòa án, UBND, Sở, Cục thuế…); ngân hàng khi chỉ nêu làm nơi mở tài khoản; từ chung ("Công ty", "khách hàng") |
| `DIA_CHI` | Địa chỉ cụ thể tới mức đường, thôn, ấp hoặc chi tiết hơn. Lấy trọn từ số nhà tới đơn vị hành chính cuối cùng liền mạch (gồm cả "Việt Nam" nếu viết liền ngay sau) | Địa danh chung đứng một mình ("ký tại Hà Nội", "chi nhánh Đồng Nai") |
| `EMAIL` | Mọi địa chỉ email | |
| `SDT` | Số di động | Số tổng đài, số bàn của tổ chức (thông tin liên hệ công khai) |
| `CCCD`, `CMND` | Số căn cước 12 số, số chứng minh 9 số | |
| `MST` | Mã số thuế 10 số, hoặc 13 số kèm mã chi nhánh | |
| `STK` | Số tài khoản ngân hàng | |
| `SO_THE` | Số thẻ thanh toán | |
| `HO_CHIEU` | Số hộ chiếu (phổ thông, công vụ, ngoại giao; cả hộ chiếu nước ngoài) | Ký hiệu loại hộ chiếu, nơi cấp, ngày cấp |
| `BHXH` | Mã số BHXH, số sổ BHXH (thường 10 số). Mã BHXH ghi bằng số định danh 12 số thì gán `CCCD` | Số tiền, tỉ lệ đóng BHXH |
| `BHYT` | Trọn số thẻ BHYT (15 ký tự, ví dụ DN4791234567890) | Mã nơi khám chữa bệnh ban đầu |
| `MA_DU_AN` | Tên mã và mã số của dự án mật thuộc chính sách phòng ban (nhãn tùy biến; đánh giá kèm chính sách trong `eval/chinh_sach.json`) | |

**Ngoài phạm vi Vòng Loại** (không gán, ghi nhận là hạn chế): ngày sinh, số tiền, biển số xe, số hợp đồng, mã đơn hàng, chức danh, tên sản phẩm công khai.
