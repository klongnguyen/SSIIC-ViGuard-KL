"""Dựng notebook thực nghiệm benchmark cho một mã (hiện chỉ B1-R); notebook tự mang mã nguồn, không chứa dữ liệu.

    python scripts/tao_notebook_thuc_nghiem.py --bang 1 --ma R [--dich <thư mục gốc ViGuard-thuc-nghiem>] [--ghi-de]

Ghi `<dich>/<Bảng n - tên>/<Bn-mã - mô tả>/Bn-mã.ipynb`. Từ chối nếu: thư mục đích không tồn tại (tránh gõ sai tạo cây mới),
mã chưa triển khai, khóa cấu hình engine (eval/khoa_cau_hinh_lai.py) không khớp, hoặc notebook đã có kết quả chạy
(output) mà chưa dùng --ghi-de.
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
              "khoa_cau_hinh_lai.py", "cau_hinh_lai.khoa.json")


def source_payload():
    return _old.source_payload(ROOT, extra_eval=EXTRA_EVAL)


def build_notebook(bang, ma, khoa_tong=None):
    from kiem_dinh_b import DEFAULT_CRITERIA

    cfg = thuc_nghiem.lay_runner(ma)  # báo ChuaTrienKhai nếu chưa có runner
    del cfg
    code_id = thuc_nghiem.ma_day_du(bang, ma)
    bang_dir, ma_dir = thuc_nghiem.duong_dan(bang, ma)
    desc = thuc_nghiem.mo_ta(bang, ma)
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

    md("tn-intro", f"""
    # ViGuard · thực nghiệm {code_id}: {desc}

    **Bảng {bang} · {thuc_nghiem.BANG[bang][0]}** · cấu hình **{ma}** ({desc}). Theo mục VII và X của `ViGuard_Prompt_Claude_Pro_v3_Benchmark.md`.
    Notebook tự mang mã nguồn (có SHA-256), chạy trong **venv riêng**, không Docker, không huấn luyện. Bạn chạy từng ô trên Colab (runtime GPU T4);
    agent không đọc tài liệu của bạn, log chỉ có số đếm, ID và chỉ số.

    **Cấu hình R** = bộ luật ViGuard đầy đủ chạy **không mô hình** (`detect(text, policy, None)`): cùng phiên bản luật với cấu hình E và Hp.
    R **khác** cấu hình "Regex" của các báo cáo cũ (chỉ regex định danh, F2 0,459 trên VL03); không so trực tiếp hai số này.
    Vì không cần mô hình nên không có bước tải hay kiểm mô hình; GPU chỉ được kiểm để sẵn sàng cho các mã sau.

    **Thứ tự chạy** (mỗi bước chặn bước sau nếu chưa qua):
    1. cấu hình → mã nhúng → môi trường → kiểm GPU
    2. tải dữ liệu từ Drive (chỉ đọc) → kiểm kê (corpus) → chuyển nhãn (gold) → **khóa** (lock)
    3. `du-doan` ({ma}) → `bang1` ({ma}) → lưu Drive

    **Lưu ý về số:** dữ liệu là bộ tài liệu thật đã dùng ở đợt kiểm định 10/12 (toàn bộ làm tập kiểm thử). Đo lại ở đây là **thăm dò**,
    không phải CK07g (tập kiểm thử sạch, còn chờ). Không chỉnh luật theo kết quả rồi gọi là kiểm chứng độc lập.
    Mỗi mã chỉ đo **một lần** trong một phiên (`RUN_ID` dùng chung cho mọi thực nghiệm: cùng nhãn đã khóa); đo lại cần `RUN_ID` mới.
    """)
    md("tn-config-note", """
    ## 1. Cấu hình phiên

    `RUN_ID` dùng chung cho mọi notebook thực nghiệm để cùng một bộ nhãn đã khóa; đổi `RUN_ID` là làm phiên mới (coi tập đã đo là đã lộ).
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
    MA = __MA__
    CODE_ID = __CODE_ID__
    BANG_DIR = __BANG_DIR__
    MA_DIR = __MA_DIR__
    RUN_ID = "__RUN_ID__"
    ENGINE_LOCK_TONG = __KHOA_TONG__   # băm khóa cấu hình engine lúc dựng notebook (eval/khoa_cau_hinh_lai.py --kiem)
    DATA_DRIVE_FOLDER_ID = "1yxBkoMUZN-Scvbw1qGKNNAAF8q5b_MIT"   # bản GỐC đã gán comment: mỗi thư mục con là một nguồn
    DRIVE_PARENT_ID = "10nAwUDnwoSxJvzAi2xsaewhoAc0QvkIE"          # nơi lưu kết quả: ViGuard-thuc-nghiem/<bảng>/<mã>/<RUN_ID>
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
    print("Phiên:", RUN_ID, "| mã:", CODE_ID, "| kernel:", platform.python_version(), platform.system(), "| thiết bị:", DEVICE)
    print("Khóa engine (băm):", ENGINE_LOCK_TONG)
    '''.replace("__BANG__", repr(bang)).replace("__MA__", json.dumps(ma)).replace("__CODE_ID__", json.dumps(code_id))
         .replace("__BANG_DIR__", json.dumps(bang_dir, ensure_ascii=False)).replace("__MA_DIR__", json.dumps(ma_dir, ensure_ascii=False))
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
                    "second_detector": False, "configurations": [], "bang": BANG, "ma": MA, "run_id": RUN_ID}
        SETTINGS_PATH.write_text(json.dumps(settings, ensure_ascii=False, indent=2), encoding="utf-8")
    save_settings()
    print("Mã:", CODE)
    print("Kết quả:", RUN_DIR)
    print("Nguồn nhúng:", len(SOURCE_MANIFEST["files_sha256"]), "tệp; không có dữ liệu thật.")
    '''.replace("__PAYLOAD_SHA256__", digest).replace("__PAYLOAD_B64__", base64.b64encode(payload).decode()))
    md("tn-env-note", """
    ## 3. Môi trường sạch và kiểm GPU

    Venv riêng, Torch (CUDA nếu runtime có GPU, nếu không CPU) từ kho chính thức, thư viện ghim theo `constraints.txt`; không đụng thư viện của kernel Colab.
    Lần đầu mất vài phút. Chỉ chuyển bước khi báo **MÔI TRƯỜNG QUA**. Cấu hình R **không cần mô hình** nên không có bước tải hay kiểm mô hình.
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
        """Bước môi trường của notebook_worker."""
        save_settings()
        command([PYTHON, "-I", "-X", "utf8", "-u", CODE / "eval/notebook_worker.py", name, "--settings", SETTINGS_PATH],
                "step_" + name + ".log")
    def kd(name):
        """Bước dùng chung của kiểm định (eval/kiem_dinh_b.py): corpus, gold, lock."""
        save_settings()
        command([PYTHON, "-I", "-X", "utf8", "-u", CODE / "eval/kiem_dinh_b.py", name, "--settings", SETTINGS_PATH], "kd_" + name + ".log")
    def tn(name):
        """Bước của thực nghiệm (eval/thuc_nghiem.py): du-doan, bang1."""
        save_settings()
        command([PYTHON, "-I", "-X", "utf8", "-u", CODE / "eval/thuc_nghiem.py", name, "--settings", SETTINGS_PATH,
                 "--bang", BANG, "--ma", MA], "tn_" + CODE_ID + "_" + name + ".log")
    step("imports")
    print("MÔI TRƯỜNG QUA. Python riêng:", PYTHON)
    ''')
    code("tn-gpu", '''
    # Chỉ để biết T4 sẵn sàng cho các mã dùng mô hình; R không dùng GPU. Không có GPU thì chỉ cảnh báo.
    if shutil.which("nvidia-smi"):
        subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv"], check=False)
    else:
        print("CẢNH BÁO: không thấy nvidia-smi (runtime không có GPU?). R vẫn chạy được; các mã dùng mô hình nên đo trên GPU T4.")
    try:
        command([PYTHON, "-I", "-c",
                 "import torch; ok = torch.cuda.is_available(); "
                 "print('torch', torch.__version__, '| cuda khả dụng:', ok, '|', torch.cuda.get_device_name(0) if ok else 'không có GPU')"],
                "gpu_check.log")
    except RuntimeError as error:
        print("CẢNH BÁO: không kiểm được torch.cuda trong venv:", error)
    ''')
    md("tn-drive-note", """
    ## 4. Tải dữ liệu từ Drive

    Tài khoản Colab của bạn phải đọc được thư mục. Mỗi thư mục con trực tiếp là **một nguồn**. Chỉ đọc, không đổi quyền hoặc di chuyển tệp.
    Tệp Google Docs/Sheets gốc không tải được dạng nhị phân sẽ được đếm và bỏ qua. Giới hạn 500 tệp, 500 MB. Dữ liệu chỉ ở kernel của bạn.
    """)
    code("tn-drive", '''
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
    ## 5. Kiểm kê, trích chữ

    Dùng lại bước `corpus` của kiểm định (đã chạy thật trên Colab). Chỉ in **số đếm**. Dừng nếu có dưới `min_test_groups` họ mẫu độc lập.
    Nếu đã khóa phiên này trước đó (`lock.json` có sẵn) thì bước này tự dừng: đó là đúng, vì dữ liệu và nhãn không đổi trong một `RUN_ID`.
    """)
    code("tn-corpus", '''
    kd("corpus")
    print("Kiểm kê:", RUN_DIR / "inventory.json")
    ''')
    md("tn-gold-note", """
    ## 6. Chuyển comment thành nhãn

    Dùng đúng `comment_sang_nhan.py`; in số thực thể theo loại (chỉ số đếm) và **dừng nếu thiếu nhãn** (trừ khi `SKIP_UNLABELED`, khi đó tài liệu thiếu nhãn
    bị bỏ và ghi vào `bo_qua_thieu_nhan.json`).
    """)
    code("tn-gold", '''
    kd("gold")
    ''')
    md("tn-lock-note", """
    ## 7. Khóa giao thức

    Khóa ghi mã (SHA-256 của gói nhúng), cách chia, SHA-256 từng tệp nhãn và tiêu chí. Điều kiện: nhãn đã duyệt, chưa có dự đoán của kiểm định.
    Dự đoán của thực nghiệm này gắn với SHA-256 của `lock.json`: khóa lại sau khi đã đo thì dự đoán cũ không còn dùng được.
    """)
    code("tn-lock", '''
    kd("lock")
    print(json.dumps(json.loads((RUN_DIR / "lock.json").read_text(encoding="utf-8")), ensure_ascii=False, indent=2)[:1500])
    ''')
    md("tn-predict-note", f"""
    ## 8. Dự đoán {code_id}

    Chạy `detect(text, {{}}, None)` trên **toàn bộ** tài liệu đã khóa (văn bản gốc có dấu), lưu dự đoán từng tài liệu.
    Đủ dự đoán rồi thì chạy lại bị chặn (đo lại cần `RUN_ID` mới). Dở dang (ví dụ kernel bị ngắt) thì chạy lại ô này sẽ tiếp tục phần còn thiếu.
    """)
    code("tn-du-doan", '''
    tn("du-doan")
    ''')
    md("tn-bang1-note", f"""
    ## 9. Bảng 1 · dòng {code_id}

    So khớp **chặt** (đúng đầu, cuối, loại; ghép một-một), micro trên mọi tài liệu: TP, FP, FN, Precision, Recall, F1, F2, kèm KTC 95%
    (bootstrap phân tầng theo nguồn, lấy mẫu theo họ mẫu, 2000 lượt, seed 2026). Ghi `{code_id}_ket-qua.json`, `{code_id}_ket-qua.csv`,
    `{code_id}_manifest.json` (không có chữ tài liệu) và `{code_id}_du-doan_PRIVATE.zip` (có chữ: chỉ lưu Drive riêng, không chia sẻ, không đưa cho agent).
    """)
    code("tn-bang1", '''
    tn("bang1")
    RESULT_DIR = RUN_DIR / "thuc_nghiem" / CODE_ID / "ket-qua"
    print(sorted(p.name for p in RESULT_DIR.iterdir()))
    ''')
    md("tn-save-note", f"""
    ## 10. Lưu vào Drive

    Tải bốn tệp lên `ViGuard-thuc-nghiem/<bảng>/<mã>/<RUN_ID>/` trong thư mục cha đã cấu hình, kiểm MD5. Sau đó **tải ba tệp kết quả** (`.json`, `.csv`, `_manifest.json`)
    về `ViGuard-thuc-nghiem/{bang_dir}/{ma_dir}/ket-qua/` trên máy; tệp `_PRIVATE.zip` chỉ giữ trên Drive.
    """)
    code("tn-save", '''
    import thuc_nghiem
    receipt = thuc_nghiem.luu_drive(DRIVE_SERVICE, DRIVE_PARENT_ID, BANG, MA, RUN_ID, RUN_DIR / "thuc_nghiem" / CODE_ID / "ket-qua")
    (RUN_DIR / "thuc_nghiem" / CODE_ID / "drive_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print("ĐÃ LƯU DRIVE, CHECKSUM ĐÚNG:", receipt["url"])
    print("Đường dẫn trên Drive:", receipt["path"])
    print("Tải ba tệp kết quả (không có _PRIVATE) về:", "ViGuard-thuc-nghiem/" + BANG_DIR + "/" + MA_DIR + "/ket-qua/")
    ''')
    return {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3 (Colab)",
                "language": "python", "name": "python3"}, "language_info": {"name": "python"}},
            "nbformat": 4, "nbformat_minor": 5}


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
    ap.add_argument("--ma", required=True)
    ap.add_argument("--dich", type=Path, default=DICH_MAC_DINH, help="thư mục gốc ViGuard-thuc-nghiem (mặc định: cạnh repo)")
    ap.add_argument("--ghi-de", action="store_true", help="cho phép ghi đè notebook đã có kết quả chạy")
    args = ap.parse_args(argv)
    try:
        thuc_nghiem.mo_ta(args.bang, args.ma)
        thuc_nghiem.lay_runner(args.ma)
    except KeyError as error:
        raise SystemExit(f"Từ chối: {error.args[0]}")
    except thuc_nghiem.ChuaTrienKhai as error:
        raise SystemExit(f"Từ chối: {error}")
    bang_dir, ma_dir = thuc_nghiem.duong_dan(args.bang, args.ma)
    folder = args.dich / bang_dir / ma_dir
    if not folder.is_dir():
        raise SystemExit(f"Từ chối: thư mục đích không tồn tại ({folder}). Kiểm tra --dich hoặc tên mã; không tự tạo cây thư mục mới.")
    khoa = khoa_cau_hinh_lai.trang_thai()
    if khoa["trang_thai"] == "khong_khop":
        raise SystemExit("Từ chối: khóa cấu hình engine KHÔNG KHỚP với mã hiện tại (chạy `python eval/khoa_cau_hinh_lai.py --kiem`): "
                         + "; ".join(khoa["khac"][:5]))
    if khoa["trang_thai"] == "chua_khoa":
        print("CẢNH BÁO: chưa có eval/cau_hinh_lai.khoa.json; notebook ghi khóa engine = null.")
    target = folder / thuc_nghiem.ten_tep(args.bang, args.ma, ".ipynb")
    if target.exists() and _co_ket_qua(target) and not args.ghi_de:
        raise SystemExit(f"Từ chối: {target.name} đã có kết quả chạy (output). Dùng --ghi-de nếu chắc chắn muốn thay.")
    notebook = build_notebook(args.bang, args.ma, khoa.get("tong"))
    target.write_text(json.dumps(notebook, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("Đã tạo", target, "-", len(notebook["cells"]), "ô; khóa engine:", khoa["trang_thai"], (khoa.get("tong") or "")[:16])
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
