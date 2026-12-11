"""CK07c + CK07d: Fusion, bộ luật chọn, định tuyến và hàm vào detect_hybrid (Q17). Mô hình giả, câu giả."""

import random
import re

import pytest

from viguard_engine import Entity, EntitySource, Suspect, detect, detect_hybrid, validators
from viguard_engine.chon_ket_qua import chon, hop_le
from viguard_engine.detect import _FIELD_WORDS, HybridResult
from viguard_engine.dinh_tuyen import bao_dam_chua_cu, dinh_tuyen
from viguard_engine.fusion import FLAG_DONG_THUAN, FLAG_XUNG_DOT, gom_cum
from viguard_engine.second_detector import WordPred

G, O, R = EntitySource.GLINER, EntitySource.OPENMED, EntitySource.REGEX


def mk(text: str, piece: str, vtype: str, source: EntitySource, score: float = 0.8, flags=(), nth: int = 0) -> Entity:
    i = -1
    for _ in range(nth + 1):
        i = text.index(piece, i + 1)
    return Entity(i, i + len(piece), vtype, piece, score, source, tuple(flags))


def run(text: str, entities: list[Entity]):
    ket_qua = [k for c in gom_cum(entities) for k in chon(text, c)]
    return ket_qua, dinh_tuyen(text, ket_qua)


class FakeNer:
    name = "fake"

    def __init__(self, phrases):
        self.phrases = phrases   # cụm -> (prompt, điểm)

    def predict(self, texts, prompts, threshold):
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

    def __init__(self, table, inside=frozenset({"PHONE"})):
        self.table = table
        self.inside_types = frozenset(inside)

    def predict_words(self, text):
        return [WordPred(m.start(), m.end(), self.table.get(m.group(), {"O": 1.0})) for m in re.finditer(r"\S+", text)]


class FakeSpans:
    """Trả dự đoán cho các khoảng tùy ý (để mô phỏng ranh giới lệch)."""

    name = "fake"
    inside_types = frozenset()

    def __init__(self, preds):
        self.preds = preds   # [(start, end, probs)]

    def predict_words(self, text):
        return [WordPred(s, e, p) for s, e, p in self.preds]


# --- Fusion ---

def test_fusion_dedups_identical_and_groups_overlaps_without_choosing():
    t = "Ký bởi Trần Thị Mai tại Hà Nội"
    a = mk(t, "Trần Thị Mai", "HO_TEN", G, 0.9)
    b = mk(t, "Trần Thị Mai", "HO_TEN", O, 0.6)
    c = mk(t, "Thị Mai", "HO_TEN", O, 0.7)
    d = mk(t, "Hà Nội", "DIA_CHI", G, 0.8)
    cums = gom_cum([a, b, c, d])
    assert [(x.start, x.end) for x in cums] == [(a.start, a.end), (d.start, d.end)]
    first = cums[0]
    assert [(u.start, u.end, u.type) for u in first.ung_vien] == [(a.start, a.end, "HO_TEN"), (c.start, c.end, "HO_TEN")]
    merged = first.ung_vien[0]
    assert merged.nguon == {G, O} and merged.diem == {G: 0.9, O: 0.6} and len(merged.thanh_vien) == 2
    assert first.dong_thuan is True and cums[1].dong_thuan is False
    assert sum(len(u.thanh_vien) for x in cums for u in x.ung_vien) == 4   # không loại gì


def test_fusion_below_threshold_flag_and_consensus_ignores_hint_types():
    t = "Ký bởi Trần Thị Mai, sinh 12/03/1990"
    low = mk(t, "Trần Thị Mai", "HO_TEN", G, 0.35, ("duoi_nguong",))
    (cum,) = gom_cum([low])
    assert cum.ung_vien[0].duoi_nguong and not cum.dong_thuan
    dob = mk(t, "12/03/1990", "NGAY_SINH", O, 0.9)
    gl = mk(t, "12/03/1990", "HO_TEN", G, 0.9)
    assert gom_cum([dob, gl])[0].dong_thuan is False   # OpenMed ngày sinh không tính đồng thuận


# --- Bốn trường hợp của kế hoạch ---

def test_case1_identical_spans_merge_into_one_consensus_entity():
    t = "Ký bởi Trần Thị Mai tại Hà Nội."
    gl = FakeNer({"Trần Thị Mai": ("person name", 0.8)})
    om = FakeWords({w: {"B-FIRSTNAME": 0.9} for w in ("Trần", "Thị", "Mai")})
    r = detect_hybrid(t, None, gl, om)
    assert [(e.type, e.text) for e in r.entities] == [("HO_TEN", "Trần Thị Mai")]
    assert FLAG_DONG_THUAN in r.entities[0].flags and r.suspects == []


def test_case2_misaligned_openmed_loses_to_clean_gliner_boundary():
    t = "Hợp đồng ký với NGUYỄN VĂN AN tại Hà Nội"
    i = t.index("NGUYỄN")
    gl = FakeNer({"NGUYỄN VĂN AN": ("person name", 0.35)})   # dưới ngưỡng 0,50
    probs = {"B-FIRSTNAME": 0.9}
    om = FakeSpans([(i + 1, i + 6, probs), (i + 7, i + 10, probs), (i + 11, i + 13, probs)])   # "GUYỄN VĂN AN"
    r = detect_hybrid(t, None, gl, om)
    assert [(e.start, e.end, e.type) for e in r.entities] == [(i, i + 13, "HO_TEN")]
    assert FLAG_DONG_THUAN in r.entities[0].flags and r.suspects == []
    kq, _ = run(t, [mk(t, "NGUYỄN VĂN AN", "HO_TEN", G, 0.35, ("duoi_nguong",)), Entity(i + 1, i + 13, "HO_TEN", t[i + 1:i + 13], 0.9, O)])
    assert kq[0].tieu_chi_ranh_gioi == 3 and kq[0].entity.source == G


@pytest.mark.parametrize("prefix, expected", [("Công ty ", "TO_CHUC"), ("Ông ", "HO_TEN"), ("Họ và tên: ", "HO_TEN"), ("Đơn vị: ", "TO_CHUC")])
def test_case3_same_span_different_type_decided_by_field_label(prefix, expected):
    t = f"Hôm nay {prefix}Sao Mai ký tên."
    ents = [mk(t, "Sao Mai", "TO_CHUC", G, 0.8), mk(t, "Sao Mai", "HO_TEN", O, 0.9)]
    kq, (auto, sus) = run(t, ents)
    assert [(k.entity.type, k.tieu_chi_ranh_gioi, k.tieu_chi_loai) for k in kq] == [(expected, 2, 4)]
    assert len(auto) == 1 and sus == [] and FLAG_DONG_THUAN in auto[0].flags   # cùng chỗ khác loại: vẫn đồng thuận


def test_case3_without_field_label_prefers_source_of_type_then_conflict():
    t = "Hôm nay Sao Mai ký tên."
    kq, _ = run(t, [mk(t, "Sao Mai", "TO_CHUC", G), mk(t, "Sao Mai", "HO_TEN", O)])
    assert kq[0].entity.type == "TO_CHUC" and kq[0].tieu_chi_loai == 5      # cả hai thuộc nguồn GLiNER ưu tiên? chỉ TO_CHUC
    kq, (auto, _) = run(t, [mk(t, "Sao Mai", "TO_CHUC", O), mk(t, "Sao Mai", "HO_TEN", G, flags=("duoi_nguong",))])
    assert kq[0].tieu_chi_loai == 5 and kq[0].entity.type == "HO_TEN"
    kq, (auto, _) = run(t, [mk(t, "Sao Mai", "TO_CHUC", O), mk(t, "Sao Mai", "HO_TEN", O)])
    assert kq[0].tieu_chi_loai == 6 and FLAG_XUNG_DOT in kq[0].entity.flags


def test_case4_address_swallowing_tax_id_is_cut():
    base = "01001091" + "0"
    check = next(c for c in "0123456789" if validators.is_valid_mst(base + c))
    mst = base + check
    t = f"Liên hệ 12 Lê Lợi, Quận 1 MST {mst} hết."
    i = t.index("12")
    probs = {"B-STREET": 0.9}
    om = FakeSpans([(i + m.start(), i + m.end(), probs) for m in re.finditer(r"\S+", t[i:t.index(" hết")])])
    r = detect_hybrid(t, None, None, om)
    assert any(e.type == "MST" and e.text == mst for e in r.entities)
    m0 = t.index(mst)
    overlaps = lambda a, b: a < m0 + len(mst) and m0 < b   # noqa: E731
    assert all(not overlaps(e.start, e.end) for e in r.entities if e.type != "MST")
    assert r.suspects and all(not overlaps(s.start, s.end) for s in r.suspects)   # địa chỉ OpenMed đã bị cắt khỏi MST
    assert r.suspects[0].type == "DIA_CHI" and r.suspects[0].source == "openmed"


# --- Thứ tự tiêu chí ---

def test_criterion1_beats_criterion2():
    t = "Gọi 0912345678 nhé"
    rule = mk(t, "0912345678", "SDT", R, 1.0)
    wide_g = mk(t, "Gọi 0912345678", "HO_TEN", G, 0.9)
    wide_o = mk(t, "Gọi 0912345678", "HO_TEN", O, 0.9)
    kq, (auto, sus) = run(t, [rule, wide_g, wide_o])
    assert [(k.entity.text, k.tieu_chi_ranh_gioi) for k in kq if not k.phan_thua] == [("0912345678", 1)]
    assert [e.text for e in auto] == ["0912345678"]
    assert [s.text for s in sus] == ["Gọi 0912345678"]   # phần thừa "Gọi" của ứng viên mô hình bị loại: chỉ để duyệt


def test_criterion2_beats_criterion3():
    t = "Ký bởi aNGUYỄN VĂN AN."
    agreed_g = mk(t, "NGUYỄN VĂN AN", "HO_TEN", G, 0.9)
    agreed_o = mk(t, "NGUYỄN VĂN AN", "HO_TEN", O, 0.9)
    clean = mk(t, "aNGUYỄN VĂN AN", "HO_TEN", G, 0.9)
    kq, _ = run(t, [agreed_g, agreed_o, clean])
    assert (kq[0].entity.text, kq[0].tieu_chi_ranh_gioi) == ("NGUYỄN VĂN AN", 2)


def test_criterion3_beats_criterion5():
    t = "Ký bởi NGUYỄN VĂN AN."
    i = t.index("NGUYỄN")
    g = Entity(i + 1, i + 13, "HO_TEN", t[i + 1:i + 13], 0.9, G)      # GLiNER (nguồn ưu tiên) nhưng mất chữ đầu
    o = Entity(i, i + 13, "HO_TEN", t[i:i + 13], 0.9, O)
    kq, _ = run(t, [g, o])
    assert (kq[0].entity.source, kq[0].tieu_chi_ranh_gioi) == (O, 3)


def test_criterion5_beats_criterion6_and_criterion6_unions_with_conflict_flag():
    t = "Ký bởi Trần Thị Mai Lan tại đây"
    g = mk(t, "Trần Thị Mai", "HO_TEN", G, 0.9)
    o = mk(t, "Thị Mai Lan", "HO_TEN", O, 0.9)
    kq, _ = run(t, [g, o])
    assert (kq[0].entity.text, kq[0].tieu_chi_ranh_gioi) == ("Trần Thị Mai", 5)
    g2 = mk(t, "Thị Mai Lan", "HO_TEN", G, 0.9)
    kq, (auto, sus) = run(t, [g, g2])
    assert (kq[0].entity.text, kq[0].tieu_chi_ranh_gioi) == ("Trần Thị Mai Lan", 6)
    assert FLAG_XUNG_DOT in kq[0].entity.flags and len(auto) == 1 and sus == []
    low = [mk(t, "Trần Thị Mai", "HO_TEN", O, 0.9), mk(t, "Thị Mai Lan", "HO_TEN", O, 0.9)]   # không nguồn ưu tiên nào
    kq, (auto, _) = run(t, low)
    assert kq[0].tieu_chi_ranh_gioi == 6 and kq[0].entity.text == "Trần Thị Mai Lan" and len(auto) == 1


def test_remaining_candidates_not_overlapping_the_choice_are_processed():
    t = "Gọi 0912345678 hoặc Trần Thị Mai"
    rule = mk(t, "0912345678", "SDT", R, 1.0)
    name = mk(t, "Trần Thị Mai", "HO_TEN", G, 0.9)
    kq, _ = run(t, [rule, name])
    assert [k.entity.type for k in kq] == ["SDT", "HO_TEN"]


# --- Định tuyến ---

def test_routing_rows():
    t = "Gọi 0912345678 sinh 12/03/1990 là Trần Thị Mai, Lê Văn Bình, Phạm Thị Hoa; mail x@y.vn và 0000000000"
    cases = [
        (mk(t, "0912345678", "SDT", O, 0.9), True),                                # OpenMed SDT hợp lệ -> tự che
        (mk(t, "0000000000", "SDT", O, 0.9), False),                               # sai hình thức -> cần duyệt
        (mk(t, "12/03/1990", "NGAY_SINH", O, 0.9), False),                         # ngày sinh -> cần duyệt
        (mk(t, "Trần Thị Mai", "HO_TEN", O, 0.9), False),                          # OpenMed họ tên một mình
        (mk(t, "Lê Văn Bình", "HO_TEN", G, 0.35, ("duoi_nguong",)), False),        # GLiNER dưới ngưỡng một mình
        (mk(t, "Phạm Thị Hoa", "HO_TEN", G, 0.8), True),                           # GLiNER đạt ngưỡng
        (mk(t, "x@y.vn", "EMAIL", O, 0.9), True),
    ]
    for e, auto_expected in cases:
        _, (auto, sus) = run(t, [e])
        assert (len(auto) == 1 and not sus) == auto_expected, e
        assert (len(sus) == 1 and not auto) == (not auto_expected), e
    _, (_, sus) = run(t, [mk(t, "Trần Thị Mai", "HO_TEN", O, 0.9)])
    assert sus[0] == Suspect(sus[0].start, sus[0].end, "HO_TEN", "Trần Thị Mai", 0.9, "sot", 0.0, (), "openmed")
    _, (_, sus) = run(t, [mk(t, "Lê Văn Bình", "HO_TEN", G, 0.35, ("duoi_nguong",))])
    assert sus[0].source == "gliner"


def test_routing_consensus_below_threshold_with_openmed_is_auto_with_flag():
    t = "Ký bởi Trần Thị Mai."
    _, (auto, sus) = run(t, [mk(t, "Trần Thị Mai", "HO_TEN", G, 0.35, ("duoi_nguong",)), mk(t, "Trần Thị Mai", "HO_TEN", O, 0.9)])
    assert len(auto) == 1 and FLAG_DONG_THUAN in auto[0].flags and not sus


def test_hop_le_only_for_openmed_numeric_types():
    assert hop_le("SDT", "0912345678") and not hop_le("SDT", "0000000000")
    assert hop_le("EMAIL", "an@congty.vn") and not hop_le("EMAIL", "an@")
    assert not hop_le("MST", "0100109106") and not hop_le("CCCD", "012345678901") and not hop_le("HO_TEN", "An")


# --- bao_dam_chua_cu ---

def test_guarantee_contains_old_set():
    t = "aa Trần Thị Mai bb Lê Văn Bình cc"
    old = [mk(t, "Trần Thị Mai", "HO_TEN", G)]
    new_inside = [mk(t, "Thị Mai", "HO_TEN", O)]
    assert bao_dam_chua_cu(t, old, new_inside) == old                                    # phần cũ chứa phần mới: giữ cũ
    new_outside = [mk(t, "Lê Văn Bình", "HO_TEN", O, flags=("dong_thuan",))]
    assert bao_dam_chua_cu(t, old, new_outside) == old + new_outside
    bigger = [mk(t, "aa Trần Thị Mai bb", "DIA_CHI", O, flags=("dong_thuan",))]
    (e,) = bao_dam_chua_cu(t, old, bigger)
    assert (e.start, e.end, e.type, e.flags) == (0, 18, "DIA_CHI", ("dong_thuan",))      # một phần tử chứa tất cả: giữ nó
    partial = [mk(t, "Mai bb Lê", "HO_TEN", O)]
    (e,) = bao_dam_chua_cu(t, old, partial)
    assert e.text == "Trần Thị Mai bb Lê" and e.type == "HO_TEN" and e.source == G and FLAG_XUNG_DOT in e.flags
    same = [mk(t, "Trần Thị Mai", "TO_CHUC", O, flags=("dong_thuan",))]
    (e,) = bao_dam_chua_cu(t, old, same)
    assert e.type == "HO_TEN" and e.flags == ("dong_thuan",)                             # trùng khoảng: giữ loại cũ, hợp cờ


# --- Bất biến: tự che mới chứa tự che cũ ---

def _chars(entities):
    return {i for e in entities for i in range(e.start, e.end)}


FIRST = ["Nguyễn", "Trần", "Lê", "Phạm", "Hoàng"]
MID = ["Văn", "Thị", "Minh", "Quốc", "Ngọc"]
LAST = ["An", "Mai", "Bình", "Hoa", "Khoa"]
FILL = ["ký", "với", "đại", "diện", "công", "ty", "tại", "hợp", "đồng", "số", "gọi", "email", "địa", "chỉ", "hôm", "nay"]


def _sentence(rng: random.Random) -> str:
    parts = []
    for _ in range(rng.randint(4, 9)):
        k = rng.random()
        if k < 0.25:
            parts.append(" ".join([rng.choice(FIRST), rng.choice(MID), rng.choice(LAST)]))
        elif k < 0.35:
            parts.append("09" + "".join(str(rng.randint(0, 9)) for _ in range(8)))
        elif k < 0.42:
            parts.append(f"an{rng.randint(1, 99)}@congty.vn")
        elif k < 0.50:
            parts.append(f"Công ty TNHH {rng.choice(LAST)} {rng.choice(LAST)}")
        elif k < 0.56:
            parts.append(f"{rng.randint(1, 99)} {rng.choice(LAST)} {rng.choice(LAST)}, Quận {rng.randint(1, 9)}")
        else:
            parts.append(rng.choice(FILL))
    return " ".join(parts) + "."


def _models(rng: random.Random, text: str, with_below: bool, prompts=("person name", "organization", "address")):
    """GLiNER giả không chồng lấn (như flat_ner) và OpenMed giả ngẫu nhiên."""
    words = [(m.start(), m.end()) for m in re.finditer(r"\S+", text)]
    phrases: dict[str, tuple[str, float]] = {}
    i = 0
    while i < len(words):
        n = rng.randint(1, 4)
        if rng.random() < 0.35 and i + n <= len(words):
            piece = text[words[i][0]:words[i + n - 1][1]].strip(".,")
            low, high = (0.31, 0.44) if with_below else (0.0, 0.0)
            score = rng.choice([0.55, 0.7, 0.9] + ([rng.uniform(low, high)] if with_below else []))
            phrases.setdefault(piece, (rng.choice(prompts), score))
            i += n
        else:
            i += 1
    table: dict[str, dict[str, float]] = {}
    for a, b in words:
        w = text[a:b]
        if rng.random() < 0.4:
            kind = rng.choice(["FIRSTNAME", "LASTNAME", "STREET", "ORGANIZATION", "DATEOFBIRTH", "PHONE"])
            table[w] = {f"B-{kind}": rng.uniform(0.5, 0.95), "O": 0.05}
    return FakeNer(phrases), FakeWords(table)


def test_new_auto_set_contains_old_auto_set_on_random_sentences():
    rng = random.Random(20261211)
    extra = 0
    for n in range(240):
        text = _sentence(rng)
        gl, om = _models(rng, text, with_below=True)
        old = detect(text, None, gl)
        res = detect_hybrid(text, None, gl, om)
        assert isinstance(res, HybridResult)
        assert _chars(old) <= _chars(res.entities), text
        ents = sorted(res.entities, key=lambda e: e.start)
        assert all(a.end <= b.start for a, b in zip(ents, ents[1:])), text
        assert all(len(re.sub(r"[\W_]+", "", "".join(text[i] for i in range(s.start, s.end) if i not in _chars(res.entities)))) >= 2
                   for s in res.suspects), text
        assert all(s.reason == ("sot" if s.covered == 0 else "che_mot_phan") for s in res.suspects)
        extra += len(_chars(res.entities) - _chars(old))
    assert extra > 0   # kiến trúc lai có che thêm thật, bài kiểm tra không rỗng


def test_without_second_and_below_threshold_candidates_auto_set_equals_detect():
    rng = random.Random(7)
    for n in range(240):
        text = _sentence(rng)
        # Không dùng nhãn địa chỉ: nối/mở rộng địa chỉ có thể làm một khoảng GLiNER đè lên khoảng GLiNER khác (khi đó
        # kiến trúc lai che hợp hai khoảng, tức là CHỨA nhưng không bằng detect()), xem báo cáo CK07cd
        gl, _ = _models(rng, text, with_below=False, prompts=("person name", "organization"))
        old = detect(text, None, gl)
        res = detect_hybrid(text, None, gl, None)
        assert _chars(res.entities) == _chars(old), text
        # Mô hình đạt ngưỡng bị khoảng luật loại một phần: nay còn lại thành "cần duyệt" (phần thừa), luồng cũ bỏ hẳn
        assert all(s.reason == "che_mot_phan" and s.source == "gliner" for s in res.suspects), text


def test_detect_hybrid_without_any_model_equals_detect_and_exclude_is_respected():
    text = "Liên hệ 0912345678 hoặc an@congty.vn, đại diện Công ty TNHH Sao Mai."
    assert _chars(detect_hybrid(text).entities) == _chars(detect(text))
    policy = {"exclude": ["an@congty.vn"]}
    assert detect_hybrid(text, policy).entities == detect(text, policy)


# --- Lần sửa 2: đồng thuận theo từng khoảng, phần thừa, nhãn không dấu, không mất ứng viên ---

def test_consensus_does_not_bridge_through_a_cluster():
    t = "Ký với Trần Văn An,12 Lê Lợi Quận 1 Hồ Chí Minh."
    name = mk(t, "Trần Văn An", "HO_TEN", G, 0.35, ("duoi_nguong",))
    j = t.index("An,")
    addr = Entity(j, t.index("."), "DIA_CHI", t[j:t.index(".")], 0.9, O)       # chạm tên đúng 2 ký tự
    kq, (auto, sus) = run(t, [name, addr])
    assert auto == [] and FLAG_DONG_THUAN not in kq[0].entity.flags
    assert sorted((s.type, s.text) for s in sus) == [("DIA_CHI", addr.text), ("HO_TEN", "Trần Văn An")]
    assert next(s for s in sus if s.type == "DIA_CHI").source == "openmed"


def test_consensus_needs_half_of_the_shorter_span():
    t = "Ký với Trần Thị Mai Lan ở đây"
    g = mk(t, "Trần Thị Mai", "HO_TEN", G, 0.35, ("duoi_nguong",))
    near = Entity(t.index("Thị"), t.index("Lan") + 3, "HO_TEN", "Thị Mai Lan", 0.9, O)   # giao "Thị Mai" = 7/11 >= 50%
    kq, (auto, _) = run(t, [g, near])
    assert FLAG_DONG_THUAN in kq[0].entity.flags and len(auto) == 1
    far = Entity(t.index("Mai"), t.index("Lan") + 3, "HO_TEN", "Mai Lan", 0.9, O)         # giao "Mai" = 3/7 < 50%
    kq, (auto, sus) = run(t, [g, far])
    assert auto == [] and all(FLAG_DONG_THUAN not in k.entity.flags for k in kq)


def test_leftover_of_openmed_address_after_name_is_chosen_becomes_partial_suspect():
    t = "Gặp ông ở 12 Lê Lợi, Quận 1 sáng nay."
    i = t.index("12")
    probs = {"B-STREET": 0.9}
    om = FakeSpans([(i + m.start(), i + m.end(), probs) for m in re.finditer(r"\S+", t[i:t.index(" sáng")])])
    gl = FakeNer({"Lê Lợi": ("person name", 0.8)})
    r = detect_hybrid(t, None, gl, om)
    assert [e.text for e in r.entities] == ["Lê Lợi"]
    (s,) = r.suspects
    assert (s.type, s.text, s.reason, s.source) == ("DIA_CHI", "12 Lê Lợi, Quận 1", "che_mot_phan", "openmed")
    assert 0 < s.covered < 1


def test_dropped_rule_candidate_is_not_emitted_and_leftover_is_emitted_once():
    t = "Công ty TNHH Sao Mai tại số 12 Lê Lợi"
    a = mk(t, "Công ty TNHH Sao", "TO_CHUC", R, 1.0)
    b = mk(t, "TNHH Sao Mai tại số", "TO_CHUC", R, 1.0)
    kq, (auto, sus) = run(t, [a, b])
    assert [e.text for e in auto] == ["TNHH Sao Mai tại số"] and sus == []    # ứng viên luật bị loại: không phát
    # Một ứng viên bị hai khoảng đã chọn cắt: chỉ phát một lần
    wide = Entity(0, len(t), "DIA_CHI", t, 0.9, O)
    r1 = mk(t, "Công ty", "TO_CHUC", R, 1.0)
    r2 = mk(t, "Lê Lợi", "DIA_CHI", R, 1.0)
    kq, (auto, sus) = run(t, [r1, r2, wide])
    assert [e.text for e in auto] == ["Công ty", "Lê Lợi"] and [s.text for s in sus] == [t]


@pytest.mark.parametrize("prefix, other, expected", [
    ("Dia chi: ", ("HO_TEN", "DIA_CHI"), "DIA_CHI"),
    ("Tru so ", ("TO_CHUC", "DIA_CHI"), "DIA_CHI"),
    ("Ong ", ("TO_CHUC", "HO_TEN"), "HO_TEN"),
    ("Ho va ten: ", ("DIA_CHI", "HO_TEN"), "HO_TEN"),
    ("Cong ty ", ("HO_TEN", "TO_CHUC"), "TO_CHUC"),
    ("Don vi: ", ("HO_TEN", "TO_CHUC"), "TO_CHUC"),
])
def test_unaccented_field_label_decides_type(prefix, other, expected):
    t = f"Hom nay {prefix}Sao Mai ky ten."
    kq, _ = run(t, [mk(t, "Sao Mai", other[0], G), mk(t, "Sao Mai", other[1], O)])
    assert (kq[0].entity.type, kq[0].tieu_chi_loai) == (expected, 4)


def test_unaccented_ba_is_not_a_field_label():
    t = "Hom nay ba Sao Mai ky ten."
    kq, _ = run(t, [mk(t, "Sao Mai", "HO_TEN", O), mk(t, "Sao Mai", "TO_CHUC", O)])
    assert kq[0].tieu_chi_loai == 6   # không có nhãn trường, không có nguồn ưu tiên: xung đột


def test_no_model_candidate_is_lost_entirely():
    from viguard_engine.ner import gliner_candidates, labels_from_policy
    from viguard_engine.second_detector import openmed_candidates

    rng = random.Random(99)
    checked = 0
    for n in range(240):
        text = _sentence(rng)
        gl, om = _models(rng, text, with_below=True)
        res = detect_hybrid(text, None, gl, om)
        seen = _chars(res.entities) | {i for s in res.suspects for i in range(s.start, s.end)}
        cands = gliner_candidates(text, gl, labels_from_policy({}), floor=0.30) + openmed_candidates(text, om)
        for c in cands:
            if c.type in ("NGAY_SINH", "DINH_DANH"):
                continue
            lost = "".join(text[i] if i not in seen else " " for i in range(c.start, c.end))
            # Từ nhãn trường ("email", "số", "ĐT"...) bị _carve_identifiers bỏ chủ ý khi tách số ra khỏi thực thể chữ
            rest = " ".join(w for w in lost.split() if w.casefold().strip(".") not in _FIELD_WORDS)
            assert sum(ch.isalnum() for ch in rest) < 2, (text, c)
            checked += 1
    assert checked > 200


# --- Lần sửa 3: Suspect không chồng lên nhau ---

def test_overlapping_leftovers_merge_into_one_suspect():
    t = "Gặp ông ở 12 Lê Lợi, Quận 1 Hà Nội sáng nay."
    i = t.index("12")
    probs = {"B-STREET": 0.9}
    # Hai ứng viên OpenMed chồng nhau ("12 Lê Lợi, Quận 1" và "Quận 1 Hà Nội"), tên GLiNER "Lê Lợi" được chọn
    om = FakeSpans([(i, i + 2, probs), (i + 3, i + 5, probs), (i + 6, i + 9, probs), (i + 11, i + 15, probs),
                    (i + 16, i + 17, probs), (i + 18, i + 24, probs)])
    gl = FakeNer({"Lê Lợi": ("person name", 0.8)})
    r = detect_hybrid(t, None, gl, om)
    assert [e.text for e in r.entities] == ["Lê Lợi"]
    assert r.suspects
    ordered = sorted(r.suspects, key=lambda s: s.start)
    assert all(a.end <= b.start for a, b in zip(ordered, ordered[1:]))


def test_merge_suspects_unions_spans_and_keeps_longest_type_and_best_score():
    from viguard_engine.detect import _merge_suspects

    t = "aa Trần Thị Mai Lan bb Hà Nội cc"
    a = Suspect(3, 15, "HO_TEN", t[3:15], 0.6, "sot", 0.0, ("B-FIRSTNAME",), "gliner")
    b = Suspect(7, 20, "DIA_CHI", t[7:20], 0.9, "sot", 0.0, ("B-STREET",), "openmed")
    c = Suspect(24, 30, "DIA_CHI", t[24:30], 0.5, "sot", 0.0, (), "openmed")
    out = _merge_suspects(t, [c, a, b])
    assert out[1] == c
    m = out[0]
    assert (m.start, m.end, m.text) == (3, 20, t[3:20])
    assert (m.type, m.source, m.score) == ("DIA_CHI", "openmed", 0.9)       # dài nhất là b (13 so với 12)
    assert m.source_labels == ("B-FIRSTNAME", "B-STREET")
    tie = _merge_suspects(t, [Suspect(3, 10, "HO_TEN", t[3:10], 0.4, "sot", 0.0, (), "gliner"),
                              Suspect(6, 13, "TO_CHUC", t[6:13], 0.7, "sot", 0.0, (), "openmed")])
    assert (tie[0].type, tie[0].source, tie[0].score) == ("TO_CHUC", "openmed", 0.7)   # hòa độ dài: điểm cao hơn


def test_suspects_never_overlap_each_other_on_random_sentences():
    rng = random.Random(31)
    multi = 0
    for n in range(240):
        text = _sentence(rng)
        gl, om = _models(rng, text, with_below=True)
        res = detect_hybrid(text, None, gl, om)
        sus = sorted(res.suspects, key=lambda s: s.start)
        assert all(a.end <= b.start for a, b in zip(sus, sus[1:])), text
        assert all(s.text == text[s.start:s.end] for s in sus)
        assert all(s.reason == ("sot" if s.covered == 0 else "che_mot_phan") for s in sus)
        multi += len(sus) > 1
    assert multi > 0
