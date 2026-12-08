"""Configuration loaded from environment variables only.

Nothing here depends on a fixed host name or IP address: the database location
is changed between deployment stages by editing DB_HOST (see DEPLOYMENT.md).
"""
import os

from sqlalchemy.engine import URL


def _bool(value, default=False):
    if value is None:
        return default
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def build_database_url(env=None):
    """Build the SQLAlchemy URL from DB_* variables (or a full DATABASE_URL)."""
    env = os.environ if env is None else env
    if env.get("DATABASE_URL"):
        return env["DATABASE_URL"]
    missing = [k for k in ("DB_HOST", "DB_NAME", "DB_USER", "DB_PASSWORD") if not env.get(k)]
    if missing:
        raise RuntimeError("Missing database environment variables: " + ", ".join(missing))
    # URL.create() escapes special characters in the password for us.
    return URL.create(
        "postgresql+psycopg2",
        username=env["DB_USER"],
        password=env["DB_PASSWORD"],
        host=env["DB_HOST"],
        port=int(env.get("DB_PORT", "5432")),
        database=env["DB_NAME"],
    )


def load_config(env=None):
    env = os.environ if env is None else env
    secret = env.get("SECRET_KEY")
    if not secret:
        raise RuntimeError("SECRET_KEY is not set. Generate one with: python -c 'import secrets; print(secrets.token_hex(32))'")
    flask_env = env.get("FLASK_ENV", "production").lower()
    return {
        "SECRET_KEY": secret,
        "FLASK_ENV": flask_env,
        "DEBUG": flask_env == "development",
        "DATABASE_URL": build_database_url(env),
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SAMESITE": "Lax",
        # Keep False for plain-HTTP demos (VM/Minikube); set true behind HTTPS.
        "SESSION_COOKIE_SECURE": _bool(env.get("SESSION_COOKIE_SECURE"), False),
        "FRONTEND_DIR": env.get("FRONTEND_DIR"),
        # Only needed if the frontend is served from a different origin.
        "CORS_ORIGINS": [o.strip() for o in env.get("CORS_ORIGINS", "").split(",") if o.strip()],
    }
