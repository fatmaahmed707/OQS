# Multi-arch friendly: python:3.12-slim and psycopg2-binary publish arm64 + amd64 images/wheels.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/backend \
    PORT=8000

WORKDIR /app

COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

COPY backend/app backend/app
COPY backend/run.py backend/run.py
COPY database database
COPY frontend frontend
COPY scripts scripts

RUN chmod +x scripts/entrypoint.sh \
 && useradd --system --uid 10001 --no-create-home quiz
USER 10001

EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --start-period=30s --retries=3 \
  CMD python -c "import urllib.request,os;urllib.request.urlopen('http://127.0.0.1:%s/api/health'%os.environ.get('PORT','8000'),timeout=2)"

ENTRYPOINT ["/app/scripts/entrypoint.sh"]
