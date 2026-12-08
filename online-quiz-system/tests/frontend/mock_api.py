"""IN-MEMORY MOCK of the quiz REST API, used ONLY to exercise the frontend in a browser
when PostgreSQL/SQLAlchemy are unavailable. It is NOT the real backend.
It reuses the real grading/validation modules so request/response shapes match.

    python tests/frontend/mock_api.py   # serves ./frontend and /api on http://127.0.0.1:5055
"""
import itertools
import os
import sys
from datetime import datetime, timezone
from functools import wraps

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "backend"))
from flask import Flask, jsonify, request, session  # noqa: E402

from app.services.grading import SubmissionError, grade_submission  # noqa: E402
from app.services.validation import (ValidationError, validate_question, validate_quiz,  # noqa: E402
                                     validate_registration)

app = Flask(__name__, static_folder=os.path.join(ROOT, "frontend"), static_url_path="")
app.secret_key = "mock-only"
ids = {k: itertools.count(1) for k in ("user", "quiz", "question", "choice", "attempt")}
USERS, QUIZZES, ATTEMPTS = {}, {}, {}


def now():
    return datetime.now(timezone.utc).isoformat()


def add_user(name, email, pw, role):
    uid = next(ids["user"])
    USERS[uid] = {"id": uid, "username": name, "email": email, "password": pw, "role": role, "created_at": now()}


def add_quiz(title, desc, qs, active=True):
    qid = next(ids["quiz"])
    quiz = {"id": qid, "title": title, "description": desc, "is_active": active, "questions": [], "created_at": now(), "updated_at": now()}
    QUIZZES[qid] = quiz
    for i, (text, opts, right) in enumerate(qs, 1):
        add_question(quiz, {"question_text": text, "question_order": i,
                            "choices": [{"choice_text": o, "is_correct": j == right} for j, o in enumerate(opts)]})
    return quiz


def add_question(quiz, d):
    q = {"id": next(ids["question"]), "question_text": d["question_text"], "question_order": d["question_order"],
         "choices": [{"id": next(ids["choice"]), **c} for c in d["choices"]]}
    quiz["questions"].append(q)
    quiz["questions"].sort(key=lambda x: x["question_order"])
    return q


add_user("admin", "admin@example.com", "AdminPass123", "admin")
add_user("student1", "student1@example.com", "StudentPass123", "student")
add_quiz("Introduction to Networking", "Core networking concepts.", [
    ("What does IP stand for?", ["Internet Protocol", "Internal Process", "Interface Program", "Integrated Packet"], 0),
    ("Which protocol is connection-oriented?", ["UDP", "TCP", "ICMP", "ARP"], 1),
    ("Which device connects different networks?", ["Hub", "Switch", "Router", "Repeater"], 2)])
add_quiz("Hidden Draft", "Inactive quiz.", [("Q?", ["a", "b"], 0)], active=False)


def err(status, msg):
    return jsonify({"error": msg}), status


def me():
    return USERS.get(session.get("uid"))


def need(role=None):
    def deco(fn):
        @wraps(fn)
        def w(*a, **k):
            u = me()
            if not u:
                return err(401, "Authentication required.")
            if role and u["role"] != role:
                return err(403, "Administrator access required.")
            return fn(*a, **k)
        return w
    return deco


def pub(u):
    return {k: u[k] for k in ("id", "username", "email", "role", "created_at")}


def qsum(q, att=False):
    d = {"id": q["id"], "title": q["title"], "description": q["description"], "is_active": q["is_active"],
         "question_count": len(q["questions"]), "created_at": q["created_at"], "updated_at": q["updated_at"]}
    if att:
        d["attempt_count"] = sum(1 for a in ATTEMPTS.values() if a["quiz_id"] == q["id"])
    return d


def adict(a, user=False):
    d = {k: a[k] for k in ("id", "quiz_id", "score", "total_questions", "correct_answers", "started_at", "submitted_at")}
    d["quiz_title"] = QUIZZES[a["quiz_id"]]["title"] if a["quiz_id"] in QUIZZES else None
    d["incorrect_answers"] = a["total_questions"] - a["correct_answers"]
    if user:
        d["user_id"] = a["user_id"]
        d["username"] = USERS[a["user_id"]]["username"]
    return d


@app.post("/api/register")
def register():
    try:
        u, e, p = validate_registration(request.get_json(silent=True) or {})
    except ValidationError as x:
        return err(400, str(x))
    if any(x["username"] == u or x["email"] == e for x in USERS.values()):
        return err(409, "Username or email is already registered.")
    add_user(u, e, p, "student")
    session["uid"] = max(USERS)
    return jsonify({"user": pub(me())}), 201


@app.post("/api/login")
def login():
    d = request.get_json(silent=True) or {}
    for u in USERS.values():
        if d.get("username") in (u["username"], u["email"]) and d.get("password") == u["password"]:
            session["uid"] = u["id"]
            return jsonify({"user": pub(u)})
    return err(401, "Invalid username or password.")


@app.post("/api/logout")
def logout():
    session.clear()
    return jsonify({"message": "Logged out."})


@app.get("/api/me")
@need()
def get_me():
    return jsonify({"user": pub(me())})


@app.get("/api/quizzes")
@need()
def quizzes():
    return jsonify({"quizzes": [qsum(q) for q in QUIZZES.values() if q["is_active"]]})


@app.get("/api/quizzes/<int:qid>")
@need()
def quiz(qid):
    q = QUIZZES.get(qid)
    if not q or not q["is_active"]:
        return err(404, "Quiz not found.")
    d = qsum(q)
    d["questions"] = [{"id": x["id"], "question_text": x["question_text"], "question_order": x["question_order"],
                       "choices": [{"id": c["id"], "choice_text": c["choice_text"]} for c in x["choices"]]} for x in q["questions"]]
    return jsonify({"quiz": d})


def detail(a):
    q = QUIZZES[a["quiz_id"]]
    d = adict(a)
    d["review"] = [{"question_id": x["id"], "question_text": x["question_text"],
                    "selected_choice_id": a["selected"].get(x["id"]), "is_correct": a["correct"].get(x["id"], False),
                    "choices": x["choices"]} for x in q["questions"]]
    return d


@app.post("/api/quizzes/<int:qid>/submit")
@need()
def submit(qid):
    q = QUIZZES.get(qid)
    if not q or not q["is_active"]:
        return err(404, "Quiz not found.")
    if me()["role"] != "student":
        return err(403, "Only students can submit quiz attempts.")
    data = request.get_json(silent=True) or {}
    try:
        r = grade_submission({x["id"]: {c["id"]: c["is_correct"] for c in x["choices"]} for x in q["questions"]}, data.get("answers"))
    except SubmissionError as x:
        return err(400, str(x))
    aid = next(ids["attempt"])
    ATTEMPTS[aid] = {"id": aid, "user_id": me()["id"], "quiz_id": qid, "score": r.score, "total_questions": r.total_questions,
                     "correct_answers": r.correct_answers, "started_at": now(), "submitted_at": now(),
                     "selected": {a.question_id: a.selected_choice_id for a in r.answers},
                     "correct": {a.question_id: a.is_correct for a in r.answers}}
    return jsonify({"attempt": detail(ATTEMPTS[aid])}), 201


@app.get("/api/my-results")
@need()
def my_results():
    rows = [a for a in ATTEMPTS.values() if a["user_id"] == me()["id"]]
    return jsonify({"results": [adict(a) for a in sorted(rows, key=lambda a: -a["id"])]})


@app.get("/api/my-results/<int:aid>")
@need()
def my_result(aid):
    a = ATTEMPTS.get(aid)
    if not a or a["user_id"] != me()["id"]:
        return err(404, "Result not found.")
    return jsonify({"attempt": detail(a)})


@app.get("/api/admin/quizzes")
@need("admin")
def a_quizzes():
    return jsonify({"quizzes": [qsum(q, True) for q in QUIZZES.values()]})


@app.get("/api/admin/quizzes/<int:qid>")
@need("admin")
def a_quiz(qid):
    q = QUIZZES.get(qid)
    if not q:
        return err(404, "Quiz not found.")
    d = qsum(q)
    d["questions"] = q["questions"]
    return jsonify({"quiz": d})


@app.post("/api/admin/quizzes")
@need("admin")
def a_create():
    try:
        f = validate_quiz(request.get_json(silent=True) or {})
    except ValidationError as x:
        return err(400, str(x))
    return jsonify({"quiz": qsum(add_quiz(f["title"], f["description"], [], f.get("is_active", True)))}), 201


@app.put("/api/admin/quizzes/<int:qid>")
@need("admin")
def a_update(qid):
    q = QUIZZES.get(qid)
    if not q:
        return err(404, "Quiz not found.")
    try:
        q.update(validate_quiz(request.get_json(silent=True) or {}, partial=True))
    except ValidationError as x:
        return err(400, str(x))
    return jsonify({"quiz": qsum(q)})


@app.delete("/api/admin/quizzes/<int:qid>")
@need("admin")
def a_delete(qid):
    if QUIZZES.pop(qid, None) is None:
        return err(404, "Quiz not found.")
    for k in [k for k, a in ATTEMPTS.items() if a["quiz_id"] == qid]:
        del ATTEMPTS[k]
    return jsonify({"message": "Quiz deleted."})


@app.post("/api/admin/quizzes/<int:qid>/questions")
@need("admin")
def a_addq(qid):
    q = QUIZZES.get(qid)
    if not q:
        return err(404, "Quiz not found.")
    try:
        f = validate_question(request.get_json(silent=True) or {})
    except ValidationError as x:
        return err(400, str(x))
    f.setdefault("question_order", max([x["question_order"] for x in q["questions"]] or [0]) + 1)
    return jsonify({"question": add_question(q, f)}), 201


def find_q(qid):
    for quiz_ in QUIZZES.values():
        for x in quiz_["questions"]:
            if x["id"] == qid:
                return quiz_, x
    return None, None


@app.put("/api/admin/questions/<int:qid>")
@need("admin")
def a_putq(qid):
    quiz_, x = find_q(qid)
    if not x:
        return err(404, "Question not found.")
    try:
        f = validate_question(request.get_json(silent=True) or {}, partial=True)
    except ValidationError as e:
        return err(400, str(e))
    if "choices" in f:
        f["choices"] = [{"id": next(ids["choice"]), **c} for c in f["choices"]]
    x.update(f)
    quiz_["questions"].sort(key=lambda y: y["question_order"])
    return jsonify({"question": x})


@app.delete("/api/admin/questions/<int:qid>")
@need("admin")
def a_delq(qid):
    quiz_, x = find_q(qid)
    if not x:
        return err(404, "Question not found.")
    quiz_["questions"].remove(x)
    return jsonify({"message": "Question deleted."})


@app.get("/api/admin/results")
@need("admin")
def a_results():
    qid = request.args.get("quiz_id", type=int)
    rows = [a for a in ATTEMPTS.values() if qid is None or a["quiz_id"] == qid]
    return jsonify({"results": [adict(a, True) for a in sorted(rows, key=lambda a: -a["id"])]})


if __name__ == "__main__":
    app.run(port=int(os.environ.get("PORT", "5055")))
