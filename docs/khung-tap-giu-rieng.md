# Khung 20 tài liệu cho tập giữ riêng (holdout)

> Soạn 08/12/2026. Trạng thái (09/12): **đã sinh 20 tài liệu nháp** trong `eval/giu_rieng/` (444 thực thể), **chờ trưởng nhóm duyệt nhãn**. Sau Q16 (09/12): 448 thực thể, thêm HO_CHIEU 1, BHXH 3; xem mục "Sự cố" trong `eval/giu_rieng/README.md` (đã chạy thử module mới trên tập này). Bản gốc: mới có Nghị định 30/2020 (nhóm C đã đối chiếu); các văn bản còn lại cần tải bằng trình duyệt, xem `ViGuard-tai-nguyen/mau-goc/NGUON.md`.
> Mục đích: tập đánh giá độc lập cho mục H6 trong `docs/kiem-dinh-thong-ke.md`. Đo **một lần** trên mã nguồn
> đã chốt commit; không sửa engine theo kết quả trên tập này.

## 1. "Thật" ở đây nghĩa là gì

| | Nguồn | Vì sao |
|---|---|---|
| **Bố cục, mục, cách ghi** | **Biểu mẫu chính thức** do cơ quan nhà nước ban hành kèm văn bản quy phạm pháp luật (có số hiệu, ngày ban hành) | Tài liệu đúng như người dùng thật gặp; nguồn tra được; văn bản quy phạm pháp luật **không thuộc đối tượng bảo hộ quyền tác giả** (Luật SHTT, Điều 15), không vướng Điều 10 thể lệ |
| **Giá trị điền vào** | **Giả**, sinh bằng script có hạt giống cố định, hợp lệ về cấu trúc (CCCD đúng mã tỉnh, MST đúng chữ số kiểm tra, số thẻ đúng Luhn) | Không dùng dữ liệu người thật (Luật 91/2025/QH15, Nghị định 356/2025/NĐ-CP; quy tắc repo); tái lập được |

Không dùng tài liệu thật của doanh nghiệp, kể cả đã xóa bớt (ví dụ tệp báo giá gas đã thử: có tên, SĐT, email thật).
Tên doanh nghiệp giả phải kiểm tra không trùng doanh nghiệp đang hoạt động (tra cứu trên Cổng thông tin quốc gia
về đăng ký doanh nghiệp) trước khi đưa vào.

**Phiên bản biểu mẫu:** mỗi tài liệu ghi một ngày lập. Ngày đó phải nằm trong thời gian bản mẫu được dùng còn
hiệu lực, ví dụ tài liệu dùng mẫu chứng từ theo Thông tư 99/2025 phải lập sau 01/01/2026. Nhờ vậy, tài liệu lập
trước 2025 có thể có số CMND một cách hợp lý.

## 2. Danh sách 20 khung

Cột **Xác minh**: "Tra 08/12" là đã tra qua trang thứ cấp (Thư viện Pháp luật, LuatVietnam...) ngày 08/12/2026,
**chưa đối chiếu văn bản gốc**; trưởng nhóm cần đối chiếu (mục 4). Loại thực thể: HT họ tên, TC tổ chức, ĐC địa
chỉ, SĐT, EM email, STK, CC CCCD, CM CMND, MST, TH số thẻ, DA mã dự án.

### Nhóm A. Giấy tờ hành chính cá nhân

| # | Tài liệu | Mẫu, văn bản ban hành | Tình trạng hiệu lực | Thực thể chính | Xác minh |
|---|---|---|---|---|---|
| A1 | Tờ khai thay đổi thông tin cư trú (đăng ký thường trú cho cả hộ) | **CT01**, Thông tư 66/2023/TT-BCA | Đã có mẫu thay: Thông tư 53/2025/TT-BCA (từ 01/7/2025); một nguồn nêu Thông tư 116/2026/TT-BCA (từ 01/7/2026) | HT ×4, CC ×4, ĐC ×3, SĐT, EM | Tra 08/12 |
| A2 | Tờ khai đề nghị cấp hộ chiếu phổ thông | **TK01**, Thông tư 73/2021/TT-BCA, sửa đổi bởi Thông tư 68/2022/TT-BCA | Mẫu mới theo Thông tư 69/2026/TT-BCA (từ 01/7/2026); dùng bản cũ, ngày lập 2024 | HT ×4 (cha, mẹ, vợ/chồng), CC, CM ×2, ĐC ×2, TC, SĐT, EM | Tra 08/12 |
| A3 | Tờ khai đăng ký thuế cá nhân | **05-ĐK-TCT**, Phụ lục II Thông tư 86/2024/TT-BTC | Có nguồn nêu mẫu 05-ĐKT theo Thông tư 90/2026/TT-BTC (từ 01/7/2026); dùng bản 86/2024, ngày lập 2025 | HT, CC, ĐC ×2, TC, SĐT, EM | Tra 08/12 |
| A4 | Tờ khai quyết toán thuế TNCN | **02/QTT-TNCN**, Phụ lục II Thông tư 80/2021/TT-BTC, sửa đổi bởi Thông tư 40/2025/TT-BTC và Thông tư 94/2025/TT-BTC | Còn dùng | HT, MST ×3 (tổ chức trả thu nhập, đại lý thuế), CC, ĐC, TC ×2, SĐT, EM, STK (nếu có mục hoàn thuế) | Tra 08/12 |
| A5 | Tờ khai tham gia, điều chỉnh thông tin BHXH, BHYT | **TK1-TS**, Quyết định 595/QĐ-BHXH (2017), sửa đổi bởi Quyết định 505/QĐ-BHXH (2020), Quyết định 490/QĐ-BHXH (2023) | Còn dùng (hướng dẫn BHXH Lâm Đồng 07/2025) | HT ×4 (thành viên hộ), CC ×4, CM, ĐC ×2, TC, SĐT | Tra 08/12; các nguồn chưa thống nhất số quyết định gốc |
| A6 | Sơ yếu lý lịch cán bộ, công chức | **2C-BNV/2008**, Quyết định 02/2008/QĐ-BNV | Còn dùng song song với 2C/TCTW-98 | HT ×6 (cha, mẹ, vợ, con), CM ×2, CC, ĐC ×4, TC ×3, SĐT | Tra 08/12 |
| A7 | Đơn khởi kiện (tranh chấp giao dịch thẻ, hoàn tiền) | **Mẫu 23-DS**, Nghị quyết 01/2017/NQ-HĐTP, sửa đổi bởi Nghị quyết 04/2018/NQ-HĐTP | Còn dùng; nội dung đơn theo Điều 189 BLTTDS 2015 | HT ×3, CC ×2, ĐC ×3, SĐT ×2, EM ×2, TC ×2, **TH ×3**, STK ×2 | Tra 08/12 |

### Nhóm B. Hồ sơ doanh nghiệp

| # | Tài liệu | Mẫu, văn bản ban hành | Tình trạng hiệu lực | Thực thể chính | Xác minh |
|---|---|---|---|---|---|
| B1 | Giấy đề nghị đăng ký doanh nghiệp, công ty TNHH hai thành viên trở lên | **Mẫu số 3, Phụ lục I**, Thông tư 68/2025/TT-BTC | Đã thay bằng mẫu cùng tên theo Thông tư 121/2026/TT-BTC; dùng bản 68/2025, ngày lập 2025 | TC, ĐC ×3, SĐT ×2, EM ×2, HT ×2, CC ×2, MST | Tra 08/12 |
| B2 | Danh sách thành viên công ty TNHH hai thành viên trở lên | **Mẫu số 6, Phụ lục I**, Thông tư 68/2025/TT-BTC | Như B1 | **Bảng 8–10 thành viên**: HT, CC/CM, ĐC; thành viên là tổ chức: TC, MST | Tra 08/12 |
| B3 | Hợp đồng lao động | Không có mẫu bắt buộc; nội dung theo **Điều 21 Bộ luật Lao động 2019** (45/2019/QH14) và Thông tư 10/2020/TT-BLĐTBXH | Còn hiệu lực | HT ×2, TC, MST, ĐC ×2, SĐT ×2, EM ×2, CC, CM, STK | Cần đối chiếu |
| B4 | Hợp đồng dịch vụ có điều khoản bảo mật dự án | Không có mẫu bắt buộc; nội dung theo **Điều 513–521 Bộ luật Dân sự 2015** (91/2015/QH13) | Còn hiệu lực | TC ×2, MST ×2, ĐC ×2, HT ×3, SĐT ×2, EM ×2, STK ×2, CM ×2, **DA ×3** | Cần đối chiếu |
| B5 | Hóa đơn giá trị gia tăng | Nghị định 123/2020/NĐ-CP, sửa đổi bởi Nghị định 70/2025/NĐ-CP; mẫu tham khảo kèm **Thông tư 32/2025/TT-BTC** (thay Thông tư 78/2021) | Có nguồn nêu Thông tư 91/2026/TT-BTC thay từ 01/7/2026; dùng bản 32/2025, ngày lập 2025 | TC ×2, MST ×2, ĐC ×2, STK ×2, HT, SĐT, EM | Tra 08/12 |

### Nhóm C. Văn bản hành chính nội bộ (thể thức theo Nghị định 30/2020/NĐ-CP, Phụ lục III)

Nghị định 30/2020 áp dụng bắt buộc cho cơ quan nhà nước và doanh nghiệp nhà nước; doanh nghiệp khác thường dùng
theo. Đây là nhóm chứa **mã dự án** (nhãn tùy biến theo chính sách trong `eval/chinh_sach.json`).

| # | Tài liệu | Mẫu | Thực thể chính | Xác minh |
|---|---|---|---|---|
| C1 | Công văn gửi đối tác về tiến độ dự án mật | **Mẫu 1.5** (Công văn) | TC ×2, HT ×2, SĐT ×2, EM ×2, ĐC, **DA ×4** | Đã đối chiếu 09/12 |
| C2 | Giấy giới thiệu nhân viên đi làm việc với đối tác | **Mẫu 1.8** (Giấy giới thiệu) | HT ×2, CC ×2, CM, TC ×2, **DA ×2** | Đã đối chiếu 09/12 |
| C3 | Biên bản bàn giao thẻ thanh toán công ty cho nhân viên dự án | **Mẫu 1.9** (Biên bản) | **Bảng 5 người**: HT, SĐT, **TH**; DA ×2 | Đã đối chiếu 09/12 |
| C4 | Tờ trình đề nghị cấp thẻ tín dụng doanh nghiệp | **Mẫu 1.4** (Văn bản có tên loại) | **Bảng 6 người**: HT, SĐT, EM, **TH**, STK; DA ×3 | Đã đối chiếu 09/12 |
| C5 | Thông báo nội bộ về thay đổi nhân sự dự án | **Mẫu 1.4** (Văn bản có tên loại) | HT ×4, EM ×4, SĐT ×2, **DA ×3** | Đã đối chiếu 09/12 |

### Nhóm D. Chứng từ kế toán (Thông tư 99/2025/TT-BTC, thay Thông tư 200/2014/TT-BTC từ 01/01/2026)

Theo Thông tư 99/2025, doanh nghiệp được tự thiết kế chứng từ; các mẫu trong phụ lục là mẫu tham khảo. Ngày lập
phải từ 01/01/2026.

| # | Tài liệu | Mẫu | Thực thể chính | Xác minh |
|---|---|---|---|---|
| D1 | Phiếu chi (chi tạm ứng công tác dự án) | **02-TT**, Phụ lục I | HT ×2, ĐC, STK, TH ×2, DA | Tra 08/12 |
| D2 | Giấy đề nghị thanh toán | **05-TT** (nguồn ghi Phụ lục 2; đối chiếu lại) | HT ×2, TC, STK ×2, TH ×3, DA ×2 | Tra 08/12, số phụ lục chưa thống nhất |
| D3 | Bảng thanh toán tiền lương | **01-LĐTL** (Thông tư 200 cũ là 02-LĐTL; đối chiếu lại) | **Bảng 12 người**: HT, STK, CC | Tra 08/12, số mẫu chưa thống nhất |

Tổng: 7 + 5 + 5 + 3 = **20 tài liệu**.

**Số thực thể thực tế** (bản nháp 09/12): Họ tên 124, Tổ chức 42, Địa chỉ 40, SĐT 38, CCCD 36, Email 32, STK 31, Mã dự án 30, MST 28, Số thẻ 28, CMND 15; tổng 444. CMND thấp hơn mục tiêu vì chỉ tài liệu lập trước 2025 mới có CMND. Bảng ở C3, C4 có 8 dòng thay vì 5, 6 để đủ số thẻ.

## 3. Hạn ngạch thực thể

Mục tiêu là mỗi loại có **khoảng 30 thực thể trên tập giữ riêng**, để KTC Wilson khi Recall bằng 1 có cận dưới
khoảng 0,89. Khi sinh dữ liệu, script điều chỉnh số dòng của các bảng (B2, C3, C4, D3) cho đạt hạn ngạch.

| Loại | Mục tiêu | Nguồn chính |
|---|---|---|
| Họ tên | 70–80 | mọi tài liệu; bảng B2, C3, C4, D3 |
| Tổ chức | 30–35 | B, C, A4, A7 |
| Địa chỉ | 35–40 | A, B1, B2 |
| SĐT | 30 | A, B, C3, C4 |
| Email | 30 | A, B, C1, C4, C5 |
| STK | 30 | D3, C4, A7, B3–B5 |
| CCCD | 30 | A1, A5, B2, D3 |
| CMND | 20 | A2, A6, B2, B3, B4, C2 (chỉ trong tài liệu lập trước 2025; CMND hết giá trị từ 01/01/2025) |
| MST | 30 | B1, B2, B4, B5, A4 (từ 01/7/2025 cá nhân dùng số định danh thay MST, nên MST chủ yếu là của doanh nghiệp) |
| Số thẻ | 30 | C3, C4, D1, D2, A7 |
| Mã dự án | 30 | B4, C1–C5, D1, D2 |
| **Tổng** | **khoảng 380** | khoảng 19 thực thể/tài liệu |

**Lưu ý thống kê:** các bảng nhiều dòng làm tăng số thực thể, nhưng thực thể trong cùng tài liệu không độc lập.
Bootstrap lấy mẫu lại theo tài liệu đã tính đến điều này, nên KTC theo tài liệu vẫn là con số chính; KTC Wilson
theo thực thể chỉ để tham khảo.

**Độ đa dạng cần có:** có tên IN HOA, có tên gọi ngắn nhắc lại ("anh Tuấn"), có địa chỉ theo đơn vị hành chính
sau sáp nhập (từ 01/7/2025, không còn cấp huyện) lẫn địa chỉ cũ, có SĐT nhiều cách viết (0912 345 678,
+84 912…), có bảng biểu, có tài liệu xuất ra .docx với hộp văn bản ở tiêu đề.

## 4. Quy trình

| Bước | Việc | Ai |
|---|---|---|
| 1 | Duyệt danh sách 20 khung (bỏ, thay, thêm) | Trưởng nhóm |
| 2 | Tải **bản gốc** từng văn bản trên Cơ sở dữ liệu quốc gia về văn bản pháp luật (vbpl.vn) hoặc Công báo (congbao.chinhphu.vn); ghi URL, ngày tải, SHA-256 của tệp vào `ViGuard-tai-nguyen/mau-goc/NGUON.md`; sửa cột "Xác minh" thành "Đã đối chiếu" | Trưởng nhóm (Claude hỗ trợ) |
| 3 | Viết `eval/giu_rieng/xay_du_lieu.py`: sinh giá trị giả theo hạn ngạch, điền vào khung, đánh dấu đáp án như `eval/nguon` | Claude |
| 4 | Gán nhãn, duyệt nhãn theo `eval/HUONG-DAN-GAN-NHAN.md`, **không chạy ViGuard trước khi duyệt xong** | Trưởng nhóm duyệt |
| 5 | Chốt commit engine, đo một lần, ghi kết quả vào `docs/kiem-dinh-thong-ke.md` (B9) | Claude |

## 5. Nguồn đã tra (08/12/2026, trang thứ cấp)

- CT01, Thông tư 66/2023, 53/2025, 116/2026: [hcc.nghean.gov.vn](https://hcc.nghean.gov.vn/tin-tong-hop/mau-to-khai-thay-doi-thong-tin-cu-tru-xac-nhan-thong-tin-ve-cu-tru-854.html), [thuvienphapluat.vn](https://thuvienphapluat.vn/phap-luat-nha-dat/huong-dan-dien-to-khai-thay-doi-thong-tin-cu-tru-moi-nhat-tu-0172025-6119.html), [hoanghamobile.com](https://hoanghamobile.com/tin-tuc/to-khai-thay-doi-thong-tin-cu-tru/)
- TK01: [caselaw.vn, Thông tư 73/2021](https://caselaw.vn/van-ban-phap-luat/361281-thong-tu-so-73-2021-tt-bca-ngay-29-06-2021-cua-bo-truong-bo-cong-an-quy-dinh-ve-mau-ho-chieu-giay-thong-hanh-va-cac-bieu-mau-lien-quan), [thuvienphapluat.vn, TK01 2026](https://thuvienphapluat.vn/hoi-dap-phap-luat/mau-to-khai-lam-ho-chieu-tk01-moi-nhat-2026-nhu-the-nao-138093770.html)
- 05-ĐK-TCT: [thuvienphapluat.vn](https://thuvienphapluat.vn/ma-so-thue/phap-luat-thue/tai-11-mau-to-khai-dang-ky-thue-theo-thong-tu-86-dang-ap-dung-2025-139366-200506.html)
- 02/QTT-TNCN: [thuvienphapluat.vn](https://thuvienphapluat.vn/phap-luat-nha-dat/to-khai-quyet-toan-thue-thu-nhap-ca-nhan-moi-nhat-2026-mau-so-02qtttncn-file-pdf-file-word-moi-nhat-14429.html), [Thông tư 94/2025 (vnuf.edu.vn)](https://vnuf.edu.vn/wp-content/uploads/2025/11/Thong-tu_94-2025-TT-BTC.pdf)
- TK1-TS: [luatvietnam.vn](https://luatvietnam.vn/bieu-mau/mau-to-khai-tk1-ts-571-20049-article.html), [BHXH Lâm Đồng](https://lamdong.baohiemxahoi.gov.vn/content/tintuc/Lists/News/Attachments/16559/Hộ%20kinh%20doanh%2003072025.pdf)
- 2C-BNV/2008: [luatvietnam.vn, Quyết định 02/2008](https://luatvietnam.vn/hanh-chinh/quyet-dinh-02-2008-qd-bnv-bo-noi-vu-38879-d1.html)
- 23-DS: [thuvienphapluat.vn](https://thuvienphapluat.vn/bieumau/16655/MAU-DON-KHOI-KIEN-VU-AN-DAN-SU)
- Thông tư 68/2025, 121/2026: [luatvietnam.vn](https://luatvietnam.vn/bieu-mau/tong-hop-bieu-mau-dang-ky-doanh-nghiep-thong-tu-68-2025-tt-btc-571-103042-article.html), [ketoananpha.vn](https://ketoananpha.vn/thong-tu-121-2026-tt-btc)
- Nghị định 30/2020, Phụ lục III: [hoatieu.vn](https://hoatieu.vn/phap-luat/mau-trinh-bay-van-ban-hanh-chinh-195437), [Đại học Cần Thơ (bản PDF)](https://m.ctu.edu.vn/images/upload/vbdh/vbctu/Nghi_dinh_30_cua_Thu_tuong_Chinh_phu.pdf)
- Thông tư 99/2025: [KPMG (PDF)](https://assets.kpmg.com/content/dam/kpmg/vn/pdf/2025/11/circular-99-vi.pdf), [thuvienphapluat.vn, chứng từ tiền tệ](https://thuvienphapluat.vn/ma-so-thue/phap-luat-thue/tron-bo-10-chung-tu-ke-toan-tien-te-moi-nhat-theo-thong-tu-992025ttbtc-213981.html), [thuvienphapluat.vn, 05-TT](https://thuvienphapluat.vn/hoi-dap-phap-luat/tai-mau-giay-de-nghi-thanh-toan-moi-nhat-theo-thong-tu-99-o-dau-138068435.html)
- Thông tư 32/2025 (hóa đơn): [luatvietnam.vn](https://luatvietnam.vn/bieu-mau/mau-hoa-don-gia-tri-gia-tang-theo-thong-tu-32-2025-tt-btc-571-102386-article.html), [Crowe](https://www.crowe.com/vn/vi-vn/news/key-points-of-circular-32-2025-tt-btc-guiding-the-implementation-of-decree-70-2025-nd-cp-on-invoices)
