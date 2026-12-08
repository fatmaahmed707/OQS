"""Block until PostgreSQL accepts connections (used by the container entrypoint)."""
import logging
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend"))

from flask import Flask  # noqa: E402

from app.config import build_database_url  # noqa: E402
from app.db import db, wait_for_database  # noqa: E402

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    db.init_app(Flask("wait"), build_database_url())
    try:
        wait_for_database(db.engine, timeout=int(os.environ.get("DB_WAIT_TIMEOUT", "60")))
    except Exception:
        sys.exit(1)
