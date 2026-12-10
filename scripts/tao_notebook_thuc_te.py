"""Dựng notebook tự mang mã nguồn; không đọc dữ liệu hoặc notebook cũ."""
from __future__ import annotations

import ast
import base64
import hashlib
import io
import json
import textwrap
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "eval/notebooks/ViGuard_HienPhat_Benchmark.ipynb"


def source_payload(root=ROOT, extra_eval=()):
    paths = [root / "constraints.txt", root / "engine/pyproject.toml",
             root / "eval/requirements-benchmark.txt", root / "eval/chinh_sach.json", root / "scripts/tai_mo_hinh.py",
             root / "scripts/mo_hinh.sha256"]
    paths += sorted((root / "engine/viguard_engine").glob("*.py"))
    paths += [root / "eval" / name for name in (
        "notebook_worker.py", "benchmark_session.py", "benchmark_stats.py", "benchmark_plots.py",
        "benchmark_drive.py", "real_input_loader.py", "chay_danh_gia.py", "metrics.py", *extra_eval)]
    # Git có thể checkout CRLF trên Windows; payload phải tái lập trên Linux/Colab.
    contents = {p: p.read_bytes().replace(b"\r\n", b"\n") for p in paths}
    manifest = {"schema": 1, "scope": "source only; no documents, labels, predictions or notebooks",
                "files_sha256": {p.relative_to(root).as_posix(): hashlib.sha256(contents[p]).hexdigest() for p in paths}}
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for p in paths:
            if p.is_symlink() or not p.resolve().is_relative_to(root.resolve()):
                raise ValueError("Source outside repo")
            info = zipfile.ZipInfo(p.relative_to(root).as_posix(), (2026, 12, 9, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, contents[p])
        info = zipfile.ZipInfo("embedded_manifest.json", (2026, 12, 9, 0, 0, 0))
        info.compress_type = zipfile.ZIP_DEFLATED
        archive.writestr(info, json.dumps(manifest, ensure_ascii=False, sort_keys=True))
    return buffer.getvalue()


def build_notebook():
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

    md("v2-intro", """
    # ViGuard · benchmark tài liệu thực (v2)

    Chạy từng ô trong VS Code với kernel Colab. Notebook tự mang mã nguồn;
    **không cần upload ZIP mã cũ, không dùng Docker, không huấn luyện**.
    Bạn điều khiển từng bước và tự xem kết quả. Agent không đọc tài liệu của bạn.

    Môi trường suy luận là **venv riêng, CPU**, không dùng thư viện đang nạp trong kernel Colab.
    Không phải gỡ TorchAudio hoặc Restart Kernel để sửa import. Mỗi lệnh worker chạy trong
    Python mới; vì vậy mô hình được nạp/warm-up lại mỗi cấu hình, không tính vào thời gian suy luận.
    Lần cài đầu và tải trọng số cần mạng; các bước đo dùng cache mô hình ghim, chế độ offline.

    Quy trình: **cấu hình → môi trường → tokenizer/mô hình → Drive/đầu vào → 5 cấu hình
    → bảng số đếm → nhãn đáp án/kiểm định → lưu Drive**. Chỉ chạy tiếp khi bước trước báo QUA.
    Thiếu nhãn thì chưa thể có Precision/Recall/F1/F2 hoặc kiểm định chất lượng.
    """)
    md("v2-config-note", """
    ## 1. Cấu hình phiên

    Các ID Drive của bạn đã điền sẵn. `RUN_ID` mới tạo một phiên mới; giữ lại ID đã in
    nếu chỉ kết nối lại kernel và muốn xem kết quả đã lưu. Không đổi chính sách/ngưỡng/mã giữa phiên.
    Giữ một biến thể cho mỗi nhóm nguồn để tránh đếm trùng Word/PDF.
    """)
    code("v2-config", '''
    import base64, hashlib, io, json, os, platform, shutil, subprocess, sys, venv, zipfile
    from datetime import datetime, timezone
    from pathlib import Path, PurePosixPath
    from IPython.display import display, Image, FileLink

    if not (3, 11) <= sys.version_info[:2] <= (3, 13):
        raise RuntimeError("Notebook hỗ trợ Python 3.11–3.13; chọn kernel tương ứng.")
    BASE = Path("/content/viguard-benchmark-v2") if Path("/content").is_dir() else Path.cwd() / "eval/runs/benchmark-v2"
    BASE.mkdir(parents=True, exist_ok=True)
    RUN_ID = "hien_phat_" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    REAL_DATA_DRIVE_ID = "1xS8Rgw7JVx0ncj_thjtU6K0oODeFOQC4"
    DRIVE_PARENT_ID = "10nAwUDnwoSxJvzAi2xsaewhoAc0QvkIE"
    LOCAL_INPUT_ZIP = None  # Path("...") nếu tự upload ZIP trong kernel; mặc định dùng Drive.
    INCLUDE_PDF_VARIANTS = False
    ALLOW_LEGACY_DOC = True  # DOC cũ: antiword; Linux có thể cài khi chính bạn chạy bước đọc.
    DEVICE = "cpu"
    SEED = 2026
    CONFIGURATIONS = ["regex", "gliner_tho", "gliner_hau_xu_ly", "regex_gliner", "viguard"]
    POLICY = {}
    BOOTSTRAP = 2000
    PERMUTATIONS = 9999
    print("Phiên:", RUN_ID, "| kernel:", platform.python_version(), platform.system())
    print("Các bước bên dưới chỉ dùng venv riêng; CPU, không huấn luyện.")
    ''')
    payload = source_payload()
    digest = hashlib.sha256(payload).hexdigest()
    md("v2-source-note", """
    ## 2. Khôi phục mã đi kèm notebook

    Ô này chỉ ghi mã nguồn vào thư mục riêng có SHA-256, không đọc tài liệu hoặc lấy mã từ Drive.
    Mã worker nằm trong `CODE/eval/notebook_worker.py` để bạn mở xem; các ô gọi worker vẫn là Python thông thường.
    """)
    code("v2-source", '''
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
                raise ValueError("Mã của phiên này đã sửa; dùng notebook/phiên mới để đo.")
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
    SETTINGS_PATH = WORK / (RUN_ID + ".json")
    SETTINGS = {"work": str(WORK), "run_dir": str(RUN_DIR), "model_root": str(MODEL_ROOT),
        "device": DEVICE, "seed": SEED, "configurations": CONFIGURATIONS, "policy": POLICY,
        "bootstrap": BOOTSTRAP, "permutations": PERMUTATIONS,
        "include_pdf_variants": INCLUDE_PDF_VARIANTS, "allow_legacy_doc": ALLOW_LEGACY_DOC}
    def save_settings():
        SETTINGS_PATH.write_text(json.dumps(SETTINGS, ensure_ascii=False, indent=2), encoding="utf-8")
    save_settings()
    print("Mã:", CODE)
    print("Kết quả:", RUN_DIR)
    print("Nguồn nhúng:", len(SOURCE_MANIFEST["files_sha256"]), "tệp; không có dữ liệu thật.")
    '''.replace("__PAYLOAD_SHA256__", digest).replace("__PAYLOAD_B64__", base64.b64encode(payload).decode()))
    md("v2-env-note", """
    ## 3. Tạo môi trường sạch, cài đúng thư viện

    Venv không dùng system-site-packages. Torch CPU tải từ kho chính thức PyTorch;
    thư viện mô hình giữ phiên bản trong `constraints.txt`, bổ sung SentencePiece/Protobuf rõ ràng.
    Venv tạo không gọi ensurepip; pip của kernel chỉ dùng để cài pip vào venv bằng `--python`.
    Không cài thư viện mô hình vào kernel Colab. Lần đầu có thể mất vài phút, log nằm dưới ô.
    Những lần sau cùng môi trường sẽ kiểm tra và dùng lại.
    """)
    code("v2-env", '''
    env_hash = hashlib.sha256((CODE / "constraints.txt").read_bytes() +
        (CODE / "eval/requirements-benchmark.txt").read_bytes() + sys.version.encode()).hexdigest()[:16]
    ENV_DIR = BASE / "environments" / env_hash
    PYTHON = ENV_DIR / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not PYTHON.exists() or not (ENV_DIR / "pyvenv.cfg").is_file():
        venv.EnvBuilder(with_pip=False, system_site_packages=False).create(ENV_DIR)
    CHILD_ENV = os.environ.copy()
    for name in ("PYTHONPATH", "PYTHONHOME", "HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "HF_HUB_CACHE"):
        CHILD_ENV.pop(name, None)
    CHILD_ENV.update(PYTHONNOUSERSITE="1", PYTHONIOENCODING="utf-8", MPLBACKEND="Agg", PYTHONHASHSEED=str(SEED))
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
    # Colab Python 3.13 có thể lỗi ensurepip. pip --python hỗ trợ venv chưa có pip.
    pip_ready = subprocess.run([str(PYTHON), "-I", "-m", "pip", "--version"],
        env=CHILD_ENV, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
    if not pip_ready:
        command([sys.executable, "-m", "pip", "--python", ENV_DIR, "install", "pip"],
                "bootstrap_pip.log")
    command([PYTHON, "-I", "-m", "pip", "--version"], "verify_pip.log")
    if not (ENV_DIR / "installed.ok").is_file():
        torch_pin = next(line.strip() for line in (CODE / "constraints.txt").read_text(encoding="utf-8").splitlines()
                         if line.startswith("torch=="))
        command([PYTHON, "-I", "-X", "utf8", "-m", "pip", "install", torch_pin,
                 "--index-url", "https://download.pytorch.org/whl/cpu"], "install_torch.log")
        command([PYTHON, "-I", "-X", "utf8", "-m", "pip", "install", "-c", CODE / "constraints.txt",
                 "-r", CODE / "eval/requirements-benchmark.txt"], "install_libraries.log")
        command([PYTHON, "-I", "-X", "utf8", "-m", "pip", "check"], "pip_check.log")
        (ENV_DIR / "installed.ok").write_text(env_hash, encoding="utf-8")
    def step(name, configuration=None):
        save_settings()
        argv = [PYTHON, "-I", "-X", "utf8", "-u", CODE / "eval/notebook_worker.py", name, "--settings", SETTINGS_PATH]
        if configuration is not None:
            argv += ["--configuration", configuration]
        command(argv, "step_" + name + ("_" + configuration if configuration else "") + ".log")
    step("imports")
    command([PYTHON, "-I", "-X", "utf8", "-m", "pip", "freeze"], "requirements_resolved.txt")
    print("MÔI TRƯỜNG QUA. Python riêng:", PYTHON)
    ''')
    md("v2-model-note", """
    ## 4. Kiểm tra tokenizer và nạp thử mô hình trước dữ liệu

    Đọc `spm.model` bằng SentencePiece rồi thử **AutoTokenizer giống cách GLiNER gọi**,
    kiểm tra SHA-256 của tokenizer, tải revision mô hình đã ghim và warm-up câu tổng hợp.
    Chỉ khi báo **MÔ HÌNH QUA** mới chuyển sang Drive. Không dùng tài liệu thật để thử môi trường.
    """)
    code("v2-model", '''
    step("models")
    print("Thông tin tokenizer:", json.loads((WORK / "tokenizer_ok.json").read_text(encoding="utf-8")))
    ''')
    md("v2-drive-note", """
    ## 5. Kết nối Drive và tải đúng đầu vào

    Tài khoản của bạn phải đọc được tệp đầu vào và thêm tệp được vào thư mục kết quả đã chọn.
    Ô kiểm tra quyền và checksum mỗi lần tải, không dựa vào ZIP cũ còn trong `/content`.
    Nếu đã tự upload ZIP, điền `LOCAL_INPUT_ZIP` ở bước 1; bước lưu Drive vẫn kết nối riêng.
    """)
    code("v2-drive", '''
    # Không tải tài liệu khi preflight chưa qua.
    if not (WORK / "preflight_ok.json").is_file():
        raise RuntimeError("Chạy bước 4 và chờ MÔ HÌNH QUA trước.")
    sys.path.insert(0, str(CODE / "eval"))
    DRIVE_SERVICE = None
    def connect_drive():
        from google.colab import auth
        import google.auth
        from googleapiclient.discovery import build
        auth.authenticate_user()
        credentials, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/drive"])
        return build("drive", "v3", credentials=credentials, cache_discovery=False)
    if LOCAL_INPUT_ZIP is None:
        from googleapiclient.http import MediaIoBaseDownload
        from benchmark_drive import prepare_destination
        DRIVE_SERVICE = connect_drive()
        DRIVE_BENCHMARK_ID = prepare_destination(DRIVE_SERVICE, DRIVE_PARENT_ID)
        metadata = DRIVE_SERVICE.files().get(fileId=REAL_DATA_DRIVE_ID,
            fields="id,size,md5Checksum", supportsAllDrives=True).execute()
        if not metadata.get("md5Checksum") or int(metadata.get("size", 0)) > 100_000_000:
            raise ValueError("Cần tệp đầu vào nhị phân dưới 100 MB và có checksum Drive.")
        packet = WORK / ("input_" + REAL_DATA_DRIVE_ID + ".zip")
        partial = packet.with_suffix(".download")
        request = DRIVE_SERVICE.files().get_media(fileId=REAL_DATA_DRIVE_ID, supportsAllDrives=True)
        try:
            with partial.open("wb") as stream:
                downloader = MediaIoBaseDownload(stream, request, chunksize=1024*1024)
                done = False
                while not done:
                    status, done = downloader.next_chunk(num_retries=3)
                    if stream.tell() > 100_000_000:
                        raise ValueError("Tệp tải vượt 100 MB.")
                    if status:
                        print(f"Tải đầu vào {status.progress():.0%}", flush=True)
            if hashlib.md5(partial.read_bytes()).hexdigest() != metadata["md5Checksum"]:
                raise ValueError("Checksum Drive không khớp; chưa dùng dữ liệu.")
            if not zipfile.is_zipfile(partial):
                raise ValueError("Tệp phải là ZIP dữ liệu hoặc DOCX/XLSX.")
            partial.replace(packet)
        finally:
            if partial.exists():
                partial.unlink()
    else:
        packet = Path(LOCAL_INPUT_ZIP).resolve(strict=True)
    SETTINGS["input_zip"] = str(packet)
    save_settings()
    print("Đầu vào sẵn sàng. Chưa trích chữ hoặc chạy suy luận.")
    ''')
    md("v2-inputs-note", """
    ## 6. Trích chữ và chốt đầu vào của phiên

    Nhận ZIP tài liệu gốc hoặc gói JSON đã chuẩn bị, có thể có thư mục con; DOCX/XLSX cũng nhận trực tiếp.
    Tệp đọc lỗi/không hỗ trợ được ghi riêng. PDF ảnh chưa OCR, Excel chỉ trích chữ trong ô;
    đây chưa phải kiểm tra chức năng che xuất nguyên tệp PDF/Excel.
    Mỗi nguồn chọn một biến thể; bảng dưới chỉ hiển thị ID, số từ và cách trích.
    """)
    code("v2-inputs", '''
    step("inputs")
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(WORK / "requirements_resolved.txt", RUN_DIR / "requirements_resolved.txt")
    shutil.copyfile(WORK / "imports_ok.json", RUN_DIR / "environment.json")
    shutil.copyfile(WORK / "tokenizer_ok.json", RUN_DIR / "tokenizer.json")
    print("Protocol:", RUN_DIR / "protocol.json")
    print("Mẫu để tự gán nhãn:", RUN_DIR / "gold_template")
    ''')
    md("v2-predict-note", """
    ## 7. Chạy từng cấu hình, quan sát checkpoint

    Chạy lần lượt các ô. Log chỉ có ID, thời gian và số dự đoán; văn bản thật lưu riêng trong
    checkpoint để bạn tự xem. Mỗi tài liệu được ghi ngay; lỗi giữa chừng không được coi là cấu hình hoàn tất.
    Không ghi đè checkpoint: muốn đo lại hãy tạo RUN_ID mới. Không sửa ngưỡng theo tập này.
    """)
    for key, label in [("regex", "Regex"), ("gliner_tho", "GLiNER thuần"),
                       ("gliner_hau_xu_ly", "GLiNER + hậu xử lý"),
                       ("regex_gliner", "Regex + GLiNER"), ("viguard", "ViGuard đầy đủ")]:
        code("v2-predict-" + key.replace("_", "-"), f'# {label}\nstep("predict", "{key}")')
    md("v2-describe-note", """
    ## 8. Bảng và biểu đồ mô tả

    Số dự đoán và thời gian **không phải độ chính xác**. Thời gian đo một lượt mỗi tài liệu,
    loại thời gian tải/nạp/warm-up; chưa dùng để kết luận thống kê về tốc độ. Cần đủ 5 cấu hình hoàn tất.
    """)
    code("v2-describe", '''
    step("describe")
    for name in ("predictions_descriptive.png", "elapsed_s_descriptive.png"):
        display(Image(filename=str(RUN_DIR / name)))
    print("Bảng:", RUN_DIR / "counts_NOT_accuracy.csv")
    ''')
    md("v2-gold-note", """
    ## 9. Chấm chất lượng và kiểm định khi có nhãn đã duyệt

    Chưa có đáp án thì để `GOLD_DIR=None`: ô chấm sẽ bỏ qua, không tạo chỉ số giả.
    Sao chép thư mục `gold_template` ra thư mục nhãn riêng, tự gán `entities`
    (`start`, `end`, `type`, `text`) trên đúng chữ trong `selected_inputs.json`,
    giữ `id`/`text_sha256`, đổi `reviewed=true` sau khi duyệt từng tài liệu.
    Mẫu entities rỗng chỉ thành đáp án âm tính khi bạn xác nhận đã duyệt.

    Ví dụ cấu trúc nhãn: `{"start": 0, "end": 3, "type": "HO_TEN", "text": "..."}`;
    vị trí và chữ phải khớp thật. Không lấy dự đoán làm đáp án. Khai báo người duyệt và
    việc gán nhãn trước/sau khi xem dự đoán để báo cáo giới hạn trung thực.

    Có nhãn sẽ xuất P/R/F1/F2, macro, chỉ số che kín/lộ, kết quả theo loại, ma trận lỗi,
    KTC bootstrap cặp theo tài liệu, hoán vị cặp theo tài liệu và hiệu chỉnh Holm.
    Với ≤14 tài liệu dùng hoán vị chính xác; p-value nhỏ không được bảo đảm khi mẫu ít.
    Cùng doanh nghiệp và ít nguồn chỉ cho kết luận thăm dò; nhiều biến thể cùng nhóm bị chặn chấm.
    """)
    code("v2-gold-config", '''
    GOLD_DIR = None  # Path("/content/.../nhan_da_duyet")
    GOLD_REVIEWED = False
    GOLD_REVIEWER = ""
    GOLD_EXPOSURE = ""  # "before_predictions" hoặc "after_predictions"
    SETTINGS.update(gold_dir=str(GOLD_DIR) if GOLD_DIR else None, gold_reviewed=GOLD_REVIEWED,
                    gold_reviewer=GOLD_REVIEWER, gold_exposure=GOLD_EXPOSURE)
    save_settings()
    ''')
    code("v2-score", '''
    step("score")
    analysis = RUN_DIR / "labeled_analysis"
    if analysis.is_dir():
        for chart in sorted(analysis.glob("*.png")):
            display(Image(filename=str(chart)))
    ''')
    md("v2-save-note", """
    ## 10. Lưu vào Drive → benchmark → tên phiên

    Bạn chủ động chạy ô này để lưu các kết quả hiện có, kể cả checkpoint chưa hoàn tất.
    `run_status.json` ghi rõ cấu hình nào hoàn tất, đã có nhãn/chỉ số hay chưa;
    lưu Drive thành công không có nghĩa benchmark hoàn tất.
    Bản xuất gồm văn bản/dự đoán thật, **chỉ chia sẻ riêng và không commit Git**.
    Drive xác minh MD5 từng tệp rồi mới báo đã lưu. Kết nối lại có thể chạy riêng bước lưu.
    """)
    code("v2-save", '''
    if not (RUN_DIR / "protocol.json").exists():
        raise RuntimeError("Chưa có phiên đầu vào để lưu.")
    completed = []
    for key in CONFIGURATIONS:
        path = RUN_DIR / ("predictions_" + key + ".json")
        if path.exists() and json.loads(path.read_text(encoding="utf-8")).get("complete"):
            completed.append(key)
    status = {"completed": completed, "all_configurations_complete": completed == CONFIGURATIONS,
              "has_labeled_analysis": (RUN_DIR / "labeled_analysis/summary.csv").is_file()}
    (RUN_DIR / "run_status.json").write_text(json.dumps(status, indent=2), encoding="utf-8")
    archive_path = shutil.make_archive(str(RUN_DIR) + "_export", "zip", root_dir=RUN_DIR)
    SAVE_TO_DRIVE = True
    if SAVE_TO_DRIVE:
        from benchmark_drive import prepare_destination, upload_results
        if DRIVE_SERVICE is None:
            DRIVE_SERVICE = connect_drive()
        destination = prepare_destination(DRIVE_SERVICE, DRIVE_PARENT_ID)
        receipt = upload_results(DRIVE_SERVICE, RUN_DIR, destination, archive_path)
        (RUN_DIR / "drive_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
        print("ĐÃ LƯU DRIVE, CHECKSUM ĐÚNG:", receipt["url"])
    else:
        display(FileLink(archive_path))
    print("Trạng thái thực tế:", status)
    ''')
    return {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3 (Colab)",
                "language": "python", "name": "python3"}, "language_info": {"name": "python"}},
            "nbformat": 4, "nbformat_minor": 5}


if __name__ == "__main__":
    notebook = build_notebook()
    TARGET.write_text(json.dumps(notebook, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"Đã dựng {TARGET.name}: {len(notebook['cells'])} ô, source-only, output rỗng.")
