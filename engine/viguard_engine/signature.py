"""S2: đề xuất vùng chữ ký trên trang PDF/ảnh quét.

Chữ ký tay là nét mực, OCR không đọc ra chữ, nên không có thực thể nào trỏ tới nó. Ngữ cảnh lấy từ các dòng
chữ đi kèm ("ĐẠI DIỆN BÊN A", "(Ký, ghi rõ họ tên)"; xem signature_anchors) rồi tìm VẾT MỰC không phải chữ ở
quanh đó:
  - PDF có ảnh nhúng: ảnh nằm gần dòng điểm neo là ứng viên.
  - Trang quét: trong cửa sổ quanh dòng điểm neo, xóa các vùng chữ đã đọc chắc chắn, phần mực còn lại (bỏ nét
    kẻ mảnh và hạt bụi) gộp thành một hộp.
Kết quả chỉ là ĐỀ XUẤT: người duyệt thấy hộp trên trang, bỏ hoặc giữ; hộp giữ lại đi qua đường che pixel R1 như
vùng vẽ tay. Không tự che khi người dùng chưa xác nhận từng trang.
"""

from __future__ import annotations

import io
from collections import deque

from .signature_anchors import is_anchor, is_caption

REACH = 0.16               # chiều cao cửa sổ tìm, theo tỉ lệ chiều cao trang (khoảng 4,7 cm trên A4)
HALF_WIDTH = 0.24          # nửa chiều rộng cửa sổ quanh điểm neo, theo tỉ lệ chiều rộng trang
INK_LEVEL = 220            # ô (đã lấy trung bình) tối hơn mức này tính là có mực
MIN_INK_CELLS = 12
MAX_REGION_AREA = 0.10     # hộp chiếm quá 10% trang: thường là khung bảng, không phải chữ ký
MAX_ANCHORS_PER_PAGE = 12
TARGET_WIDTH = 300         # số ô theo chiều ngang của cả trang khi phân tích mực
RULE_RUN = 24              # đoạn thẳng liền dài từ ngần này ô trở lên và mảnh là nét kẻ (khung bảng, đường ký), không phải chữ ký


def _reliable_text(unit) -> bool:
    """Vùng chữ coi là chữ thật (không phải nét ký bị OCR đọc ra ký tự rác)."""
    letters = sum(c.isalpha() for c in unit.text)
    return letters >= 2 and (unit.score is None or unit.score >= 0.8)


def _overlap(a, b) -> float:
    x0, y0, x1, y1 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, x1 - x0) * max(0.0, y1 - y0)
    small = min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1]))
    return inter / small if small > 0 else 0.0


def _clamp(box, pad=0.0):
    x0, y0, x1, y1 = box
    out = [max(0.0, x0 - pad), max(0.0, y0 - pad), min(1.0, x1 + pad), min(1.0, y1 + pad)]
    return out if out[0] < out[2] and out[1] < out[3] else None


def _windows(anchor, anchors):
    """Các cửa sổ (x0, y0, x1, y1) có thể chứa chữ ký của một dòng điểm neo."""
    x0, y0, x1, y1 = anchor.box
    cx = (x0 + x1) / 2
    half = HALF_WIDTH
    for other in anchors:
        if other is anchor:
            continue
        ox = (other.box[0] + other.box[2]) / 2
        if abs(other.box[1] - y0) < 0.03 and abs(ox - cx) > 0.05:  # cột ký bên cạnh
            half = min(half, abs(ox - cx) / 2 - 0.01)
    half = max(half, 0.08)
    wx0, wx1 = max(0.0, cx - half), min(1.0, cx + half)
    out = [(wx0, y1, wx1, min(1.0, y1 + REACH))]
    if is_caption(anchor.text):  # "(Ký, ghi rõ họ tên)": chữ ký nằm phía trên dòng này
        out.append((wx0, max(0.0, y0 - REACH), wx1, y0))
    return [w for w in out if w[2] > w[0] and w[3] > w[1]]


def _strip_rules(ink: set, cols: int, rows: int) -> set:
    """Bỏ nét kẻ mảnh, thẳng, dài: nếu chúng chạm nhau (góc khung bảng) thì sẽ thành một khối giống chữ ký."""
    out = set(ink)

    def thin(cells, across):  # hai bên đoạn (cách 3 ô) gần như trống
        return all(sum((c[0] + dx, c[1] + dy) in ink for c in cells) < 0.4 * len(cells)
                   for dx, dy in across)

    for y in range(rows):
        x = 0
        while x < cols:
            if (x, y) not in ink:
                x += 1
                continue
            start = x
            while x < cols and (x, y) in ink:
                x += 1
            run = [(i, y) for i in range(start, x)]
            if len(run) >= RULE_RUN and thin(run, ((0, -3), (0, 3))):
                out -= {(i, j) for i, _ in run for j in (y - 1, y, y + 1)}
    for x in range(cols):
        y = 0
        while y < rows:
            if (x, y) not in ink:
                y += 1
                continue
            start = y
            while y < rows and (x, y) in ink:
                y += 1
            run = [(x, j) for j in range(start, y)]
            if len(run) >= RULE_RUN and thin(run, ((-3, 0), (3, 0))):
                out -= {(i, j) for _, j in run for i in (x - 1, x, x + 1)}
    return out


def _ink_box(gray, page_size, window, texts):
    """Hộp bao các vết mực không phải chữ trong cửa sổ, hoặc None."""
    from PIL import Image, ImageDraw

    width, height = page_size
    px = [round(window[0] * width), round(window[1] * height), round(window[2] * width), round(window[3] * height)]
    if px[2] - px[0] < 8 or px[3] - px[1] < 8:
        return None
    crop = gray.crop(px)
    draw = ImageDraw.Draw(crop)
    for t in texts:
        pad = 0.004
        draw.rectangle((round((t[0] - pad) * width) - px[0], round((t[1] - pad) * height) - px[1],
                        round((t[2] + pad) * width) - px[0], round((t[3] + pad) * height) - px[1]), fill=255)
    cell = max(1, width // TARGET_WIDTH)
    cols, rows = max(1, crop.width // cell), max(1, crop.height // cell)
    small = crop.resize((cols, rows), Image.BOX)
    data = small.load()
    ink = {(x, y) for y in range(rows) for x in range(cols) if data[x, y] < INK_LEVEL}
    ink = _strip_rules(ink, cols, rows)
    if len(ink) < MIN_INK_CELLS:
        return None
    seen, kept = set(), []
    for start in ink:
        if start in seen:
            continue
        queue, comp = deque([start]), [start]
        seen.add(start)
        while queue:
            x, y = queue.popleft()
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    n = (x + dx, y + dy)
                    if n in ink and n not in seen:
                        seen.add(n)
                        queue.append(n)
                        comp.append(n)
        xs, ys = [c[0] for c in comp], [c[1] for c in comp]
        w, h = max(xs) - min(xs) + 1, max(ys) - min(ys) + 1
        thin_line = (h <= 2 and w >= 8 * h) or (w <= 2 and h >= 8 * w)
        if len(comp) >= 3 and not thin_line:
            kept.append((min(xs), min(ys), max(xs) + 1, max(ys) + 1, len(comp)))
    if sum(k[4] for k in kept) < MIN_INK_CELLS:
        return None
    ux0, uy0 = min(k[0] for k in kept), min(k[1] for k in kept)
    ux1, uy1 = max(k[2] for k in kept), max(k[3] for k in kept)
    return [(px[0] + ux0 * cell) / width, (px[1] + uy0 * cell) / height,
            (px[0] + ux1 * cell) / width, (px[1] + uy1 * cell) / height]


def _merge(candidates):
    """Gộp các hộp chồng nhau (cùng một chữ ký tìm thấy từ hai điểm neo)."""
    merged: list[dict] = []
    for c in sorted(candidates, key=lambda c: (c["box"][1], c["box"][0])):
        for m in merged:
            if _overlap(m["box"], c["box"]) > 0.3:
                m["box"] = [min(m["box"][0], c["box"][0]), min(m["box"][1], c["box"][1]),
                            max(m["box"][2], c["box"][2]), max(m["box"][3], c["box"][3])]
                break
        else:
            merged.append(dict(c))
    return merged


def suggest_signature_regions(doc) -> list[dict]:
    """Danh sách {"page", "box", "kind": "signature", "source": "image"|"ink", "label"} đề xuất cho người duyệt."""
    try:
        from PIL import Image
    except ImportError:
        return []
    regions: list[dict] = []
    for number, page in enumerate(doc.pages):
        units = [u for u in doc.units if u.page == number and u.box]
        anchors = [u for u in units if is_anchor(u.text)][:MAX_ANCHORS_PER_PAGE]
        if not anchors:
            continue
        candidates: list[dict] = []
        for image_box in getattr(page, "image_boxes", []):
            w, h = image_box[2] - image_box[0], image_box[3] - image_box[1]
            if w > 0.5 or h > 0.25:  # cả trang quét hoặc hình minh họa lớn: không phải chữ ký
                continue
            for a in anchors:
                cx = (a.box[0] + a.box[2]) / 2
                if (image_box[1] <= a.box[3] + REACH and image_box[3] >= a.box[1] - REACH
                        and image_box[0] <= cx + HALF_WIDTH + 0.06 and image_box[2] >= cx - HALF_WIDTH - 0.06):
                    box = _clamp(image_box, 0.004)
                    if box:
                        candidates.append({"box": box, "source": "image"})
                    break
        reliable = [u.box for u in units if _reliable_text(u)]
        gray = None
        for a in anchors:
            for window in _windows(a, anchors):
                if gray is None:
                    with Image.open(io.BytesIO(page.png)) as source:
                        gray = source.convert("L")
                box = _ink_box(gray, (page.width, page.height), window, reliable)
                box = _clamp(box, 0.006) if box else None
                if box and (box[2] - box[0]) * (box[3] - box[1]) <= MAX_REGION_AREA:
                    candidates.append({"box": box, "source": "ink"})
        for m in _merge(candidates)[:6]:
            if (m["box"][2] - m["box"][0]) * (m["box"][3] - m["box"][1]) <= MAX_REGION_AREA:
                regions.append({"page": number, "box": [round(v, 4) for v in m["box"]], "kind": "signature",
                                "source": m["source"], "label": "Chữ ký (đề xuất)"})
    return regions
