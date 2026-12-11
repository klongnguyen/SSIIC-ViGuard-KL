"""Địa chỉ theo nhãn (address.py) và hậu xử lý tổ chức/địa chỉ của mô hình (ner.py).

Dữ liệu là giả, dựng lại theo lỗi gặp khi chạy thử một hợp đồng song ngữ thật (07/12/2026):
mô hình bắt "Party A/B", tên bộ, tòa án là tổ chức; sót phần lớn địa chỉ, nhất là địa chỉ tiếng Anh.
"""

import pytest

from viguard_engine import Label, detect
from viguard_engine.address import detect_labeled_addresses
from viguard_engine.ner import detect_with_model

from test_ner_vl09 import FakeModel


def _addresses(text):
    return [e.text for e in detect_labeled_addresses(text)]


@pytest.mark.parametrize("text,expected", [
    ("Địa chỉ: Quốc Lộ 51, Khu 5, Ấp 10, xã Phước An, Thành Phố Đồng Nai, Việt Nam.",
     "Quốc Lộ 51, Khu 5, Ấp 10, xã Phước An, Thành Phố Đồng Nai, Việt Nam"),
    ("Address: 51 highway, 5 quarter, 10 hamlet, Phuoc An commune, Dong Nai City, Viet Nam.",
     "51 highway, 5 quarter, 10 hamlet, Phuoc An commune, Dong Nai City, Viet Nam"),
    ("Bên A: Công ty X, mã số thuế 0310567896, địa chỉ 140 Lê Trọng Tấn, phường Tây Thạnh, TP. Hồ Chí Minh.",
     "140 Lê Trọng Tấn, phường Tây Thạnh, TP. Hồ Chí Minh"),
    ("Trụ sở chính: 12 Lê Lợi, P. Bến Thành, Q.1, TP. Hồ Chí Minh. Bên A đồng ý.",
     "12 Lê Lợi, P. Bến Thành, Q.1, TP. Hồ Chí Minh"),
    ("Địa chỉ thường trú (theo CCCD): Thôn 3, xã Hòa Phú, huyện Hòa Vang", "Thôn 3, xã Hòa Phú, huyện Hòa Vang"),
    ("Head office: Road 1, Long Thanh Industrial Park; Tel 0251 3514 999", "Road 1, Long Thanh Industrial Park"),
    ("Địa chỉ: Đường ĐT 741, Khu phố 3, phường Tân Bình", "Đường ĐT 741, Khu phố 3, phường Tân Bình"),
])
def test_labeled_address_takes_whole_field(text, expected):
    assert _addresses(text) == [expected]


@pytest.mark.parametrize("text,expected", [
    ("Địa chỉ: 12 Lê Lợi, Hà Nội, Tel: 0241234567", "12 Lê Lợi, Hà Nội"),
    ("Địa chỉ: 12 Lê Lợi, Hà Nội - Điện thoại: 0912345678", "12 Lê Lợi, Hà Nội"),
    ("Địa chỉ: 12 Lê Lợi, Hà Nội, MST: 0310567896", "12 Lê Lợi, Hà Nội"),
    ("Địa chỉ: 12 Lê Lợi, Hà Nội\nĐiện thoại: 0912345678", "12 Lê Lợi, Hà Nội"),
])
def test_labeled_address_stops_at_next_field(text, expected):
    assert _addresses(text) == [expected]


@pytest.mark.parametrize("text", [
    "Địa chỉ email: an@saoviet.vn",
    "Email Address: an@saoviet.vn",
    "IP address: 192.168.1.10",
    "Vui lòng gửi về địa chỉ Facebook của công ty",
    "Cập nhật địa chỉ mới cho khách hàng",
    "Địa chỉ\nSố 5 Hàng Bài",  # tiêu đề cột trong bảng: giá trị ở ô khác
    "Please address: the issue below",
])
def test_not_a_postal_address(text):
    assert _addresses(text) == []


def test_labeled_address_wins_over_model_fragments():
    text = "Địa chỉ: Quốc Lộ 51, Khu 5, Ấp 10, xã Phước An, Thành Phố Đồng Nai, Việt Nam.\nMã số thuế: 3603240938"
    model = FakeModel({"Quốc Lộ 51": ("address", 0.7), "Ấp 10, xã Phước An": ("address", 0.6)})
    found = [(e.type, e.text) for e in detect(text, None, model)]
    assert found == [("DIA_CHI", "Quốc Lộ 51, Khu 5, Ấp 10, xã Phước An, Thành Phố Đồng Nai, Việt Nam"),
                     ("MST", "3603240938")]


def test_model_fragments_merged_across_small_units_and_country():
    # Không có nhãn đứng trước: chỉ còn mô hình, nối mảnh qua "Khu 5" và lấy thêm ", Việt Nam"
    text = "Nhà máy đặt tại Quốc Lộ 51, Khu 5, Ấp 10, xã Phước An, Việt Nam, đi vào hoạt động năm 2020."
    model = FakeModel({"Quốc Lộ 51": ("address", 0.7), "Ấp 10": ("address", 0.6)})
    found = detect_with_model(text, model, [Label("DIA_CHI", "address", 0.45)])
    assert [e.text for e in found] == ["Quốc Lộ 51, Khu 5, Ấp 10, xã Phước An, Việt Nam"]


@pytest.mark.parametrize("phrase", [
    "Party A", "party B", "the Buyer", "Seller", "Both Parties", "bên cung cấp dịch vụ", "Bên D",
])
def test_contract_roles_are_not_organizations(phrase):
    model = FakeModel({phrase: ("organization", 0.9)})
    assert detect_with_model(f"Theo hợp đồng, {phrase} cam kết.", model, [Label("TO_CHUC", "organization", 0.5)]) == []


@pytest.mark.parametrize("phrase", ["Nhân viên", "nhân viên", "Cán bộ nhân viên", "Người lao động"])
def test_worker_role_words_are_not_names(phrase):
    model = FakeModel({phrase: ("person", 0.9)})
    assert detect_with_model(f"Khuyến khích {phrase} báo cáo.", model, [Label("HO_TEN", "person", 0.5)]) == []


def test_real_name_after_worker_role_is_kept():
    model = FakeModel({"Nhân viên Nguyễn Mạnh Chiến": ("person", 0.9), "Nguyễn Mạnh Chiến": ("person", 0.9)})
    found = detect_with_model("Nhân viên Nguyễn Mạnh Chiến ký.", model, [Label("HO_TEN", "person", 0.5)])
    assert any("Nguyễn Mạnh Chiến" in e.text for e in found)


@pytest.mark.parametrize("phrase", [
    "Liên Bộ tài chính-Công thương Việt Nam", "Ministry of Finance", "Toà án nhân dân", "Tòa án nhân dân TP. Hồ Chí Minh",
    "Ủy ban nhân dân phường Bến Thành", "Ngân hàng Nhà nước Việt Nam", "Chính phủ", "Sở Kế hoạch và Đầu tư",
])
def test_public_bodies_are_not_organizations(phrase):
    model = FakeModel({phrase: ("organization", 0.9)})
    assert detect_with_model(f"Căn cứ văn bản của {phrase}.", model, [Label("TO_CHUC", "organization", 0.5)]) == []


@pytest.mark.parametrize("phrase", [
    "Công ty TNHH Hiền Phát Vi Na", "HIEN PHAT VI NA COMPANY LIMITED", "Sopet Gas One", "Party Supplies JSC",
])
def test_real_companies_are_kept(phrase):
    model = FakeModel({phrase: ("organization", 0.9)})
    found = detect_with_model(f"Đại diện {phrase} ký.", model, [Label("TO_CHUC", "organization", 0.5)])
    assert [e.text for e in found] == [phrase]


# --- Tên doanh nghiệp theo loại hình pháp lý (org.py) ---

from viguard_engine.org import detect_company_names  # noqa: E402


@pytest.mark.parametrize("text,expected", [
    ("I- BÊN BÁN (Sau đây gọi tắt là Bên A): CÔNG TY TNHH MINH KHANG VI NA", ["CÔNG TY TNHH MINH KHANG VI NA"]),
    ("SELLER (Hereinafter referred to as Party A): MINH KHANG VI NA COMPANY LIMITED",
     ["MINH KHANG VI NA COMPANY LIMITED"]),
    ("BUYER (Hereinafter referred to as Party B): SAO MAI VIETNAM CO., LTD", ["SAO MAI VIETNAM CO., LTD"]),
    ("Bên A: Công ty TNHH Thương mại Sao Việt, mã số thuế 0310567896", ["Công ty TNHH Thương mại Sao Việt"]),
    ("Công ty Cổ phần Đầu tư và Phát triển Hòa Bình đã ký hợp đồng.", ["Công ty Cổ phần Đầu tư và Phát triển Hòa Bình"]),
    ("This contract is made between The Bright Star Trading Co., Ltd and others.", ["Bright Star Trading Co., Ltd"]),
    ("Đối tác là Cty CP ABC.", ["Cty CP ABC"]),
])
def test_company_names_by_legal_form(text, expected):
    assert [e.text for e in detect_company_names(text)] == expected


@pytest.mark.parametrize("text", [
    "Công ty sẽ thanh toán trong 30 ngày.",
    "Công ty cổ phần là loại hình doanh nghiệp phổ biến.",
    "Mỗi công ty TNHH phải có điều lệ.",
    "Party B shall pay within 30 days.",
])
def test_no_company_without_a_name(text):
    assert detect_company_names(text) == []
