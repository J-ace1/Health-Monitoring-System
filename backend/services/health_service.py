"""Measurement registry, validation, persistence, history and statistics."""
import math
from datetime import datetime, timedelta, timezone

from sqlalchemy import func

from extensions import db
from models import BloodGlucose, BloodPressure, HeartRate, OxygenSaturation, Temperature
from services import alert_service
from utils import iso, utcnow

# URL slug -> model, label, unit and numeric fields as (type, min, max)
MEASUREMENTS = {
    "heart-rate": {"model": HeartRate, "label": "Heart rate", "unit": "BPM",
                   "fields": {"bpm": (int, 20, 250)}},
    "blood-pressure": {"model": BloodPressure, "label": "Blood pressure", "unit": "mmHg",
                       "fields": {"systolic": (int, 50, 260), "diastolic": (int, 30, 160)}},
    "temperature": {"model": Temperature, "label": "Body temperature", "unit": "°C",
                    "fields": {"celsius": (float, 30.0, 45.0)}},
    "oxygen": {"model": OxygenSaturation, "label": "Blood oxygen (SpO2)", "unit": "%",
               "fields": {"spo2": (float, 50.0, 100.0)}},
    "glucose": {"model": BloodGlucose, "label": "Blood glucose", "unit": None,
                "fields": {"value": (float, None, None)}},  # range depends on the unit
}
GLUCOSE_RANGES = {"mg/dL": (20, 800), "mmol/L": (1, 45)}
SOURCES = ("manual", "device")
PERIODS = ("daily", "weekly", "monthly")


# ---------- validation ----------
def _to_number(raw, typ):
    if raw is None or isinstance(raw, bool):
        raise ValueError
    number = float(raw)
    if not math.isfinite(number):
        raise ValueError
    if typ is int:
        if number != int(number):
            raise ValueError
        return int(number)
    return round(number, 1)


def _parse_measured_at(raw):
    if raw in (None, ""):
        return utcnow()
    try:
        moment = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
    except ValueError:
        raise ValueError("measured_at must be an ISO 8601 date-time, e.g. 2026-11-10T08:15:00Z.")
    if moment.tzinfo:
        moment = moment.astimezone(timezone.utc).replace(tzinfo=None)
    if moment > utcnow() + timedelta(minutes=5):
        raise ValueError("measured_at cannot be in the future.")
    return moment.replace(microsecond=0)


def validate_payload(kind, data):
    """Return (clean_values, errors). Errors map field name -> message."""
    cfg, clean, errors = MEASUREMENTS[kind], {}, {}
    unit = None
    if kind == "glucose":
        unit = data.get("unit")
        if unit in GLUCOSE_RANGES:
            clean["unit"] = unit
        else:
            errors["unit"] = "unit must be 'mg/dL' or 'mmol/L'."

    for name, (typ, low, high) in cfg["fields"].items():
        if kind == "glucose":
            if unit not in GLUCOSE_RANGES:
                continue
            low, high = GLUCOSE_RANGES[unit]
        try:
            value = _to_number(data.get(name), typ)
        except (ValueError, TypeError):
            errors[name] = f"{name} is required and must be a {'whole ' if typ is int else ''}number."
            continue
        if not low <= value <= high:
            errors[name] = f"{name} must be between {low} and {high} {cfg['unit'] or unit}."
        else:
            clean[name] = value
    if kind == "blood-pressure" and not errors and clean["systolic"] <= clean["diastolic"]:
        errors["systolic"] = "systolic must be greater than diastolic."

    source = data.get("source", "manual")
    device_name = str(data.get("device_name") or "").strip() or None
    if source not in SOURCES:
        errors["source"] = "source must be 'manual' or 'device'."
    elif source == "device" and not device_name:
        errors["device_name"] = "device_name is required when source is 'device'."
    elif device_name and (source == "manual" or len(device_name) > 100):
        if source == "manual":
            device_name = None
        else:
            errors["device_name"] = "device_name must be 100 characters or fewer."
    try:
        clean["measured_at"] = _parse_measured_at(data.get("measured_at"))
    except ValueError as exc:
        errors["measured_at"] = str(exc)
    clean["source"], clean["device_name"] = source, device_name
    return clean, errors


# ---------- persistence and reading ----------
def create_measurement(user, kind, clean):
    """Save a reading and any alerts it triggers in one transaction."""
    record = MEASUREMENTS[kind]["model"](user_id=user.id, **clean)
    db.session.add(record)
    db.session.flush()
    alerts = alert_service.check_measurement(user, kind, record)
    db.session.commit()
    return record, alerts


def serialize(kind, rec):
    cfg = MEASUREMENTS[kind]
    values = {f: (float(getattr(rec, f)) if spec[0] is float else getattr(rec, f))
              for f, spec in cfg["fields"].items()}
    display = (f"{values['systolic']}/{values['diastolic']}" if kind == "blood-pressure"
               else str(next(iter(values.values()))))
    return {"id": rec.id, "category": kind, "label": cfg["label"], "values": values, "display": display,
            "unit": rec.unit if kind == "glucose" else cfg["unit"], "source": rec.source,
            "device_name": rec.device_name, "measured_at": iso(rec.measured_at)}


def _filtered(kind, user_id, start=None, end=None, source=None):
    model = MEASUREMENTS[kind]["model"]
    query = model.query.filter(model.user_id == user_id)  # every query is scoped to the owner
    if start:
        query = query.filter(model.measured_at >= start)
    if end:
        query = query.filter(model.measured_at < end)
    if source:
        query = query.filter(model.source == source)
    return query.order_by(model.measured_at.desc(), model.id.desc())


def list_records(kind, user_id, start, end, source, page, per_page):
    query = _filtered(kind, user_id, start, end, source)
    rows = query.limit(per_page).offset((page - 1) * per_page).all()
    return [serialize(kind, r) for r in rows], query.count()


def latest(user_id, kind):
    rec = _filtered(kind, user_id).first()
    return serialize(kind, rec) if rec else None


def total_count(user_id):
    return sum(cfg["model"].query.filter_by(user_id=user_id).count() for cfg in MEASUREMENTS.values())


def history(user_id, category=None, start=None, end=None, source=None, page=1, per_page=20):
    """Merged, newest-first history across categories. Returns (items, total)."""
    total, rows = 0, []
    for kind in ([category] if category else MEASUREMENTS):
        query = _filtered(kind, user_id, start, end, source)
        total += query.count()
        rows += [(r.measured_at, r.id, serialize(kind, r)) for r in query.limit(page * per_page).all()]
    rows.sort(key=lambda row: (row[0], row[1]), reverse=True)
    return [r[2] for r in rows[(page - 1) * per_page: page * per_page]], total


def statistics(user_id, kind, period="daily", days=30, unit=None):
    """Average/min/max per day, ISO week or month over the last `days` days."""
    cfg = MEASUREMENTS[kind]
    model, fields = cfg["model"], list(cfg["fields"])
    bucket = {"daily": func.date(model.measured_at),
              "weekly": func.date_format(model.measured_at, "%x-W%v"),
              "monthly": func.date_format(model.measured_at, "%Y-%m")}[period]
    columns = [bucket.label("period"), func.count(model.id)]
    for field in fields:
        col = getattr(model, field)
        columns += [func.avg(col), func.min(col), func.max(col)]
    query = db.session.query(*columns).filter(model.user_id == user_id,
                                              model.measured_at >= utcnow() - timedelta(days=days))
    if kind == "glucose":  # never average mg/dL with mmol/L
        query = query.filter(model.unit == (unit or "mg/dL"))
    result = []
    for row in query.group_by("period").order_by("period").all():
        entry = {"period": str(row[0]), "count": row[1]}
        for i, field in enumerate(fields):
            avg, low, high = row[2 + 3 * i: 5 + 3 * i]
            entry[field] = {"avg": round(float(avg), 1), "min": float(low), "max": float(high)}
        result.append(entry)
    return result