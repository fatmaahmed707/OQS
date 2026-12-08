"""Turn ORM objects into JSON-safe dicts. Correct answers are only exposed by
admin_question() and by the post-submission review."""


def iso(dt):
    return dt.isoformat() if dt else None


def user_dict(u):
    return {"id": u.id, "username": u.username, "email": u.email, "role": u.role, "created_at": iso(u.created_at)}


def quiz_summary(q, question_count, attempt_count=None):
    data = {"id": q.id, "title": q.title, "description": q.description, "is_active": q.is_active,
            "question_count": question_count, "created_at": iso(q.created_at), "updated_at": iso(q.updated_at)}
    if attempt_count is not None:
        data["attempt_count"] = attempt_count
    return data


def student_question(question):
    return {"id": question.id, "question_text": question.question_text, "question_order": question.question_order,
            "choices": [{"id": c.id, "choice_text": c.choice_text} for c in question.choices]}


def admin_question(question):
    return {"id": question.id, "question_text": question.question_text, "question_order": question.question_order,
            "choices": [{"id": c.id, "choice_text": c.choice_text, "is_correct": c.is_correct} for c in question.choices]}


def attempt_dict(a, quiz_title=None, username=None):
    data = {"id": a.id, "quiz_id": a.quiz_id, "quiz_title": quiz_title, "score": float(a.score),
            "total_questions": a.total_questions, "correct_answers": a.correct_answers,
            "incorrect_answers": a.total_questions - a.correct_answers,
            "started_at": iso(a.started_at), "submitted_at": iso(a.submitted_at)}
    if username is not None:
        data["user_id"] = a.user_id
        data["username"] = username
    return data
