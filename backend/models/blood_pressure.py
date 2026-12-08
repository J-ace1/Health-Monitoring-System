from extensions import db
from .base import MeasurementMixin


class BloodPressure(MeasurementMixin, db.Model):
    __tablename__ = "blood_pressure"

    systolic = db.Column(db.Integer, nullable=False)
    diastolic = db.Column(db.Integer, nullable=False)

    user = db.relationship("User", backref=db.backref("blood_pressure_readings", lazy="dynamic", passive_deletes=True))