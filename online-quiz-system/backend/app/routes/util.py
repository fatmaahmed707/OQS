from flask import request

from ..errors import ApiError


def json_body():
    """Return the JSON object in the request body or raise 400."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ApiError(400, "Request body must be a JSON object.")
    return data


def get_or_404(session, model, object_id, label):
    obj = session.get(model, object_id)
    if obj is None:
        raise ApiError(404, f"{label} not found.")
    return obj
