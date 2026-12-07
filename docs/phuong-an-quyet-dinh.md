# Phương án lựa chọn trước Giai đoạn 1

Tài liệu gom mọi điểm cần quyết định trước khi bắt đầu GĐ1. Mỗi mục có các phương án, ưu/nhược điểm và một đề xuất.
Soạn ngày 05/12/2026. **Đã chốt ngày 05/12/2026** (xem Phần D); Q5 chốt ngày 06/12; M7 để sau. Kết quả chốt sẽ được chép vào cột **Quyết định** của bảng Q1–Q12 trong [ke-hoach-trien-khai.md](ke-hoach-trien-khai.md).

> **Các điểm còn mở (đợt 2, từ 06/12) đã gom vào [phuong-an-can-chot-dot-2.md](phuong-an-can-chot-dot-2.md).**

**Cách trả lời:** nhắn theo mã, ví dụ `A1: a, A2: a+b, Q4: b, ..., M1: a`. Mục nào đồng ý với đề xuất thì ghi `ok`, hoặc ghi "theo đề xuất hết".

Các phần:
- **Phần A:** 3 câu hỏi để bắt đầu GĐ1
- **Phần B:** các quyết định kỹ thuật Q4–Q10, và Q13 (thay mô hình NlpHUST, thêm ngày 06/12, **chưa chốt**)
- **Phần C:** thuật toán mã hóa cho từng chỗ cần bảo vệ (M1–M7)
- **Phần D:** bảng tóm tắt để điền

---

## Phần A. Bắt đầu Giai đoạn 1 như thế nào

### A1. Xử lý các quyết định chưa chốt

| | Phương án | Ưu điểm | Nhược điểm |
|---|---|---|---|
| **a** | Làm theo đề xuất ở Phần B, ghi rõ "tạm chốt" để nhóm duyệt qua PR | Không ai phải chờ; kịp hạn 08/12 | Nếu nhóm đổi ý thì sửa lại một phần code |
| b | Chỉ làm phần không phụ thuộc quyết định (regex, GLiNER) | Không làm thừa | CSDL, đăng nhập, web bị dồn sang 09–10/12, sát hạn MVP |
| c | Chờ cả nhóm họp chốt xong mới làm | Đúng quy trình nhất | Mất ít nhất một buổi; GĐ1 chỉ có 2 ngày |

**Đề xuất: a.** Các đề xuất ở Phần B đều sửa lại được trong vài giờ nếu nhóm đổi ý.

### A2. Claude làm những việc nào trong GĐ1 (chọn nhiều)

| | Việc | Thuộc phần của | Phụ thuộc quyết định |
|---|---|---|---|
| a | VL07 + VL09 + VL10: regex CCCD/CMND/STK, tích hợp GLiNER, nạp mô hình một lần | TV1 | Q4, Q10 |
| b | VL05: lược đồ PostgreSQL, migration, kết nối backend | TV2 | Q8, Q9 |
| c | VL06 + `/api/auth/login`: khởi tạo web, màn hình đăng nhập | TV3 + TV2 | Q5, Q6, M5, M6 |

**Đề xuất:** chọn **a**, cộng thêm việc nào mà thành viên phụ trách chưa bắt tay vào. Nên hỏi TV2, TV3 trước để tránh hai người cùng làm một việc.

### A3. Mô hình dùng cho VL09: xem Q10

---

## Phần B. Quyết định kỹ thuật Q4–Q10

Q1, Q2, Q3, Q11 đã có code theo đề xuất (PR `fix/VL07-loi-engine-gd1`), chỉ cần xác nhận. Q12 (thông tin đăng ký) do trưởng nhóm tự làm.

### Q4. Định dạng CCCD, CMND, số điện thoại bàn

| | Phương án | Ưu điểm | Nhược điểm |
|---|---|---|---|
| a | Chỉ CCCD 12 số viết liền (như hiện tại) | Ít nhận nhầm nhất | Bỏ sót cách viết `079 203 001 234` thường gặp trong hợp đồng |
| **b** | (a) + CCCD viết cách theo nhóm 3 hoặc 4 số, + CMND 9 số **chỉ khi có từ khóa** "CMND"/"chứng minh" ở trước | Bắt thêm các trường hợp thật mà không tăng nhận nhầm đáng kể | Thêm khoảng 2 giờ code và test |
| c | (b) + CMND 9 số không cần từ khóa | Bắt nhiều nhất | Dãy 9 số rất phổ biến (mã hàng, số tiền), nhận nhầm nhiều |
| d | (b) + số bàn `02x` 11 số | Đủ loại số điện thoại | Số bàn ít nhạy cảm hơn số di động; có thể để sau Vòng Loại |

**Đề xuất: b.** Số bàn (d) làm ở Chung kết nếu còn thời gian.

### Q5. Đăng nhập an toàn

*Viết lại ngày 06/12/2026, theo câu hỏi của bạn: "gửi tên đăng nhập và mật khẩu lên server có bảo mật không; hệ thống bảo mật thì bản thân nó phải bảo mật trước".*

**Trả lời ngắn.** Gửi mật khẩu lên server để kiểm tra là cách gần như mọi hệ thống đang làm, kể cả ngân hàng. Cách này an toàn khi đủ ba điều kiện:
1. Đường truyền được mã hóa (TLS).
2. Server chỉ lưu giá trị băm Argon2id và không bao giờ ghi mật khẩu ra đâu.
3. Có chống dò mật khẩu.

Kế hoạch hiện tại **chưa đủ điều kiện 1 cho Vòng Loại**, vì TLS để tới CK17 (M6). Đó mới là lỗ hổng thật. Gửi kiểu JSON hay kiểu biểu mẫu thì như nhau về bảo mật.

Khi kiểm tra, nhóm còn tìm thấy một lỗi có sẵn trong backend. Với dữ liệu sai định dạng, FastAPI trả lỗi 422 kèm nguyên giá trị đã gửi (trường `input`): mật khẩu, hoặc cả văn bản chứa dữ liệu cá nhân ở `/api/scan`. Lỗi được xử lý ở mục 5 của danh sách bắt buộc bên dưới.

**Các mối đe dọa với chức năng đăng nhập:**

| Mối đe dọa | Ví dụ | Chặn bằng |
|---|---|---|
| Nghe lén đường truyền | Bắt gói tin trong Wi-Fi nội bộ | TLS (Q5.2) |
| Lộ bảng Users | Bản sao CSDL bị lấy | Argon2id (M4); hoặc không có mật khẩu để lộ (Q5.1 c, d) |
| Dò mật khẩu qua màn hình đăng nhập | Thử hàng nghìn mật khẩu | Giới hạn số lần thử |
| Dò tên tài khoản | Thông báo lỗi hoặc thời gian phản hồi khác nhau giữa "sai tên" và "sai mật khẩu" | Thông báo chung, thời gian phản hồi như nhau |
| Lộ qua nhật ký, thông báo lỗi | Mật khẩu nằm trong log hoặc phản hồi 422 | Không ghi thân yêu cầu, lọc trường `input` |
| Đánh cắp vé đăng nhập | Mã độc trên trang đọc token | Nơi giữ vé (Q5.4), vé ngắn hạn |
| Lừa đảo (trang giả) | Người dùng nhập mật khẩu vào trang giả | Chỉ Passkey chặn được (Q5.1 d) |

#### Q5.1. Cách xác thực

| | Phương án | Ưu điểm | Nhược điểm |
|---|---|---|---|
| **a** | **Mật khẩu qua TLS, server băm Argon2id** | Chuẩn của ngành, ít việc nhất; đủ an toàn khi kèm danh sách bắt buộc bên dưới | Server thấy mật khẩu trong RAM lúc kiểm tra; không chống được trang giả |
| b | (a), cộng băm mật khẩu ngay ở trình duyệt trước khi gửi | Nghe có vẻ an toàn hơn | **Không khuyến nghị.** Giá trị băm trở thành "mật khẩu mới": kẻ nghe lén gửi lại nó là đăng nhập được. Không thêm gì khi đã có TLS, chỉ tạo cảm giác an toàn giả. Nêu ở đây để trả lời nếu Hội đồng hỏi |
| c | OPAQUE ([RFC 9807](https://www.rfc-editor.org/info/rfc9807), 07/2025) | Server **không bao giờ biết mật khẩu**, kể cả lúc đăng ký; lộ CSDL cũng khó dò ngược hơn | RFC loại Informational, chưa phải tiêu chuẩn chính thức; gói Python trên PyPI ít người dùng, chưa kiểm chứng; phải làm cả phía web. Quá sức trong thời gian thi: hợp với định hướng nghiên cứu |
| d | Passkey (WebAuthn/FIDO2): đăng nhập bằng vân tay, Windows Hello hoặc khóa USB | **Không có mật khẩu**; server chỉ lưu khóa công khai nên lộ CSDL không sao; **chống được trang giả**. Có thư viện `webauthn` 3.0.1 (Duo Labs). Chạy được trên localhost không cần HTTPS | Mỗi máy demo cần thiết bị xác thực; phải có cách khôi phục khi mất thiết bị; trong mạng LAN bắt buộc HTTPS; thêm khoảng 1–1,5 ngày |
| e | Đăng nhập một lần bằng tài khoản doanh nghiệp (LDAP/AD, OIDC) | Nhân viên không phải tạo mật khẩu mới; đúng cho thương mại hóa | Cần hệ thống danh bạ để thử; ngoài phạm vi cuộc thi |

**Đề xuất: a cho Vòng Loại, cộng d (Passkey) làm tùy chọn ở Chung kết.** Passkey là điểm demo mạnh, đúng tinh thần câu hỏi của bạn: hệ thống bảo vệ dữ liệu mà không cần mật khẩu. Đưa c và e vào mục định hướng.

#### Q5.2. Mã hóa đường truyền (đưa M6 lên sớm)

| | Phương án | Ưu điểm | Nhược điểm |
|---|---|---|---|
| **a** | Tới CK17 chỉ chạy trên một máy: backend và web **chỉ nghe ở 127.0.0.1**; bật Caddy TLS ở CK17 | Dữ liệu không rời khỏi máy nên không ai nghe lén được; không tốn thêm công | Không cho máy khác truy cập trước CK17. Cần sửa `docker-compose.yml`, vì hiện đang mở cổng ra mọi địa chỉ (`"8000:8000"`, `"5432:5432"`) |
| b | Bật Caddy TLS ngay từ VL18 (Docker, GĐ2) | Máy khác trong LAN truy cập an toàn ngay từ Vòng Loại | Thêm khoảng 2 giờ; mỗi máy truy cập phải cài chứng chỉ gốc của Caddy |

**Đề xuất: a**, kèm ràng buộc cứng là chưa có TLS thì không mở cổng ra ngoài. Nếu kịch bản Vòng Loại cần máy khác truy cập (ví dụ Hội đồng dùng máy riêng) thì chọn **b**.

#### Q5.3. Định dạng gửi lên (không ảnh hưởng bảo mật)

| | Phương án | Ưu điểm | Nhược điểm |
|---|---|---|---|
| a | JSON `{username, password}` | Quen thuộc với frontend | Nút "Authorize" của trang `/docs` không dùng được |
| **b** | Biểu mẫu chuẩn OAuth2 (`OAuth2PasswordRequestForm`) | Nút "Authorize" dùng được ngay, kiểm thử nhanh hơn | Web gửi bằng `URLSearchParams` (khác 1–2 dòng) |

Hai cách trả về cùng một dạng: `{access_token, token_type: "bearer", expires_in, user: {id, username, role, dept_id}}`. **Đề xuất: b.**

#### Q5.4. Nơi giữ vé đăng nhập (token) ở giao diện

| | Phương án | Bấm F5 tải lại trang | Khi trang bị chèn mã độc (XSS) |
|---|---|---|---|
| **a** | Biến trong bộ nhớ (React state) | Phải đăng nhập lại | An toàn nhất |
| b | `localStorage` | Vẫn đăng nhập, kể cả khi tắt trình duyệt | Mã độc đọc được |
| c | Cookie `httpOnly` | Vẫn đăng nhập | JavaScript không đọc được, nhưng phải chống CSRF; tiện ích Chrome (CK08) khó dùng chung |
| d | `sessionStorage` | Vẫn đăng nhập; đóng tab thì mất | Mã độc đọc được |

**Đề xuất: a.** Refresh token (cookie `httpOnly`) làm ở CK01.

#### Bắt buộc với mọi phương án (không cần chọn)

1. **TLS** khi dữ liệu rời khỏi máy (Q5.2); bật thêm HSTS khi đã có HTTPS.
2. **Argon2id** (M4). Với tài khoản không tồn tại, vẫn chạy kiểm tra trên một giá trị băm giả, để thời gian phản hồi như nhau và không dò được tên tài khoản.
3. **Thông báo lỗi chung:** "Tên đăng nhập hoặc mật khẩu không đúng", cho cả trường hợp tài khoản bị khóa.
4. **Giới hạn thử:** sai 5 lần trong 15 phút (tính theo tài khoản và theo địa chỉ IP) thì phải chờ, thời gian chờ tăng dần. Mỗi lần đăng nhập sai ghi một dòng nhật ký kiểm toán, không kèm mật khẩu.
5. **Không để lộ dữ liệu qua lỗi và log:** viết lại bộ xử lý lỗi 422 để bỏ trường `input` (áp dụng cho mọi API, kể cả `/api/scan`), và không ghi thân yêu cầu vào log.
6. **Độ dài mật khẩu:** tối thiểu 12 ký tự, tối đa 128 ký tự. Giới hạn trên để chặn kiểu gửi mật khẩu rất dài làm nghẽn Argon2. Không cắt ngắn mật khẩu một cách âm thầm.
7. Phản hồi đăng nhập có `Cache-Control: no-store`; CORS chỉ cho phép địa chỉ của web.
8. Vé hết hạn sau 30 phút, ký HS256 bằng khóa ít nhất 256 bit, chỉ chấp nhận đúng thuật toán đã chọn (M5).
9. Không có mật khẩu mặc định. Tài khoản quản trị đầu tiên tạo bằng lệnh, mật khẩu nhập tay hoặc sinh ngẫu nhiên.

**Cách trả lời:** ví dụ `Q5.1: a, Q5.2: a, Q5.3: b, Q5.4: a`, hoặc `Q5: ok` để theo đề xuất.

### Q6. Xác định chính sách khi quét

| | Phương án | Ưu điểm | Nhược điểm |
|---|---|---|---|
| a | Backend tự lấy chính sách đang bật của phòng ban, theo `dept_id` trong JWT | Nhân viên không thể "chọn" chính sách lỏng hơn | Quản trị viên không quét thử được chính sách nháp |
| b | Giao diện gửi `policy_id` | Linh hoạt | Nhân viên có thể gửi `policy_id` của phòng khác để né quy tắc |
| **c** | Mặc định như (a); riêng PolicyAdmin được gửi `policy_id` để quét thử | An toàn và vẫn thử được chính sách mới, đúng kịch bản demo phút 2–4 | Thêm một bước kiểm tra quyền |

**Đề xuất: c.**

### Q7. Mã loại của nhãn tùy biến

Hiện tại, nhãn "Mã dự án 2026" sinh ra mã `[MA_DU_AN_2026_1]`. Mẫu khôi phục không nhận ra mã này và cũng không báo cảnh báo.

| | Phương án | Ưu điểm | Nhược điểm |
|---|---|---|---|
| a | Sinh mã từ `label_vi`: bỏ dấu, viết hoa, bỏ chữ số → `MA_DU_AN` | Không phải sửa bộ khôi phục | Hai nhãn khác nhau có thể trùng mã ("Mã dự án 2025" và "Mã dự án 2026") |
| **b** | Cho phép chữ số trong mã (bắt đầu bằng chữ), sửa mẫu khôi phục thành `[A-Z][A-Z0-9_]*_\d+` | Mã giữ nguyên nghĩa; sửa một dòng | Cần test thêm trường hợp mã kết thúc bằng số |
| c | Mã trung tính theo số thứ tự nhãn: `[NHAN_3_1]` | Không lộ ý nghĩa nhãn cho công cụ AI | LLM khó hiểu ngữ cảnh, kết quả tóm tắt kém hơn |

**Đề xuất: b**, đồng thời kiểm tra trùng mã khi tạo nhãn.

### Q8. Vòng Loại lưu bảng ánh xạ ở đâu

| | Phương án | Ưu điểm | Nhược điểm |
|---|---|---|---|
| **a** | RAM của backend, chạy 1 worker (như bản khung) | Không có dữ liệu gốc nằm trên đĩa; không tốn công | Khởi động lại backend thì mất phiên; không chạy nhiều worker được |
| b | PostgreSQL, mã hóa ngay theo Phần C (đưa CK05 lên sớm) | Đúng thiết kế cuối; demo được "bản sao CSDL không đọc được" | Thêm khoảng 1 ngày, rơi vào tuần sát Vòng Loại |
| c | Redis có TTL | Tự hết hạn; chạy nhiều worker được | Thêm một dịch vụ cần vận hành; vẫn cần mã hóa |

**Không được** lưu dạng rõ vào PostgreSQL: trái với Mục 3.2 của báo cáo, mà Ban Tổ chức có quyền kiểm tra dữ liệu.

**Đề xuất: a cho Vòng Loại**, chuyển sang b ở CK05.

**Cập nhật 07/12 (Q14):** Vòng Loại theo hướng A, không khôi phục nên không có bảng ánh xạ. Q8 chỉ áp dụng lại khi bật khôi phục ở CK08. Xem [phuong-an-huong-a.md](phuong-an-huong-a.md).

### Q9. Công cụ CSDL

| | Phương án | Ưu điểm | Nhược điểm |
|---|---|---|---|
| **a** | SQLAlchemy 2 + Alembic | Phổ biến, nhiều tài liệu; migration tự sinh | Phải học cú pháp ORM |
| b | SQLModel (gộp SQLAlchemy và Pydantic) | Ít code lặp với schema API | Ít tài liệu hơn; vẫn cần Alembic |
| c | psycopg + tệp SQL thuần | Không phải học ORM | Tự viết migration, dễ sai khi nhiều người cùng sửa |

**Kiểu ID:** **UUID v4**, sinh bằng `gen_random_uuid()` có sẵn trong PostgreSQL 16. UUID v7 (sắp theo thời gian) chỉ có hàm dựng sẵn từ PostgreSQL 18 và Python 3.14.

**Bảng phản hồi bắt dư/bỏ sót:** để sang CK13 cho gọn GĐ1.

**Đề xuất: a, UUID v4, bảng phản hồi để CK13.**

### Q10. Mô hình cho VL09

| | Phương án | Ưu điểm | Nhược điểm |
|---|---|---|---|
| **a** | `gliner_multi-v2.1`, viết sau một giao diện chung để thay hoặc thêm mô hình sau VL01 | Giấy phép rõ (Apache 2.0); có nhãn tùy biến; chạy thử tốt | Địa chỉ dài bị cắt (chạy thử sót "TP. Hồ Chí Minh") |
| b | (a) + `NlpHUST/ner-vietnamese-electra-base` ngay từ đầu | Bắt đủ địa chỉ, nhanh (0,06 s) | Giấy phép chưa rõ; tốn thêm khoảng 0,5 GB RAM |
| c | `gliner_multi_pii-v1` | Điểm tin cậy cao hơn | Chạy thử bỏ sót toàn bộ địa chỉ; chỉ có tệp .bin |

**Đề xuất: a.** Ghép NlpHUST ở CK07, sau khi hỏi rõ giấy phép và có số đo VL01 trên 10 tài liệu.

### Q14. Hướng sản phẩm: có khôi phục giá trị gốc không (chốt 07/12)

Trưởng nhóm chốt **hướng A**: ViGuard che tài liệu và xuất bản che; người dùng tự mang bản che đi. Không khôi phục, nên ViGuard không giữ giá trị gốc sau khi che. Tiện ích Chrome và khôi phục câu trả lời của AI (CK08, CK11) là hướng phát triển ở Chung kết. Chi tiết, ảnh hưởng và các điểm con H1–H3: [phuong-an-huong-a.md](phuong-an-huong-a.md).

### Q13. Thay mô hình NlpHUST (thêm ngày 06/12)

**Vấn đề.** `NlpHUST/ner-vietnamese-electra-base` không ghi giấy phép (không có thẻ license, không có tệp LICENSE; kiểm tra lại ngày 06/12). Không ghi giấy phép nghĩa là tác giả giữ mọi quyền, nên muốn dùng phải xin, mà chờ trả lời thì mất thời gian và có thể không có hồi âm. Vòng Loại không bị ảnh hưởng (chỉ dùng GLiNER, Q10 = a); câu hỏi là CK07 dùng gì để tăng Recall cho họ tên, địa chỉ, tổ chức.

**Chạy thử ngày 06/12** trên 6 câu (hợp đồng, địa chỉ, ngân hàng, văn bản không dấu), cùng máy, CPU:

| Câu | NlpHUST (không rõ giấy phép) | underthesea (Apache 2.0) |
|---|---|---|
| Công ty, người đại diện | Đúng cả hai | Đúng cả hai |
| Địa chỉ 4 cấp có "TP. Hồ Chí Minh" | Đúng 4 đoạn | Đúng, nhưng vỡ thành mảnh ("số 12", "TP", ". Hồ Chí Minh") |
| Họ tên + địa chỉ xã/huyện/tỉnh | Đúng hết | Đúng hết |
| "Ngân hàng Vietcombank chi nhánh Hà Nội" | Đúng | Vỡ mảnh ("Ng" + "ân hàng Vietcombank"), bắt nhầm "nhánh" |
| Hai người + một tập đoàn | Đúng hết | Đúng hết |
| Không dấu: "nguyen van binh ... ha noi" | Đúng cả hai | Vỡ mảnh tên, sót "ha noi" |
| Nạp / suy luận | 0,6 s / 0,06 s mỗi câu | 0,3 s / 0,06 s mỗi câu |

Phần lớn lỗi của underthesea là **vỡ mảnh do tách từ con**, sửa được bằng cách ghép các đoạn liền kề cùng nhãn (VL09 đã có bước ghép địa chỉ). Lỗi thật sự còn lại là văn bản không dấu.

| | Phương án | Ưu điểm | Nhược điểm |
|---|---|---|---|
| **a** | Mô hình NER của **underthesea** (`undertheseanlp/vietnamese-ner-v1.4.0a2`, Apache 2.0) thay chỗ NlpHUST, ghép với GLiNER | Giấy phép rõ cho cả thư viện và mô hình, dùng được cả khi thương mại hóa; chất lượng gần NlpHUST; 0,46 GB, nhanh như NlpHUST; cùng 3 nhãn PER/LOC/ORG | Cần bước ghép mảnh; yếu với văn bản không dấu; thẻ mô hình không nói dữ liệu huấn luyện (nhiều khả năng VLSP 2016, loại dữ liệu thường chỉ cho nghiên cứu), nên trước khi thương mại hóa vẫn nên hỏi lại; chỉ có tệp `.bin` (transformers 5 nạp với `weights_only=True`, không chạy mã pickle) |
| **b** | **Luật + từ điển**, không thêm mô hình: danh sách họ người Việt, danh xưng (ông, bà, anh, chị), danh mục hành chính 2025, hậu tố tổ chức (Công ty TNHH, Ngân hàng, Tập đoàn...) | Không phụ thuộc giấy phép của ai; dễ giải thích với giám khảo; rất nhanh; dữ liệu đã có sẵn trong thư mục tài nguyên | Tốn công viết luật; bỏ sót tên không theo mẫu; dễ bắt dư (họ "Lê", "Hồ" cũng là từ thường) |
| c | **Tự tinh chỉnh** mô hình trên dữ liệu của nhóm: nền `NlpHUST/electra-base-vn` (bản chưa tinh chỉnh, Apache 2.0) hoặc `xlm-roberta-base` (MIT); dữ liệu sinh bằng Faker vi_VN + mẫu câu (CK04) và tài liệu tay | Nhóm sở hữu hoàn toàn mô hình; đúng loại văn bản doanh nghiệp; điểm cộng cho NCKH | Tốn thời gian và cần GPU; dữ liệu tổng hợp dễ làm mô hình học vẹt mẫu câu; kế hoạch hiện để tùy chọn hoặc GĐ7 |
| d | `OpenMed/privacy-filter-multilingual-v2` (Apache 2.0, có tiếng Việt, 54 loại PII) | Bắt cả họ tên, địa chỉ, tổ chức và nhiều loại PII khác | 2,8 GB; dữ liệu huấn luyện của ai4privacy dùng giấy phép riêng ("other"), lại vướng giấy phép; thẻ mô hình tự nhận chất lượng không đều giữa các ngôn ngữ; chưa chạy thử |
| e | Chỉ dùng GLiNER + hậu xử lý hiện có, không thêm mô hình thứ hai | Không thêm gì | Địa chỉ dài và tên không dấu vẫn yếu |

**Không nên dùng** vì vướng giấy phép: `vinai/phobert-base-v2` (AGPL-3.0, khác với `phobert-base` là MIT), VnCoreNLP (repo không khai báo giấy phép), các mô hình NER tiếng Việt khác trên Hugging Face không gắn thẻ giấy phép.

**Đề xuất: a + b ở CK07**, giữ c cho GĐ7 (NCKH). Vẫn có thể gửi một tin hỏi tác giả NlpHUST cho đủ thủ tục, nhưng không chờ. Nếu số đo VL19 cho thấy Recall địa chỉ thấp thì có thể đưa (a) lên sớm, vì chỉ là thêm một mô hình sau giao diện `NerModel` đã có.

---

## Phần C. Thuật toán mã hóa

### Bài toán cần bảo vệ những gì

| Mã | Chỗ cần bảo vệ | Mối đe dọa chính | Việc |
|---|---|---|---|
| M1 | Bảng ánh xạ (mã giữ chỗ → giá trị gốc) | Lộ bản sao CSDL; có người sửa hoặc tráo bản ghi | CK05 |
| M2 | Khóa mã hóa và cơ chế tự hủy | Lộ khóa; dữ liệu còn trong bản sao lưu sau khi "tự hủy" | CK05 |
| M3 | Nhật ký kiểm toán | Quản trị viên CSDL sửa, xóa, rồi tính lại chuỗi băm | CK09 |
| M4 | Mật khẩu người dùng | Lộ bảng Users, bị dò mật khẩu ngoại tuyến | VL15 |
| M5 | Token đăng nhập (JWT) | Giả mạo token, nâng quyền | VL15, CK01 |
| M6 | Đường truyền trong mạng nội bộ | Nghe lén trong LAN | CK17 |
| M7 | (Nâng cao) Sinh dữ liệu giả có thể khôi phục | Muốn bỏ bớt bảng ánh xạ cho dữ liệu có cấu trúc | CK12, tùy chọn |

**Theo Q14 (07/12):** M1, M2 và M7 chỉ cần khi bật khôi phục (CK08, CK11). Vòng Loại không có bảng ánh xạ. Các phương án đã chốt giữ nguyên để dùng khi đó.

**Nguyên tắc chung:** chỉ dùng thuật toán chuẩn qua thư viện `cryptography` hoặc thư viện chuyên dụng. Không tự thiết kế thuật toán.

### M1. Mã hóa bảng ánh xạ

Cần mã hóa **có xác thực** (AEAD): vừa giữ bí mật, vừa phát hiện bị sửa.

| | Thuật toán | Ưu điểm | Nhược điểm | Có trong `cryptography`? |
|---|---|---|---|---|
| **a** | **AES-256-GCM** (NIST SP 800-38D), báo cáo đang chọn | Chuẩn NIST, phổ biến nhất; CPU có tăng tốc AES-NI nên rất nhanh | Dùng lại nonce với cùng khóa là mất an toàn nghiêm trọng; nonce ngẫu nhiên 96 bit chỉ an toàn tới khoảng 2³² lần mã hóa trên mỗi khóa | Có (`AESGCM`) |
| b | ChaCha20-Poly1305 (RFC 8439) | Nhanh cả trên máy không có AES-NI; khó cài đặt sai hơn | Cùng giới hạn nonce 96 bit như GCM | Có |
| c | AES-256-GCM-SIV (RFC 8452) | **Chống dùng lại nonce**: lỡ trùng nonce chỉ lộ việc hai bản rõ giống nhau, không mất khóa | Chậm hơn GCM một chút; ít phổ biến hơn | Có (`AESGCMSIV`; đã chạy thử với cryptography 50.0.2) |
| d | XChaCha20-Poly1305 | Nonce 192 bit, sinh ngẫu nhiên thoải mái | Không có trong `cryptography`, phải thêm PyNaCl (libsodium) | Không |
| e | AES-SIV (RFC 5297), xác định | Cùng đầu vào cho cùng bản mã, tra cứu được | Lộ việc hai giá trị giống nhau; không cần cho bài toán này | Có |

**Hai chi tiết quan trọng, đúng cho mọi phương án:**
1. **Dữ liệu liên kết (AAD) = `session_id` + `placeholder`.** Nếu không có, kẻ có quyền ghi CSDL có thể tráo bản mã giữa các phiên hoặc các mã mà vẫn giải mã thành công. Có AAD thì việc tráo bị phát hiện ngay.
2. **Mỗi phiên dùng một khóa riêng** (xem M2). Mỗi khóa chỉ mã hóa vài chục giá trị, nên giới hạn nonce của GCM không bao giờ chạm tới.

**Đề xuất: a (AES-256-GCM)** kèm AAD và khóa riêng cho từng phiên. Giữ đúng báo cáo, chuẩn NIST, dễ trình bày trước Hội đồng. Nếu muốn thêm một lớp an toàn khi lỡ code sai nonce thì chọn **c (AES-GCM-SIV)**; đổi chỉ mất một dòng.

### M2. Quản lý khóa và tự hủy

| | Phương án | Cách làm | Ưu điểm | Nhược điểm |
|---|---|---|---|---|
| a | Một khóa chính (KEK) mã hóa trực tiếp mọi bản ghi | `AESGCM(KEK)` | Đơn giản nhất | Không xoay khóa được; xóa bản ghi xong thì bản sao lưu cũ vẫn giải mã được |
| b | Sinh khóa phiên từ KEK bằng HKDF (RFC 5869) | `DEK = HKDF(KEK, salt=session_id)` | Không phải lưu khóa phiên | Tự hủy không thật sự: còn KEK và bản sao lưu là sinh lại được DEK |
| **c** | **Mã hóa phong bì (envelope)**: mỗi phiên một khóa ngẫu nhiên (DEK), DEK được bọc bằng KEK rồi lưu cùng phiên | Bọc bằng AES Key Wrap (RFC 3394/5649) hoặc AES-GCM | **Xóa DEK là dữ liệu mất vĩnh viễn**, kể cả trong bản sao lưu (crypto-shredding); xoay KEK chỉ cần bọc lại các DEK; giống mô hình của AWS KMS, Google Cloud KMS | Thêm một cột và khoảng 20 dòng code |
| d | Dịch vụ quản lý khóa (HashiCorp Vault Transit, HSM) | KEK không bao giờ rời khỏi dịch vụ | An toàn nhất; giải quyết hạn chế ở Mục 5.4 của báo cáo | Thêm dịch vụ cần vận hành; quá sức trong thời gian cuộc thi |

Lưu thêm `key_id` của KEK trong mỗi bản ghi để xoay khóa sau này.

**Đề xuất: c (envelope, bọc DEK bằng AES Key Wrap).** Đây là cách duy nhất làm cho việc "tự hủy sau 24 giờ" đúng nghĩa: xóa DEK là bản mã còn sót trong bản sao lưu cũng không đọc được nữa. Đây cũng là điểm tốt để trình bày khi vấn đáp. Phương án d để vào định hướng thương mại hóa.

### M3. Nhật ký kiểm toán chống sửa đổi

| | Phương án | Công thức | Ưu điểm | Nhược điểm |
|---|---|---|---|---|
| a | Chuỗi băm SHA-256, báo cáo đang chọn | `h_i = SHA256(h_{i-1} ‖ r_i)` | Đơn giản | **Quản trị viên CSDL tính lại được cả chuỗi** sau khi sửa (hạn chế báo cáo đã tự nêu ở Mục 5.4) |
| **b** | **Chuỗi HMAC-SHA256** với khóa riêng nằm ngoài CSDL | `h_i = HMAC(K_audit, h_{i-1} ‖ r_i)` | Không có khóa thì không tính lại được chuỗi, khắc phục đúng hạn chế ở Mục 5.4; chi phí như (a) | Phải quản lý thêm một khóa (để cùng chỗ với KEK) |
| c | (b) + định kỳ ký "điểm neo" bằng Ed25519 và xuất ra ngoài (tệp, email) | Ký `h_mới_nhất` mỗi ngày | Phát hiện được cả khi kẻ tấn công có `K_audit` | Thêm việc định kỳ; để sau cuộc thi |
| d | BLAKE2b/BLAKE3 thay SHA-256 | | Nhanh hơn | Tốc độ không phải vấn đề ở đây; SHA-256 dễ giải thích hơn |

**Đề xuất: b (chuỗi HMAC-SHA256).** Chỉ khác (a) một dòng code nhưng khắc phục được một hạn chế báo cáo đã tự nêu. Nếu chọn b thì cập nhật công thức (3.5) và Mục 5.4 trong báo cáo.

### M4. Lưu mật khẩu

| | Thuật toán | Tham số khuyến nghị (OWASP) | Ưu điểm | Nhược điểm |
|---|---|---|---|---|
| **a** | **Argon2id** (RFC 9106), thư viện `argon2-cffi` | Bộ nhớ 19 MiB, 2 vòng, song song 1 (mức tối thiểu) | Lựa chọn số một của OWASP; tốn bộ nhớ nên GPU khó dò | Thêm một thư viện |
| b | bcrypt | cost ≥ 10 | Phổ biến, đã có trong `constraints.txt` (đã thử: passlib 1.9.6 + bcrypt 5.1.0 băm mật khẩu bình thường được) | Giới hạn 72 byte: bcrypt 5 báo `ValueError` với mật khẩu dài hơn, phải tự chặn ở API. Mật khẩu tiếng Việt có dấu tốn 2–3 byte mỗi ký tự nên chạm giới hạn sớm hơn |
| c | scrypt | N = 2¹⁷, r = 8, p = 1 | Có sẵn trong `hashlib` | Tham số khó chỉnh hơn |
| d | PBKDF2-HMAC-SHA256 | 600.000 vòng | Có sẵn; đạt chuẩn FIPS | Yếu nhất trước GPU |

**Đề xuất: a (Argon2id qua `argon2-cffi` 25.1.0)**, bỏ passlib và bcrypt khỏi `constraints.txt`.

### M5. Ký token đăng nhập (JWT)

| | Thuật toán | Ưu điểm | Nhược điểm |
|---|---|---|---|
| **a** | **HS256** (HMAC-SHA256, khóa bí mật chung) | Đơn giản; đủ dùng khi chỉ backend phát và kiểm tra token | Ai có khóa đều tạo được token; khóa phải dài ít nhất 256 bit |
| b | EdDSA (Ed25519) | Chỉ backend giữ khóa riêng; dịch vụ khác kiểm tra bằng khóa công khai; chữ ký ngắn | Quản lý cặp khóa; chỉ cần khi có nhiều dịch vụ |
| c | RS256 (RSA) | Phổ biến trong hệ thống doanh nghiệp | Khóa và chữ ký lớn, chậm hơn EdDSA |

Áp dụng cho mọi phương án: thời hạn access token ngắn (30 phút, như `.env.example`), kiểm tra `exp`, và khi giải mã **chỉ chấp nhận đúng thuật toán đã chọn** (`algorithms=["HS256"]`) để chặn kiểu tấn công `alg: none`.

**Đề xuất: a (HS256).** Chuyển sang b nếu sau này tách thêm dịch vụ.

### M6. Đường truyền nội bộ

| | Phương án | Ưu điểm | Nhược điểm |
|---|---|---|---|
| **a** | Caddy làm reverse proxy với CA nội bộ, TLS 1.3 | Tự cấp chứng chỉ, tự gia hạn; cấu hình vài dòng | Mỗi máy cần cài chứng chỉ gốc của CA nội bộ một lần |
| b | Chứng chỉ tự ký, cấu hình tay bằng nginx | Quen thuộc | Trình duyệt cảnh báo; tự gia hạn bằng tay |
| c | HTTP thuần trong LAN | Không tốn công | Nghe lén được; tiện ích Chrome gọi HTTP có thể bị chặn |

**Đề xuất: a** ở CK17. Vòng Loại chạy trên một máy (localhost) nên chưa cần.

### M7. (Nâng cao, tùy chọn) Sinh dữ liệu giả có thể khôi phục

Báo cáo đang dùng bảng ánh xạ cho mọi thực thể. Có hai kỹ thuật giúp bỏ bớt bảng ánh xạ hoặc giữ mã ổn định giữa các phiên:

| | Kỹ thuật | Cách làm | Ưu điểm | Nhược điểm |
|---|---|---|---|---|
| a | Không dùng, giữ bảng ánh xạ (như báo cáo) | | Đơn giản; mỗi phiên một bộ mã, công cụ AI không liên kết được các phiên | Cùng một người ở hai phiên nhận hai mã khác nhau |
| b | Mã giả danh bằng HMAC | `mã = HMAC(K, giá trị đã chuẩn hóa)` cắt ngắn | Cùng một người luôn cùng một mã, kể cả khác phiên | **Công cụ AI liên kết được các phiên** (theo dõi một người qua nhiều lần hỏi), thêm rủi ro riêng tư |
| c | Mã hóa giữ định dạng (FPE), FF1 theo NIST SP 800-38G | Mã hóa số CCCD 12 số thành một số 12 số khác, giải mã bằng khóa | Dữ liệu giả đúng định dạng mà không cần bảng ánh xạ cho số có cấu trúc | Cũng liên kết được như (b); ít thư viện Python được bảo trì; FF3/FF3-1 đã bị phát hiện điểm yếu nên chỉ được dùng FF1; số giả vẫn có thể trùng số của người thật |

**Đề xuất: a.** b và c đáng nêu trong định hướng nghiên cứu, nhưng tăng rủi ro liên kết dữ liệu và khó giải thích trong thời gian thi.

---

## Phần D. Bảng tóm tắt để điền

| Mã | Câu hỏi | Đề xuất | Quyết định |
|---|---|---|---|
| A1 | Xử lý quyết định chưa chốt | a: làm theo đề xuất, nhóm duyệt qua PR | **b**: chỉ làm phần đã có quyết định; Q5 và M7 chưa làm |
| A2 | Claude làm việc nào | a (engine) + việc chưa có người làm | **a + b**: VL07, VL09, VL10 và VL05 |
| Q4 | Định dạng CCCD/CMND | b: thêm viết cách, CMND khi có từ khóa | **b**, thêm thuật toán bổ sung (xem nhật ký thay đổi) |
| Q5 | Đăng nhập an toàn (viết lại 06/12) | Q5.1 a (+ Passkey ở CK), Q5.2 a, Q5.3 b, Q5.4 a | **ok** (06/12): theo đề xuất |
| Q6 | Chọn chính sách | c: theo JWT, PolicyAdmin được quét thử | **c** |
| Q7 | Mã nhãn tùy biến | b: cho phép chữ số, sửa mẫu khôi phục | **b** |
| Q8 | Lưu ánh xạ ở Vòng Loại | a: RAM, 1 worker | **a** |
| Q9 | CSDL | a: SQLAlchemy + Alembic, UUID v4 | **a** |
| Q10 | Mô hình VL09 | a: gliner_multi-v2.1 sau giao diện chung | **a** |
| Q13 | Thay NlpHUST (thêm 06/12) | a + b: NER của underthesea + luật/từ điển ở CK07; c để GĐ7 | |
| Q14 | Hướng sản phẩm (thêm 07/12) | | **A**: che một chiều, không khôi phục ở Vòng Loại; H1 a, H2 a, H3 a (07/12) |
| M1 | Mã hóa ánh xạ | AES-256-GCM + AAD (hoặc AES-GCM-SIV) | **a**: AES-256-GCM + AAD |
| M2 | Quản lý khóa | c: envelope, AES Key Wrap, xóa DEK khi hết hạn | **c** |
| M3 | Nhật ký | b: chuỗi HMAC-SHA256 | **b** |
| M4 | Mật khẩu | a: Argon2id | **a** |
| M5 | JWT | a: HS256, 30 phút | **a** |
| M6 | Đường truyền | a: Caddy TLS 1.3 (CK17) | **a** |
| M7 | Dữ liệu giả khôi phục được | a: không dùng | **Để sau** |

Nếu chọn M3 = b, cần sửa trong báo cáo: công thức (3.5) và Mục 5.4. Nếu chọn M2 = c thì nên bổ sung câu "xóa khóa phiên khi hết hạn" vào Mục 3.6.
