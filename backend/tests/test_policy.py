"""VL13: chính sách theo phòng ban (Q6 = c, Q7 = b, D1 = a, D2 = g, D3 = c, H3 = a)."""

from __future__ import annotations

import importlib.util
import os
import uuid
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from app import policy
from app.auth import current_user
from app.main import app
from conftest import STAFF

client = TestClient(app)
DEPT = STAFF.dept_id
BASE = f"/api/policies/{DEPT}"
ADMIN = replace(STAFF, user_id=uuid.UUID(int=9), username="quantri", role="PolicyAdmin")
TEXT = "Hợp đồng thuộc mã dự án mật PRJ-ALPHA-26, liên hệ SĐT 0912345678"
needs_re2 = pytest.mark.skipif(importlib.util.find_spec("re2") is None, reason="chưa cài google-re2")


class ProjectModel:
    """Mô hình giả: chỉ bắt "PRJ-ALPHA-26" khi được hỏi đúng nhãn của chính sách."""

    name = "fake"

    def __init__(self, prompt: str) -> None:
        self.prompt, self.seen = prompt, []

    def predict(self, texts, prompts, threshold):
        self.seen.append(list(prompts))
        out = []
        for t in texts:
            i = t.find("PRJ-ALPHA-26")
            out.append([{"start": i, "end": i + 12, "label": self.prompt, "score": 0.9}]
                       if i >= 0 and self.prompt in prompts else [])
        return out


@pytest.fixture
def as_admin():
    app.dependency_overrides[current_user] = lambda: ADMIN


@pytest.fixture
def model():
    app.state.model = ProjectModel("project code")
    yield app.state.model
    app.state.model = None


def add_rule(**body):
    """Thêm nhãn vào bản nháp (D3 = c)."""
    return client.post(f"{BASE}/draft/rules", json={"label_vi": "Mã dự án mật", "label_en": "project code"} | body)


def apply():
    return client.post(f"{BASE}/draft/apply")


def scan(text=TEXT, **body):
    return client.post("/api/scan", json={"text": text} | body).json()["entities"]


def as_staff():
    app.dependency_overrides[current_user] = lambda: STAFF


# --- Mã nhãn (Q7) ---

@pytest.mark.parametrize("label,code", [
    ("Mã dự án mật", "MA_DU_AN_MAT"),
    ("Mã dự án 2026", "MA_DU_AN_2026"),       # giữ chữ số (Q7 = b)
    ("Đơn giá — nội bộ!", "DON_GIA_NOI_BO"),
    ("2026 hợp đồng", "HOP_DONG"),             # mã phải bắt đầu bằng chữ
])
def test_make_code(label, code):
    assert policy.make_code(label) == code


@pytest.mark.parametrize("bad", ["123", "!!!"])
def test_make_code_needs_a_letter(bad):
    with pytest.raises(ValueError):
        policy.make_code(bad)


# --- Tiêu chí nghiệm thu: thêm nhãn, quét thử bản nháp, áp dụng, rồi quét lại thì bắt được (D3 = c) ---

def test_new_rule_applies_after_trial_and_apply(as_admin, model, audit_log):
    assert [e["type"] for e in scan()] == ["SDT"]

    r = add_rule()
    assert r.status_code == 201 and r.json()["code"] == "MA_DU_AN_MAT"
    assert any("chưa có ví dụ" in w for w in r.json()["warnings"])
    draft_pid = r.json()["policy_id"]

    as_staff()  # chưa áp dụng: nhân viên vẫn dùng bản đang bật
    assert [e["type"] for e in scan()] == ["SDT"]

    app.dependency_overrides[current_user] = lambda: ADMIN  # quản trị viên quét thử bản nháp
    assert [e["type"] for e in scan(policy_id=draft_pid)] == ["MA_DU_AN_MAT", "SDT"]

    v = apply()
    assert v.status_code == 200 and v.json() == {"policy_id": draft_pid, "version": 1}
    assert client.get(f"{BASE}/draft").status_code == 404

    as_staff()
    assert [(e["type"], e["text"]) for e in scan()] == [("MA_DU_AN_MAT", "PRJ-ALPHA-26"), ("SDT", "0912345678")]
    anon = client.post("/api/anonymize", json={"text": TEXT}).json()
    assert "[MA_DU_AN_MAT_1]" in anon["text"] and "PRJ-ALPHA" not in anon["text"]
    assert anon["session_id"] is None  # hướng A: che một chiều, không giữ giá trị gốc (H2)

    actions = [x.action for x in audit_log.records]
    assert "policy_rule_create" in actions and "policy_draft_apply" in actions
    create = next(x for x in audit_log.records if x.action == "policy_rule_create")
    assert create.decision == r.json()["rule_id"]
    assert "dự án" not in repr(audit_log.records) and "PRJ" not in repr(audit_log.records)


def test_edit_after_apply_goes_through_new_draft(as_admin, model, policies):
    add_rule()
    first = apply().json()
    d = client.post(f"{BASE}/draft")
    assert d.status_code == 201 and d.json()["version"] == 2
    (copied,) = d.json()["rules"]  # bản nháp mới chép nhãn của bản đang bật
    assert copied["code"] == "MA_DU_AN_MAT" and copied["policy_id"] == d.json()["policy_id"]
    assert client.post(f"{BASE}/draft").status_code == 200  # đã có bản nháp: trả lại bản đó

    r = client.patch(f"{BASE}/draft/rules/{copied['rule_id']}", json={"is_enabled": False})
    assert r.status_code == 200 and r.json()["is_enabled"] is False
    assert [e["type"] for e in scan()] == ["MA_DU_AN_MAT", "SDT"]  # chưa áp dụng: vẫn bắt
    assert apply().json()["version"] == 2
    assert [e["type"] for e in scan()] == ["SDT"]
    # Bản cũ giữ lại để truy vết, không còn bật
    assert [x.code for x in policies.policy_rules(uuid.UUID(first["policy_id"]))] == ["MA_DU_AN_MAT"]
    assert policies.policy_dept(uuid.UUID(first["policy_id"])) == DEPT


def test_discard_draft_keeps_active_policy(as_admin, model):
    add_rule()
    apply()
    rule_id = client.post(f"{BASE}/draft").json()["rules"][0]["rule_id"]
    assert client.delete(f"{BASE}/draft/rules/{rule_id}").status_code == 204
    assert client.delete(f"{BASE}/draft/rules/{rule_id}").status_code == 404
    assert client.delete(f"{BASE}/draft").status_code == 204
    assert client.get(f"{BASE}/draft").status_code == 404
    assert apply().status_code == 404 and client.delete(f"{BASE}/draft").status_code == 404
    assert [r["code"] for r in client.get(f"{BASE}/rules").json()] == ["MA_DU_AN_MAT"]
    assert [e["type"] for e in scan()] == ["MA_DU_AN_MAT", "SDT"]


def test_label_vi_is_prompt_when_no_english_label(as_admin, model):
    client.post(f"{BASE}/draft/rules", json={"label_vi": "Mã dự án mật"})
    apply()
    scan()
    assert "Mã dự án mật" in model.seen[-1]


# --- D2 = g: ví dụ là từ khóa, khớp cả không dấu, tự kiểm tra khi lưu ---

def test_example_entered_once_is_caught_without_accents_and_without_model(as_admin):
    r = add_rule(label_vi="Tên dự án", label_en=None, examples=["Phượng Hoàng", "  Phượng   Hoàng ", "Bạch Long"])
    assert r.status_code == 201 and r.json()["examples"] == ["Phượng Hoàng", "Bạch Long"]  # bỏ trùng, khoảng trắng
    assert r.json()["warnings"] == []
    apply()
    for text in ("Kế hoạch Phượng Hoàng quý 3", "ke hoach phuong hoang quy 3", "KẾ HOẠCH PHƯỢNG HOÀNG"):
        assert [e["type"] for e in scan(text)] == ["TEN_DU_AN"], text
    assert scan("Hoàng Phượng đi học") == []


def test_match_unaccented_off_requires_accents(as_admin):
    add_rule(label_vi="Tên dự án", examples=["Hòa Bình"], match_unaccented=False)
    apply()
    assert [e["text"] for e in scan("dự án Hòa Bình")] == ["Hòa Bình"]
    assert scan("du an hoa binh") == []


def test_short_unaccented_example_warns(as_admin):
    r = add_rule(label_vi="Tên dự án", examples=["Hoa", "Phượng Hoàng"])
    assert r.status_code == 201
    assert any("Hoa" in w and "không dấu" in w for w in r.json()["warnings"])
    off = client.patch(f"{BASE}/draft/rules/{r.json()['rule_id']}", json={"match_unaccented": False})
    assert off.status_code == 200 and not any("không dấu" in w for w in off.json()["warnings"])


@pytest.mark.parametrize("examples", [["x" * 201], ["!!!"], [f"Dự án {i}" for i in range(policy.MAX_EXAMPLES + 1)]])
def test_bad_examples_rejected(as_admin, examples):
    assert add_rule(examples=examples).status_code == 422


# --- D1 = a: regex chạy bằng RE2 ---

@needs_re2
def test_regex_rule_catches_codes_not_listed_yet(as_admin):
    r = add_rule(label_vi="Mã dự án", label_en=None, rule_type="regex", regex_pattern=r"PH-\d{4}-\d{3}")
    assert r.status_code == 201 and r.json()["warnings"] == []
    apply()
    assert [(e["type"], e["text"]) for e in scan("Dự án PH-2026-017 và PH-2027-001")] == \
        [("MA_DU_AN", "PH-2026-017"), ("MA_DU_AN", "PH-2027-001")]


@needs_re2
def test_regex_example_not_matching_pattern_warns(as_admin):
    r = add_rule(label_vi="Mã dự án", rule_type="regex", regex_pattern=r"PH-\d{4}-\d{3}", examples=["PH-26-1"])
    assert r.status_code == 201 and any("không khớp mẫu" in w for w in r.json()["warnings"])


@needs_re2
@pytest.mark.parametrize("pattern", [r"(?<=PH-)\d{3,}", r"(\w+)\s\1", r"\d*", "(", "x" * 501])
def test_bad_regex_rejected_without_echoing_pattern(as_admin, pattern):
    r = add_rule(label_vi="Mã dự án", rule_type="regex", regex_pattern=pattern)
    assert r.status_code == 422
    assert pattern not in r.text or len(pattern) < 3


@needs_re2
def test_redos_pattern_is_harmless(as_admin):
    assert add_rule(label_vi="Mẫu xấu", rule_type="regex", regex_pattern=r"(a+)+$").status_code == 201
    apply()
    assert client.post("/api/scan", json={"text": "a" * 50_000 + "!"}).status_code == 200


# --- Chính sách đi theo phòng ban trong vé (Q6) ---

def test_staff_gets_own_department_policy_only(as_admin, model):
    add_rule()
    apply()
    app.dependency_overrides[current_user] = lambda: replace(STAFF, dept_id=uuid.UUID(int=200))
    assert [e["type"] for e in scan()] == ["SDT"]
    as_staff()
    assert len(scan()) == 2


def test_policy_id_only_for_policy_admin_of_same_department(as_admin, model, audit_log):
    pid = add_rule().json()["policy_id"]
    r = client.post("/api/scan", json={"text": TEXT, "policy_id": pid})
    assert r.status_code == 200 and audit_log.records[-1].decision == "thu_chinh_sach"

    for who in (STAFF, replace(ADMIN, dept_id=uuid.UUID(int=200))):
        app.dependency_overrides[current_user] = lambda who=who: who
        for p in (pid, str(uuid.uuid4()), "khong-phai-uuid"):  # cùng một lỗi: không lộ chính sách có tồn tại
            assert client.post("/api/scan", json={"text": TEXT, "policy_id": p}).status_code == 403
            assert client.post("/api/anonymize", json={"text": TEXT, "policy_id": p}).status_code == 403


# --- Quản lý nhãn ---

@pytest.mark.parametrize("who", [STAFF, replace(ADMIN, dept_id=uuid.UUID(int=200)), replace(ADMIN, role="SysAdmin")])
def test_only_policy_admin_of_department_manages_rules(who):
    app.dependency_overrides[current_user] = lambda: who
    rid = uuid.uuid4()
    assert client.get(f"{BASE}/rules").status_code == 403
    assert client.get(f"{BASE}/draft").status_code == 403
    assert client.post(f"{BASE}/draft").status_code == 403
    assert add_rule().status_code == 403
    assert client.patch(f"{BASE}/draft/rules/{rid}", json={"is_enabled": False}).status_code == 403
    assert client.delete(f"{BASE}/draft/rules/{rid}").status_code == 403
    assert apply().status_code == 403
    assert client.delete(f"{BASE}/draft").status_code == 403


def test_rule_validation(as_admin):
    assert add_rule().status_code == 201
    assert add_rule().status_code == 409                                   # trùng mã (Q7)
    assert add_rule(label_vi="Họ tên", code="HO_TEN").status_code == 422   # trùng loại có sẵn
    assert add_rule(code="ma thuong").status_code == 422
    assert add_rule(label_vi="Khác", threshold=1.5).status_code == 422
    assert add_rule(label_vi="Lương", action_mode="redact").status_code == 422           # H3 = a
    assert add_rule(label_vi="Mẫu", rule_type="regex").status_code == 422                # regex thiếu mẫu
    assert add_rule(label_vi="Mẫu", regex_pattern=r"PRJ-\d+").status_code == 422         # mẫu cho nhãn mô hình
    assert [r["code"] for r in client.get(f"{BASE}/draft").json()["rules"]] == ["MA_DU_AN_MAT"]
    assert client.get(f"{BASE}/rules").json() == []  # chưa áp dụng


def test_update_validation(as_admin):
    rule = add_rule().json()
    url = f"{BASE}/draft/rules/{rule['rule_id']}"
    assert client.patch(url, json={"label_vi": None}).status_code == 422
    assert client.patch(url, json={"action_mode": "redact"}).status_code == 422
    assert client.patch(url, json={"rule_type": "regex"}).status_code == 422  # thiếu mẫu
    assert client.get(f"{BASE}/draft").json()["rules"][0]["rule_type"] == "model"


def test_rule_of_other_department_is_not_found(as_admin, policies):
    other = policies.create_rule(uuid.UUID(int=200), ADMIN.user_id, {"code": "KHAC", "label_vi": "Khác"})
    add_rule()
    assert client.patch(f"{BASE}/draft/rules/{other.rule_id}", json={"is_enabled": False}).status_code == 404
    assert client.delete(f"{BASE}/draft/rules/{other.rule_id}").status_code == 404


def test_rule_limit(as_admin):
    for i in range(policy.MAX_RULES):
        assert add_rule(label_vi=f"Nhãn {chr(65 + i // 26)}{chr(65 + i % 26)}").status_code == 201
    assert add_rule(label_vi="Quá giới hạn").status_code == 422


# --- PostgreSQL thật ---

@pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="Cần TEST_DATABASE_URL trỏ tới PostgreSQL thử")
def test_policy_store_on_real_postgres(monkeypatch):
    from alembic import command
    from alembic.config import Config
    from sqlalchemy.exc import IntegrityError
    from sqlalchemy.orm import Session

    from app import db
    from app.models import Department, Policy, User

    monkeypatch.setenv("DATABASE_URL", os.environ["TEST_DATABASE_URL"])
    monkeypatch.setattr(db, "_engine", None)
    monkeypatch.setattr(db, "_sessions", None)
    cfg = Config(os.path.join(os.path.dirname(__file__), "..", "alembic.ini"))
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
    try:
        with Session(db.get_engine()) as s, s.begin():
            dept = Department(dept_name="Kế toán")
            s.add(dept)
            s.flush()
            admin = User(username="qt", password_hash="x", role="PolicyAdmin", dept_id=dept.dept_id)
            s.add(admin)
            s.flush()
            store = policy.DbPolicyStore(s)
            d, created = store.ensure_draft(dept.dept_id, admin.user_id)
            assert created and d.version == 1 and store.ensure_draft(dept.dept_id, admin.user_id) == (d, False)
            r = store.create_rule(dept.dept_id, admin.user_id,
                                  {"code": "MA_DU_AN", "label_vi": "Mã dự án", "examples": ["Phượng Hoàng"]})
            with pytest.raises(policy.DuplicateCode):
                store.create_rule(dept.dept_id, admin.user_id, {"code": "MA_DU_AN", "label_vi": "Trùng"})
            store.create_rule(dept.dept_id, admin.user_id, {"code": "DON_GIA", "label_vi": "Đơn giá",
                                                            "match_unaccented": False})
            assert store.active_rules(dept.dept_id) == []  # chưa áp dụng
            assert [x.code for x in store.policy_rules(d.policy_id)] == ["DON_GIA", "MA_DU_AN"]
            assert store.policy_dept(d.policy_id) == dept.dept_id
            assert store.update_rule(dept.dept_id, r.rule_id, {"is_enabled": False}).is_enabled is False
            assert store.update_rule(uuid.uuid4(), r.rule_id, {"is_enabled": True}) is None

            assert store.apply_draft(dept.dept_id) == d and store.get_draft(dept.dept_id) is None
            active = store.active_rules(dept.dept_id)
            assert [(x.code, x.match_unaccented, x.examples) for x in active] == \
                [("DON_GIA", False, []), ("MA_DU_AN", True, ["Phượng Hoàng"])]
            assert store.draft_rule(dept.dept_id, r.rule_id) is None  # nhãn đã áp dụng không sửa trực tiếp

            d2, _ = store.ensure_draft(dept.dept_id, admin.user_id)
            assert d2.version == 2 and len(store.policy_rules(d2.policy_id)) == 2
            gone = store.policy_rules(d2.policy_id)[0]
            assert store.delete_rule(dept.dept_id, gone.rule_id)
            assert store.apply_draft(dept.dept_id) == d2
            assert [x.code for x in store.active_rules(dept.dept_id)] == ["MA_DU_AN"]
            assert len(store.policy_rules(d.policy_id)) == 2  # bản cũ giữ lại

            store.ensure_draft(dept.dept_id, admin.user_id)
            assert store.discard_draft(dept.dept_id) and not store.discard_draft(dept.dept_id)
            assert [x.code for x in store.active_rules(dept.dept_id)] == ["MA_DU_AN"]

            # Ràng buộc CSDL: không thể vừa nháp vừa đang bật, không thể có hai bản nháp
            for bad in (Policy(dept_id=dept.dept_id, version=9, is_active=True, is_draft=True),):
                with pytest.raises(IntegrityError), s.begin_nested():
                    s.add(bad)
                    s.flush()
            store.ensure_draft(dept.dept_id, admin.user_id)
            with pytest.raises(IntegrityError), s.begin_nested():
                s.add(Policy(dept_id=dept.dept_id, version=10, is_active=False, is_draft=True))
                s.flush()
    finally:
        db.get_engine().dispose()
        command.downgrade(cfg, "base")


# --- W3: thử cách đặt tên nhãn cho mô hình ---

class PromptModel:
    """Mô hình giả: tên nhãn tiếng Anh nhận đúng mã dự án; tên tiếng Việt chẳng nhận được gì."""

    name = "fake"

    def predict(self, texts, prompts, threshold):
        out = []
        for t in texts:
            hits = []
            if prompts[0] == "project code":
                hits = [{"start": m.start(), "end": m.end(), "label": prompts[0], "score": 0.9}
                        for m in __import__("re").finditer(r"PRJ-[A-Z]+-\d+", t)]
            out.append(hits)
        return out


LABEL_BODY = {"name": "Mã dự án", "examples": ["PRJ-ALPHA-26", "PRJ-BETA-26", "PRJ-GAMMA-27"],
              "texts": ["Dự án PRJ-ALPHA-26, tiếp theo PRJ-BETA-26 và PRJ-GAMMA-27 đều là mã mật."],
              "negatives": ["Thông báo nghỉ lễ và lịch họp tuần."]}


def test_label_prompts_ranked_for_policy_admin(as_admin):
    app.state.model = PromptModel()
    try:
        r = client.post(f"{BASE}/draft/label-prompts", json=LABEL_BODY)
    finally:
        app.state.model = None
    assert r.status_code == 200
    body = r.json()
    assert body["best"] == "project code"
    assert body["ranking"][0]["recall"] == 1.0 and body["ranking"][0]["found"] == 3
    assert any(row["prompt"] == "Mã dự án" and row["recall"] == 0.0 for row in body["ranking"])


def test_label_prompts_forbidden_for_staff_and_other_departments(as_admin):
    app.state.model = PromptModel()
    try:
        other = client.post(f"/api/policies/{uuid.UUID(int=555)}/draft/label-prompts", json=LABEL_BODY)
        as_staff()
        staff = client.post(f"{BASE}/draft/label-prompts", json=LABEL_BODY)
    finally:
        app.state.model = None
    assert other.status_code == 403 and staff.status_code == 403


def test_label_prompts_without_model_and_bad_input(as_admin):
    app.state.model = None
    assert client.post(f"{BASE}/draft/label-prompts", json=LABEL_BODY).status_code == 503
    app.state.model = PromptModel()
    try:
        assert client.post(f"{BASE}/draft/label-prompts", json=LABEL_BODY | {"examples": ["KHONG-CO"]}).status_code == 422
        assert client.post(f"{BASE}/draft/label-prompts", json=LABEL_BODY | {"examples": []}).status_code == 422
        assert client.post(f"{BASE}/draft/label-prompts", json=LABEL_BODY | {"texts": ["x"] * 6}).status_code == 422
        assert client.post(f"{BASE}/draft/label-prompts", json=LABEL_BODY | {"threshold": 2}).status_code == 422
    finally:
        app.state.model = None


def test_label_prompts_tries_the_admins_own_candidates(as_admin):
    app.state.model = PromptModel()
    try:
        r = client.post(f"{BASE}/draft/label-prompts", json=LABEL_BODY | {"candidates": ["internal code"]})
    finally:
        app.state.model = None
    prompts = [row["prompt"] for row in r.json()["ranking"]]
    assert r.status_code == 200 and "internal code" in prompts and "Mã dự án" in prompts


# --- P1 và gợi ý tên nhãn nhanh ---

def test_label_names_suggestion_needs_no_model_and_is_admin_only(as_admin):
    app.state.model = None
    r = client.get(f"{BASE}/draft/label-names", params={"name": "Mã dự án mật"})
    assert r.status_code == 200 and r.json()["candidates"][:2] == ["Mã dự án mật", "project code"]
    assert client.get(f"{BASE}/draft/label-names").status_code == 422
    as_staff()
    assert client.get(f"{BASE}/draft/label-names", params={"name": "x"}).status_code == 403


@needs_re2
def test_suggest_regex_from_examples_and_negatives(as_admin):
    body = {"examples": ["PRJ-ALPHA-26", "PRJ-BETA-27"], "negatives": ["Thông báo: PRJ-TEST-00 chỉ là mẫu."]}
    r = client.post(f"{BASE}/draft/suggest-regex", json=body)
    assert r.status_code == 200
    out = r.json()
    assert out["pattern"] == r"\bPRJ-[A-Z]{4,5}-\d{2}\b" and out["negative_matches"] == ["PRJ-TEST-00"]
    assert out["warnings"]
    # mẫu gợi ý dùng được ngay làm nhãn regex của chính sách
    assert add_rule(label_vi="Mã dự án mật", rule_type="regex", regex_pattern=out["pattern"]).status_code == 201


@needs_re2
def test_suggest_regex_validation_and_permissions(as_admin):
    assert client.post(f"{BASE}/draft/suggest-regex", json={"examples": []}).status_code == 422
    assert client.post(f"{BASE}/draft/suggest-regex", json={"examples": ["---", "..."]}).status_code == 422
    assert client.post(f"{BASE}/draft/suggest-regex", json={"examples": ["x" * 201]}).status_code == 422
    other = client.post(f"/api/policies/{uuid.UUID(int=555)}/draft/suggest-regex", json={"examples": ["PRJ-1"]})
    as_staff()
    staff = client.post(f"{BASE}/draft/suggest-regex", json={"examples": ["PRJ-1"]})
    assert other.status_code == 403 and staff.status_code == 403
