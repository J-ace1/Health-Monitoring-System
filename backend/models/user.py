from extensions import db
from utils import iso, utcnow


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(255), nullable=False, unique=True, index=True)
    phone = db.Column(db.String(20), nullable=False)
    gender = db.Column(db.Enum("male", "female", "other", "prefer_not_to_say", name="gender"))
    date_of_birth = db.Column(db.Date, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    # Optional per-user alert limits that override the defaults (see alert_service)
    thresholds = db.Column(db.JSON)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    def to_dict(self):
        """Public profile. Never includes the password hash."""
        return {"id": self.id, "full_name": self.full_name, "email": self.email, "phone": self.phone,
                "gender": self.gender, "date_of_birth": self.date_of_birth.isoformat(),
                "created_at": iso(self.created_at)}


class TokenBlocklist(db.Model):
    """JWT ids revoked at logout."""
    __tablename__ = "token_blocklist"

    id = db.Column(db.Integer, primary_key=True)
    jti = db.Column(db.String(36), nullable=False, unique=True, index=True)
    expires_at = db.Column(db.DateTime, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)