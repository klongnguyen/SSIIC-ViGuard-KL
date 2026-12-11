"""Lọc nhiễu hiển thị sau khi engine nhận diện (12/12): bớt chỗ bắt nhầm mà người duyệt phải bấm bỏ qua.

Đặt ở backend, không ở engine, để mã engine (và khóa cấu hình eval/cau_hinh_lai.khoa.json) giữ nguyên; số đo của engine
không gồm bộ lọc này. Chỉ lọc ba loại do mô hình đoán (HO_TEN, TO_CHUC, DIA_CHI); loại có kiểm tra hợp lệ (SDT, CCCD, MST...) không đụng tới.

Ba quy tắc:
  1. Mã trường Word ("MERGEFIELD", "HO_VA_TEN") không phải dữ liệu: bỏ khỏi cả danh sách tự che và danh sách cần xem lại.
  2. Cụm cố định của văn bản hành chính (quốc hiệu, tiêu ngữ, tiêu đề biên bản, "Ký và ghi rõ họ tên"...): bỏ khi gần như nằm hết trong cụm.
  3. Họ tên chỉ nằm trong danh sách cần xem lại (chưa che): bỏ khi âm tiết đầu không phải họ người Việt thường gặp,
     trừ khi liền trước có danh xưng/nhãn ("ông", "Họ và tên:", "Giám đốc"...). Không áp dụng cho danh sách tự che, nên không làm lộ thêm.
"""

from __future__ import annotations

import os
import re
import unicodedata
from typing import Any, TypeVar

T = TypeVar("T")

_LOAI_DO_MO_HINH = frozenset({"HO_TEN", "TO_CHUC", "DIA_CHI"})


def _gap(text: str) -> str:
    """Bỏ dấu và hạ chữ, giữ nguyên độ dài (mỗi ký tự NFC thành đúng một ký tự) để vị trí vẫn khớp."""
    out = []
    for ch in text:
        base = unicodedata.normalize("NFD", ch)[0].lower()
        out.append("d" if base == "đ" else base)
    return "".join(out)


# --- 1. Mã trường Word ---

_TU_KHOA_TRUONG = frozenset({
    "MERGEFIELD", "MERGEFORMAT", "MERGEREC", "FORMTEXT", "FORMCHECKBOX", "FORMDROPDOWN", "DOCPROPERTY", "DOCVARIABLE",
    "NUMPAGES", "SECTIONPAGES", "PAGEREF", "STYLEREF", "SEQ", "TOC", "XE", "INCLUDETEXT", "AUTOTEXT", "MACROBUTTON",
    "CHARFORMAT", "LASTSAVEDBY", "SAVEDATE", "CREATEDATE", "PRINTDATE", "EDITTIME", "NEXTIF", "SKIPIF", "FILENAME",
})
# Tên trường kiểu HO_VA_TEN, NƠI_Ở_HIỆN_NAY, MST_cá_nhân: một khối liền, có gạch dưới, không có @ (email thật có thể có gạch dưới)
_TEN_TRUONG = re.compile(r"[^\W\d]\w*(?:_\w+)+")


def _la_ma_truong(text: str) -> bool:
    t = text.strip()
    return t in _TU_KHOA_TRUONG or ("@" not in t and _TEN_TRUONG.fullmatch(t) is not None)


# --- 2. Cụm cố định ---

_CUM_CO_DINH = [
    r"cong hoa xa hoi chu nghia viet nam",
    r"doc lap\s*[-–—]*\s*tu do\s*[-–—]*\s*hanh phuc",
    r"[-–—o0]{3,}\s*doc lap",
    r"hanh phuc\s*[-–—o0]{3,}",
    r"bien ban nghiem thu(?: va thanh ly)?(?: hop dong)?(?: dich vu)?",
    r"bien ban thanh ly(?: hop dong)?(?: dich vu)?",
    r"nghiem thu va thanh ly",
    r"thanh ly hop dong",
    r"hop dong dich vu",
    r"dai dien (?:cua )?ben\s*(?:su dung|cung cap|mua|ban|thue|cho thue)?(?: dich vu)?(?:\s*\(ben [a-e]\))?",
    r"ben (?:su dung|cung cap) dich vu(?:\s*\(ben [a-e]\))?",
    r"ky(?:,)? (?:va )?ghi ro ho (?:va )?ten",
    r"ho (?:va )?ten",
    r"chu ky",
    r"dong dau",
    r"nguoi dai dien theo phap luat",
    r"tong giam doc",
    r"giam doc",
    r"ke toan truong",
]
_CUM_CO_DINH_RE = re.compile(r"(?<!\w)(?:" + "|".join(f"(?:{c})" for c in _CUM_CO_DINH) + r")(?!\w)")
_TI_LE_TRONG_CUM = 0.8


def _khoang_cum(gap_text: str) -> list[tuple[int, int]]:
    return [m.span() for m in _CUM_CO_DINH_RE.finditer(gap_text)]


def _trong_cum(start: int, end: int, khoang: list[tuple[int, int]]) -> bool:
    dai = end - start
    if dai <= 0:
        return False
    trong = sum(max(0, min(end, b) - max(start, a)) for a, b in khoang)
    return trong / dai >= _TI_LE_TRONG_CUM


# --- 3. Họ tên ---

# Họ người Việt thường gặp, đã bỏ dấu và hạ chữ (so với âm tiết đầu của tên, cũng đủ cho văn bản không dấu)
_HO = frozenset("""
nguyen tran le pham hoang huynh phan vu vo dang bui do ho ngo duong ly doan dinh luong trinh ta mai cao lam ha chau to
quach thai truong chu tang luu kim tu diep mac phung vuong giang trieu khuc bach lai lo hua nghiem than dao dong quan
tieu ton cung thach luc han lieu du kieu nong ninh vien tong tao ung
""".split())

# Danh xưng hoặc nhãn đứng liền trước họ tên (xét trên chữ đã bỏ dấu, 40 ký tự cuối trước khoảng)
_TRUOC_HO_TEN = re.compile(
    r"(?:ong|ba|anh|chi|co|chu|bac|mr\.?|mrs\.?|ms\.?|ho\s*(?:va\s*)?ten|ten|dai\s*dien|giam\s*doc|tong\s*giam\s*doc|chu\s*tich"
    r"|ke\s*toan(?:\s*truong)?|nguoi\s*lien\s*he|nguoi\s*ky|nguoi\s*nhan|nguoi\s*gui)\s*[:\-–]?\s*$"
)


def _co_danh_xung_truoc(text_gap: str, start: int) -> bool:
    return _TRUOC_HO_TEN.search(text_gap[max(0, start - 40):start]) is not None


def _ho_hop_le(span_text: str) -> bool:
    first = re.match(r"[^\W\d_]+", span_text.strip())
    return first is not None and _gap(first.group()) in _HO


# --- Giao diện chính ---


def _loc(items: list[T], text: str, *, chi_goi_y: bool) -> list[T]:
    """Giữ phần tử không bị coi là nhiễu. `chi_goi_y` True: danh sách cần xem lại (áp thêm quy tắc 3)."""
    if not items:
        return items
    gap = _gap(text)
    khoang = _khoang_cum(gap)
    giu: list[T] = []
    for it in items:
        e: Any = it
        if e.type not in _LOAI_DO_MO_HINH:
            giu.append(it)
            continue
        if _la_ma_truong(e.text) or _trong_cum(e.start, e.end, khoang):
            continue
        if chi_goi_y and e.type == "HO_TEN" and not _ho_hop_le(e.text) and not _co_danh_xung_truoc(gap, e.start):
            continue
        giu.append(it)
    return giu


def _bat() -> bool:
    """VIGUARD_LOC_NHIEU=0 tắt bộ lọc (dự phòng nếu lọc nhầm tên thật; mặc định bật)."""
    return os.environ.get("VIGUARD_LOC_NHIEU", "1").strip() != "0"


def loc_thuc_the(entities: list[T], text: str) -> list[T]:
    """Danh sách tự che: chỉ bỏ mã trường Word và cụm cố định (quy tắc 1, 2)."""
    return _loc(entities, text, chi_goi_y=False) if _bat() else entities


def loc_goi_y(suspects: list[T], text: str) -> list[T]:
    """Danh sách cần xem lại (chưa che): thêm quy tắc họ tên (quy tắc 3)."""
    return _loc(suspects, text, chi_goi_y=True) if _bat() else suspects
