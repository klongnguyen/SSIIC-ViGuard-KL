"""Dựng notebook kiểm định phương án B (chia theo nguồn); notebook tự mang mã nguồn, không chứa dữ liệu.

Kế hoạch: docs/ke-hoach-chia-du-lieu-va-kiem-dinh.md. Notebook sinh ra nằm ở eval/notebooks (đã gitignore).
"""
from __future__ import annotations

import ast
import base64
import hashlib
import importlib.util
import json
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "eval/notebooks/ViGuard_KiemDinh_ThongKe.ipynb"
sys.path.insert(0, str(ROOT / "eval"))
sys.path.insert(0, str(ROOT / "engine"))

_spec = importlib.util.spec_from_file_location("tao_notebook_thuc_te", ROOT / "scripts/tao_notebook_thuc_te.py")
_old = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_old)

PREDICT_ORDER = [("regex", "Regex"), ("gliner_tho", "GLiNER thuần"), ("gliner_hau_xu_ly", "GLiNER + hậu xử lý"),
                 ("regex_gliner", "Regex + GLiNER"), ("viguard_a0", "ViGuard A0 (tắt W1, W2)"),
                 ("viguard_a1", "ViGuard A1 (bật W1)"), ("viguard", "ViGuard A2 (hiện hành, bật W1 và W2)"),
                 ("viguard_so2", "ViGuard A2 + bộ dò thứ hai OpenMed (nghi ngờ, chấp nhận hết)")]
ACCENT_ORDER = [("viguard_a1", "ViGuard A1"), ("viguard", "ViGuard A2"), ("viguard_so2", "ViGuard A2 + bộ dò thứ hai")]


def source_payload():
    return _old.source_payload(ROOT, extra_eval=("kiem_dinh_b.py", "comment_sang_nhan.py", "pdf_sang_nhan.py"))


def build_notebook(plan="A"):
    from kiem_dinh_b import DEFAULT_CRITERIA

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

    md("kd-intro", """
    # ViGuard · kiểm định thống kê (toàn bộ tài liệu làm tập kiểm thử)

    Kế hoạch đầy đủ: `docs/ke-hoach-chia-du-lieu-va-kiem-dinh.md`. Notebook tự mang mã nguồn, chạy trong **venv CPU riêng**,
    không Docker, không huấn luyện. Bạn chạy từng ô; agent không đọc tài liệu của bạn và log chỉ có số đếm, ID và chỉ số.

    **Thứ tự bắt buộc** (mỗi bước chặn bước sau nếu chưa qua):
    1. cấu hình → mã nhúng → môi trường → kiểm tra mô hình
    2. tải dữ liệu từ Drive → **kiểm kê** (số tài liệu và số **họ mẫu độc lập**; tài liệu `ten`, `ten(1)`, `ten(2)` là biến thể của cùng một mẫu)
    3. chuyển nhãn (comment Word, vùng bôi vàng PDF) → **khóa** nhãn, tiêu chí đạt, mã (từ đây không đổi được)
    4. chạy **toàn bộ tài liệu làm tập kiểm thử, mỗi cấu hình một lần duy nhất** → kiểm định → kết luận theo tiêu chí đã khóa → lưu Drive

    Phương án này không có tập phát triển, nên **không chỉnh luật sau khi nhìn kết quả**. Mọi khoảng tin cậy và kiểm định lấy mẫu/hoán vị theo họ mẫu.
    Nếu có ít hơn 15 họ mẫu độc lập, bước kiểm kê dừng; hạ ngưỡng `min_test_groups` chỉ khi có lý do ghi lại.
    Lưu ý: nhóm `hop-dong-hien-phat` đã từng bị chạy mô hình dựng sẵn một lần (benchmark 09/12, không chỉnh luật), cần nêu khi báo cáo.
    """)
    md("kd-config-note", """
    ## 1. Cấu hình phiên

    `RUN_ID` cố định để kết nối lại kernel vẫn thấy dữ liệu, nhãn và khóa đã có; đổi `RUN_ID` là làm phiên mới (và coi tập kiểm thử đã đo là đã lộ).
    **Tiêu chí đạt** nằm trong `CRITERIA` (đề xuất, xem giải thích ở mục 7). Sửa ở đây **trước** bước khóa; sau khóa không đổi được.
    `NEGATIVES` là tên các tệp `.docx` bạn đã duyệt là *không có thực thể nào cần che* (thiếu nhãn khác với âm tính).
    Nhãn dư (không thuộc 14 mã) được **bỏ qua**; nếu tài liệu gốc có comment riêng cần giữ, đặt `OTHER_COMMENTS = "keep"`.
    """)
    code("kd-config", '''
    import base64, hashlib, io, json, os, platform, shutil, subprocess, sys, venv, zipfile
    from pathlib import Path, PurePosixPath
    from IPython.display import display, Image, FileLink

    if not (3, 11) <= sys.version_info[:2] <= (3, 13):
        raise RuntimeError("Notebook hỗ trợ Python 3.11–3.13; chọn kernel tương ứng.")
    BASE = Path("/content/viguard-kiem-dinh-b") if Path("/content").is_dir() else Path.cwd() / "eval/runs/kiem-dinh-b"
    BASE.mkdir(parents=True, exist_ok=True)
    RUN_ID = "kiem_dinh_b_1"
    DATA_DRIVE_FOLDER_ID = "1yxBkoMUZN-Scvbw1qGKNNAAF8q5b_MIT"   # bản GỐC chưa gán nhãn: mỗi thư mục con là một nguồn
    DRIVE_PARENT_ID = "10nAwUDnwoSxJvzAi2xsaewhoAc0QvkIE"          # nơi lưu kết quả: benchmark/<phiên>
    LABELED_DRIVE_FOLDER_ID = None   # thư mục Drive chứa các bản .docx đã gán comment; None nếu gán ngay trong thư mục dữ liệu
    LABELED_LOCAL_DIR = None         # hoặc đường dẫn trong kernel nếu bạn tự upload
    PLAN = "__PLAN__"                       # "A": toàn bộ tài liệu là kiểm thử, không chỉnh luật; "B": chia theo nguồn
    DEV_SOURCES = __DEV__
    NEGATIVES = []                   # ví dụ ["bien-ban-hop.docx"]
    READ_DRIVE_COMMENTS = True       # PDF gán nhãn bằng "Thêm nhận xét" trong Drive: nhận xét nằm ở Drive, không nằm trong tệp PDF
    DROP_CUSTOM_XML = True           # đọc được cả tệp Word có customXML (ví dụ xuất từ Google Docs) bằng cách bỏ phần siêu dữ liệu đó; chỉ cho đo đạc, sản phẩm vẫn từ chối
    EXCLUDE = []                     # tên tệp loại khỏi phiên, ví dụ bản PDF của một Word khác tên: ["hop-dong (1).pdf"]
    OTHER_COMMENTS = "ignore"        # "ignore" (bỏ nhãn dư) | "keep" | "error"
    SKIP_UNLABELED = True            # tài liệu không đọc ra được nhãn (vùng bôi không liền mạch...) bị bỏ khỏi phiên và liệt kê vào bo_qua_thieu_nhan.json; False = dừng và báo lỗi
    GOLD_REVIEWED = True             # người thứ hai đã rà soát nhãn (trưởng nhóm xác nhận); đặt False nếu chưa
    GOLD_REVIEWER = "Người rà soát thứ hai"   # sửa thành tên thật nếu muốn ghi trong báo cáo
    CRITERIA = __CRITERIA__
    POLICY = {}
    DEVICE = "cuda" if shutil.which("nvidia-smi") else "cpu"   # tự dùng GPU nếu runtime có; Torch CUDA hay CPU được cài theo giá trị này
    SEED = 2026
    BOOTSTRAP = 2000
    PERMUTATIONS = 9999
    ALLOW_LEGACY_DOC = True
    print("Phiên:", RUN_ID, "| kernel:", platform.python_version(), platform.system())
    print("Phương án", PLAN, "· nguồn phát triển:", DEV_SOURCES if PLAN == "B" else "(không có, toàn bộ là kiểm thử)")
    '''.replace("__CRITERIA__", json.dumps(DEFAULT_CRITERIA, indent=4, ensure_ascii=False).replace("\n", "\n    "))
         .replace("__PLAN__", plan).replace("__DEV__", '["hop-dong-hien-phat"]' if plan == "B" else "[]"))
    payload = source_payload()
    digest = hashlib.sha256(payload).hexdigest()
    md("kd-source-note", """
    ## 2. Khôi phục mã đi kèm notebook

    Ghi mã nguồn vào thư mục riêng theo SHA-256 (không đọc Drive). Mã này là một phần của khóa: **đổi mã sau khi khóa thì phải khóa lại**,
    và khóa lại chỉ được phép khi tập kiểm thử chưa đo.
    """)
    code("kd-source", '''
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
                    "dev_sources": DEV_SOURCES, "negatives": NEGATIVES, "exclude": EXCLUDE, "skip_unlabeled": SKIP_UNLABELED, "drop_custom_xml": DROP_CUSTOM_XML, "other_comments": OTHER_COMMENTS,
                    "gold_reviewed": GOLD_REVIEWED, "gold_reviewer": GOLD_REVIEWER, "criteria": CRITERIA,
                    "policy": POLICY, "bootstrap": BOOTSTRAP, "permutations": PERMUTATIONS,
                    "allow_legacy_doc": ALLOW_LEGACY_DOC, "payload_sha256": PAYLOAD_SHA256,
                    "second_detector": True, "configurations": []}
        SETTINGS_PATH.write_text(json.dumps(settings, ensure_ascii=False, indent=2), encoding="utf-8")
    save_settings()
    print("Mã:", CODE)
    print("Kết quả:", RUN_DIR)
    print("Nguồn nhúng:", len(SOURCE_MANIFEST["files_sha256"]), "tệp; không có dữ liệu thật.")
    '''.replace("__PAYLOAD_SHA256__", digest).replace("__PAYLOAD_B64__", base64.b64encode(payload).decode()))
    md("kd-env-note", """
    ## 3. Môi trường sạch và kiểm tra mô hình

    Venv riêng, Torch CPU (hoặc CUDA nếu runtime có GPU) từ kho chính thức, thư viện ghim theo `constraints.txt`; không đụng thư viện của kernel Colab.
    Lần đầu mất vài phút. Chỉ chuyển bước khi báo **MÔI TRƯỜNG QUA** rồi **MÔ HÌNH QUA** (thử bằng câu tổng hợp, chưa chạm dữ liệu).
    """)
    code("kd-env", '''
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
    def kd(name, split=None, variant=None, configuration=None):
        """Bước kiểm định (eval/kiem_dinh_b.py)."""
        save_settings()
        argv = [PYTHON, "-I", "-X", "utf8", "-u", CODE / "eval/kiem_dinh_b.py", name, "--settings", SETTINGS_PATH]
        for flag, value in (("--split", split), ("--variant", variant), ("--configuration", configuration)):
            if value:
                argv += [flag, value]
        command(argv, "kd_" + "_".join(x for x in (name, split, variant, configuration) if x) + ".log")
    step("imports")
    print("MÔI TRƯỜNG QUA. Python riêng:", PYTHON)
    ''')
    code("kd-model", '''
    step("models")
    print("Thông tin tokenizer:", json.loads((WORK / "tokenizer_ok.json").read_text(encoding="utf-8")))
    ''')
    md("kd-drive-note", """
    ## 4. Tải dữ liệu từ Drive

    Tài khoản Colab của bạn phải đọc được thư mục. Mỗi thư mục con trực tiếp là **một nguồn** (`hop-dong-hien-phat`, `hop-dong-sfsv`, ...).
    Chỉ đọc, không đổi quyền hoặc di chuyển tệp. Tệp Google Docs/Sheets gốc không tải được dạng nhị phân sẽ được đếm và bỏ qua
    (xuất sang .docx/.xlsx trước nếu cần). Giới hạn 500 tệp, 500 MB. Dữ liệu chỉ ở kernel của bạn.
    """)
    code("kd-drive", '''
    if not (WORK / "preflight_ok.json").is_file():
        raise RuntimeError("Chạy bước kiểm tra mô hình trước.")
    sys.path.insert(0, str(CODE / "eval"))
    from benchmark_drive import download_folder, prepare_destination, summarize_comments, upload_results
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
        # Chỉ in cấu trúc và số đếm (không in chữ): có bao nhiêu nhận xét, có kèm đoạn chữ đã chọn không, mỗi nhãn bao nhiêu.
        print(json.dumps(summarize_comments(LABELED_DIR), ensure_ascii=False, indent=2))
        print("Nếu 'co_doan_trich' nhỏ hơn 'tong_nhan_xet', các nhận xét thiếu đoạn trích sẽ bị báo lỗi ở bước nhãn. "
              "Muốn tải lại nhận xét: xóa thư mục dữ liệu của phiên rồi chạy lại ô này.")
    ''')
    md("kd-corpus-note", """
    ## 5. Kiểm kê, trích chữ, chia tập

    Chỉ in **số đếm**: tệp theo nguồn và đuôi, số nhóm nguồn sau khi bỏ trùng Word/PDF, số từ, tập (phát triển/kiểm thử).
    Nếu tệp đã bị gán comment ngay tại chỗ, comment nhãn được bỏ khỏi chữ trích nên chữ không phụ thuộc việc gán nhãn.
    **Dừng** nếu tập kiểm thử có dưới `min_test_groups` họ mẫu độc lập: hạ ngưỡng chỉ khi có chủ ý và ghi lý do.
    Danh sách chia được băm; từ đây không đổi.
    """)
    code("kd-corpus", '''
    kd("corpus")
    print("Kiểm kê:", RUN_DIR / "inventory.json")
    ''')
    md("kd-gold-note", """
    ## 6. Chuyển comment Word thành nhãn

    Dùng đúng script `comment_sang_nhan.py`: vùng bôi đen của mỗi comment (chỉ ghi mã nhãn) đổi thành vị trí ký tự trên chữ đã trích; nhãn dư bị bỏ qua.
    Bước này in số thực thể theo loại và theo tập (chỉ số đếm) và **dừng nếu thiếu nhãn** của bất kỳ tài liệu nào.
    Lần đầu để `GOLD_REVIEWED = False` để xem lỗi/cảnh báo (giá trị lặp chưa gán, vùng bôi đen dính dấu câu, nhãn chồng nhau).
    Khi người rà soát đã xong, đặt `GOLD_REVIEWED = True`, điền `GOLD_REVIEWER`, rồi chạy lại ô này.
    Chưa được chạy bất kỳ dự đoán nào trước khi khóa (bước 7 kiểm tra việc này).
    """)
    code("kd-gold", '''
    kd("gold")
    ''')
    md("kd-lock-note", """
    ## 7. Tiêu chí đạt và khóa giao thức

    **Tiêu chí đề xuất** (ngưỡng nằm trong `CRITERIA`, sửa trước khi khóa). Mỗi tiêu chí có ba kết quả: **ĐẠT** (cả khoảng tin cậy nằm trong vùng chấp nhận),
    **CHƯA ĐẠT** (ngay ước lượng điểm đã vi phạm), **CHƯA ĐỦ BẰNG CHỨNG** (ước lượng điểm ổn nhưng khoảng tin cậy còn chạm ngưỡng); mẫu quá ít thì **KHÔNG KẾT LUẬN**.

    | | Tiêu chí | Ngưỡng đề xuất |
    |---|---|---|
    | C1 | Bảo vệ: tỉ lệ thực thể lộ hoàn toàn của ViGuard A2, cận trên KTC 95% | ≤ 0,10 |
    | C2 | Chất lượng: micro F2 khớp chặt của ViGuard A2, cận dưới KTC 95% | ≥ 0,80 |
    | C3 | Nhất quán: F2 từng nguồn kiểm thử (nguồn có ≥ 10 thực thể) | mỗi nguồn ≥ 0,70 |
    | C4 | Không kém đối chứng: ΔF2 so với Regex + GLiNER, cận dưới KTC | ≥ −0,02 |
    | C5 | Tốt hơn đối chứng (khẳng định, Holm) | cận dưới > 0 và p Holm < 0,05 |
    | C6 | W1 có tác dụng (khẳng định, Holm): A1 so với A0 | như C5, không nguồn nào âm quá 0,01 |
    | C7 | W2 có tác dụng (khẳng định, Holm, văn bản không dấu): A2 so với A1 | như C6 |
    | C8 | Theo loại: recall chồng lấn của loại có ≥ 10 thực thể | mỗi loại ≥ 0,80 |

    Mốc dựa trên VL03 (F2 0,889, KTC 0,83–0,93; lộ hoàn toàn 6,9%) nhưng tài liệu thật khó hơn, nên ngưỡng nới nhẹ. C5–C7 có thể ra "chưa đủ bằng chứng" với mẫu nhỏ;
    đó là kết quả trung thực, không phải thất bại. Với ít nguồn, p chỉ mô tả; hãy xem ΔF2 từng nguồn.

    Khóa ghi: mã (SHA-256 của gói nhúng), cách chia, SHA-256 từng tệp nhãn, tiêu chí. Điều kiện: nhãn đã duyệt, chưa có dự đoán nào.
    Sau này chỉ được khóa lại (để thay mã sau khi chỉnh luật) khi tập kiểm thử chưa đo và tiêu chí, nhãn, cách chia giữ nguyên.
    """)
    code("kd-lock", '''
    kd("lock")
    print(json.dumps(json.loads((RUN_DIR / "lock.json").read_text(encoding="utf-8")), ensure_ascii=False, indent=2)[:1800])
    ''')
    if plan == "B":
        md("kd-dev-note", """
        ## 8. Tập phát triển: chạy, xem lỗi, chỉnh luật

        Chạy 8 cấu hình trên văn bản gốc và 3 cấu hình trên biến thể **không dấu** (để đo W2 và bộ dò thứ hai). Kết quả tập phát triển chỉ để học lỗi, không dùng làm bằng chứng.
        Muốn chỉnh luật: sửa mã, dựng lại notebook (mã nhúng đổi), mở bằng cùng `RUN_ID`, chạy lại mục 3, rồi bước khóa (mục 7). Kết quả mỗi lần khóa nằm ở thư mục riêng.
        Nếu bạn không định chỉnh luật, có thể bỏ qua tập phát triển và chuyển thẳng sang mục 9.
        """)
        for key, label in PREDICT_ORDER:
            code("kd-dev-" + key.replace("_", "-"), f'# phát triển · {label}\nkd("predict", split="dev", variant="goc", configuration="{key}")')
        for key, label in ACCENT_ORDER:
            code("kd-dev-nodau-" + key.replace("_", "-"),
                 f'# phát triển · {label} trên văn bản không dấu\nkd("predict", split="dev", variant="khong_dau", configuration="{key}")')
        code("kd-dev-analyze", '''
        kd("analyze", split="dev")
        ''')
    md("kd-test-note", """
    ## 9. Tập kiểm thử khóa: mỗi cấu hình một lần

    **Không chạy các ô dưới đây cho tới khi mã, nhãn, tiêu chí đã chốt.** Mỗi cấu hình và biến thể chỉ đo một lần; chạy lần hai bị chặn.
    Muốn đo lại phải tạo `RUN_ID` mới và coi tập kiểm thử đã lộ. Sau khi đo tập kiểm thử không được khóa lại hoặc sửa tiêu chí.
    """)
    for key, label in PREDICT_ORDER:
        code("kd-test-" + key.replace("_", "-"), f'# kiểm thử khóa · {label}\nkd("predict", split="test", variant="goc", configuration="{key}")')
    for key, label in ACCENT_ORDER:
        code("kd-test-nodau-" + key.replace("_", "-"),
             f'# kiểm thử khóa · {label} trên văn bản không dấu\nkd("predict", split="test", variant="khong_dau", configuration="{key}")')
    md("kd-analyze-note", """
    ## 10. Kiểm định, kết luận theo tiêu chí đã khóa

    Tính trên tập kiểm thử: micro P/R/F2 và KTC bootstrap **phân tầng theo nguồn, lấy mẫu theo họ mẫu**, F2 từng nguồn, macro F2, che theo thực thể qua mọi lần nhắc, nhóm định danh trực tiếp/gián tiếp, ΔF2 cặp (ba so sánh khẳng định hiệu chỉnh Holm; các so sánh còn lại là thăm dò),
    ΔF2 từng nguồn và khi bỏ lần lượt từng nguồn, chỉ số hẹp cho tên gọi ngắn (W1), recall theo loại kèm khoảng Wilson, rồi áp tiêu chí C1–C8.
    **Bộ dò thứ hai (thăm dò, ngoài C1–C8):** số nghi ngờ trên mỗi tài liệu, độ chính xác nghi ngờ (chạm đáp án), tác dụng lên tỉ lệ lộ hoàn toàn và F2 ở hai cận (người duyệt chấp nhận hết / lý tưởng), Holm trong họ 4 phép. Bộ dò thứ hai mặc định tắt trong sản phẩm, không đổi đường tự che.
    `errors_PRIVATE.csv` chứa nội dung tài liệu: chỉ để bạn tự xem, không gửi cho agent.
    """)
    code("kd-analyze", '''
    kd("analyze", split="test")
    analysis = sorted(RUN_DIR.glob("analysis_test_epoch*"))[-1]
    for chart in sorted(analysis.glob("*.png")):   # B1–B3 và K4–K11; tên nguồn đã đổi thành N1, N2...
        display(Image(filename=str(chart)))
    ''')
    md("kd-save-note", """
    ## 11. Lưu vào Drive

    Chạy khi bạn muốn lưu: `benchmark/<RUN_ID>` trong thư mục cha đã cấu hình, xác minh MD5. Bản lưu có văn bản và dự đoán thật: **chỉ chia sẻ riêng, không commit Git**.
    """)
    code("kd-save", '''
    if not (RUN_DIR / "lock.json").exists():
        raise RuntimeError("Chưa có phiên khóa để lưu.")
    lock = json.loads((RUN_DIR / "lock.json").read_text(encoding="utf-8"))
    status = {"epoch": lock["epoch"], "locked_payload": lock["payload_sha256"][:16], "plan": lock["plan"],
              "test_predictions": len(list(RUN_DIR.glob("predictions/epoch*/test/*/*.json"))),
              "has_test_analysis": any(RUN_DIR.glob("analysis_test_epoch*/criteria_verdict.json"))}
    (RUN_DIR / "run_status.json").write_text(json.dumps(status, indent=2), encoding="utf-8")
    archive_path = shutil.make_archive(str(RUN_DIR) + "_export", "zip", root_dir=RUN_DIR)
    destination = prepare_destination(DRIVE_SERVICE, DRIVE_PARENT_ID)
    receipt = upload_results(DRIVE_SERVICE, RUN_DIR, destination, archive_path)
    (RUN_DIR / "drive_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print("ĐÃ LƯU DRIVE, CHECKSUM ĐÚNG:", receipt["url"])
    print("Trạng thái thực tế:", status)
    ''')
    return {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3 (Colab)",
                "language": "python", "name": "python3"}, "language_info": {"name": "python"}},
            "nbformat": 4, "nbformat_minor": 5}


if __name__ == "__main__":
    notebook = build_notebook()
    TARGET.write_text(json.dumps(notebook, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("Đã tạo", TARGET.relative_to(ROOT), "-", len(notebook["cells"]), "ô")
