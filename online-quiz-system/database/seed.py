"""Create tables and (idempotently) seed the admin account and sample data.

Usage (from the project root, with the DB_* / SECRET_KEY variables set):
    python database/seed.py

Environment:
    ADMIN_USERNAME / ADMIN_EMAIL / ADMIN_PASSWORD   admin account (ADMIN_PASSWORD required for first creation)
    SEED_STUDENT_PASSWORD                           optional: also create student 'student1'
    SEED_SAMPLE_DATA                                true (default) / false
The script is safe to run repeatedly and from several replicas at once (it takes a
PostgreSQL advisory lock while it works).
"""
import logging
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend"))

from sqlalchemy import select, text  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402
from werkzeug.security import generate_password_hash  # noqa: E402

from app.config import _bool, build_database_url  # noqa: E402
from app.db import db, wait_for_database  # noqa: E402
from app.models import Base, Choice, Question, Quiz, User  # noqa: E402

log = logging.getLogger("quiz.seed")
LOCK_ID = 727274  # arbitrary constant shared by all replicas

SAMPLE_QUIZZES = [
    {"title": "Introduction to Networking",
     "description": "Core networking concepts: addressing, protocols and devices.",
     "questions": [
         ("What does IP stand for?", ["Internet Protocol", "Internal Process", "Interface Program", "Integrated Packet"], 0),
         ("Which protocol is connection-oriented?", ["UDP", "TCP", "ICMP", "ARP"], 1),
         ("Which device connects different networks?", ["Hub", "Switch", "Router", "Repeater"], 2)]},
    {"title": "Cloud Computing Basics",
     "description": "Virtualization, containers and orchestration fundamentals.",
     "questions": [
         ("Which technology isolates processes using the host kernel?", ["Containers", "Hypervisor type 1", "BIOS", "Firmware"], 0),
         ("What does Kubernetes primarily do?", ["Compile code", "Orchestrate containers", "Store relational data", "Render web pages"], 1),
         ("Which is a Kubernetes object that keeps N identical Pods running?", ["Deployment", "ConfigMap", "Secret", "Ingress"], 0),
         ("What does a Docker volume provide?", ["Faster CPU", "Persistent data storage", "More RAM", "A firewall"], 1)]},
]


def seed(session, env=None):
    env = os.environ if env is None else env
    admin_name = env.get("ADMIN_USERNAME", "admin")
    admin = session.scalar(select(User).where(User.username == admin_name))
    if admin is None:
        password = env.get("ADMIN_PASSWORD")
        if not password:
            raise RuntimeError("ADMIN_PASSWORD must be set to create the administrator account.")
        admin = User(username=admin_name, email=env.get("ADMIN_EMAIL", "admin@example.com").lower(),
                     password_hash=generate_password_hash(password), role="admin")
        session.add(admin)
        session.flush()
        log.info("Created administrator '%s'.", admin_name)
    else:
        log.info("Administrator '%s' already exists - left unchanged.", admin_name)

    student_pw = env.get("SEED_STUDENT_PASSWORD")
    if student_pw and session.scalar(select(User).where(User.username == "student1")) is None:
        session.add(User(username="student1", email="student1@example.com",
                         password_hash=generate_password_hash(student_pw), role="student"))
        log.info("Created sample student 'student1'.")

    if _bool(env.get("SEED_SAMPLE_DATA"), True) and session.scalar(select(Quiz.id).limit(1)) is None:
        for spec in SAMPLE_QUIZZES:
            quiz = Quiz(title=spec["title"], description=spec["description"], created_by=admin.id, is_active=True)
            for order, (text_, options, right) in enumerate(spec["questions"], start=1):
                q = Question(question_text=text_, question_order=order)
                q.choices = [Choice(choice_text=o, is_correct=(i == right)) for i, o in enumerate(options)]
                quiz.questions.append(q)
            session.add(quiz)
        log.info("Inserted %d sample quizzes.", len(SAMPLE_QUIZZES))
    session.commit()


def initialise(engine, session_factory, env=None):
    """Create tables and seed, serialised across replicas on PostgreSQL."""
    is_pg = engine.dialect.name == "postgresql"
    lock_conn = engine.connect() if is_pg else None
    try:
        if lock_conn is not None:
            lock_conn.execute(text("SELECT pg_advisory_lock(:id)"), {"id": LOCK_ID})
        Base.metadata.create_all(engine)
        session = session_factory()
        try:
            seed(session, env)
        finally:
            session.close()
    finally:
        if lock_conn is not None:
            lock_conn.execute(text("SELECT pg_advisory_unlock(:id)"), {"id": LOCK_ID})
            lock_conn.close()


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    from flask import Flask
    app = Flask("seed")
    url = build_database_url()
    db.init_app(app, url)
    wait_for_database(db.engine, timeout=int(os.environ.get("DB_WAIT_TIMEOUT", "60")))
    initialise(db.engine, db.Session)
    log.info("Database initialised: %s", make_url(url).render_as_string(hide_password=True))


if __name__ == "__main__":
    main()
