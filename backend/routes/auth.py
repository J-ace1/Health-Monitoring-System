"""Registration, login, logout, profile and alert-threshold settings."""
import re
from datetime import datetime, timezone

from flask import Blueprint, request
from flask_jwt_extended import create_access_token, get_jwt, jwt_required
from sqlalchemy.exc import IntegrityError

from extensions import bcrypt, db
from models import TokenBlocklist, User
from services import alert_service
from utils import current_user, fail, ok, utcnow

bp = Blueprint("auth", __name__, url_prefix="/api/auth")

EMAIL_RX = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]{2,}$")
PHONE_RX = re.compile(r"^\+?[0-9][0-9 \-]{5,17}[0-9]$")
GENDERS = ("male", "female", "other", "prefer_not_to_say")


def _validate_registration(d):
    errors = {}
    name = str(d.get("full_name") or "").strip()
    if not 2 <= len(name) <= 100:
        errors["full_name"] = "Full name must be 2-100 characters."
    email = str(d.get("email") or "").strip().lower()
    if not EMAIL_RX.match(email) or len(email) > 255:
        errors["email"] = "Enter a valid email address."
    phone = str(d.get("phone") or "").strip()
    if not PHONE_RX.match(phone):
        errors["phone"] = "Enter a valid phone number, e.g. +254712345678."
    gender = d.get("gender") or None
    if gender is not None and gender not in GENDERS:
        errors["gender"] = f"gender must be one of: {', '.join(GENDERS)} (or omitted)."
    dob = None
    try:
        dob = datetime.strptime(str(d.get("date_of_birth") or ""), "%Y-%m-%d").date()
        today = utcnow().date()
        if dob >= today or dob.year < today.year - 120:
            errors["date_of_birth"] = "Enter a valid date of birth."
    except ValueError:
        errors["date_of_birth"] = "date_of_birth must be in YYYY-MM-DD format."
    password = d.get("password")
    if (not isinstance(password, str) or not 8 <= len(password) <= 64
            or not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password)):
        errors["password"] = "Password must be 8-64 characters and include a letter and a number."
    elif d.get("confirm_password") != password:
        errors["confirm_password"] = "Passwords do not match."
    clean = {"full_name": name, "email": email, "phone": phone, "gender": gender,
             "date_of_birth": dob, "password": password}
    return errors, clean


@bp.post("/register")
def register():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return fail("Request body must be a JSON object.", 400)
    errors, clean = _validate_registration(data)
    if errors:
        return fail("Validation failed.", 422, errors)
    if User.query.filter_by(email=clean["email"]).first():
        return fail("An account with this email already exists.", 409, {"email": "Email already registered."})
    password = clean.pop("password")
    user = User(**clean, password_hash=bcrypt.generate_password_hash(password).decode("utf-8"))
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:  # two requests registered the same email at once
        db.session.rollback()
        return fail("An account with this email already exists.", 409, {"email": "Email already registered."})
    return ok({"user": user.to_dict()}, "Account created. You can now log in.", 201)


@bp.post("/login")
def login():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return fail("Request body must be a JSON object.", 400)
    email, password = str(data.get("email") or "").strip().lower(), data.get("password")
    if not email or not isinstance(password, str) or not password:
        return fail("Email and password are required.", 422)
    user = User.query.filter_by(email=email).first()
    if not user or not bcrypt.check_password_hash(user.password_hash, password):
        return fail("Invalid email or password.", 401)  # same message either way
    token = create_access_token(identity=str(user.id))
    from flask import current_app
    return ok({"access_token": token, "token_type": "Bearer",
               "expires_in": int(current_app.config["JWT_ACCESS_TOKEN_EXPIRES"].total_seconds()),
               "user": user.to_dict()}, "Login successful.")


@bp.post("/logout")
@jwt_required()
def logout():
    claims = get_jwt()
    expires = datetime.fromtimestamp(claims["exp"], timezone.utc).replace(tzinfo=None)
    db.session.add(TokenBlocklist(jti=claims["jti"], expires_at=expires))
    db.session.commit()
    return ok(message="Logged out. This token can no longer be used.")


@bp.get("/profile")
@jwt_required()
def profile():
    return ok({"user": current_user().to_dict()})


@bp.get("/thresholds")
@jwt_required()
def get_thresholds():
    user = current_user()
    return ok({"defaults": alert_service.DEFAULT_THRESHOLDS, "overrides": user.thresholds or {},
               "effective": alert_service.effective_thresholds(user),
               "note": "Alerts are informational only and are not medical diagnoses."})


@bp.put("/thresholds")
@jwt_required()
def set_thresholds():
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not data:
        return fail("Send a JSON object such as {\"heart_rate\": {\"high\": 110}}.", 400)
    clean, errors = alert_service.validate_thresholds(data)
    if errors:
        return fail("Validation failed.", 422, errors)
    user = current_user()
    merged = {k: dict(v) for k, v in (user.thresholds or {}).items()}
    for metric, limits in clean.items():
        merged.setdefault(metric, {}).update(limits)
    user.thresholds = merged  # reassign so SQLAlchemy detects the JSON change
    db.session.commit()
    return ok({"effective": alert_service.effective_thresholds(user)}, "Thresholds updated.")


@bp.delete("/thresholds")
@jwt_required()
def reset_thresholds():
    user = current_user()
    user.thresholds = None
    db.session.commit()
    return ok({"effective": alert_service.effective_thresholds(user)}, "Thresholds reset to defaults.")
