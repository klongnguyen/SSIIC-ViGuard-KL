# -*- coding: utf-8 -*-
"""Sinh sơ đồ kiến trúc và luồng người dùng ViGuard (tọa độ tính sẵn, khớp công thức mũi tên).

5 sơ đồ hiện trạng mã (Main, Pipeline, UserFlow, AdminFlow, Simple) và 5 sơ đồ kiến trúc nhận diện lai Q17 đã chốt
11/12/2026, chưa triển khai (LaiMain, LaiPipeline, LaiFusion, LaiUserFlow, LaiSimple).

Dùng: python scripts/ve_so_do.py [thư_mục_ra]   (mặc định docs/so-do)
  - <thư_mục_ra>/html/*.html: bản HTML tĩnh (chụp ra PNG bằng Edge/Chrome không giao diện)
  - <thư_mục_ra>/canvas/project/*.dc.html + canvas.json: bản đăng lên canvas claude.ai (Design)
Sơ đồ chỉ dựng từ mã nguồn, không chứa tài liệu thật."""
import html, math, os, sys, json

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "so-do")
CANVAS = os.path.join(OUT, "canvas")
os.makedirs(os.path.join(CANVAS, "project"), exist_ok=True)
os.makedirs(os.path.join(OUT, "html"), exist_ok=True)

C = {
    "user": ("#e9f0fb", "#8fb0e6", "#1f4e9e"),
    "human": ("#ffffff", "#8fb0e6", "#1f4e9e"),
    "web": ("#e3f3f0", "#7cc0b4", "#12665a"),
    "api": ("#fdf0e2", "#e5a566", "#9a4a05"),
    "eng": ("#efe9fa", "#b39ddb", "#5b3aa0"),
    "db": ("#e8edf2", "#8fa3b8", "#2f4a66"),
    "res": ("#fbf3d4", "#d4b44a", "#7a5b00"),
    "dev": ("#f3f3f1", "#a9a69c", "#4d5056"),
    "fut": ("#ffffff", "#a9a69c", "#4d5056"),
    "lai": ("#fdecef", "#e58a9c", "#a3283c"),   # mới/đổi vai trò theo kiến trúc lai Q17 (chốt 11/12, chưa làm)
}
INK, MUTE, ARROW = "#1f2328", "#4a4f55", "#5d6169"
WARN = []


def esc(s):
    return html.escape(s, quote=False)


class Board:
    def __init__(self, name, w, h, title, desc):
        self.name, self.w, self.h = name, w, h
        self.bands, self.arrows, self.cards, self.labels = [], [], [], []
        self.rects = []
        self.mid = 0
        self.title, self.desc = title, desc

    # ---- bands / labels -------------------------------------------------
    def band(self, x, y, w, h, fill, border, dashed=False, radius=14, width=1.5):
        st = "dashed" if dashed else "solid"
        self.bands.append(
            f'<div style="position: absolute; left: {x}px; top: {y}px; width: {w}px; height: {h}px; box-sizing: border-box; '
            f'background: {fill}; border: {width}px {st} {border}; border-radius: {radius}px"></div>')

    def text(self, x, y, s, size=12, weight=600, color="#55595f", spacing=0.6, nowrap=True, width=None, lh=None, align="left", upper=False):
        lh = lh or (size + 4)
        w = f"width: {width}px; " if width else ""
        nw = "white-space: nowrap; " if nowrap and not width else ""
        self.labels.append(
            f'<div style="position: absolute; left: {x}px; top: {y}px; {w}{nw}font-size: {size}px; line-height: {lh}px; '
            f'font-weight: {weight}; color: {color}; letter-spacing: {spacing}px; text-align: {align}">{esc(s)}</div>')

    def alabel(self, cx, y, s, width=None):
        width = width or int(len(s) * 7.4 + 8)
        left = int(cx - width / 2)
        self.labels.append(
            f'<div style="position: absolute; left: {left}px; top: {y}px; width: {width}px; text-align: center; '
            f'font-size: 13px; line-height: 16px; color: {MUTE}">{esc(s)}</div>')

    def vlabel(self, x, ymid, s, width=None):
        width = width or int(len(s) * 7.4 + 8)
        self.labels.append(
            f'<div style="position: absolute; left: {x + 12}px; top: {ymid - 8}px; width: {width}px; '
            f'font-size: 13px; line-height: 16px; color: {MUTE}">{esc(s)}</div>')

    # ---- cards ------------------------------------------------------------
    def card(self, x, y, w, h, kind, title, tech, desc, dashed=False, big=False):
        fill, border, tcol = C[kind]
        st = "dashed" if dashed or kind in ("dev", "fut") else "solid"
        tech = tech if isinstance(tech, list) else ([tech] if tech else [])
        desc = desc if isinstance(desc, list) else ([desc] if desc else [])
        inner = w - 27
        tl = max(1, math.ceil(len(title) * 7.9 / inner))
        need = 27 + tl * 20 + sum(max(1, math.ceil(len(t) * 6.9 / inner)) * 17 for t in tech) \
            + sum(max(1, math.ceil(len(d) * 6.3 / inner)) * 17 for d in desc)
        if need > h:
            WARN.append(f"[{self.name}] thẻ '{title}' cần ~{need}px, có {h}px")
        for (rx, ry, rw, rh, rt) in self.rects:
            if x < rx + rw + 8 and rx < x + w + 8 and y < ry + rh + 8 and ry < y + h + 8:
                WARN.append(f"[{self.name}] thẻ '{title}' chạm '{rt}'")
        self.rects.append((x, y, w, h, title))
        if x + w > self.w - 40 or y + h > self.h - 40:
            WARN.append(f"[{self.name}] thẻ '{title}' sát mép artboard")
        ts = f'<b style="font-size: 14px; line-height: 20px; color: {INK}">{esc(title)}</b>'
        if tech:
            ts += f'<br><span style="font-size: 12px; font-weight: 700; color: {tcol}">' + "<br>".join(esc(t) for t in tech) + "</span>"
        if desc:
            ts += f'<br><span style="font-size: 12px; font-weight: 400; color: {MUTE}">' + "<br>".join(esc(d) for d in desc) + "</span>"
        self.cards.append(
            f'<div style="position: absolute; left: {x}px; top: {y}px; width: {w}px; height: {h}px; box-sizing: border-box; '
            f'padding: 12px; display: flex; align-items: center; justify-content: flex-start; text-align: left; line-height: 17px; '
            f'background: {fill}; border: 1.5px {st} {border}; border-radius: 10px"><span>{ts}</span></div>')

    def tcard(self, x, y, w, h, kind, title, dashed=False, size=15):
        """Thẻ chỉ có tiêu đề, căn giữa (sơ đồ gọn, không chú thích chữ nhỏ)."""
        fill, border, _ = C[kind]
        st = "dashed" if dashed or kind in ("dev", "fut") else "solid"
        lines = max(1, math.ceil(len(title) * size * 0.58 / (w - 24)))
        if 24 + lines * (size + 5) > h:
            WARN.append(f"[{self.name}] thẻ '{title}' cần ~{24 + lines * (size + 5)}px, có {h}px")
        for (rx, ry, rw, rh, rt) in self.rects:
            if x < rx + rw + 8 and rx < x + w + 8 and y < ry + rh + 8 and ry < y + h + 8:
                WARN.append(f"[{self.name}] thẻ '{title}' chạm '{rt}'")
        self.rects.append((x, y, w, h, title))
        if x + w > self.w - 40 or y + h > self.h - 40:
            WARN.append(f"[{self.name}] thẻ '{title}' sát mép artboard")
        self.cards.append(
            f'<div style="position: absolute; left: {x}px; top: {y}px; width: {w}px; height: {h}px; box-sizing: border-box; '
            f'padding: 12px; display: flex; align-items: center; justify-content: center; text-align: center; '
            f'background: {fill}; border: 1.5px {st} {border}; border-radius: 10px">'
            f'<b style="font-size: {size}px; line-height: {size + 5}px; color: {INK}">{esc(title)}</b></div>')

    # ---- arrows -----------------------------------------------------------
    def _seg(self, x1, y1, x2, y2, head, label, dashed):
        dash = "; stroke-dasharray: 6 6" if dashed else ""
        col = ARROW
        if y1 == y2:  # horizontal
            right = x2 > x1
            left = x1 if right else x2
            n = abs(x2 - x1)
            top = y1 - 4
            if head:
                path = f"M 0 4 L {n - 4} 4" if right else f"M {n} 4 L 4 4"
            else:
                path = f"M 0 4 L {n} 4"
            w_, h_ = n, 8
        else:  # vertical
            down = y2 > y1
            top = y1 if down else y2
            n = abs(y2 - y1)
            left = x1 - 4
            if head:
                path = f"M 4 0 L 4 {n - 4}" if down else f"M 4 {n} L 4 4"
            else:
                path = f"M 4 0 L 4 {n}"
            w_, h_ = 8, n
        if x1 == x2:
            lx, ty = left, top
        else:
            lx, ty = left, top
        if y1 == y2:
            lx, ty = left, y1 - 4
        else:
            lx, ty = x1 - 4, top
        aria = f'role="img" aria-label="{html.escape(label, quote=True)}"' if (head and label) else 'aria-hidden="true"'
        defs = ""
        marker = ""
        if head:
            self.mid += 1
            mid = f"dc-arrow-head-filled-{self.mid}"
            defs = (f'<defs><marker id="{mid}" orient="auto" markerWidth="5" markerHeight="5" refX="2" refY="2" overflow="visible">'
                    f'<path d="M0 0 L4 2 L0 4 Z" fill="{col}" stroke="none" style="stroke: none; fill: {col}; fill: context-stroke"/></marker></defs>')
            marker = f' marker-end="url(#{mid})"'
        return (f'<svg {aria} width="{w_}" height="{h_}" viewBox="0 0 {w_} {h_}" preserveAspectRatio="none" '
                f'style="position: absolute; left: {lx}px; top: {ty}px; width: {w_}px; height: {h_}px; overflow: visible; fill: none; '
                f'stroke: {col}; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round{dash}">{defs}<path d="{path}"{marker}></path></svg>')

    def arrow(self, x1, y1, x2, y2, label, dashed=False):
        """Mũi tên thẳng: đuôi (x1,y1), mũi (x2,y2) — mũi cách mép thẻ đích 1px."""
        self.arrows.append(self._seg(x1, y1, x2, y2, True, label, dashed))

    def line(self, x1, y1, x2, y2, dashed=False):
        self.arrows.append(self._seg(x1, y1, x2, y2, False, "", dashed))

    def bent(self, pts, label, dashed=False):
        for i in range(len(pts) - 1):
            last = i == len(pts) - 2
            (a, b), (c, d) = pts[i], pts[i + 1]
            self.arrows.append(self._seg(a, b, c, d, last, label if last else "", dashed))

    # ---- legend -----------------------------------------------------------
    def legend(self, x, y, items, step=130):
        self.text(x, y, "MÀU THEO LỚP", 12, 600)
        cx = x
        for kind, name, wd in items:
            fill, border, _ = C[kind]
            st = "dashed" if kind in ("dev", "fut") else "solid"
            self.labels.append(
                f'<div style="position: absolute; left: {cx}px; top: {y + 26}px; width: 22px; height: 16px; box-sizing: border-box; '
                f'background: {fill}; border: 1.5px {st} {border}; border-radius: 4px"></div>')
            self.labels.append(
                f'<div style="position: absolute; left: {cx + 30}px; top: {y + 25}px; white-space: nowrap; font-size: 13px; line-height: 17px; color: {INK}">{esc(name)}</div>')
            cx += wd

    def render(self):
        head = (f'<h1 style="margin: 0; position: absolute; left: 64px; top: 56px; font-size: 36px; line-height: 44px; font-weight: 700; color: {INK}; letter-spacing: -0.5px">{esc(self.title)}</h1>'
                + (f'<div style="position: absolute; left: 64px; top: 108px; width: 1500px; font-size: 15px; line-height: 22px; color: {MUTE}">{esc(self.desc)}</div>' if self.desc else ""))
        body = "\n".join(self.bands + self.arrows + self.cards + [head] + self.labels)
        return f'''<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<title>{esc(self.title)}</title>
<script src="./support.js"></script>
</head>
<body>
<x-dc>
<helmet>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&amp;display=swap" rel="stylesheet">
<style>
body{{margin:0}}
</style>
</helmet>
<div style="position: relative; width: {self.w}px; height: {self.h}px; background: #f7f6f2; font-family: Inter, system-ui, -apple-system, 'Segoe UI', sans-serif; color: {INK}">
{body}
</div>
</x-dc>
<script type="text/x-dc" data-dc-script data-props='{{"$preview":{{"width":{self.w},"height":{self.h}}}}}'>
class Component extends DCLogic {{
  renderVals() {{
    return {{}};
  }}
}}
</script>
</body>
</html>
'''

    def save(self):
        page = self.render()
        with open(os.path.join(CANVAS, "project", self.name), "w", encoding="utf-8", newline="\n") as f:
            f.write(page)
        plain = (page.replace('<script src="./support.js"></script>\n', "").replace("<x-dc>", "").replace("</x-dc>", "")
                 .replace("<helmet>", "").replace("</helmet>", ""))
        plain = plain[:plain.index('<script type="text/x-dc"')] + "</body>\n</html>\n"
        with open(os.path.join(OUT, "html", self.name.replace(".dc.html", ".html")), "w", encoding="utf-8", newline="\n") as f:
            f.write(plain)


LEG = [("user", "Trình duyệt", 130), ("web", "nginx", 100), ("api", "API", 80), ("eng", "Engine", 100), ("db", "CSDL", 90), ("res", "Tài nguyên ngoài", 170)]

# =====================================================================
# 1. KIẾN TRÚC HỆ THỐNG
# =====================================================================
m = Board("Main.dc.html", 2012, 1620, "Kiến trúc hệ thống ViGuard · hiện trạng mã",
          "Che dữ liệu cá nhân tiếng Việt (PII) và bí mật doanh nghiệp trong tài liệu, xuất bản che một chiều (Q14). "
          "Tài liệu xử lý ngay trên máy trạm, không rời máy (Q15 = c). Màu thẻ cho biết lớp, dòng đậm trong thẻ là công nghệ được dùng. "
          "Cập nhật 11/12: thêm lớp 2 (bộ dò thứ hai OpenMed, tùy chọn), chữ ký S1/S2, W1/W2, gợi ý chính sách P1/W3. "
          "Kiến trúc nhận diện lai đã chốt 11/12 (Q17) vẽ ở sơ đồ lai-kien-truc.")
m.band(64, 190, 1884, 1110, "#fbfbf8", "#bdb9ad", width=1.5)
m.band(392, 222, 268, 330, "#eef8f6", "#7cc0b4", dashed=True)
m.band(712, 222, 920, 860, "#fff6ec", "#e5a566", dashed=True)
m.band(64, 1340, 1884, 200, "#f1f0ea", "#a9a69c", dashed=True)

X1, X2, X3, X4, X5, X6 = 84, 404, 724, 1044, 1364, 1684
W = 244
YC = 331  # trục ngang của chuỗi cổng vào

# --- cột 1: máy người dùng
m.card(X1, 262, W, 150, "user", "Giao diện web (SPA)", ["React 19 · Vite 8 · TS 7", "Tailwind 4 · Vitest 5"],
       ["Đăng nhập, quét, duyệt, tải", "Xem trước PDF, vẽ vùng che", "Khung Lớp 2 · vùng chữ ký", "Vé JWT chỉ giữ trong RAM"])
m.card(X1, 472, W, 104, "user", "Người dùng", "Staff · PolicyAdmin", ["Quét, duyệt, tải bản che", "Soạn chính sách phòng ban"])
m.card(X1, 616, W, 104, "user", "Mo-ViGuard.cmd", "PowerShell · docker compose", ["--no-build --pull never", "Mở Edge (chế độ app)"])
# --- cột 2: nginx
m.card(X2, 262, W, 120, "web", "nginx · container web", "nginx · bản build tĩnh Vite",
       ["127.0.0.1:8080", "Chuyển /api, /health → api:8000", "Chờ tối đa 180 s (GLiNER CPU)"])
m.card(X2, 398, W, 138, "web", "Lớp chặn phía web", "CSP · nosniff · X-Frame DENY",
       ["Chỉ chạy mã của chính trang", "Tệp ≤ 21 MB giữ trong RAM,", "không ghi tệp tạm ra đĩa", "read_only · cap_drop ALL"])
m.card(X2, 616, W, 104, "web", "Docker Compose", "3 dịch vụ: web · api · db", ["Mạng nội bộ noi_bo", "Cổng chỉ mở ở 127.0.0.1"])
# --- cột 3: api
m.card(X3, 262, W, 120, "api", "FastAPI (main.py)", ["FastAPI 0.115 · Uvicorn", "pydantic 2 · OpenAPI"],
       ["127.0.0.1:8000", "/auth /scan /files /policies"])
m.card(X3, 398, W, 120, "api", "Xác thực (auth.py)", "Argon2id · PyJWT (HS256)",
       ["5 lần sai/15 phút → 429", "Vé 30 phút, vai trò RBAC", "Mật khẩu 12–128 ký tự"])
m.card(X3, 534, W, 120, "api", "Chính sách (policy.py)", "google-re2 · SQLAlchemy",
       ["Nhãn theo phòng ban (dept_id)", "Bản nháp → áp dụng (D3 = c)", "Gợi ý P1 (regex) · W3 (nhãn)"])
m.card(X3, 670, W, 104, "api", "Nhật ký (audit.py)", "HMAC-SHA256 · HKDF", ["Chỉ ghi số lượng theo loại", "Khóa dẫn xuất từ KEK"])
m.card(X3, 790, W, 272, "api", "Tài liệu (file_documents)", "python-multipart · RAM",
       ["/api/files/scan · /api/files", "Phiên xem trước giữ trong RAM", "(TTL, hạn mức, theo chủ)", "Che một chiều, không khôi phục", "Tối đa 20 MB mỗi tệp",
        "scan trả thêm suspects (lớp 2)", "và suggested_regions (chữ ký)"])
# --- cột 4: engine A
m.card(X4, 262, W, 138, "eng", "Nhận diện (detect.py)", ["Regex + validators.py", "labeled_ids · address · org"],
       ["MST, CCCD, thẻ… có checksum", "W1 tên gọi ngắn · W2 không dấu"])
m.card(X4, 416, W, 120, "eng", "Mô hình NER (ner.py)", ["GLiNER 0.2 · PyTorch 2.15 CPU", "Transformers 5.22"],
       ["Cắt đoạn 250 từ, gối đầu 50", "Họ tên · tổ chức · địa chỉ"])
m.card(X4, 552, W, 86, "eng", "Nhãn tùy biến (custom)", "google-re2", "Regex quản trị + từ khóa")
m.card(X4, 654, W, 86, "eng", "Ẩn danh (anonymize.py)", "Mã giữ chỗ [LOAI_SO]", "Chế độ redact, một chiều")
m.card(X4, 756, W, 86, "eng", "DOCX (docx_mask.py)", "lxml 6.2 (đọc/ghi XML)", "Hộp chữ, chú thích, siêu dữ liệu")
m.card(X4, 858, W, 104, "eng", "PDF · ảnh (document.py)", "PyMuPDF 2.2 · Pillow 13", ["Thay pixel → PDF ảnh mới (R1)", "S2: đề xuất vùng chữ ký"])
m.card(X4, 978, W, 86, "eng", "XLSX (xlsx_scan.py)", "openpyxl 3.1", "Chỉ quét, không xuất (E1)")
# --- cột 5: engine B
m.card(X5, 262, W, 138, "eng", "Lớp 2 (second_detector)", "OpenMed DeBERTa-v3 (184M)",
       ["Mặc định TẮT, bật bằng đường dẫn", "Chỉ gợi ý 'nghi ngờ', không tự che", "Ngưỡng 0,75 (compose lớp 2)"], dashed=True)
m.card(X5, 756, W, 104, "eng", "Chữ ký (signature.py)", "lxml · PyMuPDF", ["S1 Word: ảnh ký → khối đặc", "S2 PDF/ảnh: đề xuất vùng ký"])
# --- cột 6: tài nguyên
m.card(X6, 262, W, 138, "res", "Mô hình lớp 2 (tùy chọn)", "OpenMed-PII-Vietnamese 184M",
       ["Apache-2.0, ghim revision 7960bf5", "Gắn chỉ đọc /models/openmed-pii-vi", "HF_HUB_OFFLINE=1"])
m.card(X6, 416, W, 120, "res", "Thư mục mô hình", "gliner_multi-v2.1", ["Apache-2.0, gắn chỉ đọc /models", "HF_HUB_OFFLINE=1"])
m.card(X6, 858, W, 120, "res", "OCR — venv riêng", "PaddleOCR PP-OCRv5 (CPU)",
       ["venv riêng, chạy tiến trình con", "Model det + rec nạp từ /models", "Latin v5 mất một số dấu Việt"])
m.card(X6, 588, W, 104, "dev", "eval/ — đo lường", "Colab · pandas · matplotlib", ["Bootstrap, Holm, biểu đồ", "Notebook do trưởng nhóm chạy"])
m.card(X6, 708, W, 104, "dev", "Kiểm thử & CI", "pytest 9 · vitest 5", ["GitHub Actions + PostgreSQL", "pre-commit hook"])
# --- hàng dưới
m.card(X1, 1140, 564, 138, "web", "Cổng & cách ly", "Docker Compose · mạng noi_bo",
       ["db: không mở cổng ra máy chủ; api :8000 và web :8080 chỉ nghe 127.0.0.1",
        "no-new-privileges · cap_drop ALL · read_only · chạy bằng user không phải root",
        "HF_HUB_OFFLINE=1, TRANSFORMERS_OFFLINE=1: tắt mạng vẫn chạy được"])
m.card(X3, 1140, W, 138, "db", "PostgreSQL 16 (db)", ["psycopg 3 · SQLAlchemy 2.1", "Alembic (2 migration)"],
       ["users, departments, policies,", "policy_rules, audit_logs", "Volume pgdata, không mở cổng"])
m.card(X4, 1140, W, 138, "res", "Bí mật (ngoài image)", "Docker secret · deploy/.env", ["viguard_kek (khóa KEK)", "JWT_SECRET ≥ 32 byte", "POSTGRES_PASSWORD"])
m.card(X5, 1140, W, 138, "res", "Cấu hình chạy (Compose)", "3 tệp compose xếp chồng",
       ["docker-compose.yml (cơ sở)", "+ .ocr.yml (OCR) + .lop2.yml", "Lớp 2 mặc định tắt"])
# --- hướng phát triển
m.card(X1, 1388, W, 104, "fut", "Desktop Tauri (Beta)", "Tauri + Python/model kèm", ["Bộ cài ký số, không cần", "Docker (Q15)"])
m.card(X2, 1388, W, 104, "fut", "Máy chủ quản trị riêng", "Caddy TLS (CK17)", ["Chỉ giữ tài khoản, chính sách,", "nhật ký số lượng"])
m.card(X3, 1388, W, 104, "fut", "Tiện ích Chrome (CK08)", "Chrome extension · AES-GCM", ["CK08/CK11: khôi phục câu", "trả lời LLM (Chung kết)"])
m.card(X4, 1388, W, 120, "fut", "Model nâng cao", ["Granite-Docling · Surya", "Vintern"], ["Bố cục/OCR tốt hơn,", "môi trường riêng"])
m.card(X5, 1388, W, 104, "fut", "Đối chứng Presidio (CK16)", "Presidio 2.2 · spaCy 3.8", ["Phương án so sánh khi đo", "lường trong báo cáo"])
m.card(X6, 1388, W, 120, "fut", "LLM cục bộ + RAG chính sách", "Gợi ý của thầy: rule + RAG", ["Chưa làm, để hướng", "phát triển sau Vòng Loại"])

# --- mũi tên (đặt trước thẻ trong HTML)
m.arrow(206, 472, 206, 413, "Từ Người dùng lên Giao diện web: thao tác")  # đuôi tại mép trên thẻ Người dùng
m.arrow(328, YC, 403, YC, "Từ Giao diện web tới nginx: HTTP")
m.arrow(648, YC, 723, YC, "Từ nginx tới FastAPI: chuyển yêu cầu /api")
m.arrow(968, YC, 1043, YC, "Từ FastAPI tới Nhận diện: gọi hàm")
m.arrow(1288, YC, 1363, YC, "Từ Nhận diện tới Lớp 2: văn bản và thực thể đã tìm thấy")
m.arrow(1684, YC, 1609, YC, "Từ Mô hình lớp 2 OpenMed tới Lớp 2: nạp offline")
m.arrow(1684, 476, 1289, 476, "Từ Thư mục mô hình GLiNER tới Mô hình NER: nạp offline")
m.arrow(968, 600, 1043, 600, "Từ Chính sách tới Nhãn tùy biến: quy tắc của phòng ban")
m.arrow(968, 830, 1043, 830, "Từ Tài liệu tới DOCX: đọc và che")
m.arrow(968, 910, 1043, 910, "Từ Tài liệu tới PDF và ảnh: đọc và che")
m.arrow(968, 1021, 1043, 1021, "Từ Tài liệu tới XLSX: chỉ quét")
m.arrow(1288, 830, 1363, 830, "Từ DOCX tới Chữ ký: khối ảnh ký trong Word")
m.arrow(1288, 905, 1683, 905, "Từ PDF và ảnh tới OCR: ảnh trang PNG")
m.arrow(1684, 929, 1289, 929, "Từ OCR về PDF và ảnh: chữ và hộp tọa độ")
m.arrow(328, 668, 403, 668, "Từ Mo-ViGuard.cmd tới Docker Compose: khởi động")
m.arrow(846, 1083, 846, 1139, "Từ container api xuống PostgreSQL: SQL")
m.arrow(1166, 1140, 1166, 1084, "Từ Bí mật lên container api: khóa KEK và JWT")

# --- nhãn
m.text(84, 202, "MỘT MÁY · 127.0.0.1 · CHẠY KHÔNG CẦN MẠNG (VÒNG LOẠI · Q15 = c)")
m.text(84, 232, "MÁY NGƯỜI DÙNG", 12, 600, "#1f4e9e")
m.text(404, 230, "CONTAINER web", 12, 600, "#12665a")
m.text(724, 230, "CONTAINER api · python:3.11-slim · FastAPI + engine chạy chung một tiến trình", 12, 600, "#9a4a05")
m.text(1684, 232, "TÀI NGUYÊN CỤC BỘ (gắn vào api)", 12, 600, "#7a5b00")
m.text(84, 1352, "HƯỚNG PHÁT TRIỂN · BETA / CHUNG KẾT · CHƯA LÀM")
m.text(1684, 566, "CHỈ LÚC PHÁT TRIỂN / KIỂM THỬ", 11, 600, "#55595f")
m.alabel(1486, 448, "offline (GLiNER)", 120)
m.alabel(1486, 877, "ảnh trang", 80)
m.alabel(1486, 941, "chữ + hộp tọa độ", 120)
m.vlabel(206, 442, "thao tác", 72)
m.alabel(365, 303, "HTTP", 40); m.alabel(685, 303, "/api", 40); m.alabel(1006, 303, "gọi hàm", 64)
m.alabel(1326, 303, "đã quét", 56)
m.alabel(1006, 572, "quy tắc", 64)
m.alabel(1006, 802, "đọc/che", 64); m.alabel(1006, 882, "đọc/che", 64); m.alabel(1006, 993, "quét", 40)
m.alabel(1326, 802, "khối ký", 56)
m.alabel(365, 640, "khởi động", 80)
m.vlabel(846, 1111, "SQL (psycopg 3)", 128); m.vlabel(1166, 1111, "KEK · JWT", 80)
m.text(1380, 410, "Lớp 2 chỉ GỢI Ý: không đổi", 12, 400, "#55595f", 0, lh=16)
m.text(1380, 427, "đường tự che, không đổi số đã đo.", 12, 400, "#55595f", 0, lh=16)
# chú giải
m.text(84, 780, "CHÚ GIẢI MÀU")
for i, (kind, name) in enumerate([("user", "Máy người dùng: trình duyệt, launcher"), ("web", "Container web: nginx"),
                                  ("api", "Container api: FastAPI (backend)"), ("eng", "Engine viguard_engine (thư viện Python)"),
                                  ("db", "CSDL PostgreSQL"), ("res", "Mô hình, OCR, bí mật (gắn từ ngoài)"),
                                  ("dev", "Chỉ lúc phát triển / hướng phát triển (nét đứt)")]):
    fill, border, _ = C[kind]
    st = "dashed" if kind == "dev" else "solid"
    y = 808 + i * 28
    m.labels.append(f'<div style="position: absolute; left: 84px; top: {y}px; width: 22px; height: 16px; box-sizing: border-box; background: {fill}; border: 1.5px {st} {border}; border-radius: 4px"></div>')
    m.labels.append(f'<div style="position: absolute; left: 120px; top: {y - 1}px; white-space: nowrap; font-size: 13px; line-height: 17px; color: {INK}">{esc(name)}</div>')
m.save()

# =====================================================================
# 2. LUỒNG XỬ LÝ MỘT TÀI LIỆU
# =====================================================================
p = Board("Pipeline.dc.html", 1700, 1110, "Luồng xử lý một tài liệu · hiện trạng",
          "Một tài liệu đi qua 8 bước (bước 5b là lớp 2, tùy chọn), từ lúc tải lên tới lúc nhận bản che. Dòng đậm trong thẻ là công nghệ dùng ở bước đó; "
          "toàn bộ nằm trong RAM của container api, không gửi dữ liệu ra ngoài máy.")
p.band(64, 168, 1572, 240, "#fbfbf8", "#bdb9ad")
p.band(64, 488, 1572, 218, "#f5f1fb", "#b39ddb", dashed=True)
p.band(64, 788, 1572, 252, "#fbfbf8", "#bdb9ad")
R1 = [76, 476, 876, 1276]
p.card(76, 212, 320, 160, "user", "1 · Tải tệp lên", "React 19 · fetch · FormData",
       ["Chọn DOCX · PDF · ảnh · XLSX (≤ 20 MB)", "Chọn chế độ che và chính sách phòng ban", "Vé JWT gắn vào tiêu đề Authorization"])
p.card(476, 212, 320, 160, "api", "2 · Cổng vào API", "nginx → FastAPI · PyJWT · Argon2id",
       ["Kiểm tra vé, phòng ban, giới hạn kích thước", "Đọc nội dung trong RAM, không ghi tệp tạm", "POST /api/files/scan"])
p.card(876, 212, 320, 160, "eng", "3 · Đọc và kiểm tra tệp", "lxml · PyMuPDF · openpyxl · PaddleOCR",
       ["Từ chối macro, nhúng, DOCTYPE, zip bom", "PDF: dựng trang thành ảnh xem trước", "Ảnh/scan: OCR cục bộ → chữ + hộp tọa độ"])
p.card(1276, 212, 320, 160, "eng", "4 · Nhận diện thực thể", "detect() trong viguard_engine",
       ["Chuẩn hóa văn bản về Unicode NFC", "Chạy 4 nguồn song song (hàng dưới)", "Mỗi thực thể có nguồn và vị trí"])
p.card(76, 536, 320, 150, "eng", "Regex + kiểm tra hợp lệ", "re · validators.py · 63 mã tỉnh CCCD",
       ["Email, SĐT, MST, CCCD, CMND, số thẻ,", "số tài khoản", "Kiểm tra checksum để loại số ngẫu nhiên"])
p.card(476, 536, 320, 150, "eng", "Theo nhãn trường và luật", "labeled_ids · address.py · org.py",
       ["Hộ chiếu, BHXH, BHYT theo nhãn/cột bảng", "Địa chỉ theo nhãn", "Tên công ty theo loại hình pháp lý"])
p.card(876, 536, 320, 150, "eng", "Mô hình NER", "GLiNER multi-v2.1 · PyTorch CPU",
       ["Cắt đoạn 250 từ, gối đầu 50 từ", "Họ tên, tổ chức, địa chỉ; ngưỡng theo nhãn", "Chạy offline từ thư mục mô hình"])
p.card(1276, 536, 320, 150, "eng", "Nhãn của phòng ban", "google-re2 · từ khóa không dấu",
       ["Regex của quản trị: RE2, không bị ReDoS", "Từ khóa tra bảng băm, khớp không dấu", "Lấy từ chính sách trong PostgreSQL"])
RW, RG = 268, 48
rx = [84 + (RW + RG) * i for i in range(5)]
RY, RH = 836, 180
p.card(rx[0], RY, RW, RH, "eng", "5 · Gộp và lọc", "detect.py · coref.py · names_unaccented",
       ["Khử trùng, ưu tiên nguồn, gộp địa chỉ", "W1 tên gọi ngắn · W2 không dấu", "Cảnh báo: ocr_limited, vùng chưa đọc"])
p.card(rx[1], RY, RW, RH, "eng", "5b · Lớp 2 · nghi ngờ", "OpenMed · second_detector (tùy chọn)",
       ["Mặc định TẮT, bật bằng biến môi trường", "Chạy sau lớp 1, trừ phần đã che", "Trả suspects: sót / che một phần", "Không tự che, không đổi kết quả lớp 1"], dashed=True)
p.card(rx[2], RY, RW, RH, "user", "6 · Người dùng duyệt", "React 19 · xem trước PDF · vẽ vùng",
       ["Bật/tắt từng thực thể, thêm vùng tay", "Khung Lớp 2: Che / Bỏ qua / Che hết", "Ảnh/scan bắt buộc duyệt từng trang", "Vùng chữ ký đề xuất: giữ hoặc bỏ"])
p.card(rx[3], RY, RW, RH, "eng", "7 · Che và xuất", "lxml · Pillow · PyMuPDF",
       ["DOCX: thay chữ trong XML, ảnh ký → khối", "PDF/ảnh: thay pixel → PDF ảnh (R1)", "XLSX: chỉ cảnh báo, không xuất (E1)", "POST /api/files kèm mục đã duyệt"])
p.card(rx[4], RY, RW, RH, "db", "8 · Trả tệp, ghi nhật ký", "PostgreSQL 16 · HMAC-SHA256",
       ["Tệp che trả về, phiên RAM tự hết hạn", "audit_logs: chỉ số lượng theo loại", "Không lưu giá trị gốc (Q14)"])
# mũi tên hàng 1
for (a, b, lab, t) in [(396, 475, "HTTP", "Từ Tải tệp lên tới Cổng vào API: HTTP"),
                       (796, 875, "RAM", "Từ Cổng vào API tới Đọc và kiểm tra tệp: nội dung trong RAM"),
                       (1196, 1275, "văn bản", "Từ Đọc và kiểm tra tệp tới Nhận diện: văn bản kèm vị trí")]:
    p.arrow(a, 292, b, 292, t)
    p.alabel((a + b) // 2, 264, lab, 64 if lab == "văn bản" else 48)
# bus xuống 4 nguồn
SRC = [236, 636, 1036, 1436]
p.line(1436, 372, 1436, 444)
p.line(236, 444, 1436, 444)
for i, sx in enumerate(SRC):
    p.arrow(sx, 448, sx, 535, ["Từ Nhận diện vào nguồn Regex và kiểm tra hợp lệ", "Từ Nhận diện vào nguồn Theo nhãn trường và luật",
                              "Từ Nhận diện vào nguồn Mô hình NER", "Từ Nhận diện vào nguồn Nhãn của phòng ban"][i])
for sx in SRC:
    p.line(sx, 686, sx, 744)
p.line(218, 744, 1436, 744)
p.arrow(218, 748, 218, 835, "Từ bốn nguồn nhận diện vào Gộp và lọc")
# mũi tên hàng 3
labels3 = ["Từ Gộp và lọc tới Lớp 2: danh sách thực thể", "Từ Lớp 2 tới Người dùng duyệt: thực thể và nghi ngờ",
           "Từ Người dùng duyệt tới Che và xuất: mục đã duyệt", "Từ Che và xuất tới Trả tệp: bản che"]
for i in range(4):
    p.arrow(rx[i] + RW, RY + RH // 2, rx[i + 1] - 1, RY + RH // 2, labels3[i])
p.text(76, 176, "① VÀO HỆ THỐNG VÀ ĐỌC TỆP")
p.text(262, 496, "② NHẬN DIỆN · 4 NGUỒN CHẠY SONG SONG", 12, 600, "#5b3aa0")
p.text(262, 796, "③ GỘP → LỚP 2 → NGƯỜI DÙNG DUYỆT → CHE → TRẢ TỆP")
p.legend(1100, 64, LEG[:4] + [("db", "CSDL", 90)], 130)
p.save()

# =====================================================================
# 3. LUỒNG NGƯỜI DÙNG (NHÂN VIÊN)
# =====================================================================
LANEH, CARDH, PAD = 180, 132, 24
CX = [224 + 290 * i for i in range(5)]
CW = 224


def lanes(b, y0, names, kinds=("human", "user", "eng")):
    for i, nm in enumerate(names):
        b.band(64, y0 + i * LANEH, 1572, LANEH, "#fbfbf8", "#d8d4c8", radius=0, width=1)
        b.text(84, y0 + i * LANEH + 14, nm, 12, 600, "#55595f")
    return [y0 + i * LANEH + PAD for i in range(len(names))]  # đỉnh thẻ của từng làn


u = Board("UserFlow.dc.html", 1700, 1440, "Luồng nhân viên che một tài liệu · hiện trạng",
          "Hai phần: vào hệ thống và quét, rồi duyệt và xuất. Làn trên cùng là việc của người dùng; hai làn dưới là giao diện web và hệ thống (API + engine). "
          "Mọi bước xử lý tài liệu diễn ra trên máy, không gửi ra ngoài.")
u.text(84, 172, "PHẦN 1 · VÀO HỆ THỐNG VÀ QUÉT TÀI LIỆU")
y1 = lanes(u, 200, ["NGƯỜI DÙNG", "GIAO DIỆN WEB", "API + ENGINE"])
cy1 = [y + CARDH // 2 for y in y1]
u.card(CX[0], y1[0], CW, CARDH, "human", "1 · Mở ViGuard", "Mo-ViGuard.cmd",
       ["Docker đã chạy sẵn, không build", "Edge mở 127.0.0.1:8080"])
u.card(CX[1], y1[1], CW, CARDH, "user", "2 · Đăng nhập", "React 19 · fetch",
       ["Tên đăng nhập + mật khẩu", "POST /api/auth/login", "Vé JWT chỉ giữ trong RAM"])
u.card(CX[2], y1[2], CW, CARDH, "api", "3 · Xác thực", "Argon2id · PyJWT HS256",
       ["Sai 5 lần/15 phút → 429", "Trả vé 30 phút, vai trò,", "phòng ban (dept_id)"])
u.card(CX[3], y1[1], CW, CARDH, "user", "4 · Chọn tệp", "FormData · ≤ 20 MB",
       ["DOCX · PDF · ảnh · XLSX", "Chọn chính sách phòng ban", "Chọn chế độ che"])
u.card(CX[4], y1[2], CW, CARDH, "eng", "5 · Quét tài liệu", "POST /api/files/scan",
       ["Đọc tệp (OCR nếu là ảnh)", "Lớp 1: regex + GLiNER + luật", "Lớp 2 OpenMed (nếu bật)", "Gợi ý vùng chữ ký (S2)"])


def hop(b, c1x, y1_, c2x, y2_, label):
    xm = (c1x + CW + c2x) // 2
    b.bent([(c1x + CW, y1_), (xm, y1_), (xm, y2_), (c2x - 1, y2_)], label)


hop(u, CX[0], cy1[0], CX[1], cy1[1], "Từ Mở ViGuard tới Đăng nhập: mở trang")
hop(u, CX[1], cy1[1], CX[2], cy1[2], "Từ Đăng nhập tới Xác thực: tên đăng nhập và mật khẩu")
hop(u, CX[2], cy1[2], CX[3], cy1[1], "Từ Xác thực tới Chọn tệp: vé JWT")
hop(u, CX[3], cy1[1], CX[4], cy1[2], "Từ Chọn tệp tới Quét tài liệu: tệp, chính sách và chế độ che")
# phần 2
P2 = 200 + 3 * LANEH + 70  # đỉnh phần 2
u.text(84, P2 - 28, "PHẦN 2 · DUYỆT, CHE VÀ XUẤT")
y2 = lanes(u, P2, ["NGƯỜI DÙNG", "GIAO DIỆN WEB", "API + ENGINE"])
cy2 = [y + CARDH // 2 for y in y2]
u.card(CX[0], y2[1], CW, CARDH, "user", "6 · Duyệt kết quả", "React 19 · xem trước PDF",
       ["Bật/tắt từng thực thể", "Lớp 2: Che / Bỏ qua / Che hết", "PDF/ảnh: vẽ vùng, duyệt trang", "Vùng chữ ký: giữ hoặc bỏ"])
u.card(CX[1], y2[2], CW, CARDH, "eng", "7 · Che và xuất", "POST /api/files",
       ["Chỉ che mục đã duyệt", "DOCX: sửa XML, ảnh ký → khối", "PDF/ảnh: thay pixel → PDF mới", "XLSX: không xuất (E1)"])
u.card(CX[2], y2[1], CW, CARDH, "user", "8 · Nhận bản che", "Tải xuống · tên tệp cố định",
       ["DELETE /api/files/preview", "Phiên RAM tự hết hạn"])
u.card(CX[3], y2[0], CW, CARDH, "human", "9 · Mang tệp đi", "Đối tác · công cụ AI",
       ["Che một chiều (Q14)", "Chưa có khôi phục ở Vòng Loại"])
u.card(CX[3], y2[2], CW, CARDH, "db", "Nhật ký kiểm toán", "audit_logs · HMAC-SHA256",
       ["Mỗi lần quét, xuất: ghi số", "lượng theo loại thực thể", "Không lưu giá trị gốc"], dashed=True)
u.card(CX[4], y2[2], CW, CARDH, "dev", "Hệ thống từ chối", "Mã lỗi trả về",
       ["413: tệp > 20 MB", "415: định dạng lạ", "422: macro, nhúng, DOCTYPE", "401/429: sai vé, sai mật khẩu"])
hop(u, CX[0], cy2[1], CX[1], cy2[2], "Từ Duyệt kết quả tới Che và xuất: các mục đã duyệt")
hop(u, CX[1], cy2[2], CX[2], cy2[1], "Từ Che và xuất tới Nhận bản che: tệp đã che")
hop(u, CX[2], cy2[1], CX[3], cy2[0], "Từ Nhận bản che tới Mang tệp đi: tệp đã che")
# nối phần 1 -> phần 2
bx = CX[4] + CW // 2
gy = 200 + 3 * LANEH + 30
u.bent([(bx, y1[2] + CARDH), (bx, gy), (CX[0] + CW // 2, gy), (CX[0] + CW // 2, y2[1] - 1)],
       "Từ Quét tài liệu tới Duyệt kết quả: thực thể, nghi ngờ và vùng chữ ký")
u.alabel((bx + CX[0] + CW // 2) // 2, gy + 10, "kết quả quét: thực thể, nghi ngờ, vùng ký", 330)
u.legend(1100, 64, [("human", "Người dùng", 130), ("user", "Trình duyệt", 130), ("api", "API", 80), ("eng", "Engine", 100), ("db", "CSDL", 90)], 130)
u.save()

# =====================================================================
# 4. LUỒNG QUẢN TRỊ CHÍNH SÁCH
# =====================================================================
a = Board("AdminFlow.dc.html", 1700, 880, "Luồng người dùng · Quản trị chính sách phòng ban",
          "Vai PolicyAdmin soạn luật trên bản nháp, xem gợi ý, quét thử rồi mới áp dụng. Nhân viên cùng phòng dùng chính sách mới ở lần quét sau. "
          "Các gợi ý P1/W3 chỉ để quản trị viên xem, không tự áp dụng. Luồng này không đổi theo kiến trúc lai (Q17).")
a.text(84, 172, "SOẠN, QUÉT THỬ VÀ ÁP DỤNG CHÍNH SÁCH")
ya = lanes(a, 200, ["QUẢN TRỊ VIÊN", "GIAO DIỆN WEB", "API + ENGINE"])
cya = [y + CARDH // 2 for y in ya]
a.card(CX[0], ya[0], CW, CARDH, "human", "1 · Mở trang Chính sách", "Vai PolicyAdmin có dept_id",
       ["Chỉ sửa chính sách phòng mình", "Staff không mở được trang này"])
a.card(CX[1], ya[1], CW, CARDH, "user", "2 · Soạn luật trên nháp", "PolicyPage · React 19",
       ["Thêm / sửa / xóa luật nhãn", "Từ khóa hoặc regex (RE2)", "Mã nhãn sinh từ tên (Q7 = b)"])
a.card(CX[1], ya[2], CW, CARDH, "eng", "Gợi ý (tùy chọn)", "pattern_induction.py",
       ["P1: regex từ ví dụ, báo bắt nhầm", "Tên tiếng Anh (label-names)", "W3: xếp hạng tên nhãn GLiNER"], dashed=True)
a.card(CX[2], ya[2], CW, CARDH, "api", "3 · Kiểm tra và lưu nháp", "google-re2 · SQLAlchemy",
       ["Từ chối lookaround, chuỗi rỗng", "Từ khóa ≤ 2000, trả warnings", "Bản nháp tách bản đang dùng"])
a.card(CX[3], ya[2], CW, CARDH, "eng", "4 · Quét thử bản nháp", "POST /api/scan (policy_id)",
       ["Dùng policy_id phòng mình,", "kể cả bản nháp (Q6 = c)", "Quét văn bản mẫu"])
a.card(CX[4], ya[1], CW, CARDH, "user", "5 · Xem kết quả", "React 19 · PolicyPage",
       ["Bắt đúng hay báo nhầm?", "Sai thì sửa lại luật (bước 2)", "Đúng thì bấm Áp dụng"])
a.card(CX[4], ya[2], CW, CARDH, "api", "6 · Áp dụng chính sách", "POST …/draft/apply",
       ["Tạo phiên bản mới", "Staff cùng phòng dùng ở", "lần quét sau"])
# nhãn mũi tên thứ 2 phải vẽ sau thẻ nên chỉ cần thêm đối tượng
hop(a, CX[0], cya[0], CX[1], cya[1], "Từ Mở trang Chính sách tới Soạn luật: mở bản nháp")
hop(a, CX[1], cya[1], CX[2], cya[2], "Từ Soạn luật tới Kiểm tra và lưu nháp: luật mới")
a.arrow(CX[2] + CW, cya[2], CX[3] - 1, cya[2], "Từ Kiểm tra và lưu nháp tới Quét thử: bản nháp đã lưu")
hop(a, CX[3], cya[2], CX[4], cya[1], "Từ Quét thử tới Xem kết quả: thực thể bắt được")
a.arrow(CX[4] + CW // 2, ya[1] + CARDH, CX[4] + CW // 2, ya[2] - 1, "Từ Xem kết quả xuống Áp dụng chính sách: duyệt xong")
# gợi ý: đi xuống và trở lại
t1 = CX[1] + CW // 3
t2 = CX[1] + 2 * CW // 3
a.arrow(t1, ya[1] + CARDH, t1, ya[2] - 1, "Từ Soạn luật xuống Gợi ý: ví dụ của quản trị", dashed=True)
a.arrow(t2, ya[2], t2, ya[1] + CARDH + 1, "Từ Gợi ý lên Soạn luật: gợi ý để quản trị xem", dashed=True)
a.vlabel(t1, (ya[1] + CARDH + ya[2]) // 2, "ví dụ", 40)
a.vlabel(t2, (ya[1] + CARDH + ya[2]) // 2, "gợi ý", 40)
# vòng lặp sửa lại
loop_y = ya[1] + 26
a.arrow(CX[4], loop_y, CX[1] + CW + 1, loop_y, "Từ Xem kết quả về Soạn luật: sửa lại luật", dashed=True)
a.alabel((CX[1] + CW + CX[4]) // 2, loop_y - 28, "sai thì sửa lại", 120)
a.text(84, 780, "Gợi ý chỉ là đề xuất: quản trị viên đọc rồi tự quyết. Chính sách chỉ có hiệu lực sau bước Áp dụng; trước đó nhân viên vẫn dùng bản đang chạy.",
       13, 400, "#4a4f55", 0, nowrap=False, width=1500, lh=20)
a.legend(1100, 64, [("human", "Người dùng", 130), ("user", "Trình duyệt", 130), ("api", "API", 80), ("eng", "Engine", 100)], 130)
a.save()

# =====================================================================
# 5. TỔNG QUAN GỌN
# =====================================================================
s = Board("Simple.dc.html", 1500, 760, "ViGuard · tổng quan (hiện trạng)", "Tài liệu được xử lý ngay trên máy, không gửi ra ngoài.")
s.band(64, 190, 1372, 450, "#fbfbf8", "#bdb9ad")
for (x, y, k, t, tech) in [(90, 270, "user", "Người dùng", "Trình duyệt · React"), (450, 270, "web", "Web", "nginx"), (810, 270, "api", "API", "FastAPI"),
                           (1170, 270, "eng", "Engine", "Nhận diện · che · lớp 2"), (810, 470, "db", "Cơ sở dữ liệu", "PostgreSQL"),
                           (1170, 470, "res", "Mô hình", "GLiNER · OpenMed · OCR")]:
    fill, border, tcol = C[k]
    s.cards.append(f'<div style="position: absolute; left: {x}px; top: {y}px; width: 240px; height: 110px; box-sizing: border-box; padding: 16px; display: flex; align-items: center; justify-content: center; text-align: center; background: {fill}; border: 1.5px solid {border}; border-radius: 12px"><span><b style="font-size: 20px; line-height: 26px; color: {INK}">{esc(t)}</b><br><span style="font-size: 14px; line-height: 20px; font-weight: 700; color: {tcol}">{esc(tech)}</span></span></div>')
s.arrow(330, 325, 449, 325, "Từ Người dùng tới Web: HTTP"); s.arrow(690, 325, 809, 325, "Từ Web tới API: yêu cầu /api")
s.arrow(1050, 325, 1169, 325, "Từ API tới Engine: gọi hàm"); s.arrow(930, 380, 930, 469, "Từ API xuống Cơ sở dữ liệu: SQL")
s.arrow(1290, 380, 1290, 469, "Từ Engine xuống Mô hình: nạp offline")
s.text(88, 204, "MỘT MÁY · KHÔNG CẦN MẠNG")
s.alabel(390, 297, "HTTP", 40); s.alabel(750, 297, "/api", 40); s.alabel(1110, 297, "gọi hàm", 64)
s.text(946, 417, "SQL", 13, 400, MUTE, 0, lh=16); s.text(1306, 417, "offline", 13, 400, MUTE, 0, lh=16)
s.text(64, 676, "Sau này: ứng dụng desktop (Tauri) và tiện ích Chrome", 14, 400, "#6a6e75", 0, lh=18)
s.save()

# =====================================================================
# 6–10. KIẾN TRÚC NHẬN DIỆN LAI (Q17): CHỐT 11/12/2026, CHƯA TRIỂN KHAI
# Đặc tả: docs/phuong-an-lai-openmed-gliner.md. Thẻ "lai" (hồng) = mới hoặc đổi vai trò; thẻ khác đã có trong mã.
# =====================================================================
LAI_NOTE = ("Thẻ màu hồng là phần mới hoặc đổi vai trò theo kiến trúc lai (Q17, chốt 11/12/2026), CHƯA triển khai; "
            "thẻ màu khác đã có trong mã (commit 0c71564).")

# ---- 6. Kiến trúc hệ thống (lai) -------------------------------------
# Bản gọn theo yêu cầu trưởng nhóm 11/12: mỗi thẻ chỉ có tiêu đề, không chú thích chữ nhỏ, không tên tệp mã.
TH = 64  # chiều cao thẻ chỉ có tiêu đề
h = Board("LaiMain.dc.html", 2012, 1230, "Kiến trúc hệ thống ViGuard - nhận diện lai",
          "Ba nguồn nhận diện → Fusion gom cụm → bộ luật chấm và chọn → định tuyến: tự che hoặc chuyển người duyệt. "
          "Tài liệu xử lý ngay trên máy, che một chiều. Thẻ hồng: phần mới hoặc đổi vai trò theo kiến trúc lai.")
h.band(64, 190, 1884, 806, "#fbfbf8", "#bdb9ad", width=1.5)
h.band(392, 222, 268, 212, "#eef8f6", "#7cc0b4", dashed=True)
h.band(712, 222, 920, 630, "#fff6ec", "#e5a566", dashed=True)
h.band(64, 1036, 1884, 134, "#f1f0ea", "#a9a69c", dashed=True)
# cột 1, 2: người dùng, web
h.tcard(X1, 262, W, TH, "user", "Giao diện web")
h.tcard(X1, 386, W, TH, "user", "Người dùng")
h.tcard(X1, 526, W, TH, "user", "Trình khởi động")
h.tcard(X2, 262, W, TH, "web", "Máy chủ web nginx")
h.tcard(X2, 350, W, TH, "web", "Lớp chặn phía web")
h.tcard(X2, 526, W, TH, "web", "Docker Compose")
# cột 3: API
h.tcard(X3, 262, W, TH, "api", "API FastAPI")
h.tcard(X3, 350, W, TH, "api", "Xác thực")
h.tcard(X3, 438, W, TH, "api", "Chính sách phòng ban")
h.tcard(X3, 526, W, TH, "api", "Nhật ký kiểm toán")
h.tcard(X3, 640, W, 192, "api", "Xử lý tài liệu")
# cột 4: ba nguồn, đọc/che
h.tcard(X4, 262, W, TH, "eng", "Nguồn 1 · Luật và regex")
h.tcard(X4, 350, W, TH, "lai", "Nguồn 2 · GLiNER")
h.tcard(X4, 438, W, TH, "eng", "Nhãn phòng ban")
h.tcard(X4, 526, W, TH, "lai", "Nguồn 3 · OpenMed")
h.tcard(X4, 640, W, 96, "eng", "Đọc tệp")
h.tcard(X4, 768, W, TH, "eng", "Che và xuất")
# cột 5: Fusion → bộ luật → định tuyến; chữ ký; kiểm tra sau che
h.tcard(X5, 262, W, TH, "lai", "Fusion · gom cụm")
h.tcard(X5, 366, W, TH, "lai", "Bộ luật · chấm và chọn")
h.tcard(X5, 470, W, TH, "lai", "Định tuyến")
h.tcard(X5, 640, W, TH, "eng", "Chữ ký")
h.tcard(X5, 768, W, TH, "eng", "Kiểm tra sau khi che")
# cột 6: tài nguyên, phát triển
h.tcard(X6, 262, W, TH, "res", "Mô hình GLiNER · OpenMed")
h.tcard(X6, 392, W, TH, "dev", "Đo lường")
h.tcard(X6, 480, W, TH, "dev", "Kiểm thử & CI")
h.tcard(X6, 690, W, TH, "res", "OCR (PaddleOCR)")
# hàng dưới
h.tcard(X1, 912, 564, TH, "web", "Cổng & cách ly mạng")
h.tcard(X3, 912, W, TH, "db", "PostgreSQL 16")
h.tcard(X4, 912, W, TH, "res", "Bí mật (ngoài image)")
h.tcard(X5, 912, W, TH, "res", "Cấu hình chạy")
# hướng phát triển
for i, t_ in enumerate(["Desktop Tauri (Beta)", "Máy chủ quản trị riêng", "Tiện ích Chrome", "Model OCR nâng cao",
                        "Đối chứng Presidio", "LLM cục bộ + RAG"]):
    h.tcard([X1, X2, X3, X4, X5, X6][i], 1080, W, TH, "fut", t_)
# mũi tên
YL = 294
h.arrow(206, 386, 206, 327, "Từ Người dùng lên Giao diện web: thao tác")
h.arrow(328, YL, 403, YL, "Từ Giao diện web tới nginx: HTTP")
h.arrow(648, YL, 723, YL, "Từ nginx tới FastAPI: chuyển yêu cầu /api")
h.arrow(968, YL, 1043, YL, "Từ FastAPI tới các nguồn nhận diện: gọi hàm")
h.arrow(968, 470, 1043, 470, "Từ Chính sách tới Nhãn phòng ban: quy tắc của phòng ban")
h.arrow(968, 688, 1043, 688, "Từ Xử lý tài liệu tới Đọc tệp: nội dung trong RAM")
h.arrow(968, 800, 1043, 800, "Từ Xử lý tài liệu tới Che và xuất: các mục đã duyệt")
h.arrow(328, 558, 403, 558, "Từ Trình khởi động tới Docker Compose: khởi động")
h.line(1288, 382, 1326, 382)   # GLiNER vào thanh gom
h.line(1288, 558, 1326, 558)   # OpenMed vào thanh gom
h.line(1326, YL, 1326, 558)
h.arrow(1288, YL, 1363, YL, "Từ ba nguồn nhận diện tới Fusion: ứng viên kèm nguồn")
h.arrow(1486, 326, 1486, 365, "Từ Fusion xuống Bộ luật: các cụm ứng viên")
h.arrow(1486, 430, 1486, 469, "Từ Bộ luật xuống Định tuyến: kết quả đã chọn")
h.arrow(1288, 672, 1363, 672, "Từ Đọc tệp tới Chữ ký: khối ảnh ký")
h.arrow(1288, 800, 1363, 800, "Từ Che và xuất tới Kiểm tra sau khi che: bản che")
h.arrow(1684, 722, 1289, 722, "Từ OCR về Đọc tệp: chữ và tọa độ")
h.arrow(846, 853, 846, 911, "Từ container api xuống PostgreSQL: SQL")
h.arrow(1166, 912, 1166, 854, "Từ Bí mật lên container api: khóa")
# nhãn
h.text(84, 202, "MỘT MÁY · CHẠY KHÔNG CẦN MẠNG")
h.text(84, 232, "MÁY NGƯỜI DÙNG", 12, 600, "#1f4e9e")
h.text(404, 230, "CONTAINER web", 12, 600, "#12665a")
h.text(724, 230, "CONTAINER api", 12, 600, "#9a4a05")
h.text(1684, 232, "TÀI NGUYÊN", 12, 600, "#7a5b00")
h.text(1684, 366, "CHỈ LÚC PHÁT TRIỂN", 11, 600, "#55595f")
h.text(84, 1048, "HƯỚNG PHÁT TRIỂN · CHƯA LÀM")
h.vlabel(206, 356, "thao tác", 72)
h.alabel(365, YL - 28, "HTTP", 40); h.alabel(685, YL - 28, "/api", 40); h.alabel(1006, YL - 28, "gọi hàm", 64)
h.alabel(1326, YL - 28, "ứng viên", 64)
h.vlabel(1486, 346, "cụm", 40); h.vlabel(1486, 450, "đã chọn", 64)
h.alabel(1006, 442, "quy tắc", 64)
h.alabel(1006, 660, "đọc", 40); h.alabel(1006, 772, "che", 40)
h.alabel(1326, 644, "ảnh ký", 56); h.alabel(1326, 772, "bản che", 64)
h.alabel(365, 530, "khởi động", 80)
h.vlabel(846, 882, "SQL", 40); h.vlabel(1166, 882, "khóa", 48)
h.text(84, 630, "CHÚ GIẢI MÀU")
for i, (kind, name) in enumerate([("user", "Máy người dùng"), ("web", "Container web"),
                                  ("api", "Container api (backend)"), ("eng", "Engine nhận diện và che (đã có)"),
                                  ("lai", "Mới hoặc đổi vai trò theo kiến trúc lai"),
                                  ("db", "Cơ sở dữ liệu"), ("res", "Mô hình, OCR, bí mật (gắn từ ngoài)"),
                                  ("dev", "Phát triển / hướng phát triển (nét đứt)")]):
    fill, border, _ = C[kind]
    st = "dashed" if kind == "dev" else "solid"
    y = 658 + i * 28
    h.labels.append(f'<div style="position: absolute; left: 84px; top: {y}px; width: 22px; height: 16px; box-sizing: border-box; background: {fill}; border: 1.5px {st} {border}; border-radius: 4px"></div>')
    h.labels.append(f'<div style="position: absolute; left: 120px; top: {y - 1}px; white-space: nowrap; font-size: 13px; line-height: 17px; color: {INK}">{esc(name)}</div>')
h.save()

# ---- 7. Luồng xử lý một tài liệu (lai) -------------------------------
q = Board("LaiPipeline.dc.html", 1840, 1140, "Luồng xử lý một tài liệu - nhận diện lai",   # tiêu đề theo chỉnh tay trên canvas 11/12
          "Mười bước từ lúc tải lên tới lúc nhận bản che. Ba nguồn nhận diện chạy song song, Fusion gom kết quả, bộ luật chọn, "
          "định tuyến chia phần tự che và phần cần duyệt. Toàn bộ nằm trong RAM của container api, không gửi dữ liệu ra ngoài máy. " + LAI_NOTE)
q.band(64, 200, 1712, 240, "#fbfbf8", "#bdb9ad")
q.band(64, 520, 1712, 218, "#f5f1fb", "#b39ddb", dashed=True)
q.band(64, 820, 1712, 272, "#fbfbf8", "#bdb9ad")
QX = [80, 520, 960, 1400]
QW = 360
q.card(QX[0], 244, QW, 160, "user", "1 · Tải tệp lên", "React 19 · fetch · FormData",
       ["Chọn DOCX · PDF · ảnh · XLSX (≤ 20 MB)", "Chọn chế độ che và chính sách phòng ban", "Vé JWT gắn vào tiêu đề Authorization"])
q.card(QX[1], 244, QW, 160, "api", "2 · Cổng vào API", "nginx → FastAPI · PyJWT · Argon2id",
       ["Kiểm tra vé, phòng ban, giới hạn kích thước", "Đọc nội dung trong RAM, không ghi tệp tạm", "POST /api/files/scan"])
q.card(QX[2], 244, QW, 160, "eng", "3 · Đọc và kiểm tra tệp", "lxml · PyMuPDF · openpyxl · PaddleOCR",
       ["Từ chối macro, nhúng, DOCTYPE, zip bom", "PDF: dựng trang thành ảnh xem trước", "Ảnh/scan: OCR cục bộ → chữ + hộp tọa độ"])
q.card(QX[3], 244, QW, 160, "lai", "4 · Nhận diện ba nguồn", "viguard_engine",
       ["Chuẩn hóa văn bản về Unicode NFC", "Chạy ba nguồn + nhãn phòng ban (hàng dưới)", "Mỗi kết quả giữ nguồn, điểm gốc, vị trí"])
q.card(QX[0], 568, QW, 150, "eng", "Nguồn 1 · Luật và regex", "validators.py · labeled_ids · address · org",
       ["Email, SĐT, MST, CCCD, CMND, thẻ, STK", "Kiểm tra checksum, mã tỉnh, Luhn", "Hộ chiếu, BHXH, BHYT theo nhãn"])
q.card(QX[1], 568, QW, 150, "lai", "Nguồn 2 · GLiNER", "gliner_multi-v2.1 · PyTorch CPU",
       ["Cắt đoạn 250 từ, gối đầu 50 từ", "Họ tên, tổ chức, địa chỉ, nhãn riêng", "MỚI: giữ cả ứng viên dưới ngưỡng (≈ 0,30)",
        "để Fusion xét đồng thuận"])
q.card(QX[2], 568, QW, 150, "lai", "Nguồn 3 · OpenMed", "OpenMed-PII-vi Base-184M · DeBERTa-v3",
       ["Gán nhãn theo token, cắt 510 token", "Ánh xạ 54 loại sang mã ViGuard", "ĐỔI VAI TRÒ: từ gợi ý (lớp 2)", "thành nguồn đưa vào Fusion"])
q.card(QX[3], 568, QW, 150, "eng", "Nhãn của phòng ban", "google-re2 · từ khóa không dấu",
       ["Regex quản trị: RE2, không bị ReDoS", "Từ khóa → luật; tên nhãn → GLiNER", "OpenMed không nhận nhãn riêng"])
RW3, RY3, RH3 = 250, 868, 200
qx = [80 + 286 * i for i in range(6)]
q.card(qx[0], RY3, RW3, RH3, "lai", "5 · Fusion · gom cụm", "fusion.py (dự kiến)",
       ["Gom các kết quả chồng nhau", "Bỏ trùng y hệt, ghi nguồn", "Cờ 'hai mô hình cùng thấy'", "Không loại phương án nào"])
q.card(qx[1], RY3, RW3, RH3, "lai", "6 · Bộ luật · chấm, chọn", "validators · coref · org",
       ["Kiểm hợp lệ, ngữ cảnh, sửa biên", "Chọn trong cụm theo 6 tiêu chí", "Quét bổ sung chỗ cả hai sót", "W1 tên gọi ngắn · W2 không dấu"])
q.card(qx[2], RY3, RW3, RH3, "lai", "7 · Định tuyến", "tự che · gắn cờ · cần duyệt",
       ["Có căn cứ → tự che", "Xung đột chưa quyết → che + cờ", "Chỉ một mô hình thấy → duyệt", "Phần tự che cũ giữ nguyên"])
q.card(qx[3], RY3, RW3, RH3, "user", "8 · Người dùng duyệt", "React 19 · xem trước PDF",
       ["Tự che: xem nguồn, bỏ nếu nhầm", "Mục gắn cờ: xem trước tiên", "Cần xem lại: Che / Bỏ qua", "Ảnh/scan: duyệt từng trang"])
q.card(qx[4], RY3, RW3, RH3, "eng", "9 · Che, xuất, kiểm tra", "lxml · Pillow · PyMuPDF",
       ["DOCX: thay chữ trong XML", "PDF/ảnh: thay pixel → PDF (R1)", "Lan che mọi lần xuất hiện", "Còn rò rỉ sau che → 422"])
q.card(qx[5], RY3, RW3, RH3, "db", "10 · Trả tệp, ghi nhật ký", "PostgreSQL 16 · HMAC-SHA256",
       ["Phiên RAM tự hết hạn", "audit_logs: số lượng theo loại", "và theo nguồn (dự kiến)", "Không lưu giá trị gốc (Q14)"])
for (a_, b_, lab, t) in [(440, 519, "HTTP", "Từ Tải tệp lên tới Cổng vào API: HTTP"),
                         (880, 959, "RAM", "Từ Cổng vào API tới Đọc và kiểm tra tệp: nội dung trong RAM"),
                         (1320, 1399, "văn bản", "Từ Đọc và kiểm tra tệp tới Nhận diện ba nguồn: văn bản kèm vị trí")]:
    q.arrow(a_, 324, b_, 324, t)
    q.alabel((a_ + b_) // 2, 296, lab, 64 if lab == "văn bản" else 48)
QSRC = [x + QW // 2 for x in QX]
q.line(QSRC[3], 404, QSRC[3], 476)
q.line(QSRC[0], 476, QSRC[3], 476)
for i, sx in enumerate(QSRC):
    q.arrow(sx, 480, sx, 567, ["Từ Nhận diện vào Nguồn 1: luật và regex", "Từ Nhận diện vào Nguồn 2: GLiNER",
                              "Từ Nhận diện vào Nguồn 3: OpenMed", "Từ Nhận diện vào Nhãn của phòng ban"][i])
for sx in QSRC:
    q.line(sx, 718, sx, 776)
c5 = qx[0] + RW3 // 2
q.line(c5, 776, QSRC[3], 776)
q.arrow(c5, 780, c5, RY3 - 1, "Từ ba nguồn vào Fusion: ứng viên kèm nguồn")
q_lab = ["Từ Fusion tới Bộ luật: các cụm ứng viên", "Từ Bộ luật tới Định tuyến: kết quả đã chọn",
         "Từ Định tuyến tới Người dùng duyệt: phần tự che, mục gắn cờ, mục cần duyệt",
         "Từ Người dùng duyệt tới Che, xuất, kiểm tra: mục đã duyệt", "Từ Che, xuất, kiểm tra tới Trả tệp: bản che"]
for i in range(5):
    q.arrow(qx[i] + RW3, RY3 + RH3 // 2, qx[i + 1] - 1, RY3 + RH3 // 2, q_lab[i])
q.text(80, 208, "① VÀO HỆ THỐNG VÀ ĐỌC TỆP")
q.text(280, 528, "② BA NGUỒN + NHÃN PHÒNG BAN · SONG SONG", 12, 600, "#5b3aa0")
q.text(226, 828, "③ FUSION → BỘ LUẬT → ĐỊNH TUYẾN → NGƯỜI DUYỆT → CHE → TRẢ TỆP")
q.legend(1100, 64, [("user", "Trình duyệt", 130), ("api", "API", 80), ("eng", "Engine", 100), ("lai", "Mới theo Q17", 150), ("db", "CSDL", 90)], 130)
q.save()

# ---- 8. Fusion và bộ luật (chi tiết) ---------------------------------
f = Board("LaiFusion.dc.html", 1840, 1210, "Fusion và bộ luật · gom, chọn, định tuyến",
          "Chi tiết bước 5–7 của kiến trúc lai (Q17). Fusion chỉ gom các kết quả chồng nhau và ghi nguồn; bộ luật mới chấm và chọn, "
          "vì điểm tin cậy của hai mô hình khác thang và tiêu chí 'tốt hơn' cần luật. Ví dụ đều là dữ liệu giả. Chưa triển khai.")
f.text(80, 196, "① KHI CẢ HAI MÔ HÌNH CÙNG RA KẾT QUẢ · FUSION GOM, CHƯA CHỌN")
f.text(680, 196, "② BỘ LUẬT CHỌN · XÉT LẦN LƯỢT")
f.text(1200, 196, "③ ĐỊNH TUYẾN")
FA = [230, 400, 570, 740]
f.card(80, FA[0], 560, 150, "lai", "1 · Trùng y hệt", "Cùng vị trí, cùng loại",
       ["Ví dụ: cả hai mô hình ra “Trần Thị Mai” là họ tên", "Fusion gộp thành một mục, ghi “cả hai cùng thấy”", "Tín hiệu mạnh nhất → tự che"])
f.card(80, FA[1], 560, 150, "lai", "2 · Cùng loại, lệch ranh giới", "Lồng nhau hoặc chồng một phần",
       ["GLiNER: “NGUYỄN VĂN AN”, điểm 0,35 (dưới ngưỡng)", "OpenMed: “GUYỄN VĂN AN” (mất chữ đầu)",
        "Luật chọn khoảng đúng đầu, cuối từ → kết quả của GLiNER", "Hai mô hình cùng thấy → tự che"])
f.card(80, FA[2], 560, 150, "lai", "3 · Cùng chỗ, khác loại", "Ký tự che như nhau; chỉ đổi nhãn và F2",
       ["GLiNER: “Sao Mai” là tổ chức; OpenMed: họ tên", "Có “Công ty”, “TNHH” → tổ chức; có “Ông”, “Họ và tên:” → họ tên",
        "Không rõ → giữ theo hạng loại, gắn cờ"])
f.card(80, FA[3], 560, 150, "lai", "4 · Chồng một phần, khác loại", "Ví dụ: địa chỉ nuốt cả mã số thuế phía sau",
       ["Cắt số định danh ra khỏi địa chỉ", "(như _carve_identifiers đang làm cho regex)", "Phần còn lại giữ loại địa chỉ; mã số thuế qua kiểm tra"])
FB = [230 + 126 * i for i in range(6)]
crit = [("1 · Qua kiểm tra hợp lệ", "Luhn, mã số thuế, CCCD, SĐT, email: khoảng qua kiểm tra thắng"),
        ("2 · Hai mô hình cùng chọn", "Ranh giới cả GLiNER và OpenMed cùng chọn thắng"),
        ("3 · Ranh giới sạch", "Đúng đầu/cuối từ; không dính “Ông”, “Bên A”; không vắt dòng"),
        ("4 · Nhãn trường đứng trước", "“Họ và tên:”, “Địa chỉ:”, “MST:” quyết định loại"),
        ("5 · Ưu tiên nguồn theo loại", "Ví dụ tổ chức, địa chỉ → GLiNER; ngày sinh → OpenMed. Chốt trên tập phát triển"),
        ("6 · Không quyết được", "Che phủ cả hai khoảng, gắn cờ cho người duyệt xem trước")]
for i, (t_, d_) in enumerate(crit):
    f.card(680, FB[i], 480, 96, "res" if i == 5 else "eng", t_, [], [d_])
for i in range(5):
    f.arrow(920, FB[i] + 96, 920, FB[i + 1] - 1, f"Từ tiêu chí {i + 1} sang tiêu chí {i + 2}: chưa quyết được")
f.card(1200, 230, 560, 210, "web", "Tự che", "Không cần bấm; người dùng vẫn xem và bỏ được",
       ["Luật + kiểm hợp lệ bắt được (như hiện tại)", "GLiNER đạt ngưỡng 0,50 / 0,50 / 0,45 (như hiện tại)",
        "OpenMed thấy loại số và qua kiểm hợp lệ", "Hai mô hình cùng thấy, kể cả GLiNER dưới ngưỡng", "Luật quét bổ sung chỗ cả hai sót"])
f.card(1200, 470, 560, 150, "res", "Tự che + gắn cờ", "Bảo mật trước",
       ["Xung đột ranh giới hoặc loại không quyết được", "Che phủ cả hai khoảng", "Người duyệt xem nhóm này trước tiên"])
f.card(1200, 650, 560, 170, "user", "Cần người duyệt", "Chưa che cho tới khi người dùng bấm Che",
       ["Chỉ một mô hình thấy, loại chữ (họ tên, địa chỉ, tổ chức)", "và không qua kiểm tra nào",
        "Khung “Cần bạn xem lại”: Che / Bỏ qua / Che hết", "Như khung lớp 2 hiện nay"])
f.text(1200, 840, "Phần tự che cũ giữ nguyên, các dòng mới chỉ thêm: xét theo ký tự, bản lai không che ít hơn bản hiện tại "
       "(cần test hồi quy và số đo xác nhận).", 13, 400, "#4a4f55", 0, nowrap=False, width=560, lh=20)
f.text(80, 980, "LƯU Ý KHI HIỆN THỰC")
f.card(80, 1010, 540, 140, "db", "Điểm tin cậy khác thang", "Không chọn theo điểm giữa hai mô hình",
       ["GLiNER chấm cả cụm; OpenMed lấy trung bình theo mảnh từ.", "Chỉ so điểm trong cùng một mô hình. Muốn so giữa hai",
        "mô hình phải hiệu chỉnh trên dữ liệu có nhãn (VL03 quá nhỏ)."])
f.card(650, 1010, 540, 140, "db", "Không dùng lại nguyên hàm gộp cũ", "detect._resolve_overlaps",
       ["Hàm cũ ưu tiên regex rồi khoảng dài hơn, sau mới tới điểm:", "khoảng lệch biên của OpenMed sẽ thắng khoảng đúng của GLiNER.",
        "Luồng cũ giữ hàm này; cụm có hai mô hình dùng bộ chọn mới."])
f.card(1220, 1010, 540, 140, "db", "Khi nào thêm một khoảng làm F2 tăng", "F2 = 5TP / (5TP + 4FN + FP)",
       ["Mỗi khoảng thêm cộng 1 vào mẫu; đúng thì cộng 5 vào tử.", "F2 chỉ tăng khi độ chính xác chặt của phần thêm > F2/5:",
        "≈ 14% trên dữ liệu thật, ≈ 18% trên VL03."])
f.legend(1100, 64, [("lai", "Fusion", 100), ("eng", "Bộ luật", 100), ("web", "Tự che", 100), ("res", "Tự che + cờ", 130), ("user", "Cần duyệt", 120)], 130)
f.save()

# ---- 9. Luồng nhân viên (lai) ----------------------------------------
v = Board("LaiUserFlow.dc.html", 1700, 1440, "Luồng nhân viên che một tài liệu · nhận diện lai",
          "Giống luồng hiện tại ở phần đăng nhập và tải tệp. Khác ở bước quét (ba nguồn → Fusion → bộ luật → định tuyến) và bước duyệt "
          "(phần tự che có ghi nguồn, mục gắn cờ, khung “Cần bạn xem lại”). " + LAI_NOTE)
v.text(84, 172, "PHẦN 1 · VÀO HỆ THỐNG VÀ QUÉT TÀI LIỆU")
vy1 = lanes(v, 200, ["NGƯỜI DÙNG", "GIAO DIỆN WEB", "API + ENGINE"])
vc1 = [y + CARDH // 2 for y in vy1]
v.card(CX[0], vy1[0], CW, CARDH, "human", "1 · Mở ViGuard", "Mo-ViGuard.cmd", ["Docker đã chạy sẵn, không build", "Edge mở 127.0.0.1:8080"])
v.card(CX[1], vy1[1], CW, CARDH, "user", "2 · Đăng nhập", "React 19 · fetch", ["Tên đăng nhập + mật khẩu", "POST /api/auth/login", "Vé JWT chỉ giữ trong RAM"])
v.card(CX[2], vy1[2], CW, CARDH, "api", "3 · Xác thực", "Argon2id · PyJWT HS256", ["Sai 5 lần/15 phút → 429", "Trả vé 30 phút, vai trò,", "phòng ban (dept_id)"])
v.card(CX[3], vy1[1], CW, CARDH, "user", "4 · Chọn tệp", "FormData · ≤ 20 MB", ["DOCX · PDF · ảnh · XLSX", "Chọn chính sách phòng ban", "Chọn chế độ che"])
v.card(CX[4], vy1[2], CW, CARDH, "lai", "5 · Quét tài liệu", "POST /api/files/scan",
       ["Đọc tệp (OCR nếu là ảnh)", "Luật + GLiNER + OpenMed", "Fusion → bộ luật → định tuyến", "Gợi ý vùng chữ ký (S2)"])
hop(v, CX[0], vc1[0], CX[1], vc1[1], "Từ Mở ViGuard tới Đăng nhập: mở trang")
hop(v, CX[1], vc1[1], CX[2], vc1[2], "Từ Đăng nhập tới Xác thực: tên đăng nhập và mật khẩu")
hop(v, CX[2], vc1[2], CX[3], vc1[1], "Từ Xác thực tới Chọn tệp: vé JWT")
hop(v, CX[3], vc1[1], CX[4], vc1[2], "Từ Chọn tệp tới Quét tài liệu: tệp, chính sách và chế độ che")
VP2 = 200 + 3 * LANEH + 70
v.text(84, VP2 - 28, "PHẦN 2 · DUYỆT, CHE VÀ XUẤT")
vy2 = lanes(v, VP2, ["NGƯỜI DÙNG", "GIAO DIỆN WEB", "API + ENGINE"])
vc2 = [y + CARDH // 2 for y in vy2]
v.card(CX[0], vy2[1], CW, CARDH, "lai", "6 · Duyệt kết quả", "React 19 · xem trước PDF",
       ["Tự che: xem nguồn, bỏ nếu nhầm", "Mục gắn cờ: xem trước tiên", "Cần xem lại: Che / Bỏ qua", "PDF/ảnh: vẽ vùng, duyệt trang"])
v.card(CX[1], vy2[2], CW, CARDH, "eng", "7 · Che và xuất", "POST /api/files",
       ["Chỉ che mục đã duyệt", "Lan che mọi lần xuất hiện", "Quét lại gói: còn sót → 422", "PDF/ảnh: thay pixel → PDF mới"])
v.card(CX[2], vy2[1], CW, CARDH, "user", "8 · Nhận bản che", "Tải xuống · tên tệp cố định", ["DELETE /api/files/preview", "Phiên RAM tự hết hạn"])
v.card(CX[3], vy2[0], CW, CARDH, "human", "9 · Mang tệp đi", "Đối tác · công cụ AI", ["Che một chiều (Q14)", "Chưa có khôi phục"])
v.card(CX[3], vy2[2], CW, CARDH, "db", "Nhật ký kiểm toán", "audit_logs · HMAC-SHA256",
       ["Mỗi lần quét, xuất: ghi số", "lượng theo loại (và nguồn,", "dự kiến). Không lưu giá trị gốc"], dashed=True)
v.card(CX[4], vy2[2], CW, CARDH, "dev", "Hệ thống từ chối", "Mã lỗi trả về",
       ["413: tệp > 20 MB", "415: định dạng lạ", "422: macro, nhúng, còn rò rỉ", "401/429: sai vé, sai mật khẩu"])
hop(v, CX[0], vc2[1], CX[1], vc2[2], "Từ Duyệt kết quả tới Che và xuất: các mục đã duyệt")
hop(v, CX[1], vc2[2], CX[2], vc2[1], "Từ Che và xuất tới Nhận bản che: tệp đã che")
hop(v, CX[2], vc2[1], CX[3], vc2[0], "Từ Nhận bản che tới Mang tệp đi: tệp đã che")
vbx = CX[4] + CW // 2
vgy = 200 + 3 * LANEH + 30
v.bent([(vbx, vy1[2] + CARDH), (vbx, vgy), (CX[0] + CW // 2, vgy), (CX[0] + CW // 2, vy2[1] - 1)],
       "Từ Quét tài liệu tới Duyệt kết quả: phần tự che, mục gắn cờ, mục cần duyệt, vùng chữ ký")
v.alabel((vbx + CX[0] + CW // 2) // 2, vgy + 10, "kết quả quét: phần tự che (kèm nguồn), mục gắn cờ, mục cần duyệt, vùng ký", 560)
v.legend(1100, 64, [("human", "Người dùng", 130), ("user", "Trình duyệt", 130), ("api", "API", 80), ("eng", "Engine", 100), ("lai", "Mới (Q17)", 120)], 130)
v.save()

# ---- 10. Tổng quan gọn (lai) -----------------------------------------
# Tiêu đề, bỏ dòng mô tả và dòng ghi chú cuối: theo chỉnh tay của trưởng nhóm trên canvas 11/12
z = Board("LaiSimple.dc.html", 1900, 760, "ViGuard - nhận diện lai (tổng quan)", "")
z.band(64, 190, 1772, 470, "#fbfbf8", "#bdb9ad")


def scard(b, x, y, w, hh, kind, title, sub, size=18):
    fill, border, tcol = C[kind]
    b.cards.append(
        f'<div style="position: absolute; left: {x}px; top: {y}px; width: {w}px; height: {hh}px; box-sizing: border-box; padding: 10px; '
        f'display: flex; align-items: center; justify-content: center; text-align: center; background: {fill}; border: 1.5px solid {border}; '
        f'border-radius: 12px"><span><b style="font-size: {size}px; line-height: {size + 6}px; color: {INK}">{esc(title)}</b><br>'
        f'<span style="font-size: 13px; line-height: 18px; font-weight: 700; color: {tcol}">{esc(sub)}</span></span></div>')


ZX = [90 + 222 * i for i in range(8)]
ZW, ZM = 172, 410
scard(z, ZX[0], 355, ZW, 110, "user", "Người dùng", "Trình duyệt · React")
scard(z, ZX[1], 355, ZW, 110, "api", "Web + API", "nginx · FastAPI")
scard(z, ZX[2], 262, ZW, 80, "eng", "Luật", "regex · kiểm hợp lệ", 16)
scard(z, ZX[2], 370, ZW, 80, "lai", "GLiNER", "giữ cả dưới ngưỡng", 16)
scard(z, ZX[2], 478, ZW, 80, "lai", "OpenMed", "nguồn thứ ba", 16)
scard(z, ZX[3], 355, ZW, 110, "lai", "Fusion", "gom cụm, ghi nguồn")
scard(z, ZX[4], 355, ZW, 110, "lai", "Bộ luật ViGuard", "chấm, chọn, bổ sung")
scard(z, ZX[5], 355, ZW, 110, "lai", "Định tuyến", "tự che hay hỏi người")
scard(z, ZX[6], 262, ZW, 110, "web", "Tự che", "có căn cứ")
scard(z, ZX[6], 448, ZW, 110, "user", "Người duyệt", "chỉ một mô hình thấy")
scard(z, ZX[7], 355, ZW, 110, "eng", "Bản che", "một chiều, đã kiểm tra")
z.arrow(ZX[0] + ZW, ZM, ZX[1] - 1, ZM, "Từ Người dùng tới Web và API: HTTP")
z.line(ZX[2] - 23, 302, ZX[2] - 23, 518)
z.arrow(ZX[1] + ZW, ZM, ZX[2] - 1, ZM, "Từ Web và API tới GLiNER")
z.arrow(ZX[2] - 23, 302, ZX[2] - 1, 302, "Từ Web và API tới Luật")
z.arrow(ZX[2] - 23, 518, ZX[2] - 1, 518, "Từ Web và API tới OpenMed")
z.line(ZX[2] + ZW, 302, ZX[3] - 23, 302)
z.line(ZX[2] + ZW, 518, ZX[3] - 23, 518)
z.line(ZX[3] - 23, 302, ZX[3] - 23, 518)
z.arrow(ZX[2] + ZW, ZM, ZX[3] - 1, ZM, "Từ ba nguồn tới Fusion")
z.arrow(ZX[3] + ZW, ZM, ZX[4] - 1, ZM, "Từ Fusion tới Bộ luật ViGuard")
z.arrow(ZX[4] + ZW, ZM, ZX[5] - 1, ZM, "Từ Bộ luật tới Định tuyến")
z.line(ZX[5] + ZW, ZM, ZX[6] - 23, ZM)
z.line(ZX[6] - 23, 317, ZX[6] - 23, 503)
z.arrow(ZX[6] - 23, 317, ZX[6] - 1, 317, "Từ Định tuyến tới Tự che")
z.arrow(ZX[6] - 23, 503, ZX[6] - 1, 503, "Từ Định tuyến tới Người duyệt")
z.line(ZX[6] + ZW, 317, ZX[7] - 23, 317)
z.line(ZX[6] + ZW, 503, ZX[7] - 23, 503)
z.line(ZX[7] - 23, 317, ZX[7] - 23, 503)
z.arrow(ZX[7] - 23, ZM, ZX[7] - 1, ZM, "Từ Tự che và Người duyệt tới Bản che")
z.text(88, 204, "MỘT MÁY · KHÔNG CẦN MẠNG")
z.save()

for w_ in WARN:
    print("CẢNH BÁO", w_)
cj = {"v": 3, "createdOnFiles": {"v": 1, "at": "2026-12-10T12:00:00Z"}, "title": "Kiến trúc hệ thống ViGuard", "launch": {"view": "canvas"}, "pages": [],
      "boards": {"LaiMain.dc.html": {"x": 0, "y": 0, "w": 2012, "h": 1230, "title": "Lai (Q17) · Kiến trúc hệ thống"},
                 "LaiPipeline.dc.html": {"x": 2092, "y": 0, "w": 1840, "h": 1140, "title": "Lai (Q17) · Luồng xử lý một tài liệu"},
                 "LaiSimple.dc.html": {"x": 4012, "y": 0, "w": 1900, "h": 760, "title": "Lai (Q17) · Tổng quan gọn"},
                 "LaiUserFlow.dc.html": {"x": 0, "y": 1740, "w": 1700, "h": 1440, "title": "Lai (Q17) · Luồng nhân viên"},
                 "LaiFusion.dc.html": {"x": 1780, "y": 1740, "w": 1840, "h": 1210, "title": "Lai (Q17) · Fusion và bộ luật"},
                 "Main.dc.html": {"x": 0, "y": 3300, "w": 2012, "h": 1620, "title": "Hiện trạng · Kiến trúc hệ thống"},
                 "Pipeline.dc.html": {"x": 2092, "y": 3300, "w": 1700, "h": 1110, "title": "Hiện trạng · Luồng xử lý một tài liệu"},
                 "Simple.dc.html": {"x": 3872, "y": 3300, "w": 1500, "h": 760, "title": "Hiện trạng · Tổng quan gọn"},
                 "UserFlow.dc.html": {"x": 0, "y": 5040, "w": 1700, "h": 1440, "title": "Hiện trạng · Luồng nhân viên"},
                 "AdminFlow.dc.html": {"x": 1780, "y": 5040, "w": 1700, "h": 880, "title": "Luồng quản trị chính sách (không đổi)"}},
      "order": ["LaiMain.dc.html", "LaiPipeline.dc.html", "LaiFusion.dc.html", "LaiUserFlow.dc.html", "LaiSimple.dc.html",
                "Main.dc.html", "Pipeline.dc.html", "Simple.dc.html", "UserFlow.dc.html", "AdminFlow.dc.html"],
      "notes": {}, "designSystems": []}
json.dump(cj, open(os.path.join(CANVAS, "project", "canvas.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("xong", OUT)
