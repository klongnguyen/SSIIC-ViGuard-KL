"""CK07b: nguồn và ứng viên của kiến trúc lai (Q17). Mô hình giả, câu giả, không cần torch hay tệp mô hình.

Phạm vi: EntitySource.OPENMED, Entity.flags, ner.gliner_candidates, second_detector.openmed_candidates.
Hồi quy: detect_with_model, find_suspects, filter_suspects, accept_suspects giữ hành vi cũ.
"""

import re

from viguard_engine import Entity, EntitySource, find_suspects
from viguard_engine.ner import (
    BELOW_THRESHOLD_FLAG,
    DEFAULT_LABELS,
    Label,
    detect_with_model,
    gliner_candidates,
)
from viguard_engine.second_detector import WordPred, openmed_candidates


class FakeNer:
    """Giống mô hình GLiNER: chỉ trả dự đoán có điểm >= ngưỡng gọi vào. Ghi lại ngưỡng đã được gọi."""

    name = "fake"

    def __init__(self, phrases: dict[str, tuple[str, float]]):
        self.phrases = phrases   # cụm -> (prompt, điểm)
        self.thresholds: list[float] = []

    def predict(self, texts, prompts, threshold):
        self.thresholds.append(threshold)
        out = []
        for t in texts:
            preds = []
            for phrase, (prompt, score) in self.phrases.items():
                if prompt in prompts and score >= threshold:
                    for m in re.finditer(re.escape(phrase), t):
                        preds.append({"start": m.start(), "end": m.end(), "label": prompt, "score": score})
            out.append(preds)
        return out


class FakeWords:
    name = "fake"

    def __init__(self, table: dict[str, dict[str, float]], inside=frozenset({"PHONE"})):
        self.table = table
        self.inside_types = frozenset(inside)

    def predict_words(self, text):
        return [WordPred(m.start(), m.end(), self.table.get(m.group(), {"O": 1.0})) for m in re.finditer(r"\S+", text)]


TEXT = "Hợp đồng ký giữa Trần Thị Mai và Lê Văn Bình, đại diện Công ty Sao Mai."
PHRASES = {
    "Trần Thị Mai": ("person name", 0.80),     # đạt ngưỡng 0,50
    "Lê Văn Bình": ("person name", 0.35),      # dưới ngưỡng, trên sàn 0,30
    "Sao Mai": ("organization", 0.20),         # dưới sàn
}


def test_openmed_source_and_default_flags():
    assert EntitySource.OPENMED.value == "openmed"
    assert EntitySource("openmed") is EntitySource.OPENMED
    e = Entity(0, 3, "HO_TEN", "Mai")
    assert e.flags == () and e.source is EntitySource.REGEX
    assert Entity(0, 3, "HO_TEN", "Mai", 0.5, EntitySource.OPENMED, ("x",)).flags == ("x",)


def test_gliner_candidates_flags_below_threshold_only():
    out = gliner_candidates(TEXT, FakeNer(PHRASES))
    by_text = {e.text: e for e in out}
    assert set(by_text) == {"Trần Thị Mai", "Lê Văn Bình"}      # "Sao Mai" 0,20 dưới sàn nên không có
    assert by_text["Trần Thị Mai"].flags == ()
    assert by_text["Lê Văn Bình"].flags == (BELOW_THRESHOLD_FLAG,)
    assert all(e.source is EntitySource.GLINER for e in out)
    assert by_text["Lê Văn Bình"].score == 0.35


def test_gliner_candidates_floor_controls_what_is_kept_and_the_model_call():
    model = FakeNer(PHRASES)
    assert {e.text for e in gliner_candidates(TEXT, model, floor=0.10)} == {"Trần Thị Mai", "Lê Văn Bình", "Sao Mai"}
    assert model.thresholds == [0.10]
    model = FakeNer(PHRASES)
    assert {e.text for e in gliner_candidates(TEXT, model, floor=0.50)} == {"Trần Thị Mai"}
    assert model.thresholds == [0.45]   # không cao hơn ngưỡng thấp nhất của nhãn: ngưỡng gọi mô hình là min(sàn, nhãn)
    model = FakeNer(PHRASES)
    gliner_candidates(TEXT, model)
    assert model.thresholds == [0.30]


def test_gliner_candidates_respects_custom_labels():
    labels = [Label("HO_TEN", "person name", 0.20), Label("TO_CHUC", "organization", 0.50)]
    out = {e.text: e for e in gliner_candidates(TEXT, FakeNer(PHRASES), labels)}
    assert out["Lê Văn Bình"].flags == ()                      # ngưỡng nhãn 0,20 thấp hơn điểm: đạt ngưỡng
    assert "Sao Mai" not in out                                # 0,20 dưới sàn 0,30 và dưới ngưỡng nhãn 0,50
    out = {e.text: e for e in gliner_candidates(TEXT, FakeNer(PHRASES), labels, floor=0.15)}
    assert out["Sao Mai"].flags == (BELOW_THRESHOLD_FLAG,) and out["Sao Mai"].type == "TO_CHUC"


def test_gliner_candidates_at_threshold_equals_detect_with_model():
    model = FakeNer(PHRASES)
    labels = list(DEFAULT_LABELS)
    passing = [e for e in gliner_candidates(TEXT, model, labels) if not e.flags]
    assert passing == detect_with_model(TEXT, FakeNer(PHRASES), labels)
    assert [e.text for e in passing] == ["Trần Thị Mai"]


def test_detect_with_model_output_unchanged_by_refactor():
    model = FakeNer(PHRASES)
    out = detect_with_model(TEXT, model, list(DEFAULT_LABELS))
    assert out == [Entity(TEXT.index("Trần"), TEXT.index("Trần") + 12, "HO_TEN", "Trần Thị Mai", 0.80, EntitySource.GLINER)]
    assert model.thresholds == [0.45]                      # ngưỡng gọi mô hình vẫn là ngưỡng thấp nhất của nhãn
    assert all(e.flags == () for e in out)


def test_address_pieces_are_joined_only_within_same_group():
    text = "Địa chỉ: 12 Lê Lợi, Quận 1, Hà Nội"
    both_low = FakeNer({"12 Lê Lợi": ("address", 0.35), "Quận 1": ("address", 0.33)})
    out = gliner_candidates(text, both_low)
    assert len(out) == 1 and out[0].flags == (BELOW_THRESHOLD_FLAG,) and out[0].score == 0.33
    # Một mảnh đạt ngưỡng, một mảnh dưới ngưỡng liền kề: nhóm không cờ phải bằng đúng detect_with_model
    mixed = FakeNer({"12 Lê Lợi": ("address", 0.60), "Quận 1": ("address", 0.33)})
    out = gliner_candidates(text, mixed)
    assert [e for e in out if not e.flags] == detect_with_model(text, FakeNer(mixed.phrases), list(DEFAULT_LABELS))
    assert [e.text for e in out if e.flags] == ["Quận 1"]
    # Mảnh đạt ngưỡng đứng sau mảnh dưới ngưỡng
    mixed2 = FakeNer({"12 Lê Lợi": ("address", 0.33), "Quận 1": ("address", 0.60)})
    out = gliner_candidates(text, mixed2)
    assert [e for e in out if not e.flags] == detect_with_model(text, FakeNer(mixed2.phrases), list(DEFAULT_LABELS))
    assert [e.text for e in out if e.flags] == ["12 Lê Lợi, Quận 1"]   # mảnh dưới ngưỡng tự mở rộng như mọi địa chỉ


# --- openmed_candidates ---

NAME_TABLE = {
    "NGUYỄN": {"B-LASTNAME": 0.40, "B-MIDDLENAME": 0.15, "O": 0.35},
    "VĂN": {"B-MIDDLENAME": 0.55, "O": 0.30},
    "AN": {"B-LASTNAME": 0.30, "B-FIRSTNAME": 0.35, "O": 0.30},
}


def test_openmed_candidates_returns_spans_already_covered_by_layer_one():
    text = "Hợp đồng ký với NGUYỄN VĂN AN tại Hà Nội"
    model = FakeWords(NAME_TABLE)
    layer1 = [Entity(text.index("NGUYỄN"), text.index("NGUYỄN") + 13, "HO_TEN", "NGUYỄN VĂN AN", 1.0)]
    assert find_suspects(text, layer1, model) == []          # lớp 2 cũ lọc theo lớp 1
    out = openmed_candidates(text, model)                    # nguồn mới thì không
    assert [(e.type, e.text, e.source) for e in out] == [("HO_TEN", "NGUYỄN VĂN AN", EntitySource.OPENMED)]
    assert out[0].flags == () and 0.5 <= out[0].score <= 1.0


def test_openmed_candidates_maps_types_including_birthdate_and_identity():
    text = "Gọi 0912 345 678 sinh 12/03/1990 số 012345678901 mail an.nguyen@congty.vn"
    table = {
        "0912": {"B-PHONE": 0.95}, "345": {"I-PHONE": 0.95}, "678": {"I-PHONE": 0.95},
        "12/03/1990": {"B-DATEOFBIRTH": 0.9},
        "012345678901": {"B-SSN": 0.9},
        "an.nguyen@congty.vn": {"B-EMAIL": 0.9},
        "sinh": {"O": 1.0},
    }
    out = openmed_candidates(text, FakeWords(table))
    assert [(e.type, e.text) for e in out] == [
        ("SDT", "0912 345 678"), ("NGAY_SINH", "12/03/1990"), ("DINH_DANH", "012345678901"), ("EMAIL", "an.nguyen@congty.vn"),
    ]
    assert all(e.source is EntitySource.OPENMED for e in out)


def test_openmed_candidates_unmapped_label_and_low_score_are_dropped():
    text = "Họp ngày 12/03/2024 với AN"
    table = {"12/03/2024": {"B-DATE": 0.9}, "AN": {"B-FIRSTNAME": 0.40, "O": 0.50}}
    assert openmed_candidates(text, FakeWords(table)) == []
    table["AN"] = {"B-FIRSTNAME": 0.40, "O": 0.30}
    assert [e.text for e in openmed_candidates(text, FakeWords(table), min_score=0.3)] == ["AN"]
    assert openmed_candidates(text, FakeWords(table)) == []   # mặc định 0,5


def test_openmed_candidates_exclude_removes_public_names():
    text = "Ký với NGUYỄN VĂN AN"
    model = FakeWords(NAME_TABLE)
    assert len(openmed_candidates(text, model)) == 1
    assert openmed_candidates(text, model, exclude=["nguyễn văn an"]) == []


def test_openmed_candidates_nonoverlapping_inside_source_and_custom_map():
    text = "ký bởi AN"
    table = {"AN": {"B-FIRSTNAME": 0.9}}
    assert [e.type for e in openmed_candidates(text, FakeWords(table), label_map={"FIRSTNAME": "TO_CHUC"})] == ["TO_CHUC"]
    out = openmed_candidates("A B C", FakeWords({"A": {"B-FIRSTNAME": 0.9}, "B": {"B-FIRSTNAME": 0.9}, "C": {"B-PHONE": 0.9}}))
    assert all(a.end <= b.start for a, b in zip(out, out[1:]))


def test_openmed_candidates_empty_text():
    assert openmed_candidates("   ", FakeWords({})) == []


def test_find_suspects_still_uses_ner_source_after_refactor():
    text = "Hợp đồng ký với NGUYỄN VĂN AN tại Hà Nội"
    out = find_suspects(text, [], FakeWords(NAME_TABLE))
    assert [(s.type, s.text, s.reason) for s in out] == [("HO_TEN", "NGUYỄN VĂN AN", "sot")]
