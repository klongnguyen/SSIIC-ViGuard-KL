"""VL07: CCCD viết cách, CMND cũ, số tài khoản, và các thuật toán bổ sung (quyết định Q4, Q7)."""

import pytest

from viguard_engine import anonymize, detect, restore
from viguard_engine.validators import is_dummy_number, is_valid_cccd


def types(text):
    return [(e.type, e.text) for e in detect(text)]


# --- CCCD viết cách ---

@pytest.mark.parametrize("value", ["079203001234", "079 203 001 234", "079.203.001.234", "0792 0300 1234", "079-203-001-234"])
def test_cccd_spaced_forms(value):
    assert types(f"CCCD: {value}, cấp ngày 01/01/2021") == [("CCCD", value)]


def test_cccd_spaced_requires_consistent_separator():
    # Lẫn dấu cách và dấu chấm: không phải cách viết CCCD thường gặp
    assert all(t != "CCCD" for t, _ in types("Mã 079 203.001 234"))


def test_cccd_not_cut_from_longer_number():
    # Ba nhóm 4 số đầu của số thẻ 16 số không được nhận là CCCD
    assert types("Thẻ 4111 1111 1111 1111") == [("SO_THE", "4111 1111 1111 1111")]


# --- CMND 9 số: chỉ khi có từ khóa ---

def test_cmnd_needs_keyword():
    assert types("Số CMND 025123456 do CA TP.HCM cấp") == [("CMND", "025123456")]
    assert types("Chứng minh nhân dân số: 025 123 456") == [("CMND", "025 123 456")]
    assert types("Đơn giá 125000000 đồng") == []
    assert types("Mã hàng 025123456") == []


def test_cmnd_keyword_must_belong_to_this_number():
    # "CMND" thuộc về số thứ nhất; dãy 9 số phía sau đứng sau một số khác nên không được nhận
    found = types("CMND 025123456, mã nhân viên 123450987")
    assert found == [("CMND", "025123456")]


# --- Số tài khoản: chỉ khi có STK hoặc tên ngân hàng ---

def test_bank_account_with_keyword_before_or_bank_after():
    assert types("STK: 1903 5555 8888 01 tại Techcombank") == [("STK", "1903 5555 8888 01")]
    assert types("Số tài khoản 0071000123457 Vietcombank") == [("STK", "0071000123457")]
    assert types("chuyển khoản vào 0071000123457 tại Vietcombank") == [("STK", "0071000123457")]
    assert types("Mã nhân viên 0071000123457") == []


def test_bank_account_that_looks_like_a_phone_number():
    # Nhiều ngân hàng cho chọn số điện thoại làm số tài khoản: từ khóa gần nhất quyết định
    assert types("STK MB Bank: 0912345678") == [("STK", "0912345678")]
    assert types("SĐT: 0912345678") == [("SDT", "0912345678")]


def test_amount_after_account_is_not_an_account():
    found = types("Chuyển vào STK 0071000123457 số tiền 15.000.000 đồng")
    assert found == [("STK", "0071000123457")]


# --- Thuật toán bổ sung ---

def test_dummy_numbers():
    assert is_dummy_number("000000000") and is_dummy_number("123456789") and is_dummy_number("987654321")
    assert not is_dummy_number("203001234")
    assert not is_valid_cccd("001000000000")  # mã tỉnh hợp lệ nhưng phần sau toàn số 0
    assert types("CMND: 123456789") == []
    assert types("STK: 1111111111") == []


def test_negative_keyword_for_cccd():
    # 001212345678 đúng mọi quy tắc CCCD (Hà Nội, nữ, sinh 2012) nhưng đứng sau "mã đơn hàng"
    assert is_valid_cccd("001212345678")
    assert types("Mã đơn hàng 001212345678") == []
    assert types("Mã đơn hàng của khách có CCCD 001212345678") == [("CCCD", "001212345678")]


def test_keyword_matches_whole_words_only():
    # "tel" trong "hotel" không phải từ khóa điện thoại; số vẫn được nhận nhưng không nhờ từ khóa
    from viguard_engine.detect import _CTX_BEFORE, _distance_before

    text = "Hotel 0912345678"
    assert _distance_before(text, 6, _CTX_BEFORE["SDT"]) is None


def test_nearest_keyword_wins_between_tax_code_and_phone():
    number = "0912345001"  # vừa là số di động, vừa đúng chữ số kiểm tra MST
    assert types(f"MST: 0100109106, SĐT: {number}") == [("MST", "0100109106"), ("SDT", number)]


def test_same_number_written_differently_gets_one_code():
    text = "Gọi 0912.345.678 hoặc 0912345678 hoặc +84 912 345 678"
    result = anonymize(text, detect(text))
    assert result.text == "Gọi [SDT_1] hoặc [SDT_1] hoặc [SDT_1]"


# --- Q7: mã nhãn tùy biến có chữ số ---

def test_restore_custom_code_with_digits():
    back = restore("Dự án [MA_DU_AN_2026_1] và [MA_DU_AN_2026_2]", {"[MA_DU_AN_2026_1]": "DA-2026-X9"})
    assert back.text == "Dự án DA-2026-X9 và [MA_DU_AN_2026_2]"
    assert back.unresolved == ["[MA_DU_AN_2026_2]"]


def test_province_codes_match_reviewed_table():
    """Danh sách mã tỉnh trong mã nguồn phải trùng bảng trưởng nhóm đã đối chiếu (Q2, 07/12/2026)."""
    import re
    from pathlib import Path

    from viguard_engine.validators import CCCD_PROVINCE_CODES

    table = (Path(__file__).resolve().parents[2] / "docs" / "doi-chieu-ma-tinh-cccd.md").read_text(encoding="utf-8")
    reviewed = set(re.findall(r"^\|\s*(\d{3})\s*\|", table, re.MULTILINE))
    assert reviewed == set(CCCD_PROVINCE_CODES)
