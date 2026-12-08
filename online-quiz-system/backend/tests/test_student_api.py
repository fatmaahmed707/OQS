import pytest

from app.db import db
from app.models import QuizAttempt, SubmittedAnswer
from tests.conftest import correct_answers, quiz_id


def test_endpoints_require_login(client):
    qid = quiz_id()
    for method, url in (("get", "/api/quizzes"), ("get", f"/api/quizzes/{qid}"), ("post", f"/api/quizzes/{qid}/submit"),
                        ("get", "/api/my-results"), ("get", "/api/my-results/1")):
        assert getattr(client, method)(url).status_code == 401, url


def test_list_shows_only_active_quizzes(student):
    titles = {q["title"] for q in student.get("/api/quizzes").get_json()["quizzes"]}
    assert titles == {"Networking", "Other"}


def test_quiz_detail_never_leaks_correct_answers(student):
    r = student.get(f"/api/quizzes/{quiz_id()}")
    assert r.status_code == 200
    assert "is_correct" not in r.get_data(as_text=True)
    assert len(r.get_json()["quiz"]["questions"]) == 3


def test_inactive_and_missing_quiz_are_404(student):
    assert student.get(f"/api/quizzes/{quiz_id('Hidden')}").status_code == 404
    assert student.get("/api/quizzes/99999").status_code == 404
    assert student.post(f"/api/quizzes/{quiz_id('Hidden')}/submit", json={"answers": []}).status_code == 404


def submit(client, qid, answers):
    return client.post(f"/api/quizzes/{qid}/submit", json={"answers": answers})


def test_all_correct(student):
    qid = quiz_id()
    r = submit(student, qid, correct_answers(qid))
    a = r.get_json()["attempt"]
    assert r.status_code == 201 and (a["score"], a["correct_answers"], a["incorrect_answers"]) == (100.0, 3, 0)


def test_all_incorrect(student):
    qid = quiz_id()
    a = submit(student, qid, correct_answers(qid, wrong=(0, 1, 2))).get_json()["attempt"]
    assert (a["score"], a["correct_answers"]) == (0.0, 0)


def test_two_of_three_is_66_67_and_stored(student):
    qid = quiz_id()
    a = submit(student, qid, correct_answers(qid, wrong=(2,))).get_json()["attempt"]
    assert (a["total_questions"], a["correct_answers"], a["incorrect_answers"], a["score"]) == (3, 2, 1, 66.67)
    row = db.session.get(QuizAttempt, a["id"])
    assert float(row.score) == 66.67 and row.correct_answers == 2
    assert db.session.query(SubmittedAnswer).filter_by(attempt_id=a["id"]).count() == 3
    assert db.session.query(SubmittedAnswer).filter_by(attempt_id=a["id"], is_correct=True).count() == 2


def test_score_ignores_client_supplied_score(student):
    qid = quiz_id()
    r = student.post(f"/api/quizzes/{qid}/submit", json={"answers": correct_answers(qid, wrong=(0, 1, 2)), "score": 100})
    assert r.get_json()["attempt"]["score"] == 0.0


@pytest.mark.parametrize("body", [{}, {"answers": []}, {"answers": "x"}, {"answers": [{"question_id": 1}]},
                                  {"answers": [{"question_id": "a", "choice_id": 1}]}])
def test_malformed_submissions_rejected_and_nothing_stored(student, body):
    r = student.post(f"/api/quizzes/{quiz_id()}/submit", json=body)
    assert r.status_code == 400
    assert db.session.query(QuizAttempt).count() == 0


def test_invalid_choice_choice_of_other_question_and_other_quiz(student):
    qid, other = quiz_id(), quiz_id("Other")
    good = correct_answers(qid)
    bad_choice = [{**good[0], "choice_id": 987654}] + good[1:]
    swapped = [{"question_id": good[0]["question_id"], "choice_id": good[1]["choice_id"]}] + good[1:]
    foreign_q = [{"question_id": correct_answers(other)[0]["question_id"], "choice_id": correct_answers(other)[0]["choice_id"]}]
    for body in (bad_choice, swapped, foreign_q):
        assert submit(student, qid, body).status_code == 400
    assert db.session.query(QuizAttempt).count() == 0


def test_duplicate_question_in_payload_rejected(student):
    qid = quiz_id()
    good = correct_answers(qid)
    assert submit(student, qid, good + [good[0]]).status_code == 400


def test_partial_submission_counts_missing_as_incorrect(student):
    qid = quiz_id()
    a = submit(student, qid, correct_answers(qid)[:1]).get_json()["attempt"]
    assert a["correct_answers"] == 1 and a["score"] == 33.33
    assert db.session.query(SubmittedAnswer).filter_by(attempt_id=a["id"], selected_choice_id=None).count() == 2


def test_retaking_creates_separate_attempts(student):
    qid = quiz_id()
    submit(student, qid, correct_answers(qid))
    submit(student, qid, correct_answers(qid, wrong=(0,)))
    results = student.get("/api/my-results").get_json()["results"]
    assert len(results) == 2 and {r["score"] for r in results} == {100.0, 66.67}
    assert results[0]["submitted_at"] >= results[1]["submitted_at"]


def test_history_is_private_per_student(student, student2):
    qid = quiz_id()
    aid = submit(student, qid, correct_answers(qid)).get_json()["attempt"]["id"]
    assert student2.get("/api/my-results").get_json()["results"] == []
    assert student2.get(f"/api/my-results/{aid}").status_code == 404
    detail = student.get(f"/api/my-results/{aid}").get_json()["attempt"]
    assert len(detail["review"]) == 3 and "quiz_title" in detail


def test_quiz_without_questions_cannot_be_submitted(student, admin):
    qid = admin.post("/api/admin/quizzes", json={"title": "Empty"}).get_json()["quiz"]["id"]
    assert submit(student, qid, [{"question_id": 1, "choice_id": 1}]).status_code == 400


def test_admin_cannot_submit_attempts(admin):
    qid = quiz_id()
    assert submit(admin, qid, correct_answers(qid)).status_code == 403


def test_atomicity_failure_leaves_no_partial_records(student, monkeypatch):
    """If storing answers fails midway, the attempt row must be rolled back too."""
    qid = quiz_id()
    from app.routes import student as mod

    def boom(*a, **k):
        raise RuntimeError("simulated failure")
    monkeypatch.setattr(mod, "SubmittedAnswer", boom)
    student.application.config["PROPAGATE_EXCEPTIONS"] = False
    assert submit(student, qid, correct_answers(qid)).status_code == 500
    assert db.session.query(QuizAttempt).count() == 0
