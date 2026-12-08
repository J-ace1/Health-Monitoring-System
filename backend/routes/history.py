"""History, statistics and CSV/PDF export."""
import csv
import io
from xml.sax.saxutils import escape

from flask import Blueprint, Response, request
from flask_jwt_extended import jwt_required
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from services import health_service as hs
from utils import current_user, fail, ok, page_args, parse_date_range, utcnow

bp = Blueprint("history", __name__, url_prefix="/api/health")


def _filters():
    category = request.args.get("category")
    if category and category not in hs.MEASUREMENTS:
        raise ValueError(f"category must be one of: {', '.join(hs.MEASUREMENTS)}.")
    source = request.args.get("source")
    if source and source not in hs.SOURCES:
        raise ValueError("source must be 'manual' or 'device'.")
    start, end = parse_date_range(request.args)
    return category, source, start, end


@bp.get("/history")
@jwt_required()
def history():
    try:
        category, source, start, end = _filters()
        page, per_page = page_args(request.args)
    except ValueError as exc:
        return fail(str(exc), 422)
    items, total = hs.history(current_user().id, category, start, end, source, page, per_page)
    return ok({"items": items, "pagination": {"page": page, "per_page": per_page, "total": total}})


@bp.get("/statistics")
@jwt_required()
def statistics():
    kind, period = request.args.get("category"), request.args.get("period", "daily")
    if kind not in hs.MEASUREMENTS:
        return fail(f"category is required and must be one of: {', '.join(hs.MEASUREMENTS)}.", 422)
    if period not in hs.PERIODS:
        return fail(f"period must be one of: {', '.join(hs.PERIODS)}.", 422)
    try:
        days = int(request.args.get("days", 30))
        if not 1 <= days <= 365:
            raise ValueError
    except ValueError:
        return fail("days must be a whole number between 1 and 365.", 422)
    unit = request.args.get("unit")
    if unit and unit not in hs.GLUCOSE_RANGES:
        return fail("unit must be 'mg/dL' or 'mmol/L'.", 422)
    data = hs.statistics(current_user().id, kind, period, days, unit)
    return ok({"category": kind, "period": period, "days": days, "stats": data})


def _csv_safe(text):
    """Stop spreadsheet apps from running user text that starts with a formula character."""
    return "'" + text if text and text[0] in "=+-@\t\r" else text


def _csv(items):
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["measured_at_utc", "category", "value", "unit", "source", "device_name"])
    for i in items:
        writer.writerow([i["measured_at"], i["label"], i["display"], i["unit"], i["source"],
                         _csv_safe(i["device_name"] or "")])
    return Response(buf.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=health_report.csv"})


def _pdf(user, items):
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, title="Health report")
    styles = getSampleStyleSheet()
    story = [Paragraph("HealthMonitor - Health Report", styles["Title"]),
             Paragraph(f"{escape(user.full_name)} - generated {utcnow():%Y-%m-%d %H:%M} UTC", styles["Normal"]),
             Spacer(1, 12)]
    if items:
        rows = [["Date (UTC)", "Category", "Value", "Source"]]
        for i in items:
            source = i["source"] + (f" ({i['device_name'][:30]})" if i["device_name"] else "")
            rows.append([i["measured_at"][:16].replace("T", " "), i["label"], f"{i['display']} {i['unit']}", source])
        table = Table(rows, repeatRows=1)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0b2545")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#dde7f3")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#eaf3ff")]),
            ("FONTSIZE", (0, 0), (-1, -1), 9)]))
        story.append(table)
    else:
        story.append(Paragraph("No measurements match the selected filters.", styles["Normal"]))
    story += [Spacer(1, 12), Paragraph(
        "This report lists self-entered and device-supplied readings. It is informational only and "
        "is not a medical diagnosis.", styles["Italic"])]
    doc.build(story)
    return Response(buf.getvalue(), mimetype="application/pdf",
                    headers={"Content-Disposition": "attachment; filename=health_report.pdf"})


@bp.get("/export")
@jwt_required()
def export():
    fmt = request.args.get("format", "csv").lower()
    if fmt not in ("csv", "pdf"):
        return fail("format must be 'csv' or 'pdf'.", 422)
    try:
        category, source, start, end = _filters()
    except ValueError as exc:
        return fail(str(exc), 422)
    user = current_user()
    items, _ = hs.history(user.id, category, start, end, source, page=1, per_page=5000)
    return _csv(items) if fmt == "csv" else _pdf(user, items)