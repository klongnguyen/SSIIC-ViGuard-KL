# Đối chiếu mã tỉnh trong số CCCD (quyết định Q2, việc C6)

**Người làm:** trưởng nhóm. **Thời gian:** khoảng 15 phút.

## Vì sao phải đối chiếu

ViGuard chỉ nhận một dãy 12 số là CCCD khi 3 chữ số đầu nằm trong danh sách mã tỉnh, tức mã nơi đăng ký khai sinh, ở `engine/viguard_engine/validators.py`.

Nếu danh sách **thiếu** một mã, số CCCD thật của người sinh ở tỉnh đó sẽ **không bị che** và lọt ra ngoài. Đây là lỗi nặng nhất có thể xảy ra.

Nếu danh sách **thừa** một mã, chỉ có thêm vài dãy số bị che nhầm. Lỗi này nhẹ hơn.

## Các bước

1. Mở văn bản gốc ở nguồn chính thức:

   - Cơ sở dữ liệu quốc gia về văn bản pháp luật: https://vbpl.vn
   - hoặc Công báo Chính phủ: https://congbao.chinhphu.vn

   Tìm "Thông tư 07/2016/TT-BCA", mở **Phụ lục I: Danh mục mã tỉnh, thành phố trực thuộc trung ương nơi công dân đăng ký khai sinh**.
2. Xem mục "Tình trạng hiệu lực" của văn bản. Nếu Thông tư 07/2016 đã bị thay thế, mở văn bản thay thế đang còn hiệu lực rồi đối chiếu với phụ lục mã tỉnh của văn bản đó. Có thể là Thông tư 59/2021/TT-BCA, hoặc văn bản hướng dẫn Luật Căn cước 2023.
3. Với từng dòng của bảng dưới đây, kiểm tra **mã** và **tên tỉnh** có khớp phụ lục không. Ghi ✓ hoặc ghi mã đúng vào cột "Kết quả".
4. Kiểm tra chiều ngược lại: phụ lục có mã nào **không có** trong bảng không. Nếu có, ghi vào mục "Mã thiếu".
5. Kiểm tra thêm: sau đợt sắp xếp tỉnh năm 2025, có văn bản nào quy định **mã mới** cho số CCCD cấp sau ngày 01/07/2025 không. Nếu có mã ngoài 63 mã dưới đây, ghi vào mục "Mã thiếu".
6. (Tùy chọn) Tự kiểm tra bằng thẻ của bạn hoặc của người thân: 3 số đầu của số CCCD phải là mã của tỉnh nơi đăng ký khai sinh. **Không gửi số CCCD cho ai, kể cả Claude**, chỉ cần ghi "khớp" hoặc "không khớp".
7. Báo kết quả cho Claude: "khớp hết", hoặc danh sách chênh lệch. Claude sẽ sửa mã, thêm test, bỏ dòng TODO trong `validators.py` và đánh dấu Q2 là xong.

## Bảng 63 mã đang dùng trong mã nguồn

Tên tỉnh trong bảng là tên trước đợt sắp xếp năm 2025, giống như trong phụ lục. Số CCCD đã cấp giữ nguyên mã cũ.

| Mã | Tỉnh, thành phố    | Kết quả |
| --- | --------------------- | --------- |
| 001 | Hà Nội              | oke       |
| 002 | Hà Giang             | oke       |
| 004 | Cao Bằng             | oke       |
| 006 | Bắc Kạn             | oke       |
| 008 | Tuyên Quang          | oke       |
| 010 | Lào Cai              | oke       |
| 011 | Điện Biên          | oke       |
| 012 | Lai Châu             | oke       |
| 014 | Sơn La               | oke       |
| 015 | Yên Bái             | oke       |
| 017 | Hòa Bình            | oke       |
| 019 | Thái Nguyên         | oke       |
| 020 | Lạng Sơn            | oke       |
| 022 | Quảng Ninh           | oke       |
| 024 | Bắc Giang            | oke       |
| 025 | Phú Thọ             | oke       |
| 026 | Vĩnh Phúc           | oke       |
| 027 | Bắc Ninh             | oke       |
| 030 | Hải Dương          | oke       |
| 031 | Hải Phòng           | oke       |
| 033 | Hưng Yên            | oke       |
| 034 | Thái Bình           | oke       |
| 035 | Hà Nam               | oke       |
| 036 | Nam Định            | oke       |
| 037 | Ninh Bình            | oke       |
| 038 | Thanh Hóa            | oke       |
| 040 | Nghệ An              | oke       |
| 042 | Hà Tĩnh             | oke       |
| 044 | Quảng Bình          | oke       |
| 045 | Quảng Trị           | oke       |
| 046 | Thừa Thiên Huế     | oke       |
| 048 | Đà Nẵng            | oke       |
| 049 | Quảng Nam            | oke       |
| 051 | Quảng Ngãi          | oke       |
| 052 | Bình Định          | oke       |
| 054 | Phú Yên             | oke       |
| 056 | Khánh Hòa           | oke       |
| 058 | Ninh Thuận           | oke       |
| 060 | Bình Thuận          | oke       |
| 062 | Kon Tum               | oke       |
| 064 | Gia Lai               | oke       |
| 066 | Đắk Lắk            | oke       |
| 067 | Đắk Nông           | oke       |
| 068 | Lâm Đồng           | oke       |
| 070 | Bình Phước         | oke       |
| 072 | Tây Ninh             | oke       |
| 074 | Bình Dương         | oke       |
| 075 | Đồng Nai            | oke       |
| 077 | Bà Rịa - Vũng Tàu | oke       |
| 079 | TP. Hồ Chí Minh     | oke       |
| 080 | Long An               | oke       |
| 082 | Tiền Giang           | oke       |
| 083 | Bến Tre              | oke       |
| 084 | Trà Vinh             | oke       |
| 086 | Vĩnh Long            | oke       |
| 087 | Đồng Tháp          | oke       |
| 089 | An Giang              | oke       |
| 091 | Kiên Giang           | oke       |
| 092 | Cần Thơ             | oke       |
| 093 | Hậu Giang            | oke       |
| 094 | Sóc Trăng           | oke       |
| 095 | Bạc Liêu            | oke       |
| 096 | Cà Mau               | oke       |

**Kết quả (07/12/2026):** trưởng nhóm xác nhận cả 63 mã khớp phụ lục.

Mã thiếu (có trong phụ lục hoặc văn bản mới nhưng không có trong bảng):

- Không có.

Văn bản đã đối chiếu (số hiệu, ngày, đường dẫn):
