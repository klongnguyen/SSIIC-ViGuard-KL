# Nhật ký nhãn dữ liệu đánh giá

Ghi thay đổi nhãn và giới hạn sử dụng kết quả; không sửa số liệu chính thức bằng cách chỉnh nhãn sau khi xem dự đoán. Hướng dẫn: [HUONG-DAN-GAN-NHAN.md](HUONG-DAN-GAN-NHAN.md).

## 09/12/2026: Q16 trên bản nháp tập giữ riêng

- Theo nhật ký Q16 đã có: thêm 1 `HO_CHIEU` ở A2 và 3 `BHXH` ở A5/A6, từ 444 lên **448 thực thể** trên 20 tài liệu. `BHYT` chưa có mẫu. Nhãn mới theo Q16 = b; số định danh 12 chữ số dùng làm mã BHXH vẫn gán `CCCD`.
- Nhãn tập này **chưa được trưởng nhóm duyệt**. Nguồn chỉnh sửa là `giu_rieng/nguon/*.txt`; `giu_rieng/data/` được dựng từ nguồn. Trang duyệt `giu_rieng/duyet.html` sinh tự động, không commit.
- Claude đã chạy riêng module Q16 trước khi duyệt, thấy 27 kết quả khớp nhãn; theo ghi nhận không sửa luật sau khi xem. Ý tưởng theo tiêu đề cột có tham khảo D3. Phần STK/CMND trong bảng A5, C4, D3 cùng HO_CHIEU/BHXH **không phải kết quả độc lập**; công bố giới hạn này theo [README](giu_rieng/README.md).
- Lần rà soát bàn giao bằng Codex ngày 09/12 chỉ đếm nhãn và đối chiếu `text[start:end]` với giá trị nhãn: 20 tài liệu, 448 thực thể, không có lỗi vị trí. Không sửa nhãn, không chạy bộ nhận diện trên tập giữ riêng.

## Bộ VL03

Giữ bộ 12 tài liệu, 204 thực thể và số liệu chính thức lần đo 1 ngày 07/12. Đợt cập nhật này không sửa nhãn VL03. Mọi lần sửa nhãn sau này phải ghi tài liệu, vị trí, lý do và việc đã xem dự đoán hay chưa.
