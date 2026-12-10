"""W3: xếp hạng cách đặt tên nhãn GLiNER bằng mô hình giả. Dữ liệu là giả."""

import re

import pytest

from viguard_engine.label_tuning import candidate_prompts, rank_label_prompts


class FakeModel:
    """Mỗi tên nhãn "nhận" một tập cụm nhất định, như một mô hình đọc tên nhãn theo cách riêng."""

    name = "fake"

    def __init__(self, knows: dict[str, dict[str, float]]):
        self.knows = knows
        self.calls = 0

    def predict(self, texts, prompts, threshold):
        self.calls += 1
        table = self.knows.get(prompts[0], {})
        out = []
        for t in texts:
            preds = []
            for phrase, score in table.items():
                for m in re.finditer(re.escape(phrase), t):
                    preds.append({"start": m.start(), "end": m.end(), "label": prompts[0], "score": score})
            out.append(preds)
        return out


DOC = ("Báo cáo tuần. Dự án PRJ-ALPHA-26 đã bàn giao. " + "Nội dung bình thường. " * 30
       + "Dự án PRJ-BETA-26 chậm tiến độ. " + "Hết. " * 10 + "Dự án PRJ-GAMMA-27 bắt đầu.")
EXAMPLES = ["PRJ-ALPHA-26", "PRJ-BETA-26", "PRJ-GAMMA-27"]
NEGATIVE = "Thông báo nghỉ lễ. Mã đơn hàng DH-2026-001 và hóa đơn HD-7 đã gửi. " * 3


def test_candidates_include_raw_name_and_english_variants():
    got = candidate_prompts("Mã dự án")
    assert got[0] == "Mã dự án"
    assert "project code" in got and "confidential project code" in got
    assert len(got) <= 6 and len({g.casefold() for g in got}) == len(got)


def test_vocabulary_phrase_inside_a_longer_label_name_is_recognized():
    got = candidate_prompts("Mã dự án mật")
    assert got[0] == "Mã dự án mật" and "project code" in got
    assert "project code" not in candidate_prompts("Mã dự án")[:0]            # không lỗi với tên ngắn
    assert "contract" not in " ".join(candidate_prompts("Hồ sơ đặc biệt"))   # không khớp từ nằm giữa chữ khác


def test_candidates_for_unknown_term_fall_back_to_folded_forms():
    got = candidate_prompts("Hồ sơ đặc biệt", description="special file")
    assert got[:2] == ["Hồ sơ đặc biệt", "special file"]
    assert "ho so dac biet" in got


def test_best_prompt_is_the_one_that_finds_the_examples():
    model = FakeModel({"project code": {e: 0.9 for e in EXAMPLES}, "Mã dự án": {"PRJ-ALPHA-26": 0.7}})
    result = rank_label_prompts(model, EXAMPLES, [DOC], [NEGATIVE], name="Mã dự án")
    assert result["best"] == "project code"
    top, raw = result["ranking"][0], next(r for r in result["ranking"] if r["prompt"] == "Mã dự án")
    assert (top["found"], top["total"], top["recall"]) == (3, 3, 1.0)
    assert raw["found"] == 1 and raw["f2"] < top["f2"]
    assert not result["warnings"]


def test_false_positives_on_negative_documents_push_a_prompt_down():
    noisy = {**{e: 0.9 for e in EXAMPLES}, "DH-2026-001": 0.9, "HD-7": 0.9}
    model = FakeModel({"project code": {e: 0.9 for e in EXAMPLES}, "Mã dự án": noisy})
    result = rank_label_prompts(model, EXAMPLES, [DOC], [NEGATIVE], name="Mã dự án")
    by = {r["prompt"]: r for r in result["ranking"]}
    assert by["Mã dự án"]["recall"] == by["project code"]["recall"] == 1.0
    assert by["Mã dự án"]["false_positives_on_negatives"] > 0 == by["project code"]["false_positives_on_negatives"]
    assert result["best"] == "project code"


def test_extra_hits_in_positive_text_are_penalized_lightly_not_like_negatives():
    model = FakeModel({"project code": {**{e: 0.9 for e in EXAMPLES}, "Báo cáo tuần": 0.9}})
    result = rank_label_prompts(model, EXAMPLES, [DOC], [NEGATIVE], candidates=["project code"])
    row = result["ranking"][0]
    assert row["extra_in_positive"] == 1 and row["false_positives_on_negatives"] == 0
    assert 0.8 < row["precision_estimate"] < 1.0


def test_threshold_is_respected():
    model = FakeModel({"project code": {e: 0.4 for e in EXAMPLES}})
    low = rank_label_prompts(model, EXAMPLES, [DOC], [], candidates=["project code"], threshold=0.3)
    high = rank_label_prompts(model, EXAMPLES, [DOC], [], candidates=["project code"], threshold=0.5)
    assert low["ranking"][0]["found"] == 3 and high["ranking"][0]["found"] == 0


def test_warnings_for_few_examples_and_missing_negatives():
    model = FakeModel({"project code": {"PRJ-ALPHA-26": 0.9}})
    result = rank_label_prompts(model, ["PRJ-ALPHA-26"], [DOC], None, candidates=["project code"])
    assert any("ngẫu nhiên" in w for w in result["warnings"])
    assert any("tài liệu âm" in w for w in result["warnings"])


def test_runs_the_model_on_snippets_around_examples_not_the_whole_document():
    seen = []

    class Spy(FakeModel):
        def predict(self, texts, prompts, threshold):
            seen.extend(texts)
            return super().predict(texts, prompts, threshold)

    big = ("Câu bình thường. " * 4000) + " PRJ-ALPHA-26 " + ("Câu khác. " * 4000)
    rank_label_prompts(Spy({}), ["PRJ-ALPHA-26"], [big], None, candidates=["x1"])
    assert seen and max(len(t) for t in seen) < 700 and sum(len(t) for t in seen) < 700


def test_examples_are_matched_case_insensitively_on_whole_words_only():
    model = FakeModel({"project code": {"prj-alpha-26": 0.9}})
    text = "Dự án prj-alpha-26 xong. Mã prj-alpha-260 khác."
    result = rank_label_prompts(model, ["PRJ-ALPHA-26"], [text], None, candidates=["project code"])
    assert result["ranking"][0]["total"] == 1                   # "prj-alpha-260" không phải ví dụ


def test_time_budget_stops_with_a_warning():
    model = FakeModel({})
    result = rank_label_prompts(model, EXAMPLES, [DOC], None, candidates=["a1", "b2", "c3"], time_budget=-1)
    assert result["ranking"] == [] and result["best"] is None
    assert any("Hết thời gian" in w for w in result["warnings"])
    assert model.calls == 0


def test_limits_candidates_and_requires_examples_in_the_documents():
    model = FakeModel({})
    result = rank_label_prompts(model, EXAMPLES, [DOC], None, candidates=[f"p{i}" for i in range(20)])
    assert len(result["ranking"]) == 6
    with pytest.raises(ValueError, match="Không thấy ví dụ"):
        rank_label_prompts(model, ["KHONG-CO"], [DOC], None, candidates=["x1"])
    with pytest.raises(ValueError, match="ít nhất một ví dụ"):
        rank_label_prompts(model, [" "], [DOC], None, candidates=["x1"])
