import logging

from flask import Blueprint, jsonify
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from ..auth import current_user, login_required
from ..db import db
from ..errors import ApiError
from ..models import Question, Quiz, QuizAttempt, SubmittedAnswer
from ..serializers import attempt_dict, quiz_summary, student_question
from ..services.grading import SubmissionError, grade_submission
from .util import json_body

bp = Blueprint("student", __name__, url_prefix="/api")
log = logging.getLogger("quiz.student")


def _active_quiz_or_404(quiz_id, with_questions=False):
    opts = [selectinload(Quiz.questions).selectinload(Question.choices)] if with_questions else []
    quiz = db.session.get(Quiz, quiz_id, options=opts)
    # Inactive quizzes look like missing ones to everybody on the student API.
    if quiz is None or not quiz.is_active:
        raise ApiError(404, "Quiz not found.")
    return quiz


@bp.get("/quizzes")
@login_required
def list_quizzes():
    s = db.session
    counts = dict(s.execute(select(Question.quiz_id, func.count(Question.id)).group_by(Question.quiz_id)).all())
    quizzes = s.scalars(select(Quiz).where(Quiz.is_active.is_(True)).order_by(Quiz.title)).all()
    return jsonify({"quizzes": [quiz_summary(q, counts.get(q.id, 0)) for q in quizzes]})


@bp.get("/quizzes/<int:quiz_id>")
@login_required
def get_quiz(quiz_id):
    quiz = _active_quiz_or_404(quiz_id, with_questions=True)
    data = quiz_summary(quiz, len(quiz.questions))
    data["questions"] = [student_question(q) for q in quiz.questions]  # no is_correct here
    return jsonify({"quiz": data})


@bp.post("/quizzes/<int:quiz_id>/submit")
@login_required
def submit_quiz(quiz_id):
    user = current_user()
    if user.role != "student":
        raise ApiError(403, "Only students can submit quiz attempts.")
    quiz = _active_quiz_or_404(quiz_id, with_questions=True)
    data = json_body()
    quiz_choices = {q.id: {c.id: c.is_correct for c in q.choices} for q in quiz.questions}
    try:
        result = grade_submission(quiz_choices, data.get("answers"))
    except SubmissionError as exc:
        raise ApiError(400, str(exc))

    s = db.session
    try:
        # One transaction: either the attempt and all answers are stored, or nothing is.
        attempt = QuizAttempt(user_id=user.id, quiz_id=quiz.id, score=result.score,
                              total_questions=result.total_questions, correct_answers=result.correct_answers)
        s.add(attempt)
        s.flush()
        s.add_all(SubmittedAnswer(attempt_id=attempt.id, question_id=a.question_id,
                                  selected_choice_id=a.selected_choice_id, is_correct=a.is_correct)
                  for a in result.answers)
        s.commit()
    except Exception:
        s.rollback()
        log.exception("Failed to store attempt")
        raise
    log.info("User %s submitted quiz %s: %s/%s", user.username, quiz.id, result.correct_answers, result.total_questions)
    return jsonify({"attempt": _attempt_detail(attempt, quiz)}), 201


def _attempt_detail(attempt, quiz):
    """Attempt summary plus a per-question review (safe: the attempt is already submitted)."""
    answers = {a.question_id: a for a in db.session.scalars(
        select(SubmittedAnswer).where(SubmittedAnswer.attempt_id == attempt.id))}
    questions = db.session.scalars(select(Question).where(Question.quiz_id == quiz.id)
                                   .options(selectinload(Question.choices)).order_by(Question.question_order, Question.id)).all()
    review = []
    for q in questions:
        a = answers.get(q.id)
        review.append({
            "question_id": q.id, "question_text": q.question_text,
            "selected_choice_id": a.selected_choice_id if a else None,
            "is_correct": bool(a and a.is_correct),
            "choices": [{"id": c.id, "choice_text": c.choice_text, "is_correct": c.is_correct} for c in q.choices]})
    data = attempt_dict(attempt, quiz.title)
    data["review"] = review
    return data


@bp.get("/my-results")
@login_required
def my_results():
    rows = db.session.execute(
        select(QuizAttempt, Quiz.title).join(Quiz, Quiz.id == QuizAttempt.quiz_id)
        .where(QuizAttempt.user_id == current_user().id)
        .order_by(QuizAttempt.submitted_at.desc(), QuizAttempt.id.desc())).all()
    return jsonify({"results": [attempt_dict(a, title) for a, title in rows]})


@bp.get("/my-results/<int:attempt_id>")
@login_required
def my_result_detail(attempt_id):
    attempt = db.session.get(QuizAttempt, attempt_id)
    # Someone else's attempt is reported as 404 so ids cannot be probed.
    if attempt is None or attempt.user_id != current_user().id:
        raise ApiError(404, "Result not found.")
    return jsonify({"attempt": _attempt_detail(attempt, attempt.quiz)})
