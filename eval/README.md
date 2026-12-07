# eval – Dữ liệu và thực nghiệm (M9)

**Toàn bộ dữ liệu trong thư mục này là dữ liệu giả.** Không đưa dữ liệu cá nhân thật vào repo.

## Cấu trúc

```
eval/
├── data/            # Tài liệu mẫu và nhãn đáp án
│   ├── <ten_tai_lieu>.txt
│   └── <ten_tai_lieu>.labels.json
├── results/         # Bảng số liệu đã tổng hợp (raw/ không commit)
└── metrics.py       # Script đo (việc VL19)
```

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
- Một thực thể được tính đúng khi trùng cả vị trí bắt đầu, kết thúc và loại.
- Độ trễ trung bình trên mỗi tài liệu và mức RAM, ghi rõ cấu hình máy đo.

## Kế hoạch

| Việc | Nội dung |
|---|---|
| VL03 | 10 tài liệu soạn tay, khoảng 150 thực thể |
| VL19 | Script đo trên 10 tài liệu |
| CK03, CK04, CK10 | Mở rộng lên 40 tài liệu (20 soạn tay, 20 tổng hợp), gán nhãn chéo |
| CK16 | So sánh với 3 phương án đối chứng: Regex, Presidio, GLiNER thuần |
| CK20 | Thực nghiệm chất lượng tác vụ AI: văn bản gốc, che "***", che bằng mã theo loại (Q14, H1) |
