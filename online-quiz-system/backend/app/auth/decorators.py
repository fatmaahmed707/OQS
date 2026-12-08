"""Session-based authentication.

Flask's signed session cookie only stores the user id. Because it is signed with
SECRET_KEY, every replica (VM, Docker, Kubernetes) accepts it as long as they
share the same SECRET_KEY - no shared session store is needed.
"""
from functools import wraps

from flask import g, session

from ..db import db
from ..errors import ApiError
from ..models import User


def login_user(user):
    session.clear()
    session["user_id"] = user.id
    session.permanent = False


def logout_user():
    session.clear()


def current_user():
    if "current_user" in g:
        return g.current_user
    user = None
    uid = session.get("user_id")
    if uid is not None:
        user = db.session.get(User, uid)
        if user is None:  # account deleted -> drop stale cookie
            session.clear()
    g.current_user = user
    return user


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if current_user() is None:
            raise ApiError(401, "Authentication required.")
        return view(*args, **kwargs)
    return wrapper


def admin_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        user = current_user()
        if user is None:
            raise ApiError(401, "Authentication required.")
        if user.role != "admin":
            raise ApiError(403, "Administrator access required.")
        return view(*args, **kwargs)
    return wrapper
