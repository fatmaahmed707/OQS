import pytest

from app.db import db
from app.models import Choice, Question, Quiz, QuizAttempt
from tests.conftest import correct_answers, quiz_id

CHOICES = [{"choice_text": "a", "is_correct": False}, {"choice_text": "b", "is_correct": True},
           {"choice_text": "c", "is_correct": False}, {"choice_text": "d", "is_correct": False}]

ADMIN_ROUTES = [("post", "/api/admin/quizzes", {"title": "x"}), ("put", "/api/admin/quizzes/1", {"title": "x"}),
                ("delete", "/api/admin/quizzes/1", None), ("post", "/api/admin/quizzes/1/questions", {}),
                ("put", "/api/admin/questions/1", {"question_text": "x"}), ("delete", "/api/admin/questions/1", None),
                ("get", "/api/admin/results", None), ("get", "/api/admin/quizzes/1/results", None),
                ("get", "/api/admin/quizzes", None), ("get", "/api/admin/quizzes/1", None)]


@pytest.mark.parametrize("method,url,body", ADMIN_ROUTES)
def test_admin_endpoints_reject_anonymous_and_students(client, student, method, url, body):
    kw = {"json": body} if body is not None else {}
    assert getattr(client, method)(url, **kw).status_code == 401
    assert getattr(student, method)(url, **kw).status_code == 403


def test_student_cannot_change_data(student):
    before = db.session.query(Quiz).count()
    student.delete(f"/api/admin/quizzes/{quiz_id()}")
    student.post("/api/admin/quizzes", json={"title": "evil"})
    assert db.session.query(Quiz).count() == before


def test_create_quiz_success_and_validation(admin):
    r = admin.post("/api/admin/quizzes", json={"title": "New", "description": "d"})
    assert r.status_code == 201 and r.get_json()["quiz"]["title"] == "New"
    assert db.session.query(Quiz).filter_by(title="New").one().created_by is not None
    for bad in ({}, {"title": ""}, {"title": "t", "is_active": "yes"}):
        assert admin.post("/api/admin/quizzes", json=bad).status_code == 400


def test_update_quiz(admin):
    qid = quiz_id()
    r = admin.put(f"/api/admin/quizzes/{qid}", json={"title": "Renamed", "is_active": False})
    assert r.status_code == 200 and r.get_json()["quiz"]["is_active"] is False
    assert admin.put(f"/api/admin/quizzes/{qid}", json={}).status_code == 400
    assert admin.put("/api/admin/quizzes/99999", json={"title": "x"}).status_code == 404


def test_deactivated_quiz_disappears_for_students(admin, student):
    admin.put(f"/api/admin/quizzes/{quiz_id()}", json={"is_active": False})
    assert "Networking" not in {q["title"] for q in student.get("/api/quizzes").get_json()["quizzes"]}


def test_delete_quiz_cascades(admin, student):
    qid = quiz_id()
    student.post(f"/api/quizzes/{qid}/submit", json={"answers": correct_answers(qid)})
    assert admin.delete(f"/api/admin/quizzes/{qid}").status_code == 200
    assert db.session.query(Question).filter_by(quiz_id=qid).count() == 0
    assert db.session.query(QuizAttempt).filter_by(quiz_id=qid).count() == 0
    assert admin.delete(f"/api/admin/quizzes/{qid}").status_code == 404


def test_add_question_stores_choices_and_appends_order(admin):
    qid = quiz_id()
    r = admin.post(f"/api/admin/quizzes/{qid}/questions", json={"question_text": "New?", "choices": CHOICES})
    q = r.get_json()["question"]
    assert r.status_code == 201 and q["question_order"] == 4 and sum(c["is_correct"] for c in q["choices"]) == 1
    assert db.session.query(Choice).filter_by(question_id=q["id"]).count() == 4


@pytest.mark.parametrize("payload", [{}, {"question_text": "Q"}, {"question_text": "Q", "choices": CHOICES[:1]},
                                     {"question_text": "Q", "choices": [{**c, "is_correct": False} for c in CHOICES]},
                                     {"question_text": "Q", "choices": [{**c, "is_correct": True} for c in CHOICES]}])
def test_add_question_validation(admin, payload):
    assert admin.post(f"/api/admin/quizzes/{quiz_id()}/questions", json=payload).status_code == 400


def test_add_question_unknown_quiz(admin):
    assert admin.post("/api/admin/quizzes/99999/questions", json={"question_text": "Q", "choices": CHOICES}).status_code == 404


def test_edit_question_text_and_choices(admin):
    qid = quiz_id()
    q = db.session.query(Question).filter_by(quiz_id=qid).first()
    assert admin.put(f"/api/admin/questions/{q.id}", json={"question_text": "Edited"}).status_code == 200
    r = admin.put(f"/api/admin/questions/{q.id}", json={"choices": CHOICES})
    assert [c["choice_text"] for c in r.get_json()["question"]["choices"]] == ["a", "b", "c", "d"]
    assert admin.put(f"/api/admin/questions/{q.id}", json={}).status_code == 400
    assert admin.put("/api/admin/questions/99999", json={"question_text": "x"}).status_code == 404


def test_delete_question(admin):
    q = db.session.query(Question).first()
    assert admin.delete(f"/api/admin/questions/{q.id}").status_code == 200
    assert db.session.query(Choice).filter_by(question_id=q.id).count() == 0
    assert admin.delete(f"/api/admin/questions/{q.id}").status_code == 404


def test_admin_quiz_detail_exposes_correct_flags(admin):
    qz = admin.get(f"/api/admin/quizzes/{quiz_id('Hidden')}").get_json()["quiz"]
    assert all("is_correct" in c for q in qz["questions"] for c in q["choices"])


def test_admin_sees_student_results_and_summary(admin, student, student2):
    qid = quiz_id()
    student.post(f"/api/quizzes/{qid}/submit", json={"answers": correct_answers(qid)})
    student2.post(f"/api/quizzes/{qid}/submit", json={"answers": correct_answers(qid, wrong=(0, 1, 2))})
    allr = admin.get("/api/admin/results").get_json()["results"]
    assert {(r["username"], r["score"]) for r in allr} == {("stu", 100.0), ("stu2", 0.0)}
    per = admin.get(f"/api/admin/quizzes/{qid}/results").get_json()
    assert per["summary"] == {"attempts": 2, "average_score": 50.0, "highest_score": 100.0, "lowest_score": 0.0}
    assert admin.get(f"/api/admin/results?quiz_id={quiz_id('Other')}").get_json()["results"] == []
    assert admin.get("/api/admin/quizzes/99999/results").status_code == 404
