"""Columns shared by every measurement table."""
from sqlalchemy.orm import declared_attr

from extensions import db
from utils import utcnow


class MeasurementMixin:
    id = db.Column(db.Integer, primary_key=True)

    @declared_attr
    def user_id(cls):
        return db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"),
                         nullable=False, index=True)

    measured_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)
    # 'manual' = typed in by the user, 'device' = supplied by a connected medical device
    source = db.Column(db.Enum("manual", "device", name="reading_source"), nullable=False, default="manual")
    device_name = db.Column(db.String(100))
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)