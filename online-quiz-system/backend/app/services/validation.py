"""Pure input validation helpers (no Flask / database imports)."""
import re

USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]{3,50}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class ValidationError(ValueError):
    pass


def _text(data, key, max_len, required=True):
    value = data.get(key)
    if value is None:
        if required:
            raise ValidationError(f"'{key}' is required.")
        return None
    if not isinstance(value, str):
        raise ValidationError(f"'{key}' must be a string.")
    value = value.strip()
    if required and not value:
        raise ValidationError(f"'{key}' must not be empty.")
    if len(value) > max_len:
        raise ValidationError(f"'{key}' must be at most {max_len} characters.")
    return value


def validate_registration(data):
    username = _text(data, "username", 50)
    email = _text(data, "email", 120).lower()
    password = data.get("password")
    if not USERNAME_RE.match(username):
        raise ValidationError("Username must be 3-50 characters: letters, digits, '.', '_' or '-'.")
    if not EMAIL_RE.match(email):
        raise ValidationError("Email address is not valid.")
    if not isinstance(password, str) or len(password) < 8 or len(password) > 128:
        raise ValidationError("Password must be 8-128 characters.")
    if not (re.search(r"[A-Za-z]", password) and re.search(r"\d", password)):
        raise ValidationError("Password must contain at least one letter and one digit.")
    return username, email, password


def validate_quiz(data, partial=False):
    out = {}
    title = _text(data, "title", 200, required=not partial)
    if title is not None:
        out["title"] = title
    if "description" in data or not partial:
        desc = _text(data, "description", 2000, required=False)
        out["description"] = desc or ""
    if "is_active" in data:
        if not isinstance(data["is_active"], bool):
            raise ValidationError("'is_active' must be true or false.")
        out["is_active"] = data["is_active"]
    if partial and not out:
        raise ValidationError("No updatable fields supplied.")
    return out


def validate_question(data, partial=False):
    out = {}
    text = _text(data, "question_text", 1000, required=not partial)
    if text is not None:
        out["question_text"] = text
    if "question_order" in data and data["question_order"] is not None:
        order = data["question_order"]
        if not isinstance(order, int) or isinstance(order, bool) or order < 1:
            raise ValidationError("'question_order' must be a positive integer.")
        out["question_order"] = order
    if "choices" in data or not partial:
        choices = data.get("choices")
        if not isinstance(choices, list) or not 2 <= len(choices) <= 6:
            raise ValidationError("'choices' must be a list of 2 to 6 items.")
        clean, correct = [], 0
        for item in choices:
            if not isinstance(item, dict):
                raise ValidationError("Each choice must be an object.")
            ctext = _text(item, "choice_text", 500)
            flag = item.get("is_correct", False)
            if not isinstance(flag, bool):
                raise ValidationError("'is_correct' must be true or false.")
            correct += 1 if flag else 0
            clean.append({"choice_text": ctext, "is_correct": flag})
        if correct != 1:
            raise ValidationError("Exactly one choice must be marked correct.")
        out["choices"] = clean
    if partial and not out:
        raise ValidationError("No updatable fields supplied.")
    return out
