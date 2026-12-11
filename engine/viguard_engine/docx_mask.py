"""Che tệp .docx (việc VL14): thay thực thể bằng mã giữ chỗ, giữ nguyên bố cục, không để sót bản gốc.

Đọc thẳng gói OOXML (zip + XML) bằng lxml thay vì python-docx, vì python-docx chỉ thấy thân bài:
không thấy chữ trong hộp văn bản, chú thích cuối trang, bình luận, thay đổi được theo dõi, siêu dữ liệu.

Những chỗ được che (cùng một giá trị nhận cùng một mã trên toàn tài liệu):
  - Đoạn văn ở thân bài, bảng, hộp văn bản, đầu/chân trang, chú thích, bình luận. Thực thể vắt qua
    nhiều run (Word hay tách "0912" và "345678" thành hai run) vẫn được thay: mã giữ chỗ đặt vào run đầu
    (giữ định dạng run đó), phần còn lại bị xóa khỏi các run sau.
  - Mã trường (HYPERLINK "mailto:..."), địa chỉ liên kết ngoài, chữ thay thế của hình, tên trong biến
    tài liệu, tiêu đề, chủ đề, từ khóa của tệp.
Những chỗ bị xóa hẳn:
  - Thay đổi được theo dõi: phần đã xóa (vẫn nằm trong tệp dù không hiện) bị bỏ, phần chèn được chấp nhận.
  - Tên tác giả, người sửa cuối, công ty, người quản lý; thuộc tính tùy biến; ảnh thu nhỏ trang đầu.
  - Kho dữ liệu customXML (customXml/ hay customXML/ do Google Docs, SharePoint, mục tài liệu tham khảo ghi): người
    dùng không thấy, có thể chứa dữ liệu khứ hồi mã hóa base64 hoặc mã hóa UTF-16 mà không che từng giá trị được,
    nên bị bỏ cả kho; liên kết dữ liệu (w:dataBinding) của vùng nội dung cũng bị gỡ để Word không điền lại từ kho.
Kiểm tra sau khi che: mở lại toàn bộ gói vừa xuất, tìm mọi giá trị đã che (kể cả viết khác dấu ngăn, khác khoảng
trắng); nếu giá trị còn xuất hiện nhiều hơn số lần người dùng nhìn thấy (và cố ý để lại) trong chữ đã duyệt, tức
còn nằm ở phần ẩn ViGuard chưa che, thì không xuất (_verify_no_residual).
Từ chối, không xuất (an toàn trước, H3/Q14): macro, đối tượng nhúng, biểu đồ, SmartArt, ActiveX,
khối dựng sẵn, phần lạ không biết cách che, XML có DOCTYPE (chặn XXE, bom thực thể), zip quá lớn
hoặc tên tệp lạ (chặn bom zip, đường dẫn ../).
Không đọc được chữ trong hình ảnh: tài liệu có hình thì trả cảnh báo để người dùng tự kiểm tra.
"""

from __future__ import annotations

import copy
import io
import posixpath
import re
import struct
import unicodedata
import zipfile
import zlib
from bisect import bisect_right
from dataclasses import dataclass, field
from typing import Callable
from urllib.parse import unquote

from .anonymize import plan_replacements
from .detect import normalize
from .entities import Entity, Mode
from .signature_anchors import is_anchor

try:
    from lxml import etree
except ImportError:  # pragma: no cover - báo rõ khi gọi, không làm hỏng import engine
    etree = None

# Giới hạn chống bom zip; tệp hợp đồng, báo giá thông thường nhỏ hơn rất nhiều
MAX_MEMBERS = 1000
MAX_MEMBER_BYTES = 50 << 20
MAX_TOTAL_BYTES = 200 << 20

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
REL = "http://schemas.openxmlformats.org/package/2006/relationships"
CT = "http://schemas.openxmlformats.org/package/2006/content-types"
XML_NS = "http://www.w3.org/XML/1998/namespace"
MC = "http://schemas.openxmlformats.org/markup-compatibility/2006"
DOCX_MAIN = "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"
HYPERLINK_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
IMAGE_REL = R + "/image"
WP = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
PIC = "http://schemas.openxmlformats.org/drawingml/2006/picture"
VML = "urn:schemas-microsoft-com:vml"
# S1: ảnh chữ ký. Ảnh nằm gần dòng "ĐẠI DIỆN BÊN A", "(Ký, ghi rõ họ tên)"... được thay bằng một khối đặc.
SIGNATURE_BLANK = "word/media/viguard_signature_blank.png"
SIGNATURE_REACH = 4                  # số đoạn văn tối đa giữa ảnh và dòng điểm neo
SIGNATURE_TABLE_ROWS = 6             # bảng ký thường nhỏ; bảng lớn hơn chỉ xét theo khoảng cách đoạn
SIGNATURE_MAX_EMU = (3_240_000, 2_160_000)  # 9 cm x 6 cm: ảnh to hơn là hình minh họa/bản scan cả trang, không phải chữ ký

_TEXT_PARTS = re.compile(r"word/(document|header\d+|footer\d+|footnotes|endnotes|comments)\.xml")
_PLAIN_XML = re.compile(r"word/(styles|stylesWithEffects|settings|webSettings|fontTable|numbering|commentsExtended"
                        r"|commentsIds|commentsExtensible|people)\.xml|word/theme/theme\d+\.xml"
                        )
_CUSTOM_XML = re.compile(r"(?i)customxml/.+")  # kho customXML (mọi tên, mọi kiểu chữ hoa thường): bỏ cả kho
_RELS = re.compile(r"(?:[^/]+/)*_rels/[^/]*\.rels")
_MEDIA = re.compile(r"word/media/[^/]+")
_FONTS = re.compile(r"word/fonts/[^/]+")
_DROP = re.compile(r"docProps/(thumbnail\.\w+|custom\.xml)")
_REFUSED = [
    (re.compile(r"(?i).*vbaProject\.bin|.*vbaData\.xml"), "macro"),
    (re.compile(r"word/embeddings/.*"), "đối tượng nhúng (OLE, bảng tính, tệp đính kèm)"),
    (re.compile(r"word/charts/.*"), "biểu đồ"),
    (re.compile(r"word/diagrams/.*"), "SmartArt"),
    (re.compile(r"word/activeX/.*"), "điều khiển ActiveX"),
    (re.compile(r"word/glossary/.*"), "khối dựng sẵn (glossary)"),
]

_PARA = {f"{{{W}}}p", f"{{{A}}}p"}
_TEXT = {f"{{{W}}}t", f"{{{A}}}t"}
_INSTR = f"{{{W}}}instrText"
_TXBX = f"{{{W}}}txbxContent"
_FIXED = {f"{{{W}}}tab": "\t", f"{{{W}}}br": "\n", f"{{{W}}}cr": "\n", f"{{{W}}}noBreakHyphen": "-",
          f"{{{A}}}br": "\n"}
# Thuộc tính chứa chữ người dùng nhập: chữ thay thế của hình, mã trường, chú giải liên kết
# alt: chữ thay thế của hình VML (bản dự phòng Word ghi kèm hộp chữ); string: chữ của watermark VML
_TEXT_ATTRS = {"descr", "title", "tooltip", "instr", "string", "alt"}
# Phần tử mà thuộc tính w:val là chữ người dùng nhập: biến tài liệu, tên/thẻ của vùng nội dung, ô biểu mẫu
_VAL_TAGS = {f"{{{W}}}{t}" for t in ("docVar", "alias", "tag", "default", "helpText", "statusText",
                                                "listEntry", "attr", "tblCaption", "tblDescription",
                                                "connectString", "query")}
# Thuộc tính chứa tên hay định danh người sửa (thay đổi được theo dõi, bình luận, people.xml): xóa hẳn
_PERSON_ATTRS = {"author", "initials", "userId", "providerId"}
_TRACKED_DROP = {f"{{{W}}}{t}" for t in ("del", "moveFrom", "rPrChange", "pPrChange", "sectPrChange",
                                          "tblPrChange", "trPrChange", "tcPrChange", "tblGridChange",
                                          "tblPrExChange", "numberingChange", "cellDel", "customXmlDelRangeStart",
                                          "customXmlDelRangeEnd", "customXmlMoveFromRangeStart",
                                          "customXmlMoveFromRangeEnd", "moveFromRangeStart", "moveFromRangeEnd")}
_TRACKED_UNWRAP = {f"{{{W}}}ins", f"{{{W}}}moveTo"}
_TRACKED_MARK = {f"{{{W}}}{t}" for t in ("moveToRangeStart", "moveToRangeEnd", "cellIns", "cellMerge")}
_CORE_BLANK = {"creator", "lastModifiedBy"}
_CORE_MASK = {"title", "subject", "description", "keywords", "category", "contentStatus", "identifier"}
_APP_BLANK = {"Company", "Manager", "HyperlinkBase"}


def _blank_png() -> bytes:
    """PNG 1x1 xám đậm, tự dựng bằng thư viện chuẩn; khi nhúng vào chỗ ảnh chữ ký sẽ được giãn ra thành khối đặc."""
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"\x00\x40\x40\x40")) + chunk(b"IEND", b""))


class DocxRejected(ValueError):
    """Tệp không che an toàn được: từ chối thay vì xuất một bản che thiếu."""


@dataclass
class DocxResult:
    content: bytes                          # tệp .docx đã che
    text: str                               # chữ của tài liệu (đã chấp nhận thay đổi), dùng để xem trước
    entities: list[Entity]                  # thực thể đã che, vị trí tính trên text
    warnings: list[str] = field(default_factory=list)
    signature_images: int = 0               # số ảnh trong khối chữ ký đã thay bằng khối đặc


@dataclass
class _Seg:
    """Một đoạn chữ sửa được: nội dung một nút văn bản, hoặc giá trị một thuộc tính."""
    el: object
    attr: str | None
    text: str
    start: int = 0
    edits: list[tuple[int, int, str]] = field(default_factory=list)


def _local(tag: object) -> str:
    return tag.split("}", 1)[-1] if isinstance(tag, str) else ""


def _parser():
    if etree is None:
        raise RuntimeError("Cần cài lxml để xử lý tệp .docx (pip install -e 'engine[files]')")
    # Không nạp DTD, không giải thực thể, không truy cập mạng; DOCTYPE còn bị chặn trước khi parse
    return etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False, huge_tree=False,
                           remove_comments=False)


def _parse(name: str, data: bytes):
    head = data[:4]
    if head.startswith((b"\xff\xfe", b"\xfe\xff")) or b"\x00" in data[:200]:
        raise DocxRejected(f"Phần {name} không mã hóa UTF-8")
    if re.search(rb"<!DOCTYPE|<!ENTITY", data, re.IGNORECASE):
        raise DocxRejected(f"Phần {name} có khai báo DOCTYPE/ENTITY (không có trong tệp Word hợp lệ)")
    try:
        return etree.fromstring(data, _parser())
    except etree.XMLSyntaxError:
        raise DocxRejected(f"Phần {name} không phải XML hợp lệ") from None


def _serialize(root) -> bytes:
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def _has_text(blob: bytes) -> bool:
    """Kho customXML có chữ nằm giữa hai thẻ không. Không parse: kho có thể mã hóa UTF-16 (Google Docs)."""
    if blob[:2] in (b"\xff\xfe", b"\xfe\xff"):
        s = blob.decode("utf-16", "ignore")
    elif b"\x00" in blob[:200]:
        s = blob.decode("utf-16-le" if blob[1:2] == b"\x00" else "utf-16-be", "ignore")
    else:
        s = blob.decode("utf-8", "ignore")
    return re.search(r">\s*[^<\s]", re.sub(r"<\?.*?\?>|<!--.*?-->", "", s, flags=re.S)) is not None


class _Package:
    def __init__(self, data: bytes) -> None:
        try:
            zf = zipfile.ZipFile(io.BytesIO(data))
        except (zipfile.BadZipFile, ValueError):
            raise DocxRejected("Tệp không phải .docx (không đọc được gói zip; tệp đặt mật khẩu cũng không mở được)") from None
        infos = zf.infolist()
        if len(infos) > MAX_MEMBERS:
            raise DocxRejected("Tệp có quá nhiều thành phần")
        names, total = set(), 0
        for i in infos:
            n = i.filename.rstrip("/") if i.is_dir() else i.filename
            if (not n or n.startswith("/") or "\\" in n or ".." in n.split("/") or n in names
                    or posixpath.normpath(n) != n):
                raise DocxRejected("Tên thành phần trong gói không hợp lệ")
            names.add(n)
            total += i.file_size
            if i.file_size > MAX_MEMBER_BYTES or total > MAX_TOTAL_BYTES:
                raise DocxRejected("Tệp giải nén quá lớn")
        self.order = [i.filename for i in infos if not i.is_dir()]
        self.raw: dict[str, bytes] = {}
        total = 0
        for i in infos:
            if i.is_dir():
                continue
            try:
                with zf.open(i) as f:  # đọc có giới hạn: kích thước khai báo trong zip có thể bị làm giả
                    blob = f.read(MAX_MEMBER_BYTES + 1)
            except (RuntimeError, NotImplementedError, zipfile.BadZipFile, EOFError, OSError):
                raise DocxRejected("Không đọc được thành phần trong gói (mã hóa hoặc hỏng)") from None
            total += len(blob)
            if len(blob) > MAX_MEMBER_BYTES or total > MAX_TOTAL_BYTES:
                raise DocxRejected("Tệp giải nén quá lớn")
            self.raw[i.filename] = blob
        self.xml: dict[str, object] = {}

    def tree(self, name: str):
        if name not in self.xml:
            self.xml[name] = _parse(name, self.raw[name])
        return self.xml[name]

    def drop(self, name: str) -> None:
        """Bỏ một phần khỏi gói, cùng quan hệ trỏ tới nó và khai báo kiểu nội dung."""
        self.raw.pop(name, None)
        self.xml.pop(name, None)
        self.order = [n for n in self.order if n != name]
        for rels in [n for n in self.order if _RELS.fullmatch(n)]:
            root, base = self.tree(rels), _rels_base(rels)
            for r in list(root):
                if r.get("TargetMode") != "External" and _resolve(base, r.get("Target", "")) == name:
                    root.remove(r)
        ct = self.tree("[Content_Types].xml")
        for o in list(ct):
            if _local(o.tag) == "Override" and o.get("PartName", "").lstrip("/") == name:
                ct.remove(o)

    def save(self) -> bytes:
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            first = ["[Content_Types].xml"] + [n for n in self.order if n != "[Content_Types].xml"]
            for n in first:
                z.writestr(n, _serialize(self.xml[n]) if n in self.xml else self.raw[n])
        return out.getvalue()


def _rels_base(rels_name: str) -> str:
    folder, file = rels_name.rsplit("_rels/", 1)
    return posixpath.join(folder, file[:-len(".rels")])


def _resolve(source: str, target: str) -> str:
    if target.startswith("/"):
        return target.lstrip("/")
    return posixpath.normpath(posixpath.join(posixpath.dirname(source), target))


class _Doc:
    """Gói đã kiểm tra, đã dọn thay đổi được theo dõi và siêu dữ liệu; chữ được gom thành các đơn vị."""

    def __init__(self, data: bytes) -> None:
        self.pkg = _Package(data)
        self.warnings: list[str] = []
        self.signature_images = 0
        self.units: list[list[_Seg | str]] = []
        self._check_parts()
        self._collect()

    def _check_parts(self) -> None:
        pkg = self.pkg
        if "[Content_Types].xml" not in pkg.raw or "word/document.xml" not in pkg.raw:
            raise DocxRejected("Tệp không phải tài liệu Word (.docx)")
        ct = pkg.tree("[Content_Types].xml")
        main = next((o.get("ContentType") for o in ct if o.get("PartName") == "/word/document.xml"), None)
        if main != DOCX_MAIN:
            raise DocxRejected("Chỉ nhận tài liệu .docx thường (không nhận .docm có macro, mẫu .dotx)")
        refused, unknown = set(), []
        for n in pkg.order:
            reason = next((why for rx, why in _REFUSED if rx.fullmatch(n)), None)
            if reason:
                refused.add(reason)
            elif not (n == "[Content_Types].xml" or _RELS.fullmatch(n) or _TEXT_PARTS.fullmatch(n)
                      or _PLAIN_XML.fullmatch(n) or _CUSTOM_XML.fullmatch(n) or _MEDIA.fullmatch(n)
                      or _FONTS.fullmatch(n) or _DROP.fullmatch(n) or n in ("docProps/core.xml", "docProps/app.xml")):
                unknown.append(n)
        if refused:
            raise DocxRejected("Tệp có " + ", ".join(sorted(refused)) + ": ViGuard chưa che được nội dung này. "
                               "Hãy xóa khỏi tài liệu (hoặc dán thành ảnh đã kiểm tra) rồi thử lại.")
        if unknown:
            raise DocxRejected("Tệp có thành phần ViGuard chưa biết cách che: " + ", ".join(unknown[:5]))

    # --- Gom chữ ---

    def _collect(self) -> None:
        pkg = self.pkg
        self._drop_custom_xml()
        for n in list(pkg.order):
            if _DROP.fullmatch(n):
                pkg.drop(n)
                self.warnings.append("Đã bỏ " + ("ảnh thu nhỏ trang đầu" if "thumbnail" in n
                                                 else "thuộc tính tùy biến của tệp") + ".")
        tracked = 0
        for n in pkg.order:
            if _TEXT_PARTS.fullmatch(n):
                tracked += self._accept_changes(pkg.tree(n))
        if tracked:
            self.warnings.append(f"Đã chấp nhận {tracked} thay đổi được theo dõi (phần đã xóa bị bỏ hẳn khỏi tệp).")
        for n in pkg.order:
            if n.endswith(".xml") and n != "[Content_Types].xml" and not _RELS.fullmatch(n):
                self._strip_people(pkg.tree(n))
        self._mask_signatures()
        self._fallbacks: list[tuple[object, object, list]] = []
        for n in pkg.order:
            if _TEXT_PARTS.fullmatch(n):
                self._detach_fallbacks(pkg.tree(n))
        for n in pkg.order:
            if _TEXT_PARTS.fullmatch(n):
                self._paragraphs(pkg.tree(n))
        for n in pkg.order:
            if _TEXT_PARTS.fullmatch(n) or n == "word/settings.xml":
                self._attributes(pkg.tree(n))
        for n in pkg.order:
            if _RELS.fullmatch(n):
                self._relationships(pkg.tree(n))
        self._properties()

    def _drop_custom_xml(self) -> None:
        """Bỏ cả kho customXML, quan hệ và khai báo kiểu trỏ tới nó, gỡ w:dataBinding khỏi vùng nội dung."""
        pkg = self.pkg
        gone = {n for n in pkg.order if _CUSTOM_XML.fullmatch(n)}
        if not gone:
            return
        stores = [n for n in gone if not _RELS.fullmatch(n) and "itemprops" not in n.lower()]
        filled = sum(1 for n in stores if _has_text(pkg.raw.get(n, b"")))
        for n in gone:
            pkg.raw.pop(n, None)
            pkg.xml.pop(n, None)
        pkg.order = [n for n in pkg.order if n not in gone]
        for rels in [n for n in pkg.order if _RELS.fullmatch(n)]:
            root, base = pkg.tree(rels), _rels_base(rels)
            for r in list(root):
                if r.get("TargetMode") != "External" and _CUSTOM_XML.fullmatch(_resolve(base, r.get("Target", ""))):
                    root.remove(r)
        ct = pkg.tree("[Content_Types].xml")
        for o in list(ct):
            if _local(o.tag) == "Override" and _CUSTOM_XML.fullmatch(o.get("PartName", "").lstrip("/")):
                ct.remove(o)
        bindings = 0
        for n in pkg.order:
            if _TEXT_PARTS.fullmatch(n):
                for el in [e for e in pkg.tree(n).iter() if _local(e.tag) == "dataBinding"]:
                    el.getparent().remove(el)
                    bindings += 1
        if not (filled or bindings):  # kho rỗng (mẫu Word mặc định có danh mục tham khảo trống): bỏ không cần báo
            return
        self.warnings.append(f"Đã bỏ {len(stores)} kho dữ liệu ẩn customXML (siêu dữ liệu Google Docs, SharePoint, danh mục "
                             "tài liệu tham khảo)" + (f" và gỡ liên kết dữ liệu khỏi {bindings} vùng nội dung" if bindings else "")
                             + ". Nội dung hiển thị không đổi.")

    # --- S1: ảnh chữ ký ---

    def _mask_signatures(self) -> None:
        """Thay ảnh nằm trong khối chữ ký bằng khối đặc, bỏ ảnh gốc khỏi gói, rồi cảnh báo phần ảnh còn lại.

        Mô hình không thấy ảnh, nên ngữ cảnh lấy từ chữ đi kèm (signature_anchors): ảnh thuộc khối chữ ký khi
        (a) nằm trong một bảng nhỏ có ô chứa dòng điểm neo, hoặc (b) cách một đoạn điểm neo không quá
        SIGNATURE_REACH đoạn. Ảnh lớn hơn 9 x 6 cm không bị coi là chữ ký. Chọn che nhầm hơn bỏ sót: hình
        trong khối ký như con dấu cũng bị thay; người dùng được báo số lượng.
        """
        pkg = self.pkg
        root = pkg.tree("word/document.xml")
        paras = list(root.iter(f"{{{W}}}p"))
        index = {p: i for i, p in enumerate(paras)}
        texts = ["".join(t.text or "" for t in p.iter(f"{{{W}}}t")) for p in paras]
        anchors = [i for i, t in enumerate(texts) if is_anchor(t)]
        containers = list(root.iter(f"{{{W}}}drawing", f"{{{W}}}pict"))
        chosen = [c for c in containers if self._is_signature_image(c, index, texts, anchors)]
        rels_name = "word/_rels/document.xml.rels"
        replaced = 0
        if chosen and rels_name in pkg.raw:
            rels = pkg.tree(rels_name)
            kinds = {r.get("Id"): r for r in rels}
            old_media: set[str] = set()
            blank_id = None
            for c in chosen:
                for blip in c.iter(f"{{{A}}}blip"):
                    for ext in blip.findall(f"{{{A}}}extLst"):  # bản SVG phụ của ảnh
                        blip.remove(ext)
                for el in c.iter():
                    if not isinstance(el.tag, str):
                        continue
                    if el.tag in (f"{{{WP}}}docPr", f"{{{PIC}}}cNvPr"):
                        el.set("name", "Chữ ký đã che")
                        el.set("descr", "")
                        if "title" in el.attrib:
                            el.set("title", "")
                    for k in list(el.attrib):
                        if not k.startswith(f"{{{R}}}"):
                            continue
                        rel = kinds.get(el.get(k))
                        if rel is None or rel.get("Type") != IMAGE_REL:
                            continue
                        if rel.get("TargetMode") != "External":
                            old_media.add(_resolve("word/document.xml", rel.get("Target", "")))
                        if blank_id is None:
                            blank_id = self._add_blank_image(rels)
                        el.set(k, blank_id)
                        replaced += 1
                if c.tag == f"{{{W}}}pict":
                    for el in c.iter(f"{{{VML}}}imagedata"):
                        for k in list(el.attrib):
                            if _local(k) in ("title", "href"):
                                el.set(k, "")
            for media in old_media:
                if media in pkg.raw and not self._media_referenced(media):
                    pkg.drop(media)
        self.signature_images = replaced
        if replaced:
            self.warnings.append(
                f"Phát hiện {replaced} ảnh trong khối chữ ký (gần dòng 'Ký, ghi rõ họ tên', 'ĐẠI DIỆN BÊN…'): "
                "ảnh được thay bằng khối đặc và ảnh gốc bị xóa khỏi tệp khi xuất.")
        remaining = [n for n in pkg.order if _MEDIA.fullmatch(n) and n != SIGNATURE_BLANK]
        if remaining:
            self.warnings.append(f"Tài liệu có {len(remaining)} hình ảnh{' khác' if replaced else ''}: ViGuard không "
                                 "đọc chữ trong hình. Hãy tự kiểm tra hình không chứa thông tin cần che.")

    @staticmethod
    def _is_signature_image(container, index, texts, anchors) -> bool:
        has_image = any(el.tag in (f"{{{A}}}blip", f"{{{VML}}}imagedata") for el in container.iter())
        if not has_image:
            return False
        extent = next(container.iter(f"{{{WP}}}extent"), None)
        if extent is not None:
            try:
                if int(extent.get("cx", "0")) > SIGNATURE_MAX_EMU[0] or int(extent.get("cy", "0")) > SIGNATURE_MAX_EMU[1]:
                    return False
            except ValueError:
                return False
        para = next(container.iterancestors(f"{{{W}}}p"), None)
        if para is None or para not in index:
            return False
        table = next(para.iterancestors(f"{{{W}}}tbl"), None)
        if (table is not None and len(table.findall(f"{{{W}}}tr")) <= SIGNATURE_TABLE_ROWS
                and any(is_anchor(texts[index[q]]) for q in table.iter(f"{{{W}}}p") if q in index)):
            return True
        return any(abs(index[para] - a) <= SIGNATURE_REACH for a in anchors)

    def _add_blank_image(self, rels) -> str:
        pkg = self.pkg
        if SIGNATURE_BLANK not in pkg.raw:
            pkg.raw[SIGNATURE_BLANK] = _blank_png()
            pkg.order.append(SIGNATURE_BLANK)
        ct = pkg.tree("[Content_Types].xml")
        if not any(_local(o.tag) == "Default" and o.get("Extension", "").lower() == "png" for o in ct):
            etree.SubElement(ct, f"{{{CT}}}Default", Extension="png", ContentType="image/png")
        used = {r.get("Id") for r in rels}
        rid = "rIdViGuardBlank"
        while rid in used:
            rid += "x"
        etree.SubElement(rels, f"{{{REL}}}Relationship", Id=rid, Type=IMAGE_REL, Target="media/viguard_signature_blank.png")
        return rid

    def _media_referenced(self, media: str) -> bool:
        """Còn phần tử nào trong gói dùng ảnh này không (kể cả từ đầu/chân trang có quan hệ riêng)."""
        pkg = self.pkg
        for rels_name in [n for n in pkg.order if _RELS.fullmatch(n)]:
            owner, ids = _rels_base(rels_name), set()
            for r in pkg.tree(rels_name):
                if r.get("TargetMode") != "External" and _resolve(owner, r.get("Target", "")) == media:
                    ids.add(r.get("Id"))
            if ids and owner in pkg.raw and owner.endswith(".xml"):
                for el in pkg.tree(owner).iter():
                    if any(k.startswith(f"{{{R}}}") and v in ids for k, v in el.attrib.items()):
                        return True
        return False

    @staticmethod
    def _accept_changes(root) -> int:
        count = 0
        for el in list(root.iter(*_TRACKED_DROP, *_TRACKED_MARK)):
            if el.getparent() is not None:
                count += el.tag in _TRACKED_DROP and _local(el.tag) in ("del", "moveFrom")
                el.getparent().remove(el)
        for el in list(root.iter(*_TRACKED_UNWRAP)):
            parent = el.getparent()
            if parent is None:
                continue
            i = parent.index(el)
            for child in list(el):
                parent.insert(i, child)
                i += 1
            parent.remove(el)
            count += 1
        # Dấu xóa đoạn văn (w:rPr/w:del đã bỏ ở trên); w:delText chỉ nằm trong w:del nên cũng đã bỏ
        return count

    @staticmethod
    def _strip_people(root) -> None:
        for el in root.iter():
            for k in list(el.attrib):
                if _local(k) in _PERSON_ATTRS:
                    el.set(k, "")

    @staticmethod
    def _boxes(el) -> list:
        """Hộp chữ cấp ngoài cùng trong el (hộp lồng trong hộp đi theo hộp cha)."""
        return [t for t in el.iter(_TXBX) if not any(a.tag == _TXBX for a in t.iterancestors())]

    def _detach_fallbacks(self, root) -> None:
        """Tách bản dự phòng (mc:Fallback) của hộp chữ, hình khỏi cây trước khi gom chữ.

        Word ghi mỗi hộp chữ hai lần: bản DrawingML (mc:Choice) và bản VML cho Word cũ (mc:Fallback), cùng
        nội dung. Gom cả hai làm chữ bị gấp đôi khi xem trước. Chỉ gom bản chính; khi che, bản dự phòng bị
        xóa sạch chữ rồi nhận bản sao các hộp chữ đã che của bản chính (_restore_fallbacks), nên không còn
        giá trị gốc, kể cả khi bản dự phòng bị cài nội dung khác bản chính.
        """
        for ac in list(root.iter(f"{{{MC}}}AlternateContent")):
            if ac.getroottree().getroot() is not root:  # nằm trong một bản dự phòng đã tách
                continue
            choices = [c for c in ac if c.tag == f"{{{MC}}}Choice"]
            fallbacks = [c for c in ac if c.tag == f"{{{MC}}}Fallback"]
            if len(choices) != 1 or len(fallbacks) != 1:
                continue
            src = self._boxes(choices[0])
            if len(src) != len(self._boxes(fallbacks[0])):  # không ghép cặp được: gom cả hai như cũ
                continue
            ac.remove(fallbacks[0])
            self._fallbacks.append((ac, fallbacks[0], src))

    def _restore_fallbacks(self) -> None:
        for ac, fb, src in self._fallbacks:
            for el in fb.iter():
                if not isinstance(el.tag, str):
                    continue
                if el.tag in _TEXT or el.tag == _INSTR:
                    el.text = ""
                for k in list(el.attrib):
                    if _local(k) in _TEXT_ATTRS or (el.tag in _VAL_TAGS and k == f"{{{W}}}val"):
                        el.set(k, "")
            for d, s in zip(self._boxes(fb), src):
                d.getparent().replace(d, copy.deepcopy(s))
            ac.append(fb)
        self._fallbacks = []

    def _unit(self, pieces: list[_Seg | str]) -> None:
        if any(isinstance(p, _Seg) and p.text for p in pieces):
            self.units.append(pieces)

    def _paragraphs(self, root) -> None:
        groups: dict[object, tuple[list, list]] = {}
        for el in root.iter():
            tag = el.tag
            if tag not in _TEXT and tag != _INSTR and tag not in _FIXED:
                continue
            p = el.getparent()
            while p is not None and p.tag not in _PARA:
                p = p.getparent()
            shown, instr = groups.setdefault(p if p is not None else el, ([], []))
            if tag in _FIXED:
                shown.append(_FIXED[tag])
            elif el.text:
                (instr if tag == _INSTR else shown).append(_Seg(el, None, el.text))
        for shown, instr in groups.values():
            self._unit(shown)
            self._unit(instr)  # mã trường tách riêng: không dính vào chữ hiển thị khi nhận diện

    def _attributes(self, root) -> None:
        for el in root.iter():
            if not isinstance(el.tag, str):
                continue
            for k, v in el.attrib.items():
                if v and (_local(k) in _TEXT_ATTRS or (el.tag in _VAL_TAGS and k == f"{{{W}}}val")):
                    self._unit([_Seg(el, k, v)])

    def _relationships(self, root) -> None:
        for r in root:
            if r.get("TargetMode") != "External":
                continue
            if r.get("Type") == HYPERLINK_REL:
                target = r.get("Target", "")
                self._unit([_Seg(r, "Target", unquote(target))])
            else:  # đường dẫn mẫu, hình liên kết ngoài: có thể chứa tên người dùng trong đường dẫn máy
                r.set("Target", "about:blank")

    def _properties(self) -> None:
        pkg = self.pkg
        if "docProps/core.xml" in pkg.raw:
            for el in pkg.tree("docProps/core.xml"):
                name = _local(el.tag)
                if name in _CORE_BLANK:
                    el.text = ""
                elif name in _CORE_MASK and el.text:
                    self._unit([_Seg(el, None, el.text)])
        if "docProps/app.xml" in pkg.raw:
            for el in pkg.tree("docProps/app.xml").iter():
                name = _local(el.tag)
                if name in _APP_BLANK:
                    el.text = ""
                elif name == "lpstr" and el.text:
                    self._unit([_Seg(el, None, el.text)])

    # --- Chữ toàn tài liệu và áp dụng thay thế ---

    def build_text(self) -> str:
        parts, pos = [], 0
        self.segs: list[_Seg] = []
        for i, unit in enumerate(self.units):
            if i:
                parts.append("\n")
                pos += 1
            for p in unit:
                if isinstance(p, _Seg):
                    p.text = unicodedata.normalize("NFC", p.text)
            if not unicodedata.is_normalized("NFC", "".join(p.text if isinstance(p, _Seg) else p for p in unit)):
                # Dấu thanh tách sang run khác: gộp chữ của đơn vị vào nút đầu (mất định dạng riêng từng run)
                segs = [p for p in unit if isinstance(p, _Seg)]
                merged = unicodedata.normalize("NFC", "".join(s.text for s in segs))
                for s in segs:
                    s.text = merged if s is segs[0] else ""
                    self._write(s, s.text)
                unit[:] = segs
            for p in unit:
                text = p.text if isinstance(p, _Seg) else p
                if isinstance(p, _Seg):
                    p.start = pos
                    self.segs.append(p)
                parts.append(text)
                pos += len(text)
        self.text = "".join(parts)
        return self.text

    def apply(self, entities: list[Entity], mode: Mode) -> None:
        plan, _ = plan_replacements(self.text, entities, mode)
        starts = [s.start for s in self.segs]
        for e, code in plan:
            i = max(bisect_right(starts, e.start) - 1, 0)
            placed = False
            while i < len(self.segs) and self.segs[i].start < e.end:
                s = self.segs[i]
                lo, hi = max(e.start, s.start) - s.start, min(e.end, s.start + len(s.text)) - s.start
                if lo < hi:
                    s.edits.append((lo, hi, "" if placed else code))
                    placed = True
                i += 1
            if not placed:
                raise ValueError(f"Không đặt được mã cho thực thể {e.type} tại {e.start}")
        for s in self.segs:
            if s.edits:
                t = s.text
                for lo, hi, rep in sorted(s.edits, reverse=True):
                    t = t[:lo] + rep + t[hi:]
                self._write(s, t)
        self._restore_fallbacks()

    @staticmethod
    def _write(s: _Seg, value: str) -> None:
        if s.attr is not None:
            s.el.set(s.attr, value)
            return
        s.el.text = value
        if s.el.tag == f"{{{W}}}t" or s.el.tag == _INSTR:
            s.el.set(f"{{{XML_NS}}}space", "preserve")


# Phần mặc định của Office, không chứa dữ liệu người dùng nhập; bỏ qua khi kiểm tra sau khi che để tên phần mềm,
# phông chữ ("Microsoft Office", "Times New Roman") trùng một giá trị đã che không làm từ chối nhầm
_RESIDUAL_SKIP_PARTS = re.compile(r"\[Content_Types\]\.xml|word/theme/theme\d+\.xml|word/fontTable\.xml")
_RESIDUAL_SKIP_ELEMENTS = {"Application", "AppVersion"}
_DIGIT_TYPES = frozenset({"SDT", "CCCD", "CMND", "MST", "SO_THE", "STK", "BHXH"})


def _squash(value: str) -> str:
    return "".join(unicodedata.normalize("NFC", value).split())


def _digits(value: str) -> str:
    return re.sub(r"\D", "", value)


def _part_projection(name: str, data: bytes) -> tuple[str, list[str]]:
    """Toàn bộ chữ của một phần XML (nối liền để bắt cả giá trị vắt qua nhiều run) và các giá trị thuộc tính.

    Bỏ qua bản dự phòng mc:Fallback: sau khi che, bản này là bản sao các hộp chữ của bản chính (đã kiểm ở bản chính).
    """
    root = _parse(name, data)
    texts: list[str] = []
    attrs: list[str] = []

    def walk(el) -> None:
        if el.tag == f"{{{MC}}}Fallback" or _local(el.tag) in _RESIDUAL_SKIP_ELEMENTS:
            return
        if el.text:
            texts.append(el.text)
        if isinstance(el.tag, str):
            attrs.extend(unquote(v) for v in el.attrib.values() if v)
        for child in el:
            walk(child)
            if child.tail:
                texts.append(child.tail)

    walk(root)
    return "".join(texts), attrs


def _verify_no_residual(content: bytes, text: str, entities: list[Entity], mode: Mode) -> None:
    """Từ chối bản che nếu một giá trị đã che vẫn còn trong gói nhiều hơn số lần còn lại trong chữ đã duyệt.

    Chữ đã duyệt sau khi thay mã (masked) có thể vẫn chứa giá trị đó vì người dùng bỏ chọn một lần nhắc: những lần
    này người dùng đã thấy và quyết định. Phần vượt quá nằm ở chỗ ViGuard không đọc tới (phần ẩn): rò rỉ, không xuất.
    So sánh trên chữ đã bỏ mọi khoảng trắng (Word tách run, xuống dòng tùy ý), và với loại chỉ gồm chữ số thì so
    thêm dãy chữ số ("0912.345.678" và "0912345678" là một). Giá trị chữ ngắn hơn 2 từ hoặc 6 ký tự không kiểm,
    vì dễ trùng chữ thường và không đủ để nhận ra ai.
    """
    plan, _ = plan_replacements(text, entities, mode)
    pieces, cursor = [], 0
    for e, code in plan:
        pieces.append(text[cursor:e.start])
        pieces.append(code)
        cursor = e.end
    pieces.append(text[cursor:])
    masked = "".join(pieces)

    needles: set[str] = set()
    digit_needles: set[str] = set()
    for e in entities:
        value = text[e.start:e.end]
        squashed = _squash(value)
        if e.type in _DIGIT_TYPES:
            if len(_digits(value)) >= 8:
                digit_needles.add(_digits(value))
            if len(squashed) >= 8:
                needles.add(squashed)
        elif e.type == "EMAIL" or (len(value.split()) >= 2 and len(squashed) >= 6):
            needles.add(squashed)
    if not needles and not digit_needles:
        return

    zf = zipfile.ZipFile(io.BytesIO(content))
    parts: dict[str, tuple[str, list[str]]] = {}
    for info in zf.infolist():
        name = info.filename
        if info.is_dir() or not name.lower().endswith((".xml", ".rels")) or _RESIDUAL_SKIP_PARTS.fullmatch(name):
            continue
        body, attrs = _part_projection(name, zf.read(name))
        parts[name] = (_squash(body), [_squash(a) for a in attrs])

    seen_text, seen_digits = _squash(masked), _digits(masked)
    leaks: set[str] = set()
    for needle in needles:
        where = {n for n, (body, attrs) in parts.items() if needle in body or any(needle in a for a in attrs)}
        total = sum(body.count(needle) + sum(a.count(needle) for a in attrs) for body, attrs in parts.values())
        if total > seen_text.count(needle):
            leaks.update(where)
    for needle in digit_needles:
        where = {n for n, (body, attrs) in parts.items() if needle in _digits(body) or any(needle in _digits(a) for a in attrs)}
        total = sum(_digits(body).count(needle) + sum(_digits(a).count(needle) for a in attrs)
                    for body, attrs in parts.values())
        if total > seen_digits.count(needle):
            leaks.update(where)
    if leaks:
        hidden = sorted(n for n in leaks if not _TEXT_PARTS.fullmatch(n)) or sorted(leaks)
        raise DocxRejected("Kiểm tra sau khi che: giá trị đã che vẫn còn trong tệp xuất (" + ", ".join(hidden[:4])
                           + "). ViGuard không xuất bản này để tránh lộ dữ liệu. Hãy báo nhóm phát triển loại tệp "
                           "(không gửi nội dung).")


def read_docx(data: bytes) -> tuple[str, list[str]]:
    """Chữ của tài liệu (đã chấp nhận thay đổi được theo dõi) và cảnh báo, để quét, tô sáng trước khi xuất.

    Vị trí thực thể tính trên chữ này khớp với mask_docx của cùng tệp (người dùng bỏ chọn rồi xuất).
    """
    doc = _Doc(data)
    return doc.build_text(), doc.warnings


def docx_text(data: bytes) -> str:
    return read_docx(data)[0]


def mask_docx(data: bytes, find: Callable[[str], list[Entity]], mode: Mode = Mode.REVERSIBLE) -> DocxResult:
    """Che tệp .docx.

    find nhận chữ toàn tài liệu (như docx_text trả về, đã chuẩn hóa NFC) và trả thực thể cần che:
    thường là lambda t: detect(t, policy, model), hoặc danh sách người dùng đã duyệt trên bản xem trước.
    Báo DocxRejected nếu tệp không che an toàn được, ValueError nếu thực thể không khớp chữ.
    """
    doc = _Doc(data)
    text = doc.build_text()
    entities = find(text)
    doc.apply(entities, mode)
    content = doc.pkg.save()
    _verify_no_residual(content, text, list(entities), mode)
    return DocxResult(content, text, list(entities), doc.warnings, doc.signature_images)
