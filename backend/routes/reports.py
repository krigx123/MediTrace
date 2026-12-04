"""Report generation: a fixed catalogue of SQL (MySQL) and NoSQL (MongoDB) reports that users run
from the UI with parameters, view as a table and export as CSV or a printable page.

Security: only catalogue entries can run (no free-form SQL); parameters are validated by type and
bound as query parameters; non-inspectors are always scoped to their own organisation.
"""
import csv
import io
from datetime import datetime, timedelta, timezone

from flask import Blueprint, Response, g, jsonify, request

from db import mongo, query
from security import login_required
from services import org_point

bp = Blueprint("reports", __name__, url_prefix="/api/reports")
ALL = ["MANUFACTURER", "DISTRIBUTOR", "PHARMACY", "NGO_CLINIC", "INSPECTOR"]
SUPPLY = ["MANUFACTURER", "DISTRIBUTOR", "PHARMACY", "INSPECTOR"]


def P(name, label, kind="text", default=None, options=None, minv=None, maxv=None):
    return {"name": name, "label": label, "type": kind, "default": default, "options": options, "min": minv, "max": maxv}


SQL_REPORTS = [
    {"id": "provenance", "title": "Provenance timeline of a batch", "category": "Supply chain", "roles": ALL,
     "description": "Every custody hop of one batch in time order, with its blockchain transaction hash.",
     "params": [P("batch_no", "Batch number", default="SP-PCM-2601")],
     "sql": """SELECT t.transfer_time, fo.org_name AS from_org, tg.org_name AS to_org, t.quantity, t.tx_hash
FROM CUSTODY_TRANSFER t
JOIN BATCH b          ON b.batch_id = t.batch_id
JOIN ORGANIZATIONS fo ON fo.org_id  = t.from_org_id
JOIN ORGANIZATIONS tg ON tg.org_id  = t.to_org_id
WHERE b.batch_no = %(batch_no)s
ORDER BY t.transfer_time, t.transfer_id"""},
    {"id": "holders", "title": "Current holders of a batch", "category": "Supply chain", "roles": ALL,
     "description": "Organisations that still hold units of a batch.",
     "params": [P("batch_no", "Batch number", default="SP-PCM-2601")],
     "sql": """SELECT o.org_name, o.org_type, s.quantity_available
FROM STOCK s
JOIN BATCH b         ON b.batch_id = s.batch_id
JOIN ORGANIZATIONS o ON o.org_id   = s.org_id
WHERE b.batch_no = %(batch_no)s AND s.quantity_available > 0
ORDER BY s.quantity_available DESC"""},
    {"id": "near_expiry", "title": "Stock expiring within N days", "category": "Expiry & waste", "roles": ALL,
     "description": "Stock lines whose expiry falls in the next N days, soonest first.",
     "params": [P("days", "Within days", "int", 60, minv=1, maxv=365)],
     "sql": """SELECT m.brand_name, b.batch_no, o.org_name, s.quantity_available,
       DATEDIFF(b.expiry_date, CURDATE()) AS days_left
FROM STOCK s
JOIN BATCH b         ON b.batch_id    = s.batch_id
JOIN MEDICINE m      ON m.medicine_id = b.medicine_id
JOIN ORGANIZATIONS o ON o.org_id      = s.org_id
WHERE s.quantity_available > 0
  AND b.expiry_date BETWEEN CURDATE() AND CURDATE() + INTERVAL %(days)s DAY
  AND (%(scope)s IS NULL OR s.org_id = %(scope)s)
ORDER BY days_left, m.brand_name"""},
    {"id": "waste_forecast", "title": "Waste-risk forecast (units expected to expire unsold)", "category": "Expiry & waste", "roles": ["PHARMACY", "NGO_CLINIC", "INSPECTOR"],
     "description": "Baseline forecast from view v_waste_forecast: on-hand units minus 30-day average sales rate × days to expiry.",
     "params": [P("min_surplus", "Minimum projected surplus", "int", 1, minv=0, maxv=100000)],
     "sql": """SELECT org_name, batch_no, brand_name, quantity_available, days_left, daily_rate,
       projected_sales, projected_surplus
FROM v_waste_forecast
WHERE projected_surplus >= %(min_surplus)s
  AND (%(scope)s IS NULL OR org_id = %(scope)s)
ORDER BY projected_surplus DESC"""},
    {"id": "units_by_type", "title": "Units held per organisation type", "category": "Supply chain", "roles": ["INSPECTOR"],
     "description": "GROUP BY with HAVING: organisation types holding at least N units.",
     "params": [P("min_units", "Minimum units", "int", 1000, minv=0, maxv=10_000_000)],
     "sql": """SELECT o.org_type, COUNT(DISTINCT s.batch_id) AS batches, SUM(s.quantity_available) AS total_units
FROM STOCK s
JOIN ORGANIZATIONS o ON o.org_id = s.org_id
WHERE s.quantity_available > 0
GROUP BY o.org_type
HAVING SUM(s.quantity_available) >= %(min_units)s
ORDER BY total_units DESC"""},
    {"id": "units_by_medicine", "title": "Stock by medicine", "category": "Supply chain", "roles": ALL,
     "description": "Units and batches held per medicine.",
     "params": [],
     "sql": """SELECT m.brand_name, m.generic_name, m.schedule_code, COUNT(DISTINCT s.batch_id) AS batches,
       SUM(s.quantity_available) AS units
FROM STOCK s
JOIN BATCH b    ON b.batch_id    = s.batch_id
JOIN MEDICINE m ON m.medicine_id = b.medicine_id
WHERE s.quantity_available > 0 AND (%(scope)s IS NULL OR s.org_id = %(scope)s)
GROUP BY m.medicine_id, m.brand_name, m.generic_name, m.schedule_code
ORDER BY units DESC"""},
    {"id": "never_transferred", "title": "Batches never transferred", "category": "Supply chain", "roles": ["MANUFACTURER", "INSPECTOR"],
     "description": "Correlated NOT EXISTS: batches still entirely with the manufacturer.",
     "params": [],
     "sql": """SELECT b.batch_no, m.brand_name, b.expiry_date, b.quantity_produced
FROM BATCH b
JOIN MEDICINE m ON m.medicine_id = b.medicine_id
WHERE NOT EXISTS (SELECT 1 FROM CUSTODY_TRANSFER t WHERE t.batch_id = b.batch_id)
  AND (%(scope)s IS NULL OR m.org_id = %(scope)s)"""},
    {"id": "donatable", "title": "Listings that are safe to donate", "category": "Redistribution", "roles": ["PHARMACY", "DISTRIBUTOR", "NGO_CLINIC", "INSPECTOR"],
     "description": "Open listings passing the SCHEDULE_RULE checks (schedule and minimum shelf life).",
     "params": [],
     "sql": """SELECT l.listing_id, o.org_name AS donor, m.brand_name, m.schedule_code, b.batch_no,
       l.quantity_offered, DATEDIFF(b.expiry_date, CURDATE()) AS days_left
FROM DONATION_LISTING l
JOIN STOCK s         ON s.stock_id      = l.stock_id
JOIN ORGANIZATIONS o ON o.org_id        = s.org_id
JOIN BATCH b         ON b.batch_id      = s.batch_id
JOIN MEDICINE m      ON m.medicine_id   = b.medicine_id
JOIN SCHEDULE_RULE r ON r.schedule_code = m.schedule_code
WHERE l.status = 'OPEN' AND b.status = 'ACTIVE' AND r.donation_allowed = TRUE
  AND DATEDIFF(b.expiry_date, CURDATE()) >= r.min_shelf_life_days"""},
    {"id": "redistribution_by_ngo", "title": "Redistribution summary per NGO", "category": "Redistribution", "roles": ["NGO_CLINIC", "PHARMACY", "INSPECTOR"],
     "description": "Units matched, shipped and delivered per recipient, with average distance.",
     "params": [],
     "sql": """SELECT ngo.org_name AS recipient, COUNT(*) AS matches, SUM(rd.quantity_matched) AS units,
       SUM(CASE WHEN rd.status = 'DELIVERED' THEN rd.quantity_matched ELSE 0 END) AS delivered_units,
       ROUND(AVG(rd.distance_km), 2) AS avg_distance_km
FROM REDISTRIBUTION rd
JOIN DONATION_REQUEST dr  ON dr.request_id = rd.request_id
JOIN ORGANIZATIONS ngo    ON ngo.org_id    = dr.requesting_org_id
JOIN DONATION_LISTING l   ON l.listing_id  = rd.listing_id
JOIN STOCK s              ON s.stock_id    = l.stock_id
WHERE rd.status <> 'CANCELLED' AND (%(scope)s IS NULL OR %(scope)s IN (dr.requesting_org_id, s.org_id))
GROUP BY ngo.org_id, ngo.org_name
ORDER BY units DESC"""},
    {"id": "counterfeit_by_type", "title": "Counterfeit alerts by type", "category": "Verification", "roles": ALL,
     "description": "Alerts raised by scans in the last N days, grouped by type.",
     "params": [P("days", "Last days", "int", 30, minv=1, maxv=365)],
     "sql": """SELECT c.alert_type, COUNT(*) AS alerts,
       SUM(c.resolution_status = 'OPEN') AS still_open
FROM COUNTERFEIT_ALERT c
LEFT JOIN USER_ACCOUNT u ON u.user_id = c.raised_by
WHERE c.raised_at >= NOW() - INTERVAL %(days)s DAY
  AND (%(scope)s IS NULL OR u.org_id = %(scope)s)
GROUP BY c.alert_type
ORDER BY alerts DESC"""},
    {"id": "stock_audit", "title": "Stock audit trail of a batch", "category": "Governance", "roles": ALL,
     "description": "Every audited stock change of a batch (written by triggers); quantity_change is derived.",
     "params": [P("batch_no", "Batch number", default="SP-PCM-2601"), P("limit", "Max rows", "int", 50, minv=1, maxv=1000)],
     "sql": """SELECT a.changed_at, o.org_name, a.change_type, a.old_quantity, a.new_quantity,
       a.new_quantity - COALESCE(a.old_quantity, 0) AS quantity_change, u.username AS changed_by
FROM STOCK_AUDIT a
JOIN STOCK s         ON s.stock_id = a.stock_id
JOIN BATCH b         ON b.batch_id = s.batch_id
JOIN ORGANIZATIONS o ON o.org_id   = s.org_id
LEFT JOIN USER_ACCOUNT u ON u.user_id = a.changed_by
WHERE b.batch_no = %(batch_no)s AND (%(scope)s IS NULL OR s.org_id = %(scope)s)
ORDER BY a.audit_id DESC
LIMIT %(limit)s"""},
    {"id": "top_pharmacy", "title": "Top pharmacy per medicine (window function)", "category": "Supply chain", "roles": ["INSPECTOR", "MANUFACTURER"],
     "description": "RANK() OVER (PARTITION BY medicine) on units held by pharmacies.",
     "params": [],
     "sql": """SELECT brand_name, org_name, units
FROM (SELECT m.brand_name, o.org_name, SUM(s.quantity_available) AS units,
             RANK() OVER (PARTITION BY m.medicine_id ORDER BY SUM(s.quantity_available) DESC) AS rnk
      FROM STOCK s
      JOIN BATCH b         ON b.batch_id    = s.batch_id
      JOIN MEDICINE m      ON m.medicine_id = b.medicine_id
      JOIN ORGANIZATIONS o ON o.org_id      = s.org_id
      WHERE o.org_type = 'PHARMACY' AND s.quantity_available > 0
        AND (%(scope)s IS NULL OR m.org_id = %(scope)s)
      GROUP BY m.medicine_id, m.brand_name, o.org_name) ranked
WHERE rnk = 1
ORDER BY units DESC"""},
    {"id": "expiry_alert_levels", "title": "Open expiry alerts by level", "category": "Expiry & waste", "roles": ALL,
     "description": "Alerts generated by the nightly MySQL EVENT, per 30/60/90-day level.",
     "params": [],
     "sql": """SELECT ea.alert_level, COUNT(*) AS stock_lines, SUM(s.quantity_available) AS units
FROM EXPIRY_ALERT ea
JOIN STOCK s ON s.stock_id = ea.stock_id
WHERE ea.status <> 'CLOSED' AND (%(scope)s IS NULL OR s.org_id = %(scope)s)
GROUP BY ea.alert_level
ORDER BY ea.alert_level"""},
]


def _since(days):
    return datetime.now(timezone.utc) - timedelta(days=days)


def m_scan_summary(p, scope):
    match = {"scanned_at": {"$gte": _since(p["days"])}}
    if scope:
        match["org_id"] = scope
    return [{"$match": match}, {"$group": {"_id": "$result", "scans": {"$sum": 1}}}, {"$sort": {"scans": -1}},
            {"$project": {"_id": 0, "result": "$_id", "scans": 1}}], "scan_logs"


def m_suspicious(p, scope):
    match = {"result": {"$in": ["TAMPERED", "DUPLICATE", "UNKNOWN"]}, "scanned_at": {"$gte": _since(p["days"])}}
    if scope:
        match["org_id"] = scope
    return [{"$match": match}, {"$sort": {"scanned_at": -1}}, {"$limit": 200},
            {"$project": {"_id": 0, "scanned_at": 1, "batch_no": 1, "result": 1, "org_id": 1, "channel": 1}}], "scan_logs"


def m_daily(p, scope):
    match = {"scanned_at": {"$gte": _since(p["days"])}}
    if scope:
        match["org_id"] = scope
    return [{"$match": match},
            {"$group": {"_id": {"day": {"$dateToString": {"format": "%Y-%m-%d", "date": "$scanned_at"}}, "result": "$result"},
                        "scans": {"$sum": 1}}},
            {"$sort": {"_id.day": 1, "_id.result": 1}},
            {"$project": {"_id": 0, "day": "$_id.day", "result": "$_id.result", "scans": 1}}], "scan_logs"


def m_nearest(p, scope):
    origin_org = scope or p.get("org_id") or 5
    point = org_point(origin_org) or [77.5946, 12.9716]
    return [{"$geoNear": {"near": {"type": "Point", "coordinates": point}, "distanceField": "d", "spherical": True,
                          "maxDistance": p["km"] * 1000, "query": {"org_type": p["org_type"]}}},
            {"$limit": 10},
            {"$project": {"_id": 0, "name": 1, "org_type": 1, "city": 1, "distance_km": {"$round": [{"$divide": ["$d", 1000]}, 2]}}}], "organization_geo"


def m_prescriptions(p, scope):
    match = {} if scope is None else {"org_id": scope}
    return [{"$match": match}, {"$unwind": "$extracted_medicines"},
            {"$group": {"_id": "$extracted_medicines.matched_name", "mentions": {"$sum": 1},
                        "avg_confidence": {"$avg": "$extracted_medicines.confidence"},
                        "unconfirmed": {"$sum": {"$cond": ["$confirmed_by_user", 0, 1]}}}},
            {"$sort": {"mentions": -1}},
            {"$project": {"_id": 0, "medicine": "$_id", "mentions": 1, "avg_confidence": {"$round": ["$avg_confidence", 2]}, "unconfirmed": 1}}], "prescriptions"


MONGO_REPORTS = [
    {"id": "scan_summary", "title": "Scan results summary", "category": "Verification", "roles": ALL, "builder": m_scan_summary,
     "description": "MongoDB aggregation on scan_logs: scans per verification result.",
     "params": [P("days", "Last days", "int", 30, minv=1, maxv=365)]},
    {"id": "suspicious_scans", "title": "Suspicious scans", "category": "Verification", "roles": ALL, "builder": m_suspicious,
     "description": "TAMPERED / DUPLICATE / UNKNOWN scans, newest first.",
     "params": [P("days", "Last days", "int", 7, minv=1, maxv=365)]},
    {"id": "scans_per_day", "title": "Scans per day", "category": "Verification", "roles": ALL, "builder": m_daily,
     "description": "$dateToString grouping of scan_logs by day and result.",
     "params": [P("days", "Last days", "int", 30, minv=1, maxv=365)]},
    {"id": "nearest_orgs", "title": "Nearest organisations ($geoNear)", "category": "Redistribution", "roles": ALL, "builder": m_nearest,
     "description": "Organisations of a type within K km of your organisation, nearest first (2dsphere index).",
     "params": [P("org_type", "Type", "choice", "NGO_CLINIC", options=["NGO_CLINIC", "PHARMACY", "DISTRIBUTOR", "MANUFACTURER"]),
                P("km", "Within km", "int", 15, minv=1, maxv=500)]},
    {"id": "prescription_medicines", "title": "Medicines found in prescriptions", "category": "Prescriptions", "roles": ["PHARMACY", "NGO_CLINIC", "INSPECTOR"],
     "builder": m_prescriptions,
     "description": "$unwind + $group over OCR results: how often each medicine appears and the average OCR confidence.",
     "params": []},
]
CATALOG = {r["id"]: {**r, "store": "MySQL"} for r in SQL_REPORTS}
CATALOG.update({r["id"]: {**r, "store": "MongoDB"} for r in MONGO_REPORTS})


def _role():
    return "INSPECTOR" if g.user["role"] == "INSPECTOR" else g.user["org_type"]


def _params(rep, raw):
    out, errors = {}, {}
    for p in rep["params"]:
        v = raw.get(p["name"], p["default"])
        if p["type"] == "int":
            try:
                v = int(v)
            except (TypeError, ValueError):
                errors[p["name"]] = "Must be a whole number"
                continue
            if (p["min"] is not None and v < p["min"]) or (p["max"] is not None and v > p["max"]):
                errors[p["name"]] = f"Between {p['min']} and {p['max']}"
                continue
        elif p["type"] == "choice":
            if v not in p["options"]:
                errors[p["name"]] = "Invalid choice"
                continue
        else:
            v = str(v or "").strip().upper()[:60]
            if not v:
                errors[p["name"]] = "Required"
                continue
        out[p["name"]] = v
    return out, errors


def _run(rep_id, raw):
    rep = CATALOG.get(rep_id)
    if not rep or _role() not in rep["roles"]:
        return None, (jsonify(error="Report not found"), 404)
    params, errors = _params(rep, raw)
    if errors:
        return None, (jsonify(error="Please correct the parameters", fields=errors), 400)
    scope = None if g.user["role"] == "INSPECTOR" else g.user["org_id"]
    if rep["store"] == "MySQL":
        rows = query(rep["sql"], {**params, "scope": scope})
        text = rep["sql"]
    else:
        pipeline, coll = rep["builder"](params, scope)
        rows = list(mongo()[coll].aggregate(pipeline))
        text = f"db.{coll}.aggregate({pipeline!r})"
    columns = list(rows[0].keys()) if rows else []
    return {"id": rep_id, "title": rep["title"], "store": rep["store"], "params": params, "columns": columns, "rows": rows,
            "row_count": len(rows), "query": text, "generated_at": datetime.now().isoformat(timespec="seconds"),
            "generated_by": g.user["username"], "scope": g.user["org_name"] or "All organisations (inspector)"}, None


@bp.get("")
@login_required(verified=False)
def catalog():
    role = _role()
    return jsonify([{k: r[k] for k in ("id", "title", "category", "description", "params", "store")}
                    for r in CATALOG.values() if role in r["roles"]])


@bp.post("/<rep_id>")
@login_required(verified=False)
def run(rep_id):
    res, err = _run(rep_id, request.get_json(silent=True) or {})
    return err if err else jsonify(res)


@bp.post("/<rep_id>/csv")
@login_required(verified=False)
def run_csv(rep_id):
    res, err = _run(rep_id, request.get_json(silent=True) or {})
    if err:
        return err
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow([f"MediTrace report: {res['title']}"])
    w.writerow([f"Generated {res['generated_at']} by {res['generated_by']} ({res['scope']})"])
    w.writerow([f"Parameters: {res['params']}"])
    w.writerow([])
    w.writerow(res["columns"])
    for row in res["rows"]:
        w.writerow([row[c] for c in res["columns"]])
    return Response(buf.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename=meditrace_{rep_id}.csv"})
