# Kế hoạch gán nhãn tập tài liệu tự thu thập

> Soạn 10/12/2026 cho trưởng nhóm (người thu thập và gán nhãn). Trạng thái: **đề xuất, chờ chốt mục 2**. Chưa có tài liệu hay nhãn nào được xử lý theo kế hoạch này.
> Liên quan: [`eval/HUONG-DAN-GAN-NHAN.md`](../eval/HUONG-DAN-GAN-NHAN.md) (quy tắc gán), [`ke-hoach-cai-tien-khong-dung-trong-so.md`](ke-hoach-cai-tien-khong-dung-trong-so.md) (mục 3–4), [`kiem-dinh-thong-ke.md`](kiem-dinh-thong-ke.md), [`khung-tap-giu-rieng.md`](khung-tap-giu-rieng.md).

## 1. Mục tiêu và phạm vi

- **Mục tiêu:** có bộ đáp án (gold) đáng tin cho khoảng 30 tài liệu tự thu thập, để (a) chỉnh luật W1–W3/P trên một phần, (b) đo một lần trên phần còn lại và báo cáo số có khoảng tin cậy. Đây là cách trả lời nghi ngờ rằng VL03 (12 tài liệu giả) cho số quá đẹp.
- **Phạm vi nhãn:** 14 mã trong hướng dẫn gán nhãn: `HO_TEN`, `TO_CHUC`, `DIA_CHI`, `EMAIL`, `SDT`, `CCCD`, `CMND`, `MST`, `STK`, `SO_THE`, `HO_CHIEU`, `BHXH`, `BHYT`, `MA_DU_AN`. Ngày sinh, số tiền, biển số xe, số hợp đồng, mã đơn hàng, chức danh: không gán.
- **Ngoài kế hoạch này:** huấn luyện lại mô hình (đo hiện tại không huấn luyện), tập giữ riêng 20 tài liệu giả trong `eval/giu_rieng/` (đã có quy trình riêng).

## 2. Quyết định cần trưởng nhóm chốt

Làm xong mục này trước khi gán tài liệu đầu tiên, vì cả hai đều khó đổi về sau.

### 2.1 Cách chia 30 tài liệu

| Phương án | Phát triển / Kiểm thử khóa | Ưu | Nhược |
|---|---|---|---|
| **A (đề xuất)** | 10 / 20 | Tập kiểm thử đủ lớn để khoảng tin cậy không quá rộng; 10 tài liệu đủ để thấy lỗi lặp lại và chỉnh W1–W3 | Ít tài liệu để thử luật, dễ chỉnh quá khớp 10 tài liệu đó |
| B | 15 / 15 | Cân bằng | KTC trên tập kiểm thử rộng hơn A rõ rệt |
| C | 8 / 22 | Tối đa sức mạnh thống kê khi đo | Chỉ 8 tài liệu để quan sát lỗi, có thể không thấy hết dạng lỗi |

Quy tắc chung cho mọi phương án: chia **theo nhóm nguồn**, không theo tệp. Bản Word và PDF của cùng văn bản, hoặc các văn bản cùng mẫu của một doanh nghiệp, phải vào cùng một tập. Chia ngẫu nhiên có hạt giống cố định, ghi hạt giống, **chia trước khi xem bất kỳ dự đoán nào**. Nếu số nhóm nguồn thực tế ít hơn nhiều so với 30, chia theo nhóm và chấp nhận tỉ lệ lệch, ghi rõ.

Với 20 tài liệu kiểm thử, KTC sẽ rộng và nhiều loại thực thể sẽ có rất ít mẫu (xem mục 6). Không nên kết luận "đạt" cho loại có dưới khoảng 10 thực thể.

### 2.2 Cách đánh dấu nhãn trong Word

**Đã chốt 10/12: comment Word.** Bảng dưới giữ lại để đối chiếu các cách đã cân nhắc.

| Cách | Ưu | Nhược |
|---|---|---|
| **Comment Word, nội dung comment là mã nhãn (đề xuất)** | Đọc và đánh dấu ngay tại chỗ, không đối chiếu số; vị trí lấy từ vùng bôi đen | Cần script đọc `comments.xml` và quy ra vị trí ký tự; hộp chữ, bảng, chú thích phải trích đúng như bộ trích của notebook |
| Đánh số 1, 2, 3 trong văn bản, ghi nhãn ở cuối | Không cần công cụ phức tạp | Dễ nhầm số; mỗi lần xuất hiện của cùng một giá trị phải đánh số lại; khó kiểm tra |
| Gõ `⟦LOẠI\|giá trị⟧` vào bản văn bản thuần | Chính xác nhất, cú pháp đã có sẵn | Phải làm trên bản `.txt` trích ra, không làm trên Word gốc; bảng khó đọc |

Điều kiện kỹ thuật chung: bộ chấm đọc `.labels.json` với `start`, `end`, `type`, `text`, vị trí tính trên **đúng văn bản đã trích** và khớp `text_sha256` (xem `reviewed_gold` trong `eval/notebook_worker.py`). Vì vậy phải **trích văn bản trước, đóng băng bộ trích, rồi mới gán**. Đổi bộ trích sau đó làm hỏng toàn bộ nhãn.

## 3. Nguyên tắc bắt buộc

1. **Gán trước khi xem dự đoán.** Không chạy ViGuard, GLiNER hay regex trên tài liệu đang gán. Ghi `gold_exposure = before_predictions`.
2. **Gán đủ, không gán dở.** Mọi thực thể thuộc 14 loại, ở mọi lần xuất hiện. Nhãn thiếu làm Precision thấp giả; ít tài liệu gán đủ tốt hơn nhiều tài liệu gán dở.
3. **Chỉ lấy phần giá trị.** Không lấy "SĐT:", "Địa chỉ:", danh xưng, dấu câu cuối.
4. **Tài liệu không có thực thể** vẫn nhận nhãn rỗng đã duyệt (`reviewed: true`, `entities: []`). Chúng đo mức che thừa.
5. **Không sửa quy tắc giữa chừng.** Gặp ca khó thì ghi vào sổ ca khó (mục 5), áp dụng thống nhất cho cả 30 tài liệu ở lượt rà soát, không đổi cách gán từng tài liệu.
6. **Sau khi đã chạy đo**, chỉ sửa nhãn khi nhãn sai so với hướng dẫn, và ghi vào `eval/nhat-ky-nhan.md` kèm lý do.
7. **Không sửa luật theo lỗi của tập kiểm thử.** Tập này chỉ đo một lần, sau khi chốt mã và ngưỡng.

## 4. Quy trình

| Bước | Việc | Đầu ra | Ai |
|---|---|---|---|
| 0 | Kiểm kê: lập bảng theo dõi (mã tài liệu, nguồn, quyền dùng, định dạng, có PII thật hay không, nhóm nguồn, ngày lập) | Bảng theo dõi, **lưu ngoài repo** | Trưởng nhóm |
| 1 | Loại trùng và gần trùng, gom nhóm nguồn, chia phát triển/kiểm thử theo mục 2.1 | Danh sách chia tập và hạt giống, khóa ngay | Trưởng nhóm (Claude viết script chia) |
| 2 | Trích văn bản bằng bộ trích của notebook, đóng băng, tính SHA-256 | Văn bản trích + `gold_template/*.labels.json` | Trưởng nhóm chạy notebook |
| 3 | Gán nhãn từng tài liệu theo mục 2.2, lần lượt tập phát triển rồi kiểm thử | Bản Word có comment, hoặc nhãn thô | Trưởng nhóm |
| 4 | Tự rà soát: kiểm tra tự động (vị trí khớp văn bản, không trùng, đúng mã) và rà lại bằng mắt theo danh sách kiểm ở mục 5 | Báo cáo kiểm tra; nhãn sửa | Claude viết kiểm tra, trưởng nhóm sửa |
| 5 | **Người thứ hai gán độc lập** 20–30% tài liệu (6–9 tài liệu, lấy từ cả hai tập), không xem nhãn của trưởng nhóm | Nhãn lần hai; độ đồng thuận (mục 6) | Người thứ hai |
| 6 | Giải quyết bất đồng theo hướng dẫn, ghi mọi thay đổi | `eval/nhat-ky-nhan.md` cập nhật | Trưởng nhóm |
| 7 | Chốt và khóa: đặt `reviewed: true`, ghi SHA-256 của từng tệp nhãn và của danh sách chia tập; ghi người gán, thời điểm, `gold_exposure` | Bộ gold khóa | Trưởng nhóm |
| 8 | Chỉ sau bước 7 mới chạy dự đoán. Phát triển: xem lỗi và chỉnh luật. Kiểm thử: đo **một lần** sau khi chốt commit | Kết quả theo `kiem-dinh-thong-ke.md` | Trưởng nhóm chạy, Claude hỗ trợ đọc |

Nếu thiếu người thứ hai, bước 5 vẫn nên giữ ở mức tối thiểu (khoảng 5 tài liệu) hoặc ghi rõ trong báo cáo là "chưa có độ đồng thuận giữa hai người gán".

## 5. Ca khó và danh sách kiểm

**Sổ ca khó:** một bảng đơn giản (mã tài liệu, đoạn, nghi vấn, quyết định, căn cứ trong hướng dẫn). Quyết định một lần, áp dụng cho mọi tài liệu.

Các ca thường gặp, đối chiếu hướng dẫn gán nhãn trước khi quyết định:

| Ca | Cách xử lý theo hướng dẫn hiện hành |
|---|---|
| Tên gọi ngắn ("chị Mai") | `HO_TEN` chỉ phủ phần tên, không phủ danh xưng |
| Tên không dấu, tên IN HOA | Vẫn là `HO_TEN` |
| "Bên A", "Party B", "người lao động" | Không gán |
| Ngân hàng chỉ là nơi mở tài khoản | Không gán `TO_CHUC` |
| Cơ quan nhà nước (UBND, Sở, Tòa án) | Không gán |
| "Ký tại Hà Nội" | Không gán `DIA_CHI` |
| Địa chỉ liền mạch có "Việt Nam" cuối | Lấy trọn một thực thể |
| SĐT tổng đài hoặc số bàn của tổ chức | Không gán |
| Số 12 số ghi là mã BHXH | Gán `CCCD` |
| Giá trị trong bảng, hộp chữ, header/footer, chú thích | Vẫn gán nếu thuộc loại trong phạm vi; kiểm tra bộ trích có lấy vùng đó, nếu không thì ghi cảnh báo |

Gặp trường hợp chưa có trong hướng dẫn: ghi sổ ca khó, đề xuất bổ sung hướng dẫn, **không tự đoán rồi gán khác nhau giữa các tài liệu**.

**Danh sách kiểm trước khi khóa một tài liệu:**
- Mọi lần xuất hiện của cùng một giá trị đều có nhãn.
- Mỗi vùng nhãn chỉ chứa giá trị, không dính nhãn đứng trước hay danh xưng.
- Tên mỗi nhân vật được rà ở các dạng nhắc lại (đầy đủ, ngắn, IN HOA, không dấu).
- Header, footer, bảng, hộp chữ, chú thích đã được rà.
- Số định danh (CCCD, MST, STK...) được đối chiếu đủ chữ số, không sót hoặc thừa ký tự.
- Tài liệu không có thực thể nào được xác nhận là âm tính, không phải chưa gán.

## 6. Chất lượng nhãn và giới hạn thống kê

- **Độ đồng thuận:** trên tài liệu có hai người gán, tính F1 giữa hai bộ nhãn (khớp chặt vị trí và loại) và tách riêng theo loại; liệt kê mọi bất đồng. Dùng làm chỉ số chất lượng nhãn, không dùng làm chỉ số của hệ thống.
- **Số mẫu theo loại:** sau khi gán xong, lập bảng số thực thể mỗi loại trên từng tập. Loại có ít hơn khoảng 10 thực thể trên tập kiểm thử chỉ báo cáo số đếm kèm cảnh báo, không kết luận. Tham khảo `khung-tap-giu-rieng.md`: mục tiêu khoảng 30 thực thể mỗi loại để cận dưới KTC Wilson khoảng 0,89 khi Recall bằng 1; với 20 tài liệu thực tế nhiều loại sẽ không đạt mức này.
- **Không độc lập:** thực thể trong cùng một tài liệu không độc lập, nên KTC chính là bootstrap theo tài liệu. Tài liệu cùng nguồn đã gom cùng tập; nếu vẫn cùng một doanh nghiệp, ghi rõ giới hạn "một vài nguồn".
- **Không tạo số liệu thay:** chưa có độ đồng thuận thì không ghi là có; chưa có người thứ hai thì ghi "một người gán".

## 7. Lưu trữ và bảo mật

- Tài liệu và nhãn của tài liệu có PII thật: **ngoài repo**, không commit, không đưa vào log. Chỉ thay giá trị giữ cấu trúc nếu phải đưa lên Colab.
- Trong repo chỉ lưu: quy tắc, bảng số đếm tổng hợp, SHA-256 của tệp nhãn và danh sách chia tập (không chứa nội dung).
- Agent (Claude/Codex) **không đọc tài liệu thực, nhãn của chúng hay output chứa tài liệu**. Công cụ do agent viết chỉ được thử trên dữ liệu giả sinh trong RAM.
- Ghi nguồn và quyền sử dụng của từng tài liệu trong bảng theo dõi (thể lệ Điều 10 về bản quyền).

## 8. Công cụ cần viết

Mỗi công cụ chỉ dùng dữ liệu giả để thử.

| Công cụ | Việc | Trạng thái |
|---|---|---|
| `eval/comment_sang_nhan.py` | Đọc comment Word (`comments.xml`, vùng `commentRangeStart/End`), quy ra `start`, `end` trên văn bản đã trích bằng đúng bộ trích của notebook (`read_docx`), sinh `{id}.labels.json`. Báo lỗi khi comment sai mã, vùng vắt qua nhiều đoạn, nhãn chồng nhau hoặc chữ không khớp manifest; cảnh báo giá trị lặp chưa gán. Ghép tệp với ID `R001...` qua `--manifest` bằng hash chữ; tài liệu âm tính khai bằng `--am-tinh` | **Đã viết 10/12**, 9 test trên tệp giả |
| `chia_tap.py` | Chia theo nhóm nguồn với hạt giống cố định, xuất danh sách và hash | Chưa viết, chờ chốt 2.1 |
| `kiem_tra_nhan.py` | Thống kê số thực thể theo loại và tập; đối chiếu hai người gán (F1, danh sách bất đồng). Phần kiểm tra vị trí, trùng, mã hợp lệ đã nằm trong `comment_sang_nhan.py` | Chưa viết |

**Cách dùng `comment_sang_nhan.py`:** (1) người gán thêm comment trên bản sao `.docx`, chỉ ghi mã nhãn; (2) trưởng nhóm chạy notebook trên **tệp gốc chưa gán** để có `input_manifest.json`; (3) chạy script với thư mục các bản đã gán và `--manifest`; (4) sửa theo lỗi và cảnh báo, chạy lại; (5) khi rà soát xong, chạy với `--da-duyet` để ghi `reviewed: true`. Chữ để tính vị trí là chữ của tệp sau khi **bỏ các comment nhãn**, vì comment cũng là chữ và sẽ làm lệch hash. Giới hạn: chỉ nhận `.docx`; PDF, XLSX, DOC cần cách gán khác.

## 9. Lịch đề xuất

Phụ thuộc tiến độ thu thập và thời gian của trưởng nhóm. Con số giờ là **ước tính**, chưa đo; nên gán thử 2–3 tài liệu để lấy tốc độ thực rồi nhân lên.

| Khi | Việc |
|---|---|
| 10–11/12 | Chốt mục 2; kiểm kê và chia tập (bước 0–1) |
| 11–13/12 | Viết công cụ mục 8 trên dữ liệu giả; trích văn bản (bước 2); gán thử 2–3 tài liệu để lấy tốc độ |
| 13–16/12 | Gán tập phát triển (cần sớm để chỉnh W2, W3) |
| 14–19/12 | Gán tập kiểm thử; người thứ hai gán phần chồng (bước 5) |
| 19–20/12 | Giải quyết bất đồng, rà soát, khóa gold (bước 6–7) |
| 21–23/12 | Chốt commit, đo tập kiểm thử một lần (bước 8), ghi kết quả |

Nếu thiếu thời gian, thứ tự cắt: giảm tập kiểm thử xuống số tài liệu đã gán **đủ** (không gán dở), giảm phần người thứ hai, không bỏ việc khóa tập kiểm thử.

## 10. Rủi ro

| # | Rủi ro | Cách giảm |
|---|---|---|
| 1 | Tập kiểm thử bị lộ vì xem lỗi rồi chỉnh luật | Khóa danh sách chia tập và hash nhãn trước khi viết luật; chỉ xem lỗi tập phát triển |
| 2 | Nhãn không đồng nhất giữa các tài liệu | Sổ ca khó; rà soát thống nhất một lượt cuối |
| 3 | Bộ trích đổi khiến nhãn lệch vị trí | Đóng băng bộ trích trước khi gán; kiểm hash khi nạp |
| 4 | Ít nguồn khác nhau, kết quả chỉ đúng cho một vài doanh nghiệp | Gom nhóm nguồn, ghi rõ giới hạn |
| 5 | Một người gán, thiên lệch cá nhân | Người thứ hai gán độc lập phần chồng; nếu không có thì ghi giới hạn |
| 6 | Gán chậm hơn dự kiến | Gán thử lấy tốc độ; thứ tự cắt ở mục 9 |
| 7 | PII thật rò vào repo hoặc log | Mục 7; hook pre-commit không thay thế việc kiểm tra thủ công |

## 11. Tiêu chí hoàn thành

- Danh sách chia tập, hạt giống và hash đã khóa trước khi chạy dự đoán.
- Mọi tài liệu có nhãn `reviewed: true` và `text_sha256` khớp văn bản đã trích.
- Có bảng số thực thể theo loại và theo tập, ghi rõ loại thiếu mẫu.
- Có độ đồng thuận trên phần chồng, hoặc ghi rõ là chưa có.
- Sổ ca khó và `eval/nhat-ky-nhan.md` đã cập nhật.
- Chưa có số P/R/F1/F2 nào được công bố trước khi các mục trên xong.

## 12. Còn chờ trưởng nhóm chốt

1. Phương án chia tập (2.1) và tiêu chí đạt cho từng việc (đã nêu ở mục 4 của `ke-hoach-cai-tien-khong-dung-trong-so.md`).
2. ~~Cách đánh dấu nhãn (2.2)~~ Đã chốt comment Word; script đã viết (mục 8).
3. Có người thứ hai gán phần chồng hay không, và là ai.
4. Số tài liệu thật sự sẽ thu thập (30 là ước lượng) và quyền dùng từng nguồn.
