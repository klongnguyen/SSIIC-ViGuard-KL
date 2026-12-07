# web – Giao diện ViGuard (VL06, VL11, VL16, VL17)

Vite + React 19 + TypeScript + Tailwind 4. Chỉ gọi API theo [`docs/openapi.yaml`](../docs/openapi.yaml).

## Chạy khi phát triển

```bash
npm ci
npm run dev        # http://127.0.0.1:5173; /api chuyển tới backend ở 127.0.0.1:8000
npm test           # vitest
npm run typecheck
```

Chạy cùng hệ thống bằng Docker (http://127.0.0.1:8080): xem [`deploy/README.md`](../deploy/README.md).

## Màn hình

| Việc | Màn hình | Tệp |
|---|---|---|
| VL06 | Đăng nhập, khung, tự đăng xuất khi vé hết hạn | `src/App.tsx`, `components/Login.tsx` |
| VL11 | Dán văn bản hoặc tải .docx, tô sáng theo loại, bấm để bỏ chọn chỗ bắt nhầm, bôi đen để tự che chỗ bị sót | `components/Workspace.tsx`, `Highlighted.tsx`, `EntityList.tsx` |
| VL17 | So sánh bản gốc (tô sáng) và bản đã che; sao chép, tải .txt; tải tệp .docx đã che | `components/Workspace.tsx` |
| VL16 | Chính sách phòng: bản nháp, thêm/sửa/xóa/bật tắt nhãn (AI, regex, ví dụ nhập hàng loạt, khớp không dấu), cảnh báo tự kiểm, quét thử, áp dụng, bỏ nháp | `components/PolicyPage.tsx` |
| CK14 | Dashboard kiểm toán theo phòng ban | chưa làm |

## Bảo mật phía trình duyệt

- Vé đăng nhập chỉ nằm trong bộ nhớ trang (`src/api.ts`), không localStorage/cookie; tải lại trang là đăng xuất. Đăng xuất hoặc hết hạn thì gỡ màn hình, nội dung tài liệu trong trang bị xóa theo.
- Không dùng `dangerouslySetInnerHTML`, không thuộc tính `style` nội tuyến: chạy được với CSP `script-src 'self'; style-src 'self'` (`deploy/nginx.conf`).
- Tên tệp tải về không lặp tên tệp gốc (`viguard-da-che-<thời gian>.docx`), vì tên gốc hay chứa tên khách hàng, dự án.
- Gửi cho máy chủ danh sách thực thể người dùng đã duyệt; vùng tự đánh dấu chạm một phần thực thể có sẵn thì nuốt trọn thực thể đó (`addManual`), không để lọt một phần.

## Kịch bản demo tự động

`e2e/demo.mjs` (playwright-core, dùng Edge hoặc Chrome có sẵn): xem `deploy/README.md`.
