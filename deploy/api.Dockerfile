FROM python:3.11-slim

WORKDIR /srv
COPY engine/ engine/
COPY backend/ backend/
RUN pip install --no-cache-dir ./engine fastapi "uvicorn[standard]" pydantic

WORKDIR /srv/backend
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
