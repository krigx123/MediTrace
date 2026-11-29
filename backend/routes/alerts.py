"""Near-expiry alerts (MySQL EVENT + procedure) and counterfeit alerts."""
from flask import Blueprint, g, jsonify, request

from db import execute, get_db, query
from security import inspector_only, login_required

bp = Blueprint("alerts", __name__, url_prefix="/api/alerts")


@bp.get("/expiry")
@login_required(verified=False)
def expiry_alerts():
    sql = """SELECT ea.alert_id, ea.alert_level, ea.generated_on, ea.status, s.stock_id, s.quantity_available,
                    b.batch_no, b.expiry_date, DATEDIFF(b.expiry_date, CURDATE()) AS days_to_expiry,
                    m.brand_name, m.schedule_code, r.donation_allowed, r.min_shelf_life_days, o.org_name
             FROM EXPIRY_ALERT ea JOIN STOCK s ON s.stock_id = ea.stock_id
             JOIN BATCH b ON b.batch_id = s.batch_id JOIN MEDICINE m ON m.medicine_id = b.medicine_id
             JOIN SCHEDULE_RULE r ON r.schedule_code = m.schedule_code JOIN ORGANIZATIONS o ON o.org_id = s.org_id
             WHERE ea.status <> 'CLOSED'
               AND ea.alert_level = (SELECT MIN(e2.alert_level) FROM EXPIRY_ALERT e2
                                     WHERE e2.stock_id = ea.stock_id AND e2.status <> 'CLOSED')"""
    if g.user["role"] == "INSPECTOR":
        return jsonify(query(sql + " ORDER BY days_to_expiry"))
    return jsonify(query(sql + " AND s.org_id = %s ORDER BY days_to_expiry", (g.user["org_id"],)))


@bp.post("/expiry/run")
@login_required(verified=False)
def run_expiry_scan():
    """Runs the same procedure the nightly MySQL EVENT runs (useful for demos)."""
    with get_db().cursor() as cur:
        cur.callproc("sp_generate_expiry_alerts")
    n = query("SELECT COUNT(*) AS n FROM EXPIRY_ALERT WHERE status <> 'CLOSED'", one=True)["n"]
    return jsonify(open_alerts=n)


@bp.post("/expiry/<int:alert_id>/ack")
@login_required
def ack(alert_id):
    execute("""UPDATE EXPIRY_ALERT ea JOIN STOCK s ON s.stock_id = ea.stock_id
               SET ea.status = 'ACKNOWLEDGED' WHERE ea.stock_id = (SELECT stock_id FROM (SELECT stock_id FROM EXPIRY_ALERT WHERE alert_id = %s) x)
               AND s.org_id = %s AND ea.status = 'OPEN'""", (alert_id, g.user["org_id"]))
    return jsonify(alert_id=alert_id, status="ACKNOWLEDGED")


@bp.get("/counterfeit")
@login_required(verified=False)
def counterfeit():
    sql = """SELECT c.cf_alert_id, c.scanned_code, c.alert_type, c.raised_at, c.resolution_status,
                    b.batch_no, m.brand_name, u.username AS raised_by, o.org_name AS raised_by_org
             FROM COUNTERFEIT_ALERT c LEFT JOIN BATCH b ON b.batch_id = c.batch_id
             LEFT JOIN MEDICINE m ON m.medicine_id = b.medicine_id
             LEFT JOIN USER_ACCOUNT u ON u.user_id = c.raised_by LEFT JOIN ORGANIZATIONS o ON o.org_id = u.org_id"""
    if g.user["role"] == "INSPECTOR":
        return jsonify(query(sql + " ORDER BY c.raised_at DESC LIMIT 300"))
    if g.user["org_type"] == "MANUFACTURER":   # alerts about the manufacturer's own batches
        return jsonify(query(sql + " WHERE m.org_id = %s OR u.org_id = %s ORDER BY c.raised_at DESC LIMIT 300",
                             (g.user["org_id"], g.user["org_id"])))
    return jsonify(query(sql + " WHERE u.org_id = %s ORDER BY c.raised_at DESC LIMIT 300", (g.user["org_id"],)))


@bp.post("/counterfeit/<int:cf_id>/resolve")
@inspector_only
def resolve(cf_id):
    status = (request.get_json(silent=True) or {}).get("status")
    if status not in ("INVESTIGATING", "RESOLVED", "FALSE_POSITIVE"):
        return jsonify(error="Invalid status"), 400
    execute("UPDATE COUNTERFEIT_ALERT SET resolution_status = %s WHERE cf_alert_id = %s", (status, cf_id))
    return jsonify(cf_alert_id=cf_id, resolution_status=status)
