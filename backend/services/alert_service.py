"""Threshold-based, informational alerts. These are NOT medical diagnoses.

Default limits are general adult reference values. Each user can override them
(PUT /api/auth/thresholds) to reflect their own circumstances, ideally with
guidance from their clinician.
"""
import copy

from extensions import db
from models import Notification

DISCLAIMER = (
    "This alert is informational only and is not a medical diagnosis. Readings can be affected by "
    "activity, stress, medication, illness and measurement technique. If you are worried or feel "
    "unwell, contact a healthcare professional; in an emergency, call your local emergency number."
)

DEFAULT_THRESHOLDS = {
    "heart_rate": {"low": 50, "high": 100},      # BPM
    "systolic": {"low": 90, "high": 140},        # mmHg
    "diastolic": {"low": 60, "high": 90},        # mmHg
    "temperature": {"low": 35.5, "high": 37.8},  # degrees Celsius
    "spo2": {"low": 94},                         # percent
    "glucose": {"low": 70, "high": 180},         # mg/dL (mmol/L readings are converted)
}
LABELS = {
    "heart_rate": ("Heart rate", "BPM"), "systolic": ("Systolic pressure", "mmHg"),
    "diastolic": ("Diastolic pressure", "mmHg"), "temperature": ("Body temperature", "°C"),
    "spo2": ("Blood oxygen", "%"), "glucose": ("Blood glucose", "mg/dL"),
}
# measurement kind -> {model column: threshold metric}
METRICS = {
    "heart-rate": {"bpm": "heart_rate"},
    "blood-pressure": {"systolic": "systolic", "diastolic": "diastolic"},
    "temperature": {"celsius": "temperature"},
    "oxygen": {"spo2": "spo2"},
    "glucose": {"value": "glucose"},
}
MGDL_PER_MMOL = 18.016


def effective_thresholds(user):
    """Defaults merged with the user's own overrides."""
    merged = copy.deepcopy(DEFAULT_THRESHOLDS)
    for metric, limits in (user.thresholds or {}).items():
        if metric in merged and isinstance(limits, dict):
            merged[metric].update(limits)
    return merged


def validate_thresholds(payload):
    """Return (clean, errors) for a {metric: {low?, high?}} payload."""
    clean, errors = {}, {}
    for metric, limits in payload.items():
        if metric not in DEFAULT_THRESHOLDS or not isinstance(limits, dict) or not limits:
            errors[metric] = f"Unknown metric or invalid format. Valid metrics: {', '.join(DEFAULT_THRESHOLDS)}."
            continue
        entry, bad = {}, False
        for key, value in limits.items():
            if key not in ("low", "high") or isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
                errors[f"{metric}.{key}"] = "Use 'low' and/or 'high' with positive numbers."
                bad = True
            else:
                entry[key] = value
        if bad:
            continue
        low = entry.get("low", DEFAULT_THRESHOLDS[metric].get("low"))
        high = entry.get("high", DEFAULT_THRESHOLDS[metric].get("high"))
        if low is not None and high is not None and low >= high:
            errors[metric] = "low must be less than high."
        else:
            clean[metric] = entry
    return clean, errors


def check_measurement(user, kind, rec):
    """Create a notification for each value outside the user's limits. Caller commits."""
    limits = effective_thresholds(user)
    alerts = []
    for column, metric in METRICS[kind].items():
        value = float(getattr(rec, column))
        shown = f"{value:g}"
        label, unit = LABELS[metric]
        if kind == "glucose" and rec.unit == "mmol/L":
            shown = f"{value:g} mmol/L"
            value *= MGDL_PER_MMOL
            unit = "mg/dL"
        else:
            shown = f"{shown} {unit}"
        low, high = limits[metric].get("low"), limits[metric].get("high")
        if high is not None and value > high:
            side, limit = "above", high
        elif low is not None and value < low:
            side, limit = "below", low
        else:
            continue
        severity = "warning" if abs(value - limit) / limit > 0.15 else "info"
        alert = Notification(
            user_id=user.id, category=kind, severity=severity, reading_id=rec.id,
            title=f"{label} {side} your configured range",
            message=(f"Your {label.lower()} reading of {shown} is {side} your configured "
                     f"{'upper' if side == 'above' else 'lower'} limit of {limit:g} {unit}. {DISCLAIMER}"),
        )
        db.session.add(alert)
        alerts.append(alert)
    db.session.flush()
    return alerts