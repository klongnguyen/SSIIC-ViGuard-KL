# Tập giữ riêng (holdout)

20 tài liệu theo khung trong [docs/khung-tap-giu-rieng.md](../../docs/khung-tap-giu-rieng.md): bố cục theo biểu mẫu
chính thức, giá trị điền vào **hoàn toàn giả**. Dùng để đo ViGuard **một lần** trên mã nguồn đã chốt, kiểm tra kết
quả đo trên bộ VL03 có giữ được trên tài liệu chưa từng dùng để sửa engine hay không.

## Quy tắc

1. **Không chạy ViGuard trên tập này** trước khi trưởng nhóm duyệt xong nhãn.
2. Sau khi đo, không sửa engine theo lỗi gặp trên tập này. Sửa nhãn phải ghi vào [eval/nhat-ky-nhan.md](../nhat-ky-nhan.md).
3. Gán nhãn theo [eval/HUONG-DAN-GAN-NHAN.md](../HUONG-DAN-GAN-NHAN.md). Mã dự án theo chính sách riêng
   `chinh_sach.json` (dự án "Sao Mai", "Hải Đăng"; mã dạng `SM24-KHO`, `HD26-CT`), khác bộ VL03.

## Tệp

| Tệp | Nội dung |
|---|---|
| `sinh_nguon.py` | Sinh 20 tài liệu nguồn có đánh dấu (hạt giống cố định). Không ghi đè tệp đã có, trừ khi chạy với `--ghi-de` |
| `nguon/*.txt` | Tài liệu nguồn, cùng cú pháp đánh dấu với `eval/nguon`. **Người duyệt sửa ở đây** |
| `xay_du_lieu.py` | Dựng `data/` (văn bản, đáp án, `.docx` nếu có `--docx`) và trang duyệt `duyet.html` |
| `data/` | Văn bản và đáp án dùng để đo |
| `chinh_sach.json` | Chính sách phòng ban cho nhãn mã dự án |

Chạy từ thư mục repo:

```powershell
python eval/giu_rieng/xay_du_lieu.py      # dựng lại data/ và duyet.html từ nguon/
start eval/giu_rieng/duyet.html            # mở trang duyệt
```

`sinh_nguon.py` cần thư mục đơn vị hành chính 2025 trong `ViGuard-tai-nguyen/du-lieu/` (giấy phép MIT). Chỉ chạy lại
khi muốn sinh lại toàn bộ; mọi sửa tay trong `nguon/` sẽ mất nếu dùng `--ghi-de`.

## Duyệt nhãn

Mở `duyet.html`: mỗi thực thể được tô màu theo loại. Soát:

- **Thiếu nhãn**: thông tin nhạy cảm chưa tô màu.
- **Thừa nhãn**: tô màu thứ không cần che (cơ quan nhà nước, số tổng đài, số bàn công ty, ngân hàng chỉ là nơi mở tài khoản).
- **Sai loại** hoặc **sai ranh giới** (lấy cả "Ông", "SĐT:", dấu chấm cuối).
- **Thiếu tự nhiên**: chỗ nào không giống tài liệu thật thì ghi lại.

Sửa trong `nguon/*.txt`: giá trị viết tay dạng `⟦HO_TEN|Nguyễn Văn An⟧`; số sinh giả dạng `⟦$CCCD#khoa⟧`. Chạy lại
`xay_du_lieu.py` để cập nhật trang duyệt.

## Sự cố cần công bố khi báo cáo kết quả

- **09/12/2026:** khi thêm luật Q16 (`labeled_ids.py`), Claude đã chạy riêng module này trên tập giữ riêng để kiểm tra, trước khi trưởng nhóm duyệt nhãn. 27 kết quả đều khớp nhãn; **không sửa luật nào sau khi xem**. Luật theo tiêu đề cột bảng được nghĩ ra một phần khi thấy bảng lương D3 của tập này. Vì vậy kết quả STK, CMND trong bảng (A5, C4, D3) và kết quả HO_CHIEU, BHXH **không được coi là độc lập**; khi báo cáo, tách riêng hoặc ghi chú rõ.
- Ba loại mới (HO_CHIEU 1, BHXH 3, BHYT 0 thực thể) quá ít để tính chỉ số; chỉ báo số đếm.

## Hạn chế đã biết

- Bố cục nhóm C đã đối chiếu với bản gốc Nghị định 30/2020. Nhóm A, B, D dựng theo các mục thường thấy của mẫu,
  **chưa đối chiếu bản gốc** (xem `ViGuard-tai-nguyen/mau-goc/NGUON.md`).
- Số CCCD sinh ngẫu nhiên nên phần mã năm sinh trong số có thể không khớp ngày sinh ghi trong tài liệu.
- Tên doanh nghiệp và tên miền là ghép ngẫu nhiên, **chưa tra** trên Cổng thông tin quốc gia về đăng ký doanh nghiệp.
- Tập do Claude soạn, cùng người đã viết engine; độc lập hơn bộ VL03 nhờ bố cục lấy từ biểu mẫu chính thức và đo một
  lần trên mã đã chốt, nhưng chưa độc lập bằng tập do người ngoài soạn.
