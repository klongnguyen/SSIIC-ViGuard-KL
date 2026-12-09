"""PaddleOCR cục bộ qua tiến trình riêng; chỉ dùng model ở đường dẫn cấu hình."""
from __future__ import annotations

import base64
import io
import json
import os
import subprocess
import tempfile
from pathlib import Path

if __package__:
    from .document import DocumentRejected, MAX_PIXELS
else:  # file chạy bằng Python của venv OCR, không import engine/GLiNER
    MAX_PIXELS = 10_000_000


def local_ocr(png: bytes) -> list[dict]:
    python = os.environ.get("VIGUARD_OCR_PYTHON")
    detector = os.environ.get("VIGUARD_OCR_DET_DIR")
    recognizer = os.environ.get("VIGUARD_OCR_REC_DIR")
    if not python or not detector or not recognizer:
        raise DocumentRejected("Chưa cấu hình Python/model PaddleOCR cục bộ.")
    if not Path(python).is_file() or not all(Path(p).is_dir() for p in (detector, recognizer)):
        raise DocumentRejected("Không tìm thấy Python/model PaddleOCR cục bộ.")
    if not all((Path(folder) / name).is_file() for folder in (detector, recognizer)
               for name in ("inference.json", "inference.yml", "inference.pdiparams")):
        raise DocumentRejected("Model OCR chưa tải đầy đủ; không tự tải trong yêu cầu xử lý tài liệu.")
    env = os.environ.copy()
    cache = Path(os.environ.get("VIGUARD_OCR_CACHE", str(Path(tempfile.gettempdir()) / "viguard-ocr-runtime"))).resolve()
    cache.mkdir(parents=True, exist_ok=True)
    env.update(PYTHONDONTWRITEBYTECODE="1", HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
               HF_HUB_DISABLE_TELEMETRY="1", PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK="True",
               PADDLE_PDX_CACHE_HOME=str(cache / "paddlex"), PADDLE_EXTENSION_DIR=str(cache / "extensions"))
    if os.name == "nt":
        env["USERPROFILE"] = str(cache)  # cache native của tiến trình con, không đổi cấu hình người dùng
    request = json.dumps({"png": base64.b64encode(png).decode("ascii"), "detector": detector,
                          "recognizer": recognizer}).encode()
    try:
        proc = subprocess.run([python, "-X", "utf8", str(Path(__file__).resolve())], input=request,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, timeout=120,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), check=False)
        if proc.returncode or len(proc.stdout) > (2 << 20):
            raise DocumentRejected("PaddleOCR không hoàn tất.")
        result = json.loads(proc.stdout)
        if not isinstance(result, list) or len(result) > 5000:
            raise ValueError
        return result
    except (OSError, subprocess.TimeoutExpired, ValueError):
        raise DocumentRejected("PaddleOCR lỗi hoặc quá thời gian; không xuất trang chưa đọc.") from None


def _worker() -> None:
    import contextlib
    import sys
    import numpy as np
    from PIL import Image
    request = json.loads(sys.stdin.buffer.read(48 << 20))
    image = Image.open(io.BytesIO(base64.b64decode(request["png"], validate=True))).convert("RGB")
    if image.width * image.height > MAX_PIXELS:
        raise ValueError
    import socket
    def no_network(*args, **kwargs):
        raise OSError("OCR worker runs offline")
    socket.socket.connect = no_network
    socket.socket.connect_ex = no_network
    socket.create_connection = no_network
    @contextlib.contextmanager
    def native_quiet(target):
        saved = [os.dup(1), os.dup(2)]
        try:
            os.dup2(target.fileno(), 1)
            os.dup2(target.fileno(), 2)
            yield
        finally:
            for number, descriptor in zip((1, 2), saved):
                os.dup2(descriptor, number)
                os.close(descriptor)
    with open(os.devnull, "w") as quiet, contextlib.redirect_stdout(quiet), contextlib.redirect_stderr(quiet), native_quiet(quiet):
        from paddleocr import PaddleOCR
        import yaml
        recognizer_name = yaml.safe_load((Path(request["recognizer"]) / "inference.yml").read_text(encoding="utf-8"))["Global"]["model_name"]
        charset = yaml.safe_load((Path(request["recognizer"]) / "inference.yml").read_text(encoding="utf-8"))["PostProcess"]["character_dict"]
        # Model Latin hiện có thể thiếu nguyên âm tiếng Việt có thanh điệu, dù confidence cao.
        limited_charset = any(chr(c) not in charset for c in range(0x1EA0, 0x1EFA))
        if recognizer_name not in {"latin_PP-OCRv5_mobile_rec", "latin_PP-OCRv3_mobile_rec"}:
            raise ValueError
        engine = PaddleOCR(text_detection_model_name="PP-OCRv5_server_det",
                           text_recognition_model_name=recognizer_name,
                           text_detection_model_dir=request["detector"],
                           text_recognition_model_dir=request["recognizer"], device="cpu",
                           use_doc_orientation_classify=False, use_doc_unwarping=False,
                           use_textline_orientation=False, text_rec_score_thresh=0.0, cpu_threads=2,
                           enable_mkldnn=False)
        results = list(engine.predict(np.asarray(image)))
    lines = []
    for result in results:
        payload = result.json
        if isinstance(payload, str):
            payload = json.loads(payload)
        payload = payload.get("res", payload)
        texts, scores, polygons = payload["rec_texts"], payload["rec_scores"], payload["rec_polys"]
        if len(payload.get("dt_polys", polygons)) != len(polygons):
            raise ValueError  # có vùng đã phát hiện nhưng không đọc được: chặn cả trang
        if not len(texts) == len(scores) == len(polygons) or len(texts) > 5000:
            raise ValueError
        for text, score, polygon in zip(texts, scores, polygons):
            xs, ys = zip(*polygon)
            lines.append({"text": text, "score": float(score), "limited_charset": limited_charset,
                          "box": [max(0, min(xs) / image.width), max(0, min(ys) / image.height),
                                  min(1, max(xs) / image.width), min(1, max(ys) / image.height)]})
    sys.stdout.write(json.dumps(lines, ensure_ascii=False))


if __name__ == "__main__":
    try:
        _worker()
    except Exception:
        raise SystemExit(2) from None
