"""Dựng notebook thực nghiệm benchmark; notebook tự mang mã nguồn, không chứa dữ liệu.

    python scripts/tao_notebook_thuc_nghiem.py --bang 1 --tat-ca [--dich <thư mục gốc ViGuard-thuc-nghiem>] [--ghi-de]
    python scripts/tao_notebook_thuc_nghiem.py --bang 1 --ma R   [--dich ...] [--ghi-de]
    python scripts/tao_notebook_thuc_nghiem.py --bang 2 --tat-ca  # B2.ipynb (Bảo mật), dùng lại dự đoán Bảng 1, không mô hình
    python scripts/tao_notebook_thuc_nghiem.py --bang 7 --tat-ca  # B7.ipynb (theo loại thực thể), như trên
    python scripts/tao_notebook_thuc_nghiem.py --bang 5 --tat-ca  # B5.ipynb (ma trận từng thực thể), như trên (cũng --bang 6, 8)
    python scripts/tao_notebook_thuc_nghiem.py --bang 3 --tat-ca  # B3.ipynb (hiệu năng, runtime CPU), dùng lại văn bản/đáp án của Bảng 1
    python scripts/tao_notebook_thuc_nghiem.py --bang 4 --tat-ca  # B4.ipynb (đóng góp từng thành phần, GPU), tắt lần lượt từng thành phần

`--tat-ca` ghi MỘT notebook cho cả bảng: `<dich>/<Bảng 1 - tên>/B1.ipynb`, ô cấu hình có `MA_LIST` (sửa được), chạy hết các
mã trong một phiên Colab (một lần tải dữ liệu, một lần đăng nhập Drive), kết quả mỗi mã vào đúng thư mục mã.
`--ma X` ghi notebook chỉ một mã: `<dich>/<Bảng 1 - tên>/<B1-X - mô tả>/B1-X.ipynb` (cùng khung, MA_LIST = [X]).
Từ chối nếu: thư mục đích không tồn tại (tránh gõ sai tạo cây mới), mã không chạy được (F, I chờ chốt), khóa cấu hình engine
(eval/khoa_cau_hinh_lai.py) không khớp, hoặc notebook đã có kết quả chạy (output) mà chưa dùng --ghi-de.
Kế hoạch: ViGuard_Prompt_Claude_Pro_v3_Benchmark.md mục VII, X. Quy ước: ViGuard-thuc-nghiem/README.md.
"""
from __future__ import annotations

import argparse
import ast
import base64
import hashlib
import importlib.util
import json
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DICH_MAC_DINH = ROOT.parent / "ViGuard-thuc-nghiem"
sys.path.insert(0, str(ROOT / "eval"))
sys.path.insert(0, str(ROOT / "engine"))

_spec = importlib.util.spec_from_file_location("tao_notebook_thuc_te", ROOT / "scripts/tao_notebook_thuc_te.py")
_old = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_old)

import khoa_cau_hinh_lai  # noqa: E402
import thuc_nghiem  # noqa: E402

EXTRA_EVAL = ("kiem_dinh_b.py", "comment_sang_nhan.py", "pdf_sang_nhan.py", "thuc_nghiem.py",
              "khoa_cau_hinh_lai.py", "cau_hinh_lai.khoa.json", "do_presidio.py")

# Presidio cho mã C: phiên bản presidio-analyzer và spacy theo constraints.txt; mô hình spaCy là wheel ghim phiên bản và băm
# (băm lấy từ direct_url.json của bản đã cài trong venv đo, cùng URL phát hành chính thức của explosion/spacy-models).
EN_CORE_WEB_LG = ("en_core_web_lg @ https://github.com/explosion/spacy-models/releases/download/en_core_web_lg-3.8.0/"
                  "en_core_web_lg-3.8.0-py3-none-any.whl"
                  "#sha256=293e9547a655b25499198ab15a525b05b9407a75f10255e405e8c3854329ab63")
PRESIDIO_REQS = ["presidio-analyzer", "spacy", EN_CORE_WEB_LG]


def source_payload(extra=()):
    return _old.source_payload(ROOT, extra_eval=EXTRA_EVAL + tuple(extra))


def _bang_dinh_nghia(ma_list):
    rows = ["| Mã | Phương án | Cách chạy (nguyên văn định nghĩa) |", "|---|---|---|"]
    for ma in thuc_nghiem.THU_TU_BANG1:
        mark = "" if ma in ma_list or ma in thuc_nghiem.CHO_CHOT else " *(không trong MA_LIST mặc định)*"
        rows.append(f"| {ma} | {thuc_nghiem.mo_ta(1, ma)} | {thuc_nghiem.DINH_NGHIA[ma]}{mark} |")
    return "\n".join(rows)


def build_notebook(bang, ma_list, khoa_tong=None, tat_ca=True):
    from kiem_dinh_b import DEFAULT_CRITERIA

    if bang != 1:
        raise KeyError("Hiện chỉ dựng notebook cho Bảng 1.")
    for ma in ma_list:
        thuc_nghiem.mo_ta(bang, ma)
        thuc_nghiem.lay_runner(ma)   # báo ChuaTrienKhai nếu mã chờ chốt
    bang_dir = thuc_nghiem.thu_muc_bang_ten(bang)
    ten_nb = f"B{bang}" if tat_ca else thuc_nghiem.ma_day_du(bang, ma_list[0])
    cells = []

    def add(kind, name, source):
        source = textwrap.dedent(source).strip() + "\n"
        cell = {"cell_type": kind, "id": name, "metadata": {}, "source": source.splitlines(keepends=True)}
        if kind == "code":
            ast.parse(source, filename=name)
            cell.update(execution_count=None, outputs=[])
        cells.append(cell)

    def md(name, source): add("markdown", name, source)
    def code(name, source): add("code", name, source)

    chuan_hoa = "\n".join("- " + s for s in thuc_nghiem.CHUAN_HOA_CHUNG)
    md("tn-intro", """
    # ViGuard · thực nghiệm {ten_nb}: Bảng {bang} · {ten_bang}

    Theo mục VII, IX, X của `ViGuard_Prompt_Claude_Pro_v3_Benchmark.md`. **Một notebook chạy các mã trong `MA_LIST`** (mặc định
    R, A, B, C, D, E, G, Hp) trong một phiên Colab: tải dữ liệu một lần, đăng nhập Drive một lần, mỗi mô hình nạp một lần.
    Notebook tự mang mã nguồn (có SHA-256), chạy trong **venv riêng**, không Docker, không huấn luyện. Bạn chạy từng ô trên Colab
    (runtime GPU T4); agent không đọc tài liệu của bạn, log chỉ có số đếm, ID và chỉ số.

    **{cho_chot}**: không chạy, không tạo tệp trong thư mục B1-F, B1-I; bảng tổng hợp ghi `N/A`.

    **Chuẩn hóa chung (công bố trước):**
    {chuan_hoa}

    **Định nghĩa từng mã:**

    {bang_dn}

    **Thứ tự chạy** (mỗi bước chặn bước sau nếu chưa qua):
    1. cấu hình → mã nhúng → môi trường → kiểm GPU → cài Presidio (chỉ khi có C) → tải và kiểm SHA mô hình (chỉ khi có mã dùng mô hình)
    2. tải dữ liệu từ Drive (chỉ đọc) → kiểm kê (corpus) → chuyển nhãn (gold) → **khóa** (lock)
    3. `du-doan` (các mã theo thứ tự R → A → B → C → D → E → G → Hp) → `bang1` → lưu Drive

    **Lưu ý về số:** dữ liệu là bộ tài liệu thật đã dùng ở đợt kiểm định 10/12 (toàn bộ làm tập kiểm thử). Đo lại ở đây là **thăm dò**,
    không phải CK07g (tập kiểm thử sạch, còn chờ). Không chỉnh luật theo kết quả rồi gọi là kiểm chứng độc lập.
    Mỗi mã chỉ đo **một lần** trong một phiên (`RUN_ID` dùng chung: cùng nhãn đã khóa); mã đã đủ thì bước dự đoán in "đã có" và bỏ qua,
    mã dở dang thì chạy tiếp. Đo lại cần `RUN_ID` mới. Thời gian trong dự đoán đo trên GPU, **không dùng cho Bảng 3** (đo riêng trên CPU).
    """.format(ten_nb=ten_nb, bang=bang, ten_bang=thuc_nghiem.BANG[bang][0], cho_chot=thuc_nghiem.THONG_BAO_CHO_CHOT,
                chuan_hoa=chuan_hoa.replace("\n", "\n    "), bang_dn=_bang_dinh_nghia(ma_list).replace("\n", "\n    ")))
    md("tn-config-note", """
    ## 1. Cấu hình phiên

    `MA_LIST` là các mã sẽ chạy (sửa được; thứ tự chạy luôn là R → A → B → C → D → E → G → Hp). G suy ra từ dự đoán đã lưu của A và B,
    nên cần A và B trước. `RUN_ID` dùng chung cho mọi notebook thực nghiệm để cùng một bộ nhãn đã khóa; đổi `RUN_ID` là làm phiên mới.
    Các cờ dữ liệu giữ như notebook kiểm định 10/12. `POLICY = {}` (chính sách mặc định, không nhãn phòng ban).
    Tiêu chí trong `CRITERIA` chỉ dùng cho kiểm kê và khóa (mức tối thiểu số họ mẫu...), không có tiêu chí đạt cho Bảng 1.
    """)
    code("tn-config", '''
    import base64, hashlib, io, json, os, platform, shutil, subprocess, sys, venv, zipfile
    from pathlib import Path, PurePosixPath
    from IPython.display import display

    if not (3, 11) <= sys.version_info[:2] <= (3, 13):
        raise RuntimeError("Notebook hỗ trợ Python 3.11–3.13; chọn kernel tương ứng.")
    BASE = Path("/content/viguard-thuc-nghiem") if Path("/content").is_dir() else Path.cwd() / "eval/runs/thuc-nghiem"
    BASE.mkdir(parents=True, exist_ok=True)
    BANG = __BANG__
    MA_LIST = __MA_LIST__   # sửa được; F, I chờ trưởng nhóm chốt nên không chạy
    NOTEBOOK_ID = __NOTEBOOK_ID__
    BANG_DIR = __BANG_DIR__
    RUN_ID = "__RUN_ID__"
    ENGINE_LOCK_TONG = __KHOA_TONG__   # băm khóa cấu hình engine lúc dựng notebook (eval/khoa_cau_hinh_lai.py --kiem)
    DATA_DRIVE_FOLDER_ID = "1yxBkoMUZN-Scvbw1qGKNNAAF8q5b_MIT"   # bản GỐC đã gán comment: mỗi thư mục con là một nguồn
    DRIVE_PARENT_ID = "10nAwUDnwoSxJvzAi2xsaewhoAc0QvkIE"          # nơi lưu kết quả: ViGuard-thuc-nghiem/<bảng>/...
    LABELED_DRIVE_FOLDER_ID = None   # thư mục Drive chứa các bản đã gán comment; None nếu gán ngay trong thư mục dữ liệu
    LABELED_LOCAL_DIR = None         # hoặc đường dẫn trong kernel nếu bạn tự upload
    PLAN = "A"                       # toàn bộ tài liệu là kiểm thử, không có tập phát triển
    DEV_SOURCES = []
    NEGATIVES = []
    READ_DRIVE_COMMENTS = True       # PDF gán nhãn bằng "Thêm nhận xét" trong Drive: nhận xét nằm ở Drive, không nằm trong tệp PDF
    DROP_CUSTOM_XML = True           # đọc được cả tệp Word có customXML bằng cách bỏ phần siêu dữ liệu đó; chỉ cho đo đạc
    EXCLUDE = []
    OTHER_COMMENTS = "ignore"
    SKIP_UNLABELED = True
    GOLD_REVIEWED = True
    GOLD_REVIEWER = "Người rà soát thứ hai"
    CRITERIA = __CRITERIA__
    POLICY = {}
    DEVICE = "cuda" if shutil.which("nvidia-smi") else "cpu"
    SEED = 2026
    BOOTSTRAP = 2000
    PERMUTATIONS = 9999
    ALLOW_LEGACY_DOC = True
    CHO_CHOT = ("F", "I")
    CAN_MO_HINH = {"A", "B", "D", "E", "Hp"}       # cần tải và kiểm SHA GLiNER/OpenMed
    CAN_OPENMED = {"A", "D", "Hp"}
    print("Phiên:", RUN_ID, "| notebook:", NOTEBOOK_ID, "| MA_LIST:", MA_LIST, "| kernel:", platform.python_version(),
          platform.system(), "| thiết bị:", DEVICE)
    print("F, I: chờ trưởng nhóm chốt" + (" (có trong MA_LIST nhưng sẽ bị bỏ qua)" if set(MA_LIST) & set(CHO_CHOT) else ""))
    print("Khóa engine (băm):", ENGINE_LOCK_TONG)
    '''.replace("__BANG__", repr(bang)).replace("__MA_LIST__", json.dumps(list(ma_list)))
         .replace("__NOTEBOOK_ID__", json.dumps(ten_nb)).replace("__BANG_DIR__", json.dumps(bang_dir, ensure_ascii=False))
         .replace("__RUN_ID__", thuc_nghiem.RUN_ID_CHUNG).replace("__KHOA_TONG__", repr(khoa_tong))
         .replace("__CRITERIA__", json.dumps(DEFAULT_CRITERIA, indent=4, ensure_ascii=False).replace("\n", "\n    ")))
    payload = source_payload()
    digest = hashlib.sha256(payload).hexdigest()
    md("tn-source-note", """
    ## 2. Khôi phục mã đi kèm notebook

    Ghi mã nguồn vào thư mục riêng theo SHA-256 (không đọc Drive). Mã này là một phần của khóa: **đổi mã sau khi khóa thì phải khóa lại**,
    và khóa lại chỉ được phép khi tập kiểm thử chưa đo.
    """)
    code("tn-source", '''
    PAYLOAD_SHA256 = "__PAYLOAD_SHA256__"
    PAYLOAD_B64 = "__PAYLOAD_B64__"
    packed = base64.b64decode(PAYLOAD_B64, validate=True)
    if hashlib.sha256(packed).hexdigest() != PAYLOAD_SHA256:
        raise ValueError("Mã nhúng sai SHA-256; mở lại notebook gốc.")
    CODE = BASE / "source" / PAYLOAD_SHA256
    CODE.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(packed)) as archive:
        for entry in archive.infolist():
            rel = PurePosixPath(entry.filename)
            if rel.is_absolute() or ".." in rel.parts or any(":" in p for p in rel.parts):
                raise ValueError("Đường dẫn mã nhúng không an toàn.")
            target = CODE.joinpath(*rel.parts)
            if not target.resolve().is_relative_to(CODE.resolve()):
                raise ValueError("Mã nhúng đi ra ngoài thư mục nguồn.")
            data = archive.read(entry)
            if target.exists() and target.read_bytes() != data:
                raise ValueError("Mã của phiên này đã bị sửa; dùng notebook mới để đo.")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
    SOURCE_MANIFEST = json.loads((CODE / "embedded_manifest.json").read_text(encoding="utf-8"))
    for rel, expected in SOURCE_MANIFEST["files_sha256"].items():
        if hashlib.sha256((CODE / rel).read_bytes()).hexdigest() != expected:
            raise ValueError("Mã nhúng không đúng hash: " + rel)
    WORK = BASE / "work" / PAYLOAD_SHA256[:16]
    WORK.mkdir(parents=True, exist_ok=True)
    RUN_DIR = BASE / "results" / RUN_ID
    MODEL_ROOT = BASE / "models"
    RAW_DIR = BASE / "raw" / "du-lieu"
    LABELED_DIR = Path(LABELED_LOCAL_DIR) if LABELED_LOCAL_DIR else (BASE / "raw" / "da-gan-nhan"
                                                                   if LABELED_DRIVE_FOLDER_ID else RAW_DIR)
    SETTINGS_PATH = WORK / (RUN_ID + ".json")
    def save_settings():
        """Đọc lại các biến cấu hình mỗi lần: sửa biến rồi chạy lại bước là có hiệu lực."""
        settings = {"work": str(WORK), "run_dir": str(RUN_DIR), "model_root": str(MODEL_ROOT), "raw_dir": str(RAW_DIR),
                    "labeled_dir": str(LABELED_DIR), "device": DEVICE, "seed": SEED, "plan": PLAN,
                    "dev_sources": DEV_SOURCES, "negatives": NEGATIVES, "exclude": EXCLUDE, "skip_unlabeled": SKIP_UNLABELED,
                    "drop_custom_xml": DROP_CUSTOM_XML, "other_comments": OTHER_COMMENTS,
                    "gold_reviewed": GOLD_REVIEWED, "gold_reviewer": GOLD_REVIEWER, "criteria": CRITERIA,
                    "policy": POLICY, "bootstrap": BOOTSTRAP, "permutations": PERMUTATIONS,
                    "allow_legacy_doc": ALLOW_LEGACY_DOC, "payload_sha256": PAYLOAD_SHA256,
                    "second_detector": bool(set(MA_LIST) & CAN_OPENMED), "configurations": [], "bang": BANG,
                    "ma_list": list(MA_LIST), "run_id": RUN_ID}
        SETTINGS_PATH.write_text(json.dumps(settings, ensure_ascii=False, indent=2), encoding="utf-8")
    save_settings()
    print("Mã:", CODE)
    print("Kết quả:", RUN_DIR)
    print("Nguồn nhúng:", len(SOURCE_MANIFEST["files_sha256"]), "tệp; không có dữ liệu thật.")
    '''.replace("__PAYLOAD_SHA256__", digest).replace("__PAYLOAD_B64__", base64.b64encode(payload).decode()))
    md("tn-env-note", """
    ## 3. Môi trường sạch và kiểm GPU

    Venv riêng, Torch (CUDA nếu runtime có GPU, nếu không CPU) từ kho chính thức, thư viện ghim theo `constraints.txt`; không đụng thư viện của kernel Colab.
    Lần đầu mất vài phút. Chỉ chuyển bước khi báo **MÔI TRƯỜNG QUA**.
    """)
    code("tn-env", '''
    env_hash = hashlib.sha256((CODE / "constraints.txt").read_bytes() +
        (CODE / "eval/requirements-benchmark.txt").read_bytes() + sys.version.encode() + DEVICE.encode()).hexdigest()[:16]
    ENV_DIR = BASE / "environments" / env_hash
    PYTHON = ENV_DIR / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not PYTHON.exists() or not (ENV_DIR / "pyvenv.cfg").is_file():
        venv.EnvBuilder(with_pip=False, system_site_packages=False).create(ENV_DIR)
    CHILD_ENV = os.environ.copy()
    for name in ("PYTHONPATH", "PYTHONHOME", "HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "HF_HUB_CACHE"):
        CHILD_ENV.pop(name, None)
    CHILD_ENV.update(PYTHONNOUSERSITE="1", PYTHONIOENCODING="utf-8", MPLBACKEND="Agg", PYTHONHASHSEED=str(SEED), CUBLAS_WORKSPACE_CONFIG=":4096:8")
    def command(argv, log_name):
        log_path = WORK / log_name
        with log_path.open("w", encoding="utf-8") as log:
            with subprocess.Popen([str(v) for v in argv], env=CHILD_ENV, cwd=CODE,
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                    encoding="utf-8", errors="replace", bufsize=1) as process:
                try:
                    for line in process.stdout:
                        print(line, end="", flush=True)
                        log.write(line)
                    returncode = process.wait()
                except BaseException:
                    process.terminate()
                    process.wait()
                    raise
        if returncode:
            raise RuntimeError(f"Bước chạy chưa qua (exit={returncode}). Log: {log_path}. Dừng, chưa chạy bước tiếp.")
    pip_ready = subprocess.run([str(PYTHON), "-I", "-m", "pip", "--version"],
        env=CHILD_ENV, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
    if not pip_ready:
        command([sys.executable, "-m", "pip", "--python", ENV_DIR, "install", "pip"], "bootstrap_pip.log")
    command([PYTHON, "-I", "-m", "pip", "--version"], "verify_pip.log")
    if not (ENV_DIR / "installed.ok").is_file():
        torch_pin = next(line.strip() for line in (CODE / "constraints.txt").read_text(encoding="utf-8").splitlines()
                         if line.startswith("torch=="))
        torch_args = [] if DEVICE == "cuda" else ["--index-url", "https://download.pytorch.org/whl/cpu"]   # GPU: bản mặc định trên PyPI đã kèm CUDA
        command([PYTHON, "-I", "-X", "utf8", "-m", "pip", "install", torch_pin, *torch_args], "install_torch.log")
        command([PYTHON, "-I", "-X", "utf8", "-m", "pip", "install", "-c", CODE / "constraints.txt",
                 "-r", CODE / "eval/requirements-benchmark.txt"], "install_libraries.log")
        command([PYTHON, "-I", "-X", "utf8", "-m", "pip", "check"], "pip_check.log")
        (ENV_DIR / "installed.ok").write_text(env_hash, encoding="utf-8")
    def step(name):
        """Bước môi trường/mô hình của notebook_worker."""
        save_settings()
        command([PYTHON, "-I", "-X", "utf8", "-u", CODE / "eval/notebook_worker.py", name, "--settings", SETTINGS_PATH],
                "step_" + name + ".log")
    def kd(name):
        """Bước dùng chung của kiểm định (eval/kiem_dinh_b.py): corpus, gold, lock."""
        save_settings()
        command([PYTHON, "-I", "-X", "utf8", "-u", CODE / "eval/kiem_dinh_b.py", name, "--settings", SETTINGS_PATH], "kd_" + name + ".log")
    def tn(name):
        """Bước của thực nghiệm (eval/thuc_nghiem.py) cho mọi mã trong MA_LIST: du-doan, bang1."""
        save_settings()
        command([PYTHON, "-I", "-X", "utf8", "-u", CODE / "eval/thuc_nghiem.py", name, "--settings", SETTINGS_PATH,
                 "--bang", BANG, "--ma", ",".join(MA_LIST), "--nhieu"], "tn_" + NOTEBOOK_ID + "_" + name + ".log")
    step("imports")
    print("MÔI TRƯỜNG QUA. Python riêng:", PYTHON)
    ''')
    code("tn-gpu", '''
    # Các mã dùng mô hình (A, B, D, E, Hp) chạy trên GPU nếu có; R, C chạy CPU, G chỉ suy ra. Không có GPU thì chỉ cảnh báo.
    if shutil.which("nvidia-smi"):
        subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv"], check=False)
    else:
        print("CẢNH BÁO: không thấy nvidia-smi (runtime không có GPU?). Các mã vẫn chạy được trên CPU nhưng chậm hơn nhiều.")
    try:
        command([PYTHON, "-I", "-c",
                 "import torch; ok = torch.cuda.is_available(); "
                 "print('torch', torch.__version__, '| cuda khả dụng:', ok, '|', torch.cuda.get_device_name(0) if ok else 'không có GPU')"],
                "gpu_check.log")
    except RuntimeError as error:
        print("CẢNH BÁO: không kiểm được torch.cuda trong venv:", error)
    ''')
    md("tn-presidio-note", """
    ## 4. Cài Presidio (chỉ khi `MA_LIST` có C)

    `presidio-analyzer` và `spacy` theo `constraints.txt`, mô hình spaCy `en_core_web_lg-3.8.0` từ bản phát hành chính thức, **kiểm SHA-256**
    của tệp wheel. Chạy ô này **trước** bước mô hình (bước mô hình ghi lại phiên bản thư viện; cài thêm sau đó thì phải chạy lại bước mô hình).
    Cài lỗi thì chỉ cảnh báo: mã C sẽ báo lỗi ở bước dự đoán, các mã khác vẫn chạy.
    """)
    code("tn-presidio", '''
    PRESIDIO_REQS = __PRESIDIO_REQS__
    PRESIDIO_OK = False
    if "C" in MA_LIST:
        marker = ENV_DIR / "presidio.ok"
        try:
            if not marker.is_file():
                command([PYTHON, "-I", "-X", "utf8", "-m", "pip", "install", "-c", CODE / "constraints.txt", *PRESIDIO_REQS],
                        "install_presidio.log")
                command([PYTHON, "-I", "-X", "utf8", "-m", "pip", "check"], "pip_check_presidio.log")
                marker.write_text("\\n".join(PRESIDIO_REQS), encoding="utf-8")
            command([PYTHON, "-I", "-c", "import presidio_analyzer, spacy; spacy.load('en_core_web_lg'); "
                     "from importlib.metadata import version as v; "
                     "print('PRESIDIO QUA:', v('presidio-analyzer'), '| spacy', v('spacy'), '| en_core_web_lg', v('en_core_web_lg'))"],
                    "presidio_check.log")
            PRESIDIO_OK = True
        except RuntimeError as error:
            print("CẢNH BÁO: cài hoặc nạp Presidio lỗi; mã C sẽ báo lỗi ở bước dự đoán, các mã khác vẫn chạy.", error)
    else:
        print("MA_LIST không có C: bỏ qua cài Presidio.")
    '''.replace("__PRESIDIO_REQS__", json.dumps(PRESIDIO_REQS, indent=4).replace("\n", "\n    ")))
    md("tn-models-note", """
    ## 5. Tải và kiểm mô hình (chỉ khi `MA_LIST` có A, B, D, E hoặc Hp)

    Tải đúng revision đã ghim (`scripts/tai_mo_hinh.py`) của GLiNER `gliner_multi-v2.1`, tokenizer mdeberta và, nếu có A, D hoặc Hp,
    OpenMed `openmed-pii-vi`; kiểm SHA-256 theo `scripts/mo_hinh.sha256`; nạp ngoại tuyến và khởi động bằng câu tổng hợp (chưa chạm dữ liệu).
    Chỉ chuyển bước khi báo **MÔ HÌNH QUA**. Sau bước này mọi lần nạp mô hình đều ngoại tuyến.
    """)
    code("tn-models", '''
    if set(MA_LIST) & CAN_MO_HINH:
        step("models")
        print("Thông tin tokenizer:", json.loads((WORK / "tokenizer_ok.json").read_text(encoding="utf-8")))
        print("Bộ dò OpenMed:", "có" if set(MA_LIST) & CAN_OPENMED else "không cần cho MA_LIST này")
    else:
        print("MA_LIST không có mã dùng GLiNER/OpenMed: bỏ qua tải mô hình.")
    ''')
    md("tn-drive-note", """
    ## 6. Tải dữ liệu từ Drive

    Tài khoản Colab của bạn phải đọc được thư mục. Mỗi thư mục con trực tiếp là **một nguồn**. Chỉ đọc, không đổi quyền hoặc di chuyển tệp.
    Tệp Google Docs/Sheets gốc không tải được dạng nhị phân sẽ được đếm và bỏ qua. Giới hạn 500 tệp, 500 MB. Dữ liệu chỉ ở kernel của bạn.
    Đăng nhập Drive **một lần** ở đây; bước lưu kết quả dùng lại kết nối này.
    """)
    code("tn-drive", '''
    if set(MA_LIST) & CAN_MO_HINH and not (WORK / "preflight_ok.json").is_file():
        raise RuntimeError("Chạy bước tải và kiểm mô hình trước.")
    sys.path.insert(0, str(CODE / "eval"))
    from benchmark_drive import download_folder, summarize_comments
    def connect_drive():
        from google.colab import auth
        import google.auth
        from googleapiclient.discovery import build
        auth.authenticate_user()
        credentials, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/drive"])
        return build("drive", "v3", credentials=credentials, cache_discovery=False)
    DRIVE_SERVICE = connect_drive()
    def fetch_folder(folder_id, destination):
        if destination.exists() and any(destination.rglob("*")):
            print("Đã có dữ liệu tại", destination, "- xóa thư mục này nếu muốn tải lại.")
            return
        report = download_folder(DRIVE_SERVICE, folder_id, destination, with_comments=READ_DRIVE_COMMENTS)
        print("Đã tải", report["files"], "tệp,", report["bytes"], "byte; bỏ qua tệp Google gốc:", report["skipped_google_native"] or "không")
        if READ_DRIVE_COMMENTS:
            print(f"PDF: {report['pdf']} tệp, {report['pdf_with_comments']} tệp có nhận xét Drive, {report['drive_comments']} nhận xét.")
    fetch_folder(DATA_DRIVE_FOLDER_ID, RAW_DIR)
    if LABELED_DRIVE_FOLDER_ID:
        fetch_folder(LABELED_DRIVE_FOLDER_ID, LABELED_DIR)
    if READ_DRIVE_COMMENTS:
        # Chỉ in cấu trúc và số đếm (không in chữ).
        print(json.dumps(summarize_comments(LABELED_DIR), ensure_ascii=False, indent=2))
        print("Nếu 'co_doan_trich' nhỏ hơn 'tong_nhan_xet', các nhận xét thiếu đoạn trích sẽ bị báo lỗi ở bước nhãn. "
              "Muốn tải lại nhận xét: xóa thư mục dữ liệu của phiên rồi chạy lại ô này.")
    ''')
    md("tn-corpus-note", """
    ## 7. Kiểm kê, trích chữ

    Dùng lại bước `corpus` của kiểm định (đã chạy thật trên Colab). Chỉ in **số đếm**. Dừng nếu có dưới `min_test_groups` họ mẫu độc lập.
    Nếu đã khóa phiên này trước đó (`lock.json` có sẵn) thì bước này tự dừng: đó là đúng, vì dữ liệu và nhãn không đổi trong một `RUN_ID`.
    """)
    code("tn-corpus", '''
    kd("corpus")
    print("Kiểm kê:", RUN_DIR / "inventory.json")
    ''')
    md("tn-gold-note", """
    ## 8. Chuyển comment thành nhãn

    Dùng đúng `comment_sang_nhan.py`; in số thực thể theo loại (chỉ số đếm) và **dừng nếu thiếu nhãn** (trừ khi `SKIP_UNLABELED`, khi đó tài liệu thiếu nhãn
    bị bỏ và ghi vào `bo_qua_thieu_nhan.json`).
    """)
    code("tn-gold", '''
    kd("gold")
    ''')
    md("tn-lock-note", """
    ## 9. Khóa giao thức

    Khóa ghi mã (SHA-256 của gói nhúng), cách chia, SHA-256 từng tệp nhãn và tiêu chí. Điều kiện: nhãn đã duyệt, chưa có dự đoán của kiểm định.
    Dự đoán của thực nghiệm gắn với SHA-256 của `lock.json`: khóa lại sau khi đã đo thì dự đoán cũ không còn dùng được (bước dự đoán dừng).
    """)
    code("tn-lock", '''
    kd("lock")
    print(json.dumps(json.loads((RUN_DIR / "lock.json").read_text(encoding="utf-8")), ensure_ascii=False, indent=2)[:1500])
    ''')
    md("tn-predict-note", """
    ## 10. Dự đoán các mã trong `MA_LIST`

    Một tiến trình chạy lần lượt R → A → B → C → D → E → G → Hp trên **toàn bộ** tài liệu đã khóa (văn bản gốc có dấu, NFC); mô hình nạp lười
    (mã nào cần mới nạp) và nạp một lần. Dự đoán lưu **theo mã** ở `thuc_nghiem/du-doan/<mã>/` để các bảng sau dùng lại.
    Mã đã đủ: in "đã có" và bỏ qua. Mã dở dang (ví dụ kernel bị ngắt): chạy lại ô này sẽ tiếp tục phần còn thiếu.
    Một mã lỗi (ví dụ Presidio chưa cài) không chặn các mã sau; cuối bước báo mã lỗi. G cần A và B đủ trước.
    """)
    code("tn-du-doan", '''
    tn("du-doan")
    ''')
    md("tn-bang1-note", """
    ## 11. Bảng 1

    So khớp **chặt** (đúng đầu, cuối, loại; ghép một-một), micro trên mọi tài liệu: TP, FP, FN, Precision, Recall, F1, F2, kèm KTC 95%
    (bootstrap phân tầng theo nguồn, lấy mẫu theo họ mẫu, 2000 lượt, seed 2026). Dự đoán có loại ngoài 14 mã đánh giá bị bỏ khi chấm (không tính FP), số bị bỏ ghi trong kết quả.
    Mỗi mã: `B1-<mã>_ket-qua.json`, `_ket-qua.csv` (kèm dòng phụ `C_mac_dinh`, `D (b)`, `D (c)`, `Hp (b)`, `Hp (c)`), `_manifest.json` (không có chữ tài liệu)
    và `_du-doan_PRIVATE.zip` (có chữ: chỉ lưu Drive riêng, không chia sẻ, không đưa cho agent).
    Cấp bảng: `B1_tong-hop_<RUN_ID>.csv/.json` (10 dòng R, A, B, C, D, E, F, G, Hp, I; F, I = N/A; mã chưa đo = CHƯA ĐO) và
    **`B1_ket-qua_<RUN_ID>.zip`** (mọi tệp không PRIVATE, xếp sẵn đúng cây thư mục).
    """)
    code("tn-bang1", '''
    tn("bang1")
    TONG_HOP_DIR = RUN_DIR / "thuc_nghiem" / ("B" + str(BANG))
    print(sorted(p.name for p in TONG_HOP_DIR.iterdir()))
    ''')
    md("tn-save-note", """
    ## 12. Lưu vào Drive

    Mỗi mã đã có kết quả: bốn tệp lên `ViGuard-thuc-nghiem/<bảng>/<B1-mã - mô tả>/<RUN_ID>/`; tệp tổng hợp và zip kết quả lên
    `ViGuard-thuc-nghiem/<bảng>/<RUN_ID>/`; kiểm MD5. Sau đó **tải `B1_ket-qua_<RUN_ID>.zip` về và giải nén một lần vào thư mục
    `ViGuard-thuc-nghiem\\`** trên máy: các tệp tự vào đúng `<bảng>/<mã>/ket-qua/`. Tệp `_PRIVATE.zip` chỉ giữ trên Drive.
    """)
    code("tn-save", '''
    import thuc_nghiem
    receipt = thuc_nghiem.luu_drive_bang(DRIVE_SERVICE, DRIVE_PARENT_ID, BANG, MA_LIST, RUN_ID, RUN_DIR)
    (RUN_DIR / "thuc_nghiem" / ("drive_receipt_" + NOTEBOOK_ID + ".json")).write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    for ma, r in receipt["ma"].items():
        print("ĐÃ LƯU", ma, "· CHECKSUM ĐÚNG:", r["path"])
    print("ĐÃ LƯU tổng hợp + zip · CHECKSUM ĐÚNG:", receipt["tong_hop"]["url"])
    print("Mã chưa có kết quả (không tải):", receipt["bo_qua"] or "không")
    print("Tải", "B" + str(BANG) + "_ket-qua_" + RUN_ID + ".zip", "về rồi giải nén vào thư mục ViGuard-thuc-nghiem trên máy.")
    ''')
    return {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3 (Colab)",
                "language": "python", "name": "python3"}, "language_info": {"name": "python"}},
            "nbformat": 4, "nbformat_minor": 5}


MA_B2_B7 = ("R", "A", "B", "C", "D", "E", "G", "Hp")
BANG_DUNG_LAI_B1 = (2, 7)      # Bảng dùng lại dự đoán của Bảng 1 (không chạy mô hình)


def build_notebook_b2_b7(bang, ma_list, khoa_tong=None):
    """Notebook Bảng 2 (Bảo mật) hoặc Bảng 7 (theo loại thực thể): dùng lại dự đoán Bảng 1; không mô hình, không GPU, không venv."""
    import thuc_nghiem_b2_b7 as tb

    if bang not in BANG_DUNG_LAI_B1:
        raise KeyError(f"Chỉ dựng notebook dùng lại dự đoán cho Bảng 2 và Bảng 7 (không phải Bảng {bang}).")
    for ma in ma_list:
        thuc_nghiem.mo_ta(1, ma)
        thuc_nghiem.lay_runner(ma)          # F, I chờ chốt thì từ chối như B1
    bang_dir = thuc_nghiem.thu_muc_bang_ten(bang)
    ten_nb = f"B{bang}"
    cells = []

    def add(kind, name, source):
        source = textwrap.dedent(source).strip() + "\n"
        cell = {"cell_type": kind, "id": name, "metadata": {}, "source": source.splitlines(keepends=True)}
        if kind == "code":
            ast.parse(source, filename=name)
            cell.update(execution_count=None, outputs=[])
        cells.append(cell)

    def md(name, source): add("markdown", name, source)
    def code(name, source): add("code", name, source)

    dn = tb.DINH_NGHIA_B2 if bang == 2 else tb.DINH_NGHIA_B7
    chua_do = tb.CHUA_DO_B2 if bang == 2 else tb.CHUA_DO_B7
    dinh_nghia = "\n".join(f"- **{k}**: {v}" for k, v in dn.items())
    chua = "\n".join(f"- {v}" for v in chua_do.values())
    if bang == 7:
        ho_tro = "\n".join(f"- **{ma}** = " + {"R": "luật", "A": "OpenMed", "B": "GLiNER", "C": "Presidio", "D": "R ∪ A", "E": "R ∪ B",
                                                 "G": "A ∪ B", "Hp": "R ∪ A ∪ B"}[ma] + ": hỗ trợ " +
                           ", ".join(tb.TEN_LOAI[loai] for loai in tb.NHAN_14 if tb.ho_tro(ma, loai)[0] == tb.CO)
                           for ma in tb.MA_MAC_DINH)
        ho_tro = ("\n\n**Loại hỗ trợ theo từng cấu hình (`HO_TRO`, khai tĩnh trong `eval/thuc_nghiem_b2_b7.py` theo nhãn, ánh xạ và luật "
                  "của từng nguồn; căn cứ từng ô ghi trong manifest):**\n" + ho_tro)
    else:
        ho_tro = ""
    md("tn-intro", """
    # ViGuard · thực nghiệm {ten_nb}: Bảng {bang} · {ten_bang}

    Theo mục IX, X của `ViGuard_Prompt_Claude_Pro_v3_Benchmark.md`. **Notebook này không chạy mô hình**: dùng lại dự đoán Bảng 1 đã lưu
    trên Drive (`B1-<mã>_du-doan_PRIVATE.zip` và `B1-<mã>_manifest.json` của phiên nguồn `{nguon}`), nên không cần GPU, không nạp
    GLiNER/OpenMed/Presidio, không cài gì ngoài Python của kernel. Agent không đọc tài liệu của bạn; log chỉ có số đếm và chỉ số.

    **Thứ tự chạy:** cấu hình → mã nhúng → môi trường tối thiểu → đăng nhập Drive và tải nguồn (chỉ đọc phần Bảng 1) → **kiểm nguồn**
    (sai thì dừng, chưa tính gì) → tính → ghi tệp + zip → lưu Drive. Mỗi bước chặn bước sau nếu chưa qua.

    **Kiểm nguồn trước khi tính:** mỗi mã tính lại `du_doan_sha256` từ bản ghi và so với manifest, `run_id` đúng phiên nguồn, khóa engine
    `khop`; giữa các mã: cùng tập id tài liệu, cùng băm văn bản và băm đáp án từng tài liệu, cùng `lock`, `nhan_sha256`, `payload_sha256`
    (chỉ so các trường có trong manifest; trường đã so được ghi vào manifest kết quả).

    **Định nghĩa chỉ số (ghi nguyên văn vào kết quả):**

    {dinh_nghia}{ho_tro}

    **Phần chưa đo:**

    {chua}
    - F, I: chờ trưởng nhóm chốt, bảng ghi `N/A`, không tạo tệp trong thư mục F, I. Chưa có kiểm định cặp giữa các mã.

    **Lưu ý về số:** dữ liệu là bộ tài liệu thật đã dùng ở đợt kiểm định 10/12 (toàn bộ làm tập kiểm thử): số là **thăm dò**, không phải CK07g.
    """.format(ten_nb=ten_nb, bang=bang, ten_bang=thuc_nghiem.BANG[bang][0], nguon=thuc_nghiem.RUN_ID_CHUNG,
               dinh_nghia=dinh_nghia.replace("\n", "\n    "), ho_tro=ho_tro.replace("\n", "\n    "),
               chua=chua.replace("\n", "\n    ")))
    md("tn-config-note", """
    ## 1. Cấu hình phiên

    `MA_LIST` là các mã sẽ tính (sửa được; F, I bị bỏ qua). `NGUON_RUN_ID` là phiên của Bảng 1 cần dùng lại; kết quả {ten_nb} lưu dưới
    cùng tên phiên. `NGUON_LOCAL_DIR` (mặc định `None`): đặt đường dẫn một thư mục trong kernel chứa các tệp nguồn nếu bạn đã chép sẵn,
    khi đó không tải từ Drive.
    """.format(ten_nb=ten_nb))
    code("tn-config", '''
    import base64, hashlib, io, json, platform, sys, zipfile
    from pathlib import Path, PurePosixPath

    if not (3, 11) <= sys.version_info[:2] <= (3, 13):
        raise RuntimeError("Notebook hỗ trợ Python 3.11–3.13; chọn kernel tương ứng.")
    BASE = Path("/content/viguard-thuc-nghiem") if Path("/content").is_dir() else Path.cwd() / "eval/runs/thuc-nghiem"
    BASE.mkdir(parents=True, exist_ok=True)
    BANG = __BANG__
    MA_LIST = __MA_LIST__   # sửa được; F, I chờ trưởng nhóm chốt nên bị bỏ qua
    NOTEBOOK_ID = __NOTEBOOK_ID__
    BANG_DIR = __BANG_DIR__
    NGUON_RUN_ID = "__NGUON_RUN_ID__"   # phiên của Bảng 1 cần dùng lại
    RUN_ID = NGUON_RUN_ID                 # kết quả lưu dưới cùng tên phiên
    DRIVE_PARENT_ID = "10nAwUDnwoSxJvzAi2xsaewhoAc0QvkIE"   # thư mục cha chứa ViGuard-thuc-nghiem/<bảng>/...
    NGUON_LOCAL_DIR = None        # hoặc đường dẫn thư mục trong kernel chứa B1-<mã>_du-doan_PRIVATE.zip và B1-<mã>_manifest.json
    SAVE_TO_DRIVE = True
    SEED = 2026
    BOOTSTRAP = 2000
    ENGINE_LOCK_TONG = __KHOA_TONG__   # băm khóa cấu hình engine lúc dựng notebook (chỉ để đối chiếu với nguồn)
    print("Phiên nguồn:", NGUON_RUN_ID, "| notebook:", NOTEBOOK_ID, "| MA_LIST:", MA_LIST, "| kernel:", platform.python_version(),
          platform.system())
    print("F, I: chờ trưởng nhóm chốt (bỏ qua nếu có trong MA_LIST).")
    '''.replace("__BANG__", repr(bang)).replace("__MA_LIST__", json.dumps(list(ma_list)))
         .replace("__NOTEBOOK_ID__", json.dumps(ten_nb)).replace("__BANG_DIR__", json.dumps(bang_dir, ensure_ascii=False))
         .replace("__NGUON_RUN_ID__", thuc_nghiem.RUN_ID_CHUNG).replace("__KHOA_TONG__", repr(khoa_tong)))
    payload = source_payload(extra=("thuc_nghiem_b2_b7.py",))
    digest = hashlib.sha256(payload).hexdigest()
    md("tn-source-note", """
    ## 2. Khôi phục mã đi kèm notebook

    Ghi mã nguồn vào thư mục riêng theo SHA-256 (không đọc Drive). Không có dữ liệu thật trong gói.
    """)
    code("tn-source", '''
    PAYLOAD_SHA256 = "__PAYLOAD_SHA256__"
    PAYLOAD_B64 = "__PAYLOAD_B64__"
    packed = base64.b64decode(PAYLOAD_B64, validate=True)
    if hashlib.sha256(packed).hexdigest() != PAYLOAD_SHA256:
        raise ValueError("Mã nhúng sai SHA-256; mở lại notebook gốc.")
    CODE = BASE / "source" / PAYLOAD_SHA256
    CODE.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(packed)) as archive:
        for entry in archive.infolist():
            rel = PurePosixPath(entry.filename)
            if rel.is_absolute() or ".." in rel.parts or any(":" in p for p in rel.parts):
                raise ValueError("Đường dẫn mã nhúng không an toàn.")
            target = CODE.joinpath(*rel.parts)
            if not target.resolve().is_relative_to(CODE.resolve()):
                raise ValueError("Mã nhúng đi ra ngoài thư mục nguồn.")
            data = archive.read(entry)
            if target.exists() and target.read_bytes() != data:
                raise ValueError("Mã của phiên này đã bị sửa; dùng notebook mới để tính.")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
    SOURCE_MANIFEST = json.loads((CODE / "embedded_manifest.json").read_text(encoding="utf-8"))
    for rel, expected in SOURCE_MANIFEST["files_sha256"].items():
        if hashlib.sha256((CODE / rel).read_bytes()).hexdigest() != expected:
            raise ValueError("Mã nhúng không đúng hash: " + rel)
    WORK = BASE / "work" / (NOTEBOOK_ID + "-" + PAYLOAD_SHA256[:16])
    WORK.mkdir(parents=True, exist_ok=True)
    RUN_DIR = BASE / "results" / (RUN_ID + "-" + NOTEBOOK_ID)
    NGUON_DIR = Path(NGUON_LOCAL_DIR) if NGUON_LOCAL_DIR else BASE / "nguon" / NGUON_RUN_ID
    SETTINGS_PATH = WORK / (RUN_ID + ".json")
    def save_settings():
        """Đọc lại các biến cấu hình mỗi lần: sửa biến rồi chạy lại bước là có hiệu lực."""
        settings = {"work": str(WORK), "run_dir": str(RUN_DIR), "nguon_dir": str(NGUON_DIR), "bang": BANG,
                    "ma_list": list(MA_LIST), "run_id": RUN_ID, "nguon_run_id": NGUON_RUN_ID, "bootstrap": BOOTSTRAP,
                    "seed": SEED, "payload_sha256": PAYLOAD_SHA256, "engine_lock_tong": ENGINE_LOCK_TONG}
        SETTINGS_PATH.write_text(json.dumps(settings, ensure_ascii=False, indent=2), encoding="utf-8")
        return settings
    save_settings()
    print("Mã:", CODE)
    print("Nguồn:", NGUON_DIR)
    print("Kết quả:", RUN_DIR)
    print("Nguồn nhúng:", len(SOURCE_MANIFEST["files_sha256"]), "tệp; không có dữ liệu thật.")
    '''.replace("__PAYLOAD_SHA256__", digest).replace("__PAYLOAD_B64__", base64.b64encode(payload).decode()))
    md("tn-env-note", """
    ## 3. Môi trường tối thiểu

    Chỉ dùng Python của kernel (thư viện chuẩn; không venv, không cài gói, không GPU, không nạp mô hình). Ghi phiên bản Python và numpy
    (nếu có) vào manifest.
    """)
    code("tn-env", '''
    sys.path.insert(0, str(CODE / "eval"))
    import thuc_nghiem_b2_b7 as tb
    try:
        import numpy
        numpy_version = numpy.__version__
    except ImportError:
        numpy_version = "không cài (không cần)"
    print("MÔI TRƯỜNG QUA. Python", platform.python_version(), "| numpy", numpy_version, "| không tạo môi trường ảo, không GPU, không mô hình.")
    ''')
    md("tn-drive-note", """
    ## 4. Đăng nhập Drive và tải nguồn (chỉ đọc)

    Đăng nhập Drive **một lần** (bước lưu kết quả dùng lại kết nối này). Phần tải chỉ **đọc** `ViGuard-thuc-nghiem/Bảng 1 - .../B1-<mã> - .../<phiên nguồn>/`
    và chỉ lấy `B1-<mã>_du-doan_PRIVATE.zip` và `B1-<mã>_manifest.json` của các mã trong `MA_LIST`: không tạo, không xóa, không đổi quyền.
    Tệp PRIVATE chỉ ở kernel của bạn.
    """)
    code("tn-drive", '''
    DRIVE_SERVICE = None
    if SAVE_TO_DRIVE or not NGUON_LOCAL_DIR:
        from google.colab import auth
        import google.auth
        from googleapiclient.discovery import build
        auth.authenticate_user()
        credentials, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/drive"])
        DRIVE_SERVICE = build("drive", "v3", credentials=credentials, cache_discovery=False)
    if NGUON_LOCAL_DIR:
        print("Dùng nguồn trên máy:", NGUON_DIR, "(không tải Drive).")
    else:
        tb.tai_nguon_tu_drive(DRIVE_SERVICE, DRIVE_PARENT_ID, tb.ma_hop_le(MA_LIST), NGUON_RUN_ID, NGUON_DIR)
        print("ĐÃ TẢI NGUỒN từ Drive →", NGUON_DIR)
    ''')
    md("tn-kiem-note", """
    ## 5. Kiểm nguồn

    Tính lại băm dự đoán và so với manifest; so id, băm văn bản, băm đáp án và manifest giữa các mã. Chỉ chuyển bước khi báo
    **KIỂM NGUỒN QUA**. Sai thì dừng và liệt kê mọi lỗi; không tính gì.
    """)
    code("tn-kiem", '''
    nguon, bao_cao_kiem = tb.kiem(save_settings())
    ''')
    md("tn-tinh-note", """
    ## 6. Tính và ghi tệp

    Mỗi mã: `B{bang}-<mã>_ket-qua.json`, `_ket-qua.csv`, `_manifest.json` (không có chữ tài liệu, không có tệp PRIVATE mới), kèm dòng phụ
    (`C_mac_dinh` cho Bảng 2; (b), (c) của D, Hp). Cấp bảng: tệp tổng hợp và **`B{bang}_ket-qua_<RUN_ID>.zip`** (đúng cây thư mục
    `{bang_dir}/B{bang}-<mã> - <mô tả>/ket-qua/...`). KTC 95% bootstrap phân tầng theo nguồn, lấy mẫu theo họ mẫu, 2000 lượt, seed 2026.
    """.format(bang=bang, bang_dir=bang_dir))
    code("tn-tinh", '''
    TONG_HOP, ZIP_KET_QUA = tb.tinh(save_settings())
    ''')
    md("tn-save-note", """
    ## 7. Lưu vào Drive

    Mỗi mã: ba tệp lên `ViGuard-thuc-nghiem/{bang_dir}/<B{bang}-mã - mô tả>/<RUN_ID>/`; tệp tổng hợp và zip lên
    `ViGuard-thuc-nghiem/{bang_dir}/<RUN_ID>/`; kiểm MD5. Sau đó **tải `B{bang}_ket-qua_<RUN_ID>.zip` về và giải nén một lần vào thư mục
    `ViGuard-thuc-nghiem\\`** trên máy: các tệp tự vào đúng `<bảng>/<mã>/ket-qua/`.
    """.format(bang=bang, bang_dir=bang_dir))
    code("tn-save", '''
    if not SAVE_TO_DRIVE:
        print("SAVE_TO_DRIVE = False: bỏ qua lưu Drive; kết quả ở", RUN_DIR)
    else:
        receipt = tb.luu_drive_b2_b7(DRIVE_SERVICE, DRIVE_PARENT_ID, BANG, MA_LIST, RUN_ID, RUN_DIR)
        (RUN_DIR / ("drive_receipt_" + NOTEBOOK_ID + ".json")).write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
        for ma, r in receipt["ma"].items():
            print("ĐÃ LƯU", ma, "· CHECKSUM ĐÚNG:", r["path"])
        print("ĐÃ LƯU tổng hợp + zip · CHECKSUM ĐÚNG:", receipt["tong_hop"]["url"])
        print("Mã chưa có kết quả (không tải):", receipt["bo_qua"] or "không")
        print("Tải", "B" + str(BANG) + "_ket-qua_" + RUN_ID + ".zip", "về rồi giải nén vào thư mục ViGuard-thuc-nghiem trên máy.")
    ''')
    return {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3 (Colab)",
                "language": "python", "name": "python3"}, "language_info": {"name": "python"}},
            "nbformat": 4, "nbformat_minor": 5}


BANG_DUNG_LAI_B1_MOI = (5, 6, 8)   # TN04: Bảng 5, 6, 8 cũng dùng lại dự đoán Bảng 1 (không mô hình)


def build_notebook_b5_b6_b8(bang, khoa_tong=None):
    """Notebook Bảng 5 (ma trận từng thực thể), 6 (trước/sau luật) hoặc 8 (bổ trợ): dùng lại dự đoán Bảng 1; không mô hình, không GPU."""
    import thuc_nghiem_b5_b6_b8 as tb5

    if bang not in BANG_DUNG_LAI_B1_MOI:
        raise KeyError(f"Chỉ dựng notebook Bảng 5, 6 và 8 bằng hàm này (không phải Bảng {bang}).")
    ma_can = tb5.ma_can(bang)
    bang_dir = thuc_nghiem.thu_muc_bang_ten(bang)
    ten_nb = f"B{bang}"
    cells = []

    def add(kind, name, source):
        source = textwrap.dedent(source).strip() + "\n"
        cell = {"cell_type": kind, "id": name, "metadata": {}, "source": source.splitlines(keepends=True)}
        if kind == "code":
            ast.parse(source, filename=name)
            cell.update(execution_count=None, outputs=[])
        cells.append(cell)

    def md(name, source): add("markdown", name, source)
    def code(name, source): add("code", name, source)

    dinh_nghia = "\n".join(f"- **{k}**: {v}" for k, v in tb5.DINH_NGHIA_TRANG_THAI.items())
    dinh_nghia_fp = "\n".join(f"- **{k}**: {v}" for k, v in tb5.DINH_NGHIA_FP.items())
    ma_ket_qua = ", ".join(tb5.MA_KET_QUA[bang])
    cho_chot = ", ".join(tb5.MA_CHO_CHOT[bang]) or "không có"
    noi_dung = {
        5: "**Bảng 5 · ma trận từng thực thể (A, B, C):** mỗi thực thể đáp án một dòng, trạng thái OK / N/S / LABEL / PART / MISS "
           "và che KIN / MOT_PHAN / LO của từng mã; kèm mọi dự đoán chưa ghép (FP) với quan hệ LABEL / PART / FP_THUAN / NGOAI_BO_NHAN. "
           "Cấp bảng: ma trận (`B5_ma-tran_<RUN_ID>.csv`) và tóm tắt theo loại (`B5_tom-tat_<RUN_ID>.csv/.json`).",
        6: "**Bảng 6 · trước và sau luật:** ma trận trạng thái và ma trận che của cả 10 phương án (F, I = `N/A`) có cột `G→Hp`; chuyển đổi "
           "`A-D`, `B-E`, `G-Hp` với hành động ADD / CORRECT / REMOVE / KEEP và FP_GIAM / FP_TANG / FP_GIU (hai đẳng thức tổng được kiểm). "
           "`C-F`, `Hp-I` ghi `N/A`.",
        8: "**Bảng 8 · bổ trợ và phần còn thiếu:** `B8-AB` phân hoạch đáp án theo A và B (chỉ A đúng, chỉ B đúng, cả hai đúng, cả hai sót, "
           "tổng = support, kèm số G còn OK); `B8-G-Hp` (luật khôi phục FN, loại FP, làm mất TP, thêm FP); `B8-Hp-sot` (mọi đáp án Hp "
           "không OK, nguyên nhân theo bằng chứng, chỗ cần duyệt); `B8-Hp-I` ghi `N/A`.",
    }[bang]
    md("tn-intro", """
    # ViGuard · thực nghiệm {ten_nb}: Bảng {bang} · {ten_bang}

    Theo mục X của `ViGuard_Prompt_Claude_Pro_v3_Benchmark.md`. **Notebook này không chạy mô hình**: dùng lại dự đoán Bảng 1 đã lưu
    trên Drive (`B1-<mã>_du-doan_PRIVATE.zip` và `B1-<mã>_manifest.json` của phiên nguồn `{nguon}`, các mã {ma_can}), nên không cần GPU,
    không nạp GLiNER/OpenMed/Presidio, không cài gì ngoài Python của kernel. Agent không đọc tài liệu của bạn; log chỉ có số đếm.

    {noi_dung}

    **Thứ tự chạy:** cấu hình → mã nhúng → môi trường tối thiểu → đăng nhập Drive và tải nguồn (chỉ đọc phần Bảng 1) → **kiểm nguồn**
    (sai thì dừng, chưa tính gì) → tính (kèm phép kiểm khớp với số đếm của `counts`/`protection`) → ghi tệp + zip → lưu Drive.

    **Mã ẩn danh:** tệp công khai chỉ có `doc_key` (T01…), `nguon_an` (N1…), `ho_an` (F01…), `entity_id`, vị trí ký tự, loại, điểm, nguồn,
    cờ. Chữ tài liệu, chữ thực thể và id/folder/family gốc **chỉ** nằm ở `B{bang}_bang-chung_<RUN_ID>_PRIVATE.csv`: tệp này lên Drive cho
    bạn xem, **không** vào zip kết quả và không đưa cho agent.

    **Định nghĩa trạng thái (ghi nguyên văn vào kết quả):**

    {dinh_nghia}

    **Dự đoán chưa ghép:**

    {dinh_nghia_fp}

    - **ẩn danh:** {anh_danh}
    - **Mã kết quả của bảng này:** {ma_ket_qua}. Chờ trưởng nhóm chốt (`N/A`, không tạo thư mục): {cho_chot}. F, I: chờ trưởng nhóm chốt.
    - **Chưa đo:** kiểm định thống kê cặp giữa các mã. Dự đoán đã lưu không có mã luật, nên không truy vết `rule_id` (dùng `nguon` và `co`).

    **Lưu ý về số:** dữ liệu là bộ tài liệu thật đã dùng ở đợt kiểm định 10/12 (toàn bộ làm tập kiểm thử): số là **thăm dò**, không phải CK07g.
    """.format(ten_nb=ten_nb, bang=bang, ten_bang=thuc_nghiem.BANG[bang][0], nguon=thuc_nghiem.RUN_ID_CHUNG,
               ma_can=", ".join(ma_can), noi_dung=noi_dung, dinh_nghia=dinh_nghia.replace("\n", "\n    "),
               dinh_nghia_fp=dinh_nghia_fp.replace("\n", "\n    "), anh_danh=tb5.DINH_NGHIA_ANH_DANH, ma_ket_qua=ma_ket_qua,
               cho_chot=cho_chot))
    md("tn-config-note", """
    ## 1. Cấu hình phiên

    `MA_CAN` là các mã của Bảng 1 cần tải và kiểm (cố định theo bảng, không sửa). `NGUON_RUN_ID` là phiên của Bảng 1 cần dùng lại; kết quả
    {ten_nb} lưu dưới cùng tên phiên. `NGUON_LOCAL_DIR` (mặc định `None`): đặt đường dẫn một thư mục trong kernel chứa các tệp nguồn nếu
    bạn đã chép sẵn, khi đó không tải từ Drive.
    """.format(ten_nb=ten_nb))
    code("tn-config", '''
    import base64, hashlib, io, json, platform, sys, zipfile
    from pathlib import Path, PurePosixPath

    if not (3, 11) <= sys.version_info[:2] <= (3, 13):
        raise RuntimeError("Notebook hỗ trợ Python 3.11–3.13; chọn kernel tương ứng.")
    BASE = Path("/content/viguard-thuc-nghiem") if Path("/content").is_dir() else Path.cwd() / "eval/runs/thuc-nghiem"
    BASE.mkdir(parents=True, exist_ok=True)
    BANG = __BANG__
    MA_CAN = __MA_CAN__   # các mã Bảng 1 cần dùng (cố định theo bảng)
    NOTEBOOK_ID = __NOTEBOOK_ID__
    BANG_DIR = __BANG_DIR__
    NGUON_RUN_ID = "__NGUON_RUN_ID__"   # phiên của Bảng 1 cần dùng lại
    RUN_ID = NGUON_RUN_ID                 # kết quả lưu dưới cùng tên phiên
    DRIVE_PARENT_ID = "10nAwUDnwoSxJvzAi2xsaewhoAc0QvkIE"   # thư mục cha chứa ViGuard-thuc-nghiem/<bảng>/...
    NGUON_LOCAL_DIR = None        # hoặc đường dẫn thư mục trong kernel chứa B1-<mã>_du-doan_PRIVATE.zip và B1-<mã>_manifest.json
    SAVE_TO_DRIVE = True
    SEED = 2026
    BOOTSTRAP = 2000              # không dùng ở Bảng 5, 6, 8 (chưa có kiểm định); ghi vào cấu hình cho thống nhất
    ENGINE_LOCK_TONG = __KHOA_TONG__   # băm khóa cấu hình engine lúc dựng notebook (chỉ để đối chiếu với nguồn)
    print("Phiên nguồn:", NGUON_RUN_ID, "| notebook:", NOTEBOOK_ID, "| mã nguồn:", MA_CAN, "| kernel:", platform.python_version(),
          platform.system())
    print("F, I: chờ trưởng nhóm chốt (N/A).")
    '''.replace("__BANG__", repr(bang)).replace("__MA_CAN__", json.dumps(list(ma_can)))
         .replace("__NOTEBOOK_ID__", json.dumps(ten_nb)).replace("__BANG_DIR__", json.dumps(bang_dir, ensure_ascii=False))
         .replace("__NGUON_RUN_ID__", thuc_nghiem.RUN_ID_CHUNG).replace("__KHOA_TONG__", repr(khoa_tong)))
    payload = source_payload(extra=("thuc_nghiem_b2_b7.py", "thuc_nghiem_b5_b6_b8.py"))
    digest = hashlib.sha256(payload).hexdigest()
    md("tn-source-note", """
    ## 2. Khôi phục mã đi kèm notebook

    Ghi mã nguồn vào thư mục riêng theo SHA-256 (không đọc Drive). Không có dữ liệu thật trong gói.
    """)
    code("tn-source", '''
    PAYLOAD_SHA256 = "__PAYLOAD_SHA256__"
    PAYLOAD_B64 = "__PAYLOAD_B64__"
    packed = base64.b64decode(PAYLOAD_B64, validate=True)
    if hashlib.sha256(packed).hexdigest() != PAYLOAD_SHA256:
        raise ValueError("Mã nhúng sai SHA-256; mở lại notebook gốc.")
    CODE = BASE / "source" / PAYLOAD_SHA256
    CODE.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(packed)) as archive:
        for entry in archive.infolist():
            rel = PurePosixPath(entry.filename)
            if rel.is_absolute() or ".." in rel.parts or any(":" in p for p in rel.parts):
                raise ValueError("Đường dẫn mã nhúng không an toàn.")
            target = CODE.joinpath(*rel.parts)
            if not target.resolve().is_relative_to(CODE.resolve()):
                raise ValueError("Mã nhúng đi ra ngoài thư mục nguồn.")
            data = archive.read(entry)
            if target.exists() and target.read_bytes() != data:
                raise ValueError("Mã của phiên này đã bị sửa; dùng notebook mới để tính.")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
    SOURCE_MANIFEST = json.loads((CODE / "embedded_manifest.json").read_text(encoding="utf-8"))
    for rel, expected in SOURCE_MANIFEST["files_sha256"].items():
        if hashlib.sha256((CODE / rel).read_bytes()).hexdigest() != expected:
            raise ValueError("Mã nhúng không đúng hash: " + rel)
    WORK = BASE / "work" / (NOTEBOOK_ID + "-" + PAYLOAD_SHA256[:16])
    WORK.mkdir(parents=True, exist_ok=True)
    RUN_DIR = BASE / "results" / (RUN_ID + "-" + NOTEBOOK_ID)
    NGUON_DIR = Path(NGUON_LOCAL_DIR) if NGUON_LOCAL_DIR else BASE / "nguon" / NGUON_RUN_ID
    SETTINGS_PATH = WORK / (RUN_ID + ".json")
    def save_settings():
        """Đọc lại các biến cấu hình mỗi lần: sửa biến rồi chạy lại bước là có hiệu lực."""
        settings = {"work": str(WORK), "run_dir": str(RUN_DIR), "nguon_dir": str(NGUON_DIR), "bang": BANG,
                    "ma_list": list(MA_CAN), "run_id": RUN_ID, "nguon_run_id": NGUON_RUN_ID, "bootstrap": BOOTSTRAP,
                    "seed": SEED, "payload_sha256": PAYLOAD_SHA256, "engine_lock_tong": ENGINE_LOCK_TONG}
        SETTINGS_PATH.write_text(json.dumps(settings, ensure_ascii=False, indent=2), encoding="utf-8")
        return settings
    save_settings()
    print("Mã:", CODE)
    print("Nguồn:", NGUON_DIR)
    print("Kết quả:", RUN_DIR)
    print("Nguồn nhúng:", len(SOURCE_MANIFEST["files_sha256"]), "tệp; không có dữ liệu thật.")
    '''.replace("__PAYLOAD_SHA256__", digest).replace("__PAYLOAD_B64__", base64.b64encode(payload).decode()))
    md("tn-env-note", """
    ## 3. Môi trường tối thiểu

    Chỉ dùng Python của kernel (thư viện chuẩn; không venv, không cài gói, không GPU, không nạp mô hình). Ghi phiên bản Python vào manifest.
    """)
    code("tn-env", '''
    sys.path.insert(0, str(CODE / "eval"))
    import thuc_nghiem_b2_b7 as tb
    import thuc_nghiem_b5_b6_b8 as tb5
    print("MÔI TRƯỜNG QUA. Python", platform.python_version(), "| không tạo môi trường ảo, không GPU, không mô hình.")
    ''')
    md("tn-drive-note", """
    ## 4. Đăng nhập Drive và tải nguồn (chỉ đọc)

    Đăng nhập Drive **một lần** (bước lưu kết quả dùng lại kết nối này). Phần tải chỉ **đọc** `ViGuard-thuc-nghiem/Bảng 1 - .../B1-<mã> - .../<phiên nguồn>/`
    và chỉ lấy `B1-<mã>_du-doan_PRIVATE.zip` và `B1-<mã>_manifest.json` của các mã trong `MA_CAN`: không tạo, không xóa, không đổi quyền.
    Tệp PRIVATE chỉ ở kernel của bạn.
    """)
    code("tn-drive", '''
    DRIVE_SERVICE = None
    if SAVE_TO_DRIVE or not NGUON_LOCAL_DIR:
        from google.colab import auth
        import google.auth
        from googleapiclient.discovery import build
        auth.authenticate_user()
        credentials, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/drive"])
        DRIVE_SERVICE = build("drive", "v3", credentials=credentials, cache_discovery=False)
    if NGUON_LOCAL_DIR:
        print("Dùng nguồn trên máy:", NGUON_DIR, "(không tải Drive).")
    else:
        tb.tai_nguon_tu_drive(DRIVE_SERVICE, DRIVE_PARENT_ID, tb5.ma_can(BANG), NGUON_RUN_ID, NGUON_DIR)
        print("ĐÃ TẢI NGUỒN từ Drive →", NGUON_DIR)
    ''')
    md("tn-kiem-note", """
    ## 5. Kiểm nguồn

    Dùng đúng hàm của Bảng 2, 7: tính lại băm dự đoán và so với manifest; so id, băm văn bản, băm đáp án và manifest giữa các mã. Chỉ chuyển
    bước khi báo **KIỂM NGUỒN QUA**. Sai thì dừng và liệt kê mọi lỗi; không tính gì.
    """)
    code("tn-kiem", '''
    nguon, bao_cao_kiem = tb5.kiem(save_settings())
    ''')
    md("tn-tinh-note", """
    ## 6. Tính và ghi tệp

    Mỗi mã kết quả ({ma_ket_qua}): `B{bang}-<mã>_ket-qua.json`, `_ket-qua.csv`, `_manifest.json` (không có chữ tài liệu). Cấp bảng: tệp tổng hợp,
    `B{bang}_bang-chung_<RUN_ID>_PRIVATE.csv` (chỉ lưu Drive) và **`B{bang}_ket-qua_<RUN_ID>.zip`** (đúng cây thư mục
    `{bang_dir}/B{bang}-<mã> - <mô tả>/ket-qua/...`, không có PRIVATE). Trước khi ghi, **phép kiểm khớp** so số OK, số dòng FP, số KIN/MOT_PHAN/LO
    với `counts`/`protection` tính lại từ bản ghi; lệch thì dừng.
    """.format(bang=bang, bang_dir=bang_dir, ma_ket_qua=ma_ket_qua))
    code("tn-tinh", '''
    TONG_HOP, ZIP_KET_QUA = tb5.tinh(save_settings())
    ''')
    md("tn-save-note", """
    ## 7. Lưu vào Drive

    Mỗi mã kết quả: ba tệp lên `ViGuard-thuc-nghiem/{bang_dir}/<B{bang}-mã - mô tả>/<RUN_ID>/`; tệp tổng hợp, zip và tệp bằng chứng PRIVATE lên
    `ViGuard-thuc-nghiem/{bang_dir}/<RUN_ID>/`; kiểm MD5. Sau đó **tải `B{bang}_ket-qua_<RUN_ID>.zip` về và giải nén một lần vào thư mục
    `ViGuard-thuc-nghiem\\`** trên máy: các tệp tự vào đúng `<bảng>/<mã>/ket-qua/`. Tệp PRIVATE giữ trên Drive, không chia sẻ.
    """.format(bang=bang, bang_dir=bang_dir))
    code("tn-save", '''
    if not SAVE_TO_DRIVE:
        print("SAVE_TO_DRIVE = False: bỏ qua lưu Drive; kết quả ở", RUN_DIR)
    else:
        receipt = tb5.luu_drive(DRIVE_SERVICE, DRIVE_PARENT_ID, BANG, RUN_ID, RUN_DIR)
        (RUN_DIR / ("drive_receipt_" + NOTEBOOK_ID + ".json")).write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
        for ma, r in receipt["ma"].items():
            print("ĐÃ LƯU", ma, "· CHECKSUM ĐÚNG:", r["path"])
        print("ĐÃ LƯU tổng hợp + zip + bằng chứng PRIVATE · CHECKSUM ĐÚNG:", receipt["tong_hop"]["url"])
        print("Mã chưa có kết quả (không tải):", receipt["bo_qua"] or "không")
        print("Tải", "B" + str(BANG) + "_ket-qua_" + RUN_ID + ".zip", "về rồi giải nén vào thư mục ViGuard-thuc-nghiem trên máy.")
    ''')
    return {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3 (Colab)",
                "language": "python", "name": "python3"}, "language_info": {"name": "python"}},
            "nbformat": 4, "nbformat_minor": 5}


BANG_B3_B4 = (3, 4)          # TN05: Bảng 3 (hiệu năng, CPU) và Bảng 4 (đóng góp từng thành phần, GPU)
EXTRA_B3 = ("thuc_nghiem_b2_b7.py", "thuc_nghiem_thay_tam.py", "thuc_nghiem_b3.py")
EXTRA_B4 = ("thuc_nghiem_b2_b7.py", "thuc_nghiem_b5_b6_b8.py", "thuc_nghiem_thay_tam.py", "thuc_nghiem_b4.py")


class _Khung:
    """Cấp `md` và `code` thêm ô vào một notebook (dùng chung cho các trình dựng Bảng 3, 4)."""

    def __init__(self):
        self.cells = []

    def add(self, kind, name, source):
        source = textwrap.dedent(source).strip() + "\n"
        cell = {"cell_type": kind, "id": name, "metadata": {}, "source": source.splitlines(keepends=True)}
        if kind == "code":
            ast.parse(source, filename=name)
            cell.update(execution_count=None, outputs=[])
        self.cells.append(cell)

    def md(self, name, source):
        self.add("markdown", name, source)

    def code(self, name, source):
        self.add("code", name, source)

    def notebook(self):
        return {"cells": self.cells, "metadata": {"kernelspec": {"display_name": "Python 3 (Colab)", "language": "python",
                                                                    "name": "python3"}, "language_info": {"name": "python"}},
                "nbformat": 4, "nbformat_minor": 5}


def _o_ma_nhung(k, extra):
    """Ô giải nén mã nhúng (SHA-256) và ghi `save_settings` cho notebook Bảng 3, 4."""
    payload = source_payload(extra=extra)
    digest = hashlib.sha256(payload).hexdigest()
    k.md("tn-source-note", """
    ## 2. Khôi phục mã đi kèm notebook

    Ghi mã nguồn vào thư mục riêng theo SHA-256 (không đọc Drive). Không có dữ liệu thật trong gói. Mã này là một phần của khóa engine:
    đổi mã nhận diện (thư mục `engine/`) thì khóa không khớp và notebook từ chối chạy.
    """)
    k.code("tn-source", '''
    PAYLOAD_SHA256 = "__PAYLOAD_SHA256__"
    PAYLOAD_B64 = "__PAYLOAD_B64__"
    packed = base64.b64decode(PAYLOAD_B64, validate=True)
    if hashlib.sha256(packed).hexdigest() != PAYLOAD_SHA256:
        raise ValueError("Mã nhúng sai SHA-256; mở lại notebook gốc.")
    CODE = BASE / "source" / PAYLOAD_SHA256
    CODE.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(packed)) as archive:
        for entry in archive.infolist():
            rel = PurePosixPath(entry.filename)
            if rel.is_absolute() or ".." in rel.parts or any(":" in p for p in rel.parts):
                raise ValueError("Đường dẫn mã nhúng không an toàn.")
            target = CODE.joinpath(*rel.parts)
            if not target.resolve().is_relative_to(CODE.resolve()):
                raise ValueError("Mã nhúng đi ra ngoài thư mục nguồn.")
            data = archive.read(entry)
            if target.exists() and target.read_bytes() != data:
                raise ValueError("Mã của phiên này đã bị sửa; dùng notebook mới để đo.")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
    SOURCE_MANIFEST = json.loads((CODE / "embedded_manifest.json").read_text(encoding="utf-8"))
    for rel, expected in SOURCE_MANIFEST["files_sha256"].items():
        if hashlib.sha256((CODE / rel).read_bytes()).hexdigest() != expected:
            raise ValueError("Mã nhúng không đúng hash: " + rel)
    WORK = BASE / "work" / (NOTEBOOK_ID + "-" + PAYLOAD_SHA256[:16])
    WORK.mkdir(parents=True, exist_ok=True)
    RUN_DIR = BASE / "results" / (RUN_ID + "-" + NOTEBOOK_ID)
    MODEL_ROOT = BASE / "models"
    NGUON_DIR = Path(NGUON_LOCAL_DIR) if NGUON_LOCAL_DIR else BASE / "nguon" / NGUON_RUN_ID
    SETTINGS_PATH = WORK / (RUN_ID + ".json")
    def save_settings():
        """Đọc lại các biến cấu hình mỗi lần: sửa biến rồi chạy lại bước là có hiệu lực."""
        settings = {"work": str(WORK), "run_dir": str(RUN_DIR), "model_root": str(MODEL_ROOT), "nguon_dir": str(NGUON_DIR),
                    "bang": BANG, "ma_list": list(MA_LIST), "run_id": RUN_ID, "nguon_run_id": NGUON_RUN_ID, "bootstrap": BOOTSTRAP,
                    "seed": SEED, "payload_sha256": PAYLOAD_SHA256, "engine_lock_tong": ENGINE_LOCK_TONG, "device": DEVICE,
                    "second_detector": bool(set(MA_LIST) & CAN_OPENMED), "so_luong": SO_LUONG, "so_luot_warm": SO_LUOT_WARM}
        SETTINGS_PATH.write_text(json.dumps(settings, ensure_ascii=False, indent=2), encoding="utf-8")
        return settings
    save_settings()
    print("Mã:", CODE)
    print("Nguồn (Bảng 1):", NGUON_DIR)
    print("Kết quả:", RUN_DIR)
    print("Nguồn nhúng:", len(SOURCE_MANIFEST["files_sha256"]), "tệp; không có dữ liệu thật.")
    '''.replace("__PAYLOAD_SHA256__", digest).replace("__PAYLOAD_B64__", base64.b64encode(payload).decode()))


def _o_moi_truong(k, *, cpu, co_presidio):
    """Ô môi trường sạch (venv), kiểm GPU/CPU, Presidio (Bảng 3) và tải mô hình."""
    k.md("tn-env-note", """
    ## 3. Môi trường sạch

    Venv riêng, Torch ({loai}) từ kho chính thức, thư viện ghim theo `constraints.txt`; không đụng thư viện của kernel Colab.
    Lần đầu mất vài phút. Chỉ chuyển bước khi báo **MÔI TRƯỜNG QUA**. Mọi bước dùng mô hình chạy trong venv này, qua hàm `run_script`.
    """.format(loai="bản CPU" if cpu else "CUDA nếu runtime có GPU"))
    k.code("tn-env", '''
    env_hash = hashlib.sha256((CODE / "constraints.txt").read_bytes() +
        (CODE / "eval/requirements-benchmark.txt").read_bytes() + sys.version.encode() + DEVICE.encode()).hexdigest()[:16]
    ENV_DIR = BASE / "environments" / env_hash
    PYTHON = ENV_DIR / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not PYTHON.exists() or not (ENV_DIR / "pyvenv.cfg").is_file():
        venv.EnvBuilder(with_pip=False, system_site_packages=False).create(ENV_DIR)
    CHILD_ENV = os.environ.copy()
    for name in ("PYTHONPATH", "PYTHONHOME", "HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "HF_HUB_CACHE"):
        CHILD_ENV.pop(name, None)
    CHILD_ENV.update(PYTHONNOUSERSITE="1", PYTHONIOENCODING="utf-8", MPLBACKEND="Agg", PYTHONHASHSEED=str(SEED), CUBLAS_WORKSPACE_CONFIG=":4096:8")
    def command(argv, log_name):
        log_path = WORK / log_name
        with log_path.open("w", encoding="utf-8") as log:
            with subprocess.Popen([str(v) for v in argv], env=CHILD_ENV, cwd=CODE,
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                    encoding="utf-8", errors="replace", bufsize=1) as process:
                try:
                    for line in process.stdout:
                        print(line, end="", flush=True)
                        log.write(line)
                    returncode = process.wait()
                except BaseException:
                    process.terminate()
                    process.wait()
                    raise
        if returncode:
            raise RuntimeError(f"Bước chạy chưa qua (exit={returncode}). Log: {log_path}. Dừng, chưa chạy bước tiếp.")
    pip_ready = subprocess.run([str(PYTHON), "-I", "-m", "pip", "--version"],
        env=CHILD_ENV, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
    if not pip_ready:
        command([sys.executable, "-m", "pip", "--python", ENV_DIR, "install", "pip"], "bootstrap_pip.log")
    command([PYTHON, "-I", "-m", "pip", "--version"], "verify_pip.log")
    if not (ENV_DIR / "installed.ok").is_file():
        torch_pin = next(line.strip() for line in (CODE / "constraints.txt").read_text(encoding="utf-8").splitlines()
                         if line.startswith("torch=="))
        torch_args = [] if DEVICE == "cuda" else ["--index-url", "https://download.pytorch.org/whl/cpu"]   # GPU: bản mặc định trên PyPI đã kèm CUDA
        command([PYTHON, "-I", "-X", "utf8", "-m", "pip", "install", torch_pin, *torch_args], "install_torch.log")
        command([PYTHON, "-I", "-X", "utf8", "-m", "pip", "install", "-c", CODE / "constraints.txt",
                 "-r", CODE / "eval/requirements-benchmark.txt"], "install_libraries.log")
        command([PYTHON, "-I", "-X", "utf8", "-m", "pip", "check"], "pip_check.log")
        (ENV_DIR / "installed.ok").write_text(env_hash, encoding="utf-8")
    def step(name):
        """Bước môi trường/mô hình của notebook_worker."""
        save_settings()
        command([PYTHON, "-I", "-X", "utf8", "-u", CODE / "eval/notebook_worker.py", name, "--settings", SETTINGS_PATH],
                "step_" + name + ".log")
    def run_script(script, name, *extra):
        """Chạy một bước của eval/<script> trong venv, với cấu hình hiện tại."""
        save_settings()
        command([PYTHON, "-I", "-X", "utf8", "-u", CODE / "eval" / script, name, "--settings", SETTINGS_PATH, *extra],
                "run_" + script.replace(".py", "") + "_" + name + ".log")
    step("imports")
    print("MÔI TRƯỜNG QUA. Python riêng:", PYTHON)
    ''')
    if cpu:
        k.code("tn-gpu", '''
        # Bảng 3 đo trên CPU: mọi tiến trình con đặt CUDA_VISIBLE_DEVICES rỗng. Có GPU trong runtime thì chỉ cảnh báo (vẫn đo trên CPU).
        if shutil.which("nvidia-smi"):
            print("CẢNH BÁO: runtime này có GPU. Bảng 3 vẫn đo trên CPU (CUDA_VISIBLE_DEVICES rỗng), nhưng nên chọn runtime CPU thuần "
                  "để số đo phản ánh máy không có GPU.")
        print("CPU:", os.cpu_count(), "luồng logic | SO_LUONG =", SO_LUONG, "| SO_LUOT_WARM =", SO_LUOT_WARM)
        ''')
    else:
        k.code("tn-gpu", '''
        # Bảng 4 chạy GLiNER và OpenMed trên GPU như Bảng 1. Không có GPU thì chỉ cảnh báo (chạy được nhưng chậm hơn nhiều).
        if shutil.which("nvidia-smi"):
            subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv"], check=False)
        else:
            print("CẢNH BÁO: không thấy nvidia-smi (runtime không có GPU?). Chạy được trên CPU nhưng chậm hơn nhiều.")
        try:
            command([PYTHON, "-I", "-c",
                     "import torch; ok = torch.cuda.is_available(); "
                     "print('torch', torch.__version__, '| cuda khả dụng:', ok, '|', torch.cuda.get_device_name(0) if ok else 'không có GPU')"],
                    "gpu_check.log")
        except RuntimeError as error:
            print("CẢNH BÁO: không kiểm được torch.cuda trong venv:", error)
        ''')
    if co_presidio:
        k.md("tn-presidio-note", """
        ## 4. Cài Presidio (chỉ khi `MA_LIST` có C)

        `presidio-analyzer` và `spacy` theo `constraints.txt`, mô hình spaCy `en_core_web_lg-3.8.0` từ bản phát hành chính thức, **kiểm SHA-256**
        của tệp wheel. Chạy ô này **trước** bước mô hình. Cài lỗi thì chỉ cảnh báo: mã C sẽ báo lỗi khi đo, các mã khác vẫn đo.
        """)
        k.code("tn-presidio", '''
        PRESIDIO_REQS = __PRESIDIO_REQS__
        PRESIDIO_OK = False
        if "C" in MA_LIST:
            marker = ENV_DIR / "presidio.ok"
            try:
                if not marker.is_file():
                    command([PYTHON, "-I", "-X", "utf8", "-m", "pip", "install", "-c", CODE / "constraints.txt", *PRESIDIO_REQS],
                            "install_presidio.log")
                    command([PYTHON, "-I", "-X", "utf8", "-m", "pip", "check"], "pip_check_presidio.log")
                    marker.write_text("\\n".join(PRESIDIO_REQS), encoding="utf-8")
                command([PYTHON, "-I", "-c", "import presidio_analyzer, spacy; spacy.load('en_core_web_lg'); "
                         "from importlib.metadata import version as v; "
                         "print('PRESIDIO QUA:', v('presidio-analyzer'), '| spacy', v('spacy'), '| en_core_web_lg', v('en_core_web_lg'))"],
                        "presidio_check.log")
                PRESIDIO_OK = True
            except RuntimeError as error:
                print("CẢNH BÁO: cài hoặc nạp Presidio lỗi; mã C sẽ báo lỗi khi đo, các mã khác vẫn đo.", error)
        else:
            print("MA_LIST không có C: bỏ qua cài Presidio.")
        '''.replace("__PRESIDIO_REQS__", json.dumps(PRESIDIO_REQS, indent=4).replace("\n", "\n        ")))
    k.md("tn-models-note", """
    ## {n}. Tải và kiểm mô hình

    Tải đúng revision đã ghim (`scripts/tai_mo_hinh.py`) của GLiNER `gliner_multi-v2.1`, tokenizer mdeberta và, nếu có OpenMed, `openmed-pii-vi`;
    kiểm SHA-256 theo `scripts/mo_hinh.sha256`; nạp ngoại tuyến và khởi động bằng câu tổng hợp (chưa chạm dữ liệu). Chỉ chuyển bước khi báo
    **MÔ HÌNH QUA**. Sau bước này mọi lần nạp mô hình đều ngoại tuyến.
    """.format(n=5 if co_presidio else 4))
    k.code("tn-models", '''
    if set(MA_LIST) & CAN_MO_HINH:
        step("models")
        print("Thông tin tokenizer:", json.loads((WORK / "tokenizer_ok.json").read_text(encoding="utf-8")))
    else:
        print("MA_LIST không có mã dùng GLiNER/OpenMed: bỏ qua tải mô hình.")
    ''')


def _o_drive_nguon(k, *, n, ma_nguon_expr, ma_nguon_mo_ta):
    k.md("tn-drive-note", """
    ## {n}. Đăng nhập Drive và tải nguồn (chỉ đọc)

    Đăng nhập Drive **một lần** (bước lưu kết quả dùng lại kết nối này). Phần tải chỉ **đọc** `ViGuard-thuc-nghiem/Bảng 1 - .../B1-<mã> - .../<phiên nguồn>/`
    và chỉ lấy `B1-<mã>_du-doan_PRIVATE.zip` và `B1-<mã>_manifest.json` của các mã {mo_ta}: không tạo, không xóa, không đổi quyền.
    Tệp PRIVATE (có chữ tài liệu) chỉ ở kernel của bạn. **Không tải lại thư mục dữ liệu, không đọc lại nhãn**: văn bản và đáp án lấy từ gói này.
    """.format(n=n, mo_ta=ma_nguon_mo_ta))
    k.code("tn-drive", '''
    if set(MA_LIST) & CAN_MO_HINH and not (WORK / "preflight_ok.json").is_file():
        raise RuntimeError("Chạy bước tải và kiểm mô hình trước.")
    sys.path.insert(0, str(CODE / "eval"))
    import thuc_nghiem_b2_b7 as tb
    DRIVE_SERVICE = None
    if SAVE_TO_DRIVE or not NGUON_LOCAL_DIR:
        from google.colab import auth
        import google.auth
        from googleapiclient.discovery import build
        auth.authenticate_user()
        credentials, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/drive"])
        DRIVE_SERVICE = build("drive", "v3", credentials=credentials, cache_discovery=False)
    MA_NGUON = __MA_NGUON__
    if NGUON_LOCAL_DIR:
        print("Dùng nguồn trên máy:", NGUON_DIR, "(không tải Drive).")
    else:
        tb.tai_nguon_tu_drive(DRIVE_SERVICE, DRIVE_PARENT_ID, MA_NGUON, NGUON_RUN_ID, NGUON_DIR)
        print("ĐÃ TẢI NGUỒN từ Drive →", NGUON_DIR)
    '''.replace("__MA_NGUON__", ma_nguon_expr))


def build_notebook_b3(khoa_tong=None):
    """Notebook Bảng 3 (Hiệu năng, CPU): dùng lại văn bản và đáp án của gói dự đoán Bảng 1; mỗi mã một tiến trình con ép CPU."""
    import thuc_nghiem_b3 as t3

    k = _Khung()
    bang_dir = thuc_nghiem.thu_muc_bang_ten(3)
    dn = "\n".join(f"- **{kh}**: {v}" for kh, v in t3.DINH_NGHIA_B3.items())
    k.md("tn-intro", """
    # ViGuard · thực nghiệm B3: Bảng 3 · Hiệu năng (CPU)

    Theo mục VII, IX, X của `ViGuard_Prompt_Claude_Pro_v3_Benchmark.md`. **Chạy trên runtime CPU của Colab** (Runtime → Change runtime type →
    CPU; có GPU thì vẫn đo trên CPU nhưng notebook cảnh báo). Mỗi mã R, A, B, C, D, E, G, Hp chạy **đúng runner của Bảng 1, ép CPU**, trong
    **một tiến trình con riêng**, lần lượt, trên đúng bộ tài liệu của Bảng 1: văn bản và đáp án lấy từ `B1-<mã>_du-doan_PRIVATE.zip` trên Drive
    (kiểm nguồn như Bảng 2, 7), **không tải lại dữ liệu, không đọc lại nhãn**. Agent không đọc tài liệu của bạn; log chỉ có số đếm và thời gian.
    F, I: chờ trưởng nhóm chốt, ghi `N/A`.

    **Thời gian chạy ước tính (chưa đo): khoảng 1,5 đến 3 giờ** trên CPU Colab 2 vCPU: cài môi trường và tải mô hình 10-15 phút, rồi
    mỗi mã dùng GLiNER hoặc OpenMed xử lý 49 tài liệu trên CPU (G và Hp chạy cả hai mô hình nên lâu nhất). Có thể giảm `MA_LIST` để chạy một phần.
    Mã đã có kết quả đo trong phiên thì bước đo in "đã có" và bỏ qua (đo lại bằng cách xóa thư mục kết quả của phiên).

    **Thứ tự chạy** (mỗi bước chặn bước sau nếu chưa qua):
    1. cấu hình → mã nhúng → môi trường sạch (CPU) → cài Presidio (chỉ khi có C) → tải và kiểm SHA mô hình
    2. đăng nhập Drive và tải nguồn Bảng 1 → **chuẩn bị** (kiểm nguồn, khóa engine) → **làm nóng đĩa** → **đo** (mỗi mã một tiến trình con) → **tính** → lưu Drive

    **Cột của bảng tổng hợp (`B3_tong-hop_<RUN_ID>.csv/.json`):** Nạp model (s), Xử lý cold (s), Xử lý warm (s/tài liệu trung vị; s/1000 từ), RAM đỉnh (MB),
    CPU (%), Ghi chú; thêm trung bình, p90, tài liệu/phút, RAM sau nạp, số luồng, khớp Bảng 1, TP/FP/FN/F2. Bảng theo bước (R, D, E, Hp):
    `B3_theo-buoc_<RUN_ID>.csv`. Mỗi mã có `B3-<mã>_ket-qua.json`, `_ket-qua.csv`, `_manifest.json` (phần cứng, số luồng, số lượt, đĩa nóng,
    không mạng, phiên bản thư viện); zip `B3_ket-qua_<RUN_ID>.zip` (không có PRIVATE; không có tệp PRIVATE mới).

    **Định nghĩa (ghi nguyên văn vào kết quả):**

    {dinh_nghia}

    **Lưu ý:** hiệu năng phụ thuộc phần cứng của runtime; chỉ so các mã trong cùng một lần chạy. Số chất lượng (TP/FP/FN, F2) chỉ để kiểm tra
    kết quả CPU có khớp Bảng 1 (GPU) không; không phải số đo mới. Dữ liệu là bộ đã dùng ở đợt kiểm định 10/12: thăm dò, không phải CK07g.
    """.format(dinh_nghia=dn.replace("\n", "\n    ")))
    k.md("tn-config-note", """
    ## 1. Cấu hình phiên

    `MA_LIST` là các mã sẽ đo (sửa được). `NGUON_RUN_ID` là phiên của Bảng 1 cần dùng lại; kết quả B3 lưu dưới cùng tên phiên.
    `SO_LUONG` là số luồng cố định cho mọi mã (mặc định: số CPU logic của runtime). `SO_LUOT_WARM` là số lượt chạy lại toàn bộ tài liệu
    sau lần cold (mặc định 1). `NGUON_LOCAL_DIR` (mặc định `None`): đặt đường dẫn nếu bạn đã chép sẵn các tệp nguồn Bảng 1 vào kernel.
    """)
    k.code("tn-config", '''
    import base64, hashlib, io, json, os, platform, shutil, subprocess, sys, venv, zipfile
    from pathlib import Path, PurePosixPath

    if not (3, 11) <= sys.version_info[:2] <= (3, 13):
        raise RuntimeError("Notebook hỗ trợ Python 3.11–3.13; chọn kernel tương ứng.")
    BASE = Path("/content/viguard-thuc-nghiem") if Path("/content").is_dir() else Path.cwd() / "eval/runs/thuc-nghiem"
    BASE.mkdir(parents=True, exist_ok=True)
    BANG = 3
    MA_LIST = __MA_LIST__   # sửa được; F, I chờ trưởng nhóm chốt nên bị bỏ qua
    NOTEBOOK_ID = "B3"
    BANG_DIR = __BANG_DIR__
    NGUON_RUN_ID = "__NGUON_RUN_ID__"   # phiên của Bảng 1 cần dùng lại
    RUN_ID = NGUON_RUN_ID                 # kết quả lưu dưới cùng tên phiên
    DRIVE_PARENT_ID = "10nAwUDnwoSxJvzAi2xsaewhoAc0QvkIE"   # thư mục cha chứa ViGuard-thuc-nghiem/<bảng>/...
    NGUON_LOCAL_DIR = None        # hoặc đường dẫn thư mục trong kernel chứa B1-<mã>_du-doan_PRIVATE.zip và B1-<mã>_manifest.json
    SAVE_TO_DRIVE = True
    SEED = 2026
    BOOTSTRAP = 2000              # không dùng ở Bảng 3 (không kiểm định); ghi cho thống nhất
    DEVICE = "cpu"                # Bảng 3 đo trên CPU: cố định
    SO_LUONG = os.cpu_count() or 1
    SO_LUOT_WARM = 1
    CAN_MO_HINH = {"A", "B", "D", "E", "G", "Hp"}   # cần tải và kiểm SHA GLiNER/OpenMed
    CAN_OPENMED = {"A", "D", "G", "Hp"}
    CHO_CHOT = ("F", "I")
    ENGINE_LOCK_TONG = __KHOA_TONG__   # băm khóa cấu hình engine lúc dựng notebook (eval/khoa_cau_hinh_lai.py --kiem)
    print("Phiên nguồn:", NGUON_RUN_ID, "| notebook:", NOTEBOOK_ID, "| MA_LIST:", MA_LIST, "| kernel:", platform.python_version(),
          platform.system(), "| thiết bị: CPU")
    print("F, I: chờ trưởng nhóm chốt (bỏ qua nếu có trong MA_LIST).")
    print("Khóa engine (băm):", ENGINE_LOCK_TONG)
    '''.replace("__MA_LIST__", json.dumps(list(thuc_nghiem.MA_BANG1))).replace("__BANG_DIR__", json.dumps(bang_dir, ensure_ascii=False))
         .replace("__NGUON_RUN_ID__", thuc_nghiem.RUN_ID_CHUNG).replace("__KHOA_TONG__", repr(khoa_tong)))
    _o_ma_nhung(k, EXTRA_B3)
    _o_moi_truong(k, cpu=True, co_presidio=True)
    _o_drive_nguon(k, n=6, ma_nguon_expr="tb.ma_hop_le(MA_LIST)", ma_nguon_mo_ta="trong `MA_LIST`")
    k.md("tn-chuan-bi-note", """
    ## 7. Chuẩn bị: kiểm nguồn và khóa engine

    Dùng đúng hàm kiểm của Bảng 2, 7 (băm dự đoán tính lại khớp manifest, cùng tập tài liệu/đáp án/chính sách giữa các mã) và kiểm khóa engine
    hiện tại **khớp** khóa trong manifest Bảng 1. Sai thì dừng, chưa đo gì. Ghi tài liệu (văn bản + đáp án) vào thư mục làm việc của kernel (PRIVATE,
    không vào kết quả) và băm/TP/FP/FN của Bảng 1 theo mã để so với kết quả CPU. Chỉ chuyển bước khi báo **KIỂM NGUỒN QUA; KHÓA ENGINE KHỚP**.
    """)
    k.code("tn-chuan-bi", '''
    run_script("thuc_nghiem_b3.py", "chuan-bi")
    ''')
    k.md("tn-lam-nong-note", """
    ## 8. Làm nóng đĩa

    Đọc qua mọi tệp mô hình một lần để mọi mã đo khi tệp đã nằm trong bộ nhớ đệm của hệ điều hành: thời gian nạp **không** gồm đọc đĩa lạnh.
    Điều này được ghi vào manifest. Không bảo đảm tuyệt đối (hệ điều hành có thể đẩy bộ nhớ đệm ra nếu RAM chật).
    """)
    k.code("tn-lam-nong", '''
    run_script("thuc_nghiem_b3.py", "lam-nong")
    ''')
    k.md("tn-do-note", """
    ## 9. Đo từng mã trong một tiến trình con riêng

    Mỗi mã chạy trong tiến trình Python riêng (venv), lần lượt, không song song: đặt `CUDA_VISIBLE_DEVICES` rỗng, `OMP_NUM_THREADS` và `MKL_NUM_THREADS`
    bằng `SO_LUONG`, `torch.set_num_threads(SO_LUONG)`, chế độ không mạng. Ghi: thời gian nạp (import, nạp mô hình), RAM sau nạp và RAM đỉnh,
    xử lý tài liệu đầu (cold), các lượt warm (trung vị, trung bình, p90, giây/1000 từ, tài liệu/phút), mức dùng CPU và thời gian theo bước (R, D, E, Hp).
    Có thể chạy lại ô này nếu bị ngắt: mã đã đo được bỏ qua. Một mã lỗi không chặn các mã sau; cuối bước báo mã lỗi.
    """)
    k.code("tn-do", '''
    run_script("thuc_nghiem_b3.py", "do")
    ''')
    k.md("tn-tinh-note", """
    ## 10. Tính và ghi tệp

    Gom kết quả các tiến trình con: tệp từng mã, bảng tổng hợp (10 dòng R, A, B, C, D, E, F, G, Hp, I; F, I = `N/A`; mã chưa đo = `CHƯA ĐO`),
    bảng theo bước và **`B3_ket-qua_<RUN_ID>.zip`** (đúng cây thư mục `{bang_dir}/B3-<mã> - <mô tả>/ket-qua/...`, không có PRIVATE).
    """.format(bang_dir=bang_dir))
    k.code("tn-tinh", '''
    run_script("thuc_nghiem_b3.py", "tinh")
    TONG_HOP_DIR = RUN_DIR / "thuc_nghiem" / ("B" + str(BANG))
    print(sorted(p.name for p in TONG_HOP_DIR.iterdir()))
    ''')
    k.md("tn-save-note", """
    ## 11. Lưu vào Drive

    Mỗi mã: ba tệp lên `ViGuard-thuc-nghiem/{bang_dir}/<B3-mã - mô tả>/<RUN_ID>/`; tệp tổng hợp, bảng theo bước và zip lên
    `ViGuard-thuc-nghiem/{bang_dir}/<RUN_ID>/`; kiểm MD5. Sau đó **tải `B3_ket-qua_<RUN_ID>.zip` về và giải nén một lần vào thư mục
    `ViGuard-thuc-nghiem\\`** trên máy: các tệp tự vào đúng `<bảng>/<mã>/ket-qua/`.
    """.format(bang_dir=bang_dir))
    k.code("tn-save", '''
    if not SAVE_TO_DRIVE:
        print("SAVE_TO_DRIVE = False: bỏ qua lưu Drive; kết quả ở", RUN_DIR)
    else:
        import thuc_nghiem_b3 as t3
        receipt = t3.luu_drive(DRIVE_SERVICE, DRIVE_PARENT_ID, MA_LIST, RUN_ID, RUN_DIR)
        (RUN_DIR / ("drive_receipt_" + NOTEBOOK_ID + ".json")).write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
        for ma, r in receipt["ma"].items():
            print("ĐÃ LƯU", ma, "· CHECKSUM ĐÚNG:", r["path"])
        print("ĐÃ LƯU tổng hợp + theo bước + zip · CHECKSUM ĐÚNG:", receipt["tong_hop"]["url"])
        print("Mã chưa có kết quả (không tải):", receipt["bo_qua"] or "không")
        print("Tải", "B" + str(BANG) + "_ket-qua_" + RUN_ID + ".zip", "về rồi giải nén vào thư mục ViGuard-thuc-nghiem trên máy.")
    ''')
    return k.notebook()


def build_notebook_b4(khoa_tong=None):
    """Notebook Bảng 4 (Đóng góp từng thành phần): tắt lần lượt từng thành phần khỏi H′ trên GPU, so với H′ đầy đủ trong cùng notebook."""
    import thuc_nghiem_b4 as t4

    k = _Khung()
    bang_dir = thuc_nghiem.thu_muc_bang_ten(4)
    dn = "\n".join(f"- **{kh}**: {v}" for kh, v in t4.DINH_NGHIA_B4.items())
    phep = "\n".join(f"- **{ma}** ({'dòng chính' if cha is None else 'dòng phụ của ' + cha}) {ten}: {mo_ta}"
                     for ma in t4.THU_TU_PHEP for ten, cha, mo_ta in [t4.PHEP_TAT[ma]])
    na = "\n".join(f"- **{ma}**: {ly_do}" for ma, ly_do in t4.KHONG_AP_DUNG.items())
    k.md("tn-intro", """
    # ViGuard · thực nghiệm B4: Bảng 4 · Đóng góp từng thành phần

    Theo mục VII, X của `ViGuard_Prompt_Claude_Pro_v3_Benchmark.md`. **Chạy trên runtime GPU T4 như Bảng 1.** Cách đo: **tắt lần lượt từng thành phần
    khỏi H′** ("H′ không có k") rồi so với **H′ đầy đủ chạy trong cùng notebook**, bằng đúng `chuyen_doi` (H′ không có k → H′ đầy đủ) của Bảng 6.
    Văn bản và đáp án lấy từ gói dự đoán của Bảng 1 trên Drive (`B1-Hp` và `B1-D`; kiểm nguồn như Bảng 2, 7), **không tải lại dữ liệu, không đọc lại
    nhãn**. **Không sửa engine**: mỗi phép tắt là công tắc chính sách có sẵn hoặc phép thay tạm thuộc tính module (luôn trả lại). GLiNER và OpenMed
    chạy **một lần** cho mỗi tài liệu (nhớ đệm ở mức lời gọi mô hình thô); mọi xử lý sau mô hình chạy lại dưới từng phép tắt. Agent không đọc tài liệu
    của bạn; log chỉ có số đếm.

    **Thời gian chạy ước tính (chưa đo): khoảng 30 đến 45 phút** trên GPU T4: cài môi trường và tải mô hình 15-20 phút, H′ trên 49 tài liệu vài phút,
    các bản tắt (không gọi lại mô hình) và chấm vài phút. F, I: chờ trưởng nhóm chốt.

    **Kiểm tra trong notebook:** H′ đầy đủ so băm dự đoán với `du_doan_sha256` của B1-Hp; K02 so với B1-D (nếu khác vẫn tính, in chênh TP/FP);
    phép kiểm khớp của Bảng 5, 6, 8 cho H′ đầy đủ và từng bản tắt; hai đẳng thức tổng của mỗi chuyển đổi. Khóa engine hiện tại phải **khớp** khóa
    trong manifest Bảng 1.

    **Các phép tắt (ghi nguyên văn vào manifest):**

    {phep}

    **Không áp dụng (N/A):**

    {na}

    **Định nghĩa:**

    {dinh_nghia}

    **Tệp:** mỗi thành phần `B4-K<nn>_ket-qua.json`, `_ket-qua.csv` (dạng dài như Bảng 6, mã ẩn danh `T01-e###`), `_dong-phu.csv` (nếu có), `_manifest.json`;
    cấp bảng `B4_tong-hop_<RUN_ID>.csv/.json`, `B4_ket-qua_<RUN_ID>.zip` (không PRIVATE) và `B4_bang-chung_<RUN_ID>_PRIVATE.csv` (ánh xạ mã ẩn danh sang chữ;
    **chỉ lên Drive**, không vào zip, không đưa cho agent).

    **Lưu ý:** dữ liệu là bộ đã dùng ở đợt kiểm định 10/12: số là thăm dò, không phải CK07g. Không có kiểm định thống kê.
    """.format(phep=phep.replace("\n", "\n    "), na=na.replace("\n", "\n    "), dinh_nghia=dn.replace("\n", "\n    ")))
    k.md("tn-config-note", """
    ## 1. Cấu hình phiên

    `MA_NGUON` là các mã Bảng 1 cần dùng (cố định: D để kiểm K02, Hp cho văn bản, đáp án và mốc H′ đầy đủ). `NGUON_RUN_ID` là phiên của Bảng 1;
    kết quả B4 lưu dưới cùng tên phiên. `NGUON_LOCAL_DIR` (mặc định `None`): đặt đường dẫn nếu bạn đã chép sẵn các tệp nguồn vào kernel.
    `POLICY = {}` như Bảng 1 (lấy từ manifest nguồn).
    """)
    k.code("tn-config", '''
    import base64, hashlib, io, json, os, platform, shutil, subprocess, sys, venv, zipfile
    from pathlib import Path, PurePosixPath

    if not (3, 11) <= sys.version_info[:2] <= (3, 13):
        raise RuntimeError("Notebook hỗ trợ Python 3.11–3.13; chọn kernel tương ứng.")
    BASE = Path("/content/viguard-thuc-nghiem") if Path("/content").is_dir() else Path.cwd() / "eval/runs/thuc-nghiem"
    BASE.mkdir(parents=True, exist_ok=True)
    BANG = 4
    MA_LIST = ["D", "Hp"]   # mã Bảng 1 cần dùng (cố định theo bảng)
    NOTEBOOK_ID = "B4"
    BANG_DIR = __BANG_DIR__
    NGUON_RUN_ID = "__NGUON_RUN_ID__"   # phiên của Bảng 1 cần dùng lại
    RUN_ID = NGUON_RUN_ID                 # kết quả lưu dưới cùng tên phiên
    DRIVE_PARENT_ID = "10nAwUDnwoSxJvzAi2xsaewhoAc0QvkIE"   # thư mục cha chứa ViGuard-thuc-nghiem/<bảng>/...
    NGUON_LOCAL_DIR = None        # hoặc đường dẫn thư mục trong kernel chứa B1-<mã>_du-doan_PRIVATE.zip và B1-<mã>_manifest.json
    SAVE_TO_DRIVE = True
    SEED = 2026
    BOOTSTRAP = 2000              # không dùng ở Bảng 4 (không kiểm định); ghi cho thống nhất
    DEVICE = "cuda" if shutil.which("nvidia-smi") else "cpu"
    SO_LUONG = os.cpu_count() or 1   # không dùng ở Bảng 4
    SO_LUOT_WARM = 1                 # không dùng ở Bảng 4
    CAN_MO_HINH = {"D", "Hp"}        # luôn cần tải và kiểm SHA GLiNER/OpenMed
    CAN_OPENMED = {"D", "Hp"}
    ENGINE_LOCK_TONG = __KHOA_TONG__   # băm khóa cấu hình engine lúc dựng notebook (eval/khoa_cau_hinh_lai.py --kiem)
    print("Phiên nguồn:", NGUON_RUN_ID, "| notebook:", NOTEBOOK_ID, "| mã nguồn:", MA_LIST, "| kernel:", platform.python_version(),
          platform.system(), "| thiết bị:", DEVICE)
    print("Khóa engine (băm):", ENGINE_LOCK_TONG)
    '''.replace("__BANG_DIR__", json.dumps(bang_dir, ensure_ascii=False)).replace("__NGUON_RUN_ID__", thuc_nghiem.RUN_ID_CHUNG)
         .replace("__KHOA_TONG__", repr(khoa_tong)))
    _o_ma_nhung(k, EXTRA_B4)
    _o_moi_truong(k, cpu=False, co_presidio=False)
    _o_drive_nguon(k, n=5, ma_nguon_expr="tb.ma_hop_le(MA_LIST)", ma_nguon_mo_ta="D và Hp")
    k.md("tn-kiem-note", """
    ## 6. Kiểm nguồn và khóa engine

    Dùng đúng hàm kiểm của Bảng 2, 7 (băm dự đoán tính lại khớp manifest, cùng tập tài liệu/đáp án/chính sách giữa D và Hp) và kiểm khóa engine hiện
    tại **khớp** khóa trong manifest Bảng 1. Sai thì dừng, chưa chạy gì. Chỉ chuyển bước khi báo **KIỂM NGUỒN QUA** và **KHÓA ENGINE KHỚP**.
    """)
    k.code("tn-kiem", '''
    run_script("thuc_nghiem_b4.py", "kiem")
    ''')
    k.md("tn-tinh-note", """
    ## 7. Chạy H′ đầy đủ và các bản tắt, chấm, ghi tệp

    Nạp GLiNER và OpenMed một lần (GPU), chạy H′ đầy đủ trên từng tài liệu (đổ nhớ đệm mô hình), rồi lần lượt các bản tắt; chấm bằng phân tích trạng thái của
    Bảng 5 (HO_TRO của Hp cho mọi bản), kiểm khớp, `chuyen_doi` (bản tắt → H′ đầy đủ), ghi tệp từng thành phần, bảng tổng hợp, tệp bằng chứng PRIVATE và zip.
    **Đóng góp tính bằng tắt từng cái một nên không cộng dồn được.**
    """)
    k.code("tn-tinh", '''
    run_script("thuc_nghiem_b4.py", "tinh")
    TONG_HOP_DIR = RUN_DIR / "thuc_nghiem" / ("B" + str(BANG))
    print(sorted(p.name for p in TONG_HOP_DIR.iterdir()))
    ''')
    k.md("tn-save-note", """
    ## 8. Lưu vào Drive

    Mỗi thành phần: các tệp lên `ViGuard-thuc-nghiem/{bang_dir}/<B4-K.. - mô tả>/<RUN_ID>/`; tệp tổng hợp, zip VÀ tệp bằng chứng PRIVATE lên
    `ViGuard-thuc-nghiem/{bang_dir}/<RUN_ID>/`; kiểm MD5. Sau đó **tải `B4_ket-qua_<RUN_ID>.zip` về và giải nén một lần vào thư mục
    `ViGuard-thuc-nghiem\\`** trên máy. Tệp `_PRIVATE` chỉ giữ trên Drive.
    """.format(bang_dir=bang_dir))
    k.code("tn-save", '''
    if not SAVE_TO_DRIVE:
        print("SAVE_TO_DRIVE = False: bỏ qua lưu Drive; kết quả ở", RUN_DIR)
    else:
        import thuc_nghiem_b4 as t4
        receipt = t4.luu_drive(DRIVE_SERVICE, DRIVE_PARENT_ID, RUN_ID, RUN_DIR)
        (RUN_DIR / ("drive_receipt_" + NOTEBOOK_ID + ".json")).write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
        for ma, r in receipt["ma"].items():
            print("ĐÃ LƯU", ma, "· CHECKSUM ĐÚNG:", r["path"])
        print("ĐÃ LƯU tổng hợp + zip + bằng chứng PRIVATE · CHECKSUM ĐÚNG:", receipt["tong_hop"]["url"])
        print("Thành phần chưa có kết quả (không tải):", receipt["bo_qua"] or "không")
        print("Tải", "B" + str(BANG) + "_ket-qua_" + RUN_ID + ".zip", "về rồi giải nén vào thư mục ViGuard-thuc-nghiem trên máy.")
    ''')
    return k.notebook()


def _co_ket_qua(path):
    """Notebook đã có output (đã chạy)? Không ghi đè mà không báo."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return any(c.get("cell_type") == "code" and c.get("outputs") for c in data.get("cells", []))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--bang", type=int, required=True)
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--ma", help="notebook một mã, đặt trong thư mục của mã")
    group.add_argument("--tat-ca", action="store_true", help="một notebook cho cả bảng, đặt trong thư mục bảng")
    ap.add_argument("--dich", type=Path, default=DICH_MAC_DINH, help="thư mục gốc ViGuard-thuc-nghiem (mặc định: cạnh repo)")
    ap.add_argument("--ghi-de", action="store_true", help="cho phép ghi đè notebook đã có kết quả chạy")
    args = ap.parse_args(argv)
    try:
        if args.tat_ca:
            if args.bang not in (1, *BANG_DUNG_LAI_B1, *BANG_DUNG_LAI_B1_MOI, *BANG_B3_B4):
                raise KeyError(f"Chế độ cả bảng hiện chỉ có cho Bảng 1 đến 8 (không phải Bảng {args.bang}).")
            ma_list = list(thuc_nghiem.MA_BANG1)
            folder = args.dich / thuc_nghiem.thu_muc_bang_ten(args.bang)
            ten = f"B{args.bang}.ipynb"
        else:
            thuc_nghiem.mo_ta(args.bang, args.ma)
            thuc_nghiem.lay_runner(args.ma)
            if args.bang != 1:
                raise KeyError(f"Hiện chỉ dựng notebook cho Bảng 1 (không phải Bảng {args.bang}).")
            ma_list = [args.ma]
            folder = args.dich / Path(*thuc_nghiem.duong_dan(args.bang, args.ma))
            ten = thuc_nghiem.ten_tep(args.bang, args.ma, ".ipynb")
    except KeyError as error:
        raise SystemExit(f"Từ chối: {error.args[0]}")
    except thuc_nghiem.ChuaTrienKhai as error:
        raise SystemExit(f"Từ chối: {error}")
    if not folder.is_dir():
        raise SystemExit(f"Từ chối: thư mục đích không tồn tại ({folder}). Kiểm tra --dich hoặc tên mã; không tự tạo cây thư mục mới.")
    khoa = khoa_cau_hinh_lai.trang_thai()
    if khoa["trang_thai"] == "khong_khop":
        raise SystemExit("Từ chối: khóa cấu hình engine KHÔNG KHỚP với mã hiện tại (chạy `python eval/khoa_cau_hinh_lai.py --kiem`): "
                         + "; ".join(khoa["khac"][:5]))
    if khoa["trang_thai"] == "chua_khoa":
        print("CẢNH BÁO: chưa có eval/cau_hinh_lai.khoa.json; notebook ghi khóa engine = null.")
    target = folder / ten
    if target.exists() and _co_ket_qua(target) and not args.ghi_de:
        raise SystemExit(f"Từ chối: {target.name} đã có kết quả chạy (output). Dùng --ghi-de nếu chắc chắn muốn thay.")
    if args.bang == 3:
        notebook = build_notebook_b3(khoa.get("tong"))
    elif args.bang == 4:
        notebook = build_notebook_b4(khoa.get("tong"))
    elif args.bang in BANG_DUNG_LAI_B1_MOI:
        notebook = build_notebook_b5_b6_b8(args.bang, khoa.get("tong"))
    elif args.bang in BANG_DUNG_LAI_B1:
        notebook = build_notebook_b2_b7(args.bang, ma_list, khoa.get("tong"))
    else:
        notebook = build_notebook(args.bang, ma_list, khoa.get("tong"), tat_ca=args.tat_ca)
    target.write_text(json.dumps(notebook, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("Đã tạo", target, "-", len(notebook["cells"]), "ô; MA_LIST:", ma_list, "; khóa engine:", khoa["trang_thai"],
          (khoa.get("tong") or "")[:16])
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
