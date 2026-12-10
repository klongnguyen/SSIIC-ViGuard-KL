"""Kiểm thử bằng TXT/ZIP/nhãn tổng hợp; không tải mô hình hoặc gọi Drive."""
import ast
import hashlib
import importlib.util
import io
import json
import zipfile
from copy import deepcopy
from pathlib import Path

import pytest

import notebook_worker as worker
from _repo import is_tracked


@pytest.fixture
def session(tmp_path, monkeypatch):
    work = tmp_path / "work"
    work.mkdir()
    packet = tmp_path / "synthetic.zip"
    with zipfile.ZipFile(packet, "w") as archive:
        archive.writestr("a.txt", "Email: a@example.com")
        archive.writestr("b.txt", "Email: b@example.org")
    settings = {"work": str(work), "run_dir": str(tmp_path / "results"),
                "model_root": str(tmp_path / "models"), "input_zip": str(packet),
                "device": "cpu", "seed": 2026, "policy": {},
                "configurations": ["regex", "viguard"], "bootstrap": 100, "permutations": 100,
                "include_pdf_variants": False, "allow_legacy_doc": False}
    monkeypatch.setattr(worker, "require_ready", lambda settings: {"environment": "synthetic-test"})
    worker.write_json(work / "preflight_ok.json", {"environment": "synthetic-test"})
    worker.prepare_inputs(settings)
    return settings


def test_preflight_required_before_reading_input(tmp_path, monkeypatch):
    import real_input_loader
    calls = []
    monkeypatch.setattr(real_input_loader, "load_real_input_zip", lambda *a, **k: calls.append(True))
    with pytest.raises(FileNotFoundError):
        worker.prepare_inputs({"work": str(tmp_path)})
    assert calls == []


def test_regex_checkpoints_are_bound_to_protocol_and_cannot_overwrite(session):
    worker.predict(session, "regex")
    run = Path(session["run_dir"])
    saved = worker.read(run / "predictions_regex.json")
    assert saved["complete"] and len(saved["records"]) == 2
    assert all(r["pred"][0]["type"] == "EMAIL" for r in saved["records"])
    assert all("gold" not in r for r in saved["records"])
    with pytest.raises(FileExistsError):
        worker.predict(session, "regex")
    changed = {**session, "seed": 99}
    with pytest.raises(ValueError, match="giữa phiên"):
        worker.session_inputs(changed)
    (run / "selected_inputs.json").write_text("[]")
    with pytest.raises(ValueError, match="Đầu vào"):
        worker.session_inputs(session)


def test_incomplete_and_cross_protocol_predictions_block_analysis(session):
    worker.predict(session, "regex")
    run = Path(session["run_dir"])
    saved = worker.read(run / "predictions_regex.json")
    fake = {**saved, "configuration": "viguard", "complete": False}
    worker.write_json(run / "predictions_viguard.json", fake)
    with pytest.raises(ValueError, match="chưa hoàn tất"):
        worker.complete_predictions(session)
    fake.update(complete=True, protocol_sha256="other-protocol")
    worker.write_json(run / "predictions_viguard.json", fake)
    with pytest.raises(ValueError):
        worker.complete_predictions(session)


def test_empty_gold_templates_cannot_be_scored_as_negatives(session):
    run = Path(session["run_dir"])
    docs = worker.read(run / "selected_inputs.json")
    with pytest.raises(ValueError, match="chưa được duyệt"):
        worker.reviewed_gold(docs, run / "gold_template")
    for d in docs:
        path = run / "gold_template" / (d["id"] + ".labels.json")
        data = worker.read(path)
        data["reviewed"] = True
        worker.write_json(path, data)
    with pytest.raises(ValueError, match="không có thực thể"):
        worker.reviewed_gold(docs, run / "gold_template")


def test_gold_hash_and_duplicate_source_variants_are_enforced(session):
    run = Path(session["run_dir"])
    docs = worker.read(run / "selected_inputs.json")
    duplicate = deepcopy(docs)
    duplicate[1]["group"] = duplicate[0]["group"]
    with pytest.raises(ValueError, match="trùng nhóm"):
        worker.reviewed_gold(duplicate, run / "gold_template")
    path = run / "gold_template" / (docs[0]["id"] + ".labels.json")
    data = worker.read(path)
    data.update(reviewed=True, text_sha256="other-text")
    worker.write_json(path, data)
    with pytest.raises(ValueError, match="không thuộc văn bản"):
        worker.reviewed_gold(docs, run / "gold_template")


def test_score_without_gold_produces_no_metrics(session, capsys):
    worker.score(session)
    assert "BỎ QUA" in capsys.readouterr().out
    assert not (Path(session["run_dir"]) / "labeled_analysis").exists()


def test_synthetic_end_to_end_outputs_real_stats_and_plots(session, monkeypatch):
    class EmptyModel:
        name = "synthetic-test"
        def predict(self, texts, prompts, threshold):
            return [[] for _ in texts]
    monkeypatch.setattr(worker, "open_model", lambda *a: (EmptyModel(), {"test_only": True}))
    for key in session["configurations"]:
        worker.predict(session, key)
    worker.describe(session)
    run = Path(session["run_dir"])
    assert (run / "predictions_descriptive.png").is_file()
    assert not (run / "labeled_analysis").exists()
    docs = worker.read(run / "selected_inputs.json")
    for d in docs:
        path = run / "gold_template" / (d["id"] + ".labels.json")
        data = worker.read(path)
        a = d["text"].index(": ") + 2
        data.update(reviewed=True, entities=[{"start": a, "end": len(d["text"]),
                                             "type": "EMAIL", "text": d["text"][a:]}])
        worker.write_json(path, data)
    session.update(gold_dir=str(run / "gold_template"), gold_reviewed=True,
                   gold_reviewer="synthetic-test", gold_exposure="before_predictions")
    worker.score(session)
    analysis = run / "labeled_analysis"
    import pandas as pd
    summary = pd.read_csv(analysis / "summary.csv")
    assert list(summary["f2"]) == [1.0, 1.0]
    comparisons = pd.read_csv(analysis / "comparisons.csv")
    assert comparisons.iloc[0]["p_two_sided"] == 1.0
    assert (analysis / "bao_cao.md").is_file()
    assert len(list(analysis.glob("*.png"))) >= 5
    with pytest.raises(FileExistsError):
        worker.score(session)


def test_source_payload_is_identical_for_lf_and_crlf(tmp_path):
    repo = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location("notebook_builder", repo / "scripts/tao_notebook_thuc_te.py")
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    payload = builder.source_payload()
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        for name in archive.namelist():
            if name == "embedded_manifest.json":
                continue
            target = tmp_path / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(name).replace(b"\n", b"\r\n"))
    assert builder.source_payload(tmp_path) == payload


def test_embedded_notebook_contains_current_source_without_data(tmp_path):
    repo = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location("notebook_builder", repo / "scripts/tao_notebook_thuc_te.py")
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    if not is_tracked(builder.TARGET):
        pytest.skip("notebook không nằm trong Git (chạy tại máy trưởng nhóm)")
    notebook = json.loads(builder.TARGET.read_text(encoding="utf-8"))
    source_cell = next(c for c in notebook["cells"] if c["id"] == "v2-source")
    source_tree = ast.parse("".join(source_cell["source"]))
    imports = {t.id: n.value.value for n in source_tree.body if isinstance(n, ast.Assign)
               for t in n.targets if isinstance(t, ast.Name) and t.id in {"PAYLOAD_SHA256", "PAYLOAD_B64"}}
    import base64
    payload = base64.b64decode(imports["PAYLOAD_B64"], validate=True)
    assert hashlib.sha256(payload).hexdigest() == imports["PAYLOAD_SHA256"]
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        names = archive.namelist()
        assert "eval/chinh_sach.json" in names  # legacy module reads this at import
        assert not any("data/" in n or "giu_rieng/" in n or n.endswith(".ipynb") for n in names)
        manifest = json.loads(archive.read("embedded_manifest.json"))
        for rel, digest in manifest["files_sha256"].items():
            assert hashlib.sha256(archive.read(rel)).hexdigest() == digest
            assert hashlib.sha256((repo / rel).read_bytes().replace(b"\r\n", b"\n")).hexdigest() == digest
    for cell in notebook["cells"]:
        if cell["cell_type"] == "code":
            ast.parse("".join(cell["source"]))
            # Notebook is user-operated; preserve their existing cell outputs.
    ids = [c["id"] for c in notebook["cells"]]
    assert ids.index("v2-model") < ids.index("v2-drive") < ids.index("v2-inputs")
    env_source = "".join(next(c for c in notebook["cells"] if c["id"] == "v2-env")["source"])
    assert "with_pip=False" in env_source and "bootstrap_pip.log" in env_source
    assert "with_pip=True" not in env_source
