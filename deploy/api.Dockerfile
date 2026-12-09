# Image backend + engine (VL18). Build cần mạng một lần; chạy thì không cần mạng.
# Mô hình KHÔNG nằm trong image: gắn thư mục mô hình ở chế độ chỉ đọc (docker-compose.yml),
# để image nhỏ và tệp mô hình không bị đóng gói, phát tán cùng image (docs/tai-nguyen.md).
FROM python:3.11-slim
ARG VIGUARD_WITH_OCR=false

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /srv
COPY constraints.txt ./
COPY engine/ engine/
COPY backend/ backend/
COPY deploy/api-entrypoint.sh /usr/local/bin/api-entrypoint.sh

WORKDIR /srv/backend
# torch bản CPU (bản mặc định trên PyPI kéo theo thư viện CUDA vài GB không dùng tới).
# Mọi thư viện khác cài theo constraints.txt để cùng phiên bản với môi trường phát triển.
RUN pip install --index-url https://download.pytorch.org/whl/cpu "torch==2.15.0" \
 && pip install -c ../constraints.txt -r requirements.txt \
 && pip install -c ../constraints.txt -e "../engine[ner]" \
 && chmod 0755 /usr/local/bin/api-entrypoint.sh \
 && useradd --system --no-create-home --shell /usr/sbin/nologin viguard

# OCR tùy chọn trong venv riêng; mặc định không làm nặng image API/GLiNER.
RUN if [ "$VIGUARD_WITH_OCR" = "true" ]; then \
      apt-get update \
      && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 libgomp1 \
      && rm -rf /var/lib/apt/lists/* \
      && python -m venv /opt/viguard-ocr \
      && /opt/viguard-ocr/bin/pip install -r /srv/engine/requirements-ocr.txt; \
    fi

# Không chạy bằng root
USER viguard
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=60s --retries=5 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4).status == 200 else 1)"
ENTRYPOINT ["/usr/local/bin/api-entrypoint.sh"]
