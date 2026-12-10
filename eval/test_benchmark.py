import ast
import json
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import pytest

from _repo import is_tracked
from benchmark_session import collect, configuration_functions, create_session, load_predictions
from benchmark_stats import (align_records, by_type, compare_family, counts, diagnostics, holm,
                             paired_comparison, scores, summarize)


def record(name, predicted=True, text="An ở Q1"):
    gold = [{"start": 0, "end": 2, "type": "HO_TEN"}]
    return {"id": name, "text": text, "gold": gold, "pred": deepcopy(gold) if predicted else [],
            "n_words": len(text.split()), "elapsed_s": .01}


def test_exact_permutation_swaps_documents_not_entities():
    a = [record(str(i)) for i in range(3)]
    b = [record(str(i), False) for i in range(3)]
    result = paired_comparison(a, b, repetitions=100)
    assert result["delta_f2"] == 1
    assert result["n_permutations"] == 8  # 2**3 tài liệu, không phải số thực thể
    assert result["p_two_sided"] == pytest.approx(2 / 8)
    assert (result["ci_low"], result["ci_high"]) == (1, 1)
    reversed_result = paired_comparison(b, a, repetitions=100)
    assert reversed_result["delta_f2"] == -1
    assert reversed_result["p_two_sided"] == result["p_two_sided"]


def test_identical_predictions_have_zero_difference_and_p_one():
    a = [record("a"), record("b", False)]
    result = paired_comparison(a, list(reversed(a)), repetitions=100)
    assert (result["delta_f2"], result["ci_low"], result["ci_high"], result["p_two_sided"]) == (0, 0, 0, 1)


def test_micro_f2_uses_pooled_counts():
    a, b = record("a"), record("b", False)
    # Một tài liệu có 3 đáp án nhưng không dự đoán; tài liệu kia đúng 1.
    b["gold"] = [{"start": i, "end": i + 1, "type": "HO_TEN"} for i in (0, 3, 6)]
    s = summarize([a, b], repetitions=100)
    assert s["tp"] == 1 and s["dap_an"] == 4 and s["du_doan"] == 1
    assert s["f2"] == pytest.approx(5 / 17)  # không phải (1 + 0)/2


def test_macro_gives_rare_gold_type_equal_weight():
    r = {"id": "a", "text": "A B C", "gold": [
        {"start": 0, "end": 1, "type": "A"}, {"start": 2, "end": 3, "type": "A"},
        {"start": 4, "end": 5, "type": "B"}], "pred": []}
    r["pred"] = deepcopy(r["gold"][:2])
    s = summarize([r])
    assert s["macro_f2"] == .5 and s["macro_n_types"] == 2
    assert s["f2"] == pytest.approx(10 / 14)


def test_pairing_rejects_different_gold_and_duplicate_ids():
    a = [record("a"), record("b")]
    b = deepcopy(a)
    b[0]["gold"][0]["type"] = "TO_CHUC"
    with pytest.raises(ValueError, match="không đồng nhất"):
        align_records(a, b)
    with pytest.raises(ValueError, match="ID"):
        align_records(a, [a[0], a[0]])


def test_holm_is_monotone_and_in_original_order():
    assert holm([.01, .04, .03]) == pytest.approx([.03, .06, .06])
    assert holm([]) == []
    with pytest.raises(ValueError):
        holm([1.1])


def test_wrong_type_is_protected_but_not_strict_correct():
    r = record("a")
    r["pred"][0]["type"] = "TO_CHUC"
    s = scores(counts(r))
    assert s["f2"] == 0 and s["che_kin"] == 1
    matrix, errors = diagnostics([r])
    assert matrix == [{"gold": "HO_TEN", "pred": "TO_CHUC", "count": 1}]
    assert errors[0]["error"] == "sai_loai"


def test_boundary_error_kept_separate_from_type_confusion():
    r = record("a")
    r["pred"][0]["end"] = 1
    matrix, errors = diagnostics([r])
    assert matrix[0]["gold"] == matrix[0]["pred"] == "HO_TEN"
    assert errors[0]["error"] == "sai_ranh_gioi"
    assert scores(counts(r))["lo_mot_phan"] == 1


def test_rare_type_does_not_get_misleading_cluster_interval():
    rows = by_type([record("a"), {**record("b"), "gold": [], "pred": []}], repetitions=100)
    assert rows[0]["n_docs_support"] == 1 and rows[0]["ci95"] == {}


def dataset(tmp_path):
    data = tmp_path / "data"
    data.mkdir()
    for name in ("a", "b"):
        (data / f"{name}.txt").write_text("An ở Q1", encoding="utf-8")
        (data / f"{name}.labels.json").write_text(json.dumps({"document": f"{name}.txt", "entities": [
            {"start": 0, "end": 2, "type": "HO_TEN", "text": "An"}]}), encoding="utf-8")
    policy = tmp_path / "policy.json"
    policy.write_text("{}", encoding="utf-8")
    return data, policy


def test_holdout_cannot_run_before_label_review(tmp_path):
    data, policy = dataset(tmp_path)
    with pytest.raises(ValueError, match="duyệt"):
        create_session(tmp_path, tmp_path / "out", data, policy, ["viguard"], dataset_kind="holdout")
    assert not (tmp_path / "out").exists()


def test_collect_checkpoints_survive_and_cannot_overwrite(tmp_path):
    data, policy = dataset(tmp_path)
    session = create_session(tmp_path, tmp_path / "out", data, policy, ["viguard"], bootstrap=100, permutations=100)
    visited = []

    def runner(text, model):
        checkpoint = json.loads((session["out"] / "predictions_viguard.json").read_text(encoding="utf-8"))
        assert len(checkpoint["records"]) == len(visited)
        visited.append(text)
        return [SimpleNamespace(start=0, end=2, type="HO_TEN", score=1.)]

    collect(session, "viguard", None, runner=runner)
    protocol, predictions = load_predictions(session["out"])
    assert len(predictions["viguard"]) == protocol["n_documents"] == 2
    with pytest.raises(FileExistsError):
        collect(session, "viguard", None, runner=runner)
    # Không ghép kết quả của một protocol khác vào cùng lần đo.
    path = session["out"] / "protocol.json"
    saved = json.loads(path.read_text(encoding="utf-8"))
    saved["seed"] += 1
    path.write_text(json.dumps(saved), encoding="utf-8")
    with pytest.raises(ValueError):
        load_predictions(session["out"])


def test_notebook_cells_are_valid_python():
    path = Path(__file__).parent / "notebooks" / "ViGuard_Benchmark_Colab.ipynb"
    if not is_tracked(path):
        pytest.skip("notebook không nằm trong Git (chạy tại máy trưởng nhóm)")
    nb = json.loads(path.read_text(encoding="utf-8"))
    assert nb["nbformat"] == 4
    for cell in nb["cells"]:
        if cell["cell_type"] == "code":
            # Người dùng chạy notebook tại máy; giữ output của họ nguyên vẹn.
            # Bản đưa lên Git được loại output và kiểm tra riêng trước commit.
            ast.parse("".join(cell["source"]))


def test_colab_bundle_contains_only_allowed_source_and_fake_data(tmp_path):
    import importlib.util
    import zipfile

    repo = Path(__file__).resolve().parent.parent
    spec = importlib.util.spec_from_file_location("bundle_builder", repo / "scripts/dong_goi_colab.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    target = tmp_path / "bundle.zip"
    manifest = module.build_bundle(repo, target)
    with zipfile.ZipFile(target) as archive:
        names = archive.namelist()
        assert any("/eval/data/" in n for n in names)
        assert "SSIIC-ViGuard-KL/eval/benchmark_stats.py" in names
        assert not any("giu_rieng/" in n or "/docs/" in n or "/.git/" in n or n.endswith(".env") for n in names)
        assert len(names) == len(manifest["files_sha256"]) + 1


def test_model_configurations_connect_to_engine_without_loading_weights():
    class EmptyModel:
        name = "test-empty-model"

        def predict(self, texts, prompts, threshold):
            return [[] for _ in texts]

    functions = configuration_functions({})
    text = "Email: lienhe@example.com"
    model = EmptyModel()
    assert functions["gliner_tho"](text, model) == []
    assert functions["gliner_hau_xu_ly"](text, model) == []
    for key in ("regex", "regex_gliner", "viguard"):
        assert [(e.type, e.text) for e in functions[key](text, model)] == [("EMAIL", "lienhe@example.com")]
