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
