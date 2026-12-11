"""Bổ sung 11/12: số di động đầu cũ, số điện thoại bàn/tổng đài (tùy chọn chính sách), MST viết tách hoặc theo nhãn, CMND 12 số, tách số định danh khỏi
thực thể chữ chồng lên nó, lan che mọi lần xuất hiện. Dữ liệu đều là giả."""

import pytest

from viguard_engine import Entity, EntitySource, detect
from viguard_engine.detect import _resolve_overlaps
from viguard_engine.propagate import propagate_values
from viguard_engine.validators import (is_old_mobile, is_phone_number, is_valid_cmnd, is_valid_hotline, is_valid_landline,
                                       phone_digits)

LANDLINE = {"landline_numbers": True}


def types(text, policy=None):
    return [(e.type, e.text) for e in detect(text, policy)]


# --- Số điện thoại: di động đầu cũ (mặc định), số bàn/tổng đài (chỉ khi chính sách bật) ---

def test_old_eleven_digit_mobile_needs_keyword():
    assert types("SĐT: 0168 352 7491") == [("SDT", "0168 352 7491")]
    assert types("Điện thoại +84 1239 865 417") == [("SDT", "+84 1239 865 417")]
    assert types("Mã hồ sơ 01683527491") == []
    assert is_old_mobile("01994826351") and not is_old_mobile("01101234567") and not is_old_mobile("0168123456")


def test_organisation_landline_and_hotline_are_not_masked_by_default():
    # Hướng dẫn gán nhãn: số bàn, tổng đài của tổ chức là thông tin liên hệ công khai, không gán SDT
    assert types("Hotline: 028 3780 1122, tổng đài 1900 6868, ĐT (08) 3823 4567") == []

@pytest.mark.parametrize("text, value", [
    ("Điện thoại: (028) 3823 4567", "(028) 3823 4567"),
    ("VP Hà Nội 024 3936 1234.", "024 3936 1234"),
    ("Chi nhánh Đà Nẵng 0236.3822.123", "0236.3822.123"),
    ("Tel +84 28 3823 4567", "+84 28 3823 4567"),
    ("Số cố định 02838234567", "02838234567"),
])
def test_new_format_landline_without_keyword_or_with(text, value):
    assert ("SDT", value) in types(text, LANDLINE)


def test_landline_needs_valid_area_code():
    assert not is_valid_landline("02000000000")       # mã vùng 200 không tồn tại
    assert not is_valid_landline("0283823456")        # thiếu một số
    assert is_valid_landline("(+84) (0) 28 3823 4567")
    assert phone_digits("+84 912 345 678") == "0912345678"


def test_old_area_code_needs_keyword():
    assert types("ĐT: (08) 3823 4567", LANDLINE) == [("SDT", "(08) 3823 4567")]
    assert types("Fax 04 3826 1234", LANDLINE) == [("SDT", "04 3826 1234")]
    assert types("mã hồ sơ 04 3826 1234", LANDLINE) == []
    assert not is_phone_number("0000000000")


def test_hotline_needs_keyword():
    assert types("Hotline 1900 1234 hoặc tổng đài 1800.588.888", LANDLINE) == [("SDT", "1900 1234"), ("SDT", "1800.588.888")]
    assert types("Mã đơn 19001234 giao ngày 5", LANDLINE) == []
    assert is_valid_hotline("1900 123 456") and not is_valid_hotline("1900 12")


def test_money_is_not_a_phone_number():
    assert types("Số tiền 1.028.383.000 đồng, điện thoại 1.028.383.000", LANDLINE) == []


# --- Mã số thuế ---

def test_tax_code_grouped_and_branch():
    assert types("MST: 0312 345 678 - 001") == [("MST", "0312 345 678 - 001")]
    assert types("Mã số thuế 0101.234.567") == [("MST", "0101.234.567")]


def test_tax_code_with_wrong_check_digit_needs_label_right_before():
    assert types("Mã số thuế: 0101234568") == [("MST", "0101234568")]
    assert types("Số hợp đồng 0101234568") == []                   # không nhãn: chữ số kiểm tra sai thì bỏ
    assert types("MST công ty mẹ ghi ở phụ lục 3, số 0101234568") == []  # có số khác chen giữa nhãn và số


def test_tax_code_spaced_digits_in_form_box():
    text = "Mã số thuế\n0 1 0 1 2 3 4 5 6 8"
    assert ("MST", "0 1 0 1 2 3 4 5 6 8") in types(text)


def test_personal_tax_code_is_identity_number_but_keeps_tax_type():
    # Từ 01/7/2025 MST cá nhân là số định danh 12 chữ số: sau nhãn MST thì mang loại MST
    assert types("MST cá nhân: 079203001234") == [("MST", "079203001234")]
    assert types("Số CCCD: 079203001234") == [("CCCD", "079203001234")]


def test_money_after_tax_label_is_not_tax_code():
    assert types("Thuế GTGT (MST): 1.500.000.000 đồng") == []


# --- CMND 12 số ---

def test_twelve_digit_cmnd_follows_its_label():
    assert is_valid_cmnd("079203001234") and not is_valid_cmnd("999203001234")
    assert types("Số CMND: 079203001234 cấp ngày 01/01/2015") == [("CMND", "079203001234")]
    assert types("CMND 079 203 001 234") == [("CMND", "079 203 001 234")]
    # Nhãn gần nhất quyết định loại
    assert types("Số CMND/CCCD: 079203001234") == [("CCCD", "079203001234")]


# --- Tách số định danh khỏi thực thể chữ ---

def test_phone_inside_labeled_address_keeps_its_type():
    found = types("Địa chỉ: 12 Lê Lợi, Quận 1 ĐT 0912345678 Fax 02838234567", LANDLINE)
    assert ("SDT", "0912345678") in found and ("SDT", "02838234567") in found
    assert [t for t in found if t[0] == "DIA_CHI"] == [("DIA_CHI", "12 Lê Lợi, Quận 1 ĐT")]  # "Fax" không thành địa chỉ


def test_model_name_touching_email_is_kept_not_dropped():
    text = "Liên hệ Nguyễn Văn An (an.nguyen@congty.vn) để nhận hàng"
    start = text.index("Nguyễn")
    end = text.index(")") + 1
    model_name = Entity(start, end, "HO_TEN", text[start:end], 0.8, EntitySource.GLINER)
    email_at = text.index("an.nguyen")
    email = Entity(email_at, email_at + len("an.nguyen@congty.vn"), "EMAIL", "an.nguyen@congty.vn", 1.0, EntitySource.REGEX)
    out = [(e.type, e.text) for e in _resolve_overlaps(text, [model_name, email])]
    assert out == [("HO_TEN", "Nguyễn Văn An"), ("EMAIL", "an.nguyen@congty.vn")]


def test_entity_fully_inside_identifier_disappears():
    text = "SĐT 0912345678"
    model = Entity(4, 14, "DIA_CHI", "0912345678", 0.5, EntitySource.GLINER)
    phone = Entity(4, 14, "SDT", "0912345678", 1.0, EntitySource.REGEX)
    assert [(e.type, e.text) for e in _resolve_overlaps(text, [model, phone])] == [("SDT", "0912345678")]


# --- Lan che ---

def test_propagate_uppercase_name_in_signature_block():
    text = "Bên A: ông Nguyễn Văn An, giám đốc.\n...\nĐẠI DIỆN BÊN A\nNGUYỄN VĂN AN"
    start = text.index("Nguyễn")
    known = [Entity(start, start + 13, "HO_TEN", "Nguyễn Văn An", 0.9, EntitySource.GLINER)]
    added = propagate_values(text, known)
    assert [(e.type, e.text, e.source) for e in added] == [("HO_TEN", "NGUYỄN VĂN AN", EntitySource.GLINER)]


def test_propagate_skips_lowercase_common_words_and_short_values():
    text = "Ông Văn Minh nói về nền văn minh. Bà Hoa đến, Hoa ở lại."
    a = text.index("Văn Minh")
    b = text.index("Hoa")
    known = [Entity(a, a + 8, "HO_TEN", "Văn Minh", 0.9, EntitySource.GLINER),
             Entity(b, b + 3, "HO_TEN", "Hoa", 0.9, EntitySource.GLINER)]
    assert propagate_values(text, known) == []


def test_propagate_number_written_differently_and_without_keyword():
    text = ("STK 0071001234568 tại Vietcombank. Hai bên thống nhất thời hạn thanh toán là ba mươi ngày làm việc. "
            "Bên B chuyển khoản vào số 0071 0012 34568 trước ngày 5.")
    found = types(text)
    assert found == [("STK", "0071001234568"), ("STK", "0071 0012 34568")]
    assert types(text, {"propagate_values": False}) == [("STK", "0071001234568")]


def test_propagate_does_not_touch_covered_text():
    text = "Ông Nguyễn Văn An ký thay Công ty Nguyễn Văn An"
    org_at = text.index("Công ty")
    known = [Entity(4, 17, "HO_TEN", "Nguyễn Văn An", 0.9, EntitySource.GLINER),
             Entity(org_at, len(text), "TO_CHUC", text[org_at:], 1.0, EntitySource.REGEX)]
    assert propagate_values(text, known) == []
