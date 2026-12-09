# Quy ước làm việc

## Nhánh

- `main`: luôn chạy được, chỉ nhận thay đổi qua Pull Request.
- `dev`: nhánh tích hợp hằng ngày.
- `feat/<mã việc>-<mô-tả-ngắn>`: mỗi việc trong bảng kế hoạch một nhánh, tách từ `dev`.
  Ví dụ: `feat/VL07-regex-cccd`, `feat/VL11-man-hinh-quet`.
- `fix/<mã việc>-<mô-tả-ngắn>`: sửa lỗi.

## Commit

### Ghi nhật ký trong lúc làm việc

Theo yêu cầu trưởng nhóm ngày 09/12/2026, cập nhật `docs/nhat-ky-thay-doi.md` trong cùng lượt hỗ trợ mỗi khi nhận được hoặc quan sát được thao tác hệ thống: chạy notebook/lệnh, cấu hình, lỗi, kết quả hoặc liên kết dữ liệu mới. Không đợi đến lúc commit hoặc đợi trưởng nhóm nhắc.

Ghi thao tác, môi trường, kết quả thực tế, cách xử lý và bước còn chờ. Thử lại cùng việc thì bổ sung kết quả vào mục liên quan. Chỉ đánh dấu thành công khi có xác nhận hoặc bằng chứng; không ghi token, mật khẩu, dữ liệu cá nhân thật. Đồng bộ ngữ cảnh và tiến độ khi trạng thái thay đổi. Ghi log không đồng nghĩa tự động commit/push hoặc chạy benchmark thay người dùng.

Bắt đầu bằng mã việc trong bảng kế hoạch, rồi mô tả ngắn bằng tiếng Việt:

```
VL07: thêm kiểm tra chữ số kiểm tra mã số thuế
VL11: tô sáng thực thể theo loại trên màn hình quét
```

## Pull Request

- Mở PR vào `dev`. Tiêu đề trùng mã việc.
- Ít nhất một thành viên khác duyệt trước khi gộp.
- Thay đổi `docs/openapi.yaml` hoặc `engine/viguard_engine/entities.py` (hợp đồng giữa các module) cần cả nhóm duyệt.
- Sau khi gộp, cập nhật cột Trạng thái trong bảng kế hoạch thành "Xong".

## Thế nào là "xong"

Một việc chỉ được đánh dấu Xong khi:

1. Đạt tiêu chí hoàn thành ghi trong bảng kế hoạch.
2. Có test (với engine và backend) hoặc ảnh chụp màn hình (với giao diện).
3. Đã gộp vào `dev` và không làm hỏng các phần khác.

## Dữ liệu và bí mật

- **Không bao giờ** commit dữ liệu cá nhân thật. Mọi tài liệu kiểm thử là dữ liệu giả.
- **Không bao giờ** commit `.env`, tệp khóa (KEK), khóa API của dịch vụ LLM. Dùng `.env.example` làm mẫu.
- Không commit tệp mô hình AI tải về; ghi tên mô hình và mã băm SHA-256 trong cấu hình.
- Ưu tiên tệp mô hình dạng `.safetensors` hoặc ONNX, tránh `pytorch_model.bin` từ nguồn không rõ (định dạng pickle có thể chứa mã độc).

## Họp nhanh

Mỗi tối 10 phút: hôm nay làm gì, mai làm gì, có bị chặn không. Việc đang chờ người khác thì chuyển trạng thái sang "Bị chặn" ngay.
