# Tiến độ và phân công ViGuard (cập nhật 08/12/2026)

Đây là tài liệu tiến độ **hiện hành**. Bảng việc chi tiết ở [ke-hoach-trien-khai.md](ke-hoach-trien-khai.md). Lịch sử thay đổi ở [nhat-ky-thay-doi.md](nhat-ky-thay-doi.md). Tài liệu [phuong-an-can-chot-dot-2.md](phuong-an-can-chot-dot-2.md) chỉ còn là ảnh chụp ngày 06/12.

## 1. Tổng quan

| Giai đoạn | Xong | Tỉ lệ |
|---|---|---|
| Vòng Loại (VL01–VL21): nộp hồ sơ 11/12, thi 12/12 | 16/21 | khoảng 76% |
| Chung kết (CK01–CK23): 01–08/01/2027 | 0/23 | chưa bắt đầu |
| Cả dự án | 16/44 | khoảng 36% |

**Nhánh:**
- `main` (`9248b4b`) và `dev` (`3e4302c`) đã có toàn bộ việc tới VL19, trưởng nhóm duyệt và gộp qua PR #9, #10, #11.
- Đang chờ gộp: `feat/huong-dan-do-luong`.

**Kiểm thử:** engine 141, eval 6, backend 90, web 6 đều qua. Kịch bản demo trên Edge qua.

**Số liệu đánh giá chính thức** (lần đo 1, [ket-qua-danh-gia.md](ket-qua-danh-gia.md)):
- ViGuard: F2 0,889 (KTC 95% 0,83–0,93), che kín 90,2%.
- Regex thuần: F2 0,459. GLiNER thuần: F2 0,387.
- Chạy hoàn toàn không mạng.

## 2. Vòng Loại

**Đã xong (16 việc).**
- Thiết kế: VL02 (ERD, API, hợp đồng dữ liệu).
- Lõi: VL05 (CSDL), VL07 (regex có kiểm tra hợp lệ), VL09 (GLiNER), VL10 (chạy song song an toàn).
- Tính năng: VL12 (quét → che → xuất), VL13 (chính sách phòng), VL14 (che .docx), VL15 (đăng nhập, nhật ký kiểm toán).
- Giao diện: VL06, VL11, VL16, VL17.
- Triển khai: VL18 (Docker, không mạng).
- Đánh giá: VL03 (12 tài liệu, 204 thực thể), VL19 (đo lần 1).

**Còn lại:**

| Việc | Trạng thái | Hạn | Người làm |
|---|---|---|---|
| **VL08** Đăng ký dự thi | Chưa xác nhận đã nộp | **08/12, 23:59** | Trưởng nhóm |
| VL04 Chốt đề tài với GVHD; hỏi quy định dùng AI (C2) | Chưa làm | 09/12 | Trưởng nhóm |
| VL01 So sánh mô hình | Gần xong: đã so 2 mô hình GLiNER trên bộ VL03; NlpHUST, underthesea chưa đo | 10/12 | Claude |
| VL20 Báo cáo ngắn, slide, video dự phòng | Chưa làm | 11/12 | Claude soạn nháp, trưởng nhóm duyệt, TV3 quay video |
| VL21 Tổng duyệt tắt Wi-Fi | Chưa làm; kịch bản tự động đã có | 11/12 | Cả nhóm |

**Quyết định còn mở:** C3 công khai repo (trước 11/12), C5/Q13 thay mô hình NlpHUST (trước 13/12), C7 ngày Beta (trước 13/12).

## 3. Phân công 09–11/12

Đây là đề xuất ngày 08/12, trưởng nhóm chốt. Từ 07/12 trưởng nhóm cùng Claude làm toàn bộ Vòng Loại. Các thành viên làm những việc **cần người độc lập**, vì người làm ra hệ thống mà tự chấm thì số liệu kém tin cậy.

| Người | Việc | Hạn |
|---|---|---|
| **Trưởng nhóm** | Đăng ký dự thi (VL08); làm việc với GVHD (VL04, C2); chốt C3; duyệt và gộp nhánh; thuyết trình | 08–11/12 |
| **Claude** (cùng trưởng nhóm) | Vòng cải tiến nhận diện, đo trên tập giữ riêng; biểu đồ cho slide; quét lỗ hổng thư viện (Q11); nháp báo cáo ngắn và slide (VL20); sửa phần "khôi phục" trong báo cáo .docx, trang kiến trúc, trang mô phỏng cho khớp Q14 | 09–11/12 |
| **TV1** | Gán nhãn chéo 12 tài liệu VL03 theo [hướng dẫn gán nhãn](../eval/HUONG-DAN-GAN-NHAN.md) | 10/12 |
| **TV2** | Duyệt code VL13, VL14, VL15; cài và chạy thử hệ thống trên máy mình theo `deploy/README.md`; báo lỗi | 10/12 |
| **TV3** | Soạn tập giữ riêng khoảng 8 tài liệu, không xem bộ cũ ([hướng dẫn đo lường](huong-dan-do-luong.md), mục 7a); quay video demo dự phòng | 10/12 (tập), 11/12 (video) |
| **Cả nhóm** | Tổng duyệt khi tắt Wi-Fi (VL21) | 11/12 |

## 4. Chung kết (giữ phân công theo kế hoạch)

| Người | Việc |
|---|---|
| TV1 | CK02 (.xlsx), CK06 (PDF), CK07 (NER tiếng Việt), CK12 (dữ liệu giả hợp lý), CK15 và CK19 (ONNX, hiệu năng), CK16 (đối chứng Presidio) |
| TV2 | CK01 (phân quyền), CK05 (mã hóa ánh xạ), CK09 (nhật ký chuỗi băm), CK11 (cổng LLM), CK13 (chính sách nâng cao), CK17 (HTTPS, LLM cục bộ) |
| TV3 | CK03, CK04 (thêm dữ liệu), CK08 (tiện ích Chrome), CK14 (dashboard), CK18 (màn hình so sánh), CK20 (thực nghiệm tác vụ AI) |
| Cả nhóm | CK10 (gán nhãn chéo 40 tài liệu), CK21 (kiểm thử hồi quy), CK22 (báo cáo, slide), CK23 (tập demo) |
