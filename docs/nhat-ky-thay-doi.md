# Nhật ký thay đổi

Ghi lại các lần sửa lỗi và thay đổi quan trọng: lỗi gì, vì sao sai, sửa ở đâu, kiểm chứng bằng test nào.
Mục mới nhất nằm trên cùng.

---

## 05/12/2026: Chuẩn bị tài nguyên (thư viện, mô hình, dữ liệu)

| | |
|---|---|
| Nhánh | `feat/VL01-tai-nguyen` (tách từ `fix/VL07-loi-engine-gd1`, vì cần tệp nhật ký này) |
| Việc liên quan | VL01 (chọn mô hình), Q10, Q11 trong [ke-hoach-trien-khai.md](ke-hoach-trien-khai.md) |
| Trạng thái | Đã đẩy lên nhánh, chưa mở PR. Thư mục tài nguyên chưa lên Drive (kết nối Google Drive chưa được cấp quyền) |

### Đã thêm vào repo

| File | Nội dung |
|---|---|
| `constraints.txt` | Phiên bản 30 thư viện đã cài thử cùng nhau, `pip check` sạch |
| `scripts/tai_mo_hinh.py` | Tải 5 mô hình theo revision ghim, chỉ lấy tệp cần thiết, tính và đối chiếu SHA-256 |
| `scripts/mo_hinh.sha256` | Mã băm chuẩn của 23 tệp mô hình |
| `scripts/kiem_tra_mo_hinh.py` | Nạp từng mô hình ở chế độ không mạng, chạy một câu mẫu |
| `docs/tai-nguyen.md` | Danh mục công cụ, thư viện, mô hình, dữ liệu kèm giấy phép và kết luận |

### Phát hiện khi chuẩn bị

**P1. GLiNER không chạy được khi mất mạng nếu chỉ có thư mục mô hình.**
- *Hiện tượng:* `OSError: We couldn't connect to 'https://huggingface.co'` khi bật `HF_HUB_OFFLINE=1`.
- *Nguyên nhân:* `gliner_multi-v2.1` không kèm tokenizer, mà đọc theo tên `microsoft/mdeberta-v3-base` trên Hugging Face. Thêm nữa, ở chế độ không mạng thư viện tra theo `refs/main`, tệp này không được tạo khi tải theo revision cụ thể.
- *Cách xử lý:* script tải tokenizer và config của mdeberta (4 MB) vào `hf-cache/` theo định dạng cache, rồi tự ghi `refs/main`. Khi chạy, đặt `HF_HUB_CACHE=.../hf-cache` và `HF_HUB_OFFLINE=1`.

**P2. Mô hình `AITeamUIT/gliner2-pii500k-final-model` không nạp được.**
- *Hiện tượng:* `Unexpected key(s) in state_dict: "span_scorer.null_bias", "span_scorer.u_null"`.
- *Nguyên nhân:* đã thử gliner2 2.0.0, 2.1.0, 2.2.0 trên PyPI và đọc mã nguồn nhánh `main` (commit `5be8052`): không bản nào có tùy chọn `null_score`. Mô hình được huấn luyện bằng một bản GLiNER2 tự sửa của tác giả.
- *Đề xuất:* loại khỏi VL01, trừ khi xin được mã nguồn của tác giả.

**P3. Script lỗi trên console Windows.**
- *Hiện tượng:* `UnicodeEncodeError: 'charmap' codec` khi in tiếng Việt, vì console dùng bảng mã cp1258. Ngoài ra `SHA256SUMS.txt` bị ghi với ký tự xuống dòng CRLF, nên `sha256sum -c` không đọc được.
- *Cách xử lý:* các script tự chuyển stdout sang UTF-8; tệp mã băm luôn ghi với `newline="\n"`.

**P4. Kiểm chứng chéo mã tỉnh CCCD.** Mã 34 tỉnh mới trong danh mục hành chính 2025 (thêm số 0 phía trước) đều có trong danh sách 63 mã ở `validators.py`. Còn 29 mã cần đối chiếu Thông tư 07/2016/TT-BCA.

### Kiểm chứng

| Kiểm tra | Kết quả |
|---|---|
| Cài toàn bộ thư viện vào môi trường ảo mới, `pip check` | Không có xung đột |
| Đối chiếu từng dòng `constraints.txt` với `pip freeze` | Khớp. Lần đầu ghi sai phiên bản Presidio (2.2.360), đã sửa thành 2.2.366 |
| `scripts/kiem_tra_mo_hinh.py`, không mạng | 3/4 mô hình chạy; gliner2 lỗi như P2 |
| `sha256sum -c SHA256SUMS.txt` | 23/23 OK |

Kết quả chạy thử trên một câu (chưa phải đánh giá):

| Mô hình | Nạp | Suy luận | Nhận xét |
|---|---|---|---|
| gliner_multi-v2.1 | 6–14 s | 0,20–0,36 s | Đủ tổ chức, họ tên, mã dự án; địa chỉ tách 2 đoạn, sót "TP. Hồ Chí Minh" |
| gliner_multi_pii-v1 | 5,6–5,9 s | 0,14–0,23 s | Điểm cao hơn nhưng bỏ sót toàn bộ địa chỉ |
| ner-vietnamese-electra-base | 0,9–1,1 s | 0,06–0,08 s | Bắt đủ 3 phần địa chỉ; giấy phép chưa rõ |

### Việc còn mở

- [ ] Cấp quyền Google Drive cho Claude, hoặc tự tải thư mục `ViGuard-tai-nguyen/` lên Drive
- [ ] Hỏi giấy phép của `NlpHUST/ner-vietnamese-electra-base` trước khi dùng
- [ ] Chọn nguồn danh mục đơn vị hành chính cũ, trước 2025 (dvhcvn dùng GPL-3.0)
- [ ] TV1 kiểm tra cảnh báo "incorrect regex pattern" của tokenizer mdeberta ở VL01

---

## 05/12/2026: Sửa lỗi engine trước Giai đoạn 1 (nhóm A)

| | |
|---|---|
| Nhánh | `fix/VL07-loi-engine-gd1` (tách từ `dev`) |
| Commit | `5b53cc2` (VL07, sửa lỗi), `4af9c7d` (VL10, ghim thư viện), `0610bb4` (M11, kế hoạch) |
| PR | `dev` ← `fix/VL07-loi-engine-gd1` |
| Quyết định liên quan | Q1, Q2, Q3, Q11 trong [ke-hoach-trien-khai.md](ke-hoach-trien-khai.md) |
| Trạng thái | Chờ cả nhóm duyệt (có đổi hợp đồng API) |

### Lỗi A1. Văn bản dấu tổ hợp làm lệch vị trí, lộ dữ liệu (nghiêm trọng)

**Hiện tượng.** Tiếng Việt chép từ Word/PDF hay ở dạng dấu tổ hợp (NFD: "Ô" = "O" + dấu mũ, 2 ký tự). Kết quả ẩn danh bị đặt sai chỗ và để lọt một phần email:

```
Vào:  Ông Nguyễn Văn Ánh, email an@congty.vn     (dạng NFD)
Ra:   Ông Nguyễn Văn Ánh, e[EMAIL_1]ty.vn        ← "ty.vn" của email gốc bị gửi ra ngoài
```

**Nguyên nhân.** `detect()` chuẩn hóa văn bản về NFC (dạng dựng sẵn, ngắn hơn) rồi mới tính vị trí. Nhưng backend lại cắt văn bản **gốc chưa chuẩn hóa** theo các vị trí đó, nên mọi vị trí đều lệch. Ngoài ra `anonymize()` lặng lẽ bỏ qua thực thể chồng lấn, nên phần đuôi của thực thể bị bỏ qua vẫn còn nguyên trong văn bản gửi đi.

**Cách sửa.**

| File | Thay đổi |
|---|---|
| `engine/viguard_engine/anonymize.py` (dòng 24–41) | `anonymize()` chuẩn hóa NFC giống `detect()`. Báo `ValueError` nếu thực thể không khớp văn bản hoặc chồng lấn, **không** bỏ qua nữa |
| `engine/viguard_engine/detect.py` (hàm `detect`) | Ghi rõ trong docstring: vị trí tính trên văn bản đã chuẩn hóa |
| `engine/viguard_engine/__init__.py` | Xuất thêm hàm `normalize` cho backend dùng |
| `backend/app/main.py` (dòng 53, 97–114) | Chuẩn hóa NFC ngay khi nhận request. `/api/scan` trả thêm trường `text`. `/api/anonymize` trả **HTTP 422** khi thực thể sai |
| `docs/openapi.yaml` | Thêm `ScanResponse.text` và mã 422 cho `/api/anonymize` |

**Ảnh hưởng tới người khác.**
- **TV3 (web, tiện ích):** phải tô sáng và gửi lại cho `/api/anonymize` đúng chuỗi `text` mà `/api/scan` trả về, không dùng chuỗi người dùng dán vào.
- Đây là thay đổi hợp đồng API, nên cần cả nhóm duyệt.

### Lỗi A2. Mọi dãy 12 chữ số đều bị nhận là CCCD

**Hiện tượng.** `Mã đơn hàng 202612050001` → bị nhận là `CCCD`.

**Nguyên nhân.** Danh sách mã tỉnh `CCCD_PROVINCE_CODES` để trống, nên hàm kiểm tra chỉ còn xét độ dài 12 số.

**Cách sửa.** Trong `engine/viguard_engine/validators.py`, hàm `is_valid_cccd` (dòng 67) giờ kiểm tra 3 điều kiện:
1. 3 số đầu nằm trong danh sách 63 mã tỉnh (dòng 22). Số CCCD đã cấp giữ mã cũ sau đợt sáp nhập tỉnh 2025.
2. Số thứ 4 (giới tính, thế kỷ) chỉ được là 0–3 (dòng 32). 0, 1 là thế kỷ 20; 2, 3 là thế kỷ 21.
3. Năm sinh (số thứ 5–6) không được ở tương lai.

**Còn tồn đọng.**
- Danh sách mã tỉnh được viết theo trí nhớ, **cần đối chiếu với phụ lục Thông tư 07/2016/TT-BCA**.
- CCCD viết cách (`079 203 001 234`) và CMND 9 số vẫn chưa được nhận diện, chờ chốt Q4.

### Lỗi A3. Không có thứ tự ưu tiên giữa các loại regex

**Hiện tượng.** Khoảng 9% số di động (ví dụ `0912345001`) cũng đúng chữ số kiểm tra của mã số thuế. Khi hai loại trùng đúng một đoạn, loại nào thắng chỉ phụ thuộc vào thứ tự viết trong danh sách quy tắc. Văn bản `Mã số thuế: 0912345001` vì thế bị gắn nhầm là `SDT`.

**Cách sửa.** Trong `engine/viguard_engine/detect.py`, hàm `_resolve_overlaps` (dòng 64) xét theo thứ tự:
1. Nguồn regex thắng mô hình (như cũ).
2. Đoạn dài hơn thắng (như cũ).
3. **Mới:** loại có từ khóa ngữ cảnh trong 30 ký tự phía trước thắng. Danh sách từ khóa ở `_CONTEXT_KEYWORDS` (dòng 36), ví dụ "mã số thuế", "cccd", "sđt", "số thẻ".
4. **Mới:** thứ hạng loại `_TYPE_RANK` (dòng 35): EMAIL > CCCD > SO_THE > SDT > MST. CCCD đứng trên số thẻ vì thẻ thanh toán 12 số rất hiếm, và cụm "thẻ căn cước" chứa cả hai từ khóa.
5. Điểm tin cậy cao hơn (như cũ).

### Lỗi A4 (phát hiện thêm khi chạy test). Thư viện không ghim phiên bản

**Hiện tượng.** Cài FastAPI bản mới nhất (0.165.1) thì mọi request đều lỗi `TypeError: get_logger()` trong `fastapi/telemetry`. Máy phát triển dùng lúc sửa có FastAPI 0.111 chạy chung Starlette 1.10, nên lỗi `Router.__init__`.

**Nguyên nhân.** `requirements.txt` ghi `fastapi>=0.110`, còn `api.Dockerfile` cài `fastapi` không kèm phiên bản. Vì vậy image Docker build hôm nay sẽ hỏng.

**Cách sửa.**
- `backend/requirements.txt`: ghim `fastapi==0.115.14`, đi kèm Starlette 0.46.2. Thêm `httpx`, `pytest` để chạy test backend.
- `deploy/api.Dockerfile`: cài theo `requirements.txt` thay vì liệt kê thư viện riêng.

### Test đã thêm

| Test | File | Kiểm tra điều gì |
|---|---|---|
| `test_nfd_input_does_not_leak` | `engine/tests/test_engine.py:49` | Văn bản NFD cho ra đúng `email [EMAIL_1]`, không lọt phần nào của email (A1) |
| `test_anonymize_rejects_misaligned_or_overlapping_entities` | `engine/tests/test_engine.py:58` | Thực thể sai vị trí hoặc chồng lấn → `ValueError` (A1) |
| `test_cccd_validation` | `engine/tests/test_engine.py:71` | Hợp lệ: `079203001234`, `001190012345`. Bị loại: mã tỉnh 202, số thế kỷ 5, năm sinh 2099 (A2) |
| `test_order_id_is_not_cccd` | `engine/tests/test_engine.py:81` | Mã đơn hàng không bị nhận là CCCD; CCCD thật vẫn được nhận (A2) |
| `test_phone_vs_tax_code_uses_context` | `engine/tests/test_engine.py:88` | `Gọi 0912345001` → SDT; `Mã số thuế: 0912345001` → MST (A3) |
| `test_scan_returns_normalized_text_matching_offsets` | `backend/tests/test_api.py:11` | `/api/scan` trả văn bản NFC, mọi vị trí cắt ra đúng chữ của thực thể (A1) |
| `test_anonymize_with_scanned_entities_then_restore` | `backend/tests/test_api.py:18` | Quét → ẩn danh → khôi phục qua API ra lại đúng văn bản (A1) |
| `test_anonymize_rejects_misaligned_entities` | `backend/tests/test_api.py:26` | Gửi thực thể sai vị trí → HTTP 422 (A1) |

**Kết quả:** engine 11/11 test qua (6 cũ + 5 mới); backend 3/3 qua (venv cài từ `requirements.txt`). Chưa build thử Docker.

**Cách chạy lại:**

```bash
# Engine
cd engine && pip install -e ".[dev]" && pytest

# Backend: nên dùng venv riêng để đúng phiên bản đã ghim
python -m venv .venv && .venv/Scripts/activate      # Linux/macOS: source .venv/bin/activate
cd backend && pip install -r requirements.txt && pytest
```

### Việc còn mở sau lần sửa này

- [ ] Đối chiếu 63 mã tỉnh với Thông tư 07/2016/TT-BCA (A2)
- [ ] Cả nhóm duyệt thay đổi hợp đồng API (A1)
- [ ] Chốt Q4 (CCCD viết cách, CMND 9 số) và Q7 (mã nhãn tùy biến có chữ số không được khôi phục)
- [ ] Build thử `docker compose up` sau khi ghim phiên bản (A4)
