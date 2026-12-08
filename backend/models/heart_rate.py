from extensions import db
from .base import MeasurementMixin


class HeartRate(MeasurementMixin, db.Model):
    __tablename__ = "heart_rate"

    bpm = db.Column(db.Integer, nullable=False)

    user = db.relationship("User", backref=db.backref("heart_rate_readings", lazy="dynamic", passive_deletes=True))