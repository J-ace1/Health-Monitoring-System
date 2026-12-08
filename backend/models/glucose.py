from extensions import db
from .base import MeasurementMixin


class BloodGlucose(MeasurementMixin, db.Model):
    __tablename__ = "blood_glucose"

    value = db.Column(db.Numeric(6, 1), nullable=False)
    unit = db.Column(db.Enum("mg/dL", "mmol/L", name="glucose_unit"), nullable=False)

    user = db.relationship("User", backref=db.backref("glucose_readings", lazy="dynamic", passive_deletes=True))