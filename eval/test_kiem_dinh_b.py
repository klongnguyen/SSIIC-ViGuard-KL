"""Test kiểm định phương án B trên dữ liệu hoàn toàn giả (tệp .docx dựng trong test, bộ dò giả thay mô hình)."""
from __future__ import annotations

import json
import re
from collections import Counter
from copy import deepcopy
from types import SimpleNamespace

import pytest

pytest.importorskip("lxml")

import kiem_dinh_b as kd
from test_comment_sang_nhan import docx, mark, para, run_
from viguard_engine import read_docx

NAMES = ["Nguyễn Văn An", "Trần Thị Bình", "Lê Hoàng Cường", "Phạm Minh Đức", "Võ Thanh Hà", "Đặng Quốc Khánh"]
SOURCES = {"hop-dong-hien-phat": 3, "hop-dong-sfsv": 6, "hop-dong-tay-a": 6, "thong-tin-hoa-don": 5}


def fields(i):
    name = NAMES[i % len(NAMES)] + f" {i}"
    return name, f"09{12345000 + i}", NAMES[i % len(NAMES)].split()[-1]


def person_clean(i):
    name, phone, short = fields(i)
    return docx(para(run_(f"Ông {name}, SĐT {phone}. Số {i}")) + para(run_(f"Anh {short} ký tên, ngày {i}.")))


def person_labeled(i):
    """Cùng chữ với person_clean nhưng có comment nhãn: mã thường, mã viết thường và một nhãn dư (NGAY_KY)."""
    name, phone, short = fields(i)
    body = (para(run_("Ông "), mark(0, run_(name)), run_(", SĐT "), mark(1, run_(phone)), run_(f". Số {i}"))
            + para(run_("Anh "), mark(2, run_(short)), run_(" ký tên, "), mark(3, run_(f"ngày {i}")), run_(".")))
    return docx(body, {0: "HO_TEN", 1: "sdt", 2: "HO_TEN", 3: "NGAY_KY"})


EMPTY = "Biên bản họp nội bộ, không có thông tin cá nhân."


def build_tree(root):
    n = 0
    for source, count in SOURCES.items():
        (root / source).mkdir(parents=True, exist_ok=True)
        for k in range(count):
            (root / source / f"tl{k:02d}.docx").write_bytes(person_clean(n))
            n += 1
    (root / "thong-tin-hoa-don" / "trong.docx").write_bytes(docx(para(run_(EMPTY))))


def settings_for(tmp_path, **override):
    s = {"work": str(tmp_path / "work"), "run_dir": str(tmp_path / "run"), "raw_dir": str(tmp_path / "raw"),
         "labeled_dir": str(tmp_path / "labeled"), "model_root": str(tmp_path / "models"), "device": "cpu", "seed": 7,
         "plan": "B", "dev_sources": ["hop-dong-hien-phat"], "criteria": deepcopy(kd.DEFAULT_CRITERIA),
         "gold_reviewed": False, "gold_reviewer": "Người rà soát", "negatives": ["trong.docx"], "policy": {},
         "payload_sha256": "a" * 64, "bootstrap": 200, "permutations": 200, "allow_legacy_doc": False}
    s["criteria"].update(min_test_entities=20, min_type_entities=5)
    s.update(override)
    return s


def fake_runner(configuration, policy):
    ent = lambda m, kind, g=0: SimpleNamespace(start=m.start(g), end=m.end(g), type=kind, score=1.0)

    def run(text, model):
        out = [ent(m, "SDT") for m in re.finditer(r"0\d{9}", text)]
        if configuration in ("regex", "regex_gliner"):
            return out
        if configuration == "gliner_tho":
            return [ent(m, "HO_TEN", 1) for m in re.finditer(r"Ông ([^,]+),", text)]
        accents = configuration == "viguard"
        out += [ent(m, "HO_TEN", 1) for m in re.finditer(r"(?:Ông|Ong) ([^,]+),", text) if accents or m.group(0).startswith("Ông")]
        if configuration != "viguard_a0":
            out += [ent(m, "HO_TEN", 1) for m in re.finditer(r"Anh (\w+) ký", text)]
        return out
    return run


class FakeSecond:
    """Bộ dò thứ hai giả: nhận mọi từ chữ viết hoa đầu là tên (cả "Ông", "SĐT" → nhiễu để độ chính xác < 1)."""

    name = "fake"
    inside_types = frozenset()

    def predict_words(self, text):
        from viguard_engine.second_detector import WordPred

        return [WordPred(m.start(), m.end(), {"B-FIRSTNAME": 0.9, "O": 0.1} if m.group()[0].isupper() and m.group().isalpha() else {"O": 1.0})
                for m in re.finditer(r"\S+", text)]


@pytest.fixture
def prepared(tmp_path, monkeypatch):
    monkeypatch.setattr(kd, "_runtime", lambda settings, configuration: (None, None))
    monkeypatch.setattr(kd, "_runner", fake_runner)
    monkeypatch.setattr(kd, "_second_runtime", lambda settings: (FakeSecond(), {"name": "fake"}))
    build_tree(tmp_path / "raw")
    labeled = tmp_path / "labeled"
    labeled.mkdir()
    n = 0
    for source, count in SOURCES.items():
        for k in range(count):
            (labeled / f"{source}-tl{k:02d}.docx").write_bytes(person_labeled(n))
            n += 1
    (labeled / "trong.docx").write_bytes(docx(para(run_(EMPTY))))
    settings = settings_for(tmp_path)
    kd.corpus(settings)
    return settings


# ------------------------------------------------------------------------- corpus

def test_scan_corpus_inventory_split_and_label_comments_do_not_change_text(tmp_path):
    build_tree(tmp_path / "raw")
    (tmp_path / "raw" / "hop-dong-hien-phat" / "~$lock.docx").write_bytes(b"x")
    (tmp_path / "raw" / "hop-dong-sfsv" / "hong.docx").write_bytes(b"khong phai docx")
    (tmp_path / "raw" / "hop-dong-sfsv" / "anh.png").write_bytes(b"png")
    (tmp_path / "raw" / "hop-dong-sfsv" / "chi-co-txt.txt").write_text("Văn bản thuần không có bản Word.", encoding="utf-8")
    docs, report, inv = kd.scan_corpus(tmp_path / "raw")
    assert (inv["n_dev"], inv["n_test"]) == (3, 18) and not inv["too_small"]
    assert not any(r["status"] == "extracted" and r["ext"] != ".docx" for r in report)
    assert inv["unlabelable"] == {".txt": 1}  # đọc được chữ nhưng không có đường gán nhãn bằng comment
    assert {d["split"] for d in docs if d["folder"] == "hop-dong-hien-phat"} == {"dev"}
    assert docs[0]["id"] == "hop-dong-hien-phat-01"
    statuses = Counter(r["status"] for r in report)
    assert statuses["extraction_failed"] == 1 and statuses["unsupported_extension"] == 1
    assert not any("lock" in r["file"] for r in report)
    dump = json.dumps(report, ensure_ascii=False)
    assert "0912345" not in dump and NAMES[0] not in dump and all("text" not in r for r in report)  # báo cáo không có nội dung
    # Bản đã gán nhãn tại chỗ cho cùng chữ như bản gốc
    (tmp_path / "raw2" / "nguon-a").mkdir(parents=True)
    (tmp_path / "raw2" / "nguon-a" / "x.docx").write_bytes(person_labeled(0))
    labeled_docs, _, labeled_inv = kd.scan_corpus(tmp_path / "raw2", dev_sources=(), plan="A")
    assert labeled_docs[0]["text"] == read_docx(person_clean(0))[0]
    assert labeled_inv["sources"]["nguon-a"]["label_comments_stripped"] == 4


def test_small_test_set_stops_and_missing_dev_source_is_rejected(tmp_path):
    (tmp_path / "raw" / "hop-dong-hien-phat").mkdir(parents=True)
    (tmp_path / "raw" / "nguon-b").mkdir()
    for i in range(2):
        (tmp_path / "raw" / "hop-dong-hien-phat" / f"{i}.docx").write_bytes(person_clean(i))
        (tmp_path / "raw" / "nguon-b" / f"{i}.docx").write_bytes(person_clean(i + 10))
    settings = settings_for(tmp_path)
    with pytest.raises(kd.SmallTestSet):
        kd.corpus(settings)
    assert not (tmp_path / "run" / "inputs.json").exists() and (tmp_path / "run" / "inventory.json").exists()
    with pytest.raises(ValueError, match="Nguồn phát triển"):
        kd.scan_corpus(tmp_path / "raw", ("khong-co",))
    _, _, inv = kd.scan_corpus(tmp_path / "raw", plan="A")
    assert inv["n_dev"] == 0 and inv["n_test"] == 4


# ------------------------------------------------------------------------- hàm thuần

def test_strip_accents_keeps_gold_offsets_aligned():
    text = "Ông Đặng Quốc Khánh, SĐT 0912345678"
    gold = [{"start": 4, "end": 19, "type": "HO_TEN"}, {"start": 25, "end": 35, "type": "SDT"}]
    plain, mapped = kd.strip_accents(text, gold)
    assert plain == "Ong Dang Quoc Khanh, SDT 0912345678" and len(plain) == len(text)
    assert [plain[g["start"]:g["end"]] for g in mapped] == ["Dang Quoc Khanh", "0912345678"]
    assert kd.strip_accents("é", [{"start": 0, "end": 1, "type": "X"}])[0] == "e"


def rec(i, folder, hit, extra=0):
    gold = [{"start": 0, "end": 3, "type": "HO_TEN"}, {"start": 4, "end": 7, "type": "SDT"}]
    pred = deepcopy(gold[:hit]) + [{"start": 8, "end": 9, "type": "EMAIL", "score": 1}] * extra
    return {"id": f"{folder}-{i:02d}", "folder": folder, "text": "abc def ghi", "gold": gold, "pred": pred,
            "elapsed_s": .1, "n_words": 3}


def test_stratified_bootstrap_and_paired_comparison_report_per_source():
    folders = ["a"] * 5 + ["b"] * 5
    better = [rec(i, f, 2) for i, f in enumerate(folders)]
    worse = [rec(i, f, 1 if f == "a" else 2) for i, f in enumerate(folders)]
    rows = [kd.counts(r) for r in better]
    ci = kd.strat_bootstrap(rows, folders, 200, 1)
    assert ci["f2"]["low"] == ci["f2"]["high"] == 1.0  # mẫu toàn đúng: KTC suy biến, ghi chú ở báo cáo
    cmp = kd.paired_stratified(better, worse, 200, 200, 1)
    assert cmp["delta_f2"] > 0 and cmp["ci_low"] > 0
    assert cmp["per_source"]["a"] > 0 and cmp["per_source"]["b"] == 0
    assert set(cmp["leave_one_source_out"]) == {"a", "b"} and cmp["leave_one_source_out"]["a"] == 0
    with pytest.raises(ValueError):
        kd.strat_bootstrap(rows[:1], ["a"], 200, 1)


def test_judges_use_three_outcomes():
    assert kd.judge_min(.9, .82, .8) == kd.VERDICT_PASS
    assert kd.judge_min(.85, .75, .8) == kd.VERDICT_OPEN
    assert kd.judge_min(.7, .6, .8) == kd.VERDICT_FAIL
    assert kd.judge_max(.05, .08, .1) == kd.VERDICT_PASS and kd.judge_max(.12, .2, .1) == kd.VERDICT_FAIL
    assert kd.judge_min(None, None, .8) == kd.VERDICT_NA
    good = {"delta_f2": .05, "ci_low": .01, "ci_high": .09, "p_holm": .02, "per_source": {"a": .04, "b": .06}}
    assert kd.judge_superior(good, .05, .01) == kd.VERDICT_PASS
    assert kd.judge_superior({**good, "p_holm": .2}, .05, .01) == kd.VERDICT_OPEN
    assert kd.judge_superior({**good, "per_source": {"a": -.05, "b": .1}}, .05, .01) == kd.VERDICT_OPEN
    assert kd.judge_superior({**good, "ci_low": -.1, "ci_high": -.01}, .05, .01) == kd.VERDICT_FAIL


# ------------------------------------------------------------------------- trọn vòng

def run_all(settings, split, variants=True):
    for config in kd.ALL_CONFIGS:
        kd.predict(settings, split, "goc", config)
    if variants:
        for config in kd.ACCENT_CONFIGS:
            kd.predict(settings, split, "khong_dau", config)


def test_gold_step_ignores_extra_labels_and_reports_missing(prepared, tmp_path, capsys):
    kd.build_gold(prepared)
    out = capsys.readouterr().out
    assert "HO_TEN" in out and "SDT" in out and "reviewed=false" in out
    gold = json.loads((tmp_path / "run" / "gold" / "hop-dong-hien-phat-01.labels.json").read_text(encoding="utf-8"))
    assert [e["type"] for e in gold["entities"]] == ["HO_TEN", "SDT", "HO_TEN"]  # NGAY_KY bị bỏ qua
    with pytest.raises(ValueError):  # chưa duyệt thì chưa khóa được
        kd.lock(prepared)
    (tmp_path / "labeled" / "hop-dong-sfsv-tl01.docx").unlink()
    with pytest.raises(ValueError, match="Thiếu nhãn cho 1"):
        kd.build_gold({**prepared, "gold_reviewed": True})


def test_skip_unlabeled_drops_document_from_run_and_lists_it(prepared, tmp_path, capsys):
    run = tmp_path / "run"
    before = json.loads((run / "inputs.json").read_text(encoding="utf-8"))
    (tmp_path / "labeled" / "hop-dong-sfsv-tl01.docx").unlink()
    kd.build_gold({**prepared, "gold_reviewed": True, "skip_unlabeled": True})
    assert "ĐÃ BỎ 1 tài liệu" in capsys.readouterr().out
    after = json.loads((run / "inputs.json").read_text(encoding="utf-8"))
    dropped = json.loads((run / "bo_qua_thieu_nhan.json").read_text(encoding="utf-8"))
    assert len(after) == len(before) - 1 and len(dropped) == 1 and dropped[0]["id"] not in {d["id"] for d in after}
    split = json.loads((run / "split.json").read_text(encoding="utf-8"))
    assert len(split["documents"]) == len(after)
    assert json.loads((run / "inventory.json").read_text(encoding="utf-8"))["skipped_unlabeled"] == 1
    kd.lock({**prepared, "gold_reviewed": True})  # khóa được trên danh sách đã rút gọn


def test_full_pipeline_with_guards(prepared, tmp_path, capsys):
    settings = {**prepared, "gold_reviewed": True}
    with pytest.raises(FileNotFoundError):  # chưa khóa thì chưa được dự đoán
        kd.predict(settings, "dev", "goc", "viguard")
    kd.build_gold(settings)
    # Dự đoán trước khi khóa lần đầu thì không được khóa
    stray = tmp_path / "run" / "predictions" / "epoch1" / "dev" / "goc"
    stray.mkdir(parents=True)
    (stray / "regex.json").write_text("{}")
    with pytest.raises(ValueError, match="trước khi khóa"):
        kd.lock(settings)
    (stray / "regex.json").unlink()
    kd.lock(settings)
    with pytest.raises(ValueError, match="Mã của notebook khác"):
        kd.predict({**settings, "payload_sha256": "b" * 64}, "dev", "goc", "viguard")
    with pytest.raises(ValueError):
        kd.predict(settings, "dev", "khong_dau", "regex")
    capsys.readouterr()

    run_all(settings, "dev")
    kd.analyze(settings, "dev")
    dev_out = capsys.readouterr().out
    assert "PHÁT TRIỂN (tham khảo" in dev_out and "KẾT LUẬN THEO TIÊU CHÍ" not in dev_out
    with pytest.raises(ValueError, match="Chưa đủ cấu hình"):
        kd.analyze(settings, "test")

    run_all(settings, "test")
    with pytest.raises(FileExistsError, match="một lần"):
        kd.predict(settings, "test", "goc", "viguard")
    kd.analyze(settings, "test")
    out = capsys.readouterr().out
    assert "KẾT LUẬN THEO TIÊU CHÍ ĐÃ KHÓA" in out and "Hùng" not in out and "Ông" not in out  # không in nội dung
    folder = tmp_path / "run" / "analysis_test_epoch1"
    results = json.loads((folder / "results.json").read_text(encoding="utf-8"))
    verdicts = {v["id"]: v for v in json.loads((folder / "criteria_verdict.json").read_text(encoding="utf-8"))}
    assert set(verdicts) == {f"C{i}" for i in range(1, 9)}
    conf = {c["id"]: c for c in results["confirmatory"]}
    assert all(conf[k]["delta_f2"] > 0 and conf[k]["p_holm"] is not None for k in ("C5", "C6", "C7"))
    assert set(conf["C6"]["per_source"]) == {"hop-dong-sfsv", "hop-dong-tay-a", "thong-tin-hoa-don"}
    assert results["short_names"]["viguard_a0"]["che_kin"] < results["short_names"]["viguard_a1"]["che_kin"]
    assert verdicts["C1"]["verdict"] == kd.VERDICT_PASS and verdicts["C2"]["verdict"] == kd.VERDICT_PASS
    assert (folder / "B1_so_sanh_f2.png").exists() and (folder / "B3_forest_delta_f2.svg").exists()
    for name in ("K4_recall_theo_loai", "K5_muc_bao_ve", "K6_nham_lan", "K7_do_ben_khong_dau", "K8_tac_dung_w1_w2",
                 "K9_bo_tung_nguon", "K10_truc_tiep_gian_tiep", "K11_thuc_the_qua_moi_lan_nhac"):
        assert (folder / f"{name}.png").stat().st_size > 2000 and (folder / f"{name}.svg").exists(), name
    aliases = json.loads((folder / "source_alias_PRIVATE.json").read_text(encoding="utf-8"))
    assert sorted(aliases.values()) == ["N1", "N2", "N3"]
    assert "Hùng" not in (folder / "K9_bo_tung_nguon.svg").read_text(encoding="utf-8")
    assert results["entity_level"]["viguard"]["rate"] is not None and results["macro_f2"] is not None
    assert set(results["identifier_groups"]["viguard"]) == {"truc_tiep", "gian_tiep"}
    assert "Bộ dò thứ hai (thăm dò, văn bản gốc)" in out and "Hùng" not in out
    sd = results["second_detector"]["goc"]
    assert sd["n_suspects"] > 0 and 0 <= sd["suspect_precision"] <= 1 and len(sd["comparisons"]) == 4
    assert all(c["p_holm"] is not None for c in sd["comparisons"]) and "khong_dau" in results["second_detector"]
    assert {kd.SECOND, kd.SECOND_IDEAL} <= set(results["summary"])
    ideal, accept_all = results["summary"][kd.SECOND_IDEAL], results["summary"][kd.SECOND]
    assert ideal["che_thua"] <= accept_all["che_thua"] + 1e-12 and ideal["lo_hoan_toan"] <= results["summary"]["viguard"]["lo_hoan_toan"] + 1e-12
    with pytest.raises(FileExistsError):
        kd.analyze(settings, "test")
    with pytest.raises(ValueError, match="đã được đo"):  # sau khi đo test, không được khóa lại để chỉnh luật
        kd.lock({**settings, "payload_sha256": "c" * 64})
    with pytest.raises(FileExistsError):
        kd.build_gold(settings)


def test_relock_after_tuning_is_allowed_only_before_test_and_keeps_criteria(prepared, tmp_path):
    settings = {**prepared, "gold_reviewed": True}
    kd.build_gold(settings)
    kd.lock(settings)
    run_all(settings, "dev", variants=False)
    tuned = {**settings, "payload_sha256": "d" * 64}
    kd.lock(tuned)  # chỉnh luật trên dev rồi khóa lại khi chưa đo test
    lock = json.loads((tmp_path / "run" / "lock.json").read_text(encoding="utf-8"))
    assert lock["epoch"] == 2 and lock["gold_exposure"] == "before_predictions"
    assert len(json.loads((tmp_path / "run" / "lock_history.json").read_text(encoding="utf-8"))) == 1
    kd.predict(tuned, "dev", "goc", "viguard")  # lần khóa mới có thư mục kết quả riêng
    changed = deepcopy(tuned)
    changed["criteria"]["C2_f2_min"] = 0.5
    with pytest.raises(ValueError, match="giữ nguyên"):
        kd.lock(changed)


def test_entity_level_recall_needs_every_mention_and_groups_by_value():
    text = "Hùng gặp hùng; 0901 0901 0902"
    gold = [{"start": 0, "end": 4, "type": "HO_TEN"}, {"start": 9, "end": 13, "type": "HO_TEN"},
            {"start": 15, "end": 19, "type": "SDT"}, {"start": 20, "end": 24, "type": "SDT"},
            {"start": 25, "end": 29, "type": "SDT"}]
    pred = [{"start": 0, "end": 4, "type": "HO_TEN"}, {"start": 15, "end": 19, "type": "SDT"},
            {"start": 20, "end": 24, "type": "SDT"}, {"start": 25, "end": 29, "type": "SDT"}]
    r = {"id": "x", "folder": "a", "text": text, "gold": gold, "pred": pred, "elapsed_s": 0, "n_words": 5}
    e = kd.entity_level_recall([r])
    # "Hùng"/"hùng" cùng một thực thể (không phân biệt hoa thường) nhưng lần nhắc thứ hai lọt;
    # hai số 0901 cùng một thực thể và đều được che; 0902 là thực thể riêng.
    assert (e["entities"], e["protected"], e["mentions"]) == (3, 2, 5)
    assert e["multi_mention_entities"] == 2 and e["multi_rate"] == 0.5 and e["mention_rate"] == 0.8


def test_identifier_groups_and_macro_f2():
    recs = [rec(0, "a", 2), rec(1, "b", 1)]
    g = kd.identifier_groups(recs, 1)
    assert g["gian_tiep"]["dap_an"] == 2 and g["truc_tiep"]["dap_an"] == 2
    assert g["gian_tiep"]["che_kin"] == 1.0 and g["truc_tiep"]["che_kin"] == .5
    table = kd.type_table(recs, 1)
    assert kd.macro_f2(table) == pytest.approx(sum(t["f2"] for t in table) / len(table))


def test_plan_a_all_documents_are_test_and_inference_is_by_template_family(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(kd, "_runtime", lambda settings, configuration: (None, None))
    monkeypatch.setattr(kd, "_runner", fake_runner)
    monkeypatch.setattr(kd, "_second_runtime", lambda settings: (FakeSecond(), {"name": "fake"}))
    build_tree(tmp_path / "raw")
    labeled = tmp_path / "labeled"
    labeled.mkdir()
    n = 0
    for source, count in SOURCES.items():
        for k in range(count):
            name = f"{source}-tl{k:02d}" + ("(1)" if k % 2 else "") + ".docx"  # tl01(1) cùng họ mẫu với tl00? (khác tên gốc) -> họ riêng
            (labeled / name).write_bytes(person_labeled(n))
            n += 1
    (labeled / "trong.docx").write_bytes(docx(para(run_(EMPTY))))
    settings = settings_for(tmp_path, plan="A", dev_sources=[], gold_reviewed=True)
    kd.corpus(settings)
    inv = json.loads((tmp_path / "run" / "inventory.json").read_text(encoding="utf-8"))
    assert inv["n_dev"] == 0 and inv["n_test"] == 21 and inv["n_test_families"] <= 21
    kd.build_gold(settings)
    kd.lock(settings)
    run_all(settings, "test")
    kd.analyze(settings, "test")
    results = json.loads((tmp_path / "run" / "analysis_test_epoch1" / "results.json").read_text(encoding="utf-8"))
    assert results["summary"]["viguard"]["n_families"] == results["n_docs"] - 0 or results["summary"]["viguard"]["n_families"] <= results["n_docs"]
    assert all(c["test"].startswith("family-paired") for c in results["confirmatory"] if c["delta_f2"] is not None)


def test_family_resampling_keeps_variants_together_and_flips_permutation_by_family():
    # 4 tài liệu của họ A (ten, ten(1), ten(2), ten(3)) giống hệt nhau và 4 của họ B: tối đa 2 họ nên p exact có tối đa 4 hoán vị
    def fam(i, family, hit):
        return {**rec(i, "a", hit), "id": f"d{i}", "family": f"a/{family}"}
    better = [fam(i, "A" if i < 4 else "B", 2) for i in range(8)]
    worse = [fam(i, "A" if i < 4 else "B", 1) for i in range(8)]
    cmp = kd.paired_stratified(better, worse, 200, 200, 1)
    assert cmp["n_families"] == 2 and cmp["n_permutations"] == 4
    assert cmp["p_two_sided"] >= 0.5  # chỉ 2 họ: không thể có p nhỏ dù chênh lệch đồng nhất
    docs_level = kd.strat_bootstrap([kd.counts(r) for r in better], ["a"] * 8, 200, 1)
    cluster_level = kd.strat_bootstrap([kd.counts(r) for r in better], ["a"] * 8, 200, 1, [r["family"] for r in better])
    assert docs_level["f2"]["low"] is not None and cluster_level["f2"]["low"] is not None
