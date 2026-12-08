import logging

from flask import Blueprint, jsonify, request
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from ..auth import admin_required, current_user
from ..db import db
from ..errors import ApiError
from ..models import Choice, Question, Quiz, QuizAttempt, User
from ..serializers import admin_question, attempt_dict, quiz_summary
from ..services.validation import ValidationError, validate_question, validate_quiz
from .util import get_or_404, json_body

bp = Blueprint("admin", __name__, url_prefix="/api/admin")
log = logging.getLogger("quiz.admin")


def _validated(func_, data, **kw):
    try:
        return func_(data, **kw)
    except ValidationError as exc:
        raise ApiError(400, str(exc))


# ---- quizzes ---------------------------------------------------------------
@bp.get("/quizzes")
@admin_required
def list_quizzes():
    s = db.session
    qcounts = dict(s.execute(select(Question.quiz_id, func.count(Question.id)).group_by(Question.quiz_id)).all())
    acounts = dict(s.execute(select(QuizAttempt.quiz_id, func.count(QuizAttempt.id)).group_by(QuizAttempt.quiz_id)).all())
    quizzes = s.scalars(select(Quiz).order_by(Quiz.id)).all()
    return jsonify({"quizzes": [quiz_summary(q, qcounts.get(q.id, 0), acounts.get(q.id, 0)) for q in quizzes]})


@bp.get("/quizzes/<int:quiz_id>")
@admin_required
def get_quiz(quiz_id):
    quiz = db.session.get(Quiz, quiz_id, options=[selectinload(Quiz.questions).selectinload(Question.choices)])
    if quiz is None:
        raise ApiError(404, "Quiz not found.")
    data = quiz_summary(quiz, len(quiz.questions))
    data["questions"] = [admin_question(q) for q in quiz.questions]
    return jsonify({"quiz": data})


@bp.post("/quizzes")
@admin_required
def create_quiz():
    fields = _validated(validate_quiz, json_body())
    quiz = Quiz(created_by=current_user().id, **fields)
    db.session.add(quiz)
    db.session.commit()
    log.info("Admin %s created quiz %s", current_user().username, quiz.id)
    return jsonify({"quiz": quiz_summary(quiz, 0)}), 201


@bp.put("/quizzes/<int:quiz_id>")
@admin_required
def update_quiz(quiz_id):
    quiz = get_or_404(db.session, Quiz, quiz_id, "Quiz")
    fields = _validated(validate_quiz, json_body(), partial=True)
    for key, value in fields.items():
        setattr(quiz, key, value)
    db.session.commit()
    count = db.session.scalar(select(func.count(Question.id)).where(Question.quiz_id == quiz.id))
    return jsonify({"quiz": quiz_summary(quiz, count)})


@bp.delete("/quizzes/<int:quiz_id>")
@admin_required
def delete_quiz(quiz_id):
    quiz = get_or_404(db.session, Quiz, quiz_id, "Quiz")
    db.session.delete(quiz)  # questions, choices, attempts and answers go with it (FK cascade)
    db.session.commit()
    log.info("Admin %s deleted quiz %s", current_user().username, quiz_id)
    return jsonify({"message": "Quiz deleted."})


# ---- questions -------------------------------------------------------------
@bp.post("/quizzes/<int:quiz_id>/questions")
@admin_required
def add_question(quiz_id):
    s = db.session
    quiz = get_or_404(s, Quiz, quiz_id, "Quiz")
    fields = _validated(validate_question, json_body())
    if "question_order" not in fields:
        top = s.scalar(select(func.max(Question.question_order)).where(Question.quiz_id == quiz.id))
        fields["question_order"] = (top or 0) + 1
    choices = fields.pop("choices")
    question = Question(quiz_id=quiz.id, **fields)
    question.choices = [Choice(**c) for c in choices]
    s.add(question)
    s.commit()
    return jsonify({"question": admin_question(question)}), 201


@bp.put("/questions/<int:question_id>")
@admin_required
def update_question(question_id):
    s = db.session
    question = get_or_404(s, Question, question_id, "Question")
    fields = _validated(validate_question, json_body(), partial=True)
    choices = fields.pop("choices", None)
    for key, value in fields.items():
        setattr(question, key, value)
    if choices is not None:
        # Replacing choices detaches old submitted answers (selected_choice_id -> NULL), history is kept.
        question.choices.clear()
        s.flush()
        question.choices = [Choice(**c) for c in choices]
    s.commit()
    return jsonify({"question": admin_question(question)})


@bp.delete("/questions/<int:question_id>")
@admin_required
def delete_question(question_id):
    question = get_or_404(db.session, Question, question_id, "Question")
    db.session.delete(question)
    db.session.commit()
    return jsonify({"message": "Question deleted."})


# ---- results ---------------------------------------------------------------
def _results_query(quiz_id=None):
    q = (select(QuizAttempt, Quiz.title, User.username)
         .join(Quiz, Quiz.id == QuizAttempt.quiz_id).join(User, User.id == QuizAttempt.user_id)
         .order_by(QuizAttempt.submitted_at.desc(), QuizAttempt.id.desc()))
    return q.where(QuizAttempt.quiz_id == quiz_id) if quiz_id is not None else q


@bp.get("/results")
@admin_required
def all_results():
    quiz_id = request.args.get("quiz_id", type=int)
    rows = db.session.execute(_results_query(quiz_id)).all()
    return jsonify({"results": [attempt_dict(a, title, uname) for a, title, uname in rows]})


@bp.get("/quizzes/<int:quiz_id>/results")
@admin_required
def quiz_results(quiz_id):
    quiz = get_or_404(db.session, Quiz, quiz_id, "Quiz")
    rows = db.session.execute(_results_query(quiz.id)).all()
    results = [attempt_dict(a, title, uname) for a, title, uname in rows]
    scores = [r["score"] for r in results]
    summary = {"attempts": len(scores), "average_score": round(sum(scores) / len(scores), 2) if scores else None,
               "highest_score": max(scores) if scores else None, "lowest_score": min(scores) if scores else None}
    return jsonify({"quiz": {"id": quiz.id, "title": quiz.title}, "summary": summary, "results": results})
