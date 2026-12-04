FROM python:3.11-slim

WORKDIR /srv
COPY engine/ engine/
COPY backend/ backend/

WORKDIR /srv/backend
# Cài theo requirements.txt để cùng phiên bản đã ghim với môi trường phát triển
RUN pip install --no-cache-dir -r requirements.txt
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
