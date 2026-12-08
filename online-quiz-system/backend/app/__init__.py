"""Online Quiz System - Flask application package.

Heavy imports happen inside create_app() so the pure modules under
app.services can be imported (and unit-tested) without Flask or SQLAlchemy.
"""


def create_app(overrides=None):
    import logging
    import os

    from flask import Flask, jsonify, request, send_from_directory
    from sqlalchemy.exc import OperationalError, SQLAlchemyError
    from werkzeug.exceptions import HTTPException

    from .config import load_config
    from .db import db
    from .errors import ApiError
    from .routes import register_blueprints

    logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"),
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    log = logging.getLogger("quiz.app")

    config = dict(load_config() if overrides is None else overrides)
    frontend_dir = config.get("FRONTEND_DIR") or os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "..", "frontend"))
    app = Flask(__name__, static_folder=frontend_dir, static_url_path="")
    app.config.update(config)
    db.init_app(app, config["DATABASE_URL"])

    if config.get("CORS_ORIGINS"):
        origins = set(config["CORS_ORIGINS"])

        @app.after_request
        def _cors(resp):
            origin = request.headers.get("Origin")
            if origin in origins:
                resp.headers["Access-Control-Allow-Origin"] = origin
                resp.headers["Access-Control-Allow-Credentials"] = "true"
                resp.headers["Access-Control-Allow-Headers"] = "Content-Type"
                resp.headers["Access-Control-Allow-Methods"] = "GET,POST,PUT,DELETE,OPTIONS"
                resp.headers["Vary"] = "Origin"
            return resp

    register_blueprints(app)

    @app.get("/")
    def index():
        return send_from_directory(app.static_folder, "index.html")

    @app.errorhandler(ApiError)
    def _api_error(err):
        return jsonify({"error": err.message}), err.status

    @app.errorhandler(OperationalError)
    def _db_down(err):
        db.Session.remove()
        log.error("Database unavailable: %s", err)
        return jsonify({"error": "The database is temporarily unavailable."}), 503

    @app.errorhandler(SQLAlchemyError)
    def _db_error(err):
        db.Session.rollback()
        log.exception("Database error")
        return jsonify({"error": "A database error occurred."}), 500

    @app.errorhandler(HTTPException)
    def _http_error(err):
        if request.path.startswith("/api/"):
            return jsonify({"error": err.description}), err.code
        return err

    @app.errorhandler(Exception)
    def _unexpected(err):
        log.exception("Unhandled error")
        if request.path.startswith("/api/"):
            return jsonify({"error": "Internal server error."}), 500
        raise err

    return app
