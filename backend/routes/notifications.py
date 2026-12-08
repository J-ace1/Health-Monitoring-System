"""List alerts and mark them as read (always scoped to the current user)."""
from flask import Blueprint, request
from flask_jwt_extended import jwt_required

from extensions import db
from models import Notification
from utils import current_user, fail, ok, page_args

bp = Blueprint("notifications", __name__, url_prefix="/api/notifications")


@bp.get("/", strict_slashes=False)
@jwt_required()
def list_notifications():
    try:
        page, per_page = page_args(request.args)
    except ValueError as exc:
        return fail(str(exc), 422)
    query = Notification.query.filter_by(user_id=current_user().id)
    if request.args.get("unread") in ("1", "true", "True"):
        query = query.filter_by(is_read=False)
    query = query.order_by(Notification.created_at.desc(), Notification.id.desc())
    items = query.limit(per_page).offset((page - 1) * per_page).all()
    return ok({"items": [n.to_dict() for n in items],
               "pagination": {"page": page, "per_page": per_page, "total": query.count()}})


@bp.put("/<int:notification_id>/read")
@jwt_required()
def mark_read(notification_id):
    note = Notification.query.filter_by(id=notification_id, user_id=current_user().id).first()
    if note is None:  # also returned for other users' notifications, so ids can't be probed
        return fail("Notification not found.", 404)
    note.is_read = True
    db.session.commit()
    return ok({"notification": note.to_dict()}, "Notification marked as read.")


@bp.put("/read-all")
@jwt_required()
def mark_all_read():
    count = Notification.query.filter_by(user_id=current_user().id, is_read=False).update({"is_read": True})
    db.session.commit()
    return ok({"updated": count}, "All notifications marked as read.")