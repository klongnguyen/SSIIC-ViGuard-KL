"""Hợp đồng dữ liệu dùng chung giữa các module (việc VL02).

Thay đổi file này cần cả nhóm duyệt, vì backend (M4) và giao diện (M7)
dựa vào đúng các trường dưới đây. Schema tương ứng trong docs/openapi.yaml.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class EntitySource(str, Enum):
    """Bộ phận nào đã phát hiện thực thể."""

    REGEX = "regex"            # Biểu thức chính quy có kiểm tra hợp lệ
    GLINER = "gliner"          # Mô hình zero-shot
    NER = "ner"                # Mô hình NER tiếng Việt chuyên biệt
    DICTIONARY = "dictionary"  # Từ điển họ tên, đơn vị hành chính
    USER = "user"              # Người dùng tự đánh dấu
    OPENMED = "openmed"        # Mô hình gán nhãn token OpenMed PII (nguồn của kiến trúc lai, Q17)


class Mode(str, Enum):
    REVERSIBLE = "reversible"  # Ẩn danh hai chiều, lưu ánh xạ để khôi phục
    REDACT = "redact"          # Che xóa vĩnh viễn, không lưu ánh xạ


@dataclass(frozen=True)
class Entity:
    """Một thực thể nhạy cảm trong văn bản.

    start và end là vị trí ký tự trong văn bản gốc (end không tính),
    sau khi đã chuẩn hóa Unicode NFC.
    type là mã loại viết hoa không dấu, ví dụ HO_TEN, CCCD, SDT, MST,
    hoặc mã của nhãn tùy biến do quản trị viên tạo.
    flags là cờ ghi chú cho kiến trúc lai (ví dụ "duoi_nguong": ứng viên GLiNER dưới ngưỡng của nhãn).
    Luồng detect() hiện tại không gắn cờ nào, nên mặc định rỗng và kết quả cũ không đổi.
    """

    start: int
    end: int
    type: str
    text: str
    score: float = 1.0
    source: EntitySource = EntitySource.REGEX
    flags: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.start < 0 or self.end <= self.start:
            raise ValueError(f"Vị trí không hợp lệ: {self.start}..{self.end}")


@dataclass(frozen=True)
class Suspect:
    """Một chỗ nghi ngờ còn sót hoặc mới che một phần, chờ người duyệt quyết định.

    Dùng chung cho bộ dò thứ hai (second_detector.find_suspects) và kiến trúc lai (detect_hybrid).
    """

    start: int
    end: int
    type: str
    text: str
    score: float
    reason: str      # "sot": chưa có thực thể nào phủ; "che_mot_phan": thực thể hiện có chỉ phủ một phần
    covered: float   # tỉ lệ ký tự đã nằm trong thực thể hiện có (0 đến dưới 1)
    source_labels: tuple[str, ...] = ()   # nhãn gốc của mô hình, để giải thích cho người duyệt
    source: str = "openmed"               # nguồn của chỗ nghi ngờ: "openmed" hoặc "gliner"


@dataclass
class AnonymizeResult:
    text: str                                  # Văn bản đã ẩn danh, được phép gửi ra ngoài
    mapping: dict[str, str] = field(default_factory=dict)  # mã giữ chỗ -> giá trị gốc; M5 mã hóa trước khi lưu
    entities: list[Entity] = field(default_factory=list)


@dataclass
class RestoreResult:
    text: str                                        # Văn bản đã khôi phục giá trị gốc
    unresolved: list[str] = field(default_factory=list)  # Mã còn sót, cần cảnh báo người dùng
