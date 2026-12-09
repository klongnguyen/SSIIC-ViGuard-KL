"""E1: quét ô XLSX trong RAM; không sửa hay xuất bảng tính."""
import io
import re

from .document import Document, DocumentRejected
from .docx_mask import _Package, _parse, DocxRejected


def read_xlsx(data: bytes) -> Document:
    try:
        from openpyxl import load_workbook
    except ImportError:
        raise DocumentRejected("Chưa cài openpyxl (engine[files]).") from None
    try:
        package = _Package(data)  # dùng chung giới hạn ZIP/đường dẫn/giải nén của DOCX
        if "xl/workbook.xml" not in package.raw or "[Content_Types].xml" not in package.raw:
            raise DocumentRejected("Không phải workbook XLSX.")
        for name, blob in package.raw.items():
            if name.endswith((".xml", ".rels")):
                _parse(name, blob)
            if (name.lower().endswith(".bin") or any(part in name for part in
                    ("externalLinks/", "embeddings/", "activeX/", "connections.xml", "queryTables/", "pivot", "drawings/", "charts/"))):
                raise DocumentRejected("XLSX có macro, ảnh/biểu đồ, pivot, nhúng hoặc nguồn ngoài chưa hỗ trợ.")
        content_types = package.raw["[Content_Types].xml"]
        if b"macroEnabled" in content_types or b"spreadsheetml.sheet.main+xml" not in content_types:
            raise DocumentRejected("Chỉ nhận XLSX thông thường, không nhận macro/template.")
        book = load_workbook(io.BytesIO(data), data_only=False, keep_links=False)
        result = Document("xlsx", warnings=["Excel chỉ được quét/cảnh báo; không sửa hoặc xuất workbook."])
        if len(book.worksheets) > 30:
            raise DocumentRejected("Workbook có quá nhiều sheet.")
        total = 0
        for sheet in book:
            if sheet.max_row * sheet.max_column > 100_000:
                raise DocumentRejected("Vùng bảng tính quá lớn; hãy tách sheet/tệp.")
            result.add(sheet.title, location=f"Sheet {sheet.title}")
            for row in sheet.iter_rows():
                for cell in row:
                    if cell.value is None:
                        continue
                    total += 1
                    if total > 50_000:
                        raise DocumentRejected("Workbook có quá nhiều ô.")
                    value = str(cell.value)
                    if cell.data_type == "n" and isinstance(cell.value, (int, float)):
                        if re.fullmatch(r"0{1,30}", cell.number_format) and cell.value == int(cell.value):
                            value = str(int(cell.value)).zfill(len(cell.number_format))
                    if cell.data_type == "f":
                        result.warnings.append("Có công thức: quét chuỗi công thức, không tính lại hoặc bảo đảm quét kết quả động.")
                    result.add(value, location=f"{sheet.title}!{cell.coordinate}")
                    if cell.comment:
                        result.add(cell.comment.text, location=f"{sheet.title}!{cell.coordinate} (ghi chú)")
                        if cell.comment.author:
                            result.add(cell.comment.author, location=f"{sheet.title}!{cell.coordinate} (tác giả)")
                    if cell.hyperlink and cell.hyperlink.target:
                        result.add(cell.hyperlink.target, location=f"{sheet.title}!{cell.coordinate} (liên kết)")
            for name in ("oddHeader", "oddFooter", "evenHeader", "evenFooter", "firstHeader", "firstFooter"):
                header = getattr(sheet, name)
                for side in ("left", "center", "right"):
                    result.add(str(getattr(header, side).text or ""), location=f"{sheet.title} ({name})")
        for key in book.properties.__elements__:
            value = getattr(book.properties, key, None)
            if value:
                result.add(str(value), location=f"Thuộc tính {key}")
        result.warnings.extend(["Đã quét cả sheet/hàng/cột ẩn. Các ô cùng hàng được đọc theo thứ tự.",
                                "Không tự khôi phục định danh đã mất số 0 hoặc bị Excel làm tròn.",
                                "Đây là quét dữ liệu ô/ghi chú/đầu chân trang; không chứng nhận toàn bộ workbook đã sạch PII."])
        book.close()
        result.warnings = list(dict.fromkeys(result.warnings))
        return result
    except (DocumentRejected, DocxRejected) as exc:
        raise DocumentRejected(str(exc)) from None
    except Exception:
        raise DocumentRejected("Không đọc được XLSX; không thực thi công thức hoặc kết nối ngoài.") from None
