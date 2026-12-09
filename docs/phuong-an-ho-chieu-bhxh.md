# Phương án: số hộ chiếu, mã số BHXH, số thẻ BHYT (Q16)

> Soạn 09/12/2026. **Đã chốt 09/12: phương án b** (trưởng nhóm). Đã làm: `engine/viguard_engine/labeled_ids.py`,
> test `engine/tests/test_labeled_ids.py`, hướng dẫn gán nhãn có 3 loại mới. Trạng thái dưới đây là lúc soạn. Nảy sinh khi soạn tập giữ riêng: tài liệu A2 (tờ khai hộ
> chiếu) có số hộ chiếu, A6 (sơ yếu lý lịch) có số sổ BHXH, nhưng chưa có quy cách gán nhãn.

## 1. Hiện trạng

- `eval/HUONG-DAN-GAN-NHAN.md` có 11 loại; **không có** hộ chiếu, BHXH, BHYT. Trong tập giữ riêng, hai số này đang
  để **không gán nhãn**.
- Engine **không** có luật cho các số này. Số BHXH 10 chữ số có thể tình cờ bị bắt nhầm thành MST hoặc STK.
- Bộ VL03 (`eval/nguon`) không chứa các số này, nên thêm loại mới **không làm đổi số liệu chính thức** của lần đo 1.
- Đây là dữ liệu cá nhân: Nghị định 13/2023/NĐ-CP (Điều 2) xếp số hộ chiếu, số bảo hiểm xã hội, số thẻ bảo hiểm y tế
  vào dữ liệu cá nhân cơ bản. Cần đối chiếu lại với Nghị định 356/2025/NĐ-CP đang có hiệu lực.

## 2. Định dạng (cần đối chiếu văn bản gốc trước khi viết luật)

| Loại | Định dạng thường gặp | Văn bản quy định |
|---|---|---|
| Số hộ chiếu phổ thông | 1 chữ cái + 7 chữ số, ví dụ `C1234567` | Thông tư 73/2021/TT-BCA và văn bản thay thế |
| Mã số BHXH (sổ BHXH) | 10 chữ số. Từ 01/7/2025, mã số BHXH của công dân Việt Nam là số định danh cá nhân 12 số | Quyết định 595/QĐ-BHXH; Luật BHXH 2024 |
| Số thẻ BHYT | 15 ký tự: 2 chữ cái mã đối tượng + 1 số mức hưởng + 2 số mã tỉnh + 10 số BHXH, ví dụ `DN4791234567890` | Quyết định 1666/QĐ-BHXH |

Không có chữ số kiểm tra như MST hay số thẻ ngân hàng. Vì vậy phải dựa vào **ngữ cảnh**: chữ "hộ chiếu", "passport",
"BHXH", "BHYT", "sổ bảo hiểm" đứng gần số.

## 3. Phương án

| | Nội dung | Ưu | Nhược |
|---|---|---|---|
| **a** | Ngoài phạm vi Vòng Loại, như ngày sinh. Không gán nhãn, ghi là hạn chế | Không tốn thời gian; không đổi engine trước khi chốt mã đo | Tài liệu xuất ra còn lộ số hộ chiếu, số BHXH. Giám khảo hỏi thì phải nhận là chưa che |
| **b** | Thêm 3 loại `HO_CHIEU`, `BHXH`, `BHYT` vào hướng dẫn gán nhãn **và** engine (regex có ngữ cảnh), có test; gán nhãn trong tập giữ riêng | Che thêm thông tin nhạy cảm, đúng ưu tiên bảo mật; đo được trên tập giữ riêng | Khoảng nửa ngày: luật, test, cập nhật API/giao diện (tên loại mới), gán lại nhãn. Số lượng mỗi loại trong tập giữ riêng ít (vài cái) nên chỉ là số tham khảo |
| **c** | Gán nhãn trong tập giữ riêng bằng loại riêng nhưng **không tính** vào chỉ số chính; báo riêng "che được bao nhiêu" | Có số liệu trung thực về lỗ hổng này; không đổi engine | Kết quả gần như chắc chắn là "không che được", chỉ để minh bạch |
| **d** | Như b, nhưng chỉ làm số hộ chiếu và mã BHXH 10 số; BHYT để Chung kết | Ít việc hơn b | Thẻ BHYT có trong hồ sơ nhân sự, khám bệnh: vẫn lộ |

## 4. Đề xuất

**b**, nếu kịp làm xong trước khi chốt mã để đo tập giữ riêng (trước 11/12). Lý do: ưu tiên bảo mật, và ba loại này
có định dạng rõ, luật có ngữ cảnh ít bắt nhầm. Nếu không kịp, chọn **c** cho Vòng Loại (minh bạch về hạn chế) và
làm b ở Chung kết.

Dù chọn phương án nào, thứ tự phải là: **chốt quy cách → sửa engine (nếu có) → chốt commit → mới đo** tập giữ riêng.
Không được xem kết quả trên tập giữ riêng rồi mới thêm luật.

## 5. Nếu chọn b hoặc c: quy cách gán nhãn đề xuất

| Mã | Gán | Không gán |
|---|---|---|
| `HO_CHIEU` | Số hộ chiếu (phổ thông, công vụ, ngoại giao), kể cả hộ chiếu nước ngoài | Ký hiệu loại hộ chiếu, nơi cấp, ngày cấp |
| `BHXH` | Mã số BHXH, số sổ BHXH 10 số. Nếu tài liệu ghi số định danh 12 số làm mã BHXH thì gán `CCCD` | |
| `BHYT` | Trọn số thẻ BHYT 15 ký tự | Mã nơi khám chữa bệnh ban đầu |

Lấy đúng phần số, không lấy nhãn đứng trước ("Số hộ chiếu:", "Mã số BHXH:").
