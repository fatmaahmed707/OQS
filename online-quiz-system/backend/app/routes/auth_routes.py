import logging

from flask import Blueprint, jsonify
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from ..auth import current_user, login_required, login_user, logout_user
from ..db import db
from ..errors import ApiError
from ..models import User
from ..serializers import user_dict
from ..services.validation import ValidationError, validate_registration
from .util import json_body

bp = Blueprint("auth", __name__, url_prefix="/api")
log = logging.getLogger("quiz.auth")

# Used to keep login timing similar whether or not the account exists.
_DUMMY_HASH = generate_password_hash("not-a-real-password")


@bp.post("/register")
def register():
    data = json_body()
    try:
        username, email, password = validate_registration(data)
    except ValidationError as exc:
        raise ApiError(400, str(exc))
    s = db.session
    clash = s.scalar(select(User).where(or_(User.username == username, User.email == email)))
    if clash:
        raise ApiError(409, "Username or email is already registered.")
    # Role is always 'student': it is never taken from the request.
    user = User(username=username, email=email, password_hash=generate_password_hash(password), role="student")
    s.add(user)
    try:
        s.commit()
    except IntegrityError:
        s.rollback()
        raise ApiError(409, "Username or email is already registered.")
    log.info("Registered student %s", username)
    login_user(user)
    return jsonify({"user": user_dict(user)}), 201


@bp.post("/login")
def login():
    data = json_body()
    ident, password = data.get("username"), data.get("password")
    if not isinstance(ident, str) or not isinstance(password, str) or not ident.strip() or not password:
        raise ApiError(400, "Username and password are required.")
    ident = ident.strip()
    user = db.session.scalar(select(User).where(or_(User.username == ident, User.email == ident.lower())))
    ok = check_password_hash(user.password_hash if user else _DUMMY_HASH, password)
    if not user or not ok:
        log.info("Failed login for %r", ident[:50])
        raise ApiError(401, "Invalid username or password.")
    login_user(user)
    return jsonify({"user": user_dict(user)})


@bp.post("/logout")
def logout():
    logout_user()
    return jsonify({"message": "Logged out."})


@bp.get("/me")
@login_required
def me():
    return jsonify({"user": user_dict(current_user())})
