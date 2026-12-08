"""Database-level checks: schema, constraints, relationships, hashing."""
import pytest
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError

from app.db import db
from app.models import Choice, Question, Quiz, User


def test_all_six_tables_exist(app):
    assert {"users", "quizzes", "questions", "choices", "quiz_attempts", "submitted_answers"} <= set(inspect(db.engine).get_table_names())


def test_seeded_passwords_are_hashed(app):
    for u in db.session.query(User):
        assert u.password_hash and "Pass" not in u.password_hash


def test_unique_username_and_email(app):
    db.session.add(User(username="stu", email="other@t.io", password_hash="x", role="student"))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()
    db.session.add(User(username="other", email="stu@t.io", password_hash="x", role="student"))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_role_constraint(app):
    db.session.add(User(username="r", email="r@t.io", password_hash="x", role="superuser"))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_relationships_quiz_question_choice(app):
    quiz = db.session.query(Quiz).filter_by(title="Networking").one()
    assert [q.question_order for q in quiz.questions] == [1, 2, 3]
    assert all(len(q.choices) == 4 and sum(c.is_correct for c in q.choices) == 1 for q in quiz.questions)
    assert quiz.questions[0].quiz is quiz


def test_choice_requires_existing_question(app):
    db.session.add(Choice(question_id=424242, choice_text="x", is_correct=False))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_timestamps_populated(app):
    quiz = db.session.query(Quiz).first()
    assert quiz.created_at and quiz.updated_at
    assert db.session.query(Question).first().created_at
