"""Dashboard summary for the logged-in user."""
from flask import Blueprint
from flask_jwt_extended import jwt_required

from models import Notification
from services import health_service as hs
from utils import current_user, ok

bp = Blueprint("dashboard", __name__, url_prefix="/api/dashboard")


@bp.get("/", strict_slashes=False)
@jwt_required()
def dashboard():
    user = current_user()
    recent, _ = hs.history(user.id, page=1, per_page=10)
    return ok({
        "user": {"id": user.id, "full_name": user.full_name},
        "latest": {kind: hs.latest(user.id, kind) for kind in hs.MEASUREMENTS},  # null if nothing recorded yet
        "total_measurements": hs.total_count(user.id),
        "unread_notifications": Notification.query.filter_by(user_id=user.id, is_read=False).count(),
        "recent_activity": recent,
        "weekly_trends": {kind: hs.statistics(user.id, kind, "daily", 7) for kind in hs.MEASUREMENTS},
    })
