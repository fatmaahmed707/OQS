from app.db import db
from app.models import User
from tests.conftest import login

NEW = {"username": "newuser", "email": "new@t.io", "password": "Passw0rd123"}


def test_register_success_creates_hashed_student(client):
    r = client.post("/api/register", json=NEW)
    assert r.status_code == 201 and r.get_json()["user"]["role"] == "student"
    user = db.session.query(User).filter_by(username="newuser").one()
    assert user.password_hash != NEW["password"] and NEW["password"] not in user.password_hash
    assert client.get("/api/me").status_code == 200  # registration logs in


def test_register_cannot_choose_role(client):
    r = client.post("/api/register", json={**NEW, "role": "admin"})
    assert r.status_code == 201 and r.get_json()["user"]["role"] == "student"


def test_register_invalid_and_missing_fields(client):
    for bad in ({}, {**NEW, "username": ""}, {**NEW, "email": "bad"}, {**NEW, "password": "short"}, {"username": "x"}):
        assert client.post("/api/register", json=bad).status_code == 400


def test_register_duplicate_username_and_email(client):
    assert client.post("/api/register", json={**NEW, "username": "stu"}).status_code == 409
    assert client.post("/api/register", json={**NEW, "email": "STU@t.io"}).status_code == 409


def test_register_non_json_body(client):
    assert client.post("/api/register", data="x", content_type="text/plain").status_code == 400


def test_login_by_username_and_email(client):
    assert client.post("/api/login", json={"username": "stu", "password": "StudentPass1"}).status_code == 200
    assert client.post("/api/login", json={"username": "stu@t.io", "password": "StudentPass1"}).status_code == 200


def test_login_failures(client):
    assert client.post("/api/login", json={"username": "stu", "password": "wrong"}).status_code == 401
    assert client.post("/api/login", json={"username": "ghost", "password": "x"}).status_code == 401
    assert client.post("/api/login", json={"username": "stu"}).status_code == 400
    assert client.post("/api/login", json={}).status_code == 400


def test_me_requires_login_and_logout_clears_session(client):
    assert client.get("/api/me").status_code == 401
    login(client, "stu", "StudentPass1")
    assert client.get("/api/me").get_json()["user"]["username"] == "stu"
    assert client.post("/api/logout").status_code == 200
    assert client.get("/api/me").status_code == 401


def test_deleted_user_session_is_rejected(student):
    db.session.query(User).filter_by(username="stu").delete()
    db.session.commit()
    assert student.get("/api/me").status_code == 401


def test_health_and_ready(client):
    assert client.get("/api/health").status_code == 200
    r = client.get("/api/ready")
    assert r.status_code == 200 and r.get_json()["database"] == "up"


def test_unknown_api_route_returns_json_404(client):
    r = client.get("/api/nope")
    assert r.status_code == 404 and "error" in r.get_json()
