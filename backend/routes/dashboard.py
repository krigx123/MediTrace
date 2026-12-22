"""Role-specific dashboard figures and health check."""
from flask import Blueprint, g, jsonify

import chain
from db import mongo, query
from security import login_required

bp = Blueprint("dashboard", __name__, url_prefix="/api")


@bp.get("/health")
def health():
    out = {"mysql": False, "mongodb": False, "blockchain": chain.status()}
    try:
        query("SELECT 1")
        out["mysql"] = True
    except Exception as e:
        out["mysql_error"] = str(e)[:120]
    try:
        mongo().command("ping")
        out["mongodb"] = True
    except Exception as e:
        out["mongodb_error"] = str(e)[:120]
    return jsonify(out)


@bp.get("/public-config")
def public_config():
    """What the login page may show. The inspector is listed only when it shares the demo password."""
    import config
    if not config.SHOW_DEMO_LOGINS:
        return jsonify(demo_accounts=[], demo_password=None)
    accounts = ["sunrise", "karnamed", "careplus", "seva"]
    if config.INSPECTOR_PASSWORD == config.DEMO_PASSWORD:
        accounts.append("inspector")
    return jsonify(demo_accounts=accounts, demo_password=config.DEMO_PASSWORD)


@bp.get("/dashboard")
@login_required(verified=False)
def dashboard():
    u = g.user
    inspector = u["role"] == "INSPECTOR"
    org_filter = "" if inspector else " AND s.org_id = %s"
    p = () if inspector else (u["org_id"],)
    kpi = query(f"""SELECT COUNT(DISTINCT s.batch_id) AS batches, COALESCE(SUM(s.quantity_available),0) AS units,
                           COALESCE(SUM(CASE WHEN DATEDIFF(b.expiry_date, CURDATE()) BETWEEN 0 AND 90
                                             THEN s.quantity_available END),0) AS near_expiry_units,
                           COALESCE(SUM(CASE WHEN b.expiry_date < CURDATE() THEN s.quantity_available END),0) AS expired_units
                    FROM STOCK s JOIN BATCH b ON b.batch_id = s.batch_id
                    WHERE s.quantity_available > 0{org_filter}""", p, one=True)
    expiry_buckets = query(f"""SELECT CASE WHEN d < 0 THEN 'Expired' WHEN d <= 30 THEN '0-30 days'
                                         WHEN d <= 60 THEN '31-60 days' WHEN d <= 90 THEN '61-90 days'
                                         ELSE '> 90 days' END AS bucket, SUM(q) AS units
                               FROM (SELECT DATEDIFF(b.expiry_date, CURDATE()) AS d, s.quantity_available AS q
                                     FROM STOCK s JOIN BATCH b ON b.batch_id = s.batch_id
                                     WHERE s.quantity_available > 0{org_filter}) x
                               GROUP BY bucket""", p)
    by_medicine = query(f"""SELECT m.brand_name, SUM(s.quantity_available) AS units
                            FROM STOCK s JOIN BATCH b ON b.batch_id = s.batch_id
                            JOIN MEDICINE m ON m.medicine_id = b.medicine_id
                            WHERE s.quantity_available > 0{org_filter}
                            GROUP BY m.brand_name ORDER BY units DESC LIMIT 8""", p)
    cf_filter = "" if inspector else " WHERE u.org_id = %s"
    counterfeit = query(f"""SELECT c.alert_type, COUNT(*) AS alerts FROM COUNTERFEIT_ALERT c
                            LEFT JOIN USER_ACCOUNT u ON u.user_id = c.raised_by{cf_filter}
                            GROUP BY c.alert_type""", p)
    redis = query("""SELECT rd.status, COUNT(*) AS n, SUM(rd.quantity_matched) AS units FROM REDISTRIBUTION rd
                     JOIN DONATION_LISTING l ON l.listing_id = rd.listing_id JOIN STOCK s ON s.stock_id = l.stock_id
                     JOIN DONATION_REQUEST dr ON dr.request_id = rd.request_id
                     WHERE %s OR %s IN (s.org_id, dr.requesting_org_id) GROUP BY rd.status""",
                  (inspector, u["org_id"] or 0))
    transfers_30d = query(f"""SELECT DATE(t.transfer_time) AS day, COUNT(*) AS transfers, SUM(t.quantity) AS units
                              FROM CUSTODY_TRANSFER t
                              WHERE t.transfer_time >= CURDATE() - INTERVAL 90 DAY
                              {'' if inspector else 'AND %s IN (t.from_org_id, t.to_org_id)'}
                              GROUP BY DATE(t.transfer_time) ORDER BY day""", () if inspector else (u["org_id"],))
    scans = list(mongo().scan_logs.aggregate([
        {"$match": {} if inspector else {"org_id": u["org_id"]}},
        {"$group": {"_id": "$result", "scans": {"$sum": 1}}}, {"$sort": {"scans": -1}}]))
    open_alerts = query(f"""SELECT COUNT(DISTINCT ea.stock_id) AS n FROM EXPIRY_ALERT ea JOIN STOCK s ON s.stock_id = ea.stock_id
                            WHERE ea.status IN ('OPEN','ACKNOWLEDGED'){org_filter}""", p, one=True)["n"]
    pending_orgs = query("""SELECT COUNT(*) AS n FROM ORGANIZATIONS WHERE verification_status = 'PENDING'
                            AND licence_no IS NOT NULL AND latitude IS NOT NULL""", one=True)["n"]
    return jsonify(kpi=kpi, expiry_buckets=expiry_buckets, by_medicine=by_medicine, counterfeit=counterfeit,
                   redistribution=redis, transfers_30d=transfers_30d, scans=scans, open_expiry_alerts=open_alerts,
                   pending_orgs=pending_orgs if inspector else None)
