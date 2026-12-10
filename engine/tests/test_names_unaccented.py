"""W2: họ tên tiếng Việt viết không dấu. Toàn bộ dữ liệu là giả."""

import pytest

from viguard_engine import EntitySource, detect
from viguard_engine.names_unaccented import detect_unaccented_names


def names(text):
    return [e.text for e in detect_unaccented_names(text)]


@pytest.mark.parametrize("text, expected", [
    ("Ben B: Ong Nguyen Van An, dai dien cong ty.", ["Nguyen Van An"]),
    ("Khach hang Tran Thi Hoa da thanh toan.", ["Tran Thi Hoa"]),
    ("NGUYEN VAN BINH Giam doc", ["NGUYEN VAN BINH"]),
    ("Pham Hoang Nam gui email.", ["Pham Hoang Nam"]),
    ("Nguoi nhan: Huynh Ngoc Thu Thuy.", ["Huynh Ngoc Thu Thuy"]),
    ("Gui Tran Thanh nhe", ["Tran Thanh"]),                # "Thanh" vừa là đệm vừa là tên: không còn từ nào sau nó
    ("Anh Bui Duc Minh xac nhan.", ["Bui Duc Minh"]),
])
def test_unaccented_vietnamese_names_are_found(text, expected):
    assert names(text) == expected


def test_entity_fields_and_positions():
    text = "Lien he ong Nguyen Van An ngay mai."
    (e,) = detect_unaccented_names(text)
    assert (e.type, e.source) == ("HO_TEN", EntitySource.DICTIONARY)
    assert text[e.start:e.end] == e.text == "Nguyen Van An"


@pytest.mark.parametrize("text", [
    "Nguyen Van viet bai.",                    # chỉ có họ và đệm, không có tên gọi
    "Nguyen",                                  # chỉ họ
    "nguyen van an",                           # viết thường toàn bộ
    "NGUYEN Van An",                           # trộn kiểu chữ
    "Nguyen Van Giam doc",                     # "Giam" là chức danh, không phải tên
    "Dia chi: 12 Tran Hung Dao, Quan 1",        # tên đường sau số nhà
    "Dia chi: Duong Nguyen Hue, Quan 1",        # tên đường sau "Duong"
    "Pho Tran Phu va street Le Loi",
    "Nguyễn Văn An ký tên",                     # có dấu: thuộc mô hình, không phải W2
    "Hop dong so 12/2026 ngay 05",
])
def test_non_names_and_out_of_scope_text_are_ignored(text):
    assert names(text) == []


@pytest.mark.parametrize("text, expected", [
    ("Le Mans la mot cuoc dua", []),                       # họ nhập nhằng, không có danh xưng/nhãn
    ("Do Van Nam den", []),                                # "Do" cũng là từ thường: cần ngữ cảnh
    ("Ong Do Van Nam den", ["Do Van Nam"]),
    ("Ho ten: Le Thi Lan", ["Le Thi Lan"]),
    ("Mr. Ly Quoc Hung ky", ["Ly Quoc Hung"]),
    ("Nguoi dai dien: Mai Van Tuan", ["Mai Van Tuan"]),
    ("Em la Pham Hoa", ["Pham Hoa"]),
    ("The Ha Noi hotel", []),
])
def test_ambiguous_surnames_need_an_honorific_or_a_field_label(text, expected):
    assert names(text) == expected


def test_given_name_may_itself_be_an_ambiguous_surname():
    assert names("Ba Tran Thi Mai den.") == ["Tran Thi Mai"]


def test_two_names_in_a_row_are_both_found():
    assert names("Ong Tran Van Hai va ba Le Thi Hoa") == ["Tran Van Hai", "Le Thi Hoa"]


def test_detect_includes_w2_by_default_and_can_switch_it_off():
    text = "Ong Nguyen Van An ky hop dong."
    assert [e.text for e in detect(text)] == ["Nguyen Van An"]
    assert detect(text, {"unaccented_names": False}) == []


def test_w2_feeds_w1_short_names_in_the_same_document():
    text = "Ong Nguyen Van An dai dien. Hom sau anh An ky hop dong."
    found = detect(text)
    assert [e.text for e in found] == ["Nguyen Van An", "An"]


def test_street_name_after_a_house_number_is_not_a_person():
    found = detect("Địa chỉ: 12 Tran Hung Dao, Quận 1, TP Hồ Chí Minh")
    assert not any(e.type == "HO_TEN" for e in found)


def test_exclude_list_applies_to_unaccented_names():
    text = "Gui Nguyen Van An nhe"
    assert detect(text, {"exclude": ["Nguyen Van An"]}) == []
