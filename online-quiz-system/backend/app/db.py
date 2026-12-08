"""Engine and scoped-session management (SQLAlchemy 2.0)."""
import logging
import time

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import scoped_session, sessionmaker

log = logging.getLogger("quiz.db")


class Database:
    def __init__(self):
        self.engine = None
        self.Session = None

    def init_app(self, app, url):
        parsed = make_url(url)
        kwargs = {"pool_pre_ping": True, "future": True}
        if parsed.get_backend_name() == "sqlite":
            # Only used by the optional quick test mode, never for deployments.
            from sqlalchemy.pool import StaticPool
            kwargs.update(connect_args={"check_same_thread": False}, poolclass=StaticPool)
        else:
            kwargs.update(pool_size=5, max_overflow=5, pool_recycle=1800,
                          connect_args={"connect_timeout": 5})
        self.engine = create_engine(url, **kwargs)
        if parsed.get_backend_name() == "sqlite":
            @event.listens_for(self.engine, "connect")
            def _fk_on(dbapi_conn, _):
                dbapi_conn.execute("PRAGMA foreign_keys=ON")
        self.Session = scoped_session(sessionmaker(bind=self.engine, expire_on_commit=False))
        app.teardown_appcontext(lambda exc: self.Session.remove())
        log.info("Database configured: backend=%s host=%s port=%s db=%s",
                 parsed.get_backend_name(), parsed.host, parsed.port, parsed.database)

    @property
    def session(self):
        return self.Session()


db = Database()


def wait_for_database(engine, timeout=60, interval=2):
    """Block until the database answers SELECT 1, logging every failed attempt."""
    deadline = time.monotonic() + timeout
    attempt = 0
    while True:
        attempt += 1
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            log.info("Database is reachable (attempt %d).", attempt)
            return
        except OperationalError as exc:
            reason = str(exc.orig).strip().splitlines()[0] if exc.orig else str(exc)
            log.warning("Database not reachable (attempt %d): %s", attempt, reason)
            if time.monotonic() >= deadline:
                log.error("Giving up after %ss. Check DB_HOST/DB_PORT/credentials and network access.", timeout)
                raise
            time.sleep(interval)
