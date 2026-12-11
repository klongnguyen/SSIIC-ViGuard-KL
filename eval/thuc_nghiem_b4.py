"""Bảng 4 (Đóng góp từng thành phần): tắt lần lượt từng thành phần khỏi H′ rồi so với H′ đầy đủ chạy trong cùng notebook.

Văn bản và đáp án lấy từ gói dự đoán của Bảng 1 (`B1-Hp_du-doan_PRIVATE.zip` + manifest; thêm B1-D để kiểm K02), kiểm bằng đúng hàm của
Bảng 2, 7 trước khi chạy. Không sửa engine: mỗi phép tắt là một công tắc chính sách có sẵn hoặc một phép thay tạm thuộc tính module trong
khối `with` (thuc_nghiem_thay_tam.ThayTam), luôn được trả lại. Mô hình (GLiNER, OpenMed) chạy trên GPU như Bảng 1 và được bọc một lớp
nhớ đệm ở mức lời gọi mô hình thô, nên mọi bản tắt dùng chung một lần chạy mô hình cho mỗi tài liệu; xử lý sau mô hình vẫn chạy lại.

Cách đo: đóng góp của thành phần k = chuyển đổi (H′ không có k → H′ đầy đủ) của Bảng 6 (`chuyen_doi`). Tắt từng cái một nên các đóng
góp KHÔNG cộng dồn được (các thành phần chồng nhau). Không có kiểm định thống kê.

Dùng:
    python eval/thuc_nghiem_b4.py kiem --settings s.json     kiểm nguồn
    python eval/thuc_nghiem_b4.py tinh --settings s.json     kiểm, chạy mô hình + các bản tắt, chấm, ghi tệp, zip
Tệp công khai chỉ có mã ẩn danh (T01, N1, F01), vị trí, loại, điểm, nguồn, cờ; chữ chỉ ở `B4_bang-chung_<RUN_ID>_PRIVATE.csv`.
Mô-đun này chỉ nạp engine khi chạy (import được bằng Python của kernel Colab, chỉ thư viện chuẩn).
"""
from __future__ import annotations

import argparse
import copy
import dataclasses
import json
import platform
import sys
import traceback
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT / "eval"))

import thuc_nghiem as tn  # noqa: E402
import thuc_nghiem_b2_b7 as tb  # noqa: E402
import thuc_nghiem_b5_b6_b8 as t5  # noqa: E402
from benchmark_session import write_json  # noqa: E402
from benchmark_stats import aggregate, counts, scores  # noqa: E402
from thuc_nghiem_thay_tam import ThayTam, module_engine  # noqa: E402

KiemTraLoi = tb.KiemTraLoi
BANG = 4
MA_NGUON = ("D", "Hp")                          # D để kiểm K02 = D; Hp là văn bản, đáp án và mốc H′ đầy đủ
KY_HIEU_KHONG_AP_DUNG = tn.KY_HIEU_KHONG_AP_DUNG

# Cột "ma" trong tên tệp; thứ tự bảng tổng hợp: mỗi dòng chính, kèm dòng phụ ngay sau.
THU_TU_K = ("K01", "K02", "K03", "K04", "K05", "K06", "K07", "K08", "K09", "K10")
KHONG_AP_DUNG = {
    "K03": "N/A: Presidio chỉ nằm trong cấu hình I (OpenMed + GLiNER + Presidio + Luật), I chờ trưởng nhóm chốt; H′ không có Presidio "
           "nên không có gì để tắt.",
    "K09": "N/A: chính sách phòng ban rỗng (POLICY = {}) và bộ dữ liệu không có nhãn bí mật tùy biến (support 0); không có gì để tắt.",
}

# Phép tắt: mã → (thành phần, mã cha hoặc None, mô tả nguyên văn). Mã cha None là dòng chính.
PHEP_TAT = {
    "K01": ("OpenMed", None,
            "second=None: detect_hybrid không nhận OpenMed (không gọi OpenMed, không có ứng viên OpenMed)."),
    "K02": ("GLiNER", None,
            "model=None: detect_hybrid không nhận GLiNER (không gọi GLiNER, không có ứng viên GLiNER). Kết quả phải đúng bằng B1-D: "
            "kiểm bằng băm dự đoán."),
    "K04": ("Regex", None,
            "viguard_engine.detect._detect_regex trả danh sách rỗng: bỏ luật số định danh có kiểm hợp lệ (email, SĐT, MST, CCCD, CMND, "
            "số thẻ, STK). Không đụng labeled_ids, address, org, names_unaccented (thuộc K08)."),
    "K05": ("Kiểm tra hợp lệ", None,
            "mọi _Rule trong detect._RULES (và detect._LANDLINE_RULES) được thay bằng bản check=None: dãy khớp hình dạng là nhận, "
            "không kiểm chữ số kiểm tra MST, mã tỉnh CCCD, Luhn, đầu số di động... Từ khóa ngữ cảnh giữ nguyên."),
    "K06": ("Lọc ngữ cảnh", None,
            "mọi _Rule trong detect._RULES có needs_context=False (không bắt buộc từ khóa ngữ cảnh) và detect._CTX_NEGATIVE = {} "
            "(bỏ từ khóa phủ định như 'mã đơn hàng'); check hợp lệ giữ nguyên."),
    "K06b": ("Lọc ngữ cảnh", "K06",
             "dòng phụ: ner._is_role luôn trả False (bỏ bộ lọc vai trò/từ chung 'hai bên', 'nhân viên', 'bên A'... của đầu ra GLiNER và "
             "OpenMed; cơ quan nhà nước _PUBLIC_BODY vẫn lọc)."),
    "K07": ("Liên kết tên gọi", None,
            'policy={"link_names": False}: tắt W1 (liên kết tên gọi ngắn như "anh Khoa" với họ tên đầy đủ). Lan che giữ nguyên.'),
    "K07b": ("Liên kết tên gọi", "K07",
             'dòng phụ: policy={"propagate_values": False}: tắt lan che (che mọi lần xuất hiện của giá trị đã nhận). W1 giữ nguyên.'),
    "K07c": ("Liên kết tên gọi", "K07",
             'dòng phụ: policy={"link_names": False, "propagate_values": False}: tắt cả W1 và lan che.'),
    "K08": ("Luật tiếng Việt", None,
            "tắt cùng lúc detect.detect_labeled_ids, detect.detect_labeled_addresses, detect.detect_company_names, "
            "detect.detect_unaccented_names (trả rỗng) và _extend_addresses (trả nguyên đầu vào) ở ner (đường GLiNER) và "
            "second_detector (đường OpenMed, cùng hàm được nhập vào đó)."),
    "K08a": ("Luật tiếng Việt", "K08", "dòng phụ: chỉ detect.detect_labeled_ids trả rỗng (hộ chiếu, BHXH, BHYT, MST theo nhãn trường)."),
    "K08b": ("Luật tiếng Việt", "K08", "dòng phụ: chỉ detect.detect_labeled_addresses trả rỗng (địa chỉ sau nhãn)."),
    "K08c": ("Luật tiếng Việt", "K08", "dòng phụ: chỉ detect.detect_company_names trả rỗng (tên doanh nghiệp theo loại hình pháp lý)."),
    "K08d": ("Luật tiếng Việt", "K08", "dòng phụ: chỉ detect.detect_unaccented_names trả rỗng (W2, họ tên không dấu)."),
    "K08e": ("Luật tiếng Việt", "K08",
             "dòng phụ: chỉ _extend_addresses trả nguyên đầu vào (nối và mở rộng địa chỉ) ở ner và second_detector."),
    "K10": ("Xử lý xung đột", None,
            "thay toàn bộ 'tách số định danh + gom + bộ luật chọn + định tuyến' bằng hợp mọi ứng viên tự che được của ba nguồn "
            "(luật; GLiNER đạt ngưỡng nhãn; OpenMed ≥ 0,5, trừ loại NGAY_SINH, DINH_DANH vì ViGuard chưa có loại che này), chồng lấn giữ "
            "đoạn dài hơn rồi điểm cao hơn (bo_chong_lan), mọi thứ tự che, không có chỗ cần duyệt. W1 và lan che giữ nguyên. Cũng bỏ "
            "bước bảo đảm chứa phần tự che cũ (dinh_tuyen.bao_dam_chua_cu), vì bước đó là một phần xử lý xung đột. K10 đo chung bộ luật "
            "chọn và định tuyến, không tách từng phần."),
    "K10b": ("Xử lý xung đột", "K10",
             "dòng phụ: như K10 nhưng giải chồng lấn bằng detect._resolve_overlaps của luồng cũ (ưu tiên nguồn luật, có tách số định "
             "danh) thay vì bo_chong_lan."),
}
THU_TU_PHEP = ("K01", "K02", "K04", "K05", "K06", "K06b", "K07", "K07b", "K07c", "K08", "K08a", "K08b", "K08c", "K08d", "K08e",
               "K10", "K10b")
assert set(THU_TU_PHEP) == set(PHEP_TAT)

DINH_NGHIA_B4 = {
    "cach_do": ("Tắt lần lượt từng thành phần khỏi H′ ('H′ không có k') rồi so với H′ đầy đủ chạy trong cùng notebook, bằng đúng "
                "chuyen_doi (H′ không có k → H′ đầy đủ) của Bảng 6. Đóng góp của k là phần H′ đầy đủ khác bản tắt k."),
    "cot": ("TP thêm = ADD (đáp án MISS hoặc N/S ở bản tắt, OK ở H′); Sửa đúng = CORRECT (PART hoặc LABEL → OK); TP loại nhầm = REMOVE "
            "(OK ở bản tắt, không OK ở H′); FP loại = FP_GIAM (dự đoán thừa của bản tắt, H′ không còn); FP thêm = FP_TANG (H′ có mà bản "
            "tắt không). ΔF2, Δ lộ hoàn toàn, Δ che kín, Δ che thừa, Δ chỗ cần duyệt/tài liệu = H′ đầy đủ − bản tắt k."),
    "khong_cong_don": ("Tắt từng cái một nên các đóng góp KHÔNG cộng dồn được (các thành phần chồng nhau): tổng đóng góp của mọi thành "
                       "phần không bằng khác biệt giữa H′ và một hệ thống không có thành phần nào."),
    "chi_so": ("F2 và TP/FP/FN: khớp chặt (đúng đầu, cuối, loại; ghép một-một), loại ngoài 14 mã bị bỏ như Bảng 1. Che kín, lộ hoàn "
               "toàn, che thừa: không xét loại, mọi dự đoán thô, như Bảng 2. Chỗ cần duyệt/tài liệu: số chỗ cần duyệt chia số tài liệu "
               "(K10 không có chỗ cần duyệt: 0). Δ của F2, lộ hoàn toàn, che kín, che thừa là hiệu của các tỉ lệ (thang 0–1), không "
               "phải điểm phần trăm. Không có khoảng tin cậy và không có kiểm định thống kê."),
    "dung_chung_trang_thai": ("Trạng thái N/S của từng đáp án luôn tính theo cấu hình H′ (HO_TRO của Hp) cho mọi bản tắt, để so cùng "
                              "một thước giữa 'trước' và 'sau'; bản tắt không bị coi là 'không hỗ trợ' thêm loại nào."),
    "nho_dem": ("Mọi bản tắt dùng chung một lần chạy GLiNER và OpenMed cho mỗi tài liệu (nhớ đệm ở mức lời gọi mô hình thô, khóa theo "
                "đối số); mọi xử lý sau mô hình chạy lại dưới từng phép tắt."),
}
GHI_CHU_DU_LIEU = t5.GHI_CHU_DU_LIEU


# --------------------------------------------------------------------------------------- nhớ đệm mô hình

class NhoDemGliner:
    """Bọc GlinerModel: nhớ kết quả `predict` theo (texts, prompts, threshold). Mọi thuộc tính khác đi thẳng tới mô hình gốc."""

    def __init__(self, model):
        self._model = model
        self._nho = {}
        self.so_goi = 0          # số lần mô hình thật được gọi
        self.so_trung = 0        # số lần trả từ nhớ đệm

    def predict(self, texts, prompts, threshold):
        key = (tuple(texts), tuple(prompts), float(threshold))
        if key in self._nho:
            self.so_trung += 1
        else:
            self.so_goi += 1
            self._nho[key] = self._model.predict(texts, prompts, threshold)
        return copy.deepcopy(self._nho[key])

    def __getattr__(self, name):
        return getattr(self.__dict__["_model"], name)


class NhoDemOpenmed:
    """Bọc TokenClassifierModel: nhớ kết quả `predict_words` theo văn bản. `name`, `inside_types`... đi thẳng tới mô hình gốc."""

    def __init__(self, model):
        self._model = model
        self._nho = {}
        self.so_goi = 0
        self.so_trung = 0

    def predict_words(self, text):
        if text in self._nho:
            self.so_trung += 1
        else:
            self.so_goi += 1
            self._nho[text] = self._model.predict_words(text)
        return list(self._nho[text])

    def __getattr__(self, name):
        return getattr(self.__dict__["_model"], name)


# --------------------------------------------------------------------------------------- các phép tắt

@dataclasses.dataclass
class KeHoach:
    """Một phép tắt: có đưa GLiNER/OpenMed vào không, phần chính sách thêm vào, và danh sách phép thay tạm (cho ThayTam)."""

    gliner: bool = True
    openmed: bool = True
    policy: dict = dataclasses.field(default_factory=dict)
    thay: list = dataclasses.field(default_factory=list)


def _tra_rong(*_args, **_kwargs):
    return []


def _thay_ham_rong(module, ten):
    return (module, ten, lambda goc: _tra_rong)


def _nhan_nguyen(text, entities):
    return entities


def _thay_noi_dia_chi():
    return [(module_engine("ner"), "_extend_addresses", lambda goc: _nhan_nguyen),
            (module_engine("second_detector"), "_extend_addresses", lambda goc: _nhan_nguyen)]


def _thay_k10(giai_chong_lan):
    """K10: gom mọi ứng viên tự che được của ba nguồn rồi giải chồng lấn đơn giản; không gom/chọn/định tuyến, không chỗ cần duyệt.

    Ba hàm nguồn được bọc để GHI LẠI kết quả (không đổi); `fusion.gom_cum` trả rỗng nên bộ luật chọn không có gì để chọn;
    `dinh_tuyen.dinh_tuyen` trả (phần tự che mới, []); `dinh_tuyen.bao_dam_chua_cu` trả phần mới. detect_hybrid tự nhập các hàm này
    từ module ở mỗi lần gọi, nên phép thay thuộc tính module có tác dụng. Trạng thái ghi nằm trong closure, tạo mới cho mỗi tài liệu.
    """
    detect, ner, second = module_engine("detect"), module_engine("ner"), module_engine("second_detector")
    fusion, dt = module_engine("fusion"), module_engine("dinh_tuyen")
    st = {"luat": [], "gliner": [], "openmed": [], "exclude": []}

    def boc_luat(goc):
        def ham(text, policy):
            out = goc(text, policy)
            st["luat"], st["exclude"] = list(out), list(policy.get("exclude") or [])
            return out
        return ham

    def boc_nguon(khoa):
        def tao(goc):
            def ham(*args, **kwargs):
                out = goc(*args, **kwargs)
                st[khoa] = list(out)
                return out
            return ham
        return tao

    def dinh_tuyen_moi(text, ket_qua):
        co_gia_tri = detect._drop_excluded
        ung_vien = (co_gia_tri(st["luat"], st["exclude"])
                    + co_gia_tri([e for e in st["gliner"] if not e.flags], st["exclude"])
                    + co_gia_tri([e for e in st["openmed"] if e.type not in fusion.LOAI_GOI_Y], st["exclude"]))
        if giai_chong_lan == "resolve_overlaps":
            return detect._resolve_overlaps(text, ung_vien), []
        cho = [{"start": e.start, "end": e.end, "type": e.type, "score": e.score, "_e": e} for e in ung_vien]
        return [x["_e"] for x in tn.bo_chong_lan(cho)], []

    return [(detect, "_rule_entities", boc_luat), (ner, "gliner_candidates", boc_nguon("gliner")),
            (second, "openmed_candidates", boc_nguon("openmed")), (fusion, "gom_cum", lambda goc: _tra_rong),
            (dt, "dinh_tuyen", lambda goc: dinh_tuyen_moi), (dt, "bao_dam_chua_cu", lambda goc: (lambda text, cu, moi: moi))]


def ke_hoach(ma):
    """Kế hoạch tắt của một mã (K01, K06b...). Không áp dụng được thì ném KeyError/AttributeError, không tự chế cách khác."""
    if ma not in PHEP_TAT:
        raise KeyError(f"Không có phép tắt {ma!r}.")
    if ma == "K01":
        return KeHoach(openmed=False)
    if ma == "K02":
        return KeHoach(gliner=False)
    detect, ner = module_engine("detect"), module_engine("ner")
    if ma == "K04":
        return KeHoach(thay=[_thay_ham_rong(detect, "_detect_regex")])
    if ma == "K05":
        return KeHoach(thay=[(detect, ten, lambda goc: [dataclasses.replace(r, check=None) for r in goc])
                             for ten in ("_RULES", "_LANDLINE_RULES")])
    if ma == "K06":
        return KeHoach(thay=[(detect, "_RULES", lambda goc: [dataclasses.replace(r, needs_context=False) for r in goc]),
                             (detect, "_CTX_NEGATIVE", lambda goc: {})])
    if ma == "K06b":
        return KeHoach(thay=[(ner, "_is_role", lambda goc: (lambda phrase: False))])
    if ma == "K07":
        return KeHoach(policy={"link_names": False})
    if ma == "K07b":
        return KeHoach(policy={"propagate_values": False})
    if ma == "K07c":
        return KeHoach(policy={"link_names": False, "propagate_values": False})
    if ma == "K08":
        return KeHoach(thay=[_thay_ham_rong(detect, ten) for ten in
                             ("detect_labeled_ids", "detect_labeled_addresses", "detect_company_names", "detect_unaccented_names")]
                       + _thay_noi_dia_chi())
    if ma in ("K08a", "K08b", "K08c", "K08d"):
        ten = {"K08a": "detect_labeled_ids", "K08b": "detect_labeled_addresses", "K08c": "detect_company_names",
               "K08d": "detect_unaccented_names"}[ma]
        return KeHoach(thay=[_thay_ham_rong(detect, ten)])
    if ma == "K08e":
        return KeHoach(thay=_thay_noi_dia_chi())
    return KeHoach(thay=_thay_k10("dai_hon" if ma == "K10" else "resolve_overlaps"))


def chay_hp(text, policy, gl, om):
    """Đúng lời gọi của thuc_nghiem.chay_Hp / chay_D, nhưng GLiNER và OpenMed truyền thẳng (None = không có nguồn đó)."""
    from viguard_engine import detect_hybrid

    return detect_hybrid(text, dict(policy or {}), gl, om, candidate_floor=tn.SAN_UNG_VIEN, second_min_score=tn.NGUONG_OPENMED)


def chay_bien_the(ma, text, policy, gl, om):
    """H′ đầy đủ (ma = "Hp") hoặc H′ với phép tắt `ma`. Trả HybridResult. Phép thay luôn được trả lại khi ra khỏi hàm."""
    if ma == "Hp":
        return chay_hp(text, policy, gl, om)
    kh = ke_hoach(ma)
    with ThayTam(kh.thay):
        return chay_hp(text, {**(policy or {}), **kh.policy}, gl if kh.gliner else None, om if kh.openmed else None)


# --------------------------------------------------------------------------------------- chỉ số

def chi_so(records):
    """TP/FP/FN, P, R, F1, F2 (khớp chặt, loại ngoài 14 mã bị bỏ) và che kín, lộ hoàn toàn, che thừa (không xét loại, mọi dự đoán thô)."""
    codes = set(tb.NHAN_14)
    nhan = [{**r, "pred": [p for p in r["pred"] if p["type"] in codes]} for r in records]
    cn = aggregate([counts(r) for r in nhan])
    sn = scores(cn)
    ct = aggregate([counts(r) for r in records])
    st = scores(ct)
    n_cd = sum(len(r.get("suspects", [])) for r in records)
    return {"tp": sn["tp"], "fp": sn["du_doan"] - sn["tp"], "fn": sn["dap_an"] - sn["tp"], "precision": sn["precision"],
            "recall": sn["recall"], "f1": sn["f1"], "f2": sn["f2"], "n_dap_an": ct[2], "che_kin_so": ct[4], "che_kin": st["che_kin"],
            "lo_mot_phan_so": ct[5], "lo_hoan_toan_so": ct[6], "lo_hoan_toan": st["lo_hoan_toan"], "che_thua": st["che_thua"],
            "n_du_doan_tho": sum(len(r["pred"]) for r in records), "n_can_duyet": n_cd,
            "can_duyet_moi_tai_lieu": n_cd / len(records) if records else None}


def _hieu(a, b):
    return None if a is None or b is None else a - b


def chenh(day_du, tat):
    """H′ đầy đủ − bản tắt, cho các chỉ số của chi_so."""
    return {k: _hieu(day_du[k], tat[k]) for k in ("tp", "fp", "fn", "f2", "che_kin", "lo_hoan_toan", "che_thua", "n_can_duyet",
                                                  "can_duyet_moi_tai_lieu", "lo_hoan_toan_so", "che_kin_so")}


def so_voi_bang1(ten, records, nguon_ma, nguon):
    """So kết quả chạy lại (`records`) với dự đoán đã lưu của Bảng 1: băm dự đoán và chênh TP/FP/FN. Không dừng nếu khác."""
    b1 = chi_so(nguon[nguon_ma]["records"])
    nay = chi_so(records)
    hash_b1 = nguon[nguon_ma]["manifest"].get("du_doan_sha256")
    hash_nay = tb.tinh_du_doan_hash(records)
    return {"so_voi": tn.ma_day_du(1, nguon_ma), "khop": hash_nay == hash_b1, "du_doan_sha256": hash_nay, "du_doan_sha256_bang_1": hash_b1,
            "tp_b4": nay["tp"], "fp_b4": nay["fp"], "fn_b4": nay["fn"], "tp_bang_1": b1["tp"], "fp_bang_1": b1["fp"], "fn_bang_1": b1["fn"],
            "chenh_tp": nay["tp"] - b1["tp"], "chenh_fp": nay["fp"] - b1["fp"], "chenh_fn": nay["fn"] - b1["fn"]}


# --------------------------------------------------------------------------------------- chạy và phân tích

def tao_tai_lieu(nguon):
    """Danh sách tài liệu (id, folder, family, text, gold) lấy từ gói dự đoán của B1-Hp, sắp theo id."""
    return [{k: r[k] for k in ("id", "folder", "family", "text", "gold")} for r in sorted(nguon["Hp"]["records"], key=lambda r: r["id"])]


def _ban_ghi(doc, res):
    pred = tn._bam_nhan(res.entities, doc["text"])
    return {**doc, "pred": pred, "pred_tho": pred, "suspects": tn._bam_nghi_ngo(res.suspects, doc["text"])}


def chay_cac_bien_the(docs, policy, gl, om, ma_list, an=None):
    """Chạy H′ đầy đủ và mọi bản tắt trên từng tài liệu. H′ đầy đủ chạy trước để đổ nhớ đệm. Trả {tên: [bản ghi]}."""
    ten_list = ["Hp"] + list(ma_list)
    out = {ten: [] for ten in ten_list}
    for i, doc in enumerate(docs, 1):
        for ten in ten_list:
            out[ten].append(_ban_ghi(doc, chay_bien_the(ten, doc["text"], policy, gl, om)))
        nhan = an["doc_key"][doc["id"]] if an else f"#{i}"
        print(f"[B4] {i}/{len(docs)} {nhan}: {len(ten_list)} bản (H′ và {len(ma_list)} bản tắt)", flush=True)
    return out


def phan_tich_bien_the(records, ten, an):
    """phan_tich_ma của Bảng 5 với HO_TRO của Hp; đổi mã dự đoán chưa ghép `<T>-Hp-p###` thành `<T>-<tên>-p###`."""
    kq = t5.phan_tich_ma(records, "Hp", an)
    if ten != "Hp":
        kq["ma"] = ten
        for f in kq["fp"]:
            f["id"] = f["id"].replace("-Hp-p", f"-{ten}-p", 1)
        for d in kq["dap_an"]:
            if d["du_doan"] and d["du_doan"]["id"]:
                d["du_doan"]["id"] = d["du_doan"]["id"].replace("-Hp-p", f"-{ten}-p", 1)
    return kq


def kiem_khoa_engine(nguon, khoa=None):
    """Khóa engine hiện tại phải KHỚP và bằng khóa ghi trong manifest Bảng 1 (cùng mã engine như lúc đo Bảng 1)."""
    khoa = khoa or tn._khoa_engine()
    tong_b1 = {(nguon[m]["manifest"].get("khoa_engine") or {}).get("tong") for m in nguon}
    if khoa.get("trang_thai") != "khop":
        raise KiemTraLoi(f"Khóa cấu hình engine hiện tại không khớp ({khoa.get('trang_thai')}); dừng, chưa chạy gì.")
    if tong_b1 != {khoa.get("tong")}:
        raise KiemTraLoi("Khóa engine hiện tại khác khóa trong manifest Bảng 1; dừng, chưa chạy gì.")
    return khoa


def kiem(settings):
    """Đọc nguồn Bảng 1 (D, Hp) và kiểm bằng hàm của Bảng 2, 7. Ghi `kiem_tra_nguon_b4.json`. Trả (nguon, báo cáo)."""
    return tb.kiem({**settings, "bang": BANG, "ma_list": list(MA_NGUON)})


# --------------------------------------------------------------------------------------- ghi kết quả

COT_TONG_HOP = ["Mã", "Thành phần", "Dòng", "Phép tắt", "TP thêm (ADD)", "Sửa đúng (CORRECT)", "TP loại nhầm (REMOVE)",
                "FP loại (FP_GIAM)", "FP thêm (FP_TANG)", "TP H′ đầy đủ", "TP bản tắt", "FP H′ đầy đủ", "FP bản tắt",
                "F2 H′ đầy đủ", "F2 bản tắt", "ΔF2", "Lộ hoàn toàn H′ đầy đủ", "Lộ hoàn toàn bản tắt", "Δ lộ hoàn toàn",
                "Che kín H′ đầy đủ", "Che kín bản tắt", "Δ che kín", "Che thừa H′ đầy đủ", "Che thừa bản tắt", "Δ che thừa",
                "Chỗ cần duyệt/tài liệu H′ đầy đủ", "Chỗ cần duyệt/tài liệu bản tắt", "Δ chỗ cần duyệt/tài liệu",
                "Khớp Bảng 1 (bản tắt)", "Trạng thái"]
COT_CSV_PHU = ["dong_phu"] + t5.COT_B6_CHUYEN


def _s(x):
    return KY_HIEU_KHONG_AP_DUNG if x is None else (x if isinstance(x, int) else f"{x:.6f}")


def dong_tong_hop(ma, day_du, tat, ct, khop_b1):
    ten, cha, mo_ta = PHEP_TAT[ma]
    t, d = ct["tom_tat"], chenh(day_du, tat)
    return [tn.ma_day_du(BANG, ma) if cha is None else f"B4-{ma}", ten, "chính" if cha is None else f"phụ của {cha}", mo_ta,
            t["dap_an"]["ADD"], t["dap_an"]["CORRECT"], t["dap_an"]["REMOVE"], t["fp_giam"], t["fp_tang"],
            day_du["tp"], tat["tp"], day_du["fp"], tat["fp"],
            _s(day_du["f2"]), _s(tat["f2"]), _s(d["f2"]),
            _s(day_du["lo_hoan_toan"]), _s(tat["lo_hoan_toan"]), _s(d["lo_hoan_toan"]),
            _s(day_du["che_kin"]), _s(tat["che_kin"]), _s(d["che_kin"]),
            _s(day_du["che_thua"]), _s(tat["che_thua"]), _s(d["che_thua"]),
            _s(day_du["can_duyet_moi_tai_lieu"]), _s(tat["can_duyet_moi_tai_lieu"]), _s(d["can_duyet_moi_tai_lieu"]),
            {True: "có", False: "không", None: "—"}[khop_b1], "đã đo"]


def dong_khong_ap_dung(ma):
    ten = PHEP_TAT[ma][0] if ma in PHEP_TAT else tn.mo_ta(BANG, ma)
    return [tn.ma_day_du(BANG, ma), ten, "chính", KHONG_AP_DUNG[ma]] + [KY_HIEU_KHONG_AP_DUNG] * (len(COT_TONG_HOP) - 5) \
        + [KY_HIEU_KHONG_AP_DUNG]


def _gom_ket_qua(settings, nguon, kiem_bc, day_du, kq, khop, ket, khop_b1, an, nho_dem):
    """Ghi tệp từng thành phần chính (JSON, CSV dài, CSV dòng phụ, manifest). Trả [(mã, đường dẫn thư mục)]."""
    bang = BANG
    ghi = []
    for ma in THU_TU_K:
        if ma in KHONG_AP_DUNG:
            continue
        ten, _, mo_ta = PHEP_TAT[ma]
        phu = [p for p in THU_TU_PHEP if PHEP_TAT[p][1] == ma]
        ct = ket[ma]["ct"]
        dong_phu = [{"ma": f"B4-{p}", "thanh_phan": PHEP_TAT[p][0], "phep_tat": PHEP_TAT[p][2], "chi_so_ban_tat": ket[p]["chi_so"],
                     "chenh_day_du_tru_ban_tat": chenh(day_du, ket[p]["chi_so"]), **ket[p]["ct"]["tom_tat"],
                     "kiem_khop": khop[p]} for p in phu]
        ket_qua = {"schema": 1, "ma": tn.ma_day_du(bang, ma), "phuong_an": tn.mo_ta(bang, ma), "bang": bang,
                   "run_id": settings.get("run_id", tb.RUN_ID_NGUON), "nguon_run_id": settings.get("nguon_run_id", tb.RUN_ID_NGUON),
                   "phep_tat": mo_ta, "dinh_nghia": DINH_NGHIA_B4, "n_tai_lieu": len(an["doc_key"]),
                   "n_dap_an": len(ct["dap_an"]), "chi_so_day_du": day_du, "chi_so_ban_tat": ket[ma]["chi_so"],
                   "chenh_day_du_tru_ban_tat": chenh(day_du, ket[ma]["chi_so"]), **ct["tom_tat"],
                   "khop_bang_1": khop_b1.get(ma), "kiem_khop": {"ban_tat": khop[ma], "day_du": khop["Hp"]},
                   "dong_phu": dong_phu, "ghi_chu": GHI_CHU_DU_LIEU}
        manifest = t5._manifest(settings, nguon, kiem_bc, bang, ma, list(MA_NGUON), {"ban_tat": khop[ma], "day_du": khop["Hp"]}, {
            "phep_tat": {ma: mo_ta, **{p: PHEP_TAT[p][2] for p in phu}}, "dinh_nghia_chi_so": DINH_NGHIA_B4, "khop_bang_1": khop_b1,
            "nho_dem_mo_hinh": nho_dem, "thiet_bi": {"python": platform.python_version(), "he_dieu_hanh": platform.system(),
                                                     "dung_mo_hinh": True, "dung_gpu": settings.get("device") == "cuda",
                                                     "gpu": tn._gpu(), "device_khai_bao": settings.get("device"),
                                                     "thu_vien": tn._goi_thu_vien()}})
        out = tb._ghi_ma(settings, bang, ma, ket_qua, t5.COT_B6_CHUYEN, t5.dong_b6_chuyen(ct), manifest)
        if phu:
            rows = [[f"B4-{p}"] + r for p in phu for r in t5.dong_b6_chuyen(ket[p]["ct"])]
            tn._ghi_csv(out / tn.ten_tep(bang, ma, "_dong-phu.csv"), COT_CSV_PHU, rows)
        t = ct["tom_tat"]
        print(f"{tn.ma_day_du(bang, ma)} · {ten}: TP thêm {t['dap_an']['ADD']}, sửa đúng {t['dap_an']['CORRECT']}, TP loại nhầm "
              f"{t['dap_an']['REMOVE']}, FP loại {t['fp_giam']}, FP thêm {t['fp_tang']}; ΔF2 {_s(chenh(day_du, ket[ma]['chi_so'])['f2'])}"
              + (f"; dòng phụ {', '.join(phu)}" if phu else ""), flush=True)
        ghi.append((ma, out))
    return ghi


def tong_hop_b4(settings, day_du, ket, khop_b1, khop, nguon_ket_qua):
    run_id = settings.get("run_id", tb.RUN_ID_NGUON)
    folder = tn.thu_muc_tong_hop(settings["run_dir"], BANG)
    folder.mkdir(parents=True, exist_ok=True)
    rows, dong = [], []
    for ma in THU_TU_K:
        if ma in KHONG_AP_DUNG:
            rows.append(dong_khong_ap_dung(ma))
            dong.append({"ma": tn.ma_day_du(BANG, ma), "thanh_phan": tn.mo_ta(BANG, ma), "trang_thai": KY_HIEU_KHONG_AP_DUNG,
                         "ghi_chu": KHONG_AP_DUNG[ma]})
            continue
        for ten in (ma, *[p for p in THU_TU_PHEP if PHEP_TAT[p][1] == ma]):
            rows.append(dong_tong_hop(ten, day_du, ket[ten]["chi_so"], ket[ten]["ct"], khop_b1.get(ten, {}).get("khop")))
            dong.append({"ma": rows[-1][0], "thanh_phan": PHEP_TAT[ten][0], "dong": rows[-1][2], "phep_tat": PHEP_TAT[ten][2],
                         "trang_thai": "đã đo", "chi_so_ban_tat": ket[ten]["chi_so"],
                         "chenh_day_du_tru_ban_tat": chenh(day_du, ket[ten]["chi_so"]), **ket[ten]["ct"]["tom_tat"],
                         "khop_bang_1": khop_b1.get(ten)})
    tong = {"schema": 1, "bang": BANG, "ten_bang": tn.BANG[BANG][0], "run_id": run_id,
            "nguon_run_id": settings.get("nguon_run_id", tb.RUN_ID_NGUON), "tao_luc_utc": datetime.now(timezone.utc).isoformat(),
            "cot": COT_TONG_HOP, "dinh_nghia": DINH_NGHIA_B4, "moc_h_phay_day_du": day_du,
            "khop_bang_1": khop_b1, "kiem_khop_h_phay_day_du": khop["Hp"],
            "ky_hieu": {KY_HIEU_KHONG_AP_DUNG: "không áp dụng (K03: I chờ chốt; K09: không có nhãn tùy biến)", "—": "không so với Bảng 1"},
            "dong": dong, "nho_dem_mo_hinh": nguon_ket_qua, "ghi_chu": GHI_CHU_DU_LIEU + " Đóng góp không cộng dồn được."}
    write_json(folder / tb.ten_tong(BANG, run_id, "tong-hop", ".json"), tong)
    tn._ghi_csv(folder / tb.ten_tong(BANG, run_id, "tong-hop", ".csv"), COT_TONG_HOP, rows)
    return tong


def tep_tong_hop(run_id):
    return [tb.ten_tong(BANG, run_id, "tong-hop", ".csv"), tb.ten_tong(BANG, run_id, "tong-hop", ".json")]


def ten_bang_chung(run_id):
    return t5.ten_bang_chung(BANG, run_id)


def tao_zip(settings):
    """Zip mọi tệp không PRIVATE xếp đúng cây `Bảng 4 - .../B4-<mã> - <mô tả>/ket-qua/...` + tệp tổng hợp ở gốc thư mục bảng."""
    run, run_id = Path(settings["run_dir"]), settings.get("run_id", tb.RUN_ID_NGUON)
    folder = tn.thu_muc_tong_hop(run, BANG)
    zip_path = folder / tb.ten_zip(BANG, run_id)
    bang_dir = tn.thu_muc_bang_ten(BANG)
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in tep_tong_hop(run_id):
            archive.write(folder / name, f"{bang_dir}/{name}")
        for ma in THU_TU_K:
            src = tn.thu_muc_ket_qua(run, BANG, ma)
            if ma in KHONG_AP_DUNG or not src.is_dir():
                continue
            for path in sorted(src.iterdir()):
                if path.is_file() and "PRIVATE" not in path.name:
                    archive.write(path, f"{bang_dir}/{tn.duong_dan(BANG, ma)[1]}/{tn.THU_MUC_KET_QUA}/{path.name}")
    return zip_path


def tinh(settings, mh=None):
    """Kiểm nguồn, chạy H′ đầy đủ và mọi bản tắt, phân tích, ghi tệp. Trả (tổng hợp, đường dẫn zip)."""
    settings = {**settings, "bang": BANG, "ma_list": list(MA_NGUON)}
    nguon, kiem_bc = kiem(settings)
    kiem_khoa_engine(nguon)
    docs = tao_tai_lieu(nguon)
    policy = nguon["Hp"]["manifest"].get("policy") or {}
    an = t5.an_danh(docs)
    mh = mh or tn.tao_mo_hinh(settings)
    mh.chuan_bi("Hp")
    gl, om = NhoDemGliner(mh.gliner()), NhoDemOpenmed(mh.openmed())
    ma_chay = [ma for ma in THU_TU_PHEP]
    print(f"Chạy H′ đầy đủ và {len(ma_chay)} bản tắt trên {len(docs)} tài liệu (mô hình chạy một lần mỗi tài liệu, nhớ đệm).", flush=True)
    bo = chay_cac_bien_the(docs, policy, gl, om, ma_chay, an)
    nho_dem = {"gliner": {"so_goi_mo_hinh": gl.so_goi, "so_trung_nho_dem": gl.so_trung},
               "openmed": {"so_goi_mo_hinh": om.so_goi, "so_trung_nho_dem": om.so_trung}}
    print("Nhớ đệm mô hình:", json.dumps(nho_dem), flush=True)
    ten_list = ["Hp"] + ma_chay
    kq = {ten: phan_tich_bien_the(bo[ten], ten, an) for ten in ten_list}
    khop = {ten: t5.kiem_khop(ten, kq[ten], bo[ten]) for ten in ten_list}
    t5.can_chinh(kq, ten_list)
    nid = t5.fp_gop(kq, ten_list)
    day_du = chi_so(bo["Hp"])
    ket = {}
    for ma in ma_chay:
        ket[ma] = {"chi_so": chi_so(bo[ma]), "ct": t5.chuyen_doi(kq[ma], kq["Hp"], nid)}
    khop_b1 = {"Hp": so_voi_bang1("Hp", bo["Hp"], "Hp", nguon), "K02": so_voi_bang1("K02", bo["K02"], "D", nguon)}
    for ten, kb in khop_b1.items():
        dau = "KHỚP" if kb["khop"] else f"KHÁC (chênh TP {kb['chenh_tp']:+d}, FP {kb['chenh_fp']:+d}, FN {kb['chenh_fn']:+d})"
        print(f"Kiểm với {kb['so_voi']}: {'H′ đầy đủ' if ten == 'Hp' else ten} {dau}", flush=True)
    print("PHÉP KIỂM KHỚP QUA (H′ đầy đủ và từng bản tắt: OK = TP chặt, FP, KIN/MOT_PHAN/LO; hai đẳng thức tổng của mỗi chuyển đổi).",
          flush=True)
    _gom_ket_qua(settings, nguon, kiem_bc, day_du, kq, khop, ket, khop_b1, an, nho_dem)
    tong = tong_hop_b4(settings, day_du, ket, khop_b1, khop, nho_dem)
    chung = t5.ghi_bang_chung(settings, BANG, bo, kq, an, ten_list, nid)
    zip_path = tao_zip(settings)
    print("Tổng hợp:", ", ".join(tep_tong_hop(settings.get("run_id", tb.RUN_ID_NGUON))), flush=True)
    print("Zip kết quả (không có PRIVATE):", zip_path, flush=True)
    print("Tệp bằng chứng PRIVATE (chỉ lưu Drive, không chia sẻ):", chung.name, flush=True)
    return tong, zip_path


# --------------------------------------------------------------------------------------- Drive

def luu_drive(service, parent_id, run_id, run_dir, *, media_factory=None):
    """Mỗi thành phần chính đã có kết quả lên `<parent>/ViGuard-thuc-nghiem/<bảng>/<B4-K.. - mô tả>/<run_id>/` (không PRIVATE);
    tệp tổng hợp, zip VÀ tệp bằng chứng PRIVATE lên `.../<bảng>/<run_id>/`. Kiểm MD5. Chỉ thêm/cập nhật tệp cùng tên."""
    from benchmark_drive import ensure_folder

    media_factory = tn._media(media_factory)
    tn._kiem_cha(service, parent_id)
    run = Path(run_dir)
    receipts, bo_qua = {}, []
    for ma in THU_TU_K:
        if ma in KHONG_AP_DUNG:
            continue
        src = tn.thu_muc_ket_qua(run, BANG, ma)
        files = [src / tn.ten_tep(BANG, ma, h) for h in ("_ket-qua.json", "_ket-qua.csv", "_manifest.json")]
        phu = src / tn.ten_tep(BANG, ma, "_dong-phu.csv")
        if not all(f.is_file() for f in files):
            bo_qua.append(ma)
            print(f"{ma}: chưa có kết quả, không tải.", flush=True)
            continue
        if phu.is_file():
            files.append(phu)
        bang_dir, ma_dir = tn.duong_dan(BANG, ma)
        folder = parent_id
        for name in (tn.THU_MUC_GOC, bang_dir, ma_dir, run_id):
            folder = ensure_folder(service, folder, name)
        receipts[ma] = {"folder_id": folder, "url": f"https://drive.google.com/drive/folders/{folder}",
                        "path": "/".join((tn.THU_MUC_GOC, bang_dir, ma_dir, run_id)),
                        "files": tn._tai_len(service, folder, files, media_factory)}
    folder_bang = tn.thu_muc_tong_hop(run, BANG)
    files = [folder_bang / n for n in tep_tong_hop(run_id)] + [folder_bang / tb.ten_zip(BANG, run_id), folder_bang / ten_bang_chung(run_id)]
    absent = [f.name for f in files if not f.is_file()]
    if absent:
        raise FileNotFoundError("Chưa có tệp tổng hợp: " + ", ".join(absent) + ". Chạy bước tính trước.")
    bang_dir = tn.thu_muc_bang_ten(BANG)
    folder = parent_id
    for name in (tn.THU_MUC_GOC, bang_dir, run_id):
        folder = ensure_folder(service, folder, name)
    tong = {"folder_id": folder, "url": f"https://drive.google.com/drive/folders/{folder}",
            "path": "/".join((tn.THU_MUC_GOC, bang_dir, run_id)), "files": tn._tai_len(service, folder, files, media_factory)}
    return {"ma": receipts, "bo_qua": bo_qua, "tong_hop": tong}


# --------------------------------------------------------------------------------------- CLI

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("step", choices=["kiem", "tinh"])
    ap.add_argument("--settings", type=Path, required=True)
    args = ap.parse_args(argv)
    settings = json.loads(args.settings.read_text(encoding="utf-8"))
    try:
        if args.step == "kiem":
            nguon, bao_cao = kiem({**settings, "bang": BANG, "ma_list": list(MA_NGUON)})
            print(f"KIỂM NGUỒN QUA: {bao_cao['so_tai_lieu']} tài liệu; khóa engine nguồn {bao_cao['giua_cac_ma']['khoa_engine_tong']}.",
                  flush=True)
            kiem_khoa_engine(nguon)
            print("KHÓA ENGINE KHỚP với manifest Bảng 1.", flush=True)
        else:
            tinh(settings)
    except Exception as error:  # noqa: BLE001
        log = Path(settings.get("work", ".")) / "private_last_error.txt"
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text(traceback.format_exc(), encoding="utf-8")
        shown = isinstance(error, (KiemTraLoi, ValueError, FileNotFoundError, KeyError))
        print("DỪNG:", type(error).__name__, "·", error if shown else "", flush=True)
        print("Chi tiết kỹ thuật ở", log, "(không gửi log dữ liệu cho agent; chỉ báo tên bước và loại lỗi).", flush=True)
        return 1
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
