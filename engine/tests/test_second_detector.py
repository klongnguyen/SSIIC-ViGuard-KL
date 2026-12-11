"""Bộ dò thứ hai ở tầng nghi ngờ (second_detector). Dùng mô hình giả để không cần torch/tệp mô hình.

Test với mô hình thật (nạp ~0,7 GB, chậm) ở cuối tệp, chỉ chạy khi đặt VIGUARD_OPENMED_PATH.
Chỉ dùng câu và số giả.
"""

import os
import re

import pytest

from viguard_engine import Entity, EntitySource, Suspect, accept_suspects, detect, find_suspects
from viguard_engine.second_detector import DEFAULT_LABEL_MAP, WordPred, decode_runs

# Loại có nhãn I- riêng trong mô hình thật (rút gọn); họ, tên đệm, tên chỉ có B-
INSIDE = frozenset({"PHONE", "STREET", "CITY", "COUNTY", "ORGANIZATION"})


class FakeWordModel:
    """Gán xác suất cho từng từ theo bảng {từ: {nhãn: xác suất}}; từ không có trong bảng là "O"."""

    name = "fake"

    def __init__(self, table: dict[str, dict[str, float]], inside=INSIDE):
        self.table = table
        self.inside_types = frozenset(inside)
        self.calls = 0

    def predict_words(self, text):
        self.calls += 1
        out = []
        for m in re.finditer(r"\S+", text):
            probs = self.table.get(m.group(), {"O": 1.0})
            out.append(WordPred(m.start(), m.end(), probs))
        return out


def ent(text: str, piece: str, typ: str = "HO_TEN") -> Entity:
    i = text.index(piece)
    return Entity(i, i + len(piece), typ, piece, 1.0, EntitySource.REGEX)


NAME_TABLE = {
    "NGUYỄN": {"B-LASTNAME": 0.40, "B-MIDDLENAME": 0.15, "O": 0.35},
    "VĂN": {"B-MIDDLENAME": 0.55, "O": 0.30},
    "AN": {"B-LASTNAME": 0.30, "B-FIRSTNAME": 0.35, "O": 0.30},
}


def test_missed_uppercase_name_becomes_suspect():
    text = "Hợp đồng ký với NGUYỄN VĂN AN tại Hà Nội"
    out = find_suspects(text, [], FakeWordModel(NAME_TABLE))
    assert [(s.type, s.text, s.reason, s.covered) for s in out] == [("HO_TEN", "NGUYỄN VĂN AN", "sot", 0.0)]
    assert out[0].start == text.index("NGUYỄN") and 0.5 <= out[0].score <= 1.0
    assert set(out[0].source_labels) == {"B-LASTNAME", "B-MIDDLENAME", "B-FIRSTNAME"}


def test_probabilities_sum_over_viguard_type():
    # Mỗi nhãn tên riêng chỉ 0,3 nhưng cộng theo loại HO_TEN thì 0,9: vẫn nhận, không bị nhãn "O" 0,1 hay ngưỡng loại
    table = {"AN": {"B-FIRSTNAME": 0.3, "B-LASTNAME": 0.3, "B-MIDDLENAME": 0.3, "O": 0.1}}
    assert [s.text for s in find_suspects("ký bởi AN", [], FakeWordModel(table))] == ["AN"]


def test_already_covered_entity_is_not_suspect():
    text = "Hợp đồng ký với NGUYỄN VĂN AN tại Hà Nội"
    covered = [ent(text, "NGUYỄN VĂN AN")]
    assert find_suspects(text, covered, FakeWordModel(NAME_TABLE)) == []
    # Lệch biên một dấu cách vẫn coi là đã phủ
    assert find_suspects(text, [ent(text, "NGUYỄN VĂN AN ")], FakeWordModel(NAME_TABLE)) == []


def test_partially_masked_name_is_reported():
    text = "Hợp đồng ký với NGUYỄN VĂN AN tại Hà Nội"
    out = find_suspects(text, [ent(text, "NGUYỄN VĂN")], FakeWordModel(NAME_TABLE))
    assert len(out) == 1 and out[0].reason == "che_mot_phan"
    assert out[0].text == "NGUYỄN VĂN AN" and 0.7 < out[0].covered < 0.8


def test_below_threshold_or_beaten_by_other_label_is_ignored():
    text = "ký bởi AN"
    # Nhãn "không phải" lớn hơn thì không nghi ngờ, dù hạ ngưỡng
    low = {"AN": {"B-FIRSTNAME": 0.40, "O": 0.60}}
    assert find_suspects(text, [], FakeWordModel(low)) == []
    assert find_suspects(text, [], FakeWordModel(low), min_score=0.3) == []
    # Loại không cần che (DATE) thắng loại cần che thì không phải nghi ngờ
    unmapped = {"AN": {"B-FIRSTNAME": 0.55, "B-DATE": 0.40, "O": 0.05}}
    assert len(find_suspects(text, [], FakeWordModel(unmapped))) == 1
    unmapped_wins = {"AN": {"B-FIRSTNAME": 0.50, "B-DATE": 0.60}}
    assert find_suspects(text, [], FakeWordModel(unmapped_wins)) == []
    # Điểm thắng "không phải" nhưng dưới ngưỡng: hạ ngưỡng thì lấy thêm
    weak = {"AN": {"B-FIRSTNAME": 0.45, "O": 0.40}}
    assert find_suspects(text, [], FakeWordModel(weak)) == []
    assert len(find_suspects(text, [], FakeWordModel(weak), min_score=0.4)) == 1


def test_names_with_only_b_labels_merge_but_phones_with_inside_split():
    text = "Gọi Trần Thị Hoa số 0912 345 678 0987 654 321 nhé"
    table = {
        "Trần": {"B-LASTNAME": 0.9}, "Thị": {"B-MIDDLENAME": 0.9}, "Hoa": {"B-FIRSTNAME": 0.9},
        "0912": {"B-PHONE": 0.95}, "345": {"I-PHONE": 0.95}, "678": {"I-PHONE": 0.95},
        "0987": {"B-PHONE": 0.95}, "654": {"I-PHONE": 0.95}, "321": {"I-PHONE": 0.95},
    }
    out = find_suspects(text, [], FakeWordModel(table))
    assert [(s.type, s.text) for s in out] == [("HO_TEN", "Trần Thị Hoa"), ("SDT", "0912 345 678"), ("SDT", "0987 654 321")]


def test_honorific_role_and_public_body_are_cleaned():
    text = "ông Hoa đại diện Bên A và Bộ Tài chính"
    table = {
        "ông": {"B-FIRSTNAME": 0.9}, "Hoa": {"B-FIRSTNAME": 0.9},
        "Bên": {"B-ORGANIZATION": 0.9}, "A": {"I-ORGANIZATION": 0.9},
        "Bộ": {"B-ORGANIZATION": 0.9}, "Tài": {"I-ORGANIZATION": 0.9}, "chính": {"I-ORGANIZATION": 0.9},
    }
    assert [(s.type, s.text) for s in find_suspects(text, [], FakeWordModel(table))] == [("HO_TEN", "Hoa")]


def test_edge_punctuation_trimmed_and_short_numbers_rejected():
    text = "Mail an@abc.vn. SĐT 09"
    table = {"an@abc.vn.": {"B-EMAIL": 0.95}, "09": {"B-PHONE": 0.9}}
    out = find_suspects(text, [], FakeWordModel(table))
    assert [(s.type, s.text) for s in out] == [("EMAIL", "an@abc.vn")]
    assert text[out[0].start:out[0].end] == "an@abc.vn"


def test_numeric_span_is_cut_to_digit_core_and_lone_year_is_not_a_birth_date():
    text = "MST 0310567896/HĐVC sinh 23/08/1998 năm 2010"
    table = {
        "0310567896/HĐVC": {"B-PHONE": 0.9}, "23/08/1998": {"B-DATEOFBIRTH": 0.95}, "2010": {"B-DATEOFBIRTH": 0.9},
    }
    out = find_suspects(text, [], FakeWordModel(table))
    assert [(s.type, s.text) for s in out] == [("SDT", "0310567896"), ("NGAY_SINH", "23/08/1998")]
    # Phần số đã được thực thể hiện có phủ thì phần chữ dính sau dấu / không còn bị gợi ý
    assert find_suspects(text, [ent(text, "0310567896", "MST")], FakeWordModel(table))[0].type == "NGAY_SINH"


def test_fragmented_address_is_joined():
    text = "Địa chỉ: 12 Lê Lợi, Quận 1, TP. Hồ Chí Minh."
    table = {
        "12": {"B-STREET": 0.8}, "Lê": {"B-STREET": 0.7}, "Lợi,": {"I-STREET": 0.7},
        "Quận": {"B-COUNTY": 0.7}, "1,": {"I-COUNTY": 0.7},
        "TP.": {"B-CITY": 0.8}, "Hồ": {"I-CITY": 0.9}, "Chí": {"I-CITY": 0.9}, "Minh.": {"I-CITY": 0.9},
    }
    out = find_suspects(text, [], FakeWordModel(table))
    assert [(s.type, s.text) for s in out] == [("DIA_CHI", "12 Lê Lợi, Quận 1, TP. Hồ Chí Minh")]
    assert set(out[0].source_labels) >= {"B-STREET", "B-COUNTY", "B-CITY"}


def test_lone_building_number_is_not_an_address():
    assert find_suspects("Phòng 12", [], FakeWordModel({"12": {"B-BUILDINGNUMBER": 0.9}})) == []


def test_exclude_list_applies():
    text = "Công ty ABC ký hợp đồng"
    table = {"Công": {"B-ORGANIZATION": 0.9}, "ty": {"I-ORGANIZATION": 0.9}, "ABC": {"I-ORGANIZATION": 0.9}}
    assert len(find_suspects(text, [], FakeWordModel(table))) == 1
    assert find_suspects(text, [], FakeWordModel(table), exclude=["công ty abc"]) == []


def test_custom_label_map_and_unmapped_labels():
    text = "Số lạ ZX99"
    table = {"ZX99": {"B-MACADDRESS": 0.9}}
    assert find_suspects(text, [], FakeWordModel(table)) == []
    got = find_suspects(text, [], FakeWordModel(table), label_map={"MACADDRESS": "MA_LA"})
    assert got == [] or got[0].type == "MA_LA"   # loại chưa có luật kiểm tra dạng: chỉ cần không lỗi và không nhận loại ngoài bảng


def test_does_not_touch_entities_or_default_detect():
    text = "Hợp đồng ký với NGUYỄN VĂN AN, email an.nguyen@abc.vn"
    entities = detect(text)
    snapshot = list(entities)
    table = dict(NAME_TABLE)
    table["AN,"] = table.pop("AN")   # trong văn bản từ này dính dấu phẩy
    table["an.nguyen@abc.vn"] = {"B-EMAIL": 0.95}
    out = find_suspects(text, entities, FakeWordModel(table))
    assert entities == snapshot                       # không sửa đầu vào
    assert detect(text) == snapshot                   # detect() không biết gì về bộ dò thứ hai
    assert [(s.type, s.text) for s in out] == [("HO_TEN", "NGUYỄN VĂN AN")]   # email đã được regex che nên không nghi ngờ


def test_overlapping_suspects_keep_higher_score():
    text = "Quỹ An Phát"
    table = {
        "Quỹ": {"B-ORGANIZATION": 0.9}, "An": {"I-ORGANIZATION": 0.9, "B-FIRSTNAME": 0.1},
        "Phát": {"I-ORGANIZATION": 0.9},
    }
    out = find_suspects(text, [], FakeWordModel(table))
    assert [(s.type, s.text) for s in out] == [("TO_CHUC", "Quỹ An Phát")]


def test_empty_text_and_nfc_normalization():
    model = FakeWordModel({})
    assert find_suspects("   ", [], model) == [] and model.calls == 0
    assert find_suspects("không có gì", [], model) == []


def test_decode_runs_respects_line_boundaries():
    text = "Hoa\nLan"
    words = [WordPred(0, 3, {"B-FIRSTNAME": 0.9}), WordPred(4, 7, {"B-FIRSTNAME": 0.9})]
    runs = decode_runs(text, words, frozenset())
    assert [(r.start, r.end) for r in runs] == [(0, 3), (4, 7)]   # xuống dòng thì không nối thành một tên


def test_default_label_map_targets_known_types():
    # Mã loại đích phải là mã ViGuard đã có hoặc loại gợi ý riêng của tầng nghi ngờ
    known = {"HO_TEN", "SDT", "EMAIL", "STK", "SO_THE", "DIA_CHI", "TO_CHUC", "DINH_DANH", "NGAY_SINH"}
    assert set(DEFAULT_LABEL_MAP.values()) <= known



def test_accept_suspects_replaces_overlapped_entities_and_keeps_the_rest():
    text = "Ông Nguyễn Văn An, SĐT 0912345678"
    entities = [Entity(4, 9, "HO_TEN", "Nguyễn", 0.9), Entity(24, 34, "SDT", "0912345678", 1.0)]
    suspect = Suspect(4, 17, "HO_TEN", "Nguyễn Văn An", 0.8, "che_mot_phan", 0.4)
    out = accept_suspects(entities, [suspect])
    assert [(e.start, e.end, e.type) for e in out] == [(4, 17, "HO_TEN"), (24, 34, "SDT")]
    assert accept_suspects(entities, []) == entities


# --- Mô hình thật (chậm): VIGUARD_OPENMED_PATH=<thư mục mo-hinh>/openmed-pii-vi ---

_REAL = os.environ.get("VIGUARD_OPENMED_PATH")


@pytest.fixture(scope="module")
def real_model():
    from viguard_engine import TokenClassifierModel

    return TokenClassifierModel(_REAL)


@pytest.mark.skipif(not _REAL, reason="đặt VIGUARD_OPENMED_PATH để chạy với mô hình thật")
def test_real_model_finds_phone_and_email_with_valid_offsets(real_model):
    text = "Liên hệ bà Trần Thị Hoa, SĐT 0912 345 678, email an.nguyen@abc.vn để biết thêm."
    out = find_suspects(text, [], real_model)
    assert all(text[s.start:s.end] == s.text for s in out)
    kinds = {s.type for s in out}
    assert "SDT" in kinds and "EMAIL" in kinds


@pytest.mark.skipif(not _REAL, reason="đặt VIGUARD_OPENMED_PATH để chạy với mô hình thật")
def test_real_model_long_text_uses_several_windows(real_model):
    filler = "Đây là đoạn văn bản dài không chứa thông tin nhạy cảm nào cả. " * 120
    text = "SĐT 0912 345 678. " + filler + "Email cuối: an.nguyen@abc.vn."
    assert len(real_model._tok(text, add_special_tokens=False)["input_ids"]) > 510   # buộc phải cắt nhiều cửa sổ
    out = find_suspects(text, [], real_model)
    assert all(text[s.start:s.end] == s.text for s in out)
    assert {s.text for s in out if s.type == "EMAIL"} == {"an.nguyen@abc.vn"}
    assert any(s.type == "SDT" and s.start < 40 for s in out)


# --- Bộ lọc luật cho gợi ý (rules=...) ---

from viguard_engine.second_detector import SUSPECT_RULES, filter_suspects  # noqa: E402


def sus(typ: str, piece: str, text: str) -> Suspect:
    i = text.index(piece)
    return Suspect(i, i + len(piece), typ, piece, 0.9, "sot", 0.0)


def test_rules_default_off_keeps_old_behaviour():
    text = "Hợp đồng ký với NGUYỄN VĂN AN tại Hà Nội"
    a = find_suspects(text, [], FakeWordModel(NAME_TABLE))
    b = find_suspects(text, [], FakeWordModel(NAME_TABLE), rules=())
    c = find_suspects(text, [], FakeWordModel(NAME_TABLE), rules=None)
    assert a == b == c


def test_unknown_rule_name_is_rejected():
    with pytest.raises(ValueError):
        filter_suspects("x", [], [], rules=["khong_co"])


@pytest.mark.parametrize("typ,piece,ok", [
    ("SO_THE", "4111 1111 1111 1111", True),     # đúng Luhn
    ("SO_THE", "4111 1111 1111 1112", False),    # sai Luhn
    ("NGAY_SINH", "15/08/1990", True),
    ("NGAY_SINH", "31/02/1990", False),          # không có ngày này
    ("NGAY_SINH", "15/08/2090", False),          # tương lai
    ("SDT", "0912345678", True),
    ("SDT", "12345", False),
    ("STK", "123456789012", False),              # dãy tăng dần điền cho có
    ("EMAIL", "an@abc.vn", True),
    ("EMAIL", "an@abc", False),
    ("DINH_DANH", "079089012345", True),
    ("DINH_DANH", "12345", False),
])
def test_form_rule(typ, piece, ok):
    text = f"Thông tin {piece} ghi chú"
    kept, dropped = filter_suspects(text, [sus(typ, piece, text)], [], rules=["hinh_thuc"])
    assert bool(kept) is ok and bool(dropped) is (not ok)


@pytest.mark.parametrize("typ,piece,prefix,ok", [
    ("HO_TEN", "Nguyễn Văn An", "", True),
    ("HO_TEN", "NGUYỄN VĂN AN", "", True),
    ("HO_TEN", "nhân viên", "", False),          # chữ thường, một cụm chung
    ("HO_TEN", "Chiến", "", False),              # một từ, không có danh xưng
    ("HO_TEN", "Chiến", "ông ", True),           # một từ nhưng có danh xưng
    ("HO_TEN", "Chiến", "Họ và tên: ", True),
    ("TO_CHUC", "CÔNG TY TNHH ABC", "", True),
    ("TO_CHUC", "THUÊ XE", "", False),           # tiêu đề hợp đồng
    ("TO_CHUC", "Minh Khang", "Đơn vị: ", True),
    ("DIA_CHI", "12 Lê Lợi", "", True),
    ("DIA_CHI", "phường Bến Thành", "", True),
    ("DIA_CHI", "Hà Nội", "", False),            # tên riêng không đủ dấu hiệu địa chỉ
])
def test_context_rule(typ, piece, prefix, ok):
    text = f"Dòng trước.\n{prefix}{piece} ghi chú"
    kept, _ = filter_suspects(text, [sus(typ, piece, text)], [], rules=["ngu_canh"])
    assert bool(kept) is ok


def test_duplicate_rule_drops_value_already_masked():
    text = "Ông Nguyễn Văn An ký. Nguyễn Văn An xác nhận."
    first = ent(text, "Nguyễn Văn An")
    s = sus("HO_TEN", "Nguyễn Văn An", text)
    kept, dropped = filter_suspects(text, [s], [first], rules=["trung"])
    assert kept == [] and dropped[0][1] == "trung"
    assert filter_suspects(text, [s], [first], rules=["hinh_thuc"])[0] == [s]   # luật khác không loại


def test_rules_applied_inside_find_suspects():
    text = "Dòng.\nHợp đồng ký với NGUYỄN VĂN AN tại Hà Nội"
    lower = {"chủ": {"B-FIRSTNAME": 0.9, "O": 0.1}, "xe": {"B-LASTNAME": 0.9, "O": 0.1}}
    text2 = text + " và chủ xe"
    with_rules = find_suspects(text2, [], FakeWordModel({**NAME_TABLE, **lower}), rules=SUSPECT_RULES)
    without = find_suspects(text2, [], FakeWordModel({**NAME_TABLE, **lower}))
    assert [s.text for s in with_rules] == ["NGUYỄN VĂN AN"]
    assert "chủ xe" in [s.text for s in without]


@pytest.mark.parametrize("typ,piece,prefix,ok", [
    ("DIA_CHI", "phuong Ben Thanh", "", True),     # không dấu
    ("DIA_CHI", "Ha Noi", "", False),
    ("TO_CHUC", "CONG TY TNHH ABC", "", True),
    ("HO_TEN", "Chien", "ong ", True),
])
def test_context_rule_works_without_accents(typ, piece, prefix, ok):
    text = f"Dong truoc.\n{prefix}{piece} ghi chu"
    assert bool(filter_suspects(text, [sus(typ, piece, text)], [], rules=["ngu_canh"])[0]) is ok
