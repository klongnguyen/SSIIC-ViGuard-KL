# Nhật ký thay đổi

Ghi lại các lần sửa lỗi và thay đổi quan trọng: lỗi gì, vì sao sai, sửa ở đâu, kiểm chứng bằng test nào.
Mục mới nhất nằm trên cùng.

---

## 12/12/2026 — Bản đánh giá chất lượng mô hình có biểu đồ (ngoài repo), sửa test cây thư mục thực nghiệm

- Ngoài repo: `ViGuard-thuc-nghiem/DANH-GIA-CHAT-LUONG-MO-HINH.md` đánh giá mô hình qua Bảng 1, 2, 5, 6, 7, 8. Có 9 hình ở
  `danh-gia/hinh/`, vẽ bằng `danh-gia/ve_hinh.py` từ các CSV tổng hợp công khai, không đọc `_PRIVATE`. Không đổi số của các bảng.
- `eval/test_thuc_nghiem.py`: test so cây thư mục thật trước đây đòi thư mục gốc khớp tuyệt đối, nên báo lỗi khi có thêm `danh-gia/`.
  Nay ở cấp gốc test chỉ so các thư mục `Bảng …`, giống cách đã bỏ qua thư mục phụ ở cấp con.

## 12/12/2026 — Web: bỏ dòng cảnh báo "chỗ đã che nhưng nên xem lại"

- Theo yêu cầu trưởng nhóm để gọn giao diện: bỏ khung hồng "N chỗ đã che nhưng nên xem lại (hai nguồn không thống nhất)…" ở `web/src/components/Workspace.tsx`, cùng biến `conflicts` chỉ dùng cho khung này.
- Giữ nguyên viền đứt đỏ và ghi chú khi rê chuột trong `Highlighted.tsx` (cờ `xung_dot` vẫn hiển thị trên văn bản). Không đổi API, engine, openapi.
- Kiểm chứng: `tsc --noEmit` sạch, web 8 test qua; build lại image web (`docker-compose.yml` + `docker-compose.ocr.yml`, chỉ service web), http://127.0.0.1:8080 trả 200.
- Bỏ luôn dòng "tên đăng nhập · vai trò" trên thanh đầu (`App.tsx`, cùng bảng `ROLE` chỉ dùng cho dòng này; nút Đăng xuất dùng `ml-auto`). Web 8 test qua, tsc sạch, đã build lại container web.
- **Bộ lọc nhiễu hiển thị (phương án 1, 2, 6 của đợt giảm bắt sai/thừa):** mới `backend/app/loc_nhieu.py`, nối vào `_analyze` và `_auto_entities` (`backend/app/main.py`). Đặt ở backend để **không sửa engine**, nên khóa `eval/cau_hinh_lai.khoa.json` vẫn KHỚP (`abf79033…0c6b`) và các bảng thực nghiệm không lệch; **số đo của engine không gồm bộ lọc này**. Chỉ lọc HO_TEN/TO_CHUC/DIA_CHI.
  - (6) Mã trường Word ("MERGEFIELD", "FORMTEXT"…, tên trường có gạch dưới như `HO_VA_TEN`, `NƠI_Ở_HIỆN_NAY`) bỏ khỏi cả danh sách tự che và cần xem lại. Nguyên nhân: mã trường được tách thành một đơn vị riêng để nhận diện (cố ý, vì có thể chứa PII trong liên kết), nên mô hình bắt "MERGEFIELD" là tổ chức.
  - (2) Cụm cố định (quốc hiệu, tiêu ngữ, tiêu đề biên bản, "ĐẠI DIỆN BÊN…", "Ký và ghi rõ họ tên"…): bỏ khi ≥ 80% ký tự nằm trong cụm; so khớp trên chữ bỏ dấu, giữ độ dài.
  - (1) Họ tên **chỉ ở danh sách cần xem lại**: bỏ khi âm tiết đầu không thuộc ~60 họ Việt thường gặp, trừ khi liền trước có danh xưng/nhãn ("ông", "Họ và tên:", "Giám đốc"…). Không áp cho danh sách tự che nên không thể làm lộ thêm; đánh đổi là mất gợi ý tên có họ lạ hoặc viết kiểu "Tên Họ" không danh xưng.
  - Công tắc `VIGUARD_LOC_NHIEU=0` tắt bộ lọc (mặc định bật). Test: `backend/tests/test_loc_nhieu.py` 11 test (10 đơn vị + 1 qua API); 6 test lai cũ dùng tên giả không họ ("ZETA", "Binh An") nên tắt công tắc bằng fixture tự động. Backend **158 qua** (trước 147), khóa engine KHỚP.
  - Chạy thật trên cụm sau khi build lại api: câu giả có quốc hiệu, tiêu đề biên bản, MERGEFIELD, "ĐẠI DIỆN BÊN" → chỉ còn họ tên, SĐT, tổ chức thật. **Chưa đo** tác dụng lên số liệu (độ chính xác, mất gợi ý đúng) và chưa thử trên tài liệu thật của trưởng nhóm; danh sách họ/cụm làm theo các ca trong ảnh chụp giao diện nên không còn độc lập với chúng.
- **Web: tab "Tài liệu gốc" ở bước 2** (`Workspace.tsx`, trạng thái `view`): cạnh tab "Đã gán nhãn (N)" có tab hiện nội dung tệp như lúc tải lên, chưa tô nhãn, chưa che, để người dùng đối chiếu. Mặc định mở tab đã gán nhãn; quét lại thì về mặc định. Chỉ hiển thị chữ: PDF/ảnh vẫn xem trang gốc ở khung xem trước phía trên (có khung che cho chỗ đã chọn); Word chưa dựng lại được bố cục gốc. Chưa hiện trước khi quét xong vì chữ chỉ có sau lần quét (tránh trích/OCR hai lần). Web 8 test qua, tsc sạch, đã build lại web. Không đổi API.
- **Web: gọn khung "Cần bạn xem lại"** (`SuspectPanel.tsx`): bỏ đoạn mô tả ("Mô hình thấy những chỗ này…") và dòng "chưa che · 68% · OpenMed" trên mỗi thẻ, cùng hai bảng nhãn `REASON`/`SOURCE` chỉ dùng cho dòng đó. Thẻ còn loại, ngữ cảnh, nút Che/Bỏ qua. Dữ liệu `reason`/`source`/`score` vẫn có trong API, chỉ không hiện. Web 8 test qua, tsc sạch, đã build lại web.
- Cùng lượt: đặt lại mật khẩu `quantri` và `nhanvien` trên cụm Docker (lệnh một lần trong container, không ghi tệp, không đổi mã).

## 12/12/2026 — Notebook Bảng 3 (hiệu năng, CPU) và Bảng 4 (đóng góp từng thành phần)

- Cả hai lấy văn bản và đáp án từ `B1-<mã>_du-doan_PRIVATE.zip` + manifest của phiên `thuc_nghiem_2` (kiểm nguồn như Bảng 2, 7), không tải
  lại thư mục dữ liệu, không đọc lại nhãn; mô hình, revision, ngưỡng, `POLICY = {}` như Bảng 1; kiểm khóa engine khớp Bảng 1.
- **Không sửa engine, backend, web, openapi; khóa `eval/cau_hinh_lai.khoa.json` không đổi.** Mới `eval/thuc_nghiem_thay_tam.py` (`ThayTam`:
  thay tạm thuộc tính module trong khối `with`, luôn trả lại bản gốc kể cả khi lỗi).
- Bảng 3 (`eval/thuc_nghiem_b3.py`, runtime CPU): mỗi mã R, A, B, C, D, E, G, Hp một tiến trình con, ép CPU, số luồng cố định, không mạng,
  làm nóng đĩa trước; ghi thời gian nạp (trừ kiểm SHA, tách import/nạp theo mô hình), RAM sau nạp và RAM đỉnh (`ru_maxrss`), cold (tài liệu
  đầu), warm (trung vị, p90, giây/1000 từ, tài liệu/phút), CPU (%), thời gian theo bước cho R, D, E, Hp (luật, GLiNER, OpenMed, gom + chọn +
  định tuyến, W1 + lan che); chấm lại trên CPU và ghi `khop_bang_1`. G chạy cả hai mô hình (Bảng 1 suy G từ dự đoán đã lưu nên không có
  thời gian riêng).
- Bảng 4 (`eval/thuc_nghiem_b4.py`, GPU T4): tắt lần lượt từng thành phần khỏi H′ rồi so với H′ đầy đủ bằng `chuyen_doi` của Bảng 6
  (TP thêm, sửa đúng, TP loại nhầm, FP loại, FP thêm, ΔF2, Δ lộ hoàn toàn, Δ che kín, Δ che thừa, Δ chỗ cần duyệt). Phép tắt: K01 `second=None`,
  K02 `model=None` (phải ra đúng B1-D), K04 `_detect_regex` rỗng, K05 bỏ `check` của `_RULES`, K06 bỏ bắt buộc ngữ cảnh + từ khóa phủ định
  (K06b bỏ lọc vai trò của đầu ra mô hình), K07 W1 tắt (K07b lan che, K07c cả hai), K08 tắt luật nhãn trường/địa chỉ/doanh nghiệp/tên không
  dấu và nối địa chỉ (K08a–e từng cái), K10 thay gom + chọn + định tuyến bằng hợp nguồn giữ đoạn dài hơn (K10b dùng `_resolve_overlaps` cũ);
  K03, K09 `N/A`. GLiNER, OpenMed nhớ đệm ở mức lời gọi mô hình thô nên chạy một lần mỗi tài liệu. Đóng góp không cộng dồn được.
- `scripts/tao_notebook_thuc_nghiem.py --bang 3|4 --tat-ca` sinh `B3.ipynb` (24 ô), `B4.ipynb` (18 ô), ngoài repo, chưa chạy; ba test cũ đổi
  chuỗi so khớp / `--bang 3` thành `--bang 9` vì Bảng 3 nay hợp lệ.
- Kiểm chứng: `eval/test_thuc_nghiem_b3.py` (32), `eval/test_thuc_nghiem_b4.py` (48), dữ liệu và mô hình giả (mỗi phép tắt có tác dụng và
  trả lại đúng; không tắt gì = `detect_hybrid` gốc; K02 = D; nhớ đệm và bọc bấm giờ không đổi kết quả); `kiem_thu.sh`: engine 435, eval 277,
  backend 147, web 8 qua; khóa khớp; mã nhúng của hai notebook trùng mã trong repo.

## 12/12/2026 — Kết quả Bảng 5, 6, 8 (phiên `thuc_nghiem_2`) và đánh giá chung mô hình

- Trưởng nhóm chạy `B5.ipynb`, `B6.ipynb`, `B8.ipynb` trên Colab (CPU, không mô hình) và tải zip kết quả (không có tệp PRIVATE). Kiểm nguồn QUA,
  phép kiểm khớp QUA: TP/FP/lộ hoàn toàn của mọi mã trùng Bảng 1, 2 (H′ 484/299/7, E 457/275/28). Agent chỉ đọc tệp tổng hợp và CSV đã ẩn danh.
- Bảng 5: GLiNER đúng chặt tổ chức 106/110, họ tên 127/143; OpenMed SĐT 74/76 nhưng vụn (168 che thiếu, 280 họ tên không chạm đáp án);
  cả hai yếu ở địa chỉ (≤ 41% đúng chặt); Presidio sinh 7.617 dự đoán tên/tổ chức rác, regex của nó ổn ở SĐT/CCCD/MST.
- Bảng 6: B→E TP +171 (định danh từ luật) −16, lộ hoàn toàn 217→28; A→D lộ hoàn toàn 103→222 (90 họ tên chỉ OpenMed bắt bị chuyển sang
  cần duyệt); G→H′ TP 389→484 (+118, −23), FP 683→299 (−494, trong đó 481 mảnh OpenMed; +110), lộ hoàn toàn 49→7, nhưng 5 thực thể G che được
  thành lộ hoàn toàn (4 địa chỉ OpenMed bị đẩy sang cần duyệt, 1 MST). Không có rule_id nên chỉ ghi nguồn.
- Bảng 8: chỉ OpenMed đúng 104 (SĐT 74), chỉ GLiNER đúng 149 (tổ chức 85, họ tên 41), cả hai đúng 137, cả hai sót 199 (116 CCCD/CMND/MST).
  H′ còn 105 không đúng chặt: 42 vẫn che kín (sai loại 25, che rộng 17), 56 lộ một phần (che thiếu 55, 43 là địa chỉ), 7 lộ hoàn toàn
  (3 địa chỉ OpenMed bắt đúng nhưng định tuyến sang cần duyệt, 4 không nguồn nào bắt); 46/63 thực thể còn lộ có chỗ cần duyệt chạm vào.
- Bảng và đánh giá (ngoài repo): `ViGuard-thuc-nghiem/Bảng 5|6|8 - …/B<n>_bang-ket-qua.md`; `TONG-HOP-KET-QUA.md` thêm nhận xét từng mô hình,
  đối chiếu giả thuyết H1–H7 (H1, H2 có; H3 có ở bảo mật, chưa chắc ở F2; H7 không), đánh giá H′ (tốt nhất trong các phương án, đủ dùng thử
  có người duyệt, chưa đủ tự che; yếu ở biên địa chỉ, FP tổ chức, tầng cần duyệt nhiễu). Số thăm dò (bộ đã dùng 10/12), chưa kiểm định cặp.
  Không đổi mã.

## 12/12/2026 — Notebook Bảng 5 (ma trận từng thực thể), Bảng 6 (trước/sau luật), Bảng 8 (bổ trợ, phần còn thiếu)

- Mới `eval/thuc_nghiem_b5_b6_b8.py`: như Bảng 2, 7, dùng lại `B1-<mã>_du-doan_PRIVATE.zip` + manifest của phiên `thuc_nghiem_2` (Bảng 5 tải
  A, B, C; Bảng 6, 8 tải cả 8 mã), kiểm nguồn bằng chính hàm của `thuc_nghiem_b2_b7`, không chạy mô hình, không GPU.
- Trạng thái từng thực thể đáp án với mỗi mã (ghép một-một khớp chặt): `OK`, `N/S` (loại không hỗ trợ theo `HO_TRO` khai tĩnh, vẫn là FN,
  ghi trạng thái nền), `LABEL` (cùng khoảng, khác loại), `PART` (chồng: che thiếu / rộng / lệch), `MISS`; cột che KIN / MOT_PHAN / LO
  (không xét loại, mọi dự đoán thô); truy vết vị trí, loại, điểm, nguồn, cờ của dự đoán liên quan. Mọi dự đoán chưa ghép có dòng riêng
  (`LABEL`/`PART <entity_id>`, `FP_THUAN`, `NGOAI_BO_NHAN`).
- Bảng 5: A, B, C (dạng dài mỗi mã, ma trận gộp, tóm tắt theo loại). Bảng 6: ma trận trạng thái và ma trận che cho R…I (F, I `N/A`),
  chuyển đổi A→D, B→E, G→Hp với ADD / CORRECT / REMOVE / KEEP và FP_TANG / FP_GIAM / FP_GIU, ma trận chuyển che. Dự đoán đã lưu không có
  `rule_id` nên ghi nguồn + cờ thay. Bảng 8: phân hoạch đáp án theo A × B (tổng = support, kèm G còn OK, phân hoạch phụ theo che kín),
  G→Hp bốn nhóm, Hp vẫn bỏ sót kèm nguyên nhân có bằng chứng (`khong_ho_tro`, `sai_loai`, `sai_bien_*`, `bo_sot_co_nguon_bat`,
  `bo_sot_moi_nguon`), mã khác bắt đúng, có trong chỗ cần duyệt không.
- Phép kiểm khớp trước khi ghi (dừng nếu lệch): số OK = TP chặt, số dòng FP = dự đoán − TP, KIN/MOT_PHAN/LO = `protection` tính lại;
  hai đẳng thức tổng của mỗi chuyển đổi; số dòng Hp-sot lộ hoàn toàn = lộ hoàn toàn của Hp.
- Tệp công khai chỉ có mã ẩn danh (`T01`…, `N1`…, `F01`…, `<doc>-e###`), vị trí, loại, điểm, nguồn, cờ; ánh xạ về id gốc và chữ thực thể ở
  `B<n>_bang-chung_<RUN_ID>_PRIVATE.csv`, chỉ lưu Drive, không vào zip.
- `scripts/tao_notebook_thuc_nghiem.py` (`--bang 5|6|8 --tat-ca`) sinh `B5.ipynb`, `B6.ipynb`, `B8.ipynb` (15 ô, ngoài repo, chưa chạy);
  đổi thông báo lỗi chế độ cả bảng, sửa chuỗi so khớp trong `eval/test_thuc_nghiem.py`, `eval/test_thuc_nghiem_b2_b7.py`. Không sửa
  `thuc_nghiem.py`, `thuc_nghiem_b2_b7.py`; mã nhúng của B1/B2/B7 không đổi.
- Kiểm chứng: `eval/test_thuc_nghiem_b5_b6_b8.py` (30 test, dữ liệu giả, có chạy đầu-cuối trên Word giả và dò chữ lộ trong tệp công khai);
  `kiem_thu.sh`: engine 435, eval 197, backend 147, web 8 qua; khóa cấu hình lai khớp; mã nhúng của ba notebook trùng mã trong repo.

## 12/12/2026 — Kết quả Bảng 2 và Bảng 7 (phiên `thuc_nghiem_2`) trên tài liệu thật

- Trưởng nhóm chạy `B2.ipynb`, `B7.ipynb` trên Colab và tải zip kết quả (không có tệp PRIVATE); phép kiểm nguồn QUA (băm dự đoán khớp,
  cùng tài liệu và đáp án giữa 8 mã, không cảnh báo). Agent chỉ đọc tệp tổng hợp.
- Bảng 2 (không xét loại): H′ che kín 89,3% (84,3–93,9), lộ một phần 9,5%, lộ hoàn toàn 7/589 = 1,2% (0,5–2,0), che thừa 1,6%,
  tài liệu còn lộ hoàn toàn 6/49, định danh trực tiếp lộ hoàn toàn 3/205. E: 84,4%, 4,8% (2,1–7,6), 1,3%, 18/49, 20/205.
  H′ chấp nhận hết: lộ hoàn toàn 0,3%, che thừa 3,8%. Presidio che thừa 48,9%. Chưa kiểm định cặp.
- Bảng 7 (chặt theo loại): H′ hơn E ở SĐT (recall 0,789 → 0,987) và địa chỉ (0,481 → 0,565); FP thêm chủ yếu ở tổ chức (precision 0,435 → 0,398).
  Địa chỉ yếu nhất (che kín 63%, phần lớn lộ một phần). CMND recall chặt 0 ở mọi mã vì nhận thành CCCD, nhưng H′ che kín 11/12.
  Support 0: Số thẻ, Hộ chiếu, BHXH, BHYT, Mã dự án.
- Bảng và đánh giá (ngoài repo): `ViGuard-thuc-nghiem/Bảng 2 - Bảo mật/B2_bang-ket-qua.md`,
  `Bảng 7 - Năng lực theo loại thực thể/B7_bang-ket-qua.md`, tổng hợp `ViGuard-thuc-nghiem/TONG-HOP-KET-QUA.md`. Số thăm dò (bộ đã dùng 10/12).
  Không đổi mã.

## 12/12/2026 — Notebook Bảng 2 (bảo mật) và Bảng 7 (theo loại thực thể), dùng lại dự đoán của Bảng 1

- Mới `eval/thuc_nghiem_b2_b7.py`: tải từ Drive `B1-<mã>_du-doan_PRIVATE.zip` + `B1-<mã>_manifest.json` của phiên `thuc_nghiem_2`
  (hoặc từ thư mục cục bộ), **không chạy lại mô hình, không tải lại dữ liệu, không cần GPU**. Trước khi tính, kiểm: `du_doan_sha256` tính lại
  khớp manifest, khóa engine `khop`, cùng phiên; giữa các mã cùng tập id, cùng băm văn bản, đáp án, nguồn/họ mẫu và cùng các trường
  `payload_sha256`, `nhan_sha256`, `lock`, `kiem_ke`, `policy`, `cau_hinh` (đã thử trên 8 manifest thật: giống nhau). Sai thì dừng.
- Bảng 2: che kín, lộ một phần, lộ hoàn toàn (theo ký tự, không xét loại, dùng mọi dự đoán thô kể cả loại ngoài 14 mã), che thừa,
  tài liệu còn lộ (hoàn toàn; một phần hoặc hoàn toàn); KTC bootstrap như Bảng 1; lộ hoàn toàn theo nhóm định danh trực tiếp/gián tiếp
  (khoảng Wilson). Dòng phụ `C_mac_dinh`, D/Hp (b), (c) tính lại từ `pred` + `suspects` và đối chiếu bản đã lưu. Kiểm tra bản xuất DOCX: CHƯA ĐO.
- Bảng 7: bảng dài theo mã × 14 loại (support, TP, FP, FN, P, R, F1, F2, Recall KTC, che không xét loại), ma trận Recall 14 × 10
  (F, I `N/A`; support 0 → `N/A`; loại không hỗ trợ theo cấu hình gắn `*`, khai tĩnh trong `HO_TRO` theo nhãn/ánh xạ/luật của từng nguồn).
  Lát cắt chưa làm (chưa có nhãn).
- `scripts/tao_notebook_thuc_nghiem.py --bang 2|7 --tat-ca` sinh `B2.ipynb`, `B7.ipynb` (15 ô). `thuc_nghiem.py` không đổi: mã chấm nhúng
  trong B2, B7 giống hệt bản B1 đã chạy (đã so băm). Test mới `eval/test_thuc_nghiem_b2_b7.py` (29); test cây thư mục thật chỉ so thư mục mã
  (bỏ qua thư mục trưởng nhóm tự đặt như `B1-KetQua`). Kiểm thử: engine 435, eval 167, backend 147, web 8 qua; khóa engine khớp.
  Chưa chạy trên Colab/Drive thật.

## 12/12/2026 — Kết quả Bảng 1 (phiên `thuc_nghiem_2`) trên tài liệu thật

- Trưởng nhóm chạy `B1.ipynb` trên Colab T4 và tải zip kết quả (không có tệp PRIVATE); agent chỉ đọc tệp tổng hợp. Khóa engine khớp;
  R đo lại đúng TP 305, FP 57, FN 284 như lần chạy thử. 49 tài liệu, 589 thực thể, 19 họ mẫu.
- F2 khớp chặt: R 0,561; A (OpenMed) 0,368; B (GLiNER) 0,495; C (Presidio tiếng Việt, không mô hình HF) 0,088 (8541 FP; Presidio mặc định 0,066);
  D (OpenMed + luật) 0,585; E (GLiNER + luật) 0,740 (KTC 0,670–0,813); G (hai mô hình) 0,567; **H′ 0,771 (0,720–0,827)**, recall 0,822,
  precision 0,618. H′ chấp nhận hết chỗ cần duyệt 0,686; người duyệt lý tưởng 0,790. Cần duyệt H′ 11,4 chỗ/tài liệu, độ chính xác lỏng 8,4%
  (D: 14,2 chỗ, 30,7%).
- Đánh giá: luật đóng góp nhiều nhất (+0,2 F2 cho mọi nguồn); E → H′ +0,031 nhưng chưa kiểm định cặp, KTC chồng nhau; tầng cần duyệt của H′
  hiện chủ yếu là nhiễu. Số là thăm dò: bộ đã dùng ở đợt 10/12 và luật đã sửa theo số lỗi tổng hợp của nó. Bảng và đánh giá ở
  `ViGuard-thuc-nghiem/Bảng 1 - Chất lượng nhận diện/B1_bang-ket-qua.md` (ngoài repo). Không đổi mã.

## 12/12/2026 — Một notebook chạy hết Bảng 1 (R, A, B, C, D, E, G, Hp)

- Kết quả chạy thử B1-R (trưởng nhóm chạy trên Colab T4, phiên `thuc_nghiem_1`, đã lưu Drive, MD5 đúng; chỉ đọc số tổng hợp): 49 tài liệu,
  589 thực thể đáp án, 19 họ mẫu, bỏ 5 tài liệu thiếu nhãn; TP 305, FP 57, FN 284; P 0,843, R 0,518, F1 0,641, F2 0,561 (KTC 0,494–0,633).
  Thăm dò (dữ liệu đã dùng ở đợt 10/12).
- Trưởng nhóm muốn một notebook cho cả bảng (một lần kết nối Colab, tải dữ liệu, đăng nhập Drive). `eval/thuc_nghiem.py` thêm runner:
  A = nguồn OpenMed như vào Fusion; B = nguồn GLiNER như vào Fusion, chỉ ứng viên đạt ngưỡng (khác "GLiNER thuần 10 nhãn" cũ);
  C = Presidio tiếng Việt không GLiNER/OpenMed (mẫu VN + email + thẻ + spaCy `en_core_web_lg` của Presidio, ngưỡng 0,4) kèm dòng tham khảo
  Presidio mặc định; D = `detect_hybrid` không GLiNER; E = `detect()`; G = hợp dự đoán đã lưu của A và B (không chạy lại mô hình);
  Hp = `detect_hybrid`. A, B, G bỏ chồng lấn kỹ thuật (dài hơn trước). Loại ngoài 14 mã đánh giá giữ trong dự đoán thô, bỏ khi chấm,
  không tính FP. D, Hp có dòng phụ (b) chấp nhận hết chỗ cần duyệt và (c) người duyệt lý tưởng (cận trên), kèm gánh duyệt (độ chính xác lỏng).
  F, I chờ trưởng nhóm chốt: không chạy, tổng hợp ghi N/A.
- Mô hình nạp lười, mỗi mô hình một lần trong tiến trình; OpenMed chạy GPU qua lớp bọc trong eval (`BocThietBi`), **không sửa engine**
  (khóa `abf79033…` giữ nguyên). Dự đoán lưu theo mã (`du-doan/<mã>/`) để Bảng 2, 7 dùng lại. Mã đã đủ thì bỏ qua, mã dở chạy tiếp,
  một mã lỗi không chặn mã khác. Kết quả từng mã vào thư mục mã; tệp tổng hợp 10 dòng và zip kết quả (không có tệp PRIVATE, xếp sẵn cây thư mục).
- `scripts/tao_notebook_thuc_nghiem.py --bang 1 --tat-ca` sinh `ViGuard-thuc-nghiem/Bảng 1 - Chất lượng nhận diện/B1.ipynb` (26 ô; có ô
  tải + kiểm SHA mô hình, ô cài Presidio chỉ khi có C). Phiên chung đổi thành **`thuc_nghiem_2`**: `thuc_nghiem_1` đã khóa và đo bằng gói mã cũ,
  mã đổi sau khi khóa thì phải dùng phiên mới. R đo lại phải ra đúng số trên.
- Test `eval/test_thuc_nghiem.py` 35 (venv đo có torch + Presidio: 35 qua; `.qa/venv`: 33 qua, 2 bỏ qua). Chạy thật trên CPU, mô hình thật,
  dữ liệu giả: cả 8 mã không lỗi; đầu-cuối trên Word giả (22 tài liệu) bằng chính gói mã nhúng qua; lớp bọc GPU cho kết quả giống hệt trên CPU.
  Kiểm thử chạy lại: engine 435, eval 138, backend 147, web 8 qua; khóa engine khớp. Chưa chạy trên Colab T4 (bộ nhớ, thời gian thật),
  chưa thử cài wheel `en_core_web_lg` có `#sha256` trên Colab.

## 12/12/2026 — Thực nghiệm benchmark 8 bảng: khung notebook và notebook chạy thử B1-R

- Trưởng nhóm muốn mỗi thực nghiệm trong prompt v3 (8 bảng, cấu hình R và A–I) nằm trong thư mục riêng, tên theo mã. Cây thư mục nằm
  ngoài repo, `ViGuard-thuc-nghiem/` (`Bảng <n> - <tên>/B<n>-<mã> - <mô tả>/ket-qua/`, 62 thư mục mã; `Hp` thay H′), vì kết quả đo trên
  tài liệu thật.
- Mới `eval/thuc_nghiem.py`: tên thư mục và tên tệp theo mã (một nguồn duy nhất, NFC), cấu hình **R = `detect()` không mô hình** (bộ luật
  ViGuard đầy đủ, cùng phiên bản luật với E và Hp; khác "Regex" cũ 0,459), các mã khác chưa triển khai thì báo rõ. Bước `du-doan` (một lần
  mỗi phiên, chạy tiếp được khi dở dang), `bang1` (TP/FP/FN/P/R/F1/F2 khớp chặt micro, KTC 95% bootstrap phân tầng nguồn theo họ mẫu như
  kiểm định), `luu_drive` (cùng đường dẫn trên Drive, kiểm MD5). Dùng lại nguyên bước `corpus`, `gold`, `lock` của `kiem_dinh_b.py`, không sửa nó.
- Mới `scripts/tao_notebook_thuc_nghiem.py` (`--bang 1 --ma R`): sinh notebook có mã nhúng, từ chối khi thư mục đích không có, mã chưa
  triển khai hoặc khóa engine không khớp; ghi `tong` khóa engine vào notebook. Đã sinh `B1-R.ipynb` (22 ô; không tải mô hình; có ô kiểm GPU).
- Test mới `eval/test_thuc_nghiem.py` (16), thêm vào `scripts/kiem_thu.sh`. Chạy thử đầu-cuối trên Word giả (25 tài liệu, 144 thực thể):
  corpus → gold → lock → du-doan R → bang1 qua; chạy lại bị chặn đúng. Kiểm thử chạy lại: engine 435, eval 121, backend 147, web 8 qua;
  khóa engine khớp. Chưa chạy trên Colab và Drive thật (xác thực Drive qua VS Code và tải lên Drive mới thử bằng bản giả). Chưa commit.
- Dữ liệu Drive là bộ đã dùng ở đợt kiểm định 10/12, nên số đo ở đây là thăm dò, không thay CK07g.

## 11/12/2026 — Web: nút con mắt xem trước sau khi che; vai trò hiển thị "Quản trị"

- `Highlighted.tsx`: thêm nút con mắt ("Xem sau khi che"). Bấm thì các chỗ sẽ che hiện thành khối tối kèm mã (`[HO_TEN_1]`, cùng giá trị
  cùng mã, hoặc `[DA_CHE]` khi chọn che kín hay xuất PDF); chỗ đã bỏ chọn giữ nguyên chữ; bấm lại để về chế độ tô sáng. Ở chế độ xem
  trước, khung "bôi đen để che thêm" tạm ẩn; bấm khối tối vẫn bỏ chọn được. Chỉ để hiển thị, mã thực tế do máy chủ đánh số có thể khác.
  Không có nút ở ô "Bản gốc" của bước 3 (`showEye={false}`).
- `entities.ts`: hàm `previewLabels`; `entities.test.ts` +1 test. `App.tsx`: vai trò `PolicyAdmin` hiển thị "Quản trị" thay vì
  "Quản trị chính sách". Không đổi API.
- Kiểm thử: web 8 qua, TypeScript và build qua. Đã build lại image `viguard-web:vl18` và tạo lại riêng container web. Chưa commit.

## 11/12/2026 — CK07f: chốt và khóa cấu hình, kiến trúc lai thành đường chạy mặc định, gỡ lớp 2 cũ khỏi sản phẩm

- Chốt sàn ứng viên GLiNER **0,30** (VL03 giả: lộ hoàn toàn 3,4% so với E 3,9%; sàn 0,40/0,50 đều 3,9%, không hơn E), ngưỡng OpenMed
  0,5, thứ tự 6 tiêu chí giữ nguyên. Kiến trúc lai không tăng lộ so với E nên dự phòng của kế hoạch không kích hoạt.
- `backend/app/main.py`: `VIGUARD_HYBRID` **bỏ trống là bật**; `0/false/no/off` là đường dự phòng (chỉ `detect()`, không có chỗ cần
  duyệt, không nạp OpenMed). Bật mà thiếu `VIGUARD_SECOND_DETECTOR_PATH` thì dừng khởi động, thông điệp chỉ cách đặt `VIGUARD_HYBRID=0`.
  Gỡ luồng lớp 2 cũ (`_suspects`, lời gọi `find_suspects`). `/health` thêm `hybrid` (openapi thêm cả đường `/health`).
  Engine chỉ sửa docstring `find_suspects`/`accept_suspects`/`filter_suspects` (giữ lại để công cụ đo tái lập số cũ) và một chú thích
  ở `ner.py`; không đổi hành vi.
- Deploy: `docker-compose.yml` đặt `VIGUARD_HYBRID=${VIGUARD_HYBRID:-1}`, đường dẫn OpenMed, sàn 0,30, ngưỡng 0,5 (đổi được trong
  `deploy/.env`); xóa `docker-compose.lop2.yml` và `docker-compose.lai.yml`. Sau khi cập nhật mã phải `docker compose build api` rồi
  `up -d` một lần (launcher không build, không tạo lại container). Đã build lại image `viguard-api:vl18`, `viguard-web:vl18` (cơ sở + OCR,
  build qua); đã tạo lại container api và web theo yêu cầu trưởng nhóm (cơ sở + OCR, giữ db/volume/tài khoản); `/health` trả `model gliner_multi-v2.1`, `db ok`, `hybrid true`.
- Khóa cấu hình: mới `eval/khoa_cau_hinh_lai.py` (`--ghi`/`--kiem`) và `eval/cau_hinh_lai.khoa.json`; băm tham số đọc từ hằng engine,
  băm hai mô hình (theo `scripts/mo_hinh.sha256` + revision ghim), 26 tệp (mã engine + `constraints.txt`, đổi CRLF thành LF trước
  khi băm). `tong = abf79033…0c6b`. `do_lai.py` ghi trạng thái khóa vào kết quả. Lần duyệt thấy `--kiem` trên console Windows
  (cp1258) đổ lỗi khi in chữ có dấu và thoát 1 dù khóa khớp; đã sửa (đặt stdout UTF-8), tệp này không nằm trong phần băm.
- Đo lại `do_lai.py` sau khi khóa: mọi số giống hệt lượt trước, trừ thời gian (E 1,98, H 3,31 giây/tài liệu; lượt trước 1,77 và 3,61).
- Tài liệu: README (kiến trúc lai là đường mặc định, bảng số thăm dò E/H tách khỏi số chính thức, ghi chú chạy backend khi phát triển),
  `deploy/README.md`, `docs/phuong-an-lai-openmed-gliner.md` (CK07a–f xong, sàn đã chốt), `ke-hoach-trien-khai.md`, `tien-do.md`,
  `tai-nguyen.md`, `thuat-toan-va-cong-nghe.md`.
- Test: backend chung chạy với `VIGUARD_HYBRID=0` tường minh (`conftest.py`); test lớp 2 cũ đổi thành "lai tắt thì không có chỗ cần
  duyệt"; test mặc định bật/thiếu OpenMed/`/health`; mới `test_hybrid_mo_hinh_that.py` (bỏ qua khi thiếu đường dẫn mô hình),
  `eval/test_khoa_cau_hinh_lai.py`. Kiểm thử chạy lại: `scripts/kiem_thu.sh` toàn bộ qua (engine 435/3 bỏ qua, eval 105/4, backend
  147/8, web 7); backend với GLiNER + OpenMed thật, app khởi động thật, không đặt `VIGUARD_HYBRID`: 5 qua. `--kiem` khớp. Chưa commit.

## 11/12/2026 — CK07a + đo kiến trúc lai trên bộ giả VL03 (`eval/do_lai.py`)

- Mới `eval/do_lai.py` + `eval/test_do_lai.py` (9 test; kiểm đầu ra không chứa văn bản tài liệu). Cùng dữ liệu, cùng bộ nhớ đệm mô hình,
  so R, A (OpenMed một mình), E (`detect()` hiện tại), E + lớp 2 cũ chấp nhận hết, H (`detect_hybrid`) ở sàn ứng viên GLiNER 0,30/0,40/0,50
  kèm hai cận người duyệt (chấp nhận hết, lý tưởng). Thêm bảng bổ trợ (CK07a), kiểm "tự che của H chứa tự che của E" theo ký tự, thời
  gian đầu-cuối và RAM. `scripts/kiem_thu.sh` thêm `test_do_lai.py`.
- Kết quả (12 tài liệu giả, 204 thực thể; **thăm dò, không phải kiểm chứng độc lập, không thay số chính thức**; ở `eval/runs/lai/`,
  không commit):

  | Cấu hình (có dấu) | F2 chặt | Lộ hoàn toàn | Che kín | Cần duyệt/tài liệu | Độ chính xác chỗ cần duyệt |
  |---|---|---|---|---|---|
  | E | 0,914 | 3,9% (8) | 93,1% | - | - |
  | E + lớp 2 cũ, chấp nhận hết | 0,913 | 0,5% (1) | 97,1% | 3,9 | 29,8% |
  | H sàn 0,30 (tự che) | 0,916 | 3,4% (7) | 93,6% | 3,8 | 28,3% |
  | H sàn 0,30, chấp nhận hết | 0,914 | 0,5% (1) | 97,5% | - | - |
  | H sàn 0,40 / 0,50 (tự che) | 0,912 / 0,913 | 3,9% (8) | 93,1% | 3,8 / 3,7 | 28,9% / 27,3% |

  Không dấu: E lộ 9,8%, H sàn 0,30 lộ 7,8% (chấp nhận hết 2,0%, lớp 2 cũ 2,5%). Tự che của H chứa tự che của E ở 12/12 tài liệu, cả ba
  sàn, cả hai biến thể. Phần tự che của H sàn 0,30: 118 khoảng đồng thuận, 2 xung đột.
- Bảng bổ trợ (có dấu, sàn 0,30): đồng thuận dưới ngưỡng chỉ 1 đáp án (0,5%, nhỏ); chỉ GLiNER dưới ngưỡng 1; chỉ OpenMed 74, trong đó
  luật không bắt 11 (5,4%, không nhỏ). Không dấu: đồng thuận dưới ngưỡng 11 (5,4%). Đúng dự phòng của kế hoạch: khoảng bổ trợ nhỏ thì
  phần thêm đi vào "cần duyệt", không phải tự che.
- Nhận xét: phần tự che của H hơn E rất ít (F2 +0,002, lộ 8 → 7). Lợi ích chính vẫn ở khâu người duyệt, ngang lớp 2 cũ (cùng 0,5% khi
  chấp nhận hết, số chỗ và độ chính xác chỗ cần duyệt gần bằng). Kiến trúc lai không làm tăng mức lộ so với E.
- Thời gian và RAM (CPU AMD 16 luồng, không GPU, trung bình 283 từ/tài liệu): E 1,77 giây/tài liệu, H 3,61; RSS sau nạp hai mô hình
  3231 MB, đỉnh tiến trình 3503 MB.
- Kiểm thử chạy lại: `eval/test_do_lai.py` 9 qua. Chưa commit.

## 11/12/2026 — CK07e: backend, web, openapi, deploy cho kiến trúc lai (sau cờ `VIGUARD_HYBRID`)

- `backend/app/main.py`: `VIGUARD_HYBRID` (mặc định tắt; bật mà thiếu `VIGUARD_SECOND_DETECTOR_PATH` hoặc giá trị lạ thì dừng khởi động
  trước khi nạp mô hình), `VIGUARD_CANDIDATE_FLOOR` (mặc định 0,30). Bật thì `/api/scan`, `/api/files/scan` gọi `detect_hybrid` một lần
  và trả `suspects` từ định tuyến; mọi đường tự che (`/api/anonymize` và `/api/files` khi không gửi thực thể) cũng dùng kết quả lai
  (lần duyệt đầu thấy hai đường này vẫn dùng `detect()`; đã sửa). API chỉ thêm trường: `Entity.source` thêm `openmed`, `Entity.flags`
  (`dong_thuan`/`xung_dot`, tối đa 4, giá trị lạ trả 422; lần duyệt đầu thấy chưa kiểm cờ người dùng gửi; đã sửa), `Suspect.source`.
- `docs/openapi.yaml` cập nhật theo. Web: khung "Cần bạn xem lại" ghi nguồn GLiNER/OpenMed, viền đứt cho khoảng có cờ xung đột, dòng
  "n chỗ đã che nhưng nên xem lại"; bỏ chữ "Lớp 2".
- `deploy/docker-compose.lai.yml` (mới) bật kiến trúc lai, dùng thay `docker-compose.lop2.yml`; `deploy/README.md` cập nhật.
- Test mới `backend/tests/test_hybrid.py` (mô hình giả), `web/src/entities.test.ts` +1. Kiểm thử chạy lại: backend 142 qua/3 bỏ qua;
  toàn bộ `scripts/kiem_thu.sh` qua (engine 435, eval 89, web 7). Chưa chạy backend với mô hình thật, chưa build Docker. Chưa commit.

## 11/12/2026 — CK07c + CK07d: Fusion, bộ luật chọn, định tuyến, hàm vào `detect_hybrid`

- Mới `engine/viguard_engine/fusion.py`: bỏ trùng y hệt, gom cụm chồng lấn (chung ≥ 1 ký tự), ghi nguồn. Không chọn, không loại.
- Mới `chon_ket_qua.py`: chọn ranh giới theo tiêu chí 1 (nguồn luật hoặc OpenMed loại số qua kiểm hình thức), 2 (hai mô hình cùng
  ranh giới), 3 (ranh giới sạch), 5 (ưu tiên nguồn theo loại), 6 (hợp các khoảng + cờ `xung_dot`); chọn loại theo tiêu chí 4 (nhãn
  trường đứng trước, có dấu và không dấu), 5, 6. Cụm chỉ có một khoảng thì chọn luôn. Cờ `dong_thuan` tính cho từng khoảng đã chọn:
  một ứng viên GLiNER và một ứng viên OpenMed chồng trực tiếp ≥ 50% khoảng ngắn hơn (lần duyệt đầu tính theo cả cụm nên một tên chạm
  rìa một địa chỉ cũng thành đồng thuận; đã sửa). Ứng viên mô hình bị loại vì chồng lên khoảng đã chọn mà còn phần nằm ngoài thì thành
  "cần duyệt" (lần duyệt đầu thấy phần này bị bỏ hẳn; đã sửa).
- Mới `dinh_tuyen.py`: tự che (tiêu chí 1, có GLiNER đạt ngưỡng, đồng thuận, xung đột) hoặc cần duyệt (một mô hình loại chữ, OpenMed
  loại số không qua kiểm, GLiNER dưới ngưỡng đứng một mình, `NGAY_SINH`/`DINH_DANH`, phần thừa). `bao_dam_chua_cu`: tập tự che cuối
  luôn chứa tập tự che của luồng cũ (theo ký tự).
- `detect.py`: tách `_rule_entities`, `_link_and_propagate` (`detect()` không đổi kết quả); thêm `HybridResult`, `detect_hybrid`
  (ba nguồn → loại trừ → tách số định danh → Fusion → chọn → định tuyến → bảo đảm chứa phần cũ → W1 → lan che → chỗ cần duyệt không
  chồng nhau, tính lại `che_mot_phan`). `_carve_identifiers` giữ nguồn và cờ. `Suspect` chuyển sang `entities.py`, thêm `source`.
  `validators.py` thêm `form_ok`, `is_valid_date` (chuyển từ `second_detector`).
- Test mới `engine/tests/test_lai.py` (37 test, mô hình giả): bốn trường hợp của kế hoạch, thứ tự tiêu chí, từng hàng định tuyến, và trên
  240 câu giả có hạt giống: chứa phần cũ, không chồng lấn, không mất ứng viên mô hình, chỗ cần duyệt không chồng nhau.
- Kiểm thử chạy lại: engine 435 qua/3 bỏ qua; `scripts/kiem_thu.sh` toàn bộ qua. Chưa chạy mô hình thật. Chưa commit.

## 11/12/2026 — CK07b: ba nguồn của kiến trúc lai (ứng viên GLiNER dưới ngưỡng, nguồn OpenMed)

- `entities.py`: thêm `EntitySource.OPENMED`, trường `Entity.flags` (tuple, mặc định rỗng; luồng cũ không gắn cờ nên kết quả không đổi).
- `ner.py`: tách lõi `_model_entities`; `detect_with_model` giữ nguyên đầu ra. Hàm mới `gliner_candidates(..., floor=0.30)` trả thêm
  ứng viên có điểm từ sàn tới dưới ngưỡng nhãn, mang cờ `duoi_nguong`. Nhóm đạt ngưỡng và nhóm dưới ngưỡng nối địa chỉ riêng, để tập
  đạt ngưỡng đúng bằng `detect_with_model` (lần duyệt đầu phát hiện việc nối chung làm địa chỉ đạt ngưỡng dài ra; đã sửa, có test).
  Đã đọc mã GLiNER 0.2.30 (`decoding/decoder.py`, `greedy_search` theo điểm giảm dần, `flat_ner=True`): hạ ngưỡng gọi mô hình không
  làm mất khoảng đạt ngưỡng.
- `second_detector.py`: tách lõi giải mã `_decode_candidates`; `find_suspects` giữ hành vi. Hàm mới `openmed_candidates` (Nguồn 3):
  mọi dự đoán đã ánh xạ, không lọc theo lớp 1, không lọc luật, có loại trừ, trả cả `NGAY_SINH`, `DINH_DANH` (định tuyến quyết).
- Test mới `engine/tests/test_nguon_lai.py` (mô hình giả). Kiểm thử chạy lại: engine 398 qua/3 bỏ qua; toàn bộ `scripts/kiem_thu.sh`
  (eval 89, backend 112, web 6) qua. Chưa chạy mô hình thật. Chưa commit.

## 11/12/2026 — Bắt đầu viết mã kiến trúc lai (CK07): nhánh mới, chốt quyết định kỹ thuật

- Trưởng nhóm giao xây dựng lại hệ thống theo kiến trúc lai Q17. Nhánh mới `feat/CK07-nhan-dien-lai` tách từ `8832512`
  (đã nằm trong `main` qua PR #24, `7f57e9a`).
- Đối chiếu kế hoạch với mã thấy 20 chỗ chưa định nghĩa hoặc chưa khớp (ví dụ OpenMed không có nhãn MST/CCCD; ViGuard không có loại
  ngày sinh; chưa định nghĩa "chồng lấn"; chưa có tên cờ; `find_suspects` lọc theo lớp 1). Đã chốt 18 quyết định kỹ thuật, ghi ở mục
  "Quyết định kỹ thuật khi viết mã" của `docs/phuong-an-lai-openmed-gliner.md`: cờ toàn hệ thống `VIGUARD_HYBRID` (mặc định tắt tới
  CK07f), hàm vào riêng `detect_hybrid` (giữ `detect()`), thứ tự ba nguồn → tách số định danh → Fusion → chọn → định tuyến → bảo đảm
  chứa phần tự che cũ → W1 → lan che; hợp đồng API chỉ thêm trường. Việc trưởng nhóm cần chốt vẫn ở mục 11.
- Chỉ đổi tài liệu, chưa đổi mã.

## 11/12/2026 — README thêm luồng xử lý một tài liệu (kiến trúc lai); gộp vào `main`

- Trưởng nhóm xem trang GitHub và thấy README vẫn là kiến trúc cũ. Lý do: commit `45b0ae3` mới ở nhánh `fix/docx-hop-chu-trung`, còn
  trang chủ hiện nhánh `main`. Theo yêu cầu, đã mở PR #23 (`fix/docx-hop-chu-trung` → `main`) qua GitHub API và gộp (`57fa5e1`).
  Trước khi gộp đã kiểm tra nội dung sau gộp giống hệt `45b0ae3` (đã qua hook kiểm thử).
- README, mục kiến trúc lai: thêm sơ đồ `lai-luong-tai-lieu.png` và 10 bước xử lý một tài liệu, ghi rõ các bước mới chưa triển khai.
  Chỉ đổi tài liệu.

## 11/12/2026 — Q17 triển khai hoàn toàn: cập nhật tài liệu, thư mục sơ đồ, sơ đồ kiến trúc chỉ ghi tiêu đề

Trưởng nhóm quyết định **triển khai hoàn toàn** kiến trúc lai: kiến trúc lai thay lớp 1 tự che + lớp 2 gợi ý và thành đường chạy
chính của sản phẩm. Lượt này chỉ đổi tài liệu, sơ đồ và thư mục; **chưa viết mã, chưa đo**, số đã báo cáo (của kiến trúc cũ) không đổi.
Chưa commit.
- **Phương án Q17** (`docs/phuong-an-lai-openmed-gliner.md`): trạng thái "triển khai hoàn toàn". Trong lúc phát triển (CK07b–CK07e)
  kiến trúc lai nằm sau cờ; tới CK07f bật mặc định, gỡ lớp 2 cũ và `docker-compose.lop2.yml`. CK07a đổi từ "cổng dừng" thành **đo
  nền**: nếu khoảng bổ trợ nhỏ thì phần thêm đi vào "cần duyệt" thay vì tự che. Dự phòng: nếu tới CK07f kiến trúc lai làm tăng lộ so
  với bản cũ thì bản cũ vẫn dùng cho demo. Thêm bảng **tệp và thư mục sẽ thêm hoặc sửa**: engine (`entities.py`, `ner.py`,
  `second_detector.py`, mới `fusion.py`, `chon_ket_qua.py`, `dinh_tuyen.py`), backend/openapi, web, deploy, eval. Tên tệp mới là đề xuất.
- **Kế hoạch, tiến độ, README, thuật toán, tài nguyên**: sửa theo quyết định trên. README đặt kiến trúc lai làm mục kiến trúc chính
  thức (ảnh `lai-kien-truc.png`), ghi rõ mã hiện tại vẫn chạy luồng 5 bước cũ.
- **Thư mục sơ đồ:** 4 ảnh của luồng cũ (`kien-truc`, `luong-tai-lieu`, `luong-nhan-vien`, `tong-quan-gon`) chuyển vào
  `docs/so-do/truoc-q17/` (git mv). `luong-quan-tri.png` giữ chỗ cũ vì không đổi theo Q17. Sửa mọi liên kết.
- **Sơ đồ kiến trúc lai** (`LaiMain`, theo yêu cầu): mỗi thẻ chỉ ghi tiêu đề, bỏ chú thích chữ nhỏ và tên tệp `.py`; bố cục thu gọn
  (2012×1230). Script thêm `Board.tcard()` (thẻ chỉ tiêu đề) và bỏ dòng mô tả khi để trống.
- **Giữ chỉnh tay của trưởng nhóm trên canvas:** trưởng nhóm đã sửa tiêu đề `LaiPipeline` ("Luồng xử lý một tài liệu - nhận diện lai")
  và `LaiSimple` ("ViGuard - nhận diện lai (tổng quan)", bỏ dòng mô tả và dòng ghi chú cuối). Đã đưa vào `scripts/ve_so_do.py`. So nội
  dung sau khi sinh lại: phần thân khớp bản trên canvas. Tiêu đề `LaiMain` đổi theo cùng kiểu. Canvas chỉ đăng lại `LaiMain` và chỉ mục.
- **Ngoài repo:** tạo `ViGuard_Prompt_Claude_Pro_v3_Benchmark.md` từ v2 (giữ nguyên v2). Các thay đổi chính: hiện trạng có lớp 2 và số
  đo; OpenMed Base-184M `7960bf5` đã tải; Fusion chỉ gom, bộ luật chọn theo 6 tiêu chí, định tuyến; H′ thay H; F, I đề xuất bỏ; thêm
  chỉ số gánh duyệt; đối chiếu CP00–CP10 với CK07a–g. Ví dụ "FPT" (tên công ty thật) thay bằng tên giả.
  `ViGuard_CongNghe_ThuVien_MoHinh.docx` ghi Q17 đang triển khai.

## 11/12/2026 — Chốt kiến trúc nhận diện lai Q17 (OpenMed + GLiNER + bộ luật), vẽ lại sơ đồ, cập nhật kế hoạch

Trưởng nhóm đề xuất đưa đầu ra của OpenMed và GLiNER qua lớp luật ViGuard để hợp nhất và bù chỗ thiếu, rồi **chốt kiến trúc
lai**. Lượt này chỉ đổi tài liệu và sơ đồ; **không sửa mã engine/backend/web, không đo lại**, số đã báo cáo không đổi. Chưa commit.
- **Đánh giá trước khi chốt** (chỉ dựa trên số đã có): hai mô hình bù nhau ở mức che (tài liệu thật: lộ hoàn toàn 6,3% → 0,5%;
  định danh trực tiếp lộ, không xét loại 12,2% → 1,5%) nhưng không bù ở độ chính xác (F2 0,706 → 0,655 khi chấp nhận hết).
  Khi đọc `eval/do_bo_do_thu_hai.py` thấy tỉ lệ "chạm đáp án" 17,3%/29,8% đo lỏng (chạm 1 ký tự, không xét loại), còn F2 đo chặt.
  Mỗi khoảng thêm vào chỉ làm F2 tăng khi độ chính xác chặt của phần thêm lớn hơn F2/5. Ngoài ra `accept_suspects` thay thực thể khớp
  đúng bằng gợi ý lệch biên. Điểm yếu hai mô hình trùng nhau ở họ tên.
- **Kiến trúc đã chốt** ([`docs/phuong-an-lai-openmed-gliner.md`](phuong-an-lai-openmed-gliner.md)): ba nguồn (luật; GLiNER
  kể cả ứng viên dưới ngưỡng; OpenMed) → **Fusion chỉ gom** cụm, bỏ trùng y hệt, ghi nguồn, cờ đồng thuận → **bộ luật chọn**
  theo 6 tiêu chí (kiểm hợp lệ, đồng thuận, ranh giới sạch, nhãn trường, ưu tiên nguồn theo loại, không quyết được thì che cả hai
  và gắn cờ) → **định tuyến** tự che / tự che + cờ / cần duyệt. Phần tự che hiện tại giữ nguyên, chỉ thêm. Lý do không chọn theo
  điểm ở Fusion: điểm hai mô hình khác thang. Không dùng lại nguyên `_resolve_overlaps` vì hàm này cho khoảng dài hơn thắng.
- **Sơ đồ:** `scripts/ve_so_do.py` thêm màu "lai" và 5 artboard (`LaiMain`, `LaiPipeline`, `LaiFusion`, `LaiUserFlow`,
  `LaiSimple`) → `docs/so-do/lai-*.png`, `html/Lai*.html`, `canvas/project/Lai*.dc.html`. 5 sơ đồ cũ đổi tiêu đề thành "hiện trạng"
  (chỉ đổi tiêu đề/mô tả, đã đối chiếu diff); luồng quản trị không đổi. Script chạy không cảnh báo tràn hoặc chồng thẻ; PNG chụp
  bằng Edge không giao diện và đã xem lại, sửa 2 nhãn bị mũi tên cắt và chữ ngắt dòng ở bản gọn.
  Canvas trên claude.ai (cùng link cũ) đã đăng lại đủ 10 artboard: hàng trên là kiến trúc lai, hàng dưới là hiện trạng. Trước khi
  đăng đã so mã băm: bản trên canvas khớp bản đã commit, không có chỉnh tay.
- **Tài liệu ngoài repo:** `ViGuard_CongNghe_ThuVien_MoHinh.docx` (thư mục gốc SSIIC) thêm dòng OpenMed vào bảng mô hình, đoạn
  mô tả Q17 và ghi chú giấy phép dữ liệu huấn luyện OpenMed chưa kiểm. Dòng ngày ghi rõ các mục khác chưa đối chiếu lại sau 08/12
  (ví dụ PyMuPDF/openpyxl vẫn ghi "CK" dù đã dùng ở Vòng Loại).
- **Kế hoạch:** thêm Q17 vào bảng quyết định; CK07 tách thành CK07a–CK07g (13/12–31/12). CK07a đo thử khoảng bổ trợ trên VL03 là
  cổng dừng. Cập nhật `docs/tien-do.md`, `README.md` (mục kiến trúc lai, dòng lớp 2), `docs/so-do/README.md`,
  `docs/thuat-toan-va-cong-nghe.md` (mục 8), `docs/tai-nguyen.md` (dòng OpenMed vốn còn ghi "chưa chạy, chưa tích hợp").
- **Còn chờ trưởng nhóm chốt:** Base-184M hay Small-44M; tập kiểm thử sạch (dữ liệu thật đã dùng làm kiểm thử nên số của kiến trúc
  lai trên đó chỉ là thăm dò); bỏ cấu hình F/I; ngưỡng ứng viên GLiNER; cách nêu trong hồ sơ Vòng Loại.

## 11/12/2026 — Thử bộ lọc luật cho gợi ý lớp 2 và so với lớp 2 không lọc (thăm dò, bộ giả VL03)

Trưởng nhóm hỏi có nên kết hợp lớp 2 với luật như lớp 1 và muốn thử so với cấu trúc cũ. Chưa commit.
- **Mã:** `second_detector.py` thêm `SUSPECT_RULES = (trung, hinh_thuc, ngu_canh)`, `filter_suspects()` và tham số
  `find_suspects(..., rules=None)`. Mặc định `None` = không lọc, nên backend/web/số đã báo cáo không đổi. `trung`: bỏ gợi ý trùng
  giá trị với thực thể lớp 1; `hinh_thuc`: số thẻ qua Luhn, ngày sinh là ngày thật, SĐT/STK/CCCD đúng dạng, email đủ tên miền;
  `ngu_canh`: tên cần viết hoa ≥2 từ hoặc đứng sau danh xưng/nhãn, tổ chức cần loại hình pháp lý/nhãn, địa chỉ cần số hoặc từ
  địa giới. Mẫu ngữ cảnh viết không dấu, so khớp trên văn bản đã bỏ dấu. Engine 384 qua/3 bỏ qua (thêm 33 test câu giả).
- **Đo:** `eval/do_loc_lop2.py`, chạy trong Docker `--network none` (image `viguard-api:vl18`, mã bind-mount chỉ đọc), cùng
  cấu hình chính `first`/0,5, cùng đầu vào cho mọi biến thể. Lượt 1 tái hiện đúng số cũ (47 gợi ý, 29,8%, F2 0,913).
  Kết quả: `eval/runs/loc_lop2_luot1` (gốc), `eval/runs/loc_lop2_luot2` (sau sửa).
- **Lượt 1 lộ một lỗi thiết kế của tôi:** mẫu ngữ cảnh viết có dấu nên văn bản không dấu mất 25 gợi ý đúng (15 địa chỉ). Sửa
  thành so khớp không dấu rồi chạy **lượt 2**; chỉ sửa chỗ này, không chỉnh luật khác theo kết quả. Số dưới là lượt 2.
- **Kết quả (bản gốc có dấu, 12 tài liệu/204 thực thể):** không lọc → cả ba nhóm: gợi ý 47 → 28 (3,9 → 2,3/tài liệu), độ chính xác
  29,8% → 35,7% (KTC95 chồng nhau), mất 4 gợi ý đúng, lộ hoàn toàn sau chấp nhận hết 0,5% → 2,0%, che kín 99,0% → 97,5%,
  che thừa 6,0% → 5,2%, F2 chặt 0,913 → 0,919. Không dấu: 100 → 55 gợi ý, 54,0% → 70,9%, mất 15 gợi ý đúng, lộ hoàn toàn
  2,5% → 4,9%, F2 0,683 → 0,710. `trung` không đổi gì; `hinh_thuc` gần như trung tính; phần đổi nằm ở `ngu_canh`.
- **Đọc kết quả:** luật bỏ đúng các mảnh rác ("Court", "Trade", "Tòa", "Bên A", "Liên Bộ") nhưng cũng bỏ tên riêng đứng một mình
  ("Hiếu", "Linh"), địa danh không có từ địa giới ("Dĩ An, Bình Dương") và một email dính chữ lạ ở đầu. Đánh đổi: bớt nhiễu
  ~40% nhưng mất một phần khả năng cứu sót. Bộ giả đã dùng để phát triển luật lớp 1 và số gợi ý đúng chỉ 14 (gốc), nên
  chỉ là thăm dò. **Chưa đo trên dữ liệu thật** (trưởng nhóm tự chạy Colab nếu muốn). Chưa nối backend/web, chưa đổi số báo cáo.

## 11/12/2026 — "Nhân viên" bị bắt là họ tên (lọc từ chỉ vai trò)

Trưởng nhóm chụp giao diện: "Nhân viên"/"nhân viên" (nhãn AI = GLiNER, lớp 1) hiện trong danh sách Họ tên. Nguyên nhân:
bộ lọc cụm chung `_GENERIC_TERMS` ở `ner.py` có "người lao động", "khách hàng"... nhưng thiếu "nhân viên".
Sửa: thêm "nhân viên", "cán bộ", "cán bộ nhân viên", "cán bộ, nhân viên", "nhân sự" (so khớp trọn cụm nên
"Nhân viên Nguyễn Mạnh Chiến" vẫn giữ tên). Test: `test_worker_role_words_are_not_names`,
`test_real_name_after_worker_role_is_kept` (câu giả). Engine 352 qua/3 bỏ qua. **Đây là sửa từ một ca quan sát trên tài liệu
thật, không đo lại và không dùng để nói số đo tăng.** Docker chưa build lại. Chưa commit.
Cùng ảnh: địa chỉ "…Việt Nam Mã số thuế 0109790356" nuốt luôn MST (vẫn che, nhưng gán nhãn Địa chỉ); chưa sửa.

## 11/12/2026 — Làm 7 việc sau đánh giá tổng thể: định danh, lan che, customXML, kiểm tra sau khi che, công cụ đo

Trưởng nhóm đồng ý làm cả 7 việc trong lộ trình "trước Chung kết" của bản đánh giá tổng thể. Chưa commit. **Mọi luật mới
chưa được đo trên dữ liệu thật.** Tập kiểm thử thật đã khóa và đã xem kết quả, nên chỉ đo lại được trên tài liệu mới.

**Báo cáo SSIIC (gitignore).** Thêm một câu cuối đoạn "Nhóm định danh trực tiếp…" ở mục 4.4.7: 27,3% tính theo từng loại,
nên CMND/MST bị nhận thành CCCD (vẫn được che) cũng bị đếm là lộ; vì vậy đây là cận trên. Đã cập nhật mục lục và xuất lại
PDF (41 trang, câu mới ở trang 32). Phần Kết luận vẫn nhắc "27,3%" mà chưa có chú thích này. Bản trước khi sửa giữ ở
thư mục tạm của phiên.

**Việc 1: tính lại tỉ lệ lộ không xét loại.** `eval/phan_tich_khong_xet_loai.py` đọc `predictions/` của một lượt
`kiem_dinh_b` và ghi `bao_cao.md` + `ket_qua.json`, chỉ có số đếm. Nội dung tính:
- theo loại (như M11);
- không xét loại;
- gộp CMND/CCCD/MST 12 số thành "số định danh";
- phân rã từng loại đáp án: che đúng loại / che khác loại / lộ một phần / lộ hoàn toàn;
- KTC theo họ mẫu.

Đây là phân tích hậu kiểm, không sửa `kiem_dinh_b.py`, không đổi mã băm đã khóa. 4 test.

Đã chạy trên `kiem_dinh_b_1` (epoch1, test/goc). Trưởng nhóm tải ZIP về máy, agent chạy script và chỉ đọc bảng số đếm.
Kết quả định danh trực tiếp, 205 đáp án:

| Cấu hình | Lộ hoàn toàn theo loại | Lộ hoàn toàn không xét loại | KTC 95% (họ mẫu) |
|---|---|---|---|
| ViGuard A2 | 27,3% (56) | **12,2% (25)** | 4,5–19,9% |
| A2 + lớp 2 chấp nhận hết | 20,0% | **1,5% (3)** | 0–3,0% |
| Regex+GLiNER | | 12,2% | |

- ViGuard còn sót thật: 16 SĐT, 6 MST, 3 CMND.
- Che đúng chỗ nhưng sai loại: CMND→CCCD 9, MST→CCCD 13, MST→DIA_CHI 8 (luật địa chỉ nuốt MST; việc 3 nhắm đúng lỗi này).
- Lớp 2 cứu 15/16 SĐT; MST và CMND mỗi loại chỉ còn 1.
- Ước tính thô 16,6% trong bản đánh giá là sai: 8 MST bị tính là sót thật ra đã được che dưới loại DIA_CHI.

**Việc 2: luật định danh** (`validators.py`, `detect.py`, `labeled_ids.py`).
- Thêm số di động 11 chữ số đầu cũ (012x, 016x, 0186, 0188, 0199). Cần từ khóa.
- Thêm luật số bàn `02x` (63 mã vùng; **danh sách chưa đối chiếu tay**), mã vùng cũ, tổng đài 1800/1900.
  **Mặc định tắt** (`policy["landline_numbers"]`). Lý do: khi so với HEAD trên VL03, luật này bắt thêm "tổng đài 1900
  6868" và "Hotline 028 3780 1122" của công ty, trong khi `eval/huong-dan-gan-nhan.md` ghi rõ số bàn/tổng đài của tổ
  chức không gán SDT. Nhận định trong bản đánh giá rằng "SĐT sót do thiếu số bàn" là suy đoán, chưa có bằng chứng.
- MST thêm dạng nhóm 4-3-3 và MST theo nhãn: viết tách từng chữ số, có gạch chi nhánh. Khi nhãn đứng sát số thì nhận
  cả số sai chữ số kiểm tra. MST cá nhân 12 số (Thông tư 86/2024/TT-BTC) mang loại MST.
- CMND thêm 12 số và dạng nhóm số. "cmnd" bỏ khỏi từ khóa của CCCD.
- Với luật mặc định, dự đoán chỉ bằng luật trên 12 tài liệu VL03 **trùng hệt HEAD**.

**Việc 3: tách định danh khỏi thực thể chồng lên** (`_carve_identifiers` trong `_resolve_overlaps`). Luật địa chỉ và
luật tên doanh nghiệp không còn nuốt được một định danh nguồn REGEX: thực thể chữ bị cắt thành mảnh, chỉ giữ mảnh có
ít nhất 2 chữ cái và không phải tên trường.

**Việc 4: lan che + kiểm tra sau khi che.**
- `engine/viguard_engine/propagate.py` (mới) che mọi lần xuất hiện khác của giá trị đã nhận. Tắt bằng
  `policy["propagate_values"]`.
- `docx_mask._verify_no_residual` đọc lại mọi phần XML của gói đã xuất. Nếu giá trị đã che còn nhiều hơn số lần người
  dùng chủ động giữ thì không xuất (`DocxRejected`, backend trả 422).
- Thử trên 12 tệp VL03 và 4 tệp đề cương/báo cáo Word của chính nhóm, ở cả hai chế độ: không từ chối nhầm tệp nào,
  dưới 1,1 giây mỗi tệp, Word mở được các bản xuất.

**Việc 5: customXML.**
- Kho `customXml/`/`customXML/` (Google Docs, kể cả UTF-16) bị bỏ hẳn khỏi gói, cùng rels, Content_Types và
  `w:dataBinding`, thay vì từ chối cả tệp. Chỉ cảnh báo khi kho có chữ: kho danh mục tham khảo rỗng của mẫu Word mặc
  định bỏ lặng lẽ (trước đó test backend `test_anonymize_file_returns_masked_docx` lỗi vì cảnh báo thừa này).
- Cập nhật `docs/openapi.yaml`.
- Chưa thử tệp Google Docs thật: trưởng nhóm tự thử một tệp trên giao diện.

**Việc 6a: tiện ích với LLM** (`eval/do_tien_ich_ai.py`).
- Dữ liệu: bộ giả VL03.
- Điều kiện: gốc / che theo đáp án / che theo ViGuard / xóa trắng `[DA_CHE]`, tùy chọn hỏi lại bản gốc.
- Chỉ số: chrF, token F1, tỉ lệ giữ dữ kiện, mã bịa, giá trị lọt vào đầu ra.
- Chỉ gọi máy chủ cục bộ kiểu OpenAI (Ollama, llama.cpp, vLLM); địa chỉ ngoài máy bị từ chối nếu không có cờ.
- Máy này không có LLM cục bộ (GPU 4 GB), nên **chưa chạy**. 4 test dùng mô hình giả.

**Việc 6b: thử nghiệm người duyệt.**
- `docs/thu-nghiem-nguoi-duyet.md` gồm giao thức (đối trọng trong từng người, 6–10 người, 4 tài liệu giả, chỉ số
  chính là lộ hoàn toàn) và mục đạo đức.
- `eval/cham_nguoi_duyet.py` tạo phiếu phân công cân bằng và chấm bản Word xuất ra: căn theo từ với bản gốc, tính che
  kín/lộ/che thừa, so cặp trong từng người bằng bootstrap + hoán vị dấu chính xác.
- **Chưa có người tham gia.** 4 test.

**Việc 7: đối chứng Presidio** (`eval/do_presidio.py`, CK16).
- Cấu hình `presidio_mac_dinh`: Presidio 2.2.366, spaCy en_core_web_lg.
- Cấu hình `presidio_vn`: mẫu regex tiếng Việt kèm ngữ cảnh, email/thẻ có sẵn, GLiNER cắt đoạn và ngưỡng như ViGuard.
- Đã cài Presidio/spaCy theo `constraints.txt` vào venv đo đạc tạm (ngoài repo) và chạy trên VL03. Kết quả ở
  `eval/runs/presidio/` (gitignore).
- Kết quả F2 khớp chặt trên VL03, đây là số thăm dò, bộ giả thiên về ViGuard:

  | Cấu hình | F2 | KTC 95% | Lộ hoàn toàn |
  |---|---|---|---|
  | Presidio mặc định | 0,312 | 0,24–0,40 | 23,0% |
  | Presidio tiếng Việt | 0,640 | 0,53–0,74 | 14,2% |
  | Regex+GLiNER | 0,853 | | 7,8% |
  | ViGuard | 0,914 | 0,89–0,94 | 3,9% |

  Presidio tiếng Việt thua chủ yếu ở biên địa chỉ: recall chặt 0, recall chồng lấn 0,88. MA_DU_AN cần chính sách
  phòng ban, không nạp vào Presidio. Số của ViGuard và Regex+GLiNER bằng đúng lượt 11/12 trước khi sửa luật, tức luật
  mới không đổi kết quả VL03.

**Kiểm thử** (`scripts/kiem_thu.sh` thêm 4 tệp test eval mới vào danh sách): engine 347 qua/3 bỏ qua (thêm `test_dinh_danh_bo_sung.py` 24, `test_docx_kiem_tra_sau_che.py` 7); eval 89
qua/4 bỏ qua (thêm 15; test Presidio thật qua trong venv đo đạc); backend 112 qua/3 bỏ qua; web 6 qua. Docker chưa build lại. Không
đọc tài liệu thật, nhãn thật hay `errors_PRIVATE`.

---

## 11/12/2026 — Vẽ lại sơ đồ kiến trúc và luồng người dùng trên claude.ai

- Canvas https://claude.ai/artifact/DLa6j3P5zZDu6kDDVWXsLm cập nhật 5 artboard: Kiến trúc hệ thống (thêm lớp 2 OpenMed, chữ ký S1/S2, W1/W2 trong nhận diện, gợi ý chính sách P1/W3, tệp compose `.lop2.yml`, hướng phát triển LLM cục bộ + RAG), Luồng xử lý một tài liệu (thêm bước 5b lớp 2), **mới** Luồng người dùng · Nhân viên (9 bước, làn người dùng/web/hệ thống) và Luồng người dùng · Quản trị chính sách (soạn nháp, gợi ý, quét thử, áp dụng), bản gọn.
- Dựng từ mã hiện tại (`backend/app/main.py`, `engine/viguard_engine/`, `web/src/components/`, `deploy/`), không đọc tài liệu thực. Không sửa mã trong repo; script sinh nằm ở scratchpad phiên Claude (tạm).
- Ghi chú: tệp `second_detector` mặc định tắt nên vẽ nét đứt; hai bước "Staff không mở được trang Chính sách" suy từ `isAdmin` trong `App.tsx`.
- Đưa lên Git: `scripts/ve_so_do.py` (script sinh, thay bản ở scratchpad), `docs/so-do/` gồm 5 ảnh PNG, `html/`, `canvas/` và README. Chụp PNG bằng Edge không giao diện, đã xem lại từng ảnh. Không đổi mã engine/backend/web, không chạy test.
- README tổng viết lại lần 2 (phát hiện còn nội dung cũ): bỏ câu "chưa đo riêng", thêm mục "Kết quả đo" (bộ giả VL03 cạnh kiểm định tài liệu thật 10/12, nêu thẳng: không hơn Regex+GLiNER, định danh trực tiếp còn lộ ~27%, W1/W2 chưa thấy tác dụng, lớp 2 chỉ là gợi ý), đổi "ba lớp" thành "lớp 1 từ ba nguồn" để khỏi nhầm với lớp 2, thêm dòng Chữ ký, `scripts/`, `find_suspects`, lệnh compose có lớp 2, sửa mốc thời gian (bỏ Beta 27/12 và 'dừng thêm tính năng 03/01' không có trong thể lệ; Beta 13–23/12 là kế hoạch nội bộ). `deploy/README.md`: thêm lớp 2, sửa 'chỉ che .docx'.
- README tổng (lần 1): giữ ảnh khái niệm `docs/architecture.png`, thêm mục "Sơ đồ chi tiết" (4 sơ đồ mới + link canvas), bổ sung lớp 2 vào bước 4 và bảng trạng thái (số đo thăm dò kèm giới hạn), thêm `docs/so-do/` vào bảng cấu trúc repo.

## 11/12/2026 — Cập nhật báo cáo SSIIC (Word + PDF) với bộ dò thứ hai

- Sửa tại chỗ `docs/bao-cao/BaoCao_SSIIC_ViGuard_DT36.docx` (bản 08:41 ngày 11/12 giữ nguyên các chỉnh sửa tay, không dựng lại từ mẫu), xuất lại PDF bằng Word; hai tệp gitignore vì có MSSV. Bản sao trước khi sửa ở thư mục tạm của phiên.
- Thêm: mục 3.3.6 (bộ dò thứ hai tùy chọn), mục 4.4.11 + Bảng 4.12/4.13 + Hình 4.11 (kết quả thăm dò từ `results.json` tổng hợp, ngoài các so sánh đăng ký trước), một đoạn hạn chế, cập nhật Kết luận/Hướng phát triển, tài liệu tham khảo [18], [19]; Bảng 3.1 và Bảng 4.2 cập nhật (engine 316, backend 112, giao diện 6, bộ đánh giá 75, tổng 509 thay 487).
- Giữ đúng giới hạn: 0,5% lộ hoàn toàn là cận trên khi chấp nhận hết, F2 giảm 0,706 → 0,655, 83% gợi ý là báo nhầm, MST/CMND chưa cứu, chưa đo người duyệt, ngưỡng 0,75 chưa đo, giấy phép dữ liệu huấn luyện OpenMed chưa kiểm.
- Cập nhật mục lục/danh mục hình/bảng bằng Word (41 trang, trước là 34); mục "3.6 Thiết kế API" từng còn trong mục lục cũ nhưng không có trong thân tài liệu, nay đã biến mất khỏi mục lục. Không đọc `errors_PRIVATE`, nhãn hay tài liệu thật.

## 11/12/2026 — Build lại api + web có lớp 2, bật bằng tệp compose riêng

- Trưởng nhóm mở http://127.0.0.1:8080 (bản Docker cũ) và không thấy gợi ý. Đã build lại `viguard-api:vl18` và `viguard-web:vl18` từ mã mới, thêm `deploy/docker-compose.lop2.yml` (chỉ đặt `VIGUARD_SECOND_DETECTOR_PATH=/models/openmed-pii-vi`; `docker-compose.yml` giữ nguyên nên lớp 2 vẫn mặc định tắt). Khởi động: `docker compose -f docker-compose.yml -f docker-compose.ocr.yml -f docker-compose.lop2.yml up -d`; launcher `mo_demo.ps1` chưa dùng tệp thứ ba. Image tag cũ bị ghi đè.
- Kiểm tra: health ok, quét văn bản giả qua nginx trả `suspects` (ngày sinh, số tài khoản). Chưa thử PDF/ảnh với lớp 2.
- **Ngưỡng lớp 2 cấu hình được:** trưởng nhóm thấy nhiều nghi ngờ sai (chữ IN HOA ở đầu mục hợp đồng bị nhận là họ tên, điểm 63–80%). Thêm `VIGUARD_SECOND_MIN_SCORE` (số trong (0, 1], mặc định 0,5 như engine, giá trị lạ thì dừng khởi động); `deploy/docker-compose.lop2.yml` đặt 0,75. Test `test_second_detector_min_score_...` (backend 112 qua/3 bỏ qua). Trên bộ giả, nâng 0,5 lên 0,7 giảm nghi ngờ 47 → 36, mất 1 chỗ đúng (14 → 13), độ chính xác 29,8% → 36,1% (khoảng tin cậy chồng nhau); ngưỡng không loại được hết nhiễu vì có chỗ sai ở 80%. **Chọn ngưỡng trên tập kiểm thử thật là chỉnh theo dữ liệu kiểm thử**: số báo cáo của lớp 2 vẫn là số ở ngưỡng 0,5; 0,75 chỉ là cài đặt trình diễn, chưa đo.

## 11/12/2026 — Bật Docker và đặt lại mật khẩu `quantri`, `nhanvien`

- Theo yêu cầu trưởng nhóm (mật khẩu cũ mất cùng thư mục tạm của phiên trước): bật Docker Desktop, mở cụm bằng `scripts/mo_demo.ps1` (không build, không tạo lại container; db, api, web khỏe), rồi đặt lại băm mật khẩu của hai tài khoản có sẵn trong container API bằng `auth.hash_password`. Hai tài khoản giữ nguyên vai trò (PolicyAdmin, Staff); mật khẩu mới ngẫu nhiên, đưa trực tiếp cho trưởng nhóm, không ghi tệp. Đăng nhập thử cả hai qua http://127.0.0.1:8080 đều qua.
- Image api hiện chạy là bản cũ, **chưa có lớp 2** (bản có `suspects` mới chạy được ở máy chủ thử trong venv, đã tắt). Đã tắt máy chủ thử và Vite do phiên này mở để trả cổng 8000.

## 11/12/2026 — Nối lớp 2 (bộ dò thứ hai) vào backend và giao diện để xem thử (chưa commit)

- **Yêu cầu:** trưởng nhóm muốn xem lớp kiểm định thứ hai chạy trên giao diện web.
- **Backend (`app/main.py`):** biến môi trường `VIGUARD_SECOND_DETECTOR_PATH` (**mặc định tắt**; đã đặt mà nạp lỗi thì dừng khởi động). Bật thì `/api/scan` và `/api/files/scan` trả thêm `suspects` (start, end, type, text, score, reason, covered); lớp 1 và `entities` không đổi, nhật ký vẫn chỉ ghi số đếm của lớp 1. Tắt thì `suspects` là mảng rỗng. `docs/openapi.yaml` thêm trường `suspects` và schema `Suspect`.
- **Web:** `SuspectPanel.tsx` (khung cam "Lớp 2 · cần bạn xem lại": ngữ cảnh, loại, lý do, điểm, nút Che / Bỏ qua / Che tất cả); chỗ nghi ngờ gạch chân nét đứt trong văn bản; "Che" dùng `addManual` (nuốt trọn thực thể chồng lấn), nên chỉ những chỗ người duyệt bấm mới vào danh sách che. Thêm nhãn NGAY_SINH, DINH_DANH. Không hiện ở Excel (chỉ quét).
- **Kiểm chứng:** backend 111 qua/3 bỏ qua (thêm 2 test: tắt mặc định → rỗng; bật bằng bộ dò giả → có nghi ngờ, `entities` không đổi); web 6 qua, TypeScript sạch. Chạy thật bằng GLiNER + OpenMed trong venv riêng của phiên, kho tài khoản/chính sách/nhật ký trong RAM (không PostgreSQL, tập lệnh ở thư mục tạm, không trong repo); chụp màn hình bằng Edge: văn bản giả cho 3 nghi ngờ (ngày sinh, số tài khoản mà lớp 1 bỏ sót, tên ngân hàng), bấm "Che" thì chỗ đó vào danh sách che.
- **Chưa làm:** Docker image chưa build lại/gắn mô hình OpenMed; PDF/ảnh chưa thử với lớp 2; không đo gánh nặng người duyệt ngoài số liệu đã có (11 nghi ngờ/tài liệu, độ chính xác 17%). Thay đổi chạm `main.py` và openapi nên cần cả nhóm duyệt trước khi gộp.

## 11/12/2026 — Đọc kết quả kiểm định thật có bộ dò thứ hai (chỉ tệp tổng hợp)

- **Nguồn:** trưởng nhóm chạy notebook (phiên `kiem_dinh_b_1`, 49 tài liệu, 589 thực thể) và tải thư mục về `Output check/`. Agent chỉ trích `results.json` và `criteria_verdict.json` của `analysis_test_epoch1`; **không mở** `errors_PRIVATE.csv`, `gold`, `predictions`, `inputs.json`, tệp zip xuất. Bản trích để ở thư mục tạm của phiên, không đưa vào repo.
- **C1–C8 (A2, không đổi so với lần 10/12):** C1 ĐẠT (lộ hoàn toàn 6,3%, cận trên 9,7% sát ngưỡng 10%); C2 CHƯA ĐẠT (F2 0,706, cận dưới 0,631); C3 CHƯA ĐẠT (hop-dong-tay-a 0,640); C4–C7 chưa đủ bằng chứng; C8 chưa đạt (CMND 0/12, MST 0,62, SDT 0,79).
- **Bộ dò thứ hai (thăm dò, chấp nhận hết):** lộ hoàn toàn 6,3% → 0,5% (Δ −5,8 điểm, KTC −9,2…−2,8, p Holm 0,007), che kín 82,9% → 89,6%, che theo thực thể qua mọi lần nhắc 81,6% → 89,7%; đúng chiều ở cả 4 nguồn. Giá phải trả: F2 chặt 0,706 → 0,655 (Δ −0,050, p Holm 0,007), độ chính xác 0,599 → 0,387, che thừa 1,4% → 3,2%, **11 nghi ngờ/tài liệu, độ chính xác nghi ngờ 17,3% (KTC 14,4–20,7%)**, 329/537 nghi ngờ dồn vào một nguồn (tay-a). Cận lý tưởng (dùng nhãn nên không đạt được thật) F2 0,747. Không dấu: lộ hoàn toàn 7,3% → 1,7%, F2 0,446 → 0,417.
- **Theo loại nghi ngờ:** DIA_CHI 57/91, SDT 17/21, DINH_DANH 3/3, nghi ngờ "che một phần" 51/56; nhiễu nhiều ở HO_TEN 7/282, TO_CHUC 7/103, NGAY_SINH 0/30. **Chưa cải thiện:** MST, CMND (bộ dò thứ hai không có loại này); định danh trực tiếp che kín 72,7% → 80,0%, vẫn lộ 20%.
- **Kết luận đã báo trưởng nhóm:** nâng cấp có hiệu quả về bảo vệ, không phải về F2; giữ ở tầng nghi ngờ mặc định tắt. Việc chọn loại nghi ngờ có độ chính xác cao rồi đo lại phải làm trên dữ liệu mới, không chỉnh trên tập kiểm thử này.

## 11/12/2026 — Notebook kiểm định thật thêm bộ dò thứ hai (chưa commit)

- **Yêu cầu:** trưởng nhóm quyết định đo lại các chỉ số trên dữ liệu thật bằng Colab, có bộ dò thứ hai.
- **Engine:** thêm `accept_suspects(entities, suspects)` vào `second_detector.py` (xuất ra `viguard_engine`): thực thể bị nghi ngờ phủ lên được thay bằng nghi ngờ; chỉ dùng để đo cận "chấp nhận hết", không đổi `detect()`. Test mới `test_accept_suspects_...` (engine: 19 qua/2 bỏ qua ở tệp này).
- **`eval/kiem_dinh_b.py`:** cấu hình mới `viguard_so2` (A2 + bộ dò thứ hai, chấp nhận hết; có cả biến thể không dấu), lưu `base_pred` và `suspects` trong từng bản ghi. Cận "lý tưởng" (`viguard_so2_ly_tuong`, chỉ nhận nghi ngờ chạm đáp án) suy ra lúc phân tích, không chạy thêm. `paired_stratified` nhận tham số `metric` (mặc định `f2`). Khối `results["second_detector"]`: số nghi ngờ/tài liệu, độ chính xác nghi ngờ kèm khoảng Wilson, theo loại và lý do, 4 so sánh cặp (tỉ lệ lộ hoàn toàn và F2, hai cận) hiệu chỉnh Holm trong họ 4 phép; **thăm dò, ngoài C1–C8 đã khóa**. Báo cáo in số đếm, không in nội dung.
- **`eval/notebook_worker.py`:** tùy chọn `second_detector` (mặc định tắt): tải revision ghim `openmed-pii-vi`, kiểm SHA-256 theo `mo_hinh.sha256`, warm-up bằng câu tổng hợp, ghi SHA vào `preflight_ok.json`, kiểm lại ở `require_ready`. Tải chạy không đặt `HF_HUB_OFFLINE`, sau đó nạp ngoại tuyến.
- **Notebook** `ViGuard_KiemDinh_ThongKe.ipynb` dựng lại (32 ô, phương án A): 8 cấu hình trên văn bản gốc + 3 trên không dấu. Mã nhúng đổi nên **phải dùng `RUN_ID` mới**, không dùng lại phiên đã đo.
- **Kiểm chứng:** eval 75 qua/3 bỏ qua (thêm kiểm tra bộ dò thứ hai giả trong luồng đầy đủ); engine 281 qua/4 bỏ qua (bỏ nhóm `test_custom` lỗi tên tham số quá dài trên Windows, có từ trước); thử đường `viguard_so2` bằng mô hình thật trên một câu giả: SHA đúng, ra nghi ngờ HO_TEN IN HOA như kỳ vọng. Không đọc dữ liệu thật, không chạy Colab.
- **Giới hạn:** tập thật đã là tập kiểm thử (không chỉnh luật); số bộ dò thứ hai không phải kiểm chứng độc lập vì ngưỡng 0,5 chọn từ bộ giả. Chưa nối backend/web/openapi.

## 11/12/2026 — Dọn tài liệu kế hoạch dư thừa

- **Xóa 4 tài liệu đã bị thay thế** (còn trong lịch sử Git): `phuong-an-can-chot-dot-2.md` (ảnh chụp 06/12, thay bằng `tien-do.md`), `phuong-an-pdf-excel.md` và `phuong-an-nang-cap-pdf-excel-20261209.md` (đã chốt, thay bằng `huong-dan-da-dinh-dang.md`), `ke-hoach-kiem-dinh-da-dinh-dang.md` (thay bằng phương án A trong notebook kiểm định).
- Gỡ các liên kết trỏ tới 4 tệp này ở `phuong-an-quyet-dinh.md`, `tien-do.md`, `kiem-dinh-thong-ke.md`, `ke-hoach-chia-du-lieu-va-kiem-dinh.md`. Xóa thư mục cache Python và tệp khóa Word `~$...v4.docx`. Không đổi mã.

## 11/12/2026 — Đo bộ dò thứ hai trên bộ giả VL03 (thăm dò, chưa commit)

- **Việc làm (theo yêu cầu trưởng nhóm):** dựng môi trường riêng ngoài repo (venv trong thư mục tạm, `pip install -c constraints.txt` gliner 0.2.30, torch 2.15.0, transformers 5.22.2, sentencepiece 0.2.1, protobuf 5.29.5; Python hệ thống không bị đổi). Lần chạy đầu lỗi `tiktoken` do thiếu `protobuf`/`sentencepiece` đúng bản; cài đúng theo `eval/requirements-benchmark.txt` thì GLiNER nạp được. Viết `eval/do_bo_do_thu_hai.py`, giao thức khóa trước khi chạy: cấu hình chính `first`, ngưỡng 0,5; ba cấu hình khác chỉ là độ nhạy; không chỉnh gì của ViGuard.
- **Hai lượt, giữ cả hai:** lượt 1 (trước sửa kỹ thuật) ở `eval/runs/bo_do_thu_hai_luot1_truoc_sua/` (50 nghi ngờ, chạm 14, độ chính xác 28,0%); lượt 2 sau khi sửa hai lỗi kỹ thuật ở `eval/runs/bo_do_thu_hai/` (47 nghi ngờ, chạm 14, độ chính xác 29,8%). Hai sửa trong `second_detector.py`: một năm đứng riêng ("2010") không phải ngày sinh (cần ≥6 chữ số); cụm số cắt về lõi chữ số ("0310567896/HĐVC" chỉ lấy "0310567896"); thêm 1 test, 18 qua/2 bỏ qua. Lỗi mất chữ đầu "TRẦN" trong "TRẦN THỊ HOA" **không phải lỗi mã**: xác suất của mô hình bị chia cho nhiều nhãn (USERNAME 0,34, O 0,21), không sửa.
- **Kết quả lượt 2, văn bản gốc (12 tài liệu giả, 204 thực thể):** ViGuard hiện tại F2 chặt 0,914, che kín 93,1%, lộ hoàn toàn 3,9% (8/204). Thêm bộ dò thứ hai (3,9 nghi ngờ/tài liệu): chấp nhận hết thì che kín 99,0%, lộ hoàn toàn 0,5% (1/204; KTC95 0,0–1,5%), che thừa 3,5% → 6,0%, F2 chặt 0,913; người duyệt lý tưởng thì F2 chặt 0,942, che thừa 3,5%. Số thực thể chưa che kín 14 → 2 (DIA_CHI 8→1, HO_TEN 5→1, TO_CHUC 1→0). Độ chính xác nghi ngờ 29,8% (KTC95 11,5–53,6%). **Không dấu:** che kín 77,9% → 86,3%, lộ hoàn toàn 10,8% → 2,5% (22 → 5 thực thể), lộ một phần không đổi (23), 8,5 nghi ngờ/tài liệu, độ chính xác 54,9%, F2 chặt 0,695 → 0,683 (hết) / 0,712 (lý tưởng). Bộ dò thứ hai đứng một mình F2 chặt 0,673 (gốc), kém Regex+GLiNER 0,853. Thời gian ≈1 giây/tài liệu CPU.
- **Điều cần ghi kèm:** (1) ViGuard hiện tại F2 0,914 / che kín 93,1% / lộ hoàn toàn 3,9% **khác số chính thức 07/12** (0,889 / 90,2% / 6,9%, commit `a3b1be7`) vì engine đã có W1, W2 và các sửa sau đó; chưa thay số chính thức, chờ trưởng nhóm quyết có đo lại VL03 hay không. (2) Nghi ngờ thừa chủ yếu là tiêu đề IN HOA nhận nhầm là tên ("HÒA XÃ HỘI", "ĐỒNG NGUYÊN TẮC", "LAO ĐỘNG"), tên ngân hàng công khai, ngày sinh (ViGuard chưa có loại này). (3) Phần lộ còn lại ở bộ giả đều là địa chỉ, họ tên, tổ chức; **không có** ca định danh số bị lộ (CCCD/MST/CMND đều 0), trong khi trên dữ liệu thật định danh trực tiếp lộ 27,3%: thí nghiệm này không có bằng chứng về loại đó. (4) Bộ giả do dự án sinh và đã dùng phát triển luật, mô hình thứ hai học từ dữ liệu tổng hợp, 12 tài liệu, chưa kiểm định ý nghĩa thống kê: không phải kiểm chứng độc lập, không thay số chính thức.

---

## 11/12/2026 — Bộ chuyển đổi cho bộ dò thứ hai, tầng "nghi ngờ" (chưa commit)

- **Mới:** `engine/viguard_engine/second_detector.py` (`find_suspects`, `Suspect`, `TokenClassifierModel`, giao diện `WordModel`), xuất ở `__init__.py`; test `engine/tests/test_second_detector.py`. **Không sửa** `detect()`, `Entity`, `ner.py`: mặc định không ai gọi, nên số đã báo cáo không đổi. Chưa nối vào backend/web/openapi (cần cả nhóm duyệt vì chạm hợp đồng dữ liệu).
- **Thiết kế rút từ thực nghiệm trên câu giả:** (1) 33/54 loại nhãn của mô hình chỉ có `B-`, không có `I-` (họ, tên đệm, tên, email, STK...): từ liền nhau cùng loại phải nối thành một cụm, nhãn `B-` chỉ mở cụm mới với loại có `I-` (hai số điện thoại liền nhau). (2) Offset token chứa dấu cách đứng trước: cắt. (3) Tiếng Việt, nhất là chữ IN HOA, bị chẻ vụn ("NGUYỄN" thành `' N'`,`'GUY'`,`'Ễ'`,`'N'`): gom về mức từ, lấy token con chữ-số đầu (`word_mode="first"`, mặc định) hoặc xác suất lớn nhất (`"max"`). (4) Cộng xác suất theo loại ViGuard (FIRSTNAME+MIDDLENAME+LASTNAME thành HO_TEN) vì mỗi nhãn riêng chỉ ~0,3. (5) Cắt cửa sổ 510 token gối 64, mỗi token lấy dự đoán ở cửa sổ xa mép nhất. (6) Trừ phần đã nằm trong thực thể hiện có: `sot` hoặc `che_mot_phan`; làm sạch danh xưng, vai trò hợp đồng, cơ quan nhà nước bằng `ner._clean`; nối địa chỉ bằng `ner._extend_addresses`; áp danh sách `exclude`.
- **Kiểm chứng:** 17 test mô hình giả qua; 2 test mô hình thật qua (đặt `VIGUARD_OPENMED_PATH`, câu giả, gồm văn bản >510 token buộc nhiều cửa sổ). Toàn engine trên Python hệ thống: 286 qua, 14 bỏ qua, 8 lỗi ở `test_custom.py` do tên test sinh tham số dài hơn 32767 ký tự vượt giới hạn biến môi trường Windows (có từ trước, không liên quan thay đổi này). Lỗi tự bắt khi viết: `_coverage` ghép số thay vì ký tự; cụm địa chỉ "12" bị loại trước khi nối.
- **Thử trên 4 câu giả (chỉ minh họa, không phải đo):** chạy với `detect()` **không có GLiNER** (máy này chưa cài `gliner`; không tự cài để khỏi làm lệch torch/transformers), nên chưa biết bộ dò thứ hai bắt thêm gì **so với ViGuard đầy đủ**. Bắt được tên IN HOA, ngày sinh, địa chỉ nhiều mảnh, STK, tổ chức. Lỗi thấy: "TRẦN THỊ HOA" chỉ ra "THỊ HOA" (mất chữ đầu, nếu người duyệt nhận thì sót "TRẦN"); văn bản không dấu yếu (địa chỉ nuốt "de ky ten", không bắt "Cong ty ABC"); "Vietcombank" bị gợi ý là tổ chức dù là tên công khai; chế độ `max` thêm "Phượng" (một phần mã dự án). ViGuard chưa có loại NGAY_SINH. **Cần đo bằng bộ chấm trên bộ giả có GLiNER (Colab/Docker) trước khi nói gì về hiệu quả.**

---

## 11/12/2026 — Tải mô hình OpenMed làm bộ dò thứ hai (chưa commit)

- **Bối cảnh:** thầy gợi ý 3 hướng; trưởng nhóm chọn Hướng 3 (phát hiện cái mô hình bỏ sót) và cách "chỉ nghi ngờ" (không đổi đường tự che, mặc định tắt). Bộ dò thứ hai là `OpenMed/OpenMed-PII-Vietnamese-SuperClinical-Base-184M-v1` (DeBERTa-v3-base gán nhãn token, Apache-2.0).
- **Thao tác (theo yêu cầu của trưởng nhóm):** lấy `model_info` công khai, tải revision `7960bf5842c314e7258b5873a02e7708443ed061` vào `ViGuard-tai-nguyen/mo-hinh/openmed-pii-vi` (không dùng token, chỉ `model.safetensors`, JSON, tokenizer, README, báo cáo đánh giá của tác giả). Nạp thử không mạng (`HF_HUB_OFFLINE=1`) bằng `AutoModelForTokenClassification`: thành công, 76 nhãn.
- `scripts/tai_mo_hinh.py`: thêm mục `openmed-pii-vi` với revision ghim. `scripts/mo_hinh.sha256` (CRLF giữ nguyên) và `ViGuard-tai-nguyen/mo-hinh/SHA256SUMS.txt`: thêm 10 dòng SHA-256. `docs/tai-nguyen.md`: thêm dòng bảng.
- **Chưa làm:** bộ chuyển đổi, ánh xạ nhãn, hàm tìm nghi ngờ, test, đo trên bộ giả. Chưa chạy mô hình trên bất kỳ văn bản nào. **Còn chờ:** kiểm giấy phép dữ liệu huấn luyện (AI4Privacy, Nemotron-PII), khai báo C2.
- **Giới hạn đã biết (từ báo cáo của tác giả, tập tổng hợp):** tên riêng yếu hơn số liệu (FIRSTNAME F1 0,64, LASTNAME 0,65, MIDDLENAME 0,89), ORGANIZATION 0,71, STREET 0,47; PHONE 0,98, EMAIL 0,94, DATEOFBIRTH 0,94, BANKACCOUNT 0,87. Không phản ánh tài liệu thật tiếng Việt.

---

## 10/12/2026 — Cập nhật README tổng theo kiến trúc lai trong đề cương (chưa commit)

- `README.md`: viết lại phần đầu theo đề cương v4: mô tả kiến trúc lai (tài liệu xử lý trên máy trạm, máy chủ quản trị không nhận nội dung), năm bước xử lý, bảng trạng thái từng định dạng/chức năng, số đo chính thức kèm giới hạn. Bảng cấu trúc repo bỏ cột M1–M11 và "LLM Gateway", thêm đúng nội dung hiện có của từng thư mục.
- `docs/architecture.png`: thay sơ đồ cũ (cổng LLM, kho ánh xạ mã hóa, khôi phục) bằng Hình 1 của đề cương v4. Không đổi mã.

## 10/12/2026 — Cập nhật slide báo cáo 5 phút theo báo cáo Word (chưa commit)

- Ghi đè `docs/bao-cao/ViGuard-DT36-BaoCao-5-Phut-HUIT.pptx`: slide 5 (kết quả) thay bằng số liệu kiểm định thật (49 tài liệu, 19 họ mẫu, 589 thực thể; 5 cấu hình gồm Luật + GLiNER; ViGuard F2 0,706, che kín 82,9%, lộ hoàn toàn 6,3%), ghi rõ chưa hơn Luật + GLiNER (ΔF2 −0,010, p 0,55) và định danh trực tiếp còn lộ 27,3%; số 0,889 (VL03 giả) chỉ tham chiếu. Slide 6: 332 → 487 kiểm thử, mục "Mở rộng kiểm định độc lập" đổi thành "Hạn chế và việc tiếp theo"; ghi chú diễn giả slide 5, 6 viết lại. Slide 1–4 giữ nguyên. Đã kiểm tra `validate.py` và render PowerPoint. Tệp chưa gitignore (chưa commit).

## 10/12/2026: Kết quả kiểm định trên tài liệu thực và báo cáo SSIIC

- **Kết quả (trưởng nhóm chạy notebook trên Colab GPU G4, đưa liên kết thư mục kết quả; chỉ đọc tệp tổng hợp, không đọc `errors_PRIVATE`, dự đoán, nhãn, `inputs`):** 49 nhóm nguồn/19 họ mẫu/589 thực thể (bỏ 5 tài liệu thiếu nhãn, không phải 3). ViGuard A2: F2 0,706 (KTC 0,63–0,78), che kín 82,9%, lộ hoàn toàn 6,3% (0,03–0,097); Regex+GLiNER 0,716; Regex 0,308; GLiNER thuần 0,326. ΔF2 A2−Regex+GLiNER −0,010 (−0,035; +0,017), p 0,55; W1 ΔF2 0 (chỉ 1 tên gọi ngắn); W2 +0,004 (không phân biệt được với 0). Định danh trực tiếp lộ 27,3%, gián tiếp 5,2%; CMND 9/12 bị nhận thành CCCD, MST 13/71 thành CCCD và 14/71 sót; địa chỉ chặt 0,48 nhưng chồng lấn 0,95; không dấu F2 0,446. Chưa phân tích nguyên nhân từng lỗi, chưa chỉnh luật (để giữ tính độc lập).
- **Trưởng nhóm quyết định không đặt ngưỡng C1–C8** (không có nguồn uy tín): báo cáo chỉ nêu ước lượng, KTC, kiểm định; không kết luận đạt/chưa đạt (bản khóa vẫn chứa tiêu chí đề xuất, báo cáo nêu rõ không dùng).
- **Sửa mã:** `kiem_dinh_b._drop_unlabeled` + `SKIP_UNLABELED` (tự bỏ tài liệu thiếu nhãn, ghi `bo_qua_thieu_nhan.json`); notebook chọn `DEVICE` tự động theo `nvidia-smi`, cài Torch CUDA khi có GPU, mã băm môi trường có `DEVICE`; `notebook_worker` cho phép GPU ở bước `imports`/`models` (benchmark v2 vẫn cố định CPU). eval 75 qua.
- **Báo cáo SSIIC** dựng theo `mau-bao-cao-ssiic.docx`: `docs/bao-cao/BaoCao_SSIIC_ViGuard_DT36.docx` + `.pdf` (34 trang, 4 chương + mở đầu + kết luận, 11 bảng kết quả lấy trực tiếp từ `results.json`, biểu đồ ẩn danh N1–N4, ảnh giao diện dữ liệu giả). Script dựng ở `docs/bao-cao/BaoCao_SSIIC_nguon/` (cần thư mục `kq` chứa kết quả tải về và `fig`; có MSSV nên cả hai gitignore `BaoCao_SSIIC_*`). Cập nhật mục lục/danh mục hình-bảng bằng Word. Chưa commit.


## 10/12/2026: Chốt cấu hình để chạy nhanh, tự bỏ tài liệu thiếu nhãn

- Trưởng nhóm bảo bỏ 3 tài liệu thiếu nhãn và chốt hết cấu hình. Tôi không biết tên 3 tệp (đã xóa bản tải, chỉ in số đếm), nên thêm công tắc `SKIP_UNLABELED=True` (`kiem_dinh_b._drop_unlabeled`): ở bước nhãn, tài liệu không đọc ra được nhãn bị bỏ khỏi `inputs.json`, `split.json`, `inventory.json` (tính lại số họ mẫu và mã băm cách chia), liệt kê vào `bo_qua_thieu_nhan.json` và in ra để khai như hạn chế; dừng nếu còn dưới ngưỡng họ mẫu. Việc này xảy ra trước khóa.
- Notebook: `GOLD_REVIEWED=True`, `GOLD_REVIEWER="Người rà soát thứ hai"` (theo xác nhận trước đó của trưởng nhóm; sửa tên nếu muốn), giữ ngưỡng C1–C8 đề xuất làm ngưỡng chốt, `EXCLUDE`/`NEGATIVES` để trống.
- Kiểm chứng: thêm test; eval 75 qua/3 bỏ qua. Chưa chạy trên Colab/dữ liệu thật.


## 10/12/2026: Phương án A, bootstrap theo họ mẫu, bỏ customXML khi đo

- Trưởng nhóm bổ sung tài liệu vào `hop-dong-hien-phat` rồi chốt "cho cả mấy chục tài liệu vào test, đừng chia nhỏ nữa": phương án A. Tải lại thư mục (liên kết công khai, nay không có `don-vi-hanh-chinh-2025`), kiểm kê và đọc nhãn chỉ lấy số đếm, rồi xóa bản tải. Phát hiện 6 Word mới bị engine từ chối vì `customXML` (tổng 21 tệp, 19 từ Google Docs).
- Mã: `comment_sang_nhan.strip_custom_xml` (bỏ phần customXML, quan hệ và khai báo kiểu), tham số `drop_custom_xml` cho `convert_docx`/`run`/`scan_corpus` (mặc định bật trong notebook). `kiem_dinh_b`: thêm `family` (họ mẫu: bỏ hậu tố "(N)"), `strat_bootstrap` và `paired_stratified` lấy mẫu/hoán vị theo họ mẫu, báo `n_families`, ngưỡng tối thiểu tính theo họ mẫu. Trình dựng notebook mặc định phương án A (không có ô tập phát triển), tên `ViGuard_KiemDinh_ThongKe.ipynb`, hiển thị mọi biểu đồ khi phân tích.
- Kiểm chứng: thêm 2 test (phương án A end-to-end, hoán vị theo họ mẫu) và cập nhật test notebook; eval 74 qua/3 bỏ qua. Dữ liệu thật: 54 tài liệu, 24 họ mẫu, nhãn 51/54 (thiếu 3: 2 PDF vùng bôi không liền mạch, 1 Word vùng bôi vắt qua nhiều đoạn), 596 thực thể. Chưa chạy Colab, chưa chạy dự đoán, chưa commit.

---

## 10/12/2026: Kiểm kê toàn bộ dữ liệu Drive của trưởng nhóm (theo cho phép, chỉ số đếm)

- Trưởng nhóm cho phép tự chạy script trên cả thư mục Drive (liên kết công khai). Đã tải bằng `gdown` vào thư mục tạm riêng của phiên (không vào repo), chạy `scan_corpus` và `comment_sang_nhan.run` chỉ lấy số đếm, rồi **xóa bản tải về**. Lần đầu script của tôi lỡ in tên tệp trong dòng nhật ký (không in nội dung); đã sửa để gom theo loại, không in tên.
- Dữ liệu: 5 thư mục (`don-vi-hanh-chinh-2025` là dữ liệu tham chiếu, không phải nguồn: phải đưa vào `EXCLUDE`; `hop-dong-SFSV`, `hop-dong-hien-phat`, `hop-dong-tay-a`, `thong-tin-ca-nhan`; không có `thong-tin-hoa-don`). 96 tệp: 44 docx, 46 pdf, 1 doc, 2 xlsx; 1 PDF tải lỗi (hạn mức/quyền) nên có thể thiếu.
- Kết quả: 47 nhóm nguồn (phát triển 3, kiểm thử 44) nhưng chỉ khoảng **17 họ mẫu** (tài liệu `ten(1)`, `ten(2)` là biến thể cùng mẫu): kiểm thử 14 họ (SFSV 6, tay-a 7, ca-nhan 1). 13 tệp docx bị engine từ chối vì có `customXML` (tệp phát hiện của sản phẩm, 30% Word); notebook dùng PDF thay. Nhãn: 45 tệp OK; 42/44 tài liệu kiểm thử và 3/3 phát triển có nhãn; 2 PDF thiếu nhãn do vùng bôi vàng không liền mạch (sót 10, 16, 27 ký tự, 7 vùng). Thực thể kiểm thử 508 (HO_TEN 136, DIA_CHI 115, TO_CHUC 78, SDT 67, MST 62, CCCD 33, CMND 12, STK 4, EMAIL 1); phát triển 36. Ghi chú: EMAIL, STK dưới 10 thực thể.
- Chưa sửa mã: cân nhắc gom bootstrap theo họ mẫu, phương án A thay B, xử lý `customXML`. Chờ trưởng nhóm. Chưa commit.

---

## 10/12/2026: Chạy kiểm tra nhãn PDF trên tệp của trưởng nhóm (theo cho phép)

- Theo yêu cầu "chạy script để kiểm tra an toàn": chạy `eval/kiem_tra_nhan_pdf.py` trên một PDF trưởng nhóm đặt trong `eval` (tên ẩn, chỉ in số đếm; không mở nội dung). Kết quả: 5 trang, 9546 ký tự chọn được, 18 chú thích nhúng loại bôi vàng, cả 18 có comment là mã nhãn, bộ đọc ra 18 thực thể (DIA_CHI 4, HO_TEN 4, MST 4, STK 2, TO_CHUC 4), không lỗi, không cảnh báo. Kết luận: PDF tải từ Drive về mang chú thích nhúng, đường vùng bôi vàng đọc được. Chưa chạy trên các PDF còn lại, chưa kiểm nhận xét qua Drive API.

---

## 10/12/2026: Công cụ kiểm tra nhãn trong PDF (chỉ in số đếm)

- Trưởng nhóm báo đã đặt các PDF tải về có nhận xét vào thư mục `eval` và nói chúng có nhãn. Không mở các tệp đó (ràng buộc không đọc tài liệu thực). Thêm `eval/kiem_tra_nhan_pdf.py` để trưởng nhóm tự chạy: mỗi PDF in số trang, số ký tự chọn được, loại và số chú thích nhúng (vùng bôi, ghi chú, ô chữ...), số vùng bôi có mã nhãn/comment khác/không comment, số thực thể đọc ra theo loại và số lỗi/cảnh báo theo loại; tên tệp ẩn mặc định (`--ten` để hiện), không in chữ tài liệu. Thử trên PDF giả: 12 vùng bôi có mã nhãn, 2 tệp có nhãn đọc ra, 1 tệp trống. Chưa commit.

---

## 10/12/2026: Nhãn PDF gán bằng nhận xét của Google Drive

- Trưởng nhóm làm nhãn PDF trên Drive: "bôi đen xong thêm nhận xét" (nhận xét Drive, không nằm trong tệp PDF), nên bộ đọc vùng bôi vàng trong tệp không thấy nhãn. Thêm `benchmark_drive.list_comments`/`summarize_comments`, `download_folder(with_comments=True)` lưu `<tệp>.pdf.drive_comments.json` (bỏ tên và email người viết), `pdf_sang_nhan._from_drive_comments` đổi đoạn chữ đã chọn thành vị trí ký tự (dài trước ngắn, cảnh báo khi số nhận xét khác số lần xuất hiện, lỗi khi thiếu đoạn trích/không tìm thấy/nhãn xung đột), `comment_sang_nhan.run` đọc tệp phụ, `scan_corpus` bỏ qua tệp phụ. Notebook thêm `READ_DRIVE_COMMENTS` và in tóm tắt cấu trúc nhận xét (chỉ số đếm).
- Test thêm: Drive giả có `comments()` (bỏ tác giả, nhận xét đã xóa, phân trang), chuyển nhãn từ nhận xét Drive, đường lỗi, tệp phụ qua `run`; eval 72 qua/3 bỏ qua. **Chưa kiểm với Drive thật**: chưa biết Drive có trả đoạn chữ đã chọn (`quotedFileContent`) cho nhận xét trên PDF hay không; không mở dữ liệu của trưởng nhóm. Chưa chạy Colab, chưa commit.

---

## 10/12/2026: Đọc nhãn từ vùng bôi vàng trong PDF

- Trưởng nhóm cho biết PDF riêng có vùng bôi vàng kèm comment mã nhãn (một số PDF là bản xuất của Word, số khác là tài liệu riêng). Thêm `eval/pdf_sang_nhan.py` (PyMuPDF): chữ trích như `read_document` của engine, vùng bôi/gạch chân/lượn sóng đổi thành vị trí ký tự, lỗi khi thiếu comment, vùng không liền mạch, trang xoay; comment không phải mã nhãn bỏ qua. `comment_sang_nhan.run` đọc cả `.pdf`, bản PDF không nằm trong manifest (bản xuất của Word) được bỏ qua không tính lỗi. `kiem_dinh_b.scan_corpus` trích PDF bằng cùng hàm, thêm tham số/cài đặt `EXCLUDE`, thông báo thiếu nhãn kèm đường dẫn nhóm; `LABELABLE` gồm `.pdf`. `requirements-benchmark.txt` thêm `pymupdf` (AGPL, chỉ dùng cục bộ trong notebook, phiên bản theo constraints).
- Bộ giả sinh thêm 2 PDF riêng có bôi vàng và 1 PDF bản xuất Word cùng tên; end-to-end corpus + gold qua (25 tệp nhãn; PDF cùng tên Word bị bỏ). Test mới `test_pdf_sang_nhan.py` (5): chữ trích bằng chữ của engine, offset khớp, nhãn dư, lỗi, manifest, EXCLUDE; eval 68 qua/3 bỏ qua. Notebook dựng lại. Chưa chạy Colab, chưa commit, không đọc PDF thật.

---

## 10/12/2026: Loại tệp không gán nhãn được, bộ Word giả chạy thử

- Trưởng nhóm báo Drive có `.docx` đã comment và `.pdf`. `kiem_dinh_b.scan_corpus` nay chỉ giữ `.docx` (tham số `labelable`); PDF/Excel/DOC/TXT không có bản Word cùng tên bị loại và báo trong kiểm kê (`inventory["unlabelable"]`, cảnh báo in ra) thay vì dừng ở bước nhãn. Test thêm một `.txt` đứng riêng.
- Thêm `scripts/sinh_du_lieu_gia_kiem_dinh.py`: 23 `.docx` giả có comment nhãn (kèm nhãn dư NGAY_KY, một biên bản âm tính) ở `eval/runs/du_lieu_gia_kiem_dinh` (gitignore). Kiểm kê + chuyển nhãn đã chạy end-to-end trên bộ này (4 nhóm phát triển, 19 nhóm kiểm thử; tên tệp trùng giữa các nguồn được xử lý nhờ manifest băm). eval 63 qua/3 bỏ qua; notebook dựng lại. Chưa chạy Colab, chưa commit, không đọc dữ liệu thật.

---

## 10/12/2026: Phạm vi P2, thêm thông số M9–M11 và biểu đồ K4–K11 vào kiểm định B

- Trưởng nhóm chốt P2 và đồng ý sinh Word giả để chạy thử Colab. `eval/kiem_dinh_b.py` thêm: macro F2, recall theo thực thể qua mọi lần nhắc (cùng loại + cùng giá trị trong một tài liệu, đủ khi mọi lần nhắc che kín), nhóm định danh trực tiếp/gián tiếp (`IDENTIFIER_GROUPS`), che thừa in trong báo cáo, F2 từng loại; `plot_extra` vẽ K4–K11 (PNG 300 dpi + SVG); nguồn trong biểu đồ đổi thành N1..., bảng đối chiếu `source_alias_PRIVATE.json` chỉ ở máy.
- Test: thêm 2 test (thực thể qua mọi lần nhắc, nhóm định danh/macro) và kiểm tra tệp K4–K11, không lộ chữ trong SVG; eval 63 qua/3 bỏ qua. Đã xem ảnh K5, K8 sinh từ dữ liệu giả. Dựng lại notebook (41 ô). Chưa chạy Colab, chưa commit, không đọc dữ liệu thật.
- Chưa làm: M13, M14/K12, M15/K13, Word giả để chạy thử.

---

## 10/12/2026: Kế hoạch triển khai kiểm định, thông số và biểu đồ

- Theo yêu cầu "kế hoạch triển khai kiểm định để lấy thông số và biểu đồ". Thêm `docs/ke-hoach-trien-khai-kiem-dinh-va-bieu-do.md`: 15 thông số (M1–M15, đối chiếu tài liệu tham khảo đề cương v4 và hiện trạng mã), 12 biểu đồ K1–K12 (K1–K3 đã có trong notebook B), giai đoạn G0–G7 có cổng chặn, ba phạm vi P1/P2/P3 (đề xuất P2), quy tắc chống thiên lệch, danh mục tệp được/không được chia sẻ, mục cần chốt. Chưa sửa mã; M9–M12 và K4–K10 là việc viết thêm sau khi trưởng nhóm chốt phạm vi.
- Thông số lấy từ hiểu biết về các bài trong đề cương, chưa đối chiếu toàn văn (đặc biệt Bland, PaddleOCR, Bartoli); M12 là định nghĩa của dự án.

---

## 10/12/2026: Notebook kiểm định phương án B, bỏ qua nhãn dư, đề xuất tiêu chí đạt

- Theo yêu cầu "theo phương án B, tạo notebook mới, gợi ý tiêu chí đạt; bỏ qua các nhãn dư". Thêm `eval/kiem_dinh_b.py` (kiểm kê nguồn/nhóm, chia phát triển/kiểm thử khóa, chuyển comment thành nhãn, khóa giao thức bằng băm mã/chia/nhãn/tiêu chí, dự đoán 7 cấu hình + 2 biến thể không dấu, bootstrap phân tầng theo nguồn, hoán vị cặp + Holm, từng nguồn, leave-one-source-out, Wilson, kết luận C1–C8), `scripts/tao_notebook_kiem_dinh_b.py` (notebook 41 ô, gitignore), `download_folder` trong `benchmark_drive.py` (tải thư mục Drive chỉ đọc, chặn trùng tên/đường dẫn lạ/quá cỡ, kiểm MD5).
- `comment_sang_nhan.py`: comment không phải mã nhãn chính thức được bỏ qua và loại khỏi chữ trích (báo số lượng như cảnh báo), thêm `--nghiem-ngat` / `--giu-comment-khac`. Chữ trích không phụ thuộc việc đã gán nhãn nên `text_sha256` ổn định.
- Giao thức: khóa lần đầu chỉ khi chưa có dự đoán; khóa lại (chỉnh luật) chỉ khi tập kiểm thử chưa đo và tiêu chí/nhãn/chia không đổi; tập kiểm thử mỗi cấu hình×biến thể đo một lần; dừng nếu dưới 15 nhóm nguồn kiểm thử.
- Kiểm chứng: test mới `test_kiem_dinh_b.py` (8), `test_notebook_kiem_dinh_b.py` (2), `test_benchmark_drive.py` (4), `test_comment_sang_nhan.py` (11); eval 61 qua/3 bỏ qua (`PYTHONUTF8=1`). Chỉ dùng dữ liệu giả; không mở Drive, không đọc tài liệu/nhãn thực, không chạy mô hình, chưa commit.
- Đối chiếu nhật ký kiểm toán backend với ý kiến "ghi ai/lúc nào/lỗi, quản trị không xem được nội dung": đã có người/thời điểm/số đếm/HMAC, không lưu nội dung; còn thiếu API đọc nhật ký, ghi lỗi từ chối, băm tệp. Chưa sửa mã (chờ cho phép). Chi tiết ở `ke-hoach-chia-du-lieu-va-kiem-dinh.md` mục 8b.

---

## 10/12/2026: Đối chiếu lại tiến độ dự án

- Theo yêu cầu "kiểm tra lại tiến độ": chạy lại toàn bộ kiểm thử trên môi trường QA đầy đủ (engine 297 qua/1 bỏ qua, eval 47 qua/3 bỏ qua, backend 109 qua/3 bỏ qua, web typecheck và 6 test qua), kiểm tra Docker (api `healthy`, web, db) và Git (`origin/fix/docx-hop-chu-trung` trùng HEAD `9d48bcd`; hơn `origin/dev` 12 commit; P1 chưa commit).
- Phát hiện `docs/tien-do.md` chưa phản ánh phần làm trong ngày (W1, W2, W3, S1, S2, P1, gỡ notebook khỏi Git): đã thêm mục đầu "Cải tiến nhận diện và che chữ ký 10/12". Tệp ngữ cảnh ngoài repo có vài dòng cũ mâu thuẫn (HEAD `8d97027`, "đang build lại"): đã sửa.
- Đọc trạng thái CI qua API (chỉ đọc, token không ghi lại): không có lần chạy nào cho nhánh, không kết luận được CI của các commit hôm nay. Số việc VL hoàn tất vẫn 17/21; không có số đo mới.

## 10/12/2026: Đề cương chi tiết phiên bản 2 (chỉ giữ ở máy)

- Trưởng nhóm yêu cầu viết đề cương phiên bản mới cho nhóm dựa trên `docs/bao-cao/DeCuong_ChiTiet_ViGuard.docx` (08/12). Đã dựng `docs/bao-cao/DeCuong_ChiTiet_ViGuard_v2.docx` và bản xuất `DeCuong_ChiTiet_ViGuard_v2_DT36.pdf` (9 trang) từ chính tệp cũ, giữ khung của Khoa, định dạng, phần GVHD và danh sách thành viên như tệp Word gốc. Hai tệp có họ tên, MSSV thật nên đã thêm vào `.gitignore`; bản 08/12 giữ nguyên.
- Nội dung cập nhật theo trạng thái hiện hành: mã đề tài DT36, đa định dạng (PDF lớp chữ, ảnh/bản quét qua OCR, PDF R1, Excel E1 chỉ quét), chữ ký S1/S2, Q16 (hộ chiếu/BHXH/BHYT theo nhãn), W1/W2, chính sách học từ ví dụ có người duyệt (P1, W3) đưa vào RQ2/C2, ba tập dữ liệu (phát triển, giữ riêng, tự thu thập chia khóa theo nhóm nguồn, người gán thứ hai), kiểm định bootstrap theo nhóm nguồn + hoán vị + Holm, rủi ro OCR, giấy phép PyMuPDF AGPL, lịch 6 tuần mới. Thêm Hình 1 (kiến trúc và năm bước xử lý; bản cũ có nhắc Hình 1 nhưng không có hình) và 4 tài liệu tham khảo (Bland 2023, PaddleOCR 3.0, Bartoli 2016, Holm 1979), Efron chuyển thành [16].
- Giữ nguyên quy ước không đưa số đo vào đề cương; không đổi phần phân công (Bảng 6.2 vẫn chờ trưởng nhóm). Không đổi mã, không chạy test, không đọc tài liệu thực.
- Trưởng nhóm tự sửa thành `DeCuong_ChiTiet_ViGuard_v3.docx` (có MSSV thật, ban đầu chưa nằm trong `.gitignore`); đã thêm mẫu `docs/bao-cao/DeCuong_ChiTiet_ViGuard*` để mọi phiên bản sau không bị commit. Đã rà v3 theo 9 mục yêu cầu (không sửa tệp v3).
- Theo yêu cầu trưởng nhóm, viết lại mục Định hướng phát triển: bỏ chia "trước Vòng Chung kết/sau cuộc thi", thành 14 gạch đầu dòng phẳng, mỗi dòng nêu việc chưa có và hiện trạng (ứng dụng máy trạm Tauri, tách máy chủ quản trị, xuất bản che Excel, con dấu, OCR tiếng Việt, văn bản không dấu, loại dữ liệu mới, giao diện học chính sách, giai đoạn dùng AI, hoàn thiện đánh giá, NCKH, định danh gián tiếp, Outlook/Teams, thay PyMuPDF). Vì v3 đang mở trong Word nên lưu thành `DeCuong_ChiTiet_ViGuard_v4.docx` (gitignore), v3 giữ nguyên.

## 10/12/2026: P1 sinh regex từ ví dụ và gợi ý tên tiếng Anh trên giao diện chính sách

- **Bối cảnh:** trưởng nhóm nhận xét mã dự án hiếm khi là tiếng Việt nên tên tiếng Anh cho AI là đủ, và chọn "làm theo đề xuất": (1) tên tiếng Anh làm mặc định gợi ý sẵn, (2) tên riêng tiếng Việt ("Phượng Hoàng") dùng ví dụ/regex, (3) vẫn giữ W3 đo và cảnh báo. W3 đã commit/push `9d48bcd` (kèm tệp `docs/thuat-toan-va-cong-nghe.md` của phiên khác bị `git add -A` mang theo; đã kiểm tra, không có bí mật).
- **Gợi ý tên tiếng Anh (W3 trên giao diện):** `GET /api/policies/{dept}/draft/label-names?name=` (PolicyAdmin, không chạy mô hình, trả `candidate_prompts`). Trang chính sách: khi đã nhập tên nhãn mà ô "Tên tiếng Anh cho AI" còn trống, hiện các nút gợi ý (ví dụ "project code"); bấm để điền. Chưa có nút chạy xếp hạng bằng mô hình (vẫn gọi qua Swagger `draft/label-prompts`).
- **P1:** `engine/viguard_engine/pattern_induction.py` (`induce_pattern`). Tách ví dụ thành đoạn chữ/số/ký tự ngăn cách; ví dụ cùng cấu trúc ghép theo vị trí: đoạn chữ giống nhau ở mọi ví dụ giữ nguyên, khác nhau thành lớp ký tự độ dài nhỏ nhất–lớn nhất (`[A-Z]{4,5}`), đoạn số luôn thành `\d{n}`, ký tự ngăn cách giữ nguyên; tối đa 3 kiểu cấu trúc (ghép bằng `(?:a|b)`), nhiều hơn thì từ chối; `\b` hai đầu khi đầu/cuối là chữ-số ASCII; chữ có dấu dùng `\p{Lu}/\p{Ll}/\p{L}`. Một ví dụ: giữ nguyên phần chữ và cảnh báo. Mẫu qua `compile_regex` (RE2) và phải khớp mọi ví dụ. Tùy chọn tài liệu âm: báo số chỗ và các chuỗi mẫu bắt nhầm (phần cốt lõi của P2). Thuật toán xác định, không phải mô hình học máy; ý tưởng sinh regex từ ví dụ đã có trong nghiên cứu công khai (FlashProfile, Regex+), phần mới là đưa vào quy trình chính sách có người duyệt. Ví dụ `PRJ-ALPHA-26, PRJ-BETA-26, PRJ-GAMMA-27, PRJ-DELTA-27` → `\bPRJ-[A-Z]{4,5}-\d{2}\b`.
- **API:** `POST /api/policies/{dept}/draft/suggest-regex` (PolicyAdmin đúng phòng; 422 khi ví dụ rỗng, quá dài, không có chữ/số, quá nhiều kiểu cấu trúc; thông báo lỗi không lặp lại nội dung ví dụ). Nhật ký chỉ ghi số ví dụ (`policy_regex_suggest`). Cập nhật `docs/openapi.yaml`.
- **Giao diện** (`web/src/components/PolicyPage.tsx`, `api.ts`): ở chế độ "Theo mẫu (regex)" có khung "Chưa biết viết regex?": nhập các giá trị vào ô Ví dụ, tùy chọn dán tài liệu không có bí mật, bấm "Gợi ý mẫu từ ví dụ" → hiện mẫu, số ví dụ, các chỗ bắt nhầm và cảnh báo; "Dùng mẫu này" điền vào ô regex. Không tự lưu.
- **Kiểm chứng:** `engine/tests/test_pattern_induction.py` 14 test (mã dự án, số luôn tổng quát hóa, độ dài thay đổi, lớp chữ hoa/thường, hai cấu trúc và từ chối năm cấu trúc, một ví dụ, ký tự đặc biệt và ký tự ngăn cách ở đầu/cuối, chữ có dấu, tài liệu âm, mẫu toàn số, đầu vào xấu không lộ ví dụ, chuẩn hóa NFC/trùng lặp, dùng được ngay làm nhãn regex qua `detect()`); 3 test backend mới. Engine **297 qua/1 bỏ qua**, backend **109 qua/3 bỏ qua**, web typecheck/vitest 6/build qua.
- **Giới hạn:** ví dụ chỉ 1–2 cái thì mẫu có thể quá chặt (chữ giữ nguyên) hoặc quá rộng (số tổng quát hóa); độ dài chỉ lấy theo mức nhỏ nhất–lớn nhất đã thấy; tên riêng tiếng Việt nhiều kiểu khác nhau ("Phượng Hoàng", "Sao Mai") không có cấu trúc chung nên sinh mẫu chủ yếu có ích với mã có cấu trúc; chưa có P3 (gợi ý cụm lặp) và chưa có nút chạy xếp hạng mô hình trên giao diện. Chưa commit/push; đang build lại image api và web để trưởng nhóm test.

## 10/12/2026: Thêm tài liệu liệt kê thuật toán và công nghệ

- Trưởng nhóm yêu cầu một tệp md liệt kê thuật toán và công nghệ hệ thống đang dùng. Đã viết `docs/thuat-toan-va-cong-nghe.md` từ mã nguồn thực (engine, backend, web, deploy, eval, `constraints.txt`): thuật toán nhận diện, tệp, backend/bảo mật, hạ tầng, thống kê; mục 8 tách phần chưa vào luồng chạy. Chỉ thêm tài liệu, không đổi mã, không chạy test hoặc benchmark, không đọc tài liệu thực. Chưa commit.

## 10/12/2026: Tạo tài khoản quản trị chính sách để thử W3

- Trưởng nhóm cần tài khoản PolicyAdmin để test W3 trên giao diện; không tìm thấy tệp lưu mật khẩu `quantri` từ các phiên trước (mật khẩu trong CSDL chỉ là mã băm Argon2id, không khôi phục được). Đã tạo tài khoản thử `quantri_test` (PolicyAdmin, phòng "Kế hoạch") bằng `python -m app.cli tao-tai-khoan --sinh-mat-khau` trong container api đang chạy; mật khẩu sinh ngẫu nhiên, đã đưa cho trưởng nhóm trong cuộc trao đổi, **không ghi vào tệp hay nhật ký**. Tài khoản `quantri`, `nhanvien` cũ không đổi. Chỉ nghe ở 127.0.0.1. Chưa commit.

## 10/12/2026: W3 tự chọn tên nhãn GLiNER từ ví dụ của quản trị viên

- **Vấn đề:** GLiNER nhận tên nhãn viết tự do và kết quả phụ thuộc cách đặt tên; quản trị viên khai báo nhãn mới (mã dự án, giá thầu...) không biết cách đặt nào mô hình hiểu tốt. Ngưỡng điểm đã đo là phẳng (F2 0,886–0,889 trong 0,30–0,50) nên đổi tên nhãn là đòn bẩy còn lại không đụng trọng số.
- **Engine:** `engine/viguard_engine/label_tuning.py`. `candidate_prompts(name, description, extra)` sinh tối đa 6 cách đặt tên (nguyên văn, cách của quản trị viên, mô tả, bản tiếng Anh suy từ từ vựng quen thuộc như "mã dự án" → "project code", "confidential ...", "... identifier"). `rank_label_prompts(model, examples, texts, negatives, ...)` chạy mô hình **chỉ trên đoạn ±250 ký tự quanh chỗ ví dụ** (và tối đa 12 đoạn 500 ký tự của tài liệu âm), đo Recall trên chỗ ví dụ, báo nhầm chắc chắn trên tài liệu âm, chỗ bắt thêm trong tài liệu dương chỉ tính trọng số 0,25; xếp theo F2 ước lượng, rồi ít báo nhầm, rồi tên ngắn. Ví dụ so khớp không phân biệt hoa thường, nguyên từ. Giới hạn 6 cách đặt tên, 5 tài liệu dương, 5 âm, 50 ví dụ, ngân sách thời gian 150 giây (khớp `proxy_read_timeout` 180 giây của nginx). Cảnh báo khi dưới 3 chỗ ví dụ (xếp hạng có thể ngẫu nhiên), khi chưa có tài liệu âm, khi hết thời gian. Báo lỗi khi không thấy ví dụ nào trong tài liệu mẫu.
- **API:** `POST /api/policies/{dept_id}/draft/label-prompts` (`backend/app/main.py`, `docs/openapi.yaml`): chỉ PolicyAdmin đúng phòng; chạy trong threadpool; 503 khi chưa nạp mô hình; nhận thêm `candidates` do quản trị viên tự đề xuất. Ví dụ/tài liệu chỉ ở RAM của yêu cầu, nhật ký chỉ ghi số cách đặt tên đã thử (`policy_label_prompts`). Chỉ là gợi ý, không tự đổi chính sách. **Chưa có giao diện web** (thuộc P4).
- **Kiểm chứng:** `engine/tests/test_label_tuning.py` 11 test bằng mô hình giả (chọn đúng tên, phạt báo nhầm trên tài liệu âm, phạt nhẹ chỗ bắt thêm, ngưỡng, cảnh báo, chạy trên đoạn quanh ví dụ chứ không cả tài liệu, hoa/thường và nguyên từ, hết thời gian, giới hạn) và 4 test trong `backend/tests/test_policy.py` (xếp hạng, 403 cho nhân viên và phòng khác, 503/422, `candidates`). Engine **282 qua/1 bỏ qua**, backend **106 qua/3 bỏ qua**.
- **Chạy thử với GLiNER thật** (container tạm `--network none`, mã mount chỉ đọc, dữ liệu giả tự soạn): với nhãn "Mã dự án" nguyên văn tiếng Việt và "project code" đều tìm lại 5/5 chỗ ví dụ, 0 báo nhầm trên tài liệu âm (hòa; chọn tên nguyên văn vì ngắn hơn); "confidential project code" và "project code identifier" kém hơn (2/5). "Giá thầu": nguyên văn, "bid price", "confidential bid price" đều 3/3, "bid price identifier" 0/3. "Tên mã": nguyên văn và "confidential code name" chỉ 1/3, "code name" 0/3, không cách nào đạt đủ. **Kết luận trung thực:** trên các ca giả dễ này tên nguyên văn của quản trị viên đã tốt ngang bản tiếng Anh; W3 chưa cho thấy cải thiện so với tên nguyên văn, mà giúp tránh chọn nhầm cách đặt tên kém và cảnh báo khi không cách nào đủ tốt. Chưa có số liệu về nhãn bí mật thật; không dùng làm bằng chứng cải tiến. Tập ứng viên chưa được chỉnh theo các ca này.
- **Kiểm tra từ đầu đến cuối trên một đoạn văn (GLiNER thật, dữ liệu giả, 4 mã dự án):** nhãn `MA_DU_AN` quét cả đoạn: "project code" bắt 4/4; "confidential project code" và "project code identifier" 2/4; **"Mã dự án mật" (tên tiếng Việt, đúng cái hệ thống dùng khi `label_en` để trống) chỉ 2/4 và bắt nhầm mã đơn hàng `DH-0045`**. Phát hiện W3 chưa sinh ứng viên "project code" cho tên "Mã dự án mật" vì bảng từ vựng chỉ khớp phần cuối tên nhãn; sửa thành khớp cụm từ vựng dài nhất nằm trọn trong tên (thêm test). Sau sửa, W3 xếp "project code" cao nhất cho tên "Mã dự án mật" (F2 0,556 so với 0,278 của tên nguyên văn). Đây là ca giả, một nhãn; chưa phải số đo, chưa chỉnh gì khác theo ca này.
- **Trưởng nhóm tự test trên giao diện (10/12, tài khoản `quantri_test`, bản nháp, đoạn văn giả 4 mã dự án):** mốc 0 (chưa có nhãn): không mã nào bị bắt (chỉ "Phòng kế hoạch" của nhãn Tổ chức mặc định). Nhãn "Mã dự án mật", tên tiếng Anh trống, không ví dụ: chỉ `PRJ-DELTA-27` được tô, 3 mã bị bỏ sót, `DH-0045` bị tô nhầm (đúng như phép đo bằng mô hình thật). Sau khi đặt tên tiếng Anh theo gợi ý của W3 (`project code`): cả 4 mã được tô, `DH-0045` không còn bị tô. Ghi chú: báo cáo trước đó ghi "2/4" cho trạng thái đầu là số chỗ mô hình bắt, gồm cả 1 chỗ bắt nhầm; số đúng là 1/4 mã thật cộng 1 báo nhầm. Ảnh không hiển thị ô tên tiếng Anh nên giá trị `project code` là theo lời hướng dẫn. Một nhãn, một đoạn giả: không phải số đo chất lượng.
- **Giới hạn:** ứng viên tiếng Anh dựa trên một bảng từ vựng nhỏ tự viết; ví dụ ít thì kết quả ngẫu nhiên; chỉ đo trên đoạn quanh ví dụ nên không phản ánh mọi ngữ cảnh; tài liệu âm do quản trị viên chọn. Chưa commit/push.

## 10/12/2026: W2 nhận diện họ tên tiếng Việt viết không dấu

- **Vấn đề:** văn bản bỏ dấu là điểm yếu của lần đo 1 (F2 0,672, che kín 75% so với 90,2%); mô hình đa ngôn ngữ nhận tên có dấu tốt hơn nhiều tên bỏ dấu.
- **Sửa:** thêm `engine/viguard_engine/names_unaccented.py` (`detect_unaccented_names`), gọi trong `detect()` trước bước giải quyết chồng lấn. Cấu trúc HỌ + (đệm)* + TÊN, toàn chữ ASCII: họ không nhập nhằng (Nguyen, Tran, Pham, Hoang, Huynh, Phan, Bui, Dang, Duong, Truong, Luong, Trinh, Quach, Nghiem) bắt ở mọi nơi; họ trùng từ thường (Le, Do, Ho, Mai, Ly, Ha, Cao...) chỉ bắt khi có danh xưng/nhãn trường đứng ngay trước ("ong", "Ho ten:", "Nguoi dai dien", "Mr"...). Sau họ là các tên đệm quen thuộc rồi đúng một từ làm tên (từ cuối nếu là đệm kiêm tên gọi như Minh, Thanh, Nam; Van/Thi/Huu... không đứng cuối); chức danh/nhãn trường (Giam, Ngay, Email...) không tính là tên; chuỗi cùng kiểu chữ (Title Case hoặc IN HOA); bỏ qua chuỗi sau "Duong/Pho/Street...", sau số nhà ("12 Tran Hung Dao") và "Duong Nguyen Hue". Danh sách họ/đệm tự viết từ hiểu biết chung, không chép từ nguồn có bản quyền. Nguồn thực thể `dictionary`, điểm 0,7; không đổi hợp đồng dữ liệu.
- **Công tắc đối chứng:** `policy["unaccented_names"]` mặc định bật; `False` để đo ablation (như `link_names`). Chạy lại VL03 mặc định bật cả W1, W2 nên ra số khác lần đo 1; tái lập số chính thức cần tắt cả hai.
- **Liên kết W1:** tên không dấu bắt được trở thành nguồn cho W1 ("Ong Nguyen Van An ... anh An" → cả hai chỗ).
- **Kiểm chứng:** `engine/tests/test_names_unaccented.py` 32 test dữ liệu giả (ca dương gồm IN HOA, đệm kiêm tên, họ nhập nhằng có/không ngữ cảnh, hai tên liền nhau; ca không bắt: chỉ họ/đệm, viết thường, trộn kiểu chữ, chức danh, tên đường, số nhà, có dấu; công tắc; `exclude`; W1). Engine **271 qua/1 bỏ qua**.
- **Kiểm tra hồi quy một lần trên VL03, không chỉnh luật theo kết quả:** chạy không mô hình trên 12 văn bản (có `eval/chinh_sach.json`): W2 thêm 5 thực thể (`Nguyen Huu Loc`, `Phan Thanh`, `PHAM VAN HIEU`, `Pham Thi Thu Trang`, `Ho Quang`), cả 5 chồng lên nhãn `HO_TEN` của đáp án, không có thực thể nào ngoài đáp án. Đây chỉ là kiểm tra hồi quy, chưa phải đo hiệu quả (cần tập phát triển/kiểm thử khóa), chưa đo trên mô hình thật. Chưa dùng số này làm bằng chứng cải tiến.
- **Giới hạn:** chưa bắt tên không dấu nằm sau họ hiếm (ngoài danh sách), tên một chữ trơ trọi không danh xưng, tên có họ trùng từ thường nhưng không ngữ cảnh; tên đường không đi kèm "Duong/Pho"/số nhà vẫn có thể bị bắt nhầm (che thừa). Địa chỉ viết không dấu chưa được xử lý ở bước này.
- Commit/push theo yêu cầu của trưởng nhóm (xem Git). Chưa đo hiệu quả trên tập kiểm thử khóa.

## 10/12/2026: Kế hoạch chia dữ liệu và kiểm định thống kê cho bộ tài liệu tự thu thập

- Trưởng nhóm đưa thư mục Drive (4 nguồn: `hop-dong-hien-phat`, `hop-dong-sfsv`, `hop-dong-tay-a`, `thong-tin-hoa-don`) và yêu cầu kế hoạch phân chia dữ liệu cùng kiểm định thống kê, **không đọc tài liệu**. Không mở liên kết Drive, không đọc/tải tệp; chỉ đối chiếu `docs/kiem-dinh-thong-ke.md`, `eval/benchmark_stats.py`, công tắc `link_names`/`unaccented_names` trong `detect()` và ghi chú các phiên trước.
- Thêm `docs/ke-hoach-chia-du-lieu-va-kiem-dinh.md`: ba phương án chia (A đo ngoài không chỉnh luật; **B chia theo nguồn, đề xuất**: `hop-dong-hien-phat` làm phát triển vì đã bị chạy mô hình một lần 09/12, ba nguồn còn lại làm kiểm thử khóa; C ngẫu nhiên phân tầng), đơn vị chia là nhóm nguồn; giao thức đo chốt trước (chỉ số chính micro F2 khớp chặt và tỉ lệ lộ hoàn toàn; ablation A0/A1/A2 bằng công tắc W1/W2; họ khẳng định 3 phép hiệu chỉnh Holm; còn lại thăm dò); bootstrap phân tầng theo nguồn, leave-one-source-out, Wilson theo loại, biến thể không dấu cho W2; bảng độ rộng KTC Wilson tính lại bằng Python; lịch đến 23/12; rủi ro. Thay mục 2.1 (chia 10/20 theo tài liệu) của `ke-hoach-gan-nhan.md`.
- Phát hiện khi soạn: **notebook v2 vẫn nhúng mã cũ chưa có W1/W2**, cần trưởng nhóm cho phép đồng bộ trước khi đo; bootstrap hiện chỉ lấy mẫu theo tài liệu, chưa phân tầng theo nguồn, chưa có báo cáo từng nguồn hay leave-one-source-out (chưa viết).
- Chưa chạy đo, chưa viết công cụ mới, không commit/push. Còn chờ trưởng nhóm chốt phương án chia, chỉ số chính, tiêu chí đạt, đồng bộ notebook, người gán thứ hai.

## 10/12/2026: Script chuyển comment Word thành nhãn `.labels.json`

- Trưởng nhóm chốt gán nhãn bằng **comment Word** và yêu cầu viết script. Thêm `eval/comment_sang_nhan.py` và `eval/test_comment_sang_nhan.py`; thêm test vào `scripts/kiem_thu.sh`.
- **Cách hoạt động:** đọc `comments.xml`, coi comment có nội dung đúng một trong 14 mã nhãn là comment nhãn; bỏ chúng khỏi gói rồi trích chữ bằng `viguard_engine.docx_mask._Doc` (cùng bộ trích `read_docx` của notebook), nên chữ trùng chữ của tệp gốc chưa gán. Vùng bôi đen (`commentRangeStart/End`) đổi thành `start`, `end` theo vị trí các nút chữ; bỏ qua mã trường (`instrText`); cắt khoảng trắng đầu/cuối. Ghi `{id}.labels.json` gồm `id`, `text_sha256`, `reviewed`, `entities`. `--manifest` (từ `input_manifest.json` của notebook) ghép tệp với ID `R001...` bằng hash chữ; không khớp thì không ghi. `--am-tinh` khai tài liệu không có thực thể; tài liệu không có comment mà không khai thì bỏ qua (thiếu nhãn khác với âm tính). Mặc định `reviewed=false`, `--da-duyet` để ghi true.
- **Lỗi (không ghi nhãn):** comment không phải mã nhãn, vùng bôi đen vắt qua nhiều đoạn/ô, comment không bôi đen chữ nào, chỉ có khoảng trắng, hai nhãn chồng nhau, chữ có dấu bị tách giữa các run, chữ không khớp manifest. **Cảnh báo:** vùng bôi đen đầu/cuối là dấu câu, hai comment trùng một vùng, giá trị đã gán còn xuất hiện chỗ khác chưa có nhãn (giá trị được che bớt khi in).
- **Kiểm chứng:** 9 test trên tệp `.docx` giả dựng trong test, gồm đọc lại bằng `reviewed_gold` thật của `notebook_worker.py`; eval 47 qua/3 bỏ qua (chạy với `PYTHONUTF8=1`). Thử hai đột biến (không bỏ comment nhãn; không bỏ qua `instrText`): test bắt được cả hai. Chạy CLI trên 3 tệp giả cho kết quả đúng.
- **Lưu ý:** `test_real_input_loader.py` hai test lỗi `UnicodeDecodeError` cp1258 khi chạy không có `PYTHONUTF8=1` trên Windows (có sẵn từ trước, không do thay đổi này, chưa sửa). Chưa thử với Word thật; cấu trúc comment do Word ghi dựa theo chuẩn OOXML, nên nên thử trên 1–2 tệp thật của trưởng nhóm khi gán thử. Chỉ nhận `.docx`. Không đọc tài liệu thực, không chạy mô hình, không commit/push.

## 10/12/2026: Bản hướng dẫn gán nhãn ngắn cho nhóm

- Theo yêu cầu "kế hoạch và cách gán nhãn bằng file md ngắn gọn để team đọc được", thêm `docs/gan-nhan-cho-nhom.md` (một trang): 5 điều không được làm, cách gán bằng comment Word, bảng 14 mã nhãn, sổ ca khó, danh sách tự kiểm, lịch đề xuất. Trỏ về `ke-hoach-gan-nhan.md` (bản đầy đủ) và `eval/HUONG-DAN-GAN-NHAN.md`.
- Còn đánh dấu [CHỜ CHỐT]: tỉ lệ chia tập, cách đánh dấu, người gán thứ hai; script chuyển comment sang nhãn chưa viết. Không đọc tài liệu thực, không commit/push.

## 10/12/2026: Kế hoạch gán nhãn tập tài liệu tự thu thập

- Trưởng nhóm hỏi cách gán nhãn tài liệu Word (comment tại chỗ hay đánh số rồi liệt kê cuối) và có phải gán cả 30 tài liệu thu thập được không. Đã trả lời bằng danh sách 14 mã nhãn từ `eval/HUONG-DAN-GAN-NHAN.md`, rồi viết `docs/ke-hoach-gan-nhan.md` theo yêu cầu.
- Nội dung chính: gán đủ cả 30 nhưng **chia phát triển/kiểm thử khóa theo nhóm nguồn trước khi xem dự đoán** (phương án A 10/20 đề xuất, B 15/15, C 8/22); đánh dấu bằng comment Word (đề xuất), kèm cách khác; quy trình 9 bước, người thứ hai gán độc lập 20–30%, sổ ca khó, danh sách kiểm, lịch 10–23/12, rủi ro, tiêu chí hoàn thành.
- Quan sát khi soạn: repo **chưa có** công cụ chuyển comment Word hay danh sách đánh số sang `.labels.json`; bộ chấm chỉ nhận `.labels.json` có `text_sha256` khớp văn bản trích (`eval/notebook_worker.py`, `reviewed_gold`). Kế hoạch ghi 3 công cụ cần viết (`chia_tap.py`, `comment_sang_nhan.py`, `kiem_tra_nhan.py`), **chưa viết**.
- Chỉ đọc tài liệu trong repo; không đọc tài liệu thực/nhãn thực, không chạy mô hình, không commit/push. Còn chờ trưởng nhóm chốt phương án chia tập, cách đánh dấu, người gán thứ hai và số tài liệu thực tế.

## 10/12/2026: Triển khai Docker có W1 để trưởng nhóm test trực tiếp

- Theo yêu cầu "triển khai docker để test trực tiếp": bật Docker Desktop (đang tắt), build lại **chỉ image api** bằng cả hai file compose (`docker-compose.yml` + `docker-compose.ocr.yml`, giữ cấu hình OCR) rồi `up -d api`. Image web và container db/volume/tài khoản cũ giữ nguyên, không tạo/đổi mật khẩu. Build exit 0.
- Kiểm tra sau triển khai: api `healthy`, `/health` = `status ok, model gliner_multi-v2.1, db ok`. Trong container, `detect()` với câu giả ra `Trần Minh Khoa` và `Khoa` (nguồn `dictionary`), nghĩa là W1 đã nằm trong image. Giao diện `http://127.0.0.1:8080`, API `http://127.0.0.1:8000`.
- Chưa chạy GLiNER thật trên câu giả qua giao diện (trưởng nhóm tự thử), chưa đo hiệu quả W1, không đọc tài liệu thực, không commit/push.

## 10/12/2026: Gỡ 3 notebook khỏi Git

- Trưởng nhóm: "không cần commit notebook", yêu cầu gỡ 3 notebook khỏi Git. `git rm --cached` cho `ViGuard_Benchmark_Colab.ipynb`, `ViGuard_HienPhat_Benchmark.ipynb`, `ViGuard_HienPhat_ThucTe.ipynb`; **tệp và output của trưởng nhóm vẫn nguyên trên máy** (kiểm tra 3 tệp còn). Thêm `eval/notebooks/*.ipynb` vào `.gitignore`. Thay đổi mới ở trạng thái đã đưa vào chỉ mục (staged), **chưa commit/push**; bản trên `origin` còn các notebook cũ cho đến khi trưởng nhóm yêu cầu commit.
- Hệ quả: `test_embedded_notebook_contains_current_source_without_data` (notebook nhúng hash `detect.py`) và `test_notebook_cells_are_valid_python` chỉ còn ý nghĩa khi notebook nằm trong Git. Thêm `eval/_repo.py` (`is_tracked`) và cho hai test tự bỏ qua khi notebook không được Git theo dõi (hoặc không có tệp, như trên CI). Eval **38 qua/3 bỏ qua**.
- Các liên kết tới notebook trong `docs/tien-do.md`, `docs/kiem-dinh-thong-ke.md` và `eval/notebooks/README*.md` giờ trỏ tới tệp không có trong repo; nội dung giữ nguyên, chỉ thêm ghi chú ở `eval/notebooks/README.md`. `scripts/tao_notebook_thuc_te.py`, `scripts/dong_bo_notebook_thuc_te.ps1`, `scripts/dong_goi_colab.py` vẫn dùng tệp cục bộ.
- Không đồng bộ notebook với W1: notebook v2 vẫn nhúng `detect.py` cũ (không có W1), nên kết quả Colab/notebook chạy từ nay phản ánh mã **trước** W1 cho đến khi trưởng nhóm chủ động đồng bộ.

## 10/12/2026: W1 liên kết tên gọi ngắn với họ tên đầy đủ

- **Vấn đề:** phân tích lỗi VL03 (`docs/ket-qua-danh-gia.md`, mục 4) cho thấy 11/11 họ tên bị sót là tên gọi một chữ khi nhắc lại ("chị Mai", "anh Khoa", "Ông Vinh báo cáo", "Ms Mitchell"); mọi họ tên đầy đủ đều đã được che.
- **Sửa:** thêm `engine/viguard_engine/coref.py` (`link_short_names`) và gọi ở cuối `detect()` sau khi đã giải quyết chồng lấn và áp danh sách loại trừ. Với mỗi `HO_TEN` từ hai từ trở lên, lấy một hoặc hai từ cuối làm tên gọi; thêm thực thể `HO_TEN` cho `danh xưng + tên gọi` (anh, chị, ông, bà, cô, chú, bác, em, cậu, dì, Mr, Mrs, Ms, Miss, Dr) chỉ phủ phần tên. Điều kiện chặt: bắt buộc có danh xưng đứng trước, chữ cái đầu tên viết hoa, khớp nguyên từ, không đè thực thể sẵn có, tên gọi áp danh sách `exclude`. Nguồn thực thể `dictionary` (đã có trong hợp đồng), không đổi `entities.py`/openapi/web. Tối đa 500 họ tên nguồn mỗi tài liệu.
- **Công tắc đối chứng:** `policy["link_names"]` mặc định bật; đặt `False` để đo ablation. **Lưu ý:** `eval/chay_danh_gia.py` và `eval/benchmark_session.py` gọi `detect()` nên chạy lại VL03 sẽ ra số khác lần đo 1; muốn tái lập đúng số chính thức phải đặt `link_names=False`. Số chính thức VL03 giữ nguyên, không thay.
- **Lỗi tìm thấy khi viết test:** lần đầu `MAX_NAMES` cắt danh sách đã xếp theo độ dài giảm dần nên các tên một từ bị cắt hết khi có nhiều tên. Đổi thành giới hạn theo số người (`MAX_PERSONS`) và giữ mọi dạng tên gọi.
- **Kiểm chứng:** `engine/tests/test_coref.py` 18 test bằng dữ liệu giả (ca dương, ca không bắt: thiếu danh xưng/viết thường/khớp một phần/danh xưng nằm trong từ/xuống dòng, từ thường trùng tên, không đè thực thể, NBSP và "Ms.", 500 tên dưới 2 giây, tích hợp `detect()`, tắt công tắc, `exclude`, NFD). Engine **204 qua/1 bỏ qua** (trước 186), backend **100 qua/3 bỏ qua**.
- **Lỗi test notebook đã xử lý** theo yêu cầu gỡ notebook khỏi Git (mục ngay bên dưới).
- **Chưa làm:** chưa đo hiệu quả (cần tập phát triển/kiểm thử khóa), chưa W2/W3/P. Không đọc tài liệu thực/holdout, không commit/push.

## 10/12/2026: Kế hoạch cải tiến không đụng tới trọng số mô hình

- Trưởng nhóm chọn làm trước ba cải tiến không đụng trọng số và phương án #2 (chính sách học từ ví dụ). Đã lập `docs/ke-hoach-cai-tien-khong-dung-trong-so.md`: W1 liên kết tên gọi ngắn, W2 họ tên không dấu, W3 tự chọn tên nhãn GLiNER, P chính sách từ ví dụ (P1–P4), cùng cách đo, lịch và rủi ro.
- Căn cứ lỗi lấy từ mục 4 của `docs/ket-qua-danh-gia.md`; ngưỡng mô hình không chỉnh vì F2 đã phẳng trong khoảng 0,30–0,50.
- **Chỉ là kế hoạch:** chưa viết mã, chưa chạy đo, chưa thay số VL03, chưa tăng tiến độ VL/CK. Không đọc tài liệu thực/holdout. Trưởng nhóm đang tự thu thập tài liệu; yêu cầu gán đủ nhãn, chia tập phát triển/kiểm thử trước khi chỉnh luật.
- Không commit/push.

## 10/12/2026: Đổi mã đề tài DT-17 thành DT36

- Trưởng nhóm yêu cầu đổi mã đề tài trên toàn bộ tài liệu. Đã thay trong `README.md`, `.gitignore`, `docs/bao-cao/README.md`, `docs/phuong-an-huong-a.md` và nhật ký này; trong XML/metadata của 4 tệp `.docx` (báo cáo v2, báo cáo đề xuất, đề cương, tổng quan nghiên cứu), `ViGuard_CongNghe_ThuVien_MoHinh.docx` và hai tệp `.dc.html` của tờ giới thiệu (ngoài repo).
- Đổi tên tệp: `BaoCao_DeXuat_ViGuard_DT36.docx`, `DeCuong_NghienCuu_ViGuard_DT36.docx`, `DeCuong_ChiTiet_ViGuard_DT36.pdf` (trong `docs/bao-cao/`), `BaoCao_DeXuat_DeTai_DT36_HUIT_SSIIC_2026_v2.docx` (ngoài repo). Đề cương PDF chỉ sửa đúng dòng "Mã đề tài" trên trang 1, không xuất lại từ Word; đã kiểm tra trích xuất văn bản và hình trang 1. Tờ giới thiệu PDF không chứa mã cũ.
- Không sửa notebook (chuỗi khớp là base64 ngẫu nhiên), không đụng dữ liệu thực, `eval/data` hay kết quả benchmark. Các trang đã đăng trên claude.ai (tờ giới thiệu) vẫn hiện DT-17 cho đến khi đăng lại.
- Kiểm chứng: quét lại không còn `DT-17`/`DT17` trong tệp văn bản và XML của .docx; các .docx sửa đều mở được bằng python-docx.
- Git theo yêu cầu: commit `cb18e57` (chỉ tệp liên quan, không đưa ba notebook có output) và push lên `origin/fix/docx-hop-chu-trung` (`8d97027..cb18e57`) thành công. Không đụng trang claude.ai theo chỉ định.
- Tạo PR vào `dev`: máy không có `gh` CLI (Bash và PowerShell) nên chưa tạo được; đã đưa link compare `dev...fix/docx-hop-chu-trung` và nội dung gợi ý để trưởng nhóm tự mở. Nhánh hơn `origin/dev` 9 commit; PR #16 có thể đã mở từ nhánh này. Chưa có xác nhận PR đã được mở hoặc gộp.

## 10/12/2026: Sửa CI thiếu thư viện kiểm thử bảng và biểu đồ

- Trưởng nhóm gửi ảnh GitHub Actions PR #16, run `48404473040`: eval **39 qua/1 bỏ qua/1 lỗi**, lỗi `ModuleNotFoundError: No module named 'matplotlib'` tại test dữ liệu giả `test_synthetic_end_to_end_outputs_real_stats_and_plots`. Phần suy luận giả đã chạy; lỗi ở bước tạo biểu đồ, không phải kết quả chất lượng model.
- Nguyên nhân: đã cài thư viện vào QA local trong phiên trước nhưng workflow chỉ cài `backend/requirements.txt`; chưa khai báo các thư viện phân tích mà test mới cần. Codex nhận thiếu sót cấu hình CI.
- Thêm `eval/requirements-test.txt` ghim pandas 2.3.3 và matplotlib 3.10.8 cùng phiên bản notebook; workflow cài file này và đưa nó vào khóa cache pip. Không cài toàn bộ môi trường Torch/GLiNER/Paddle cho test giả, không bỏ qua test lỗi. Bổ sung hướng dẫn dependency trong script kiểm thử.
- Đang xác minh trong môi trường QA sạch trước commit/push; chưa khẳng định GitHub Actions đã xanh. Giữ notebook/output người dùng, dữ liệu thực/holdout và số VL03/17 việc VL.
- Đã tạo `.qa/venv-ci` mới (Python 3.11.15, không kế thừa QA cũ), cài đúng requirements backend + eval test với constraints từ cache, không cài model. Toàn bộ script qua: engine **186/1 bỏ qua**, eval **40/1 bỏ qua**, backend **100/3 bỏ qua**, web **6**, TypeScript sạch. Local không chạy PostgreSQL thật; kết quả GitHub còn chờ sau khi push. Không chỉ chạy lại test trong môi trường đã được bổ sung thủ công.
- **Đã sửa và xác nhận CI:** commit/push `5704c67` thành công, hook chạy lại đầy đủ và qua. GitHub Actions run [48405567837](https://github.com/klongnguyen/SSIIC-ViGuard-KL/actions/runs/48405567837) của đúng commit trả `status=completed`, `conclusion=success` qua API. Đây là xác nhận workflow có PostgreSQL service đã qua; không suy ra benchmark model hoặc tổng duyệt offline đã hoàn tất. Khi đọc trạng thái bằng Python gặp lỗi issuer TLS của môi trường; chuyển sang HTTPS native dùng kho chứng chỉ Windows, vẫn giữ xác minh TLS và không log thông tin xác thực.

## 10/12/2026: Đã commit và push mã đa định dạng cùng kế hoạch kiểm định

- Commit **`afee8b5`** — `VL14: mở rộng PDF/OCR, quét Excel và kế hoạch kiểm định`, gồm 55 tệp. Hook chạy đầy đủ: engine **186 qua/1 bỏ qua**, eval **40 qua/1 bỏ qua**, backend **100 qua/3 bỏ qua**, web **6 qua**, TypeScript sạch; build web riêng cũng qua. Không bỏ qua hook.
- Push lên `origin/fix/docx-hop-chu-trung` thành công, remote xác nhận `0d85c89..afee8b5`. Lần push trong sandbox không kết nối được GitHub; lần dùng quyền mạng được xét duyệt đã thành công. Không mở PR hoặc gộp vào `dev`/`main`.
- Ba notebook trong commit không chứa output/execution count/metadata phiên chạy. Đối chiếu hash xác nhận các bản notebook người dùng trên máy không bị sửa khi chuẩn bị bản Git. Output cục bộ tiếp tục có thể hiện là thay đổi working tree và không được push.
- Cập nhật tiến độ và ngữ cảnh theo kết quả đã quan sát. Chưa chạy kiểm định đa định dạng mới hoặc thay số VL03/17 việc VL; phần triển khai tiếp theo vẫn là bộ chấm/notebook theo kế hoạch.

## 10/12/2026: Lưu tiến độ và chuẩn bị commit/push phiên đa định dạng

- Trưởng nhóm yêu cầu lưu tiến độ, log rồi commit/push. Phạm vi gồm các thay đổi mã/tài liệu/notebook cơ sở đang có trên `fix/docx-hop-chu-trung`, kèm kế hoạch kiểm định mới; không tạo PR/gộp nhánh hoặc chạy benchmark tài liệu thực.
- Lượt kiểm tra trước commit: engine 186 qua/1 bỏ qua; eval 36 qua/1 bỏ qua và 3 lỗi. Nguyên nhân: test notebook cũ yêu cầu chưa thực thi, môi trường QA thiếu matplotlib, và test đọc AST dùng `t.value` thay cho `n.value`. Sửa kiểm tra cú pháp để giữ notebook/output người dùng; sửa truy cập AST. Bản Git của notebook phải loại output và metadata phiên chạy, kiểm tra riêng trước commit, không thay bản người dùng đang chạy.
- Cài matplotlib 3.10.8 vào `.qa/venv` theo constraints để chạy test tổng hợp. Tải trong sandbox bị chặn socket; lần dùng quyền mạng được xét duyệt đã cài thành công. Không đổi môi trường model/GLiNER hoặc dịch vụ Docker.
- Lượt tiếp theo xác định thiếu pandas và payload notebook cũ không khớp mã nguồn. Đã đồng bộ pandas 2.3.3/scipy 1.16.3 theo bộ benchmark, sửa generator và script đồng bộ để chuẩn hóa LF trước hash/đóng gói, đồng bộ 28 tệp nguồn vào notebook v2. Kiểm tra bảo toàn xác nhận output người dùng không đổi; thêm test payload giống nhau giữa LF/CRLF.
- Kiểm thử sau sửa bằng dữ liệu giả: engine **186 qua/1 bỏ qua**, eval **39 qua/1 bỏ qua** cùng test LF/CRLF mới **1 qua** (tổng 40 ca eval qua), backend **100 qua/3 bỏ qua**, web **6 qua**, TypeScript và build Vite qua. Các ca bỏ qua phụ thuộc model/DB hoặc công cụ chưa có; chưa xác nhận lại GLiNER/PostgreSQL thật hoặc tổng duyệt offline. Hook commit sẽ chạy lại bộ bắt buộc, không bỏ qua hook.
- Chuẩn bị 55 tệp mã/tài liệu; 3 notebook có bản đưa lên Git đã bỏ toàn bộ output, execution count, cell metadata và metadata phiên chạy. Notebook gốc không bị xóa output. Không thêm dữ liệu thực, trọng số, `.env`, khóa hoặc kết quả benchmark vào commit.
- Trạng thái commit/push và kiểm thử cuối sẽ ghi theo kết quả thực tế; chưa coi việc chuẩn bị này là đã lưu lên GitHub hoặc hoàn tất kiểm định chất lượng mới.

## 10/12/2026: Lập kế hoạch kiểm định chất lượng đa định dạng

- Trưởng nhóm xác nhận thay đổi đọc file/OCR chưa được kiểm định thống kê lại và yêu cầu kế hoạch có chỉ số chất lượng, biểu đồ. Codex đối chiếu adapter PDF/ảnh/XLSX, bộ chấm và phương pháp thống kê hiện có; không đọc tài liệu thực, holdout, notebook/output hoặc chạy benchmark.
- Thêm `docs/ke-hoach-kiem-dinh-da-dinh-dang.md`: thiết kế 20 nguồn phát triển/40 nguồn kiểm tra ban đầu, nhóm nguồn/họ mẫu để tránh tính trùng DOCX/PDF/ảnh, nhãn gốc và duyệt độc lập, 5 cấu hình nhận diện, đo OCR/PII/định vị/bản xuất và công duyệt tay. Cỡ mẫu và các ngưỡng là đề xuất cần chốt trước đo, chưa bảo đảm lực kiểm định.
- Đề xuất F2 từ nguồn gốc, Recall, CER/WER, đúng chuỗi PII, che kín/rò rỉ/che thừa và tỷ lệ chặn/xuất; bootstrap theo nhóm, so sánh cặp, hoán vị và Holm cho 12 so sánh chính; 12 biểu đồ M1–M12. Ghi rõ bộ so sánh hiện tại yêu cầu chữ/gold giống nhau nên phải bổ sung căn chỉnh và chấm theo nguồn khi OCR khác nhau.
- Trưởng nhóm tiếp tục trực tiếp chạy notebook; kế hoạch chưa triển khai runner/notebook mới, chưa có số đo/biểu đồ kết quả mới. Giữ số VL03, 17/21 việc VL và trạng thái Git; không commit/push/gộp, không thay dịch vụ hoặc model.

## 10/12/2026: Rà soát đồng bộ log, ngữ cảnh và tài liệu hiện hành

- Theo câu hỏi trưởng nhóm, kiểm tra chéo nhật ký, ngữ cảnh, tiến độ/kế hoạch, bảng công nghệ, tài nguyên và desktop/demo. Log/ngữ cảnh đã được cập nhật qua các lượt; phát hiện một số dòng bảng vẫn ghi chưa build/chờ chốt PDF/Excel.
- Sửa các dòng trạng thái cũ theo bằng chứng đã có: bộ công cụ đã chốt, image đã build/chạy và smoke Linux, launcher không build đã kiểm tra. Thêm tóm tắt hiện hành đầu `NGU-CANH-DU-AN.md`, đánh dấu phần ghi nhận trước là lịch sử, sửa việc còn chờ để không tiếp tục yêu cầu build bản hiện tại.
- Giữ nguyên giới hạn OCR tiếng Việt, desktop Tauri chưa triển khai/chưa đổi lịch Q15, VL21 chưa tổng duyệt tắt Wi-Fi, 17/21 việc VL và kết quả VL03 không đổi. Xác nhận nhánh `fix/docx-hop-chu-trung`, HEAD `0d85c89`; working tree còn nhiều thay đổi/tệp mới, **chưa commit/push/gộp**.
- Chỉ đối chiếu/sửa Markdown và kiểm tra diff/liên kết; không mở tài liệu thực/notebook/output, không thay dịch vụ đang chạy hoặc chạy lại benchmark/test ứng dụng.

## 10/12/2026: Làm rõ build/demo và chuẩn bị launcher không build

- Trưởng nhóm lo thời gian build khi demo và hỏi có thể làm desktop không. Đối chiếu Q15: đã chọn kiến trúc lai, desktop ở Beta. Giải thích build chuẩn bị phiên bản khác với mở ứng dụng/nạp model và xử lý từng tệp; không cần build trước hội đồng.
- Thêm `Mo-ViGuard.cmd` và `scripts/mo_demo.ps1`: tìm/chờ Docker, kiểm tra image sẵn có, compose với override OCR và `--no-build --pull never --wait`, kiểm tra health rồi mở cửa sổ Edge app/trình duyệt. Không tải/cài/build hoặc xóa dữ liệu khi mở; đây là launcher còn phụ thuộc Docker, không gọi là desktop độc lập.
- Viết `docs/phuong-an-desktop-demo.md`: D0 launcher, D1 vỏ Tauri vẫn Docker, D2 Tauri + Python đi kèm theo Q15; các việc runtime/model/IPC/quản trị/offline. Đã hỏi ưu tiên lịch D2, chưa coi là chốt chuyển desktop lên Vòng Loại. Không đọc tài liệu thực hoặc đổi dịch vụ đang chạy để làm desktop.
- Kiểm tra `scripts/mo_demo.ps1 -KhongMoCuaSo` qua, khoảng 4,3 giây trong điều kiện Docker/dịch vụ đã chạy; cả db/api/web báo khỏe, không build/pull/recreate container. Đây không phải số đo khởi động nguội hoặc thời gian suy luận. Thêm `--no-recreate` để nút mở không thay phiên bản container đang dùng; chưa làm bộ cài Tauri và vẫn chờ ưu tiên lịch từ trưởng nhóm.

## 10/12/2026: Khởi chạy bản đa định dạng cho trưởng nhóm test

- Trưởng nhóm yêu cầu chạy dự án để test. Đã xác nhận Docker Desktop 29.9.3; cụm db/api/web hiện có đang chạy bản cũ trên 127.0.0.1:8000/8080. Không đọc tài liệu thực hoặc thay tài khoản/dữ liệu hiện có.
- Docker CLI ngoài sandbox cần quyền truy cập đã được xét duyệt. Chuẩn bị build API/web bằng override OCR, giữ volume PostgreSQL. Thêm thư viện hệ thống Linux cho OpenCV/Paddle CPU trong lớp OCR tùy chọn.
- Đang build/kiểm tra khởi động; chỉ ghi thành công khi health và chức năng mới chạy được. Không coi build hoặc cập nhật container là hoàn tất benchmark/VL21.
- **Đã chạy thành công:** build API/web với override OCR, `compose up -d --no-build --wait` thành công. db/api khỏe, web phục vụ tại **http://127.0.0.1:8080**; `/health` trả `status=ok`, `model=gliner_multi-v2.1`, `db=ok`. Container db/volume và tài khoản được giữ nguyên; không tạo/đổi mật khẩu.
- Kiểm tra trên container Linux bằng dữ liệu sinh trong RAM qua **PDF R1, PaddleOCR CPU offline và XLSX E1** (`CONTAINER_SMOKE_PASS`). Edge thấy trang đăng nhập và bundle đa định dạng mới; đã mở URL bằng trình duyệt mặc định cho trưởng nhóm test. Không mở tài liệu thực hoặc chạy benchmark/VL21; giới hạn dấu tiếng Việt của recognizer vẫn giữ nguyên.

## 10/12/2026: Trưởng nhóm chốt công cụ đa định dạng; bắt đầu triển khai

- Trưởng nhóm chốt bộ công cụ PyMuPDF/PaddleOCR, PDF R1 và Excel E1 theo khuyến nghị; các model nâng cao đưa vào kế hoạch phát triển. Không còn chờ lựa chọn bộ công cụ/OCR/PDF/Excel. Không suy ra quyền đọc tài liệu thực hoặc chạy benchmark trên tập chưa duyệt.
- Bắt đầu adapter PDF/ảnh R1 (thay pixel, dựng PDF mới), XLSX chỉ quét theo ô, PaddleOCR tiến trình riêng với model cục bộ; phiên xem trước RAM 5 phút, quota/chủ sở hữu/hash nguồn/chính sách; web chọn đa định dạng, duyệt trang và vùng che. Trang OCR thiếu/lỗi bị chặn xuất trừ che kín cả trang.
- `.venv` hiện trỏ tới Python đã mất. Đã tải Python 3.11.15 và cài môi trường QA riêng trong `.qa/`, không thay môi trường GLiNER. Lần tải trong sandbox bị chặn mạng; lần dùng quyền mạng được xét duyệt đã thành công. Cài PyMuPDF 2.2/openpyxl 3.1.5/Pillow 13.0.0 và bộ backend theo constraints. Không tải tài liệu thực hoặc trọng số mô hình.
- Đang kiểm tra hồi quy/backend/web và bổ sung ca dữ liệu giả; chưa nghiệm thu, chưa build lại Docker, chưa commit/push. Không thay số liệu VL03 hay số việc VL hoàn tất.
- Đã cài OCR CPU riêng (PaddleOCR/PaddleX 3.8.0, PaddlePaddle 3.3.1) và tải model chính thức detector v5 revision `ca867c897ecbca8873081573a802ad70d499cb94`, Latin v5 `ab2cd5cc5fa6309be2e5acdfe66eca2c2c127d57`; manifest SHA-256 ngoài repo. Thử thêm Latin v3 `d90a4c51cd2c2a4cf1237426c220330bbe698198` để chẩn đoán, không đổi mặc định.
- OCR ảnh giả gặp cache mặc định ngoài vùng ghi và lỗi CPU MKLDNN `ConvertPirAttribute2RuntimeAttribute`; đã cấu hình cache tiến trình riêng và tắt MKLDNN. Model Latin v5 đọc đúng số điện thoại nhưng bỏ một số dấu tiếng Việt dù score cao; từ điển thiếu ký tự tương ứng, v3 cũng thiếu. Không đổi từ điển vào trọng số hoặc coi là đã hỗ trợ đầy đủ: thêm `ocr_limited`, cảnh báo và bắt buộc đọc ảnh gốc/duyệt trang. Trang chưa đọc được/điểm thấp vẫn chặn xuất trừ che cả trang.
- Kiểm tra trình duyệt Edge với backend QA và dữ liệu tự sinh đã qua xem trước PDF, vẽ vùng, duyệt, tải bản che; Excel có vị trí ô và không có nút xuất. Đã render/xem ảnh bản che và kiểm tra PDF đầu ra không có lớp chữ/đính kèm. Lần thử route forwarding Playwright trước đó bỏ byte nội dung file nên lỗi 415; đã chuyển QA sang proxy Vite thực, không sửa parser để chấp nhận tệp lỗi. Thêm tùy chọn VIGUARD_API_URL cho dev proxy.
- Đã chuẩn bị override Docker OCR riêng và [hướng dẫn](huong-dan-da-dinh-dang.md); chưa build Linux/container. Granite-Docling/Surya/Vintern đã có [kế hoạch phát triển](ke-hoach-model-nang-cao.md) theo yêu cầu, chưa tích hợp.
- Kiểm tra cuối Python 3.11.15: **engine 186 qua/1 bỏ qua, backend 100 qua/3 bỏ qua; TypeScript sạch, web 6 qua, build Vite qua**. Ca bỏ qua cần GLiNER/PostgreSQL thật. Browser Edge và API backend QA qua luồng PDF/vùng tự chọn/duyệt/tải và Excel E1; OpenAPI YAML đọc được, bản PDF từ browser đã render/kiểm tra. Chưa chạy eval/benchmark, không mở notebook/output người dùng, không build Docker hoặc gộp nhánh. Dịch vụ QA tạm được dừng sau kiểm tra.

## 10/12/2026: Thu gọn khuyến nghị công cụ cho Vòng Loại

- Trưởng nhóm muốn chưa ưu tiên vấn đề thương mại và hỏi nên chọn mã nguồn nào. Bổ sung khuyến nghị cụ thể vào tài liệu: DOCX/engine giữ nguyên, PyMuPDF cho PDF, PaddleOCR PP-OCRv5 Latin/vi cho scan/ảnh; openpyxl chỉ quét Excel E1 nếu có thời gian. Granite/Surya/Vintern để thử sau.
- Phân biệt lựa chọn công cụ với mức hỗ trợ đã kiểm chứng: hồ sơ 11–12/12 sát, chưa hứa hoàn tất tất cả định dạng trước nộp; demo DOCX là nền. Chưa có quyết định chốt công nghệ/triển khai từ trưởng nhóm, không mua dịch vụ/giấy phép, không sửa mã/cài gói/chạy model.
- Đối chiếu lại tài liệu công khai PyMuPDF, PaddleOCR và openpyxl; giữ nguyên cấm đọc dữ liệu thực, không đổi benchmark hoặc tiến độ VL. Chỉ cập nhật tài liệu và ngữ cảnh.

## 10/12/2026: Làm rõ chi phí và giấy phép công cụ đề xuất

- Trưởng nhóm hỏi vì tưởng các công cụ đều dùng miễn phí. Kiểm tra lại nguồn chính thức và bổ sung tài liệu: PyMuPDF có lựa chọn miễn phí AGPL, kể cả thương mại nếu đáp ứng nghĩa vụ; không mặc định phải mua giấy phép thương mại. Phân biệt phí bản quyền với chi phí hạ tầng/API.
- Giữ nguyên lưu ý Vintern CC BY-NC 4.0 và điều kiện trọng số Surya; PaddleOCR/openpyxl/Granite có giấy phép cho phép dùng miễn phí theo điều kiện tương ứng. Chưa quyết định mua hoặc triển khai công cụ. Chỉ sửa tài liệu, không đọc dữ liệu thực hoặc chạy model.

## 10/12/2026: Đánh giá công cụ và đề xuất nâng cấp đa định dạng

- Trưởng nhóm đề xuất PyMuPDF cho PDF chữ; PaddleOCR/Surya/Granite-Docling-258M/Vintern-1B-v3_5 cho scan; openpyxl cho Excel. Đọc nguồn công khai GitHub/Hugging Face và tài liệu chính thức, đối chiếu `main.py`, extra `files`, constraints; không đọc tài liệu thực/output, cài thư viện/model hoặc chạy benchmark.
- Thêm `docs/de-xuat-da-dinh-dang-20261210.md`: đánh giá vai trò, tọa độ, giấy phép, môi trường, nguồn dẫn; kiến trúc adapter/worker tại máy, PDF chữ → scan/ảnh → Excel tùy chọn; giai đoạn và tiêu chí nghiệm thu. Giữ engine Regex/GLiNER/chính sách hiện có.
- Ghi nhận Vintern hiện CC BY-NC 4.0 từ 11/2026; Surya mã Apache-2.0 nhưng trọng số hạn chế và README cảnh báo tokenizer Transformers >=5.18, trong khi repo ghim 5.22.2. PyMuPDF có AGPL/thương mại; dependency đã liệt kê không đồng nghĩa chức năng PDF đã triển khai. Đề xuất PaddleOCR làm OCR cơ sở, backend còn lại thử nghiệm có điều kiện; chưa khẳng định chất lượng qua đo.
- Excel được mở lại để đánh giá theo đề xuất mới; chưa tự coi đã chốt sửa/xuất Excel. Đề xuất E1 quét/cảnh báo trước, E2 workbook tĩnh mới nếu cần. Trưởng nhóm chưa rõ câu hỏi cấu hình; đã giải thích CPU/RAM/GPU và lập kế hoạch CPU trước, chưa có thông số máy, không đặt yêu cầu mua GPU.
- Cập nhật liên kết bản phương án cũ và ngữ cảnh; chỉ kiểm tra tài liệu, không chạy test ứng dụng, không đổi tiến độ VL, không sửa constraints/mã/notebook, không commit/push.

## 09/12/2026: Điều chỉnh phạm vi đề xuất theo ý kiến không che tệp Excel

- Trưởng nhóm nhận định không nên che dữ liệu trên tệp Excel. Ghi nhận hướng điều chỉnh: tạm đưa che–xuất Excel ra khỏi đợt nâng cấp, tập trung PDF; không suy ra loại Excel vĩnh viễn hoặc tự bổ sung chế độ chỉ quét Excel.
- Cập nhật tài liệu phương án và ngữ cảnh; giữ phần Excel làm tham khảo, bỏ X/F khỏi các mục cần chốt hiện tại, điều chỉnh trình tự sang PDF. P/P-scan/lịch vẫn chưa được trưởng nhóm chốt.
- Chỉ thay tài liệu, không sửa mã ứng dụng hoặc notebook, không đọc dữ liệu thực, không chạy benchmark; kiểm tra diff tài liệu, không chạy test ứng dụng. Chưa triển khai, commit hoặc push.

## 09/12/2026: Codex nạp ngữ cảnh và đề xuất nâng cấp Excel/PDF

- Theo yêu cầu trưởng nhóm, đọc ngữ cảnh và đối chiếu có giới hạn mã nguồn engine, backend, web; xác nhận ứng dụng chỉ nhận/xuất DOCX. Notebook trích chữ XLSX không đồng nghĩa ứng dụng đã che/xuất XLSX. Không đọc tài liệu thực, tập giữ riêng, notebook/output chứa tài liệu; không chạy mô hình, Docker hoặc benchmark.
- Thêm `docs/phuong-an-nang-cap-pdf-excel-20261209.md`, đánh dấu bản 08/12 là lịch sử. Giữ mã X/P/T; bổ sung F cho công thức và lựa chọn PDF scan, phạm vi tích hợp, tiêu chí nghiệm thu và ước lượng có điều kiện. Đề xuất X1/F1/P1/P-scan a/T1, **chưa có quyết định của trưởng nhóm, chưa triển khai chức năng**.
- Đối chiếu tài liệu chính thức openpyxl, pypdfium2 và PyMuPDF; sửa các khẳng định quá mức về raster hóa, AGPL, mất số 0 đầu và thời gian làm. Ghi rõ dữ liệu dùng chung/bộ đệm Excel, pixel PDF, phát hiện sót và giới hạn thread của PDFium.
- Git ban đầu báo khác chủ sở hữu; đọc trạng thái bằng `git -c safe.directory=...` cho từng lệnh, không đổi cấu hình global. Giữ nguyên các thay đổi có sẵn; không commit/push. Kiểm tra tài liệu bằng diff và liên kết nội bộ, không chạy test ứng dụng vì chỉ thay tài liệu phương án.

## 09/12/2026: Trưởng nhóm chạy xong benchmark mô tả trên Colab v2

- Chỉ đọc **output tổng hợp** trong notebook v2 theo yêu cầu giải thích kết quả; không mở văn bản tài liệu, nhãn, checkpoint dự đoán chi tiết hoặc ảnh chứa nội dung. Phiên Colab đã qua import, SentencePiece/AutoTokenizer, hash tokenizer, nạp/warm-up mô hình bằng câu tổng hợp.
- Đầu vào trích được **5 tài liệu/5 nhóm nguồn, 0 tệp chưa xử lý**; 3 DOCX (1036, 251, 1835 từ), 1 DOC cũ qua antiword (278 từ), 1 XLSX qua openpyxl (669 từ), tổng 4069 từ. Đây là trích chữ để nhận diện, chưa xác nhận che xuất nguyên tệp DOC/PDF/XLSX.
- Cả 5 cấu hình hoàn tất trên 5 tài liệu: Regex **13** dự đoán (~0,017 giây cộng các tài liệu); GLiNER thuần **109** (~80,02 giây); GLiNER hậu xử lý **63** (~75,49 giây); Regex+GLiNER **76** (~75,26 giây); ViGuard **76** (~74,94 giây). Thời gian CPU một lượt, loại nạp/warm-up, chưa đủ kết luận độ trễ phân phối. Con số là số dự đoán, chưa biết đúng/sai.
- Ô chấm ghi “BỎ QUA CHẤM: chưa có nhãn đáp án”; `run_status` báo cả 5 cấu hình hoàn tất nhưng `has_labeled_analysis=False`. Kết quả đã lưu Drive vào `benchmark/<phiên>` và xác minh checksum. **Không có Precision/Recall/F1/F2, KTC hay p-value trên bộ thật này.** Đây là suy luận mô hình có sẵn, không phải một lượt huấn luyện. Không thay số VL03 chính thức hoặc tăng số việc VL hoàn tất.

## 09/12/2026: Sửa lỗi Colab tạo venv ở bước ensurepip

- Trưởng nhóm chạy notebook thực tế v2 và báo `venv.EnvBuilder(with_pip=True)` thất bại ở `ensurepip` trên Colab Python 3.13, exit 1. Lỗi xảy ra trước nạp mô hình/đọc tài liệu; traceback bị cắt nên không kết luận chính xác vì sao ensurepip hỏng trong runtime đó.
- Sửa ô môi trường trong generator và notebook đang dùng: tạo venv `with_pip=False`, kiểm tra `pip` trong venv, dùng `python -m pip --python <venv> install pip` từ kernel nếu thiếu, rồi cài bộ ghim vào venv. Cách này theo tài liệu pip về quản lý venv chưa có pip. Giữ lại venv dở dang, không yêu cầu xóa runtime. Mã nhúng đã đồng bộ cùng `eval/chinh_sach.json` cần cho module đối chứng.
- Đã chạy script đồng bộ PowerShell, xác nhận notebook 26 ô và 25 tệp mã/cấu hình nhúng; giữ output người dùng. Chưa có lần chạy lại trên Colab, chưa xác nhận cài đủ thư viện hay benchmark hoàn tất. Không đọc tài liệu, output dự đoán hoặc dùng Docker.

## 09/12/2026: Xây lại notebook tài liệu thực sau lỗi tokenizer

- Trưởng nhóm báo `spm.model` của mDeBERTa bị parser tiktoken đọc và lỗi `Error parsing line b'\\x0e'` khi nạp GLiNER; yêu cầu bỏ notebook cũ và xây lại bài bản. Đây là lỗi luồng tokenizer, không đủ bằng chứng kết luận tệp mô hình hỏng. Không đọc tài liệu, dự đoán hoặc output của người dùng.
- Đã tạo `ViGuard_HienPhat_Benchmark.ipynb` (26 ô, output rỗng) với mã nguồn nhúng từ danh sách cho phép, venv CPU riêng, kiểm tra SentencePiece/AutoTokenizer và SHA trước khi tải trọng số rồi warm-up bằng câu tổng hợp trước khi đọc dữ liệu. Bản notebook cũ được giữ để bảo toàn output. Người dùng trực tiếp chạy 5 cấu hình và lưu Drive.
- `eval/notebook_worker.py` chốt protocol/hash, lưu checkpoint mỗi tài liệu, không ghi đè phiên, tạo bảng/biểu đồ mô tả. Chỉ tính P/R/F1/F2, bootstrap theo tài liệu, hoán vị và Holm khi nhãn từng tài liệu được duyệt, hash khớp và nguồn không trùng biến thể; không coi nhãn trống chưa duyệt là âm tính. `run_status.json` phân biệt lưu Drive với hoàn tất benchmark.
- Kiểm tra cục bộ: tokenizer công khai đúng revision nạp bằng SentencePiece và AutoTokenizer trên câu tổng hợp, `SPM_OK 25`, `AUTO_OK DebertaV2Tokenizer True 27`; 26 kiểm thử pipeline/loader/thống kê trên dữ liệu tổng hợp qua. Torch CPU đã cài vào venv QA riêng. Lần thử cài phần còn lại gặp lỗi pip Windows `cp1258` khi đọc requirements; mã notebook đã thêm `-X utf8`, nhưng **chưa kiểm thử lại được** vì automatic approval review hết credits. Chưa chạy mô hình thật/Colab hoặc xác minh dữ liệu thật; không thay số VL03.
- Hướng dẫn v2 đã đánh dấu ở README, nhưng mã nhúng sau sửa cuối cần được dựng lại và kiểm tra bằng công cụ khi quyền chạy khôi phục. Không coi notebook là đã xác nhận chạy hết trên Colab.

## 09/12/2026: Xác định xung đột CUDA Torch/TorchAudio gây lỗi import GLiNER

- Trưởng nhóm báo lại RuntimeError Transformers bị cắt. Chỉ xem traceback lỗi môi trường của ô nạp mô hình `real-015`, không đọc tài liệu hoặc output dự đoán. Nguyên nhân gốc xác nhận: **Torch CUDA 13.2, TorchAudio CUDA 13.0**, lỗi khi Transformers import thư viện âm thanh; thông báo ModernBertModel là lớp bọc bên ngoài. Không kết luận Python 3.13 là nguyên nhân.
- Notebook tài liệu thực thêm ô người dùng chủ động chạy để gỡ riêng `torchaudio`, thư viện không dùng trong benchmark văn bản. Giữ Torch, constraints, trọng số và thuật toán. Sau khi gỡ phải Restart Kernel; đặt `INSTALL_PACKAGES=False` rồi chạy lại. Có cờ chặn chẩn đoán/nạp mô hình trong kernel vừa gỡ để tránh trạng thái import cũ.
- Chẩn đoán in nguyên nhân ngắn gọn và ghi log thư viện vào tệp tạm `viguard-env-diagnostics.txt`, không chứa văn bản tài liệu. Giữ nguyên toàn bộ output đang có. Hướng dẫn notebook cập nhật theo lỗi đã xác định, không còn yêu cầu gửi lại traceback bị cắt.
- **Kiểm chứng:** cú pháp 36 ô và chương trình Python chẩn đoán con hợp lệ; output cũ được giữ nguyên. Chưa thực thi thao tác gỡ hoặc import mô hình trên Colab, chưa xác nhận benchmark tiếp tục thành công. Không chạy Docker, suy luận hoặc sửa luật theo dữ liệu thật. Thay đổi đang ở working tree.
- Kiểm tra tự động bằng mock bị bộ duyệt phê duyệt chặn do lo ngại một nhánh có thể chạy pip thật; lệnh chưa thực thi. Đã chuyển sang phân tích AST thuần, xác nhận lệnh gỡ chỉ nhắm `torchaudio` và hai ô có chặn yêu cầu restart; kiểm tra tĩnh qua, không gỡ gói cục bộ.

## 09/12/2026: Chẩn đoán lỗi import Transformers trên kernel Colab Python 3.13

- Trưởng nhóm báo RuntimeError trong lazy import của Transformers; traceback được gửi bị cắt mất nguyên nhân gốc. Chưa đủ bằng chứng kết luận thiếu thư viện, xung đột Torch/vision/audio, NumPy hoặc lỗi khác; không tự gỡ/hạ phiên bản theo phỏng đoán.
- Chỉ đọc mã cài môi trường/nạp mô hình và constraints: bộ ghim được ghi đã kiểm thử Python 3.11, kernel người dùng là Python 3.13. Đây là điểm cần kiểm tra, chưa phải nguyên nhân được xác nhận. Đã yêu cầu người dùng cung cấp các dòng cuối traceback, không gửi nội dung tài liệu.
- Thêm ô “Chẩn đoán môi trường trước khi nạp mô hình” vào notebook: liệt kê phiên bản đã cài/đang nạp, thử import Torch/Transformers/GLiNER trong tiến trình mới, chỉ in chuỗi nguyên nhân gốc và pip check. Không tải trọng số, không suy luận, không mở tài liệu. Cảnh báo cần Restart Kernel nếu bản trong bộ nhớ khác bản đã cài.
- Kiểm tra cú pháp tĩnh notebook và chương trình Python con qua; agent chưa chạy chẩn đoán trên kernel Colab. Giữ output người dùng, chưa đổi constraints hoặc khẳng định đã sửa dứt điểm. Chờ kết quả chẩn đoán môi trường do người dùng cung cấp.

## 09/12/2026: Giải thích phương pháp benchmark notebook theo yêu cầu trưởng nhóm

- Trưởng nhóm hỏi cách chạy benchmark. Agent chỉ đối chiếu mã các ô cấu hình/chạy/chấm điểm; không đọc tài liệu, nhãn thật hoặc output. Cấu hình mã hiện tại: CPU, seed 2026, chính sách rỗng, 5 cấu hình Regex/GLiNER thuần/GLiNER hậu xử lý/kết hợp/ViGuard.
- Làm rõ hai giai đoạn: chạy suy luận lưu dự đoán/thời gian và chấm chất lượng bằng nhãn đáp án đã duyệt. Các biểu đồ số dự đoán không phải Precision/Recall/F1. Không dùng dự đoán làm đáp án, không huấn luyện hoặc chỉnh ngưỡng theo tập kiểm tra trong phiên.
- Phương pháp chấm khi có nhãn: khớp chặt vị trí/loại, khớp chồng lấn riêng, mức che kín/lộ; bootstrap cặp theo tài liệu, hoán vị đầu ra theo tài liệu và Holm. Số nguồn ít/cùng doanh nghiệp hạn chế suy luận; các cặp Word/PDF không được coi là nguồn độc lập.
- Chưa xác nhận benchmark dữ liệu thật hoàn tất; giải thích quy trình không làm thay đổi tiến độ hoặc số liệu chính thức. Ràng buộc không đọc tài liệu và chỉ chạy bằng notebook vẫn giữ nguyên.

## 09/12/2026: Sửa điều kiện gói đầu vào quá chặt khi người dùng chạy notebook tài liệu thực

- Người dùng báo `ValueError: Sai gói dữ liệu hoặc gói vượt 100 MB` tại kiểm tra `set(archive.namelist()) != allowed`. Lỗi cũ gộp sai cấu trúc và dung lượng, chỉ nhận đúng ba JSON ở gốc. Không mở/tải/đọc ZIP hay output tài liệu để chẩn đoán; chỉ dựa trên traceback và mã nguồn.
- Thêm `eval/real_input_loader.py`, nhúng mã vào ô dữ liệu của notebook để dùng ngay dù ZIP engine trên Drive chưa cập nhật. Nhận ZIP tài liệu gốc với thư mục con, gói JSON có thư mục bọc/README và Office DOCX/XLSX trực tiếp. Tách lỗi kích thước/mật khẩu/path traversal/symlink/hash; giữ giới hạn, không nới kiểm tra an toàn để bỏ qua lỗi.
- Trích chữ khi chính người dùng chạy ô: DOCX qua engine, PDF qua pypdf, XLSX qua openpyxl (không tính công thức), DOC cũ qua antiword trên kernel Linux nếu bật cờ. PDF ảnh chưa có OCR, định dạng lạ hoặc đọc lỗi được báo riêng; không coi là đã xử lý đủ. Không dùng Docker. Chỉ loại biến thể PDF có Word cùng nhóm, giữ PDF đứng riêng.
- Tạo thư mục đầu vào riêng mỗi lần, ghi trạng thái/hash, vô hiệu hóa `DOCS` cũ khi bắt đầu ô để tránh dùng nhầm đầu vào nếu lần nạp thất bại. Giữ output đang có của người dùng, không xem nội dung output.
- **Kiểm chứng:** `test_real_input_loader.py` có **11 ca qua**, chỉ dùng ZIP/văn bản/DOCX/XLSX/PDF trắng được tạo trong test. Kiểm tra tĩnh cú pháp mọi ô qua; chưa chạy loader trên dữ liệu người dùng hoặc gọi Drive. Thêm suite vào `scripts/kiem_thu.sh`, chưa chạy lại toàn bộ bộ test trong lượt này.
- Ràng buộc không đọc tài liệu vẫn có hiệu lực. Người dùng cần mở lại notebook và chạy lại ô nạp để kiểm tra kết quả thực tế; agent chưa khẳng định cấu trúc hoặc nội dung ZIP thật.

## 09/12/2026: Gắn tệp Drive đầu vào mới; trưởng nhóm cấm agent đọc tài liệu

- Trưởng nhóm cung cấp ID Drive `1xS8Rgw7JVx0ncj_thjtU6K0oODeFOQC4` và yêu cầu rõ **agent không được đọc tài liệu**. Từ yêu cầu này, không mở liên kết, tải/giải nén tệp, đọc bản trích/screenshot hoặc output chứa nội dung tài liệu; không chạy suy luận thay người dùng. Chỉ sửa mã cấu hình/hướng dẫn và ghi log. Không khẳng định đã kiểm tra nội dung/định dạng tệp Drive.
- Notebook `ViGuard_HienPhat_ThucTe.ipynb`, ô `real-005`, đã gắn `REAL_DATA_DRIVE_ID` đúng ID trên, mặc định `USE_LOCAL_INPUTS=False`. Khi người dùng tự chạy ô, kernel dùng tài khoản của họ tải tệp và kiểm tra gói đầu vào; tên cache có ID để tránh lẫn ZIP cũ.
- Giữ bước lưu kết quả vào Drive cha trước đó, `benchmark/<phiên>`. Thao tác tải, đọc và đánh giá thuộc người dùng thực hiện trong notebook; agent chưa thực thi các bước đó.
- Kiểm tra tĩnh cú pháp mọi ô và các chuỗi cấu hình ID/đường dẫn: qua. Không kiểm tra bằng dữ liệu thật hoặc chạy ô đọc dữ liệu. Giữ output người dùng, sửa chưa commit khi notebook đang được sử dụng.

## 09/12/2026: Chuyển kiểm tra tài liệu thực sang notebook theo yêu cầu trưởng nhóm

- Trưởng nhóm chỉ định thư mục tài liệu thu thập ngoài repo và yêu cầu kiểm tra, sau đó sửa rõ phương thức: **dùng notebook, không chạy Docker**. Agent đã dùng sai phương thức khi bắt đầu một container cục bộ không mạng; đã dừng đúng container worker, không dừng các container demo khác. Lượt này chưa hoàn tất và không được dùng làm kết quả notebook hoặc kết luận benchmark.
- Đã kiểm kê 8 tệp nguồn hợp lệ và 1 tệp khóa Office bỏ qua; có 3 cặp DOCX/PDF, một DOC cũ và một XLSX, tương ứng 5 nhóm nguồn. Trích chữ cục bộ, ghi hash; DOC cũ chuyển sang bản DOCX riêng bằng Word late binding, macro tắt, không sửa nguồn. Cách gọi COM ban đầu gặp lỗi type library, đã chuyển được bằng late binding. Kiểm tra hash sau chuẩn bị: nguồn không đổi.
- Tạo `eval/notebooks/ViGuard_HienPhat_ThucTe.ipynb` (32 ô) và `README_HienPhat.md`: chạy trên kernel Windows/Colab, người dùng trực tiếp điều khiển từng cấu hình; mặc định 5 nguồn ưu tiên Word để tránh đếm trùng PDF. Không dùng dữ liệu VL03 hay dự đoán Docker làm đầu vào cho lần kiểm tra mới.
- Đầu vào thực/checkpoint cục bộ ở thư mục kết quả ngoài Git. Gói `hien_phat_inputs.zip` chỉ có chữ trích, manifest nguồn và checksum, không có dự đoán; người dùng tự upload nếu chọn Colab. Không tự chuyển tài liệu thực lên Drive/Colab hoặc commit tài liệu vào repo.
- Chưa có nhãn đáp án: notebook chỉ xuất số đếm, thời gian, trang duyệt và bản text che chưa duyệt; không báo P/R/F1/F2/p-value chất lượng. Có phần tính thống kê riêng khi đã cung cấp/duyệt nhãn và công bố việc người gán đã xem dự đoán hay chưa. PDF/XLSX chỉ là kiểm tra trên chữ trích, chưa chứng minh che xuất nguyên tệp.
- **Kiểm chứng chuẩn bị:** cấu trúc notebook và cú pháp mọi ô qua; nhánh local và nhánh ZIP đều đọc đúng 8 biến thể/5 nhóm, SHA-256 hợp lệ; không chạy mô hình trong kiểm tra notebook. Đã mở notebook trong VS Code; quan sát 3 ô đầu có execution_count, các ô cài thư viện/suy luận chưa có execution_count tại lúc kiểm tra. Giữ output người dùng; chưa xác nhận lần suy luận notebook thật hoàn tất.
- Lượt Docker dở dang được đánh dấu `aborted_by_user_method_correction` trong kết quả riêng ngoài Git; không tiếp tục. Quy ước notebook cho phần này được ghi vào ngữ cảnh. Các sửa notebook/tài liệu vẫn ở working tree, chưa commit output đang thao tác.

## 09/12/2026: Trưởng nhóm đề xuất đánh giá thêm trên tài liệu tự thu thập

- Trưởng nhóm nhận thấy nhiều F1/Recall theo loại đạt 100%, nghi ngờ ảnh hưởng của bộ nhỏ và dữ liệu giả; thông báo sẽ bổ sung tài liệu thu thập được để tính chỉ số trên tập này. **Chưa nhận tài liệu mới hoặc nhãn, chưa chạy đánh giá.**
- Đối chiếu số chính thức VL03: 12 tài liệu/204 thực thể; CMND và số thẻ mỗi loại chỉ 2 đáp án, CCCD 9, email 21. Các trường số giả được sinh hợp lệ theo định dạng nên chưa đại diện đầy đủ tình huống thực tế. Không đồng nhất F1/Recall với điểm tin cậy của mô hình; ViGuard còn có thành phần regex.
- Quy trình cho tập mới: ghi nguồn/phạm vi sử dụng, tách khỏi VL03 và tập giữ riêng hiện có, loại tài liệu trùng/gần trùng; gán nhãn và duyệt trước khi xem dự đoán; chốt mã nguồn/ngưỡng/chính sách rồi đo riêng trên cùng tập cho các cấu hình. Không dùng chính lỗi tập kiểm tra mới để chỉnh luật rồi báo lại như kiểm chứng độc lập.
- Chưa có nhãn đáp án thì chỉ quét/kiểm tra đầu ra, chưa tính được P/R/F1/F2 đáng tin cậy. Cần báo số tài liệu, số thực thể theo loại, số tài liệu chứa loại, KTC và mức độ che kín/lộ. Bootstrap có thể suy biến ở loại toàn đúng; không diễn giải KTC [1,1] trên mẫu nhỏ là chắc chắn đúng 100% ngoài thực tế.
- Không commit tài liệu chứa dữ liệu cá nhân thật; bản đưa lên Colab nên dùng dữ liệu công khai phù hợp hoặc thay giá trị nhạy cảm nhưng giữ cấu trúc/định dạng và ghi rõ cách thay. Giữ số liệu VL03 và tiến độ hiện tại cho đến khi có kết quả thực tế trên tập mới.

## 09/12/2026: Chốt ghi log sau mỗi thao tác hệ thống; đối chiếu trạng thái Colab hiện tại

- Trưởng nhóm yêu cầu ghi log thường xuyên sau mỗi thao tác được báo lại/quan sát được, không đợi nhắc. Đã đưa quy tắc vào `CONTRIBUTING.md` và ngữ cảnh ngoài repo; thử lại thì bổ sung kết quả vào mục tương ứng. Không ghi thành công khi mới có cấu hình/hướng dẫn, không lưu bí mật vào log.
- **Đã quan sát:** người dùng mở notebook qua kernel Colab, output ghi Linux/Python 3.13.16, thư mục `/content`; gặp `FileNotFoundError` do kernel chưa có ZIP. Đã giải thích VS Code là giao diện trên Windows, Python thực thi trên máy Google; số đo hiệu năng ở Colab phải ghi là môi trường Colab.
- **Người dùng đã cung cấp:** ZIP Drive ID `14c9vXHQ-4CKABH0qQgPPXDB8Q2ENXZro`; đã sửa ô nạp dữ liệu và hướng dẫn trong working tree để xác thực/tải ZIP bằng Colab. Đích lưu là Drive cha `10nAwUDnwoSxJvzAi2xsaewhoAc0QvkIE` → `benchmark/<phiên>`.
- **Đang chờ kết quả thực tế:** chưa nhận xác nhận tải/giải nén ZIP, chạy đánh giá mô hình hoặc lưu kết quả Drive thành công. Không thay số chính thức VL03, không tăng tiến độ hoàn tất từ việc hướng dẫn/cấu hình.
- Chỉ cập nhật quy ước và nhật ký trong lượt này; giữ trạng thái notebook người dùng đang thao tác. Các sửa sau `0d85c89` chưa commit/push.

## 09/12/2026: Nạp ZIP benchmark trực tiếp từ tệp Drive trưởng nhóm đã upload

- Trưởng nhóm cung cấp tệp Drive ID `14c9vXHQ-4CKABH0qQgPPXDB8Q2ENXZro`. Ô bootstrap của notebook dùng ID này khi kernel chưa có repo/ZIP: xác thực bằng tài khoản Colab, tải bằng Drive API, kiểm tra giới hạn kích thước/định dạng/MD5, sau đó kiểm tra đường dẫn và SHA-256 trong gói trước khi giải nén.
- Tái dùng kết nối Drive cho bước lưu kết quả vào thư mục cha đã cấu hình, `benchmark/<phiên>`. Không đổi quyền chia sẻ; không cần dữ liệu công khai. Giữ `BUNDLE_PATH`/upload thủ công làm dự phòng.
- Giữ output người dùng ở các ô khác; sao lưu notebook vào `eval/runs/notebook_backups/`. Sửa đang trong working tree khi người dùng thao tác; chưa commit output người dùng.
- Kiểm tra cú pháp mọi ô, gọi đúng ID, giải nén/hash đủ 12 nhãn bằng mock tải mạng và ZIP local: qua. Chưa xác thực hoặc tải tệp Drive thật từ phiên agent; chưa chạy benchmark mô hình.

## 09/12/2026: Sửa ô nạp ZIP khi người dùng chạy kernel Colab chưa có dữ liệu

- Người dùng gặp `FileNotFoundError` tại `/content/viguard_colab.zip`: ZIP trên ổ D: chưa được upload vào server Colab đang chạy notebook.
- Sửa riêng ô bootstrap: hiện danh sách mục trong `/content`, tìm ZIP tối đa hai cấp thư mục con, cho điền `BUNDLE_PATH`, thêm nút `ipywidgets.FileUpload` để chọn ZIP trực tiếp. Thiếu tệp thì hướng dẫn dừng và chạy lại ô sau khi upload; nhiều ZIP thì yêu cầu chọn rõ bản. Giữ kiểm tra đường dẫn, kích thước và SHA-256.
- Sao lưu notebook có output người dùng ở `eval/runs/notebook_backups/`; giữ output các ô khác, xóa output lỗi đã lỗi thời của riêng ô vừa sửa. Bản sửa đang ở working tree khi người dùng tiếp tục thao tác notebook.
- Kiểm tra cú pháp và thử phát hiện ZIP trong thư mục con, giải nén, kiểm tra hash đủ 12 tệp nhãn bằng thư mục tạm: qua. Không chạy mô hình hoặc ghi Drive.

## 09/12/2026: Làm rõ dữ liệu đầu vào và lưu kết quả Colab vào thư mục Drive được chỉ định

- Theo yêu cầu trưởng nhóm, notebook tăng lên **45 ô**: thêm bảng kiểm kê 12 văn bản/204 thực thể VL03 trong `eval/data/` và hướng dẫn dữ liệu đã nằm trong ZIP; không dùng tập giữ riêng chưa duyệt.
- Thêm `eval/benchmark_drive.py`: dùng ID thư mục cha `10nAwUDnwoSxJvzAi2xsaewhoAc0QvkIE`, xác thực do người dùng trong Colab, kiểm tra quyền thêm tệp, tạo/tìm thư mục `benchmark`, lưu từng phiên vào thư mục con. Tải ảnh/CSV/báo cáo/checkpoint/ZIP, giữ cấu trúc, đối chiếu MD5, chạy lại cập nhật cùng phiên; không đổi quyền chia sẻ hoặc di chuyển dữ liệu.
- Chỉnh notebook và `eval/notebooks/README.md`; `SAVE_TO_DRIVE=True` mặc định theo yêu cầu, chỉ báo đã lưu sau upload xác nhận thành công. Người dùng đang chạy ZIP cũ cần runtime/gói mới. Chưa tạo thư mục hay upload Drive thật từ phiên agent vì không có kết nối Drive đã xác thực.
- Thêm `eval/test_benchmark_drive.py`, cập nhật `scripts/kiem_thu.sh`; **21 test eval qua** trên máy, gồm kiểm tra đúng thư mục cha, cập nhật không trùng và chặn tài khoản chỉ đọc bằng API giả. Không chạy mô hình thật, không dùng credential người dùng trong kiểm thử.

## 09/12/2026: Notebook benchmark Colab trong VS Code để trưởng nhóm trực tiếp chạy và quan sát

| | |
|---|---|
| Nhánh | `fix/docx-hop-chu-trung` |
| File | `eval/notebooks/ViGuard_Benchmark_Colab.ipynb`, `eval/notebooks/README.md`, `eval/benchmark_stats.py`, `eval/benchmark_session.py`, `eval/benchmark_plots.py`, `eval/requirements-notebook.txt`, `eval/test_benchmark.py`, `eval/chay_danh_gia.py`, `eval/README.md`, `scripts/dong_goi_colab.py`, `scripts/kiem_thu.sh`, `.gitignore`, `docs/kiem-dinh-thong-ke.md`, `docs/tien-do.md` |

- **Yêu cầu:** trưởng nhóm muốn tự chạy đánh giá trong notebook Colab ngay trong VS Code để nắm số liệu, thay vì agent thực hiện trọn benchmark. Đã kiểm tra máy có tiện ích chính thức `Google.colab` và Jupyter; việc đăng nhập/chọn kernel do trưởng nhóm thao tác.
- **Notebook 41 ô, output trống:** công thức TP/FP/FN → P/R/F1/F2, hai chế độ `historical` (đọc số chính thức) và `new` (tự chạy từng cấu hình), mặc định 5 cấu hình (ViGuard và 4 đối chứng), tùy chọn pii-v1 để đủ 6. CPU/CUDA do người dùng chọn; tải mô hình bằng script revision/SHA-256 có sẵn. Không có bước huấn luyện.
- **Khả năng tái lập:** mỗi phiên có thư mục mới ở `eval/runs/` (gitignore); lưu commit, hash mã nguồn/dữ liệu/chính sách, seed, phiên bản thư viện, thiết bị, hash tệp mô hình; checkpoint sau từng tài liệu, chặn ghi đè và không ghép checkpoint khác protocol. Không ghi đè `eval/results/ket_qua.json`.
- **Thống kê:** micro F2 từ số đếm gộp; macro F2 trên các loại có đáp án; KTC 95% percentile bootstrap theo tài liệu và bootstrap cặp ΔF2; p hai phía hoán vị cả đầu ra theo tài liệu (exact n ≤ 14, còn lại Monte Carlo +1), hiệu chỉnh Holm theo họ so sánh chốt trước. Không dùng đuôi bootstrap làm p-value hoặc mặc định McNemar thường trên các thực thể phụ thuộc.
- **Bảng/hình:** xuất CSV, Markdown, PNG 300 dpi/SVG. Chế độ số cũ có B1/B3/B4/B6/B7/B8; dự đoán mới có B1/B2/B3/B4/B5/B10, đo thời gian mới là tùy chọn 3 lượt mỗi độ dài. Ma trận là ghép chẩn đoán, tách lỗi ranh giới; B10 là nhóm lỗi kỹ thuật. Chưa tự tạo B9/kappa hoặc kết luận tổng quát hóa khi thiếu dữ liệu độc lập.
- **Đưa tệp lên Colab:** `scripts/dong_goi_colab.py` chỉ gói danh sách mã nguồn, notebook và VL03 giả được cho phép; không gói bí mật, mô hình, hồ sơ cá nhân hoặc tập giữ riêng. Notebook kiểm tra đường dẫn ZIP và hash trước khi giải nén. Có hướng dẫn Upload to Colab, Contents và lưu ZIP kết quả.
- **Tập giữ riêng:** mặc định không đưa lên kernel; chạy tập giữ riêng/ngoài bị chặn nếu chưa xác nhận nhãn đã duyệt. Giữ nguyên ghi chú mất tính độc lập của Q16/bảng. VL03 là tập phát triển cho lần chạy mới, không gọi số liệu mới là kiểm chứng độc lập.
- **Kiểm chứng:** 19 test eval qua (5 cũ + 14 mới), kiểm tra cấu trúc notebook và chạy toàn bộ chế độ historical bằng kernel Python local; toàn bộ luồng new cũng chạy qua với mô hình giả rỗng trên 3 tài liệu QA. Đối chiếu p hoán vị với SciPy trên dữ liệu kiểm thử, xem ảnh xuất để kiểm tra bố cục. Chưa chạy benchmark mô hình thật trên Colab hay tập giữ riêng. `resource` chỉ import khi đo kiểu Linux để notebook có thể import phần cấu hình trên Windows.
- **Tiến độ:** VL04/VL08 vẫn Xong, Vòng Loại 17/21 việc; lần đo chính thức không đổi. Phần suy luận mới, kết quả kiểm định thực tế và diễn giải cuối cùng chờ trưởng nhóm trực tiếp chạy notebook.

## 09/12/2026: Trưởng nhóm xác nhận VL04 và VL08 đã hoàn tất

| | |
|---|---|
| Nhánh | `fix/docx-hop-chu-trung` |
| File | `docs/tien-do.md`, `docs/ke-hoach-trien-khai.md`; ngữ cảnh ở `../NGU-CANH-DU-AN.md` (ngoài repo) |

- Theo xác nhận trực tiếp của trưởng nhóm, đánh dấu **VL04** (chốt đề tài với giảng viên và việc nội bộ) và **VL08** (đăng ký dự thi) là **Xong**; bỏ hai việc khỏi danh sách chờ xác nhận.
- Tiến độ Vòng Loại tăng từ 15 lên **17/21 việc hoàn tất**. Còn VL01, VL18 (kiểm tra ngoại tuyến toàn cụm), VL20 và VL21.
- C2 về quy định dùng AI là mục riêng; xác nhận VL04/VL08 không cung cấp kết luận cho C2. Giữ mục này chờ ghi nhận kết luận.
- Chỉ cập nhật tài liệu, không đổi mã nguồn hoặc dữ liệu. Kiểm tra diff và tính nhất quán giữa tiến độ, kế hoạch, ngữ cảnh; giữ kết quả kiểm thử của commit `4bc00d0`.

## 09/12/2026: Codex tiếp nhận ngữ cảnh, đối chiếu tiến độ và rà soát trước khi đồng bộ GitHub

| | |
|---|---|
| Nhánh | `fix/docx-hop-chu-trung`, tách từ `dev` (`3e4302c`); chưa gộp vào `dev`/`main` |
| File | `docs/tien-do.md`, `docs/ke-hoach-trien-khai.md`, `docs/phuong-an-can-chot-dot-2.md`, `docs/cong-nghe-theo-giai-doan.md`, `eval/nhat-ky-nhan.md`, `docs/bao-cao/README.md`, `.gitignore`; ngữ cảnh ở `../NGU-CANH-DU-AN.md` (ngoài repo) |

- Theo yêu cầu trưởng nhóm, Codex tiếp nhận phần việc đã có của Claude; rà soát và gom thay đổi Q16, sửa hộp chữ Word, tập giữ riêng và tài liệu vào nhánh hiện tại. Không khôi phục toàn bộ PR hướng dẫn đo lường đã bị hoàn tác.
- Kiểm tra trực tiếp GitHub ngày 09/12: `dev` = `3e4302c`, `main` = `37aed65`; PR #12 đã bị PR #13 hoàn tác. Bổ sung lại tài liệu tiến độ hiện hành và nhật ký nhãn theo yêu cầu lần này; bảng tiến độ 06/12 được đánh dấu là lịch sử.
- Sửa trạng thái cũ ở kế hoạch: VL12/VL13 đã có cả web và backend; VL01 đã có một phần đo mô hình; VL18 còn tổng duyệt ngoại tuyến; VL20 mới có tài liệu chuẩn bị. Chưa có xác nhận đã nộp VL08 hoặc kết luận GVHD/C2. CK09/CK13 đã có một phần làm sớm.
- Giữ rõ sự cố tập giữ riêng ở mục Q16 và README: 20 tài liệu, 448 thực thể; nhãn chưa duyệt; phần kết quả đã bị ảnh hưởng không được coi là độc lập. Lần rà soát này chỉ kiểm tra số đếm và vị trí nhãn, không chạy bộ nhận diện trên tập giữ riêng, không sửa luật hoặc nhãn theo tập này.
- **Kiểm chứng:** chạy `sh scripts/kiem_thu.sh`: engine **170 qua, 1 bỏ qua** (GLiNER thật), eval **5 qua**, backend **90 qua, 3 bỏ qua** (PostgreSQL thử), web **TypeScript sạch, 6 qua**. Nhãn giữ riêng: **448/448 vị trí hợp lệ** trên 20 tài liệu. Không đo lại để thay số chính thức VL03.
- **Tài liệu:** bổ sung tổng quan nghiên cứu `ViGuard_Literature_Review_RQ_Gaps_Contributions.docx`; giữ bản nháp nghiên cứu cũ và ghi rõ đã lỗi thời trong README báo cáo. Đề cương chi tiết hiện hành thực tế là `DeCuong_ChiTiet_ViGuard.docx` và PDF cùng bản đề cương; có thông tin sinh viên thật nên chỉ giữ ở máy, thêm quy tắc bỏ qua trong Git. Bỏ qua tệp khóa Office `~$*`.
- **Còn lại:** build lại image Docker với bản sửa hiện hành; duyệt nhãn; bổ sung bảng do người độc lập soạn; VL20/VL21 và các quyết định X/P/T, C2/C3/Q13/C7. Chưa thực hiện build Docker hoặc gộp nhánh trong đợt đồng bộ này.

## 09/12/2026: Q16 = b: nhận số hộ chiếu, mã số BHXH, số thẻ BHYT theo nhãn; STK, CMND theo tiêu đề cột bảng

| | |
|---|---|
| Nhánh | `fix/docx-hop-chu-trung` |
| File | `engine/viguard_engine/labeled_ids.py` (mới), `engine/viguard_engine/detect.py`, `engine/viguard_engine/anonymize.py`, `engine/tests/test_labeled_ids.py` (mới), `backend/app/policy.py`, `web/src/entities.ts`, `docs/openapi.yaml`, `eval/HUONG-DAN-GAN-NHAN.md`, `eval/xay_du_lieu.py`, `eval/viet_bang.py`, `eval/giu_rieng/*`, `docs/phuong-an-ho-chieu-bhxh.md` |

- **Vì sao:** ba loại số này không có chữ số kiểm tra, trước đây engine bỏ qua hoàn toàn: tài liệu xuất ra còn nguyên số hộ chiếu, số BHXH. Trưởng nhóm chốt Q16 = b: nhận theo nhãn trường, như cách người che tay vẫn làm.
- **Cách nhận** (`labeled_ids.py`): (1) nhãn đứng trước trên cùng dòng, trong 40 ký tự, giữa nhãn và số không có chữ số khác; (2) nhãn chiếm trọn dòng ngay trước (ô nhãn và ô giá trị của bảng Word); (3) cột bảng chữ ngăn bằng `|` hoặc tab có tiêu đề là nhãn, áp dụng cả cho STK, CMND (trước đây trong bảng thường sót vì từ khóa ở dòng tiêu đề, cách xa giá trị).
- **Chống bắt nhầm:** kiểm tra hình dạng (hộ chiếu 1–2 chữ cái + 6–8 số; BHYT 2 chữ cái + 13 số; BHXH dãy số liền); BHXH 10 số là chuẩn, nhãn đứng sát thì nhận 6–15 số; bỏ số kèm %, "đồng", có dấu ngăn hàng nghìn; bỏ cột "Khấu trừ BHXH", "Mức đóng"; mã BHXH 12 số là CCCD hợp lệ thì để CCCD. Khi trùng đoạn với MST, số thẻ: loại có nhãn gần hơn thắng, rồi xếp hạng (BHYT, hộ chiếu > CCCD > CMND > BHXH > STK > số thẻ > SĐT > MST).
- **Test:** 27 ca mới, gồm các bẫy "BHXH 8%", "BHXH (8%): 1.029.000 đồng", mã sản phẩm dạng chữ + số, cột tiền trong bảng lương, số 10 chữ số tình cờ đúng MST, BHYT có 13 số cuối đúng Luhn. Toàn bộ: engine 170 qua (1 bỏ qua), eval 5, backend 90, web 6.
- **Bộ VL03:** module mới không bắt thêm gì trên 12 tài liệu, nên số liệu chính thức lần đo 1 không đổi.
- **Sự cố:** đã chạy riêng module mới trên tập giữ riêng trước khi trưởng nhóm duyệt nhãn (27 kết quả, đều khớp nhãn, không sửa gì sau đó). Ghi trong `eval/giu_rieng/README.md`; kết quả các bảng A5, C4, D3 và ba loại mới trên tập này không coi là độc lập.
- Tập giữ riêng: gán nhãn số hộ chiếu (A2), số sổ BHXH (A6), điền mã BHXH vào cột có sẵn của tờ khai TK1-TS (A5); 448 thực thể.

## 09/12/2026: Sinh nháp tập giữ riêng 20 tài liệu; tải bản gốc biểu mẫu

| | |
|---|---|
| Nhánh | `fix/docx-hop-chu-trung` |
| File | `eval/giu_rieng/` (mới: `sinh_nguon.py`, `xay_du_lieu.py`, `nguon/`, `data/`, `chinh_sach.json`, `README.md`), `docs/khung-tap-giu-rieng.md`, `.gitattributes`, `.gitignore` |

- **Bản gốc:** tải Nghị định 30/2020/NĐ-CP bản ký số từ cổng văn bản Chính phủ; đối chiếu Phụ lục III, ghi đúng số mẫu nhóm C (1.4, 1.5, 1.8, 1.9). Các văn bản khác: vbpl.vn, mof.gov.vn chỉ chạy được trong trình duyệt, nhiều đường dẫn trên cổng tỉnh đã hỏng, nên trưởng nhóm tải tay. Danh mục, mức tin cậy, SHA-256 ở `ViGuard-tai-nguyen/mau-goc/NGUON.md` (ngoài repo).
- **Tập nháp:** 20 tài liệu, 444 thực thể (Họ tên 124, Tổ chức 42, Địa chỉ 40, SĐT 38, CCCD 36, Email 32, STK 31, Mã dự án 30, MST 28, Số thẻ 28, CMND 15). Dữ liệu giả, hạt giống cố định; địa chỉ sau 01/7/2025 lấy xã/phường, tỉnh từ dữ liệu đơn vị hành chính 2025; tài liệu lập trước 2025 dùng địa chỉ cũ và CMND. Chính sách mã dự án riêng ("Sao Mai", "Hải Đăng"), khác bộ VL03.
- `xay_du_lieu.py` dùng lại hàm `build` của `eval/xay_du_lieu.py`, sinh thêm trang duyệt `duyet.html` tô màu từng nhãn (không commit).
- **Trạng thái lúc sinh nháp:** chưa chạy ViGuard, chờ trưởng nhóm duyệt nhãn. Sau đó có sự cố chạy module Q16 trước khi duyệt; xem mục Q16 phía trên và `eval/giu_rieng/README.md`.
- `docs/phuong-an-ho-chieu-bhxh.md` (Q16): ban đầu soạn phương án a–d; sau đó trưởng nhóm chốt b và đã triển khai, ghi ở mục Q16 phía trên.
- Lỗi khi soạn: vòng lặp chọn tên doanh nghiệp không dừng khi hết tên trong danh sách. Sửa: ghép tên từ hai danh sách âm tiết, giới hạn 10.000 lần thử rồi báo lỗi.

## 08/12/2026: Cập nhật báo cáo đề xuất theo Q14, Q15; thêm tờ giới thiệu PDF

| | |
|---|---|
| Nhánh | `fix/docx-hop-chu-trung` |
| File | `docs/bao-cao/BaoCao_DeXuat_ViGuard_DT36.docx`, `docs/bao-cao/ViGuard_ToGioiThieu.pdf` (mới), `docs/bao-cao/DeCuong_ChiTiet_ViGuard_DT36.docx` + `.pdf` (mới), `docs/khung-tap-giu-rieng.md` |

- **Đề cương chi tiết gửi GVHD** (`DeCuong_ChiTiet_ViGuard_DT36.docx`, 8 trang): theo khung đề cương KLCN của Khoa (bỏ bảng thang điểm), chuyển sang đề tài dự thi HUIT SSIIC 2026. Có 3 câu hỏi nghiên cứu, 3 khoảng trống, 3 đóng góp, phương pháp và Hình 1 kiến trúc, dữ liệu, thiết kế thực nghiệm, tính khả thi, định hướng, bảng 6 tuần (01/12/2026 – 08/01/2027), 13 tài liệu tham khảo. **Không** nêu kết quả đo. Thay bản `DeCuong_NghienCuu_ViGuard_DT36.docx` (bản cũ có số liệu lần đo 1, xóa khi đóng Word). Đã xuất PDF bằng Word để kiểm tra.

- **Báo cáo đề xuất** (bản 04/12 còn mô tả máy chủ tập trung, khôi phục ngay ở Vòng Loại, python-docx): sửa 95 chỗ cho khớp quyết định và việc đã làm.
  - Kiến trúc lai (Q15): tài liệu xử lý trên máy trạm, máy chủ quản trị không nhận nội dung. Hình 3.1 vẽ lại.
  - Vòng Loại che một chiều, không giữ giá trị gốc; khôi phục, Gateway, tiện ích trình duyệt chuyển sang giai đoạn dùng AI ở Chung kết (Q14). Sửa Bảng 4.1, 6.1, 6.3.
  - Thông số thật: ngưỡng 0,50/0,50/0,45, đoạn 250 từ gối 50; luật địa chỉ, tên doanh nghiệp.
  - Xử lý .docx bằng lxml (hộp chữ, chú thích, bình luận, thay đổi theo dõi, từ chối macro/nhúng).
  - Bảo mật: Argon2id, JWT, khóa sau 5 lần sai, chuỗi HMAC-SHA256 (công thức 3.5 thành HMAC_K).
  - Bảng 3.4 thêm Argon2id, HMAC/HKDF, RE2, Tauri. Bảng 3.5 ghi kết quả chạy thử mô hình, thêm underthesea [22].
  - Bộ dữ liệu 12 tài liệu/204 thực thể; bootstrap, McNemar.
  - PDF/Excel ghi là "đang cân nhắc", chờ chốt X/P.
  - Thể lệ [20] ngày 03/12/2026.
  - Bảng 6.2 phân công giữ nguyên.
  - Kiểm tra: `validate.py` qua; xuất PDF bằng Word, 34 trang, xem từng trang.
- **Tờ giới thiệu:** xuất PDF 2 trang A4 từ bản thiết kế (Edge headless). Sửa căn cứ pháp lý: Nghị định 13/2023 đã bị Nghị định 356/2025 thay thế. Sửa cùng lỗi này trong `docs/khung-tap-giu-rieng.md`.

## 08/12/2026: Sửa lỗi chữ trong hộp văn bản .docx bị đọc hai lần; phương án nhận .xlsx và PDF

| | |
|---|---|
| Nhánh | `fix/docx-hop-chu-trung` (tách từ `dev`) |
| File | `engine/viguard_engine/docx_mask.py`, `engine/tests/test_docx.py`, `docs/phuong-an-pdf-excel.md` (mới) |

- **Lỗi:** tài liệu có tiêu đề nằm trong hộp văn bản (ví dụ tên công ty, địa chỉ, SĐT ở đầu báo giá) hiện mỗi giá trị **hai lần** ở bước xem lại (×2).
- **Vì sao:** Word ghi mỗi hộp văn bản thành hai bản trong `mc:AlternateContent`: bản DrawingML (`mc:Choice`) và bản VML cho Word cũ (`mc:Fallback`), cùng nội dung. ViGuard gom chữ của cả hai.
- **Sửa:** tách `mc:Fallback` khỏi cây trước khi gom chữ, chỉ nhận diện trên bản chính. Khi che, bản dự phòng bị xóa sạch chữ và thuộc tính chữ (`alt`, `string`...), rồi nhận bản sao các hộp chữ **đã che** của bản chính, nên tệp xuất không còn giá trị gốc, kể cả khi bản dự phòng bị cài nội dung khác bản chính. Không ghép cặp được (số hộp chữ khác nhau) thì gom cả hai như cũ.
- **Test:** `test_text_box_with_fallback_is_read_once_and_both_copies_masked`, `test_fallback_with_different_hidden_text_is_replaced`. Toàn bộ: engine 143, eval 5, backend 90, web 6 qua.
- **Phương án:** `docs/phuong-an-pdf-excel.md` (X: cách che .xlsx, P: cách che PDF, T: thời điểm), chờ trưởng nhóm chốt.
- **Kế hoạch kiểm định:** `docs/kiem-dinh-thong-ke.md`: thông số (bootstrap cặp, McNemar, Holm, KTC Wilson, kappa, tập giữ riêng), 10 biểu đồ, việc cần làm tới 12/12. Đã tính KTC Wilson theo loại từ lần đo 1.
- **Khung tập giữ riêng:** `docs/khung-tap-giu-rieng.md`: 20 tài liệu dựng trên biểu mẫu chính thức (Bộ Công an, Bộ Tài chính, BHXH, TANDTC, Nghị định 30/2020...) điền dữ liệu giả; tình trạng hiệu lực từng mẫu (tra 08/12, chưa đối chiếu bản gốc); hạn ngạch khoảng 30 thực thể/loại; quy trình tải bản gốc, ghi SHA-256.

## 07/12/2026: Bộ dữ liệu đánh giá (VL03) và đo lần 1 (VL19)

| | |
|---|---|
| Nhánh | `feat/VL03-VL19-danh-gia` (tách từ `fix/to-chuc-dia-chi`) |
| File | `eval/` (mới: `HUONG-DAN-GAN-NHAN.md`, `nguon/`, `data/`, `chinh_sach.json`, `xay_du_lieu.py`, `metrics.py`, `chay_danh_gia.py`, `viet_bang.py`, `test_metrics.py`, `results/`), `docs/ket-qua-danh-gia.md` (mới), `scripts/kiem_thu.sh`, `.gitattributes`, `docs/ke-hoach-trien-khai.md`, `docs/tai-nguyen.md` |

- **Dữ liệu:** 12 tài liệu giả (hợp đồng, song ngữ, email, danh sách khách hàng, bảng lương, CV, biên bản, đơn, tin nhắn không dấu, thông báo có số "bẫy", hợp đồng lao động, báo cáo sự cố tiếng Anh), 204 thực thể, 11 loại. Nhãn gán theo hướng dẫn viết trước, đánh dấu trong tài liệu nguồn; số định danh sinh giả hợp lệ với hạt giống cố định. Test bảo đảm `eval/data` đúng bằng bản dựng lại từ nguồn; `.gitattributes` giữ LF để vị trí đáp án không lệch khi checkout trên Windows.
- **Đo lần 1** (Docker `--network none`, Ryzen 7 5800HS, chỉ CPU): ViGuard đầy đủ F2 0,889 (KTC 95% 0,83–0,93), che kín 90,2%, lộ hoàn toàn 6,9%, che thừa 3,7%; regex thuần F2 0,459; GLiNER thuần 0,387; `gliner_multi_pii-v1` 0,705. Văn bản NFD cho kết quả giống hệt bản gốc; văn bản không dấu che kín 75%. Tệp .docx: 12/189 giá trị còn nguyên văn, đúng bằng các chỗ bản văn bản bỏ sót. Khoảng 5–7 ms/từ; RAM 2,7 GB sau khi nạp mô hình. Chạy hai lần cho cùng số liệu.
- **Lỗi chính còn lại:** tên gọi ngắn khi nhắc lại ("chị Mai"); tên tỉnh cuối địa chỉ không có tiền tố; tên ngân hàng, tiêu đề bị nhận là tổ chức; số tiền gần tên ngân hàng bị nhận là số tài khoản. Cải tiến sau này phải đo trên tập giữ riêng.
- **Quyết định:** Q3, Q11 trưởng nhóm xác nhận; Q1 giữ nguyên. Sửa bảng Q3: phạm vi từ khóa là 40 ký tự như trong mã nguồn.

## 07/12/2026: Đóng Q2: mã tỉnh CCCD đã đối chiếu

| | |
|---|---|
| Nhánh | `fix/to-chuc-dia-chi` |
| File | `engine/viguard_engine/validators.py`, `engine/tests/test_regex_vl07.py`, `docs/doi-chieu-ma-tinh-cccd.md`, `docs/ke-hoach-trien-khai.md` |

- Trưởng nhóm đối chiếu đủ 63 mã tỉnh với phụ lục: khớp hết, không thiếu mã nào. Bỏ dòng TODO trong `validators.py`.
- Test mới `test_province_codes_match_reviewed_table`: danh sách trong mã nguồn phải trùng bảng đã đối chiếu, để không ai sửa một bên mà quên bên kia.

## 07/12/2026: Chốt VL02, hướng dẫn đối chiếu mã tỉnh CCCD (Q2)

| | |
|---|---|
| Nhánh | `fix/to-chuc-dia-chi` |
| File | `docs/ke-hoach-trien-khai.md`, `docs/doi-chieu-ma-tinh-cccd.md` (mới) |

- **VL02:** trưởng nhóm là người duyệt (đổi từ "cả 3 người duyệt" theo phân công 07/12); đánh dấu xong.
- **Hai bảng khôi phục** (`anonymization_sessions`, `encrypted_mappings`): giữ nguyên trong lược đồ. Vòng Loại không ghi dữ liệu vào (H2); khi phát triển khôi phục (CK08) sẽ dùng lại.
- **Q2:** thêm bảng 63 mã tỉnh kèm tên tỉnh và các bước đối chiếu với phụ lục Thông tư 07/2016/TT-BCA (hoặc văn bản thay thế còn hiệu lực). Chưa sửa mã: chờ trưởng nhóm báo kết quả.

## 07/12/2026: Sửa bắt nhầm tổ chức, bắt sót địa chỉ và tên công ty

| | |
|---|---|
| Nhánh | `fix/to-chuc-dia-chi` (tách từ `feat/VL06-web`) |
| File | `engine/viguard_engine/address.py`, `engine/viguard_engine/org.py` (mới), `engine/viguard_engine/ner.py`, `engine/viguard_engine/detect.py`, `engine/tests/test_address.py` (mới) |

- **Lỗi** (trưởng nhóm chạy thử một hợp đồng song ngữ trên giao diện):
  - "Tổ chức" bắt nhầm 33 chỗ, trong đó "Party B" 16 lần, "party A" 9 lần, cùng "Ministry of Finance", "Liên Bộ tài chính…", "Toà án nhân dân".
  - Địa chỉ bắt vụn ("Quốc Lộ 51" và "Ấp 10, xã…" tách rời, sót "Khu 5", "Việt Nam"), gần như sót hết địa chỉ tiếng Anh.
- **Nguyên nhân:**
  - Danh sách cụm chung chỉ có tiếng Việt.
  - Không lọc cơ quan nhà nước.
  - Địa chỉ chỉ dựa vào mô hình.
  - Khi chạy thử lại còn thấy thêm: trong văn bản dài, mô hình hạ điểm tên công ty IN HOA từ 0,85 (chạy riêng dòng đó) xuống 0,34–0,37, dưới ngưỡng 0,50, nên tên bên ký hợp đồng bị lọt.
- **Sửa:**
  - `ner.py`: bỏ vai trò hợp đồng (Party A, the Buyer, bên cung cấp dịch vụ…) với mọi loại. Bỏ cơ quan nhà nước (Bộ, Ministry of, Tòa án, UBND, Ngân hàng Nhà nước, Sở…) khỏi loại tổ chức, vì đây là thông tin công khai.
  - `ner.py`: nối các mảnh địa chỉ qua đơn vị nhỏ (Khu, Ấp, Thôn, Tổ, Lô, Số…). Mở rộng tới ", Việt Nam".
  - `address.py`: bắt địa chỉ theo nhãn ("Địa chỉ:", "Trụ sở chính:", "Nơi cư trú", "Address:", "Head office:"), lấy trọn tới hết trường. Dừng ở: xuống dòng, ";", dấu chấm hết câu (trừ "TP.", "P.", "Q."), hoặc nhãn trường khác ("Tel:", ", MST:"). Không bắt: địa chỉ email, IP address, "địa chỉ Facebook", nhãn đứng riêng trong ô bảng.
  - `org.py`: bắt tên doanh nghiệp theo loại hình pháp lý ("Công ty TNHH/CP…" + tên; "… CO., LTD", "COMPANY LIMITED", "JSC"). Không bắt "Công ty sẽ…", "Công ty cổ phần là…".
  - Hai quy tắc mới chạy cả khi không có mô hình, nguồn hiện là "mẫu".
- **Kiểm chứng:**
  - 50 test mới trong `test_address.py`. Engine 140 qua (1 bỏ qua), backend 90 qua, web 6 qua.
  - Chạy GLiNER thật trong Docker trên hợp đồng song ngữ giả cùng bố cục: không còn bắt nhầm; đủ 4/4 tên công ty và 4/4 địa chỉ (trước đó lọt 3 tên công ty, địa chỉ bắt vụn).
- **Còn mở:**
  - Ngưỡng của từng nhãn và điểm số theo loại sẽ đo ở VL19 trên bộ VL03.
  - Số điện thoại bàn (028…, 024…) chưa có quy tắc, chỉ số di động được bắt.

## 07/12/2026: Giao diện web (VL06, VL11, VL16, VL17) và service web trong Docker (VL18)

| | |
|---|---|
| Nhánh | `feat/VL06-web` (tách từ `dev`) |
| File | `web/` (mới: `package.json`, `package-lock.json`, `vite.config.ts`, `src/`, `e2e/demo.mjs`), `deploy/web.Dockerfile`, `deploy/nginx.conf` (mới), `deploy/docker-compose.yml`, `deploy/README.md`, `.dockerignore`, `scripts/kiem_thu.sh`, `.github/workflows/kiem-thu.yml`, `docs/ke-hoach-trien-khai.md` |

- **Giao diện** (Vite 8, React 19, TypeScript, Tailwind 4, phiên bản ghim cố định):
  - Đăng nhập.
  - Che tài liệu theo ba bước: nhập hoặc tải .docx → xem lại (tô sáng theo loại, bấm để bỏ chọn, bôi đen để tự che chỗ bị sót, danh sách gộp theo giá trị) → bản đã che (so sánh hai cột, sao chép, tải .txt, tải .docx).
  - Chính sách phòng cho PolicyAdmin (bản nháp, thêm/sửa/xóa/bật tắt nhãn, cảnh báo tự kiểm, quét thử, áp dụng, bỏ nháp).
- **Bảo mật phía trình duyệt:**
  - Vé chỉ giữ trong bộ nhớ trang, hết hạn tự đăng xuất; đăng xuất thì nội dung trong trang bị xóa.
  - Không HTML nội tuyến, không style nội tuyến (chạy được dưới CSP chặt).
  - Tên tệp tải về không lặp tên gốc.
  - Vùng tự đánh dấu chạm một phần thực thể có sẵn thì nuốt trọn thực thể đó.
- **Docker:**
  - Service `web` (nginx không root, chỉ đọc) ở `127.0.0.1:8080`, chuyển `/api` tới api.
  - CSP `default-src 'self'`, chặn nhúng khung, `no-referrer`.
  - Thân yêu cầu và phản hồi giữ trong RAM (`client_body_buffer_size 21m`, `proxy_max_temp_file_size 0`): nginx mặc định ghi phần trên 16 KB ra tệp tạm, tức bản gốc chưa che sẽ nằm trên đĩa.
- `kiem_thu.sh` chạy thêm `tsc` và vitest của web nếu đã `npm ci`; GitHub Actions cài Node 22 và chạy cùng.

**Lỗi tìm thấy khi chạy kịch bản trên trình duyệt thật:** trang Chính sách hiện nút "tạo bản nháp" trong lúc chưa tải xong, nên người dùng có thể bấm khi đã có bản nháp. Đã thêm trạng thái "Đang tải".

**Kiểm chứng:**
- vitest 6 test (`src/entities.test.ts`); `tsc --noEmit` sạch.
- `web/e2e/demo.mjs` chạy trên Edge thật với cả cụm Docker (GLiNER thật), không có phản hồi lỗi hay lỗi JavaScript; chạy lặp hai lần liên tiếp đều qua. Kịch bản gồm:
  - quản trị viên tạo nháp, thêm nhãn "Tên dự án mật", quét thử bắt được "phuong hoang" không dấu, áp dụng;
  - nhân viên dán hợp đồng mẫu: AI bắt họ tên, tổ chức, địa chỉ; nhãn phòng bắt "Phượng Hoàng"; tự che số hợp đồng;
  - nhân viên tải tệp .docx do Word tạo: tệp tải về không còn giá trị gốc nào.
- Ảnh từng bước lưu ngoài repo ở `ViGuard-tai-nguyen/anh-demo/`.
- Cả cụm chưa thử tắt Wi-Fi (để VL21).

---

## 07/12/2026: VL14 che tệp .docx, phần backend của VL12 (`/api/files/scan`, `/api/files`)

| | |
|---|---|
| Nhánh | `feat/VL14-docx` (tách từ `feat/VL18-docker`) |
| File | `engine/viguard_engine/docx_mask.py` (mới), `engine/viguard_engine/anonymize.py`, `engine/viguard_engine/__init__.py`, `engine/pyproject.toml`, `engine/tests/test_docx.py` (mới), `backend/app/main.py`, `backend/requirements.txt`, `backend/tests/test_files.py` (mới), `constraints.txt`, `docs/openapi.yaml`, `docs/ke-hoach-trien-khai.md`, `docs/cong-nghe-theo-giai-doan.md` |

Trưởng nhóm nhận toàn bộ việc giai đoạn đầu (07/12); VL14 chuyển từ TV1 sang trưởng nhóm (Claude làm).

- **Đọc thẳng XML bằng `lxml` thay vì python-docx:** python-docx chỉ thấy thân bài và bảng. Chữ trong hộp chữ, chú thích, bình luận, phần đã xóa của thay đổi được theo dõi, liên kết, chữ thay thế của hình, siêu dữ liệu nằm ngoài tầm nó, xuất ra sẽ lộ.
- **Che:** đoạn văn ở thân bài, bảng, hộp chữ, đầu/chân trang, chú thích, bình luận; mã trường (`HYPERLINK "mailto:..."`), địa chỉ liên kết ngoài, chữ thay thế (`descr`, `alt` của VML), watermark, biến tài liệu, tiêu đề tệp, customXml. Cùng một giá trị nhận cùng một mã trên toàn tệp (tách `plan_replacements` khỏi `anonymize` để dùng chung). Thực thể vắt qua nhiều run: mã đặt vào run đầu (giữ định dạng), phần còn lại xóa khỏi các run sau. Dấu thanh bị tách sang run khác: gộp chữ đoạn đó rồi chuẩn hóa NFC.
- **Xóa hẳn:** phần đã xóa của thay đổi được theo dõi (chấp nhận mọi thay đổi), tên tác giả, người sửa cuối, công ty, người quản lý, thuộc tính tùy biến, ảnh thu nhỏ trang đầu, đường dẫn mẫu và liên kết ngoài khác (có thể chứa tên người dùng máy).
- **Từ chối thay vì xuất bản che thiếu:** macro (.docm), đối tượng nhúng, biểu đồ, SmartArt, ActiveX, khối dựng sẵn, phần lạ; XML có DOCTYPE/ENTITY (chặn XXE, bom thực thể); tên tệp trong gói có `..` hoặc đường dẫn tuyệt đối; bom zip (tối đa 1000 phần, 50 MB mỗi phần, 200 MB tổng, đếm theo số byte thực đọc chứ không tin kích thước khai báo). Tài liệu có hình thì cảnh báo (không đọc chữ trong hình).
- **API:** `POST /api/files/scan` trả chữ, thực thể, cảnh báo; `POST /api/files` trả tệp đã che (tùy chọn `entities` là danh sách người dùng đã duyệt, để bỏ chọn chỗ bắt dư). Tệp tối đa `VIGUARD_MAX_UPLOAD_MB` (20 MB), kiểm tra `Content-Length` trước khi đọc thân; tệp giữ trong RAM (đổi `MultiPartParser.spool_max_size`, mặc định Starlette ghi phần trên 1 MB ra tệp tạm trên đĩa); tên tệp trả về cố định, không lặp tên gốc; `Cache-Control: no-store`; nhật ký `file_scan`, `file_anonymize` chỉ có số lượng.

**Lỗi tìm thấy khi kiểm chứng bằng Word thật:** tệp do Word tạo có hộp chữ ghi chữ thay thế ở hai nơi, `wp:docPr/@descr` và `v:shape/@alt` (bản VML dự phòng). Bản đầu chỉ che `descr`, tên người còn trong `alt`. Đã thêm `alt` và đưa vào test.

**Kiểm chứng:**
- `engine/tests/test_docx.py` (22 test): run bị tách, mã thống nhất giữa thân bài, đầu trang, chú thích, mọi chỗ ẩn, thay đổi được theo dõi, ảnh thu nhỏ, NFD, dấu thanh tách run, thực thể vắt qua hai đoạn, từ chối các loại tệp, XXE, bom zip; mỗi test dò mọi phần của gói xem còn giá trị gốc (cả dạng NFD và mã hóa URL) không.
- `backend/tests/test_files.py` (11 test).
- Kết quả: engine 90 qua, 1 bỏ qua; backend 90 qua.
- Thủ công:
  - Word tạo tài liệu có bình luận, thay đổi được theo dõi, chú thích, hộp chữ, liên kết, đầu trang; ViGuard che xong không còn giá trị gốc nào trong gói, Word mở lại bình thường.
  - Báo cáo đề xuất .docx của nhóm (31 trang) che xong Word mở được.
  - Trong Docker với GLiNER thật: GLiNER tự bắt tên người, che 13 thực thể trong 0,36 giây, nhật ký chỉ có số lượng.

---

## 07/12/2026: VL13 theo D1 a, D2 g, D3 c; sửa lỗi regex email chạy theo bình phương độ dài

| | |
|---|---|
| Nhánh | `feat/VL13-chinh-sach` |
| File | `engine/viguard_engine/custom.py` (mới), `engine/viguard_engine/detect.py`, `engine/viguard_engine/__init__.py`, `engine/pyproject.toml`, `engine/tests/test_custom.py` (mới), `backend/app/policy.py`, `backend/app/main.py`, `backend/app/models.py`, `backend/alembic/versions/0002_ban_nhap_chinh_sach_va_khop_khong_dau.py` (mới), `backend/requirements.txt`, `constraints.txt`, `backend/tests/conftest.py`, `backend/tests/test_policy.py`, `docs/openapi.yaml`, `docs/phuong-an-vl13.md`, `docs/ke-hoach-trien-khai.md`, `docs/cong-nghe-theo-giai-doan.md` |

**Trưởng nhóm chốt D1 a, D2 g, D3 c (07/12).**

- **D1 a, regex bằng RE2:** thêm `google-re2==1.1.20251105` (BSD-3, extra `rules` của engine). `compile_regex` biên dịch với `log_errors=False` (mặc định RE2 in nguyên mẫu sai ra log, mẫu có thể chứa bí mật) và `max_mem` 8 MB; từ chối mẫu sai, lookaround, tham chiếu ngược, mẫu khớp chuỗi rỗng, mẫu quá 500 ký tự; thông báo lỗi không nhắc lại mẫu. Thiếu thư viện thì báo lỗi, không lặng lẽ bỏ nhãn.
- **D2 g, từ khóa:** mỗi ví dụ là từ khóa luôn bắt (nguồn `dictionary`), không cần mô hình. So khớp nguyên từ, không phân biệt hoa thường, dấu cách, gạch nối, chấm coi như nhau; `match_unaccented` (mặc định bật, cột mới) khớp cả dạng bỏ dấu, "đ" xử lý riêng. Tra bằng bảng băm theo cụm tối đa 12 từ, thay Aho-Corasick, không thêm thư viện. Tối đa 2000 ví dụ, mỗi ví dụ 200 ký tự, tự bỏ trùng. Khi lưu trả `warnings` (tự kiểm nhãn).
- **D3 c, bản nháp:** endpoint mới `GET/POST/DELETE /api/policies/{dept_id}/draft`, `POST /draft/rules`, `PATCH/DELETE /draft/rules/{rule_id}`, `POST /draft/apply`; bỏ `POST /rules` và `PATCH /rules/{rule_id}` cũ (chưa có giao diện nào gọi). Nhân viên chỉ thấy thay đổi sau khi áp dụng; bản cũ giữ lại. Migration `0002`: cột `policies.is_draft`, chỉ mục duy nhất một bản nháp mỗi phòng, ràng buộc bản nháp không thể đang bật, cột `policy_rules.match_unaccented`. Nhật ký kiểm toán thêm `policy_draft_create`, `policy_rule_delete`, `policy_draft_apply`, `policy_draft_discard` (chỉ id và số nhãn).
- `action_mode` khác `reversible` vẫn trả 422 (H3 = a).

**Lỗi có sẵn phát hiện khi làm D1:** regex `EMAIL` trong `detect.py` (`[\w.+-]+@...`) thử lại từ mọi vị trí bắt đầu trong một chuỗi dài không có "@", nên thời gian tăng theo bình phương độ dài: 50.000 chữ "a" mất khoảng 9,5 giây. Một văn bản dài vài trăm KB gửi vào `/api/scan` có thể làm treo backend (chỉ 1 worker, Q8).
**Sửa:** thêm `(?<![\w.+-])` để chỉ bắt đầu khớp ở đầu một cụm; 100.000 ký tự còn khoảng 0,03 giây. Email bình thường vẫn bắt đúng.

**Kiểm chứng:** `engine/tests/test_custom.py` (regex, ReDoS, mẫu xấu, không dấu, nguyên từ, 2000 từ khóa, regex có sẵn với chuỗi dài, email); `backend/tests/test_policy.py` viết lại cho luồng bản nháp (quét thử, áp dụng, bỏ nháp, xóa nhãn, regex, không dấu, cảnh báo, phân quyền 403 cho mọi endpoint, giới hạn 50 nhãn) và test PostgreSQL thật cho `DbPolicyStore` cùng ràng buộc của migration `0002`. Kết quả: engine 68 qua, 1 bỏ qua; backend 79 qua, 82 qua với PostgreSQL 16 thật.

---

## 07/12/2026: VL18 phần db + api: chạy toàn hệ thống bằng Docker, không cần mạng

| | |
|---|---|
| Nhánh | `feat/VL18-docker` (tách từ `feat/VL13-chinh-sach`, vì cần H2) |
| File | `deploy/docker-compose.yml`, `deploy/api.Dockerfile`, `deploy/api-entrypoint.sh` (mới), `deploy/tao_bi_mat.py` (mới), `deploy/README.md` (mới), `.dockerignore` (mới), `.gitattributes` (mới), `README.md`, `docs/ke-hoach-trien-khai.md`, `docs/cong-nghe-theo-giai-doan.md` |

**Làm gì:**
- Image api cài torch **bản CPU** (bản mặc định trên PyPI kéo theo thư viện CUDA vài GB) và engine có GLiNER, theo `constraints.txt`. Image 2 GB.
- Mô hình **gắn chỉ đọc** từ `ViGuard-tai-nguyen/mo-hinh` thay vì đóng gói vào image như kế hoạch ghi: image nhỏ hơn, tệp mô hình không bị phát tán cùng image. Đổi đường dẫn bằng `VIGUARD_MODEL_DIR`.
- Khởi động tự chạy `alembic upgrade head` rồi uvicorn 1 worker. Healthcheck cho cả db và api; api chờ db sẵn sàng.
- `tao_bi_mat.py` sinh `deploy/.env` (mật khẩu CSDL, `JWT_SECRET`) và `deploy/secrets/viguard_kek`, quyền 600, không ghi đè tệp đã có, không in bí mật.

**Bảo mật:**
- Phát hiện: repo **không có `.dockerignore`**, nên khi build, Docker nhận cả thư mục repo, gồm `.venv` và tệp `.env`, khóa nếu có. Thêm `.dockerignore` dạng danh sách cho phép (chỉ `constraints.txt`, `engine/`, `backend/`, script khởi động).
- CSDL **không mở cổng nào ra máy chủ** (trước đây mở `127.0.0.1:5432`); dữ liệu ở volume có tên thay vì thư mục gắn.
- Container api: người dùng không phải root, `no-new-privileges`, bỏ mọi capability, hệ thống tệp chỉ đọc (chỉ `/tmp` ghi được); `HF_HUB_OFFLINE=1`, tắt telemetry; `VIGUARD_ENABLE_RESTORE=false`.
- `.gitattributes` giữ LF cho `*.sh`: clone trên Windows (`core.autocrlf=true`) sẽ đổi sang CRLF và làm script khởi động hỏng trong container Linux.

**Kiểm chứng (chạy thật trên Docker Desktop 29.9.3):**
- `docker compose up`: api "healthy" sau khoảng 30 giây; `/health` trả `model: gliner_multi-v2.1`, `db: ok`.
- Đủ luồng qua API: tạo tài khoản bằng `app.cli`, đăng nhập, quét (GLiNER bắt HO_TEN, TO_CHUC; regex bắt CCCD, SĐT), thêm nhãn "Mã dự án mật" rồi quét lại thì bắt được (tiêu chí VL13), che trả `session_id` null, `/api/restore` trả 404 và không có trong OpenAPI, không có vé thì 401.
- Nhật ký trong PostgreSQL chỉ có số lượng; tìm CCCD, SĐT, tên, mã dự án trong nhật ký: 0 dòng.
- **Không mạng:** container `--network none --read-only` nạp mô hình và che đúng: "ông [HO_TEN_1] (CCCD [CCCD_1], SĐT [SDT_1]) và [TO_CHUC_1]".
- Xóa CSDL kiểm thử sau khi thử (`docker compose down -v`).

**Ghi nhận, chưa xử lý:** transformers 5.22.2 cảnh báo tokenizer `mdeberta-v3-base` "incorrect regex pattern" (gợi ý `fix_mistral_regex=True`). Kết quả che vẫn đúng; cần TV1 kiểm tra cảnh báo này có ảnh hưởng Recall không khi đo VL19.

**Còn lại của VL18:** service web khi có VL06 (phục vụ bản build tĩnh, chuyển `/api` tới api cùng nguồn).

---

## 07/12/2026: Q15 = c (lai), g1: tài liệu xử lý trên máy trạm, máy chủ quản trị chỉ giữ chính sách và nhật ký

| | |
|---|---|
| Nhánh | `feat/VL13-chinh-sach` |
| File | `docs/phuong-an-nen-tang.md` (mới), `docs/ke-hoach-trien-khai.md` |

- Trưởng nhóm nghiêng về ứng dụng chạy trên máy vì mục tiêu bảo vệ thông tin doanh nghiệp. Tài liệu tách hai câu hỏi: nội dung được xử lý ở đâu (quyết định bảo mật) và giao diện hiển thị bằng gì.
- Bốn phương án: a web tập trung nội bộ (hiện tại), b ứng dụng độc lập, c lai (máy trạm xử lý tài liệu, máy chủ quản trị chỉ giữ chính sách và nhật ký số lượng), d nhận diện trong trình duyệt (không khả thi với GLiNER). Năm cách làm giao diện g1–g5.
- Đề xuất c theo hai bước: Vòng Loại chạy cùng một máy như demo hiện tại; Beta tách máy chủ quản trị, đóng gói tệp cài đặt có ký số.
- **Trưởng nhóm chốt Q15 c, g1 (07/12).** Chưa đổi code.

---

## 07/12/2026: H2 = a, tắt khôi phục mặc định: che xong không giữ giá trị gốc

| | |
|---|---|
| Nhánh | `feat/VL13-chinh-sach` |
| File | `backend/app/main.py`, `backend/tests/conftest.py`, `backend/tests/test_api.py`, `test_auth.py`, `test_policy.py`, `test_gd1.py`, `.env.example`, `docs/openapi.yaml`, `docs/phuong-an-huong-a.md`, `docs/cong-nghe-theo-giai-doan.md` |

**Lỗi gì:** `/api/anonymize` mặc định chế độ `reversible`, mỗi lần che giữ giá trị gốc (họ tên, CCCD, SĐT...) trong RAM 24 giờ để phục vụ `/api/restore`.

**Vì sao sai:** theo Q14 (hướng A) Vòng Loại không khôi phục, nên việc giữ này không phục vụ ai nhưng vẫn là chỗ có thể lộ dữ liệu (lỗi trong backend, bản dump bộ nhớ, máy chủ bị chiếm).

**Sửa:**
- Biến `VIGUARD_ENABLE_RESTORE`, đọc một lần khi khởi động, **mặc định tắt**. Nhận true/false, 1/0, yes/no, on/off; giá trị khác (ví dụ gõ sai "ture") thì backend dừng khởi động, không lặng lẽ thành bật hay tắt.
- Khi tắt: `/api/restore` không được đăng ký (gọi vào nhận 404, không có trong `/openapi.json`); `/api/anonymize` không lưu phiên, `session_id` và `expires_at` luôn null. Bản che vẫn dùng mã theo loại có đánh số `[HO_TEN_1]` (H1 = a); bảng ánh xạ chỉ tồn tại trong lúc xử lý một yêu cầu.
- Khi bật (để dành CK08): hoạt động như cũ, backend ghi cảnh báo vào log lúc khởi động.
- `/api/restore` chuyển vào `restore_router`, chỉ gắn vào app khi bật.
- Thông báo 422 khi gửi `action_mode = redact` cho nhãn đổi thành "mọi nhãn che như nhau (H3)" thay vì "chờ chốt D4".
- `.env.example` thêm `VIGUARD_ENABLE_RESTORE=false`; ghi chú `MAPPING_TTL_HOURS` chưa được code đọc (TTL đặt cứng 24 giờ, để CK05).

**Test:**
- Mới: mặc định không có phiên nào được lưu, `/api/restore` trả 404 và không có trong OpenAPI, bản che có `[EMAIL_1]`; đọc biến đúng với 7 giá trị; gõ sai thì dừng khởi động.
- Fixture `restore_on` trong `conftest.py` bật khôi phục cho các test cũ của luồng khôi phục (giữ cho CK08) rồi trả app về trạng thái tắt. `conftest.py` xóa biến `VIGUARD_ENABLE_RESTORE` trước khi nạp app, để test luôn chạy với cấu hình mặc định.
- Test vé hết hạn chuyển từ `/api/restore` sang `/api/scan`; tiêu chí nghiệm thu VL13 kiểm tra thêm `session_id` là null.
- Kiểm tra tay: khởi động với biến trống thì không có route, với `true` thì có, với `ture` thì báo lỗi.
- Kết quả: engine 47 qua; backend 62 qua, 3 bỏ qua khi không có PostgreSQL; **65 qua với PostgreSQL 16 thật** (`docker run postgres:16`, `TEST_DATABASE_URL`).

---

## 07/12/2026: Chốt H1 a, H2 a, H3 a; thêm bảng công nghệ theo giai đoạn

| | |
|---|---|
| Nhánh | `feat/VL13-chinh-sach` |
| File | `docs/cong-nghe-theo-giai-doan.md` (mới), `docs/phuong-an-huong-a.md`, `docs/ke-hoach-trien-khai.md`, `docs/phuong-an-quyet-dinh.md`, `docs/openapi.yaml` |

- Trưởng nhóm chốt theo đề xuất: H1 a (mã theo loại có đánh số), H2 a (tắt khôi phục mặc định bằng `VIGUARD_ENABLE_RESTORE`), H3 a (mọi nhãn che như nhau, thay D4).
- Thứ tự làm: hoàn thành phần che và xuất tài liệu trước, rồi mới tới giai đoạn LLM (tiện ích Chrome, Gateway, khôi phục, mã hóa bảng ánh xạ).
- Bảng công nghệ đã chốt, chia: đang dùng, giai đoạn che–xuất chưa làm, giai đoạn LLM, đo đối chứng, chờ chốt, không dùng.
- Ghi nhận khi rà: `cryptography` đã ghim nhưng chưa code nào dùng (chuỗi HMAC nhật ký dùng `hmac` chuẩn); `python-stdnum` chỉ dùng để đối chiếu thuật toán MST.
- Code chưa đổi; H2 là việc kế tiếp.

---

## 07/12/2026: Chốt hướng sản phẩm A (Q14): che một chiều, không khôi phục ở Vòng Loại

| | |
|---|---|
| Nhánh | `feat/VL13-chinh-sach` |
| File | `docs/phuong-an-huong-a.md` (mới), `README.md`, `docs/ke-hoach-trien-khai.md`, `docs/phuong-an-quyet-dinh.md`, `docs/openapi.yaml`, `docs/phuong-an-vl13.md`, `web/README.md`, `extension/README.md`, `eval/README.md` |

- Trưởng nhóm chốt: ViGuard che tài liệu và xuất bản che, người dùng tự mang đi; không khôi phục vì bản gốc đã có sẵn trên máy. Tiện ích Chrome và khôi phục câu trả lời (CK08, CK11) là hướng phát triển ở Chung kết.
- Hệ quả: Vòng Loại không có bảng ánh xạ (Q8, M1, M2, CK05 chỉ cần khi làm CK08); VL12 thành quét → che → xuất; VL17 thành màn hình so sánh bản gốc và bản che; CK20 bỏ điều kiện "hai chiều"; D4 của VL13 không còn cần chốt, thay bằng H3.
- Phát hiện khi rà code: `/api/anonymize` mặc định `reversible`, mỗi lần che giữ giá trị gốc trong RAM 24 giờ. Đưa vào điểm H2 (đề xuất tắt khôi phục mặc định bằng cấu hình).
- Ba điểm con chờ chốt: H1 dạng bản che, H2 code khôi phục, H3 thay D4. **Code chưa đổi.**
- Sửa luôn cột trạng thái VL05, VL07, VL09, VL10 thành "Xong 06/12 (PR #3)".

---

## 07/12/2026: Thêm phương án g cho D2 (ví dụ của nhãn), đổi đề xuất D2 từ e sang g

| | |
|---|---|
| Nhánh | `feat/VL13-chinh-sach` |
| File | `docs/phuong-an-vl13.md` |

- Trưởng nhóm chỉ ra: với e, từ khóa khớp chính xác và giữ dấu, công ty có hàng trăm tên dự án phải nhập thêm bản không dấu cho từng tên.
- Phương án g: e, cộng tự sinh biến thể không dấu khi lưu (bật theo từng nhãn, cảnh báo tên ngắn dễ bắt nhầm), nhập hàng loạt, giới hạn số ví dụ mỗi nhãn. Ước lượng 1,25 ngày.
- Tổng công theo đề xuất từ 1,75 lên khoảng 2,25 ngày. Chưa có code, chỉ sửa tài liệu.

---

## 06/12/2026: Mở rộng phương án D1–D4 của VL13, thêm biểu mẫu chốt

| | |
|---|---|
| Nhánh | `feat/VL13-chinh-sach` |
| File | `docs/phuong-an-vl13.md` |
| Ngoài repo | Trang biểu mẫu `ViGuard-bieu-mau/index.html`, đăng riêng tư tại https://claude.ai/artifact/LgKE76nV8qLWCHiik1gWKG |

- Theo yêu cầu của trưởng nhóm, mỗi điểm có thêm phương án để lựa chọn đa dạng hơn (D1: 6, D2: 6, D3: 4, D4: 5), kèm ước lượng ngày công.
- Đổi đề xuất D2 từ a sang **e** (từ khóa luôn bắt, kèm tự kiểm nhãn khi lưu). D1, D3, D4 giữ đề xuất a. Tổng công theo đề xuất khoảng 1,75 ngày.
- Thêm ghi chú: nếu sửa chính sách tại chỗ (D3 = a) thì quét thử bằng `policy_id` chỉ quét được chính sách đang bật; quét thử thật cần bản nháp (D3 = c, đề xuất cho CK13).

---

## 06/12/2026: VL13 phần lõi, chính sách theo phòng ban; phương án D1–D4

| | |
|---|---|
| Nhánh | `feat/VL13-chinh-sach` (tách từ `dev` sau khi đồng bộ `dev` với `main`) |
| File | `backend/app/policy.py` (mới), `backend/app/main.py`, `backend/tests/conftest.py`, `backend/tests/test_policy.py` (mới), `docs/openapi.yaml`, `docs/phuong-an-vl13.md` (mới), `docs/ke-hoach-trien-khai.md`, `docs/phuong-an-can-chot-dot-2.md` |
| Kiểm chứng | `sh scripts/kiem_thu.sh`: backend 53 qua (3 bỏ qua vì cần PostgreSQL); với PostgreSQL 16 trong Docker: backend 56 qua |

- **Đồng bộ nhánh:** PR #3 được merge thẳng vào `main`; `dev` đã được fast-forward theo `main` (không mất commit nào), rồi mới tách nhánh VL13.
- **Chính sách khi quét (Q6 = c):** backend lấy chính sách đang bật theo `dept_id` trong vé, đọc từ CSDL mỗi lần quét nên sửa nhãn xong là áp dụng ngay. PolicyAdmin được gửi `policy_id` để quét thử, chỉ với chính sách phòng mình; nhân viên gửi `policy_id`, hay PolicyAdmin gửi chính sách phòng khác, đều nhận cùng lỗi 403 (không lộ chính sách có tồn tại). Lần quét thử ghi `decision = thu_chinh_sach` trong nhật ký.
- **API nhãn:** `GET`, `POST /api/policies/{dept_id}/rules`, `PATCH /api/policies/{dept_id}/rules/{rule_id}`, chỉ PolicyAdmin của đúng phòng ban. Mã nhãn sinh từ tên tiếng Việt, giữ chữ số (Q7 = b); trùng mã trả 409; không cho trùng loại có sẵn (`HO_TEN`, `CCCD`...) để không làm yếu nhận diện mặc định; tối đa 50 nhãn mỗi phòng. Mã nhãn không sửa được vì phiên ẩn danh cũ đang dùng. Nhật ký chỉ ghi `rule_id`, không ghi tên nhãn hay ví dụ (có thể là bí mật của phòng).
- **Tiêu chí nghiệm thu** kiểm bằng test với mô hình giả: thêm nhãn "Mã dự án mật" rồi quét lại thì `PRJ-ALPHA-26` bị bắt, ẩn danh thành `[MA_DU_AN_MAT_1]` và khôi phục đúng. Nhãn loại mô hình chỉ có tác dụng khi backend chạy với GLiNER.
- **Từ chối thay vì bỏ qua:** nhãn dạng regex và chế độ che xóa theo nhãn trả 422 cho tới khi chốt D1, D4. Nhận rồi lặng lẽ bỏ qua sẽ làm quản trị viên tưởng đã được bảo vệ.
- **Cần chốt:** `docs/phuong-an-vl13.md`: D1 chạy regex bằng gì (chống ReDoS), D2 dùng trường ví dụ làm gì, D3 sửa tại chỗ hay tạo phiên bản, D4 che xóa theo nhãn làm ngay hay để sau.
- **Lưu ý đã ghi vào hợp đồng API:** mã nhãn nằm trong mã giữ chỗ gửi ra công cụ AI, nên đặt tên chung ("Mã dự án mật"), không đặt tên riêng của dự án.

---

## 06/12/2026: Bỏ chuỗi bí mật viết cứng trong test và CI (GitGuardian báo 3 chỗ)

| | |
|---|---|
| Nhánh | `feat/VL07-VL09-gd1` |
| File | `.github/workflows/kiem-thu.yml`, `backend/tests/conftest.py`, `backend/tests/test_auth.py`, `deploy/docker-compose.yml`, `.env.example` |
| Kiểm chứng | `sh scripts/kiem_thu.sh` qua; `git grep` không còn chuỗi bị báo |

- **Lỗi:** GitGuardian báo 3 "generic secret" trên PR: mật khẩu CSDL tạm của CI (`kiem-thu.yml`), mật khẩu và khóa JWT dùng trong test (`test_auth.py`, `conftest.py`). Chúng chỉ là giá trị giả cho test, không mở được hệ thống thật nào, nhưng vẫn là chuỗi bí mật viết cứng, sai với nguyên tắc của dự án.
- **Sửa:** test sinh mật khẩu và khóa JWT bằng `secrets` lúc chạy; CSDL tạm của CI chạy `POSTGRES_HOST_AUTH_METHOD: trust` (chỉ sống trong job), không cần mật khẩu.
- **Sửa thêm cùng loại:** `docker-compose.yml` không còn mật khẩu CSDL mặc định `doi-mat-khau`, thiếu `POSTGRES_PASSWORD` thì từ chối chạy (giống biện pháp 9 của Q5: không có mật khẩu mặc định). `.env.example` chỉ còn chỗ trống dạng `<...>` kèm lệnh sinh giá trị.
- **Lịch sử commit:** các chuỗi cũ vẫn nằm trong commit trước đó trên nhánh. Vì đều là giá trị giả của test, không cần đổi khóa thật; trên GitGuardian đánh dấu 3 sự cố là "Test credential" rồi chạy lại kiểm tra.

---

## 06/12/2026: VL15 đăng nhập JWT và nhật ký kiểm toán

| | |
|---|---|
| Nhánh | `feat/VL07-VL09-gd1` |
| File | `backend/app/auth.py`, `backend/app/audit.py`, `backend/app/cli.py` (mới); `backend/app/main.py`; `backend/tests/conftest.py`, `backend/tests/test_auth.py` (mới); `backend/requirements.txt`, `constraints.txt`; `docs/openapi.yaml`; `.env.example`; `deploy/docker-compose.yml` |
| Kiểm chứng | `sh scripts/kiem_thu.sh`: engine 47 qua, backend 37 qua (2 bỏ qua vì cần PostgreSQL). Chạy thêm với PostgreSQL 16 trong Docker (`TEST_DATABASE_URL`): backend 39 qua |

- **Đăng nhập** `POST /api/auth/login` theo đúng 9 biện pháp của Q5: Argon2id tham số OWASP (M4); tài khoản không tồn tại vẫn chạy Argon2 trên giá trị băm giả; một lỗi chung cho sai tên, sai mật khẩu, tài khoản bị khóa; sai 5 lần trong 15 phút theo tài khoản hoặc theo IP thì nhận 429, thời gian chờ 60 giây rồi gấp đôi, tối đa 15 phút; mật khẩu dài hơn 128 ký tự bị từ chối, không cắt ngắn; phản hồi có `Cache-Control: no-store`; JWT HS256 hạn 30 phút, chỉ chấp nhận HS256 (vé `alg: none` hay ký bằng khóa khác bị từ chối). Đăng nhập đúng chỉ xóa bộ đếm của tài khoản, không xóa bộ đếm của IP. Giá trị băm cũ yếu hơn được băm lại khi đăng nhập.
- **Khóa yếu bị từ chối:** `JWT_SECRET` ngắn hơn 32 byte thì API trả 503 thay vì cấp vé. Giá trị mẫu trong `.env.example` cố tình quá ngắn để không ai lỡ chạy bằng khóa mẫu.
- **Mọi API cần vé:** `/api/scan`, `/api/anonymize`, `/api/restore` trả 401 khi thiếu vé, vé sai chữ ký, sai nhà phát hành hay hết hạn. Phiên ẩn danh ghi chủ phiên; người khác gửi đúng `session_id` vẫn nhận lỗi 410 như phiên không tồn tại.
- **Nhật ký kiểm toán:** mỗi lần đăng nhập (thành công, thất bại, bị chặn), quét, ẩn danh, khôi phục ghi một dòng vào `audit_logs`, chỉ chứa số lượng thực thể theo loại. Không ghi tên đăng nhập đã thử, mật khẩu hay giá trị gốc. Làm luôn chuỗi HMAC-SHA256 của M3 (sớm hơn CK09) vì cột `hash` đã bắt buộc trong lược đồ: khóa dẫn xuất từ KEK bằng HKDF, nên người sửa trực tiếp CSDL không tính lại được chuỗi. Test trên PostgreSQL thật xác nhận sửa một dòng thì `verify_db` báo đứt. Thiếu KEK thì API trả 503.
- **Không có mật khẩu mặc định:** tạo tài khoản bằng `python -m app.cli tao-tai-khoan --ten ... --vai-tro ...`, nhập mật khẩu hai lần hoặc `--sinh-mat-khau` (24 ký tự ngẫu nhiên, in một lần).
- **Hợp đồng API** (`docs/openapi.yaml`): đặc tả đầy đủ `/api/auth/login` (biểu mẫu OAuth2, 200/401/429), lược đồ bảo mật `bearerAuth` áp cho mọi endpoint, 401 cho scan, anonymize, restore. Refresh token và thu hồi vé để sang CK01.
- **Ảnh hưởng tới người khác:** từ giờ backend cần `DATABASE_URL`, `VIGUARD_KEK_FILE` và `JWT_SECRET` mới chạy được scan, anonymize, restore. Web (VL06) gọi đăng nhập trước, giữ vé trong bộ nhớ, gửi `Authorization: Bearer <vé>`. Test dùng người dùng giả trong `tests/conftest.py`; test cần xác thực thật đánh dấu `@pytest.mark.real_auth`.
- **Còn lại:** sau Caddy (CK17) phải bật `--proxy-headers` để đếm sai theo IP thật thay vì IP của Caddy; khóa tài khoản chỉ có hiệu lực khi vé cũ hết hạn (tối đa 30 phút) cho tới khi có thu hồi vé ở CK01.

---

## 06/12/2026: Tiến độ dự án và các điểm cần chốt đợt 2

| | |
|---|---|
| Nhánh | `feat/VL07-VL09-gd1` (commit 00792d3) |
| File | `docs/phuong-an-can-chot-dot-2.md` (mới), dẫn link từ `docs/phuong-an-quyet-dinh.md` |

- **Đã chốt (06/12):** C9 = có, C4 = a, C8 = a; C6 trưởng nhóm tự làm. Ghi vào bảng "Đã chốt" của tài liệu và cột phụ trách VL13, VL15, VL18, cột quyết định Q1–Q3, Q11 trong `docs/ke-hoach-trien-khai.md`.
- Thêm Phần 1 "Tiến độ theo pipeline" ở đầu tài liệu: tiến độ từng giai đoạn GĐ0–GĐ7, đường găng, trạng thái 21 việc tới Vòng Loại, việc làm ngoài kế hoạch.
- 9 điểm C1–C9 xếp theo độ gấp: đăng ký dự thi (hạn 08/12), khai báo dùng AI, công khai repo, đồng bộ `dev`/`main`, Q13, xác nhận Q1–Q3 và Q11, ngày Beta, phân công 6 ngày tới Vòng Loại, commit phần đang chờ.
- Đọc lại thể lệ và sửa hai chỗ đã nói sai trước đó: link mã nguồn nộp cùng hồ sơ trước mỗi vòng (Điều 5, khoản 3), không phải lúc đăng ký; thể lệ yêu cầu tuân thủ quy định dùng công cụ AI (Điều 2, khoản 4) và cho Ban Tổ chức quyền kiểm tra mã nguồn (Điều 6), nên thêm mục C2.
- Kiểm tra trạng thái nhánh: `main` đi trước `dev` 4 commit (PR #2), `dev` không có gì mà `main` thiếu; repo hiện riêng tư; lịch sử commit không có tệp mô hình hay tệp `.env`.

---

## 06/12/2026: Phương án thay mô hình NlpHUST (Q13, chưa chốt)

| | |
|---|---|
| Nhánh | `feat/VL07-VL09-gd1` (commit 00792d3) |
| File | `docs/phuong-an-quyet-dinh.md` (thêm Q13 và dòng Q13 ở Phần D), `docs/tai-nguyen.md` (thêm mô hình underthesea, ghi chú NlpHUST) |
| Ngoài repo | Tải `undertheseanlp/vietnamese-ner-v1.4.0a2` (revision `a51e05f`) vào `ViGuard-tai-nguyen/mo-hinh/vietnamese-ner-underthesea/`, thêm mã băm vào `SHA256SUMS.txt` |

- Kiểm tra lại trên Hugging Face: `NlpHUST/ner-vietnamese-electra-base` **không ghi giấy phép**, nên dùng phải xin tác giả. `gliner_multi-v2.1` (mô hình của Vòng Loại) là Apache 2.0, không bị ảnh hưởng.
- Tra giấy phép các phương án thay: underthesea (thư viện và mô hình NER đều Apache 2.0), `NlpHUST/electra-base-vn` bản chưa tinh chỉnh (Apache 2.0), `xlm-roberta-base` và `mdeberta-v3-base` (MIT), `phobert-base` (MIT) nhưng `phobert-base-v2` (AGPL-3.0), VnCoreNLP (không khai báo).
- Chạy thử underthesea với NlpHUST trên 6 câu: chất lượng gần nhau; lỗi chính của underthesea là thực thể vỡ mảnh do tách từ con và yếu với văn bản không dấu. Chi tiết và đề xuất (a + b ở CK07) trong Q13.

---

## 06/12/2026: Chốt Q5 (đăng nhập), sửa L1 và L2, dựng vòng lặp kiểm thử và ghi nhật ký

| | |
|---|---|
| Nhánh | `feat/VL07-VL09-gd1` (commit 00792d3) |
| Quyết định | Q5 theo đề xuất: Q5.1 a (mật khẩu qua TLS + Argon2id, Passkey tùy chọn ở CK), Q5.2 a (chỉ nghe 127.0.0.1 tới khi có TLS, CK17), Q5.3 b (biểu mẫu OAuth2), Q5.4 a (token giữ trong bộ nhớ), cùng 9 biện pháp bắt buộc |
| Kiểm chứng | `sh scripts/kiem_thu.sh`: engine 47 qua, 1 bỏ qua; backend 12 qua, 1 bỏ qua (test PostgreSQL cần `TEST_DATABASE_URL`) |

- **Q5** viết lại trong `docs/phuong-an-quyet-dinh.md`: bảng mối đe dọa, 4 câu Q5.1–Q5.4, 9 biện pháp bắt buộc. Đã ghi vào Phần D và `docs/ke-hoach-trien-khai.md`.
- **L1: lỗi 422 làm lộ dữ liệu đã gửi (đã sửa).** FastAPI 0.115 trả trường `input` chứa nguyên giá trị sai định dạng: với `/api/scan`, `/api/anonymize` đó là văn bản có dữ liệu cá nhân, với đăng nhập sau này là mật khẩu. Sửa: bộ xử lý `RequestValidationError` trong `backend/app/main.py` chỉ trả `type`, `loc`, `msg`. Test: `backend/tests/test_gd1.py::test_validation_errors_do_not_echo_input` (3 trường hợp: scan, anonymize, restore).
- **L2: cổng API và CSDL mở ra mọi địa chỉ (đã sửa).** `deploy/docker-compose.yml` đổi thành `127.0.0.1:8000:8000` và `127.0.0.1:5432:5432` cho tới khi có TLS (Q5.2, CK17).
- **Vòng lặp kiểm thử và ghi nhật ký** (chạy lặp lại tự động, không phải nhớ):

| Tầng | File | Khi nào chạy | Chặn khi |
|---|---|---|---|
| Lệnh chung | `scripts/kiem_thu.sh` | Chạy tay, và được 2 tầng dưới gọi | |
| Git | `.githooks/pre-commit` (bật: `git config core.hooksPath .githooks`) | Mỗi lần `git commit` | Code trong commit mà nhật ký không có trong commit; test lỗi |
| GitHub Actions | `.github/workflows/kiem-thu.yml` | Push lên `main`/`dev` và mọi PR | Test lỗi (có PostgreSQL 16 thật); PR đổi code mà không đổi nhật ký |

---

## 05/12/2026: Chốt quyết định và làm GĐ1 (VL07, VL09, VL10, VL05)

| | |
|---|---|
| Nhánh | `feat/VL07-VL09-gd1` (tách từ `feat/VL01-tai-nguyen`, nên cần gộp PR của VL01 trước) |
| Quyết định | Theo [phuong-an-quyet-dinh.md](phuong-an-quyet-dinh.md) Phần D: A1 = b, A2 = a + b, Q4 = b + thuật toán bổ sung, Q6 = c, Q7 = b, Q8 = a, Q9 = a, Q10 = a, M1 = a, M2 = c, M3 = b, M4 = a, M5 = a, M6 = a. **Q5 chờ giải thích thêm, M7 để sau** |
| Chưa làm, do chưa chốt hoặc không thuộc phần được giao | VL06 + đăng nhập (Q5), chính sách theo JWT (Q6 làm ở VL13), mã hóa bảng ánh xạ (CK05), nhật ký HMAC (CK09) |

### VL07: regex có kiểm tra hợp lệ (`engine/viguard_engine/detect.py`, `validators.py`)

| Thay đổi | Lý do |
|---|---|
| CCCD viết cách nhóm 3-3-3-3 hoặc 4-4-4, cùng một dấu ngăn cách (cách, chấm, gạch) | Q4 = b: hợp đồng hay viết `079 203 001 234` |
| CMND cũ 9 số (loại mới `CMND`), **chỉ nhận khi có từ khóa** "CMND", "chứng minh" | Dãy 9 số rất phổ biến (mã hàng, số tiền) |
| Số tài khoản `STK` 8–19 số, chỉ nhận khi có "STK", "số tài khoản" phía trước hoặc tên ngân hàng phía trước/sau | Mục 3.4.1 báo cáo: số tài khoản không có quy tắc kiểm tra chung |
| Không bắt một phần của dãy số dài hơn: 3 nhóm đầu của số thẻ `4111 1111 1111 1111` không bị nhận là CCCD | Tránh cắt sai |

**Thuật toán bổ sung cho Q4** (bạn cho phép kết hợp thêm):
1. **Lọc dãy số "điền cho có"** (`is_dummy_number`): toàn một chữ số (`000000000`) hoặc tăng/giảm liên tiếp (`123456789`). Áp dụng cho phần sau mã tỉnh của CCCD, cho CMND và STK. Không áp dụng cho số điện thoại, vì số đẹp như `0999999999` là số thật.
2. **Từ khóa phủ định cho CCCD:** dãy 12 số đứng sau "mã đơn hàng", "hóa đơn", "mã vận đơn", "order"... bị bỏ, trừ khi có từ khóa CCCD gần hơn. Ví dụ `001212345678` đúng mọi quy tắc CCCD nhưng là mã đơn.
3. **Từ khóa phải gắn với chính dãy số đó:** bỏ qua từ khóa nếu giữa nó và dãy số có một dãy số khác. Trong "MST: 0101234567, SĐT: 0912345001", "MST" chỉ thuộc về số thứ nhất. Trước đây số thứ hai cũng được tính là có từ khóa MST.
4. **Từ khóa gần nhất thắng** khi hai loại cùng có từ khóa, và **khớp nguyên từ**: "tel" không còn khớp trong "hotel", "đt" không khớp trong "sđt". Cửa sổ xét tăng từ 30 lên 40 ký tự.
5. **Gộp biến thể số** (`anonymize.py`, theo Mục 3.4.4 báo cáo): `0912.345.678`, `0912345678` và `+84 912 345 678` nhận cùng một mã `[SDT_1]`. Hệ quả: khi khôi phục, mọi lần xuất hiện đều trả về cách viết của lần đầu tiên.

**Q7:** mẫu khôi phục đổi thành `\[([A-Z][A-Z0-9_]*_\d+)\]`, nên mã `[MA_DU_AN_2026_1]` giờ được khôi phục hoặc được báo là chưa khôi phục.

### VL09: tích hợp GLiNER (`engine/viguard_engine/ner.py`, mới)

- **Giao diện chung `NerModel`**: chỉ cần hàm `predict(texts, prompts, threshold)`. `GlinerModel` bọc `gliner_multi-v2.1` (Q10 = a). Thêm NlpHUST ở CK07 chỉ cần viết thêm một lớp, không sửa `detect()`.
- `detect(text, policy, model)`: không truyền `model` thì chạy như cũ (chỉ regex), nên test và các máy chưa có mô hình vẫn chạy được.
- **Nhãn mặc định:** `HO_TEN` ("person name", ngưỡng 0,50), `TO_CHUC` ("organization", 0,50), `DIA_CHI` ("address", 0,45). Ngưỡng **chưa đo**, TV1 chỉnh ở VL19. Nhãn tùy biến và danh sách loại trừ truyền qua `policy = {"labels": [{"code", "prompt", "threshold"}], "exclude": [...]}`. Định dạng này chốt cùng backend ở VL13.
- **Mở rộng viết tắt có quy đổi vị trí** (Mục 3.8.3): `P.` → Phường, `Q.` → Quận, `TP.` → Thành phố, `TX.` → Thị xã, `Cty` → Công ty. Chỉ mở rộng khi chắc là địa chỉ (sau dấu phẩy, trước chữ số, hoặc "tại TP.", "TP.HCM"), vì "P. Kế toán" là Phòng và "TP. Kinh doanh" là Trưởng phòng.
- **Cắt đoạn gối đầu** W = 250 từ, O = 50 từ (công thức 3.4). Báo cáo ghi 350–400 từ, nhưng bộ tách từ của GLiNER tách cả dấu câu và giới hạn 384 từ, nên chọn thấp hơn cho an toàn. Thực thể trùng ở vùng gối đầu chỉ giữ một bản.
- **Nối và mở rộng địa chỉ:** nối các mảnh địa chỉ chỉ cách nhau dấu phẩy, rồi mở rộng sang ", Phường/Quận/TP. + tên viết hoa" ngay phía sau. Không mở rộng tới dấu chấm câu, vì dễ nuốt cả phần câu không phải địa chỉ.
- **Rút ra từ chạy thử mô hình thật:**
  - Mô hình bắt "Hai bên" là tổ chức **80 lần** trong một hợp đồng dài. Đã thêm danh sách cụm chung của hợp đồng để bỏ qua ("Hai bên", "Bên A", "khách hàng"...).
  - Họ tên bị nuốt cả danh xưng ("ông Nguyễn Văn An"). Đã tách danh xưng ra ngoài mã, nên công cụ AI nhận "ông [HO_TEN_1]" và vẫn xưng hô đúng.

### VL10: backend nạp mô hình một lần (`backend/app/main.py`)

- Nạp mô hình khi khởi động (`lifespan`), theo `VIGUARD_GLINER_PATH`. Không đặt biến này thì chạy chỉ regex và ghi cảnh báo. **Đặt mà nạp lỗi thì dừng khởi động**, để không lặng lẽ chạy thiếu mô hình.
- Suy luận chạy trong threadpool. Mô hình có khóa để các yêu cầu chạy lần lượt, vì PyTorch đã dùng hết nhân CPU cho một lần suy luận.
- `/health` trả thêm `model` (tên mô hình hoặc `off`) và `db` (`off`, `ok`, `error`).
- `.env.example` thêm `VIGUARD_GLINER_PATH`, `HF_HUB_CACHE`, `HF_HUB_OFFLINE`.

### VL05: lược đồ PostgreSQL (`backend/app/models.py`, `db.py`, `alembic/`, mới)

- 7 bảng theo Bảng 3.3 của báo cáo, SQLAlchemy 2 + Alembic, UUID v4 qua `gen_random_uuid()` (Q9 = a). Migration `0001` sinh tự động trên PostgreSQL 16 thật.
- Ràng buộc trong CSDL: vai trò chỉ gồm Staff/PolicyAdmin/SysAdmin; mỗi phòng ban chỉ một chính sách đang bật; mã nhãn đúng dạng `^[A-Z][A-Z0-9_]*$` và không trùng trong một chính sách (Q7); nonce đúng 12 byte; xóa phiên thì xóa luôn bảng ánh xạ của phiên.
- **Khác Bảng 3.3, cần cả nhóm duyệt:**
  - `policy_rules` thêm `code`, `is_enabled`.
  - `anonymization_sessions` thêm `wrapped_dek`, `kek_id` (mã hóa phong bì M2) và `created_at`.
  - `audit_logs` dùng khóa số tăng dần thay vì UUID, vì chuỗi HMAC (M3) cần thứ tự chặt chẽ.
  - `users.dept_id` được để trống cho SysAdmin.
- `DATABASE_URL` dạng `postgresql://` được tự đổi sang driver psycopg 3. Chưa đặt thì backend vẫn chạy; chức năng cần CSDL trả 503.
- **Lỗi phát hiện khi chạy trên Windows:** Alembic đọc `alembic.ini` theo bảng mã của máy (cp1258), nên chú thích tiếng Việt có dấu gây `UnicodeDecodeError`. Tệp `alembic.ini` vì thế chỉ dùng chữ không dấu.

### Trang mô phỏng (ngoài repo)

Trang web xem trực quan và thao tác thử quét, ẩn danh, khôi phục, đăng riêng tư trên claude.ai (https://claude.ai/artifact/6tEbkv5BYnmspVsGRBD1hJ). Mã nguồn ở `../ViGuard-mo-phong/`.
- **Văn bản mẫu:** dùng kết quả chạy thật của engine.
- **Văn bản tự nhập:** chạy bản JavaScript của phần regex. Bản này cho kết quả giống hệt bản Python trên 25/25 câu thử (`kiem_tra.js`).

### Thư viện (quyết định M4)

`constraints.txt`: bỏ `passlib`, `bcrypt`; thêm `argon2-cffi==25.1.0`, `argon2-cffi-bindings==26.2.0`. `backend/requirements.txt` thêm `sqlalchemy`, `alembic`, `psycopg[binary]`.

### Kiểm chứng

| Kiểm tra | Kết quả |
|---|---|
| `cd engine && pytest` | 47 qua, 1 bỏ qua (test mô hình thật, cần `VIGUARD_GLINER_PATH`) |
| Test mô hình thật, không mạng, gliner_multi-v2.1 | Qua |
| `cd backend && pytest` | 9 qua; thêm 1 test PostgreSQL khi đặt `TEST_DATABASE_URL` |
| Test PostgreSQL 16 (Docker): upgrade, ghi dữ liệu, thử 4 ràng buộc sai, xóa phiên, downgrade | Qua |
| `alembic check` | Không lệch giữa `models.py` và migration |
| Một yêu cầu quét mất 1 giây có làm `/health` phải chờ không | Không: `/health` trả về dưới 0,5 giây |

Chạy thử mô hình thật (máy phát triển, CPU; chưa phải đánh giá):

| Văn bản | Thời gian | Kết quả |
|---|---|---|
| Câu mẫu hợp đồng | 0,47 s (nạp mô hình 18–42 s) | Đủ tổ chức, họ tên, mã dự án; **địa chỉ đủ cả "TP. Hồ Chí Minh"** (trước đây bị sót); CCCD viết cách, STK |
| Hợp đồng 1.533 từ (8 đoạn) | 7,5 s | Tìm được họ tên nằm giữa văn bản; không còn bắt nhầm "Hai bên" |

Chạy lại:
```bash
cd engine && pytest
cd backend && pytest
# Test CSDL: chạy một PostgreSQL thử rồi
TEST_DATABASE_URL=postgresql://viguard:<mật khẩu>@localhost:5432/<csdl thử> pytest
```

### Việc còn mở

- Cả nhóm duyệt mã loại mới `CMND` (đã thêm vào `openapi.yaml`, `eval/README.md`) và các cột thêm so với Bảng 3.3.
- Báo cáo (bản .docx) cần sửa theo quyết định: công thức (3.5) và Mục 5.4 (M3: HMAC); Mục 3.6 thêm ý "xóa khóa phiên khi hết hạn" (M2).
- TV1 đo ngưỡng từng nhãn và độ dài đoạn W, O trên 10 tài liệu (VL19); thời gian 1 giây cho mỗi đoạn trên CPU là lý do làm CK15 (ONNX).
- Docker image cho backend chưa có GLiNER và PyTorch bản CPU, chưa kèm mô hình (VL18).
- Thông báo của backend in ra console Windows bị lỗi dấu (do bảng mã cp1258), không ảnh hưởng chức năng.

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
