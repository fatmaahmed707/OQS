"""Test fixtures. Tests NEVER touch the development database.

They use TEST_DATABASE_URL (default: PostgreSQL database 'quiz_test' on localhost, credentials from
TEST_DB_USER / TEST_DB_PASSWORD). The schema is dropped and recreated for every test.
For a quick run on a machine without PostgreSQL you may set TEST_DATABASE_URL=sqlite:// (tests only).
"""
import os

import pytest
from werkzeug.security import generate_password_hash

from app import create_app
from app.db import db
from app.models import Base, Choice, Question, Quiz, User


def _test_url():
    if os.environ.get("TEST_DATABASE_URL"):
        return os.environ["TEST_DATABASE_URL"]
    from sqlalchemy.engine import URL
    return URL.create("postgresql+psycopg2", username=os.environ.get("TEST_DB_USER", "quizuser"),
                      password=os.environ.get("TEST_DB_PASSWORD", ""), host=os.environ.get("TEST_DB_HOST", "localhost"),
                      port=int(os.environ.get("TEST_DB_PORT", "5432")), database=os.environ.get("TEST_DB_NAME", "quiz_test"))


@pytest.fixture()
def app():
    app = create_app({"SECRET_KEY": "test-secret", "DATABASE_URL": _test_url(), "TESTING": True,
                      "FRONTEND_DIR": None, "CORS_ORIGINS": []})
    Base.metadata.drop_all(db.engine)
    Base.metadata.create_all(db.engine)
    s = db.Session()
    admin = User(username="admin", email="admin@t.io", password_hash=generate_password_hash("AdminPass1"), role="admin")
    s.add_all([admin, User(username="stu", email="stu@t.io", password_hash=generate_password_hash("StudentPass1"), role="student"),
               User(username="stu2", email="stu2@t.io", password_hash=generate_password_hash("StudentPass2"), role="student")])
    s.flush()
    for title, active in (("Networking", True), ("Hidden", False), ("Other", True)):
        quiz = Quiz(title=title, description="d", created_by=admin.id, is_active=active)
        for order in (1, 2, 3):
            q = Question(question_text=f"{title} Q{order}", question_order=order)
            q.choices = [Choice(choice_text=f"c{i}", is_correct=(i == order - 1)) for i in range(4)]  # correct idx = order-1
            quiz.questions.append(q)
        s.add(quiz)
    s.commit()
    s.close()
    db.Session.remove()
    yield app
    db.Session.remove()
    Base.metadata.drop_all(db.engine)
    db.engine.dispose()


@pytest.fixture()
def client(app):
    return app.test_client()


def login(client, username, password):
    r = client.post("/api/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.get_json()
    return client


@pytest.fixture()
def student(app):
    return login(app.test_client(), "stu", "StudentPass1")


@pytest.fixture()
def student2(app):
    return login(app.test_client(), "stu2", "StudentPass2")


@pytest.fixture()
def admin(app):
    return login(app.test_client(), "admin", "AdminPass1")


def quiz_id(title="Networking"):
    return db.session.query(Quiz.id).filter_by(title=title).scalar()


def correct_answers(qid, wrong=()):
    """Build a submission: correct choices, except for the (0-based) question positions in `wrong`."""
    quiz = db.session.get(Quiz, qid)
    out = []
    for pos, q in enumerate(quiz.questions):
        pick = next(c for c in q.choices if c.is_correct == (pos not in wrong))
        out.append({"question_id": q.id, "choice_id": pick.id})
    return out
