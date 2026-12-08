# Hướng dẫn chạy kiểm thử và đo chỉ số ViGuard

Dành cho trưởng nhóm và các thành viên, chạy trên Windows. Các lệnh dưới đây gõ trong **PowerShell**, tại thư mục repo `SSIIC-ViGuard-KL`, trừ khi có ghi khác.

## 0. ViGuard không cần huấn luyện

ViGuard **không huấn luyện mô hình**. GLiNER là mô hình *zero-shot*: chỉ cần cho biết tên loại thông tin ("person name", "address") là nhận diện được ngay, không cần dữ liệu huấn luyện. Phần regex và quy tắc là luật viết sẵn. Vì vậy "lấy thông số" ở đây nghĩa là **đánh giá**: chạy hệ thống trên tài liệu đã có đáp án, rồi so kết quả với đáp án.

Việc gần với "huấn luyện" nhất là **dò ngưỡng điểm** của mô hình (Bảng 3). Script đo tự chạy bước này. Huấn luyện hoặc tinh chỉnh thật sự cần hàng nghìn câu có nhãn, nên để sau Vòng Loại.

Có ba loại kiểm tra:

| Loại | Trả lời câu hỏi | Thời gian | Mục |
|---|---|---|---|
| Kiểm thử tự động | Code có chạy đúng không? | khoảng 30 giây | 2 |
| Đo chỉ số | Che được bao nhiêu, nhanh tới đâu? | 2–6 phút | 3–6 |
| Tổng duyệt giao diện | Demo có chạy trọn từ đầu tới cuối không? | khoảng 2 phút | 8 |

## 1. Chuẩn bị (làm một lần)

1. **Python 3.11** và môi trường ảo của repo:
   ```powershell
   python -m venv .venv
   .venv\Scripts\pip install -c constraints.txt -e "engine[dev]" -r backend/requirements.txt
   ```
2. **Docker Desktop** đang chạy: biểu tượng cá voi ở khay hệ thống, trạng thái "Engine running".
3. **Thư mục mô hình** `..\ViGuard-tai-nguyen\mo-hinh`, gồm `gliner_multi-v2.1`, `gliner_multi_pii-v1` và `hf-cache`. Chưa có thì xem `docs/tai-nguyen.md` mục 4.
4. **Image `viguard-api:vl18`**, chứa sẵn thư viện mô hình. Lần đầu cần tạo tệp bí mật theo `deploy/README.md` (`python deploy/tao_bi_mat.py`), sau đó:
   ```powershell
   docker compose -f deploy/docker-compose.yml build api
   docker image ls viguard-api        # phải thấy tag vl18
   ```

## 2. Kiểm thử tự động

Chạy trong **Git Bash** (hoặc gõ `sh scripts/kiem_thu.sh` trong PowerShell nếu máy có lệnh `sh`):

```bash
sh scripts/kiem_thu.sh
```

Đạt khi dòng cuối là `== Tất cả kiểm thử đều qua`. Số test hiện có: engine 141 (1 bỏ qua), eval 6, backend 90 (3 bỏ qua), web 6. Lệnh này cũng tự chạy mỗi lần commit (hook pre-commit) và trên GitHub.

## 3. Dựng bộ dữ liệu

```powershell
.venv\Scripts\python eval\xay_du_lieu.py --docx
```

Lệnh đọc tài liệu nguồn trong `eval\nguon\` rồi ghi ra `eval\data\` bản `.txt`, đáp án `.labels.json` và bản `.docx`. Đạt khi dòng cuối là `Tổng theo loại: {...} = 204`. Dựng lại bao nhiêu lần cũng ra đúng từng byte như cũ, và có test kiểm tra điều này.

## 4. Chạy đo

```powershell
$repo   = (Get-Location).Path
$moHinh = (Resolve-Path ..\ViGuard-tai-nguyen\mo-hinh).Path
$commit = git rev-parse --short HEAD
docker run --rm --network none `
  -v "${repo}:/repo:ro" -v "${moHinh}:/models:ro" -v "${repo}\eval\results:/out" `
  -e HF_HUB_OFFLINE=1 -e HF_HUB_CACHE=/models/hf-cache -e VIGUARD_NO_NET=1 -e VIGUARD_COMMIT=$commit `
  -e PYTHONIOENCODING=utf-8 -e PYTHONDONTWRITEBYTECODE=1 `
  --entrypoint python viguard-api:vl18 -X utf8 /repo/eval/chay_danh_gia.py --out /out
```

- `--network none` cắt mạng của container. Kết quả đo vì vậy chứng minh được ViGuard chạy hoàn toàn ngoại tuyến.
- Chạy đầy đủ mất khoảng 5–6 phút. Thêm `--nhanh` vào cuối lệnh để bỏ phần đo thời gian theo độ dài văn bản, còn khoảng 2 phút.
- Trong lúc chạy sẽ thấy dòng cảnh báo `tokenizer ... fix_mistral_regex` và `telemetry`. Có thể bỏ qua: đây là cảnh báo của thư viện, không phải lỗi.
- Đạt khi in ra 5 dòng `<cấu hình>: F2=... che kín=...` và dòng cuối `Đã ghi /out/ket_qua.json`.

## 5. Sinh bảng số liệu

```powershell
.venv\Scripts\python eval\viet_bang.py --out eval\results\bang_so_lieu.md
```

Mở `eval\results\bang_so_lieu.md` trong VS Code (Ctrl+Shift+V để xem dạng bảng). Dùng `--out`, **đừng dùng dấu `>`**: trên Windows PowerShell 5, dấu `>` ghi tệp UTF-16 nên chữ tiếng Việt bị lỗi.

## 6. Đọc kết quả

| Chỉ số | Ý nghĩa | Tốt khi |
|---|---|---|
| **Precision (P)** | Trong những chỗ hệ thống che, bao nhiêu phần trăm che đúng | cao: ít che nhầm |
| **Recall (R)** | Trong những chỗ cần che, bao nhiêu phần trăm được che | cao: ít bỏ sót |
| **F2** | Điểm chung của P và R, coi R nặng gấp đôi vì bỏ sót nguy hiểm hơn | gần 1 |
| **Che kín** | Tỉ lệ thông tin nhạy cảm bị che hết, không lộ ký tự nào. Đây là chỉ số bảo mật chính | gần 100% |
| **Lộ hoàn toàn** | Tỉ lệ thông tin nhạy cảm không bị che chút nào | gần 0% |
| **Che thừa** | Tỉ lệ chữ bình thường bị che nhầm, làm văn bản khó đọc | thấp |
| **KTC 95%** | Khoảng tin cậy. Bộ dữ liệu càng lớn thì khoảng càng hẹp | hẹp |
| Khớp chặt / chồng lấn | Chặt: đúng từng ký tự đầu, cuối và loại. Chồng lấn: cùng loại, trùng một phần | |

Các tệp kết quả:
- `eval\results\bang_so_lieu.md`: 5 bảng, dán vào báo cáo và slide.
- `eval\results\ket_qua.json`: số liệu gốc, có cấu hình máy và mã commit đã đo.
- `eval\results\loi_viguard.json`: từng chỗ bỏ sót và che thừa, dùng để phân tích lỗi.

Kết quả lần đo chính thức và phân tích lỗi: [ket-qua-danh-gia.md](ket-qua-danh-gia.md).

**Chạy lại hai lần phải ra cùng số liệu.** Nếu khác, báo lại ngay, vì như vậy là có gì đó không ổn định.

## 7. Đo trên bộ dữ liệu khác

### 7a. Tập giữ riêng (để đo cải tiến cho khách quan)

Người soạn tập giữ riêng **không xem** `eval\nguon\` và `eval\results\`. Các bước:

1. Đọc [eval/HUONG-DAN-GAN-NHAN.md](../eval/HUONG-DAN-GAN-NHAN.md).
2. Tạo thư mục `eval\nguon_giu_rieng\`. Soạn mỗi tài liệu thành một tệp `.txt` (UTF-8) và đánh dấu ngay trong văn bản:
   - Giá trị tự viết: `⟦HO_TEN|Nguyễn Văn An⟧`, `⟦DIA_CHI|12 Lê Lợi, Quận 1⟧`, `⟦EMAIL|an@congty.vn⟧`
   - Số định danh để máy sinh hợp lệ: `⟦$CCCD#a⟧`, `⟦$SDT#a⟧`, `⟦$SDT#b:cach⟧` (viết cách: 0912 345 678), `⟦$MST#a⟧`, `⟦$STK#a⟧`, `⟦$SO_THE#a⟧`, `⟦$CMND#a⟧`. Cùng khóa (`#a`) thì cùng một số trong tài liệu.
   - Ký tự `⟦` và `⟧` gõ bằng cách chép từ tệp mẫu trong `eval\nguon\`.
3. Dựng rồi đo, ghi kết quả vào thư mục riêng:
   ```powershell
   .venv\Scripts\python eval\xay_du_lieu.py --nguon eval\nguon_giu_rieng --dich eval\data_giu_rieng --docx
   New-Item -ItemType Directory -Force eval\results_giu_rieng | Out-Null
   docker run --rm --network none `
     -v "${repo}:/repo:ro" -v "${moHinh}:/models:ro" -v "${repo}\eval\results_giu_rieng:/out" `
     -e HF_HUB_OFFLINE=1 -e HF_HUB_CACHE=/models/hf-cache -e VIGUARD_NO_NET=1 -e VIGUARD_COMMIT=$commit `
     -e PYTHONIOENCODING=utf-8 -e PYTHONDONTWRITEBYTECODE=1 `
     --entrypoint python viguard-api:vl18 -X utf8 /repo/eval/chay_danh_gia.py --data /repo/eval/data_giu_rieng --out /out --nhanh
   .venv\Scripts\python eval\viet_bang.py --vao eval\results_giu_rieng\ket_qua.json --out eval\results_giu_rieng\bang_so_lieu.md
   ```

### 7b. Tài liệu thật của doanh nghiệp

> ⚠ **Không đưa tài liệu thật vào repo, không commit kết quả đo trên tài liệu thật.** Tệp `loi_viguard.json` chứa nguyên văn những chỗ bị sót, tức là chứa dữ liệu thật.

Để cả tài liệu lẫn kết quả **ngoài repo**, ví dụ trong `..\ViGuard-tai-nguyen\du-lieu-that\`. Dựng dữ liệu bằng `--nguon` và `--dich` trỏ tới thư mục đó. Khi chạy đo, gắn thêm thư mục này vào container ở chế độ chỉ đọc:

```powershell
$that = (Resolve-Path ..\ViGuard-tai-nguyen\du-lieu-that).Path
docker run --rm --network none `
  -v "${repo}:/repo:ro" -v "${moHinh}:/models:ro" -v "${that}\data:/data:ro" -v "${that}\ket-qua:/out" `
  -e HF_HUB_OFFLINE=1 -e HF_HUB_CACHE=/models/hf-cache -e VIGUARD_NO_NET=1 -e PYTHONIOENCODING=utf-8 `
  --entrypoint python viguard-api:vl18 -X utf8 /repo/eval/chay_danh_gia.py --data /data --out /out --nhanh
```

Container không có mạng, nên tài liệu không thể bị gửi ra ngoài trong lúc đo.

## 8. Tổng duyệt giao diện (VL21)

Cần cụm Docker đang chạy (`deploy/README.md`) và 2 tài khoản thử: một quản trị chính sách, một nhân viên. Chạy trong thư mục `web\`, lần đầu chạy `npm ci`:

```powershell
cd web
$env:VG_URL = "http://127.0.0.1:8080"
$env:VG_ADMIN = "quantri";  $env:VG_ADMIN_PASS = Read-Host "Mật khẩu quantri"
$env:VG_STAFF = "nhanvien"; $env:VG_STAFF_PASS = Read-Host "Mật khẩu nhanvien"
$env:VG_DOCX = (Resolve-Path ..\eval\data\01_hop_dong_dich_vu.docx).Path
$env:VG_OUT  = "..\..\ViGuard-tai-nguyen\anh-demo"
node e2e/demo.mjs
```

Kịch bản tự mở Edge, đóng vai quản trị viên thêm nhãn, rồi đóng vai nhân viên che văn bản và che tệp .docx. Nó chụp ảnh từng bước vào `VG_OUT`. Đạt khi in `Kịch bản demo chạy hết, không lỗi`. Khi tổng duyệt thật thì **tắt Wi-Fi** rồi chạy lại.

## 9. Gặp lỗi thường gặp

| Lỗi | Cách xử lý |
|---|---|
| `error during connect` / `docker: command not found` | Mở Docker Desktop, chờ trạng thái "Engine running" |
| `Unable to find image 'viguard-api:vl18'` | Làm bước 1.4 |
| `Repo id must be in the form...` hoặc `couldn't connect to huggingface.co` | Đường dẫn mô hình sai hoặc thiếu `hf-cache`. Kiểm tra `$moHinh`. Nếu chạy bằng Git Bash thì phải thêm `MSYS_NO_PATHCONV=1` trước `docker` |
| `Không có tệp .labels.json nào trong ...` | Chưa làm bước 3, hoặc `--data` trỏ sai thư mục |
| Bảng số liệu bị lỗi font tiếng Việt | Dùng `--out` thay cho dấu `>` (bước 5) |
| Số liệu lệch khi so với lần đo chính thức | Kiểm tra `git status`: có ai sửa `eval\nguon` hoặc engine không. Test `test_dataset_matches_sources` sẽ báo nếu dữ liệu bị sửa tay |

## 10. Nguyên tắc để số liệu đáng tin

1. **Không sửa đáp án cho khớp kết quả.** Chỉ sửa khi nhãn sai so với hướng dẫn gán nhãn, và ghi lý do vào `eval/nhat-ky-nhan.md`.
2. **Không chỉnh engine dựa trên lỗi của bộ đánh giá rồi báo cáo lại trên chính bộ đó.** Cải tiến phải đo trên tập giữ riêng (mục 7a).
3. Ghi kèm mã commit và cấu hình máy. Script đã tự ghi vào `ket_qua.json`.
4. Chạy lại hai lần để chắc kết quả ổn định trước khi đưa vào báo cáo.
