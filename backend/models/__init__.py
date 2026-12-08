"""Import every model so SQLAlchemy registers all tables."""
from .user import TokenBlocklist, User
from .heart_rate import HeartRate
from .blood_pressure import BloodPressure
from .temperature import Temperature
from .oxygen import OxygenSaturation
from .glucose import BloodGlucose
from .notification import Notification

__all__ = ["User", "TokenBlocklist", "HeartRate", "BloodPressure", "Temperature",
           "OxygenSaturation", "BloodGlucose", "Notification"]