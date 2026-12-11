# Q17 · Nhận diện lai: OpenMed + GLiNER + bộ luật ViGuard

**Trạng thái:** trưởng nhóm **chốt kiến trúc ngày 11/12/2026** và quyết định **triển khai hoàn toàn**: kiến trúc lai thay luồng nhận diện hiện tại (lớp 1 tự che + lớp 2 gợi ý) và trở thành đường chạy chính của sản phẩm. **Đang chuẩn bị, chưa viết mã.** Mã hiện tại (commit `0c71564`) vẫn chạy kiến trúc cũ; các số đã báo cáo là của kiến trúc cũ và không đổi. Những điểm còn chờ chốt nằm ở mục 11.

Sơ đồ: [`docs/so-do/`](so-do/README.md) (5 sơ đồ có tiền tố `lai-`; sơ đồ kiến trúc cũ chuyển vào `docs/so-do/truoc-q17/`). Kế hoạch: việc CK07a–CK07g trong [kế hoạch triển khai](ke-hoach-trien-khai.md).

---

## 1. Vì sao đổi

Thầy góp ý Hướng 3: phát hiện cái mô hình AI bỏ sót. Lớp 2 (OpenMed) đã làm việc này ở mức gợi ý, và số đo thăm dò cho thấy:

| | ViGuard hiện tại | Thêm OpenMed, chấp nhận hết gợi ý |
|---|---|---|
| Tài liệu thật: lộ hoàn toàn | 6,3% | 0,5% (p Holm 0,007) |
| Tài liệu thật: định danh trực tiếp lộ, không xét loại | 12,2% (25/205) | 1,5% (3/205) |
| Tài liệu thật: F2 khớp chặt | 0,706 | 0,655 |
| Tài liệu thật: gợi ý mỗi tài liệu, tỉ lệ chạm đáp án | — | 11; 17,3% |
| Bộ giả VL03: F2 khớp chặt | 0,914 | 0,913 |
| VL03 có lọc luật (`filter_suspects`): tỉ lệ chạm đáp án | 29,8% (không lọc) | 35,7%, mất 4/14 gợi ý đúng |

Đọc từ các số này:

- **Hai mô hình bù nhau ở mức che, không bù ở độ chính xác.** Lộ hoàn toàn giảm mạnh nhưng phần lớn gợi ý của OpenMed là báo nhầm.
- **Vì sao F2 giảm.** Tỉ lệ 17,3% và 29,8% đo **lỏng**: gợi ý chỉ cần chạm đáp án ở một ký tự, không xét loại (`eval/do_bo_do_thu_hai.py`). F2 đo **chặt**: phải đúng ranh giới và đúng loại. Vì F2 = 5TP/(5TP+4FN+FP), mỗi khoảng thêm vào cộng 1 vào mẫu số và chỉ cộng 5 vào tử số khi đúng. Do đó thêm một khoảng chỉ làm F2 tăng khi **độ chính xác chặt của phần thêm lớn hơn F2/5**: khoảng 14% trên dữ liệu thật, khoảng 18% trên VL03. Ngoài ra `accept_suspects` thay thực thể đã khớp đúng bằng gợi ý lệch biên, làm mất TP.
- **Điểm yếu trùng nhau ở họ tên.** OpenMed tự báo F1 phần tên khoảng 0,64. GLiNER cho điểm thấp (khoảng 0,35) với tên IN HOA trong văn bản dài. Chỗ OpenMed mạnh (SĐT 0,98, email 0,94) thì luật đã mạnh. Khoảng bù thật nằm ở định dạng lạ, văn bản không dấu (lộ hoàn toàn 10,8% → 2,5% trên VL03 không dấu) và tên mà GLiNER thấy nhưng cho điểm dưới ngưỡng.
- **Luật kiểm được số, không kiểm được chữ.** Luhn, MST, CCCD, ngày, email kiểm được. Với tên, địa chỉ, tổ chức, luật chỉ dựa vào chữ viết hoa và từ khóa, nên lọc yếu.

## 2. Các phương án đã cân nhắc

| | Cách làm | Ưu | Nhược |
|---|---|---|---|
| a. Giữ nguyên lớp 2 (hiện trạng) | OpenMed chỉ gợi ý, người duyệt quyết | Không đổi số, không rủi ro | Khoảng 11 gợi ý mỗi tài liệu; bỏ phí chỗ hai mô hình cùng thấy |
| b. Gộp rồi lọc, tự che hết (H của prompt v2) | Hợp hai mô hình, luật lọc, phần còn lại tự che | Lộ thấp nhất | F2 giảm, che thừa tăng, bản che kém hữu ích cho AI (trái ý H1 của thầy) |
| **c. Gom ở Fusion, luật chấm và chọn, định tuyến (đã chốt, triển khai hoàn toàn)** | Fusion chỉ gom; bộ luật chọn kết quả tốt hơn; chỗ có căn cứ thì tự che, còn lại người duyệt | Giữ đường tự che cũ; thêm tự che có căn cứ (kiểm hợp lệ, đồng thuận); phần chưa chắc cho người | Sửa engine ở nhiều chỗ; chưa có số đo |

## 3. Kiến trúc đã chốt

```
              ┌─ Nguồn 1 · Luật và regex (kiểm hợp lệ) ─┐
Văn bản NFC ──┼─ Nguồn 2 · GLiNER (cả ứng viên dưới ngưỡng) ┼─→ Fusion ─→ Bộ luật ViGuard ─→ Định tuyến ─┬─ tự che ────────┐
              └─ Nguồn 3 · OpenMed ─────────────────────┘   gom cụm    chấm, chọn,          ├─ tự che + cờ ───┼─→ Người duyệt ─→ Che, xuất,
   Nhãn phòng ban ──→ (luật, GLiNER)                           ghi nguồn  quét bổ sung        └─ cần duyệt ─────┘                  kiểm tra rò rỉ
```

| Thành phần | Việc | Hiện có hay mới |
|---|---|---|
| Nguồn 1 · Luật và regex (`detect.py`, `validators.py`, `labeled_ids.py`, `address.py`, `org.py`) | Định danh số có kiểm hợp lệ, giấy tờ theo nhãn, địa chỉ, tổ chức | Có, giữ nguyên |
| Nguồn 2 · GLiNER (`ner.py`) | Họ tên, tổ chức, địa chỉ, nhãn riêng | Có. **Mới:** trả thêm ứng viên dưới ngưỡng (đề xuất từ 0,30), gắn nhãn "dưới ngưỡng", không tự che khi đứng một mình |
| Nguồn 3 · OpenMed (`second_detector.py`, Base-184M) | 54 loại ánh xạ sang mã ViGuard | Có (lớp 2). **Đổi vai trò:** đưa mọi dự đoán vào Fusion, không chỉ phần chưa che |
| Nhãn phòng ban (`custom.py`, chính sách) | Từ khóa, regex RE2, tên nhãn cho GLiNER | Có. OpenMed không nhận nhãn riêng |
| Fusion (dự kiến `fusion.py`) | Gom cụm chồng nhau, bỏ trùng y hệt, ghi nguồn, cờ "hai mô hình cùng thấy" | **Mới.** Không loại phương án nào |
| Bộ luật ViGuard | Kiểm hợp lệ, ngữ cảnh, sửa biên, chọn trong cụm (mục 4), quét bổ sung, W1/W2 | Phần lớn có. **Mới:** bước chọn trong cụm có kết quả của hai mô hình |
| Định tuyến | Quyết định tự che, tự che + cờ, hay cần duyệt (mục 5) | **Mới** |
| Người duyệt (web) | Xem nguồn của từng mục; khung "Cần bạn xem lại" | Có khung lớp 2; **đổi:** thêm nguồn, cờ |
| Che, xuất, lan che, kiểm tra rò rỉ (`docx_mask.py`, `propagate.py`, `document.py`) | Che một chiều; còn rò rỉ thì từ chối 422 | Có (`0c71564`), giữ nguyên |

## 4. Fusion và chọn kết quả

**Fusion chỉ gom, bộ luật mới chọn.** Có hai lý do:

1. Điểm tin cậy hai mô hình **khác thang**: GLiNER chấm cả cụm, OpenMed trung bình theo mảnh từ. "Chọn bên điểm cao hơn" ở Fusion là chọn sai cách.
2. Tiêu chí "tốt hơn" cần luật: kiểm hợp lệ, ranh giới từ, nhãn trường. Chọn trước luật có thể bỏ mất đúng phương án luật sẽ chọn. Mục IV.3 của prompt v2 cũng ghi "không loại sớm ứng viên… xử lý chồng lấn cuối sau hiệu chỉnh".

**Bốn trường hợp khi cả hai mô hình cùng ra kết quả** (ví dụ là dữ liệu giả):

| Trường hợp | Ví dụ | Xử lý |
|---|---|---|
| 1. Trùng y hệt (cùng vị trí, cùng loại) | Cả hai ra "Trần Thị Mai" là họ tên | Fusion gộp thành một, ghi "cả hai cùng thấy". Tự che |
| 2. Cùng loại, lệch ranh giới | GLiNER "NGUYỄN VĂN AN" (0,35, dưới ngưỡng); OpenMed "GUYỄN VĂN AN" (mất chữ đầu) | Luật chọn khoảng đúng đầu, cuối từ (GLiNER). Hai mô hình cùng thấy nên tự che |
| 3. Cùng chỗ, khác loại | GLiNER "Sao Mai" là tổ chức; OpenMed là họ tên | Ký tự che như nhau, chỉ đổi nhãn và F2. "Công ty", "TNHH" → tổ chức; "Ông", "Họ và tên:" → họ tên |
| 4. Chồng một phần, khác loại | Địa chỉ của OpenMed nuốt cả mã số thuế phía sau | Cắt số định danh ra khỏi địa chỉ (như `_carve_identifiers` đang làm cho regex) |

**Thứ tự tiêu chí chọn** (xét lần lượt, tiêu chí đầu tiên quyết được thì dừng):

1. Khoảng **qua kiểm tra hợp lệ** (Luhn, MST, CCCD, SĐT, email) thắng.
2. Ranh giới **cả hai mô hình cùng chọn** thắng.
3. **Ranh giới sạch**: đúng đầu và cuối từ, không dính danh xưng hay vai trò ("Ông", "Bên A"), không vắt dòng.
4. **Nhãn trường đứng trước** ("Họ và tên:", "Địa chỉ:", "MST:") quyết định loại.
5. **Ưu tiên nguồn theo loại** (ví dụ tổ chức, địa chỉ → GLiNER; ngày sinh → OpenMed). Chốt trên tập phát triển trước khi đo.
6. Không quyết được: **che phủ cả hai khoảng và gắn cờ** cho người duyệt.

**Ghi chú khi hiện thực:**

- Điểm tin cậy chỉ dùng để phân xử giữa các kết quả của **cùng một mô hình**. Muốn so giữa hai mô hình phải hiệu chỉnh trên dữ liệu có nhãn; VL03 (204 thực thể) quá nhỏ.
- **Không dùng lại nguyên** `detect._resolve_overlaps` cho cụm có hai mô hình: hàm này ưu tiên regex, rồi **khoảng dài hơn**, rồi mới xét ngữ cảnh và điểm. Khoảng dài nhưng lệch biên của OpenMed sẽ thắng khoảng đúng của GLiNER. Luồng cũ giữ hàm này.
- `EntitySource` hiện chỉ có REGEX/NER: cần thêm nguồn GLiNER/OpenMed (hoặc trường danh sách nguồn) để ghi nguồn và đo đóng góp.
- Trùng bên trong từng mô hình (cắt đoạn gối đầu) đã xử lý trong mỗi mô hình; Fusion chỉ lo trùng giữa các nguồn.

## 5. Định tuyến

| Điều kiện | Kết quả |
|---|---|
| Luật và kiểm hợp lệ bắt được | Tự che (như hiện tại) |
| GLiNER đạt ngưỡng hiện tại (0,50 / 0,50 / 0,45) | Tự che (như hiện tại) |
| OpenMed thấy loại số và qua kiểm hợp lệ (SĐT, email, số thẻ, MST, CCCD, STK) | Tự che |
| Hai mô hình cùng thấy một chỗ, kể cả khi GLiNER dưới ngưỡng | Tự che, ghi "đồng thuận" |
| Xung đột ranh giới hoặc loại không quyết được | Che phủ cả hai, gắn cờ, người duyệt xem trước |
| Chỉ một mô hình thấy, loại chữ (họ tên, địa chỉ, tổ chức), không qua kiểm | Cần người duyệt, chưa che (như lớp 2 hiện nay) |

Hệ quả cần kiểm chứng: xét theo ký tự, phần được tự che của bản mới **chứa** phần tự che của bản hiện tại (hai dòng đầu giữ nguyên; các dòng sau chỉ thêm). Mức che không giảm so với bản đang chạy; phải có test hồi quy và số đo xác nhận.

## 6. Những gì không đổi

- Q14 (che một chiều), Q15 (xử lý trên máy), chạy không cần mạng, đường đọc và che DOCX/PDF/XLSX, lan che, kiểm tra rò rỉ, nhật ký chỉ ghi số lượng.
- **Kiến trúc lai là đường chạy chính.** Trong lúc phát triển (CK07b–CK07e) nó nằm sau cờ cấu hình để luồng cũ vẫn chạy và so được từng bước. Tới CK07f, sau khi khóa cấu hình, bật làm mặc định và gỡ lớp 2 cũ (OpenMed chỉ gợi ý). Phần đó được thay bằng Nguồn 3 + định tuyến.
- Số đã báo cáo (VL03 F2 0,889; tài liệu thật F2 0,706) là của kiến trúc cũ. Sau CK07f báo số của kiến trúc lai, ghi rõ là cấu hình khác, không viết đè số cũ.
- API: `/api/files/scan` giữ `entities` (tự che) và `suspects` (cần duyệt), thêm trường nguồn và cờ. Phải sửa `docs/openapi.yaml`, cần TV2 duyệt.

## 7. Đóng góp nêu trong hồ sơ

Nói: "mô hình đề xuất, luật quyết định tự che hay hỏi người". Đo bằng ba số: tỉ lệ lộ hoàn toàn, F2, số chỗ người phải duyệt.

- Bảo vệ được: (1) số đo bổ trợ của hai mô hình trên tài liệu tiếng Việt; (2) định tuyến theo đồng thuận và kiểm hợp lệ, có đánh đổi đo được giữa lộ, gánh duyệt và F2; (3) luật tiếng Việt làm bộ kiểm cho mô hình đa ngôn ngữ.
- Không tuyên bố: "thuật toán mới", hay "nhiều mô hình làm F2 tăng" khi chưa có số.
- Câu hỏi vấn đáp cần chuẩn bị: "khác Presidio chỗ nào" (Presidio cũng gồm nhiều bộ nhận dạng + NER + tăng điểm theo ngữ cảnh); "sao F2 giảm" (mục 1).

## 8. Đo đạc

- **Câu hỏi chính:** kiến trúc lai (H′) có giảm lộ so với bản hiện tại (E) mà F2 không giảm và số chỗ cần duyệt chấp nhận được không?
- **Cấu hình:** R (chỉ luật), A (OpenMed), B (GLiNER), C (Presidio, đối chứng ngoài), D (OpenMed + luật), E (GLiNER + luật = bản hiện tại), G (OpenMed + GLiNER, chỉ gom kỹ thuật), H′ (kiến trúc lai). F (Presidio + luật) và I (thêm Presidio làm nguồn thứ ba): đề xuất bỏ, chờ chốt.
- **H′ đo ba chế độ:** chỉ phần tự che; tự che + chấp nhận hết phần cần duyệt (cận trên của bảo vệ); tự che + người duyệt lý tưởng.
- **Chỉ số:** F2 khớp chặt (chính), F2 chồng lấn; che kín, lộ một phần, lộ hoàn toàn theo ký tự, không xét loại; định danh trực tiếp lộ (không xét loại); che thừa; **số chỗ cần duyệt mỗi tài liệu** và **độ chính xác của tầng cần duyệt, ghi rõ chặt hay lỏng**; thời gian và RAM (nguội, ấm).
- **Bảng bổ trợ:** chỉ OpenMed đúng / chỉ GLiNER đúng / cả hai đúng / không ai đúng (tổng bằng số thực thể đáp án); G → H′: luật cứu được, luật loại đúng, luật làm mất.
- **Thống kê:** bootstrap theo họ mẫu, hoán vị cặp, Holm, như `eval/kiem_dinh_b.py`.

## 9. Dữ liệu và tính độc lập

- **VL03** (12 tài liệu/204 thực thể) và biến thể không dấu: tập phát triển, đã dùng để viết luật. Số trên đây chỉ là thăm dò.
- **Tài liệu thật** (49 nhóm nguồn/589 thực thể): đã dùng làm tập kiểm thử (phương án A). Lỗi đã được xem qua số tổng hợp, và luật ngày 11/12 viết sau khi xem số lộ. Số của H′ trên tập này **chỉ là thăm dò**, không gọi là kiểm chứng độc lập.
- **Tập kiểm thử sạch:** chờ chốt (mục 11). Chốt quy tắc định tuyến, ngưỡng ứng viên, thứ tự tiêu chí và ghi hash cấu hình **trước** khi đo tập này; không sửa sau khi xem.

## 10. Kế hoạch triển khai

| Mã | Việc | Đầu ra và cổng kiểm | Hạn dự kiến |
|---|---|---|---|
| CK07a | Đo nền trên VL03 (GLiNER ngưỡng 0,30 + OpenMed, có dấu và không dấu); lập bảng bổ trợ | Bảng bổ trợ dùng để chọn ngưỡng ứng viên và ưu tiên nguồn. Nếu "chỉ OpenMed đúng" và "đồng thuận dưới ngưỡng" đều nhỏ thì phần thêm vào đi vào **cần duyệt** thay vì tự che | 13/12 |
| CK07b | Nguồn và ứng viên: thêm nguồn GLiNER/OpenMed vào thực thể; GLiNER trả ứng viên dưới ngưỡng; OpenMed trả mọi dự đoán | Mặc định không đổi kết quả: test hồi quy E giống hệt engine cũ | 15/12 |
| CK07c | Fusion: gom cụm, bỏ trùng, cờ đồng thuận | Test bốn trường hợp trên câu giả | 17/12 |
| CK07d | Bộ luật chọn + định tuyến, sau cờ cấu hình trong lúc phát triển | Test thứ tự tiêu chí; test phần tự che chứa phần tự che cũ (theo ký tự) | 19/12 |
| CK07e | Backend + web: trả nguồn, cờ; khung "Lớp 2" đổi thành "Cần bạn xem lại" theo định tuyến; `openapi.yaml` | Test backend/web qua; TV2 duyệt | 22/12 |
| CK07f | Đo trên tập phát triển; chốt ngưỡng ứng viên, thứ tự tiêu chí; khóa cấu hình (ghi hash); **bật kiến trúc lai làm mặc định, gỡ lớp 2 cũ** | Báo cáo thăm dò + tệp cấu hình khóa; test toàn bộ qua với cấu hình mặc định mới | 27/12 |
| CK07g | Đo một lần trên tập kiểm thử sạch; đưa số vào báo cáo Chung kết | Kết quả kèm khoảng tin cậy, không sửa sau khi xem | 31/12 |

Đóng băng tính năng 03/01/2027. **Dự phòng:** nếu tới CK07f kiến trúc lai làm tăng mức lộ so với bản cũ (E) thì giữ bản cũ làm mặc định cho buổi demo Chung kết và ghi kết quả vào báo cáo. Mục 5 bảo đảm phần tự che chỉ thêm, nên trường hợp này khó xảy ra; nếu xảy ra là có lỗi cần sửa.

### Tệp và thư mục sẽ thêm hoặc sửa

| Chỗ | Thêm hoặc sửa | Việc |
|---|---|---|
| `engine/viguard_engine/entities.py` | Sửa | `EntitySource` thêm nguồn GLiNER/OpenMed (hoặc trường danh sách nguồn), thêm trường cờ và hướng định tuyến |
| `engine/viguard_engine/ner.py` | Sửa | Trả thêm ứng viên dưới ngưỡng (gắn nhãn "dưới ngưỡng"); mặc định không đổi kết quả cũ |
| `engine/viguard_engine/second_detector.py` | Sửa | Thành Nguồn 3: trả mọi dự đoán đã ánh xạ, không lọc theo lớp 1; `find_suspects`/`accept_suspects` giữ tới khi gỡ lớp 2 |
| `engine/viguard_engine/fusion.py` | **Mới** | Gom cụm, bỏ trùng y hệt, ghi nguồn, cờ đồng thuận |
| `engine/viguard_engine/chon_ket_qua.py` | **Mới** | Bộ luật chọn trong cụm theo 6 tiêu chí (mục 4), dùng lại `validators`, `labeled_ids`, `_carve_identifiers` |
| `engine/viguard_engine/dinh_tuyen.py` | **Mới** | Định tuyến theo bảng mục 5: tự che, tự che + cờ, cần duyệt |
| `engine/viguard_engine/detect.py` | Sửa | Hàm vào cho luồng lai (ba nguồn → Fusion → chọn → định tuyến), sau cờ; `_resolve_overlaps` giữ cho luồng cũ |
| `engine/tests/` | Thêm | Test bốn trường hợp Fusion, thứ tự tiêu chí, định tuyến, và test "phần tự che mới chứa phần tự che cũ" (câu giả) |
| `backend/app/main.py`, `docs/openapi.yaml` | Sửa | `/api/scan`, `/api/files/scan` trả nguồn, cờ, hướng định tuyến; nạp OpenMed như một nguồn thay `VIGUARD_SECOND_DETECTOR_PATH`. TV2 duyệt |
| `web/src/components/SuspectPanel.tsx`, `Highlighted.tsx`, `Workspace.tsx` | Sửa | Khung "Cần bạn xem lại" theo định tuyến, hiện nguồn và cờ |
| `deploy/docker-compose*.yml`, `scripts/mo_demo.ps1` | Sửa | OpenMed thành mô hình bắt buộc khi bật kiến trúc lai; gộp `docker-compose.lop2.yml` vào cấu hình chính ở CK07f |
| `eval/` | Thêm | Kịch bản đo cấu hình R, A, B, D, E, G, H′, bảng bổ trợ, ba chế độ của H′ |

Tên tệp mới là đề xuất, có thể đổi khi viết mã. Mọi thay đổi chạm engine, backend, web, openapi cần người thứ hai duyệt.

## 11. Rủi ro và việc còn chờ chốt

**Rủi ro:**

- Khoảng bổ trợ nhỏ: CK07a đo nền; nếu nhỏ, phần thêm vào đi vào "cần duyệt" thay vì tự che.
- Tài nguyên: hai mô hình chạy CPU; trọng số OpenMed Base khoảng 0,74 GB; RAM và thời gian đầu-cuối chưa đo (ViGuard hiện khoảng 2,7 GB, 5–7 ms/từ). Nếu quá chậm: thử Small-44M (chưa kiểm) hoặc ONNX (CK15).
- Giấy phép dữ liệu huấn luyện OpenMed (AI4Privacy, Nemotron-PII) chưa kiểm.
- OpenMed chỉ đọc 512 token mỗi lượt và mất chữ đầu tên IN HOA; tên riêng yếu.
- Chưa có tập kiểm thử sạch, nên chưa thể có kết luận độc lập.
- Thay đổi chạm engine, backend, web, openapi: cần người thứ hai duyệt.

**Chờ trưởng nhóm chốt:**

1. Giữ Base-184M (đã tải, đã đo; tài liệu này mặc định dùng) hay thử Small-44M (prompt v2 ghi).
2. Tập kiểm thử sạch: thu tài liệu mới chưa ai xem, hay dùng tập giữ riêng 20/448 sau khi duyệt (kèm giới hạn Q16 đã ghi).
3. Bỏ cấu hình F và I khỏi kế hoạch đo.
4. Ngưỡng ứng viên GLiNER (đề xuất 0,30, chốt ở CK07f).
5. Hồ sơ Vòng Loại (11–12/12): đề xuất chỉ nêu kiến trúc lai ở mục hướng phát triển, không nêu như việc đã làm.
