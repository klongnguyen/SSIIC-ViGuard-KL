"""Đo tiện ích của bản che khi đưa cho mô hình ngôn ngữ (LLM): câu trả lời trên bản che giữ được bao nhiêu so với bản gốc.

Câu hỏi (hướng H1 của thầy: bảo vệ mà vẫn giữ khả năng suy luận của AI): đưa bản đã che cho LLM làm một việc văn phòng
(tóm tắt, liệt kê nghĩa vụ), câu trả lời có còn dùng được không, và mã giữ chỗ nhất quán [HO_TEN_1] có giúp hơn
xóa trắng [DA_CHE] không?

Điều kiện, cùng một lời nhắc và cùng tham số sinh:
  goc            văn bản gốc (mốc so sánh)
  che_dap_an     che đúng theo nhãn đáp án bằng mã nhất quán (cận trên: bộ nhận diện hoàn hảo)
  che_viguard    che theo dự đoán của ViGuard (detect + chính sách eval/chinh_sach.json; có GLiNER nếu --models)
  xoa_dap_an     che theo nhãn đáp án nhưng mọi chỗ đều thành [DA_CHE] (không phân biệt được ai với ai)
  goc_lan_2      (tùy chọn --lap-goc) hỏi lại văn bản gốc lần nữa: mức dao động tự nhiên của chính mô hình

Chỉ số, so câu trả lời của từng điều kiện với câu trả lời trên bản gốc (sau khi thay mã giữ chỗ bằng giá trị thật;
việc thay ngược chỉ để chấm, sản phẩm không khôi phục theo Q14):
  token_f1       trùng từ (túi từ, chữ thường, NFC)
  chrf           chrF (n-gram ký tự 1–6, beta 2)
  giu_du_kien    trong các giá trị đáp án có mặt ở câu trả lời gốc, tỉ lệ cũng có mặt ở câu trả lời trên bản che
  ma_bia         số mã giữ chỗ mô hình tự bịa (không có trong bảng mã)
  lo_trong_dau_ra  số giá trị đáp án xuất hiện nguyên văn trong câu trả lời TRƯỚC khi thay mã (với che_viguard,
                   đây là phần ViGuard bỏ sót chảy sang AI)

Ràng buộc:
  - Chỉ dùng bộ giả VL03 (eval/data). Đây là THĂM DÒ trên 12 tài liệu giả do dự án tự sinh, không phải kiểm chứng độc lập.
  - Mô hình mặc định là máy chủ cục bộ có API kiểu OpenAI (Ollama, llama.cpp server, vLLM). Địa chỉ ngoài máy bị từ chối
    trừ khi thêm --cho-phep-may-ngoai: thói quen gửi tài liệu ra ngoài là đúng thứ ViGuard muốn tránh.
  - Không cần thư viện mới: gọi HTTP bằng urllib.

Chạy (ví dụ Ollama):
    ollama pull qwen2.5:7b-instruct
    python eval/do_tien_ich_ai.py --base-url http://127.0.0.1:11434/v1 --model qwen2.5:7b-instruct \\
        --out eval/runs/tien_ich_ai [--models <mo-hinh>] [--lap-goc]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "engine"))
sys.path.insert(0, str(HERE))

from viguard_engine import Entity, EntitySource, Mode, anonymize, detect, normalize, restore  # noqa: E402

SYSTEM = "Bạn là trợ lý văn phòng. Trả lời ngắn gọn bằng tiếng Việt, chỉ dựa trên văn bản được cung cấp."
CODE_NOTE = "Nếu văn bản có mã dạng [LOAI_SO] thì đó là thông tin đã được che: giữ nguyên mã đó khi nhắc tới."
TASKS = {
    "tom_tat": "Tóm tắt văn bản sau trong 3 đến 5 câu: các bên liên quan, mục đích, giá trị và thời hạn nếu có.",
    "nghia_vu": "Liệt kê các nghĩa vụ chính của từng bên trong văn bản sau, mỗi dòng một ý: bên nào phải làm gì, "
                "thời hạn hoặc số tiền nếu có.",
}
CONDITIONS = ("goc", "che_dap_an", "che_viguard", "xoa_dap_an")
_CODE = re.compile(r"\[[A-Z][A-Z0-9_]*_\d+\]|\[DA_CHE\]")
_LOCAL = {"127.0.0.1", "localhost", "::1"}


# --------------------------------------------------------------------------------------- chỉ số

def _norm(text):
    return unicodedata.normalize("NFC", text).casefold()


def tokens(text):
    return re.findall(r"\w+", _norm(text))


def token_f1(hyp, ref):
    a, b = Counter(tokens(hyp)), Counter(tokens(ref))
    common = sum((a & b).values())
    if not a or not b:
        return 1.0 if a == b else 0.0
    p, r = common / sum(a.values()), common / sum(b.values())
    return 0.0 if common == 0 else 2 * p * r / (p + r)


def chrf(hyp, ref, n_max=6, beta=2.0):
    """chrF (Popović 2015): trung bình độ chính xác/độ phủ n-gram ký tự (bỏ khoảng trắng), gộp bằng F-beta."""
    h, r = re.sub(r"\s+", "", _norm(hyp)), re.sub(r"\s+", "", _norm(ref))
    if not h or not r:
        return 1.0 if h == r else 0.0
    ps, rs = [], []
    for n in range(1, n_max + 1):
        hc = Counter(h[i:i + n] for i in range(len(h) - n + 1))
        rc = Counter(r[i:i + n] for i in range(len(r) - n + 1))
        if not hc or not rc:
            continue
        m = sum((hc & rc).values())
        ps.append(m / sum(hc.values()))
        rs.append(m / sum(rc.values()))
    if not ps:
        return 0.0
    p, rr = sum(ps) / len(ps), sum(rs) / len(rs)
    return 0.0 if p + rr == 0 else (1 + beta ** 2) * p * rr / (beta ** 2 * p + rr)


def _squash(text):
    return re.sub(r"\s+", " ", _norm(text)).strip()


def present(values, answer):
    """Các giá trị (đã chuẩn hóa) có mặt nguyên văn trong câu trả lời; số chỉ so phần chữ số (>= 6 chữ số)."""
    a = _squash(answer)
    runs = [re.sub(r"\D", "", m) for m in re.findall(r"\d(?:[\s.\-]?\d)*", answer)]
    out = set()
    for v in values:
        d = re.sub(r"\D", "", v)
        if len(d) >= 6 and len(d) >= len(re.sub(r"\s", "", v)) - 4:
            if any(d in r for r in runs):
                out.add(v)
        elif _squash(v) and re.search(r"(?<!\w)" + re.escape(_squash(v)) + r"(?!\w)", a):
            out.add(v)  # khớp nguyên từ: tên ngắn "Mai" không được khớp vào "[EMAIL_1]"
    return out


# --------------------------------------------------------------------------------------- dữ liệu và che

def load_docs(data_dir):
    docs = []
    for lab in sorted(Path(data_dir).glob("*.labels.json")):
        meta = json.loads(lab.read_text(encoding="utf-8"))
        text = normalize((Path(data_dir) / meta["document"]).read_text(encoding="utf-8"))
        gold = []
        for e in sorted(meta["entities"], key=lambda x: (x["start"], -x["end"])):
            if gold and e["start"] < gold[-1].end:
                continue  # nhãn lồng nhau: giữ đoạn ngoài
            gold.append(Entity(e["start"], e["end"], e["type"], text[e["start"]:e["end"]], 1.0, EntitySource.REGEX))
        docs.append({"id": lab.name.removesuffix(".labels.json"), "text": text, "gold": gold})
    return docs


def mask_conditions(doc, policy, model, conditions):
    """{điều kiện: (văn bản đưa cho LLM, bảng mã để thay ngược hoặc None)}."""
    text, out = doc["text"], {}
    for c in conditions:
        if c in ("goc", "goc_lan_2"):
            out[c] = (text, None)
        elif c == "che_dap_an":
            res = anonymize(text, doc["gold"])
            out[c] = (res.text, res.mapping)
        elif c == "xoa_dap_an":
            out[c] = (anonymize(text, doc["gold"], Mode.REDACT).text, None)
        elif c == "che_viguard":
            res = anonymize(text, detect(text, policy, model))
            out[c] = (res.text, res.mapping)
        else:
            raise ValueError(c)
    return out


# --------------------------------------------------------------------------------------- mô hình

class OpenAIChat:
    """Gọi /chat/completions của máy chủ kiểu OpenAI. Không dùng khóa API trừ khi được truyền vào."""

    def __init__(self, base_url, model, temperature=0.0, seed=2026, max_tokens=700, timeout=600, api_key=None,
                 allow_remote=False):
        host = urlparse(base_url).hostname or ""
        if host not in _LOCAL and not allow_remote:
            raise ValueError(f"Máy chủ {host} không phải máy cục bộ. Thêm --cho-phep-may-ngoai nếu thật sự muốn gửi ra ngoài "
                             "(chỉ với dữ liệu giả).")
        self.url = base_url.rstrip("/") + "/chat/completions"
        self.model, self.temperature, self.seed = model, temperature, seed
        self.max_tokens, self.timeout, self.api_key = max_tokens, timeout, api_key
        self.name = model

    def __call__(self, system, user, seed=None):
        body = {"model": self.model, "temperature": self.temperature, "seed": self.seed if seed is None else seed,
                "max_tokens": self.max_tokens,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = "Bearer " + self.api_key
        req = urllib.request.Request(self.url, json.dumps(body).encode("utf-8"), headers)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.URLError as e:
            raise RuntimeError(f"Không gọi được {self.url}: {e}") from None
        return data["choices"][0]["message"]["content"] or ""


def prompt_for(task, document):
    return f"{TASKS[task]}\n{CODE_NOTE}\n\n--- VĂN BẢN ---\n{document}"


# --------------------------------------------------------------------------------------- chạy và chấm

def score_pair(doc, answer, mapping, reference, masked=True):
    gold_values = {e.text for e in doc["gold"]}
    restored = restore(answer, mapping).text if mapping else answer
    in_ref = present(gold_values, reference)
    kept = present(in_ref, restored) if in_ref else set()
    codes = _CODE.findall(answer)
    return {"token_f1": token_f1(restored, reference), "chrf": chrf(restored, reference),
            "du_kien_goc": len(in_ref), "du_kien_giu": len(kept),
            "giu_du_kien": len(kept) / len(in_ref) if in_ref else None,
            "ma_trong_dau_ra": len(codes),
            "ma_bia": sum(1 for c in codes if c != "[DA_CHE]" and (not mapping or c not in mapping)),
            "lo_trong_dau_ra": len(present(gold_values, answer)) if masked else 0,
            "do_dai": len(restored)}


def run(docs, llm, policy, model, conditions, tasks, cache_path=None, log=print):
    cache = {}
    if cache_path and Path(cache_path).exists():
        for line in Path(cache_path).read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            cache[row["key"]] = row["answer"]
    rows = []
    for i, doc in enumerate(docs, 1):
        inputs = mask_conditions(doc, policy, model, conditions)
        answers = {}
        for task in tasks:
            for c in conditions:
                text, mapping = inputs[c]
                user = prompt_for(task, text)
                key = hashlib.sha256(json.dumps([getattr(llm, "name", "?"), c, task, SYSTEM, user],
                                                ensure_ascii=False).encode("utf-8")).hexdigest()
                if key not in cache:
                    t0 = time.perf_counter()
                    cache[key] = llm(SYSTEM, user, seed=(None if c != "goc_lan_2" else 7))
                    if cache_path:
                        with open(cache_path, "a", encoding="utf-8") as f:
                            f.write(json.dumps({"key": key, "doc": doc["id"], "task": task, "condition": c,
                                                "answer": cache[key], "seconds": time.perf_counter() - t0},
                                               ensure_ascii=False) + "\n")
                answers[(task, c)] = (cache[key], mapping)
            reference = answers[(task, "goc")][0]
            for c in conditions:
                if c == "goc":
                    continue
                ans, mapping = answers[(task, c)]
                rows.append({"doc": doc["id"], "task": task, "condition": c,
                             **score_pair(doc, ans, mapping, reference, masked=c != "goc_lan_2")})
        log(f"{i}/{len(docs)} {doc['id']}")
    return rows


def _mean(values):
    values = [v for v in values if v is not None]
    return sum(values) / len(values) if values else None


def _boot(rows, key, repetitions=2000, seed=2026):
    """KTC 95% của trung bình, lấy mẫu lại theo tài liệu (giữ cả hai việc của một tài liệu đi cùng nhau)."""
    by = {}
    for r in rows:
        if r[key] is not None:
            by.setdefault(r["doc"], []).append(r[key])
    docs = sorted(by)
    if len(docs) < 2:
        return None
    rng = random.Random(seed)
    draws = sorted(_mean([v for _ in docs for v in by[docs[rng.randrange(len(docs))]]]) for _ in range(repetitions))
    return [draws[int(0.025 * (repetitions - 1))], draws[int(0.975 * (repetitions - 1))]]


def summarize(rows):
    out = {}
    for c in dict.fromkeys(r["condition"] for r in rows):
        sub = [r for r in rows if r["condition"] == c]
        kept, base = sum(r["du_kien_giu"] for r in sub), sum(r["du_kien_goc"] for r in sub)
        out[c] = {"n": len(sub), "token_f1": _mean(r["token_f1"] for r in sub), "token_f1_ktc": _boot(sub, "token_f1"),
                  "chrf": _mean(r["chrf"] for r in sub), "chrf_ktc": _boot(sub, "chrf"),
                  "giu_du_kien": kept / base if base else None, "du_kien_goc": base,
                  "ma_bia": sum(r["ma_bia"] for r in sub), "lo_trong_dau_ra": sum(r["lo_trong_dau_ra"] for r in sub),
                  "theo_viec": {t: {"chrf": _mean(r["chrf"] for r in sub if r["task"] == t),
                                    "token_f1": _mean(r["token_f1"] for r in sub if r["task"] == t)}
                                for t in dict.fromkeys(r["task"] for r in sub)}}
    return out


def markdown(summary, meta):
    f = lambda x: "–" if x is None else f"{x:.3f}"  # noqa: E731
    ci = lambda x: "" if not x else f" ({x[0]:.3f}–{x[1]:.3f})"  # noqa: E731
    lines = [f"# Tiện ích của bản che với LLM ({meta['model']}, {meta['n_docs']} tài liệu giả VL03)", "",
             f"Nhận diện ViGuard: {meta['detector']}. Thăm dò, không phải kiểm chứng độc lập. "
             "So với câu trả lời trên bản gốc; KTC 95% bootstrap theo tài liệu.", "",
             "| Điều kiện | chrF | token F1 | Giữ dữ kiện | Mã bịa | Giá trị lọt vào đầu ra |", "|---|---|---|---|---|---|"]
    for c, s in summary.items():
        lines.append(f"| {c} | {f(s['chrf'])}{ci(s['chrf_ktc'])} | {f(s['token_f1'])}{ci(s['token_f1_ktc'])} | "
                     f"{f(s['giu_du_kien'])} (trên {s['du_kien_goc']}) | {s['ma_bia']} | {s['lo_trong_dau_ra']} |")
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base-url", default="http://127.0.0.1:11434/v1")
    ap.add_argument("--model", required=True, help="tên mô hình trên máy chủ, ví dụ qwen2.5:7b-instruct")
    ap.add_argument("--out", default=str(HERE / "runs" / "tien_ich_ai"))
    ap.add_argument("--data", default=str(HERE / "data"), help="mặc định bộ giả VL03; không trỏ vào tài liệu thật")
    ap.add_argument("--models", help="thư mục mô hình có gliner_multi-v2.1; bỏ trống = ViGuard chỉ dùng luật")
    ap.add_argument("--tasks", nargs="+", default=list(TASKS), choices=list(TASKS))
    ap.add_argument("--lap-goc", action="store_true", help="hỏi lại bản gốc để đo dao động tự nhiên của mô hình")
    ap.add_argument("--temperature", type=float, default=0.0)
    ap.add_argument("--max-tokens", type=int, default=700)
    ap.add_argument("--cho-phep-may-ngoai", action="store_true")
    args = ap.parse_args(argv)

    llm = OpenAIChat(args.base_url, args.model, args.temperature, max_tokens=args.max_tokens,
                     allow_remote=args.cho_phep_may_ngoai)
    from chay_danh_gia import POLICY
    model, detector = None, "chỉ luật (không GLiNER)"
    if args.models:
        from viguard_engine import GlinerModel
        model, detector = GlinerModel(Path(args.models) / "gliner_multi-v2.1"), "luật + GLiNER gliner_multi-v2.1"
    docs = load_docs(args.data)
    conditions = list(CONDITIONS) + (["goc_lan_2"] if args.lap_goc else [])
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    rows = run(docs, llm, POLICY, model, conditions, args.tasks, out / "cau_tra_loi.jsonl")
    summary = summarize(rows)
    meta = {"model": args.model, "base_url_host": urlparse(args.base_url).hostname, "temperature": args.temperature,
            "n_docs": len(docs), "tasks": args.tasks, "detector": detector, "exploratory": True}
    (out / "ket_qua.json").write_text(json.dumps({"meta": meta, "summary": summary, "rows": rows},
                                                 ensure_ascii=False, indent=2), encoding="utf-8")
    report = markdown(summary, meta)
    (out / "bao_cao.md").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
