"""W1: liên kết tên gọi ngắn ("anh Khoa") với họ tên đầy đủ trong cùng tài liệu. Dữ liệu hoàn toàn giả."""

import time

import pytest

from viguard_engine import Entity, EntitySource, detect
from viguard_engine.coref import link_short_names


def person(text: str, name: str) -> Entity:
    i = text.index(name)
    return Entity(i, i + len(name), "HO_TEN", name, 0.9, EntitySource.GLINER)


def linked(text: str, *names: str) -> list[str]:
    return [e.text for e in link_short_names(text, [person(text, n) for n in names])]


def test_short_names_after_honorific_are_linked():
    text = ("Ông Trần Minh Khoa làm đại diện. Anh Khoa ký hợp đồng, chị Mai gửi bản sao. "
            "Lê Thị Mai phụ trách. Ông Vinh báo cáo. Phạm Quốc Vinh có mặt. Ms Mitchell trả lời. Sarah Mitchell đã đồng ý.")
    got = linked(text, "Trần Minh Khoa", "Lê Thị Mai", "Phạm Quốc Vinh", "Sarah Mitchell")
    assert got == ["Khoa", "Mai", "Vinh", "Mitchell"]


def test_only_the_name_is_added_not_the_honorific():
    text = "Phạm Quốc Vinh có mặt. Ông Vinh báo cáo."
    (e,) = link_short_names(text, [person(text, "Phạm Quốc Vinh")])
    assert (e.type, e.source, e.text) == ("HO_TEN", EntitySource.DICTIONARY, "Vinh")
    assert text[e.start:e.end] == "Vinh" and text[e.start - 4:e.start] == "Ông "


def test_two_word_tail_of_long_name():
    text = "Trần Minh Khoa đến. Anh Minh Khoa ngồi cạnh."
    assert linked(text, "Trần Minh Khoa") == ["Minh Khoa"]


@pytest.mark.parametrize("text", [
    "Trần Minh Khoa đến. Khoa nói rằng ổn.",              # thiếu danh xưng
    "Trần Minh Khoa đến. Anh khoa nói rằng ổn.",          # không viết hoa chữ cái đầu
    "Trần Minh Khoa đến. Anh Khoang nói rằng ổn.",        # chỉ khớp một phần của từ
    "Trần Minh Khoa đến. Tranh Khoa nói.",                # danh xưng "anh" nằm cuối một từ khác
    "Trần Minh Khoa đến. Anh\nKhoa nói.",                 # xuống dòng giữa danh xưng và tên
])
def test_conservative_rules_do_not_link(text):
    assert linked(text, "Trần Minh Khoa") == []


def test_common_word_names_need_an_honorific():
    text = "Lê Thị Mai đến. Tháng Mai và Hoa Lan nở. Chị Mai về."
    assert linked(text, "Lê Thị Mai") == ["Mai"]


def test_all_caps_full_name_links_capitalized_short_name():
    text = "NGUYỄN VĂN KHOA là bên B. Anh Khoa ký tên."
    assert linked(text, "NGUYỄN VĂN KHOA") == ["Khoa"]


def test_single_word_person_is_not_a_source():
    text = "Hùng đến. Anh Hùng ngồi."
    assert linked(text, "Hùng") == []


def test_existing_entities_are_never_overlapped_or_duplicated():
    text = "Trần Minh Khoa đến. Anh Khoa ký."
    start = text.index("Khoa ký")
    existing = [person(text, "Trần Minh Khoa"), Entity(start, start + 4, "HO_TEN", "Khoa", 0.8, EntitySource.GLINER)]
    assert link_short_names(text, existing) == []
    as_org = [person(text, "Trần Minh Khoa"), Entity(start, start + 4, "TO_CHUC", "Khoa", 0.8, EntitySource.GLINER)]
    assert link_short_names(text, as_org) == []


def test_non_breaking_space_and_dotted_english_honorific():
    text = "Sarah Mitchell đến. Ms. Mitchell trả lời."
    assert linked(text, "Sarah Mitchell") == ["Mitchell"]


def test_many_names_stay_fast():
    def tail(i: int) -> str:  # tên chỉ gồm chữ cái, khác nhau theo i
        return "Ten" + chr(65 + i // 26) + chr(65 + i % 26)

    names = [f"Nguyễn Văn {tail(i)}" for i in range(500)]
    text = " ".join(f"{n} đến. Anh {tail(i)} ký." for i, n in enumerate(names))
    start = time.perf_counter()
    got = link_short_names(text, [person(text, n) for n in names])
    assert time.perf_counter() - start < 2
    assert len(got) == 500


# --- tích hợp trong detect() ---

POLICY = {"keywords": [{"code": "HO_TEN", "terms": ["Trần Minh Khoa"]}]}
TEXT = "Ông Trần Minh Khoa làm đại diện. Hôm sau anh Khoa ký hợp đồng."


def test_detect_links_short_name_by_default():
    found = detect(TEXT, POLICY)
    assert [(e.type, e.text) for e in found] == [("HO_TEN", "Trần Minh Khoa"), ("HO_TEN", "Khoa")]
    assert all(TEXT[e.start:e.end] == e.text for e in found)


def test_detect_can_switch_linking_off_for_ablation():
    found = detect(TEXT, {**POLICY, "link_names": False})
    assert [e.text for e in found] == ["Trần Minh Khoa"]


def test_detect_respects_the_exclude_list():
    found = detect(TEXT, {**POLICY, "exclude": ["Khoa"]})
    assert [e.text for e in found] == ["Trần Minh Khoa"]


def test_detect_normalizes_decomposed_unicode_first():
    import unicodedata

    found = detect(unicodedata.normalize("NFD", TEXT), POLICY)
    assert [e.text for e in found] == ["Trần Minh Khoa", "Khoa"]
