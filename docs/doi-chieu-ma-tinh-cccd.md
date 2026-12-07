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

| Mã | Tỉnh, thành phố | Kết quả |
|---|---|---|
| 001 | Hà Nội | |
| 002 | Hà Giang | |
| 004 | Cao Bằng | |
| 006 | Bắc Kạn | |
| 008 | Tuyên Quang | |
| 010 | Lào Cai | |
| 011 | Điện Biên | |
| 012 | Lai Châu | |
| 014 | Sơn La | |
| 015 | Yên Bái | |
| 017 | Hòa Bình | |
| 019 | Thái Nguyên | |
| 020 | Lạng Sơn | |
| 022 | Quảng Ninh | |
| 024 | Bắc Giang | |
| 025 | Phú Thọ | |
| 026 | Vĩnh Phúc | |
| 027 | Bắc Ninh | |
| 030 | Hải Dương | |
| 031 | Hải Phòng | |
| 033 | Hưng Yên | |
| 034 | Thái Bình | |
| 035 | Hà Nam | |
| 036 | Nam Định | |
| 037 | Ninh Bình | |
| 038 | Thanh Hóa | |
| 040 | Nghệ An | |
| 042 | Hà Tĩnh | |
| 044 | Quảng Bình | |
| 045 | Quảng Trị | |
| 046 | Thừa Thiên Huế | |
| 048 | Đà Nẵng | |
| 049 | Quảng Nam | |
| 051 | Quảng Ngãi | |
| 052 | Bình Định | |
| 054 | Phú Yên | |
| 056 | Khánh Hòa | |
| 058 | Ninh Thuận | |
| 060 | Bình Thuận | |
| 062 | Kon Tum | |
| 064 | Gia Lai | |
| 066 | Đắk Lắk | |
| 067 | Đắk Nông | |
| 068 | Lâm Đồng | |
| 070 | Bình Phước | |
| 072 | Tây Ninh | |
| 074 | Bình Dương | |
| 075 | Đồng Nai | |
| 077 | Bà Rịa - Vũng Tàu | |
| 079 | TP. Hồ Chí Minh | |
| 080 | Long An | |
| 082 | Tiền Giang | |
| 083 | Bến Tre | |
| 084 | Trà Vinh | |
| 086 | Vĩnh Long | |
| 087 | Đồng Tháp | |
| 089 | An Giang | |
| 091 | Kiên Giang | |
| 092 | Cần Thơ | |
| 093 | Hậu Giang | |
| 094 | Sóc Trăng | |
| 095 | Bạc Liêu | |
| 096 | Cà Mau | |

Mã thiếu (có trong phụ lục hoặc văn bản mới nhưng không có trong bảng):

-

Văn bản đã đối chiếu (số hiệu, ngày, đường dẫn):

-
