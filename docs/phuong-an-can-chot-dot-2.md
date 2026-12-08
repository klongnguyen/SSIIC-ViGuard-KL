# Tiến độ dự án và các điểm cần chốt, đợt 2 (06/12/2026)

> **Ảnh chụp ngày 06/12, không cập nhật nữa.** Tiến độ và phân công hiện hành ở [tien-do.md](tien-do.md). Kết quả các điểm C1–C9 xem bảng "Đã chốt" ở Phần 2.

Tài liệu gồm hai phần:
- **Phần 1. Tiến độ theo pipeline:** dự án đang ở đâu trên chuỗi giai đoạn GĐ0 → GĐ7, việc nào xong, việc nào đang chặn.
- **Phần 2. Các điểm cần chốt (C1–C9):** những gì còn mở, xếp theo độ gấp, mỗi mục có phương án, ưu/nhược điểm và đề xuất.

Đợt 1 (Q4–Q10, M1–M6, Q5) đã chốt, xem [phuong-an-quyet-dinh.md](phuong-an-quyet-dinh.md). Kế hoạch gốc ở [ke-hoach-trien-khai.md](ke-hoach-trien-khai.md).

**Cách trả lời phần 2:** nhắn theo mã, ví dụ `C1: xong, C2: a, C3: b, C4: a, C5: ok, C6: ok, C7: a, C8: a, C9: có`. Đồng ý với đề xuất thì ghi `ok`, hoặc "theo đề xuất hết".

---

## Phần 1. Tiến độ theo pipeline

### 1.1. Toàn cảnh

```text
 GĐ0 Chốt nền tảng ─▶ GĐ1 Lõi xử lý ─▶ GĐ2 MVP ─▶ GĐ3 Hồ sơ VL ─▶ ★ VÒNG LOẠI
 05–06/12              07–08/12          09–10/12    11–12/12        12/12
 [███░░░░░░░]  30%     [█████░░░░░] 53%  [░░░░░░] 0% [░░░░░░] 0%
        ▲ hôm nay 06/12

 ─▶ GĐ4 Bản Beta ─▶ GĐ5 Hoàn thiện ─▶ GĐ6 Đóng băng ─▶ ★ CHUNG KẾT ─▶ GĐ7 Sau cuộc thi
    13–23/12         24–31/12           01–08/01          08/01          2027
    [░░░░░░] 0%      [░░░░░░] 0%        [░░░░░░] 0%
```

| Chặng | Số việc | Tiến độ | Thời gian đã trôi qua |
|---|---|---|---|
| Tới Vòng Loại (GĐ0–GĐ3) | 21 | **khoảng 21%** | khoảng 20% (ngày 2/7) |
| Cả dự án tới Chung kết (GĐ0–GĐ6) | 45 | **khoảng 10%** | khoảng 5% (ngày 2/35) |

Cách tính: việc xong tính 100%; việc đã viết code và test nhưng chưa được duyệt PR tính 80%; việc làm được một phần tính theo phần đã có; việc chưa làm tính 0%.

**Nhận xét.**
- Về code thì nhóm **nhanh hơn lịch**: phần lõi của GĐ1 (CSDL, regex, GLiNER, threadpool) đã chạy được từ 06/12, trước hạn 08/12.
- Về thủ tục thì **chậm**: chưa có PR nào được duyệt và gộp vào `dev`, nên theo điều kiện của kế hoạch thì GĐ0 vẫn chưa xong.
- **Rủi ro lớn nhất tới Vòng Loại:** GĐ2 có 8 việc phải xong trong 2 ngày (09–10/12), và chưa có dữ liệu mẫu (VL03) để đo chỉ số cho hồ sơ.

### 1.2. Đường găng (chậm là kéo cả nhóm)

```text
 VL02 ──▶ VL09 ──▶ VL12* ──▶ VL18 ──▶ VL19 ──▶ ★ Vòng Loại
 70%      80%      0%        0%        0%
 chờ      chờ      chưa      chưa      chờ dữ liệu
 duyệt    duyệt    làm       làm       mẫu (VL03)
```

Ở Chung kết: CK05 (mã hóa ánh xạ) → CK11 (LLM Gateway) → CK08 (tiện ích Chrome), cả ba đều chưa làm.

### 1.3. Chi tiết từng việc tới Vòng Loại

| GĐ | Mã | Việc | Phụ trách | Hạn | Trạng thái |
|---|---|---|---|---|---|
| 0 | VL01* | Chạy thử mô hình, chọn mô hình và ngưỡng | TV1 | 06/12 | **Một phần (50%)**: đã chạy thử 4 mô hình và chọn `gliner_multi-v2.1` (Q10); còn thiếu bảng Recall, vì chưa có dữ liệu mẫu |
| 0 | VL02 | Chốt ERD, `openapi.yaml`, `entities.py` | Cả nhóm | 06/12 | **Gần xong (70%)**: đã chốt Q1–Q11, M1–M6; còn chờ cả 3 người duyệt PR |
| 0 | VL03 | 10 tài liệu mẫu có gán nhãn | TV3 | 10/12 | **Chưa làm**: đang chặn VL19 |
| 0 | VL04* | GV duyệt đề tài, lịch thi của từng người | Trưởng nhóm | 06/12 | **Chưa rõ**: cần trưởng nhóm cập nhật |
| 1 | VL05 | Lược đồ PostgreSQL, migration | TV2 | 08/12 | **Chờ duyệt PR**: 7 bảng, migration chạy được trên PostgreSQL 16 |
| 1 | VL06 | Khởi tạo web, màn hình đăng nhập | TV3 | 08/12 | **Chưa làm**: Q5 đã chốt nên làm được ngay |
| 1 | VL07 | Regex CCCD, CMND, STK theo ngữ cảnh | TV1 | 08/12 | **Chờ duyệt PR** |
| 1 | VL08* | Nộp đơn đăng ký | Trưởng nhóm | **08/12 23:59** | **Chưa làm**: xem C1 |
| 1 | VL09 | GLiNER, viết tắt, cắt đoạn, giải quyết xung đột | TV1 | 10/12 | **Chờ duyệt PR**: chạy thật 0,47 s mỗi câu |
| 1 | VL10 | Threadpool, nạp mô hình một lần | TV2 | 08/12 | **Chờ duyệt PR** |
| 2 | VL11 | Màn hình quét | TV3 | 10/12 | Chưa làm |
| 2 | VL12* | Tích hợp engine ↔ backend ↔ web | TV2 + TV1 | 10/12 | Chưa làm (backend ↔ engine đã chạy) |
| 2 | VL13 | Chính sách: thêm nhãn bí mật | TV2 | 10/12 | Phần lõi xong 06/12; 4 điểm D1–D4 cần chốt ở [`phuong-an-vl13.md`](phuong-an-vl13.md) |
| 2 | VL14 | Xử lý .docx | TV1 | 10/12 | Chưa làm |
| 2 | VL15 | Đăng nhập JWT, nhật ký cơ bản | TV2 | 10/12 | Xong 06/12, chờ TV2 duyệt (nhật ký `nhat-ky-thay-doi.md`) |
| 2 | VL16 | Màn hình quản trị chính sách | TV3 | 10/12 | Chưa làm |
| 2 | VL17 | Màn hình 3 cột bản đơn giản | TV3 | 10/12 | Chưa làm |
| 2 | VL18 | Docker Compose ngoại tuyến đủ db + api + web | TV2 | 10/12 | **Một phần**: có db + api, cổng đã giới hạn 127.0.0.1 |
| 3 | VL19 | Đo Precision, Recall, F2, độ trễ | TV1 | 11/12 | Chưa làm, chờ VL03 |
| 3 | VL20* | Báo cáo ngắn, slide, video | TV3 | 11/12 | Chưa làm |
| 3 | VL21* | Tổng duyệt demo không Internet | Cả nhóm | 11/12 | Chưa làm |

GĐ4–GĐ6 (24 việc, CK01–CK23): chưa bắt đầu; các quyết định cần cho chúng (M1–M6, Q6–Q9) đã chốt, và lược đồ CSDL đã có sẵn cột cho mã hóa phong bì (CK05).

### 1.4. Đã làm ngoài kế hoạch

| Việc | Lý do |
|---|---|
| Sửa L1: lỗi 422 làm lộ dữ liệu đã gửi | Phát hiện khi soạn Q5; ảnh hưởng cả API đang chạy |
| Sửa L2: cổng API và CSDL chỉ nghe 127.0.0.1 | Chưa có TLS (Q5.2) |
| Vòng lặp kiểm thử: `scripts/kiem_thu.sh`, git pre-commit, GitHub Actions | Kiểm thử và ghi nhật ký tự động, không phải nhớ |
| Trang mô phỏng tương tác và trang kiến trúc hệ thống | Để nhóm nắm hệ thống và để demo |
| Tra giấy phép mô hình, chạy thử underthesea (Q13) | Mô hình NlpHUST không ghi giấy phép |

### 1.5. Kiểm thử hiện tại

59 test qua (engine 47, backend 12), 2 test bỏ qua vì cần môi trường riêng: PostgreSQL thật (CI có chạy) và mô hình thật.

---

## Phần 2. Các điểm cần chốt

### Đã chốt ngày 06/12

| Mã | Quyết định |
|---|---|
| C9 | **Có**: commit và push phần đang chờ lên `feat/VL07-VL09-gd1` |
| C4 | **a**: đưa `dev` lên bằng `main`, giữ quy trình feat → `dev` → `main`; gộp PR `feat/VL01-tai-nguyen` trước, rồi `feat/VL07-VL09-gd1` |
| C8 | **a**: Claude làm VL15 → VL13 → VL18 (TV2 duyệt và nắm code); TV1 làm VL14, VL19; TV3 làm VL03 trước rồi VL06, VL11, VL16, VL17 |
| C6 | **Trưởng nhóm tự làm**: xác nhận Q1, Q2, Q3, Q11 và đối chiếu 29 mã tỉnh với Thông tư 07/2016/TT-BCA (thay vì giao TV1) |
| C1, C2 | Trưởng nhóm tự làm: nộp đơn trước 08/12 23:59; hỏi GVHD về quy định dùng AI |
| C3, C5, C7 | Để sau (hạn 11/12, 13/12, 13/12) |
| C6 (07/12) | **Xong:** Q2 trưởng nhóm đối chiếu 63/63 mã tỉnh khớp; Q3, Q11 trưởng nhóm xác nhận; Q1 giữ nguyên |
| C8 (07/12) | **Thay đổi:** trưởng nhóm cùng Claude làm toàn bộ Vòng Loại; trưởng nhóm duyệt và gộp (PR #4–#11). Phân công mới ở [tien-do.md](tien-do.md) |

### Bảng tóm tắt

| Mã | Cần chốt | Hạn | Đề xuất | Ai quyết |
|---|---|---|---|---|
| C1 | Thông tin đăng ký dự thi (VL08, Q12) | **08/12, 23:59** (nên nộp tối 07/12) | Gom đủ và nộp sớm 1 ngày | Trưởng nhóm |
| C2 | Khai báo việc dùng công cụ AI (Claude) | Hỏi GV trước 09/12; ghi vào hồ sơ trước 11/12 | a: khai báo chủ động và hỏi quy định trước | Cả nhóm + GV |
| C3 | Repo công khai hay riêng tư khi nộp hồ sơ | 11/12 (nộp hồ sơ Vòng Loại) | b: công khai repo chính, chưa gắn giấy phép mở | Cả nhóm |
| C4 | Đồng bộ nhánh `dev`/`main` và thứ tự gộp PR | 07/12 | a: đưa `dev` bằng `main`, giữ quy trình feat → dev → main | Trưởng nhóm |
| C5 | Thay mô hình NlpHUST (Q13) | Trước CK07 (13/12), không gấp | a + b: NER của underthesea + luật/từ điển | TV1 + trưởng nhóm |
| C6 | Xác nhận Q1, Q2, Q3, Q11 (đã có code) | 07/12 | ok, kèm giao người đối chiếu 29 mã tỉnh | Cả nhóm |
| C7 | Ngày Bản Beta: 23/12 hay 27/12 | Trước 13/12 | a: 23/12 hạn code, 27/12 gắn tag Beta | Cả nhóm |
| C8 | Phân công 6 ngày tới Vòng Loại (GĐ2, GĐ3) | 07/12 | a: Claude làm phần backend, mỗi PR có một thành viên nắm được | Trưởng nhóm |
| C9 | Commit và push phần đang chờ | Ngay | Có | Trưởng nhóm |

---

### C1. Thông tin đăng ký dự thi (VL08, Q12)

**Bối cảnh.** Thể lệ (Điều 4, Điều 5): đăng ký trực tuyến từ 01/12 đến **hết 08/12/2026** qua biểu mẫu của Ban Tổ chức (link ở mục 2d của thể lệ). Trưởng nhóm đăng ký và là đầu mối nhận thông báo. Đội 2–5 người, mỗi người chỉ ở 1 đội, mỗi đội 1 giảng viên hướng dẫn. Báo cáo đề xuất hiện vẫn để trống họ tên các thành viên và GVHD.

Đây không phải chuyện chọn phương án mà là danh sách cần gom đủ:

| Thông tin | Trưởng nhóm | Thành viên 2 | Thành viên 3 | GVHD |
|---|---|---|---|---|
| Họ tên | | | | |
| MSSV (GV: chức danh) | | | | |
| Lớp, khoa, trường | | | | |
| Email | | | | |
| Số điện thoại | | | | |

- **Tên đề tài** (lấy đúng theo báo cáo đề xuất): "Xây dựng cổng kiểm duyệt và ẩn danh dữ liệu nhạy cảm cho doanh nghiệp khi sử dụng công cụ AI (ViGuard)".
- Lĩnh vực: Kỹ thuật phần mềm và Hệ thống thông tin ứng dụng Trí tuệ nhân tạo.
- GVHD cần đồng ý trước khi đăng ký (cũng là việc VL04).

**Đề xuất:** gom xong trong 07/12 và nộp ngay tối 07/12, để còn một ngày dự phòng nếu biểu mẫu lỗi hoặc thiếu thông tin. Chụp lại màn hình xác nhận hoặc email xác nhận, lưu vào nhóm.

Lưu ý: link mã nguồn **không** nộp lúc đăng ký mà nộp cùng hồ sơ trước mỗi vòng (Điều 5, khoản 3), xem C3.

---

### C2. Khai báo việc dùng công cụ AI hỗ trợ

**Bối cảnh.** Thể lệ Điều 2, khoản 4: sản phẩm phải "đảm bảo tính trung thực học thuật... tuân thủ nghiêm quy định về tỷ lệ trùng lặp và việc sử dụng công cụ AI hỗ trợ". Thể lệ không nói cụ thể quy định đó là gì. Điều 6: Ban Tổ chức **có quyền kiểm tra mã nguồn**; vi phạm quy chế, gian lận, vi phạm đạo đức AI thì bị hủy kết quả.

Trong repo, việc Claude tham gia đã hiện rõ: các commit có dòng `Co-Authored-By: Claude`, kế hoạch ghi "Đang làm (Claude...)". Nếu Ban Tổ chức kiểm tra mã nguồn thì họ sẽ thấy. Vì vậy câu hỏi không phải là giấu hay không, mà là khai báo thế nào cho đúng quy định.

| | Phương án | Ưu điểm | Nhược điểm |
|---|---|---|---|
| **a** | **Hỏi trước** GVHD (hoặc Ban Tổ chức) quy định cụ thể về dùng AI; ghi rõ trong báo cáo và slide: dùng công cụ nào, cho phần việc nào, nhóm kiểm tra và hiểu phần đó ra sao | An toàn nhất; biết sớm nếu có giới hạn để kịp điều chỉnh; thể hiện trung thực học thuật | Mất một bước hỏi; nếu quy định chặt thì có thể phải tự làm lại một số phần |
| b | Không hỏi trước, chỉ ghi một mục "Công cụ AI đã sử dụng" trong báo cáo | Nhanh | Nếu quy định có giới hạn mà nhóm không biết thì phát hiện quá muộn |
| c | Không khai báo | | **Không nên:** commit đã ghi tên Claude, Ban Tổ chức có quyền kiểm tra mã nguồn; dễ bị coi là thiếu trung thực, có thể bị hủy kết quả |

Liên quan: khi vấn đáp, giám khảo có thể hỏi bất kỳ phần code nào. Mỗi phần Claude viết cần có ít nhất một thành viên đọc và giải thích được (xem C8).

**Đề xuất: a.** Hỏi GVHD trong 07–08/12, cùng lúc xin duyệt đề tài (VL04).

---

### C3. Repo công khai hay riêng tư khi nộp hồ sơ

**Bối cảnh.** Hồ sơ trước mỗi vòng gồm báo cáo ngắn, slide và **liên kết mã nguồn**/video demo (Điều 5, khoản 3). Repo `klongnguyen/SSIIC-ViGuard-KL` hiện **riêng tư**: người ngoài mở link sẽ thấy lỗi 404. Điều 10: đội tự chịu trách nhiệm về bản quyền mã nguồn và dữ liệu. Định hướng sau cuộc thi có thương mại hóa (GĐ7).

| | Phương án | Ưu điểm | Nhược điểm |
|---|---|---|---|
| a | Giữ riêng tư, khi cần thì mời GV, Ban Tổ chức, giám khảo vào xem | Kiểm soát chặt nhất | Chưa biết tài khoản GitHub của giám khảo; link trong hồ sơ mở ra 404, giám khảo có thể không chấm được phần mã nguồn |
| **b** | **Công khai repo chính** trước khi nộp hồ sơ, **chưa gắn giấy phép mở** | Giám khảo xem được ngay, thấy cả lịch sử commit (khớp với C2 về minh bạch); không phải duy trì hai repo. Không gắn giấy phép thì người khác được xem nhưng không được dùng lại, nhóm vẫn giữ mọi quyền để thương mại hóa | Ai cũng đọc được code; trước khi công khai phải rà soát bí mật và dữ liệu thật |
| c | Repo làm việc giữ riêng tư; trước mỗi vòng sao một bản công khai riêng để nộp | Kiểm soát được thứ đưa ra ngoài | Mất lịch sử commit; phải đồng bộ bằng tay mỗi vòng; dễ nộp nhầm bản cũ |

Việc phải làm trước khi công khai (nếu chọn b hoặc c):
- Quét toàn bộ lịch sử commit tìm khóa, mật khẩu, tệp `.env`, dữ liệu cá nhân thật. Commit cũ còn mật khẩu giả của CI và test (GitGuardian báo 06/12); từ commit sửa ngày 06/12 repo không còn chuỗi bí mật nào, test tự sinh khóa lúc chạy.
- Kiểm tra lại: không có tệp mô hình trong repo (đã đúng: chỉ ghi tên và mã băm).
- Thêm mục ghi nguồn và giấy phép của các mô hình và thư viện bên thứ ba (đã có sẵn trong `docs/tai-nguyen.md`).

Một bản sản phẩm bảo mật để code công khai không làm hệ thống kém an toàn: bí mật nằm ở khóa (KEK, khóa JWT), không nằm ở mã nguồn.

**Đề xuất: b**, công khai trong 10–11/12 sau khi đã rà soát. Việc chọn giấy phép mở (MIT, Apache, AGPL) để sau cuộc thi, khi đã rõ hướng thương mại hóa. Lưu ý: PyMuPDF dùng AGPL, cần tính đến khi chọn.

---

### C4. Đồng bộ nhánh `dev`/`main` và thứ tự gộp PR

**Bối cảnh** (kiểm tra ngày 06/12):
- PR #2 (sửa lỗi engine nhóm A) đã gộp nhầm vào `main` thay vì `dev`. Vì vậy `main` đang **đi trước** `dev` 4 commit, còn `dev` không có commit nào mà `main` thiếu. Nghĩa là chỉ cần đưa `dev` tiến lên cho bằng `main`, không có xung đột.
- Có hai nhánh đang chờ gộp, nối tiếp nhau: `feat/VL01-tai-nguyen` (tài nguyên) → `feat/VL07-VL09-gd1` (GĐ1: VL05, VL07, VL09, VL10). Phần đang chờ commit (Q5, L1/L2, vòng lặp kiểm thử, Q13) sẽ nằm tiếp trên nhánh thứ hai.

| | Phương án | Ưu điểm | Nhược điểm |
|---|---|---|---|
| **a** | Đưa `dev` lên bằng `main` (không tạo commit mới); giữ quy trình feat → `dev` → `main`, `main` chỉ nhận ở các mốc (trước Vòng Loại, Beta, Chung kết) | Đúng [CONTRIBUTING.md](../CONTRIBUTING.md); `main` luôn là bản chạy được để demo | Thêm một bước gộp `dev` → `main` ở mỗi mốc |
| b | Bỏ `dev`, mọi PR gộp thẳng vào `main` | Đơn giản cho nhóm 3 người, ít nhầm nhánh | `main` có thể hỏng ngay trước buổi thi; phải sửa CONTRIBUTING và CI |
| c | Hoàn tác (revert) PR #2 khỏi `main` rồi gộp lại vào `dev` | Lịch sử "đúng quy trình" | Tạo thêm commit hoàn tác rồi gộp lại, rối hơn mà không được gì |

Thứ tự gộp sau đó: PR `feat/VL01-tai-nguyen` → `dev`, rồi PR `feat/VL07-VL09-gd1` → `dev`. Mỗi PR cần ít nhất một thành viên khác duyệt: đề xuất TV2 duyệt phần backend và CSDL, TV1 duyệt phần engine.

**Đề xuất: a.** Nếu bạn đồng ý, Claude chạy lệnh đưa `dev` lên bằng `main` và mở hai PR; bạn và thành viên bấm duyệt.

---

### C5. Thay mô hình NlpHUST (Q13)

Chi tiết và kết quả chạy thử ở [phuong-an-quyet-dinh.md, mục Q13](phuong-an-quyet-dinh.md#q13-thay-mô-hình-nlphust-thêm-ngày-0612). Tóm tắt:

- **Vấn đề:** mô hình NlpHUST không ghi giấy phép, muốn dùng phải xin tác giả mà chưa biết khi nào có trả lời. **Vòng Loại không bị ảnh hưởng** (chỉ dùng GLiNER, Apache 2.0).
- **a.** Mô hình NER của underthesea (Apache 2.0): chất lượng gần NlpHUST trên 6 câu thử; cần ghép mảnh thực thể; yếu với văn bản không dấu.
- **b.** Luật + từ điển (họ, danh xưng, danh mục hành chính 2025, hậu tố tổ chức): không phụ thuộc giấy phép của ai, dễ giải thích.
- **c.** Tự tinh chỉnh mô hình trên dữ liệu của nhóm: sở hữu hoàn toàn, nhưng tốn thời gian và cần GPU.
- **d.** Mô hình PII đa ngôn ngữ của OpenMed: 2,8 GB, dữ liệu huấn luyện vướng giấy phép riêng.
- **e.** Chỉ dùng GLiNER.

**Đề xuất: a + b ở CK07**, c để GĐ7 (NCKH); vẫn có thể gửi tin hỏi NlpHUST nhưng không chờ.

---

### C6. Xác nhận Q1, Q2, Q3, Q11 (đã có code theo đề xuất)

Bốn mục này đã được làm theo đề xuất từ trước. Nếu nhóm đồng ý thì chỉ cần ghi `ok`; muốn khác thì phải sửa code.

| Mục | Đã làm |
|---|---|
| Q1 | Chuẩn hóa NFC ngay khi nhận; `/api/scan` trả thêm văn bản đã chuẩn hóa; thực thể lệch hoặc chồng lấn thì từ chối (HTTP 422) |
| Q2 | CCCD kiểm tra mã tỉnh, chữ số thế kỷ, năm sinh không ở tương lai. **Còn 29 mã tỉnh cần đối chiếu với phụ lục Thông tư 07/2016/TT-BCA**: cần giao một người (đề xuất TV1) |
| Q3 | Hai loại regex trùng nhau thì loại có từ khóa ngữ cảnh thắng; không có thì theo thứ tự EMAIL > CCCD > SO_THE > SDT > MST |
| Q11 | Ghim `fastapi==0.115.14` và toàn bộ thư viện trong `constraints.txt`; Dockerfile cài theo đó |

**Đề xuất:** ok cả bốn, giao TV1 đối chiếu 29 mã tỉnh trước 10/12.

---

### C7. Ngày Bản Beta

**Bối cảnh.** Báo cáo (Bảng 6.1) để Beta xong ngày 23/12, còn README ghi 27/12.

| | Phương án | Ưu điểm | Nhược điểm |
|---|---|---|---|
| **a** | 23/12 là hạn code các việc GĐ4; 27/12 gắn tag Beta sau khi sửa lỗi tích hợp | Khớp cả hai tài liệu; có 4 ngày đệm sửa lỗi | Phải giải thích hai mốc |
| b | Beta là 23/12 | Bám báo cáo | Không có thời gian đệm, lỗi tích hợp dồn sang GĐ5 |
| c | Beta là 27/12 | Thoải mái thời gian | GĐ5 (24–31/12) chỉ còn 4 ngày cho tiện ích Chrome và thực nghiệm |

**Đề xuất: a**, sửa README cho khớp.

---

### C8. Phân công 6 ngày tới Vòng Loại (07–12/12)

**Bối cảnh.** Còn 8 việc GĐ2 (VL11–VL18) và 3 việc GĐ3 (VL19–VL21). Riêng **VL03 (10 tài liệu mẫu có gán nhãn) đang chặn VL19 (đo chỉ số)**: không có nó thì hồ sơ Vòng Loại không có số liệu. Nếu trễ, Bảng 6.3 cho phép cắt bớt: chỉ giữ văn bản + .docx, bỏ mã hóa và phân quyền đầy đủ.

| | Phương án | Ưu điểm | Nhược điểm |
|---|---|---|---|
| **a** | Claude làm phần backend: **VL15** (đăng nhập theo Q5) → VL13 (chính sách) → VL18 (Docker chạy không cần mạng); TV2 duyệt và nắm phần này. TV1: VL14 (.docx), VL19 (đo chỉ số), đối chiếu mã tỉnh. TV3: **VL03 trước**, rồi VL06, VL11, VL16, VL17 | Đúng đường găng: web của TV3 cần API đăng nhập ngay; TV2 có thời gian tập trung vào tích hợp VL12 | TV2 phải đọc kỹ code Claude viết để còn vấn đáp |
| b | Claude làm phần engine và đo: VL14, VL19 | Phần engine Claude đã nắm từ GĐ1 | VL15 vẫn chưa có người, web bị chặn |
| c | Claude chỉ duyệt code và hỗ trợ, thành viên tự viết | Thành viên nắm code tốt nhất; an toàn nếu quy định dùng AI chặt (C2) | Khó kịp 8 việc trong 6 ngày |

Áp dụng cho mọi phương án: mỗi việc có "người thứ hai nắm được" (Bảng 6.3); mỗi PR của Claude phải có một thành viên duyệt và giải thích được.

**Đề xuất: a**, điều chỉnh lại nếu kết quả hỏi GV ở C2 có giới hạn.

---

### C9. Commit và push phần đang chờ

Đang có thay đổi chưa commit trên nhánh `feat/VL07-VL09-gd1`, toàn bộ test qua (engine 47, backend 12):
- Q5 đã chốt (tài liệu); sửa **L1** (lỗi 422 làm lộ dữ liệu đã gửi) và **L2** (cổng API, CSDL chỉ nghe 127.0.0.1).
- Vòng lặp kiểm thử: `scripts/kiem_thu.sh`, git pre-commit, GitHub Actions.
- Phương án Q13, tài liệu này, cập nhật `docs/tai-nguyen.md` và nhật ký thay đổi.

**Đề xuất: có.** Commit thành vài commit theo từng phần, push lên `feat/VL07-VL09-gd1`.
