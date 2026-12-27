FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    SYNTERRA_ENV=production \
    SYNTERRA_HOST=0.0.0.0 \
    SYNTERRA_DUCKDB_PATH=/data/synterra.duckdb

WORKDIR /app

# Create mount target directory for persistent Railway volume
RUN mkdir -p /data

COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

COPY app ./app

EXPOSE 8000

# Single worker required for DuckDB file-backed read/write lock safety
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1"]
