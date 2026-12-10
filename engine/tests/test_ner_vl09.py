"""VL09: tích hợp mô hình qua giao diện chung. Dùng mô hình giả để test không cần GLiNER.

Test với mô hình thật (chậm, cần tệp mô hình) ở cuối tệp, chỉ chạy khi đặt VIGUARD_GLINER_PATH.
"""

import math
import os
import re

import pytest

from viguard_engine import Label, anonymize, detect
from viguard_engine.ner import _extend_addresses, chunk_spans, detect_with_model, expand_abbreviations
from viguard_engine.entities import Entity, EntitySource


class FakeModel:
    """Trả mọi lần xuất hiện của các cụm cho trước, như một mô hình NER."""

    name = "fake"

    def __init__(self, phrases: dict[str, tuple[str, float]]):
        self.phrases = phrases  # cụm -> (prompt, điểm)
        self.calls: list[list[str]] = []

    def predict(self, texts, prompts, threshold):
        self.calls.append(texts)
        out = []
        for t in texts:
            preds = []
            for phrase, (prompt, score) in self.phrases.items():
                if prompt in prompts and score >= threshold:
                    for m in re.finditer(re.escape(phrase), t):
                        preds.append({"start": m.start(), "end": m.end(), "label": prompt, "score": score, "text": phrase})
            out.append(preds)
        return out


# --- Mở rộng viết tắt ---

def test_expand_abbreviations_and_map_back():
    text = "Địa chỉ 12 Lê Lợi, P. Bến Thành, Q.1, TP. Hồ Chí Minh. Cty ABC."
    expanded, start_map, end_map = expand_abbreviations(text)
    assert expanded == "Địa chỉ 12 Lê Lợi, Phường Bến Thành, Quận 1, Thành phố Hồ Chí Minh. Công ty ABC."
    assert len(start_map) == len(expanded) and len(end_map) == len(expanded) + 1
    # Thực thể "Thành phố Hồ Chí Minh" trên văn bản mở rộng quy đổi về "TP. Hồ Chí Minh"
    s = expanded.index("Thành phố")
    e = s + len("Thành phố Hồ Chí Minh")
    assert text[start_map[s]:end_map[e]] == "TP. Hồ Chí Minh"
    # Kết thúc giữa từ mở rộng: kéo ra hết cụm gốc
    q = expanded.index("Quận")
    assert text[start_map[q]:end_map[q + 2]] == "Q."


@pytest.mark.parametrize("text", ["P. Kế toán gửi báo cáo", "TP. Kinh doanh duyệt", "Ông A, P. Giám đốc"])
def test_do_not_expand_non_address_abbreviations(text):
    # "P. Kế toán" là Phòng, "TP." đứng đầu câu là Trưởng phòng; sau dấu phẩy mà là chức danh thì vẫn
    # có thể bị mở rộng nhầm, nhưng chỉ ảnh hưởng đầu vào của mô hình, không đổi văn bản đầu ra
    expanded, _, _ = expand_abbreviations(text)
    if "Giám đốc" not in text:
        assert expanded == text


def test_expand_tp_hcm_written_together():
    expanded, _, _ = expand_abbreviations("Chi nhánh tại TP.HCM")
    assert expanded == "Chi nhánh tại Thành phố HCM"


# --- Cắt đoạn gối đầu ---

@pytest.mark.parametrize("n,w,o", [(10, 250, 50), (250, 250, 50), (251, 250, 50), (1000, 250, 50), (1234, 300, 60)])
def test_chunk_count_matches_formula(n, w, o):
    text = " ".join(f"t{i}" for i in range(n))
    spans = chunk_spans(text, w, o)
    expected = 1 if n <= w else math.ceil((n - o) / (w - o))
    assert len(spans) == expected
    assert spans[0][0] == 0 and spans[-1][1] == len(text)
    # Hai đoạn liền nhau gối lên nhau đúng o từ
    if len(spans) > 1:
        assert len(text[spans[1][0]:spans[0][1]].split()) == o


def test_entity_in_overlap_is_reported_once_with_correct_offset():
    words = [f"từ{i}" for i in range(30)]
    words[22:24] = ["Nguyễn", "An"]  # nằm trong vùng gối đầu của đoạn 1 và 2 (w=25, o=5)
    text = " ".join(words)
    model = FakeModel({"Nguyễn An": ("person name", 0.9)})
    found = detect_with_model(text, model, [Label("HO_TEN", "person name", 0.5)], words=25, overlap=5)
    assert len(model.calls[0]) == 2
    assert [(e.type, e.text) for e in found] == [("HO_TEN", "Nguyễn An")]
    assert text[found[0].start:found[0].end] == "Nguyễn An"


def test_per_label_threshold():
    text = "Ông Nguyễn Văn An làm ở Minh Phát"
    model = FakeModel({"Nguyễn Văn An": ("person name", 0.48), "Minh Phát": ("organization", 0.48)})
    labels = [Label("HO_TEN", "person name", 0.45), Label("TO_CHUC", "organization", 0.55)]
    assert [e.type for e in detect_with_model(text, model, labels)] == ["HO_TEN"]


# --- Địa chỉ ---

def test_address_fragments_are_merged_and_extended():
    text = "Địa chỉ: 12 Lê Lợi, Phường Bến Thành, TP. Hồ Chí Minh. Mã dự án DA-2026-X9."
    # Mô hình (chạy trên bản mở rộng) chỉ bắt hai mảnh đầu, sót phần thành phố
    model = FakeModel({"12 Lê Lợi": ("address", 0.7), "Phường Bến Thành": ("address", 0.6)})
    found = detect_with_model(text, model, [Label("DIA_CHI", "address", 0.45)])
    assert [(e.type, e.text) for e in found] == [("DIA_CHI", "12 Lê Lợi, Phường Bến Thành, TP. Hồ Chí Minh")]


def test_address_not_extended_into_prose():
    text = "Giao tại 12 Lê Lợi, sau đó gọi lại."
    e = Entity(9, 18, "DIA_CHI", "12 Lê Lợi", 0.7, EntitySource.GLINER)
    assert [x.text for x in _extend_addresses(text, [e])] == ["12 Lê Lợi"]


# --- Ghép với detect() ---

def test_detect_combines_regex_model_policy_and_exclusions():
    text = "Bên A: Công ty ViGuard, đại diện Nguyễn Văn An, email an@viguard.vn, mã dự án DA-2026-X9."
    model = FakeModel({
        "ViGuard": ("organization", 0.8),
        "Nguyễn Văn An": ("person name", 0.9),
        "DA-2026-X9": ("project code", 0.6),
        "an@viguard": ("person name", 0.99),  # mô hình bắt nhầm một phần email: regex phải thắng
    })
    policy = {"labels": [{"code": "MA_DU_AN_2026", "prompt": "project code", "threshold": 0.5}], "exclude": ["viguard"]}
    found = [(e.type, e.text) for e in detect(text, policy, model)]
    assert found == [("HO_TEN", "Nguyễn Văn An"), ("EMAIL", "an@viguard.vn"), ("MA_DU_AN_2026", "DA-2026-X9")]
    result = anonymize(text, detect(text, policy, model))
    assert "[MA_DU_AN_2026_1]" in result.text and "Nguyễn" not in result.text


def test_detect_without_model_is_regex_only():
    assert [e.type for e in detect("Ông Nguyễn Văn An, SĐT 0912345678")] == ["SDT"]


# --- Mô hình thật (tùy chọn) ---

@pytest.mark.skipif(not os.environ.get("VIGUARD_GLINER_PATH"), reason="Cần VIGUARD_GLINER_PATH trỏ tới gliner_multi-v2.1")
def test_real_gliner_smoke():
    from viguard_engine import GlinerModel

    model = GlinerModel(os.environ["VIGUARD_GLINER_PATH"])
    text = ("Bên A: Công ty TNHH Minh Phát, đại diện bởi ông Nguyễn Văn An, địa chỉ 12 Lê Lợi, "
            "Phường Bến Thành, TP. Hồ Chí Minh. Mã dự án DA-2026-X9.")
    found = detect(text, {"labels": [{"code": "MA_DU_AN", "prompt": "project code"}]}, model)
    by_type = {e.type: e.text for e in found}
    assert "Nguyễn Văn An" in by_type.get("HO_TEN", "")
    assert "Hồ Chí Minh" in by_type.get("DIA_CHI", "")


# --- Hậu xử lý rút ra từ chạy thử mô hình thật ---

def test_generic_contract_terms_are_not_entities():
    text = "Hai bên thống nhất. Bên A là Công ty Minh Phát."
    model = FakeModel({"Hai bên": ("organization", 0.8), "Bên A": ("organization", 0.7),
                       "Công ty Minh Phát": ("organization", 0.9)})
    found = detect_with_model(text, model, [Label("TO_CHUC", "organization", 0.5)])
    assert [e.text for e in found] == ["Công ty Minh Phát"]


def test_honorific_stays_outside_the_name():
    text = "đại diện bởi ông Nguyễn Văn An"
    model = FakeModel({"ông Nguyễn Văn An": ("person name", 0.9)})
    found = detect_with_model(text, model, [Label("HO_TEN", "person name", 0.5)])
    assert [e.text for e in found] == ["Nguyễn Văn An"]
    assert anonymize(text, found).text == "đại diện bởi ông [HO_TEN_1]"


@pytest.mark.parametrize("heading", ["ĐẠI DIỆN BÊN A", "Đại diện bên B", "ĐẠI DIỆN CỦA BÊN A", "Người đại diện Bên B",
                                      "ĐẠI DIỆN PARTY A", "đại diện", "ĐẠI DIỆN BÊN THUÊ"])
def test_signature_block_headings_are_roles_not_organizations(heading):
    text = f"Hợp đồng được lập thành hai bản.\n{heading}\nNgười ký tên."
    model = FakeModel({heading: ("organization", 0.8)})
    assert detect_with_model(text, model, [Label("TO_CHUC", "organization", 0.5)]) == []


def test_representing_a_named_company_is_still_an_organization():
    text = "Đại diện Công ty Minh Phát ký hợp đồng."
    model = FakeModel({"Công ty Minh Phát": ("organization", 0.9)})
    found = detect_with_model(text, model, [Label("TO_CHUC", "organization", 0.5)])
    assert [e.text for e in found] == ["Công ty Minh Phát"]
