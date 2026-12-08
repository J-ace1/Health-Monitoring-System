from extensions import db
from .base import MeasurementMixin


class Temperature(MeasurementMixin, db.Model):
    __tablename__ = "temperature"

    celsius = db.Column(db.Numeric(4, 1), nullable=False)

    user = db.relationship("User", backref=db.backref("temperature_readings", lazy="dynamic", passive_deletes=True))