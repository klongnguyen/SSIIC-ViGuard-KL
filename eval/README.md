# eval – Dữ liệu và thực nghiệm (M9)

**Toàn bộ dữ liệu trong thư mục này là dữ liệu giả.** Không đưa dữ liệu cá nhân thật vào repo.

## Cấu trúc

```
eval/
├── HUONG-DAN-GAN-NHAN.md  # Quy tắc gán nhãn (viết trước khi soạn dữ liệu)
├── nguon/                 # Tài liệu nguồn soạn tay, nhãn đánh dấu ngay trong văn bản: ⟦HO_TEN|...⟧, ⟦$CCCD#a⟧
├── data/                  # Dựng từ nguon/ bằng xay_du_lieu.py: .txt, .labels.json, .docx (không sửa tay)
├── chinh_sach.json        # Chính sách phòng ban dùng khi đánh giá nhãn tùy biến MA_DU_AN
├── xay_du_lieu.py         # Dựng data/ (số định danh sinh giả, hợp lệ, hạt giống cố định)
├── metrics.py             # Chỉ số: P/R/F1/F2 (khớp chặt, chồng lấn), che kín/lộ/che thừa, bootstrap
├── chay_danh_gia.py       # Chạy mọi thực nghiệm (trong Docker, không mạng)
├── viet_bang.py           # Sinh bảng Markdown từ results/ket_qua.json
├── test_metrics.py        # Test chỉ số và tính tái lập của dữ liệu (chạy trong scripts/kiem_thu.sh)
└── results/               # ket_qua.json, bang_so_lieu.md, loi_viguard.json
```

Kết quả và phân tích: [docs/ket-qua-danh-gia.md](../docs/ket-qua-danh-gia.md).

**Tự chạy trên Colab trong VS Code:** mở [notebook benchmark](notebooks/ViGuard_Benchmark_Colab.ipynb), làm theo [hướng dẫn](notebooks/README.md). Có chế độ đọc số chính thức và chế độ đánh giá mới với checkpoint, bootstrap cặp, hoán vị theo tài liệu, Holm và biểu đồ PNG/SVG. Phần suy luận do trưởng nhóm trực tiếp chạy; kết quả mới ở `eval/runs/` (gitignore), không ghi đè số chính thức.

## Định dạng nhãn

Mỗi tài liệu có một tệp `.labels.json` cùng tên, vị trí tính theo ký tự sau chuẩn hóa NFC:

```json
{
  "document": "hop_dong_01.txt",
  "entities": [
    {"start": 15, "end": 28, "type": "HO_TEN", "text": "Nguyễn Văn An"},
    {"start": 45, "end": 57, "type": "CCCD", "text": "079203001234"}
  ]
}
```

Mã loại dùng chung với engine: `HO_TEN`, `CCCD`, `CMND` (CMND cũ 9 số), `SDT`, `EMAIL`, `MST`, `STK`, `SO_THE`, `DIA_CHI`, `TO_CHUC`, và mã của nhãn tùy biến.

## Chỉ số

- Precision, Recall và F2 (coi trọng Recall gấp đôi), báo cáo riêng theo từng loại thực thể.
- Khớp chặt: trùng cả vị trí bắt đầu, kết thúc và loại. Khớp chồng lấn: cùng loại, có ký tự chung.
- Chỉ số bảo mật, không xét loại: tỉ lệ thực thể được che kín, lộ một phần, lộ hoàn toàn; tỉ lệ ký tự che thừa.
- Khoảng tin cậy 95% bằng bootstrap trên tài liệu.
- Độ trễ trung bình trên mỗi tài liệu và mức RAM, ghi rõ cấu hình máy đo.

## Kế hoạch

| Việc | Nội dung |
|---|---|
| VL03 | Xong: 12 tài liệu soạn tay, 204 thực thể |
| VL19 | Xong lần đo 1 (07/12) |
| CK03, CK04, CK10 | Mở rộng lên 40 tài liệu (20 soạn tay, 20 tổng hợp), gán nhãn chéo |
| CK16 | So sánh với 3 phương án đối chứng: Regex, Presidio, GLiNER thuần |
| CK20 | Thực nghiệm chất lượng tác vụ AI: văn bản gốc, che "***", che bằng mã theo loại (Q14, H1) |
