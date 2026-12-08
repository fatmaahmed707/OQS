import logging

from flask import Blueprint, jsonify
from sqlalchemy import text

from ..db import db

bp = Blueprint("health", __name__, url_prefix="/api")
log = logging.getLogger("quiz.health")


@bp.get("/health")
def health():
    """Liveness: the process is up (does not touch the database)."""
    return jsonify({"status": "ok"})


@bp.get("/ready")
def ready():
    """Readiness: the database answers. Returns 503 otherwise."""
    try:
        db.session.execute(text("SELECT 1"))
        return jsonify({"status": "ready", "database": "up"})
    except Exception as exc:  # noqa: BLE001 - report any failure as not ready
        log.warning("Readiness check failed: %s", exc)
        db.Session.remove()
        return jsonify({"status": "not ready", "database": "down"}), 503
