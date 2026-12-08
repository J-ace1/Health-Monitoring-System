"""POST/GET endpoints for each measurement type, generated from the registry."""
from flask import Blueprint, request
from flask_jwt_extended import jwt_required

from services import health_service as hs
from utils import current_user, fail, ok, page_args, parse_date_range

bp = Blueprint("health", __name__, url_prefix="/api/health")


def _make_create(kind):
    @jwt_required()
    def create():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return fail("Request body must be a JSON object.", 400)
        clean, errors = hs.validate_payload(kind, data)
        if errors:
            return fail("Validation failed.", 422, errors)
        record, alerts = hs.create_measurement(current_user(), kind, clean)
        return ok({"measurement": hs.serialize(kind, record), "alerts": [a.to_dict() for a in alerts]},
                  "Measurement recorded.", 201)
    return create


def _make_list(kind):
    @jwt_required()
    def listing():
        try:
            start, end = parse_date_range(request.args)
            page, per_page = page_args(request.args)
            source = request.args.get("source")
            if source and source not in hs.SOURCES:
                raise ValueError("source must be 'manual' or 'device'.")
        except ValueError as exc:
            return fail(str(exc), 422)
        items, total = hs.list_records(kind, current_user().id, start, end, source, page, per_page)
        return ok({"items": items, "pagination": {"page": page, "per_page": per_page, "total": total}})
    return listing


for _kind in hs.MEASUREMENTS:
    bp.add_url_rule(f"/{_kind}", endpoint=f"create_{_kind}", view_func=_make_create(_kind), methods=["POST"])
    bp.add_url_rule(f"/{_kind}", endpoint=f"list_{_kind}", view_func=_make_list(_kind), methods=["GET"])