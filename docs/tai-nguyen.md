# Tài nguyên dự án ViGuard

Danh mục thư viện, công cụ, mô hình và dữ liệu cần cho dự án, kèm phiên bản đã kiểm tra, giấy phép và cách lấy.
Cập nhật lần cuối: 05/12/2026.

- **Mô hình và dữ liệu lớn không commit vào repo** (xem [CONTRIBUTING.md](../CONTRIBUTING.md)). Chúng nằm trong thư mục `ViGuard-tai-nguyen/` trên Google Drive của nhóm, hoặc tự tải lại bằng script.
- **Phiên bản thư viện** đã cài thử cùng nhau được ghi trong [`constraints.txt`](../constraints.txt).

## 1. Công cụ cần cài trên máy

| Công cụ | Phiên bản đã dùng | Dùng cho | Ghi chú |
|---|---|---|---|
| Python | 3.11.9 | engine, backend, eval | Đúng 3.11, khớp với `deploy/api.Dockerfile` |
| Node.js / npm | 22.19.0 / 10.9.3 | `web/`, `extension/` | |
| Docker Desktop | 29.9.3 | VL18, CK17 | Windows cần WSL2 |
| Git + Git LFS | Git LFS 3.4.0 | | |
| GitHub CLI (`gh`) | chưa cài | Mở PR từ dòng lệnh | `winget install GitHub.cli` |
| Ollama | chưa cài | CK17: LLM cục bộ dự phòng | Cài ở giai đoạn Chung kết |

## 2. Cài thư viện Python

```bash
python -m venv .venv
.venv/Scripts/activate                    # Linux/macOS: source .venv/bin/activate
pip install -c constraints.txt -e "engine[ner,files,dev]"
pip install -c constraints.txt -r backend/requirements.txt
```

Các thư viện chính:

| Nhóm | Thư viện (phiên bản) | Giấy phép | Việc |
|---|---|---|---|
| API | fastapi 0.115.14, starlette 0.46.2, uvicorn 0.55.0, pydantic 2.14.4 | MIT, BSD | VL05, VL10 |
| Mô hình | gliner 0.2.30, torch 2.15.0, transformers 5.22.2, onnxruntime 1.32.0 | Apache 2.0, BSD, MIT | VL09, CK15 |
| Tệp Office | python-docx 1.2.0, openpyxl 3.1.5, pymupdf 2.2 | MIT, MIT, **AGPL-3.0** | VL14, CK02, CK06 |
| OCR cơ sở, venv riêng | PaddleOCR 3.8.0, PaddleX 3.8.0, PaddlePaddle CPU 3.3.1 | Kiểm tra giấy phép từng gói và model trong bản phân phối; model chính thức đã chọn Apache-2.0 | PDF scan/ảnh; manifest revision/SHA ngoài repo, xem [hướng dẫn](huong-dan-da-dinh-dang.md) |
| Kiểm tra hợp lệ | python-stdnum 2.2 | LGPL | VL07 |
| Dữ liệu giả | faker 40.69.0 | MIT | CK04, CK12 |
| Bảo mật | cryptography 50.0.2 (AES-256-GCM, AES Key Wrap, HMAC), pyjwt 2.15.1 (HS256), argon2-cffi 25.1.0 (Argon2id); đã bỏ passlib, bcrypt theo quyết định M4 | Apache/BSD, MIT, MIT | CK01, CK05, CK09, VL15 |
| CSDL | sqlalchemy 2.1.9, alembic 1.20.1, psycopg 3.3.9 | MIT, MIT, LGPL | VL05 (Q9 đã chốt, đang dùng) |
| Đối chứng | presidio-analyzer 2.2.366, presidio-anonymizer 2.2.366, spacy 3.8.18 | MIT | CK16 |

**Lưu ý:**
- **FastAPI phải ghim 0.115.14.** Bản 0.165 lỗi ngay khi xử lý request (xem [nhật ký](nhat-ky-thay-doi.md), lỗi A4).
- **PyMuPDF dùng lựa chọn miễn phí AGPL-3.0 theo chốt 10/12.** Vẫn cần tuân thủ điều kiện giấy phép khi áp dụng, kể cả bản thi; không mặc định phải mua giấy phép thương mại. Xem [làm rõ giấy phép](de-xuat-da-dinh-dang-20261210.md).

## 3. Thư viện giao diện (khởi tạo ở VL06)

Phiên bản mới nhất trên npm ngày 05/12/2026: vite 8.4.1, react 19.3.1, react-router-dom 7.18.7, tailwindcss 4.3.5 (dùng kèm `@tailwindcss/vite`), typescript 7.0.2, recharts 3.11.3 (biểu đồ cho dashboard CK14).

Sau khi khởi tạo, commit `package-lock.json` để cả nhóm cài cùng phiên bản.

## 4. Mô hình

Tải bằng script, đã ghim revision và đối chiếu SHA-256 với [`scripts/mo_hinh.sha256`](../scripts/mo_hinh.sha256):

```bash
pip install -c constraints.txt huggingface_hub
python scripts/tai_mo_hinh.py --dest ../ViGuard-tai-nguyen/mo-hinh
python scripts/kiem_tra_mo_hinh.py --models ../ViGuard-tai-nguyen/mo-hinh   # chạy thử không cần mạng
```

| Mô hình | Revision | Dung lượng | Giấy phép | Chạy thử không mạng (05/12) | Kết luận |
|---|---|---|---|---|---|
| `urchade/gliner_multi-v2.1` | `443d26d` | 1,1 GB (safetensors) | Apache 2.0 | Nạp 6–14 s, suy luận 0,30 s; bắt đủ tổ chức, họ tên, mã dự án; địa chỉ bị tách 2 đoạn và sót "TP. Hồ Chí Minh" | Ứng viên chính |
| `urchade/gliner_multi_pii-v1` | `1fcf13e` | 1,1 GB (**chỉ có .bin**) | Apache 2.0 | Nạp 5,9 s, suy luận 0,23 s; điểm cao hơn nhưng **bỏ sót toàn bộ địa chỉ** | Cân nhắc. Tệp .bin được GLiNER nạp với `weights_only=True` nên không chạy mã pickle |
| `AITeamUIT/gliner2-pii500k-final-model` | `e152259` | 1,2 GB | Apache 2.0 | **Không nạp được** | **Loại**, trừ khi xin được mã nguồn của tác giả (xem dưới) |
| `NlpHUST/ner-vietnamese-electra-base` | `0292941` | 0,5 GB (safetensors) | **Chưa nêu rõ** | Nạp 1,1 s, suy luận 0,08 s; bắt đủ cả 3 phần địa chỉ, điểm 1,00 | Tốt nhất cho người/địa điểm/tổ chức, nhưng **không ghi giấy phép** (kiểm tra lại 06/12): muốn dùng phải xin tác giả. Phương án thay ở Q13 |
| `undertheseanlp/vietnamese-ner-v1.4.0a2` (thêm 06/12) | `a51e05f` | 0,46 GB (**chỉ có .bin**) | Apache 2.0 (cả thư viện underthesea) | Nạp 0,3 s, suy luận 0,06 s trên 6 câu; gần bằng NlpHUST nhưng thực thể bị vỡ mảnh do tách từ con, yếu với văn bản không dấu | Ứng viên thay NlpHUST ở CK07 (Q13). Tệp .bin được transformers 5 nạp với `weights_only=True` |
| `OpenMed/OpenMed-PII-Vietnamese-SuperClinical-Base-184M-v1` (thêm 11/12) | `7960bf5` | 0,74 GB (safetensors) | Apache 2.0 (thẻ mô hình); **giấy phép dữ liệu huấn luyện AI4Privacy, Nemotron-PII chưa kiểm** | Nạp được không mạng, 76 nhãn BIO (54 loại). F1 0,734 là số tác giả tự báo trên tập tổng hợp. Đã đo thăm dò ở lớp 2 (VL03 và tài liệu thật, xem nhật ký 11/12) | **Nguồn 3 của kiến trúc nhận diện lai (Q17), mô hình bắt buộc của đường chạy mặc định từ CK07f (11/12):** `VIGUARD_SECOND_DETECTOR_PATH` phải trỏ tới thư mục này, thiếu thì backend dừng khởi động (đường dự phòng không cần: `VIGUARD_HYBRID=0`); `docker-compose.yml` gắn sẵn `/models/openmed-pii-vi`. Nhãn ánh xạ sang mã ViGuard (`second_detector.py`). Lớp 2 cũ (chỉ gợi ý) đã gỡ khỏi sản phẩm; xem [phương án](phuong-an-lai-openmed-gliner.md). Bản Small-44M chưa kiểm |
| `microsoft/mdeberta-v3-base` | `a048466` | 4 MB (chỉ tokenizer, config) | MIT | | Bắt buộc phải có để GLiNER chạy không mạng |

Kết quả trên chỉ là chạy thử trên **một câu**, chưa phải đánh giá. Việc chọn mô hình vẫn làm ở VL01 trên 10 tài liệu mẫu.

**Vì sao cần `hf-cache/`.** GLiNER đa ngôn ngữ đọc tokenizer và cấu hình bộ mã hóa theo tên `microsoft/mdeberta-v3-base` trên Hugging Face. Nếu thiếu thư mục này, máy demo không có mạng sẽ báo lỗi `OSError: We couldn't connect to 'https://huggingface.co'`. Khi chạy, đặt:

```bash
HF_HUB_CACHE=<thư mục mo-hinh>/hf-cache
HF_HUB_OFFLINE=1
```

Script tải tự tạo tệp `refs/main` trong cache, vì ở chế độ không mạng thư viện tra theo tệp này.

**Vì sao loại mô hình GLiNER2 của AITeamUIT.** Checkpoint có thêm 2 tham số (`span_scorer.null_bias`, `span_scorer.u_null`, tương ứng cấu hình `null_score: true`). Không có phiên bản `gliner2` nào trên PyPI (2.0.0–2.2.0), kể cả nhánh `main` trên GitHub (commit `5be8052`), có tham số này. Như vậy mô hình được huấn luyện bằng một bản GLiNER2 tự sửa, chưa công bố. Nạp bỏ qua các tham số thừa (`strict=False`) sẽ cho kết quả sai, nên không dùng cách đó.

**Cảnh báo gặp khi chạy:** transformers 5.22 in ra "tokenizer ... with an incorrect regex pattern ... fix_mistral_regex" khi nạp tokenizer mdeberta. mdeberta không phải mô hình Mistral nên nhiều khả năng đây là cảnh báo nhầm. TV1 cần kiểm tra tokenizer cắt từ tiếng Việt đúng không ở VL01.

## 5. Dữ liệu tham khảo

| Tài nguyên | Nguồn | Giấy phép | Việc | Trạng thái |
|---|---|---|---|---|
| Danh mục 34 tỉnh, 3.321 xã/phường (sau sắp xếp 2025) | [ThangLeQuoc/vietnamese-provinces-database](https://github.com/ThangLeQuoc/vietnamese-provinces-database), tệp `json/full_json_generated_data_vn_units.json`, commit `8b78ba5` | MIT | CK07 | Đã tải |
| Danh mục tên cũ (63 tỉnh, quận/huyện trước 2025) | Chưa chọn. [daohoangson/dvhcvn](https://github.com/daohoangson/dvhcvn) có dữ liệu cũ nhưng dùng giấy phép GPL-3.0 | | CK07 | **Cần chọn nguồn** |
| Từ điển họ người Việt (75 họ, gồm họ ghép) | Nhóm tự soạn | | CK07 | Đã soạn, chưa đầy đủ |
| 63 mã tỉnh trên CCCD | Thông tư 07/2016/TT-BCA, Phụ lục 1 | | VL07 | **Đã đối chiếu đủ 63 mã (07/12)**, xem `docs/doi-chieu-ma-tinh-cccd.md` |

## 6. Tài nguyên cho giai đoạn Chung kết (chưa tải)

| Tài nguyên | Cách lấy | Dung lượng | Việc |
|---|---|---|---|
| spaCy `en_core_web_lg` (Presidio cấu hình mặc định cần) | `python -m spacy download en_core_web_lg` | khoảng 400 MB | CK16 |
| LLM nhỏ chạy qua Ollama | Cài Ollama rồi `ollama pull <mô hình>`; chọn mô hình ở CK17 | 1–5 GB | CK17 |
| Docker image `postgres:16`, `python:3.11-slim` | `docker pull`; lưu `docker save` nếu máy demo không có mạng lúc build | khoảng 600 MB | VL18 |
| PhoNER_COVID19 | Kiểm tra điều khoản sử dụng trước (báo cáo Mục 3.8.4) | | Sau cuộc thi |
