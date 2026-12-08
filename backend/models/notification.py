from extensions import db
from utils import iso, utcnow


class Notification(db.Model):
    __tablename__ = "notifications"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    category = db.Column(db.String(30), nullable=False)
    severity = db.Column(db.Enum("info", "warning", name="alert_severity"), nullable=False, default="info")
    title = db.Column(db.String(150), nullable=False)
    message = db.Column(db.Text, nullable=False)
    reading_id = db.Column(db.Integer)  # id of the measurement that triggered the alert
    is_read = db.Column(db.Boolean, nullable=False, default=False, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    user = db.relationship("User", backref=db.backref("notifications", lazy="dynamic", passive_deletes=True))

    def to_dict(self):
        return {"id": self.id, "category": self.category, "severity": self.severity, "title": self.title,
                "message": self.message, "reading_id": self.reading_id, "is_read": self.is_read,
                "created_at": iso(self.created_at)}