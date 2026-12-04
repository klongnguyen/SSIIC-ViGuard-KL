from viguard_engine import Mode, anonymize, detect, restore
from viguard_engine.validators import is_valid_luhn, is_valid_mobile, is_valid_mst


def test_mst_checksum():
    assert is_valid_mst("0100109106")
    assert is_valid_mst("0100109106-001")
    assert not is_valid_mst("0100109107")


def test_luhn():
    assert is_valid_luhn("4111 1111 1111 1111")
    assert not is_valid_luhn("4111 1111 1111 1112")


def test_mobile():
    assert is_valid_mobile("0912 345 678")
    assert is_valid_mobile("+84 912 345 678")
    assert not is_valid_mobile("0212345678")


def test_detect_and_roundtrip():
    text = "Liên hệ anh An qua 0912.345.678 hoặc an@congty.vn. Gọi lại 0912.345.678 nhé."
    entities = detect(text)
    types = [e.type for e in entities]
    assert types.count("SDT") == 2 and "EMAIL" in types

    result = anonymize(text, entities)
    assert "0912.345.678" not in result.text
    assert result.text.count("[SDT_1]") == 2  # cùng số điện thoại -> cùng mã

    back = restore(result.text, result.mapping)
    assert back.text == text and back.unresolved == []


def test_redact_keeps_no_mapping():
    text = "Email: an@congty.vn"
    result = anonymize(text, detect(text), Mode.REDACT)
    assert "an@congty.vn" not in result.text and result.mapping == {}


def test_restore_reports_unknown_code():
    back = restore("Kính gửi [HO_TEN_9]", {"[HO_TEN_1]": "Nguyễn Văn An"})
    assert back.unresolved == ["[HO_TEN_9]"]


# --- Lỗi 1: văn bản dấu tổ hợp (NFD) làm lệch vị trí và lộ dữ liệu ---

def test_nfd_input_does_not_leak():
    import unicodedata

    raw = unicodedata.normalize("NFD", "Ông Nguyễn Văn Ánh, email an@congty.vn")
    result = anonymize(raw, detect(raw))
    assert result.text == "Ông Nguyễn Văn Ánh, email [EMAIL_1]"
    assert result.mapping == {"[EMAIL_1]": "an@congty.vn"}


def test_anonymize_rejects_misaligned_or_overlapping_entities():
    import pytest
    from viguard_engine import Entity

    text = "Email: an@congty.vn"
    with pytest.raises(ValueError):
        anonymize(text, [Entity(0, 5, "EMAIL", "an@congty.vn")])
    with pytest.raises(ValueError):
        anonymize(text, [Entity(7, 15, "X", "an@cong"), Entity(10, 19, "Y", "congty.vn")])


# --- Lỗi 2: mọi dãy 12 số đều bị nhận là CCCD ---

def test_cccd_validation():
    from viguard_engine.validators import is_valid_cccd

    assert is_valid_cccd("079203001234")       # TP.HCM, nam, sinh 2003
    assert is_valid_cccd("001190012345")       # Hà Nội, nữ, sinh 1990
    assert not is_valid_cccd("202612050001")   # mã tỉnh 202 không tồn tại
    assert not is_valid_cccd("079503001234")   # chữ số thế kỷ 5 chưa thể có
    assert not is_valid_cccd("079299001234")   # năm sinh 2099 ở tương lai


def test_order_id_is_not_cccd():
    assert detect("Mã đơn hàng 202612050001") == []
    assert [e.type for e in detect("Số CCCD 079203001234")] == ["CCCD"]


# --- Lỗi 3: thứ tự ưu tiên giữa các loại regex trùng đoạn ---

def test_phone_vs_tax_code_uses_context():
    number = "0912345001"  # vừa là số di động hợp lệ, vừa đúng chữ số kiểm tra MST
    assert is_valid_mobile(number) and is_valid_mst(number)
    assert [e.type for e in detect(f"Gọi {number} nhé")] == ["SDT"]
    assert [e.type for e in detect(f"Mã số thuế: {number}")] == ["MST"]
