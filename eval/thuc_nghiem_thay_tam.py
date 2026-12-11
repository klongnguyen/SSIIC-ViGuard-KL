"""Thay tạm thuộc tính của module trong một khối `with` (Bảng 3 bấm giờ theo bước, Bảng 4 tắt từng thành phần).

KHÔNG sửa engine: mọi phép thay chỉ sống trong khối `with` và luôn được trả về đúng đối tượng gốc khi ra khỏi khối, kể cả khi bên trong
có lỗi. Chỉ dùng thư viện chuẩn (import được bằng Python của kernel Colab); engine chỉ được nạp khi gọi `module_engine`.
"""
from __future__ import annotations

import importlib


def module_engine(ten):
    """Module `viguard_engine.<ten>` (ví dụ "detect", "ner", "fusion").

    Dùng `importlib.import_module`, KHÔNG dùng `import viguard_engine.detect as m`: `viguard_engine/__init__.py` có
    `from .detect import detect` nên thuộc tính `viguard_engine.detect` là HÀM `detect`, không phải module.
    """
    return importlib.import_module("viguard_engine." + ten)


class ThayTam:
    """`with ThayTam([(đối_tượng, "tên_thuộc_tính", lambda gốc: mới), ...]):` thay từng thuộc tính rồi trả lại theo thứ tự ngược.

    Giá trị mới được tính từ bản gốc ở thời điểm vào khối (nên có thể bọc lại bản gốc). Thuộc tính không tồn tại làm vào khối lỗi
    AttributeError (phép thay không áp dụng được, không tự tạo thuộc tính mới); những thay đổi đã làm trước đó được trả lại.
    """

    def __init__(self, thay):
        self._thay = list(thay)
        self._da_thay = []

    def __enter__(self):
        try:
            for doi_tuong, ten, tao in self._thay:
                goc = getattr(doi_tuong, ten)
                self._da_thay.append((doi_tuong, ten, goc))   # ghi trước khi đổi: lỗi giữa chừng vẫn trả lại được
                setattr(doi_tuong, ten, tao(goc))
        except BaseException:
            self._tra_lai()
            raise
        return self

    def __exit__(self, *loi):
        self._tra_lai()
        return False

    def _tra_lai(self):
        while self._da_thay:
            doi_tuong, ten, goc = self._da_thay.pop()
            setattr(doi_tuong, ten, goc)
