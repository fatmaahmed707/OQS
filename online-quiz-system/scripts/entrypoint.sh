#!/bin/sh
# Container entrypoint: wait for PostgreSQL, initialise/seed (idempotent), start gunicorn.
set -e
python /app/database/wait_for_db.py
if [ "${RUN_DB_INIT:-true}" = "true" ]; then
  python /app/database/seed.py
fi
exec gunicorn --bind "0.0.0.0:${PORT:-8000}" --workers "${GUNICORN_WORKERS:-2}" \
  --access-logfile - --error-logfile - "app:create_app()"
