"""Kiểm tra trình dựng notebook kiểm định phương án B (không chạy mô hình, không dữ liệu thật)."""
import ast
import base64
import hashlib
import importlib.util
import io
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _builder():
    spec = importlib.util.spec_from_file_location("tao_nb_kd_b", ROOT / "scripts/tao_notebook_kiem_dinh_b.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_notebook_is_valid_and_embeds_worker_modules():
    nb = _builder().build_notebook()
    ids = [c["id"] for c in nb["cells"]]
    assert len(ids) == len(set(ids))
    code = [c for c in nb["cells"] if c["cell_type"] == "code"]
    for cell in code:
        ast.parse("".join(cell["source"]))
        assert cell["outputs"] == []
    text = "\n".join("".join(c["source"]) for c in code)
    source = next("".join(c["source"]) for c in code if c["id"] == "kd-source")
    sha = source.split('PAYLOAD_SHA256 = "')[1].split('"')[0]
    blob = source.split('PAYLOAD_B64 = "')[1].split('"')[0]
    raw = base64.b64decode(blob)
    assert hashlib.sha256(raw).hexdigest() == sha
    names = zipfile.ZipFile(io.BytesIO(raw)).namelist()
    for needed in ("eval/kiem_dinh_b.py", "eval/comment_sang_nhan.py", "eval/notebook_worker.py", "eval/benchmark_drive.py"):
        assert needed in names
    # Tiêu chí nhúng đủ khóa và đúng với giá trị mặc định của bộ kiểm định.
    from kiem_dinh_b import DEFAULT_CRITERIA  # noqa: E402  (eval nằm trên sys.path nhờ trình dựng)
    assert json.dumps(DEFAULT_CRITERIA["C2_f2_min"]) in text
    assert 'PLAN = "A"' in text and 'DEV_SOURCES = []' in text and 'OTHER_COMMENTS = "ignore"' in text
    assert not any(i.startswith("kd-dev-") for i in ids)  # phương án A không có tập phát triển
    plan_b = [c["id"] for c in _builder().build_notebook("B")["cells"]]
    assert "kd-dev-analyze" in plan_b


def test_test_set_cells_are_one_per_configuration_and_after_lock():
    nb = _builder().build_notebook()
    ids = [c["id"] for c in nb["cells"]]
    test_cells = [i for i in ids if i.startswith("kd-test-") and i != "kd-test-note"]
    assert len(test_cells) == 11  # 8 cấu hình trên văn bản gốc + 3 trên văn bản không dấu
    assert ids.index("kd-lock") < ids.index(test_cells[0])
    assert ids.index("kd-corpus") < ids.index("kd-gold") < ids.index("kd-lock")
    assert ids.index("kd-test-note") < ids.index("kd-test-regex") < ids.index("kd-analyze")
