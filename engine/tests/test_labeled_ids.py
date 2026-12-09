"""Số hộ chiếu, mã số BHXH, số thẻ BHYT theo nhãn; STK, CMND theo tiêu đề cột (Q16 = b).

Mọi số là giả. Các ca "bẫy" lấy từ biểu mẫu thật: bảng lương có cột "Khấu trừ BHXH" chứa số tiền,
tờ khai có "BHXH 8%", hóa đơn có mã sản phẩm dạng chữ + số.
"""

import pytest

from viguard_engine import detect
from viguard_engine.labeled_ids import detect_labeled_ids


def _found(text):
    return [(e.type, e.text) for e in detect(text)]


def _ids(text):
    return [(e.type, e.text) for e in detect_labeled_ids(text)]


@pytest.mark.parametrize("text,expected", [
    ("Số hộ chiếu: C4471820", ("HO_CHIEU", "C4471820")),
    ("13. Hộ chiếu phổ thông lần gần nhất (nếu có) số: C4471820    cấp ngày: 05/08/2014", ("HO_CHIEU", "C4471820")),
    ("Passport No.: B1234567", ("HO_CHIEU", "B1234567")),
    ("so ho chieu N2345671 cap tai Ha Noi", ("HO_CHIEU", "N2345671")),
    ("Số sổ BHXH: 4009812244", ("BHXH", "4009812244")),
    ("Mã số BHXH 7914253608, đơn vị đóng: Công ty X", ("BHXH", "7914253608")),
    # Ghi tắt: nhãn đứng sát số thì nhận cả dãy không đủ 10 số
    ("BHXH: 0190238", ("BHXH", "0190238")),
    ("Mã số bảo hiểm xã hội: 0190238", ("BHXH", "0190238")),
    ("Mã thẻ BHYT: DN4791234567890", ("BHYT", "DN4791234567890")),
    ("Thẻ bảo hiểm y tế số HC4790112233445, nơi KCB ban đầu: 79-024", ("BHYT", "HC4790112233445")),
])
def test_value_after_label(text, expected):
    assert expected in _found(text)


@pytest.mark.parametrize("text", [
    "Khấu trừ BHXH: 8%",
    "BHXH (8%): 1.029.000 đồng",
    "BHXH: 1029000 đồng",
    "Các khoản BHXH, BHYT, BHTN: 1029000",          # nhãn không sát số, dãy không đủ 10 số
    "Mức đóng BHXH năm 2026 tăng 5% so với 2025",
    "Mã sản phẩm C4471820, bảo hành 12 tháng",       # không có nhãn hộ chiếu
    "Số hộ chiếu: chưa có",
    "BHXH: 0000000000",                             # dãy điền cho có
    "Tờ khai BHXH mẫu TK1-TS, 12 trang",
])
def test_no_false_positive(text):
    assert not [t for t, _ in _found(text) if t in ("HO_CHIEU", "BHXH", "BHYT")]


def test_label_digits_between_belong_to_other_number():
    # "BHXH" thuộc về số tiền 8% đứng giữa, không thuộc số phía sau
    assert ("BHXH", "4009812244") not in _found("Đóng BHXH 8% trên lương 4009812244")


def test_bhxh_that_is_cccd_stays_cccd():
    # Từ 01/7/2025 mã số BHXH là số định danh cá nhân 12 số: gán CCCD (theo hướng dẫn gán nhãn)
    assert _found("Mã số BHXH: 079085001234") == [("CCCD", "079085001234")]


def test_bhxh_beats_mst_when_labelled():
    # 4009812204 tình cờ đúng chữ số kiểm tra MST; có nhãn BHXH thì là mã BHXH
    assert _found("Số sổ BHXH: 4009812204") == [("BHXH", "4009812204")]
    assert _found("MST: 4009812204") == [("MST", "4009812204")]


def test_bhyt_beats_card_number():
    # 13 số cuối của thẻ BHYT tình cờ đúng Luhn: lấy trọn số thẻ BHYT 15 ký tự
    assert _found("Số thẻ BHYT: DN4791234567899") == [("BHYT", "DN4791234567899")]


def test_label_on_previous_line():
    # Bảng Word hai cột: ô nhãn và ô giá trị thành hai dòng liền nhau
    assert ("BHXH", "4009812244") in _found("Mã số BHXH\n4009812244")
    assert ("HO_CHIEU", "C4471820") in _found("Số hộ chiếu:\nC4471820")
    # Dòng trước là câu dài, không phải ô nhãn
    assert ("BHXH", "4009812244") not in _found(
        "Người lao động có trách nhiệm tự kiểm tra quá trình đóng BHXH của mình hằng năm\n4009812244")


def test_table_columns():
    text = "\n".join([
        "STT | Họ và tên | Mã số BHXH | Số CMND | Số tài khoản nhận lương | Khấu trừ BHXH",
        "1 | Nguyễn Văn An | 4009812244 | 186826078 | 47464497917293 | 2310000",
        "2 | Trần Thị Bình | 7914253608 | 024949016 | 8110618963277 | 1207500",
    ])
    found = _ids(text)
    assert ("BHXH", "4009812244") in found and ("BHXH", "7914253608") in found
    assert ("CMND", "186826078") in found and ("CMND", "024949016") in found
    assert ("STK", "47464497917293") in found and ("STK", "8110618963277") in found
    # Cột tiền "Khấu trừ BHXH" không phải cột mã BHXH
    assert not [x for x in found if x[1] in ("2310000", "1207500")]


def test_table_tab_separated_and_ends_at_plain_line():
    text = "Họ tên\tSố hộ chiếu\nLê Văn C\tB7654321\nGhi chú: hộ chiếu cấp lại\nMã hàng\tC1234567"
    found = _ids(text)
    assert ("HO_CHIEU", "B7654321") in found
    assert ("HO_CHIEU", "C1234567") not in found  # bảng khác, tiêu đề không phải hộ chiếu


def test_row_with_different_width_ignored():
    text = "Họ tên | Mã số BHXH\nTổng | cộng | 4009812244"
    assert not _ids(text)
