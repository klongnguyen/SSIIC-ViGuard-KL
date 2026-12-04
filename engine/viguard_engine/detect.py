"""Bộ phát hiện thực thể (module M1).

Bản khung: hiện mới nhận diện email, số di động, mã số thuế và số thẻ
bằng regex + kiểm tra hợp lệ, đủ để backend và giao diện tích hợp sớm.
Các việc còn lại:
  - VL07: hoàn thiện regex CCCD, STK (theo từ khóa ngữ cảnh)
  - VL09: chuẩn hóa NFC, mở rộng viết tắt, GLiNER, cắt đoạn gối đầu, giải quyết xung đột
  - CK07: kết hợp mô hình NER tiếng Việt, từ điển, mẫu ngữ cảnh
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any, Callable

from .entities import Entity, EntitySource
from . import validators as v

_Rule = tuple[str, re.Pattern[str], Callable[[str], bool] | None]

_RULES: list[_Rule] = [
    ("EMAIL", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), None),
    ("SDT", re.compile(r"(?<!\d)(?:\+?84|0)(?:[\s.-]?\d){9}(?!\d)"), v.is_valid_mobile),
    ("MST", re.compile(r"(?<!\d)\d{10}(?:-?\d{3})?(?!\d)"), v.is_valid_mst),
    ("CCCD", re.compile(r"(?<!\d)\d{12}(?!\d)"), v.is_valid_cccd),
    ("SO_THE", re.compile(r"(?<!\d)(?:\d[\s-]?){12,18}\d(?!\d)"), v.is_valid_luhn),
]


def normalize(text: str) -> str:
    """Đưa văn bản về Unicode dạng dựng sẵn (NFC) trước mọi bước nhận diện."""
    return unicodedata.normalize("NFC", text)


def _detect_regex(text: str) -> list[Entity]:
    found: list[Entity] = []
    for etype, pattern, check in _RULES:
        for m in pattern.finditer(text):
            if check is None or check(m.group()):
                found.append(Entity(m.start(), m.end(), etype, m.group(), 1.0, EntitySource.REGEX))
    return found


def _resolve_overlaps(entities: list[Entity]) -> list[Entity]:
    """Khi hai thực thể chồng lấn: ưu tiên regex, rồi đoạn dài hơn, rồi điểm cao hơn."""

    def priority(e: Entity) -> tuple[int, int, float]:
        return (1 if e.source == EntitySource.REGEX else 0, e.end - e.start, e.score)

    kept: list[Entity] = []
    for e in sorted(entities, key=priority, reverse=True):
        if all(e.end <= k.start or e.start >= k.end for k in kept):
            kept.append(e)
    return sorted(kept, key=lambda e: e.start)


def detect(text: str, policy: dict[str, Any] | None = None) -> list[Entity]:
    """Trả danh sách thực thể nhạy cảm trong văn bản, sắp theo vị trí.

    policy: cấu hình chính sách của phòng ban (nhãn tùy biến, ngưỡng, danh sách loại trừ).
    Bản khung chưa dùng tới; định dạng sẽ chốt cùng backend ở VL13.
    """
    text = normalize(text)
    entities = _detect_regex(text)
    # TODO(VL09): thêm kết quả từ GLiNER cho họ tên, tổ chức, địa chỉ, nhãn tùy biến
    return _resolve_overlaps(entities)
