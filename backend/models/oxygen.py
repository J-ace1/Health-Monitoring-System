from extensions import db
from .base import MeasurementMixin


class OxygenSaturation(MeasurementMixin, db.Model):
    __tablename__ = "oxygen_saturation"

    spo2 = db.Column(db.Numeric(4, 1), nullable=False)

    user = db.relationship("User", backref=db.backref("oxygen_readings", lazy="dynamic", passive_deletes=True))