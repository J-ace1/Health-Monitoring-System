"""Shared helpers: consistent JSON responses, time handling and request parsing."""
from datetime import datetime, timedelta, timezone

from flask import jsonify
from flask_jwt_extended import get_jwt_identity
from werkzeug.exceptions import Unauthorized


def utcnow():
    """Naive UTC datetime (all timestamps are stored in UTC)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def iso(dt):
    return dt.isoformat() + "Z" if dt else None


def ok(data=None, message="OK", status=200):
    return jsonify({"success": True, "message": message, "data": data if data is not None else {}}), status


def fail(message, status=400, errors=None):
    return jsonify({"success": False, "message": message, "errors": errors or {}}), status


def current_user():
    """Load the authenticated user; raises 401 if the account no longer exists."""
    from extensions import db
    from models import User

    user = db.session.get(User, int(get_jwt_identity()))
    if user is None:
        raise Unauthorized("Account no longer exists.")
    return user


def parse_date_range(args):
    """Read ?date=, ?date_from=, ?date_to= (YYYY-MM-DD). Returns (start, end_exclusive)."""
    def read(name):
        raw = args.get(name)
        if not raw:
            return None
        try:
            return datetime.strptime(raw, "%Y-%m-%d")
        except ValueError:
            raise ValueError(f"{name} must be in YYYY-MM-DD format.")

    exact = read("date")
    start, end = (exact, exact) if exact else (read("date_from"), read("date_to"))
    if start and end and start > end:
        raise ValueError("date_from must not be after date_to.")
    return start, (end + timedelta(days=1) if end else None)


def page_args(args, max_per_page=100):
    try:
        page = max(int(args.get("page", 1)), 1)
        per_page = min(max(int(args.get("per_page", 20)), 1), max_per_page)
    except ValueError:
        raise ValueError("page and per_page must be integers.")
    return page, per_page