"""Organisations, schedules and medicines."""
from flask import Blueprint, g, jsonify, request

from db import execute, mongo, query
from security import inspector_only, login_required
from services import sync_org_geo
from validation import RE_ATC, V

bp = Blueprint("catalog", __name__, url_prefix="/api")


# Review queue order for inspectors: 1 = details submitted and waiting (oldest first),
# 2 = signed up but details missing, 3 = rejected, 4 = verified.
ORG_PRIORITY_SQL = """CASE
    WHEN verification_status = 'PENDING' AND licence_no IS NOT NULL AND latitude IS NOT NULL THEN 1
    WHEN verification_status = 'PENDING' THEN 2
    WHEN verification_status = 'REJECTED' THEN 3
    ELSE 4 END"""


@bp.get("/orgs")
@login_required(verified=False)
def orgs():
    org_type = request.args.get("type")
    sql = f"""SELECT org_id, org_name, org_type, licence_no, verification_status, wallet_address, address, city, state,
                    contact_email, latitude, longitude, created_at, details_submitted_at, reviewed_at, review_note,
                    (licence_no IS NOT NULL AND latitude IS NOT NULL) AS details_complete,
                    {ORG_PRIORITY_SQL} AS priority,
                    TIMESTAMPDIFF(HOUR, COALESCE(details_submitted_at, created_at), NOW()) AS waiting_hours
             FROM ORGANIZATIONS"""
    params = ()
    if org_type:
        sql += " WHERE org_type = %s"
        params = (org_type,)
    sql += " ORDER BY priority, COALESCE(details_submitted_at, created_at) ASC, org_name"
    rows = query(sql, params)
    queue = 0
    for r in rows:   # position in the review queue (1 = review first)
        if r["priority"] == 1:
            queue += 1
            r["queue_position"] = queue
    return jsonify(rows)


@bp.get("/orgs/review-summary")
@inspector_only
def review_summary():
    """For the inspector's notification bell: organisations waiting for a decision."""
    waiting = query("""SELECT org_id, org_name, org_type, city, details_submitted_at,
                              TIMESTAMPDIFF(HOUR, details_submitted_at, NOW()) AS waiting_hours
                       FROM ORGANIZATIONS
                       WHERE verification_status = 'PENDING' AND licence_no IS NOT NULL AND latitude IS NOT NULL
                       ORDER BY details_submitted_at ASC""")
    incomplete = query("""SELECT COUNT(*) AS n FROM ORGANIZATIONS
                          WHERE verification_status = 'PENDING' AND (licence_no IS NULL OR latitude IS NULL)""", one=True)["n"]
    return jsonify(waiting=waiting, ready=len(waiting), incomplete=incomplete,
                   latest_submitted_at=max((w["details_submitted_at"] for w in waiting if w["details_submitted_at"]), default=None))


@bp.get("/orgs/map")
def org_map():
    """Public map data straight from MongoDB (organization_geo)."""
    docs = list(mongo().organization_geo.find({"verification_status": "VERIFIED"}, {"_id": 0}))
    return jsonify(docs)


@bp.post("/orgs/<int:org_id>/verification")
@inspector_only
def verify_org(org_id):
    body = request.get_json(silent=True) or {}
    status = body.get("status")
    note = (body.get("note") or "").strip()[:255] or None
    if status not in ("VERIFIED", "REJECTED", "PENDING"):
        return jsonify(error="status must be VERIFIED, REJECTED or PENDING"), 400
    org = query("SELECT * FROM ORGANIZATIONS WHERE org_id = %s", (org_id,), one=True)
    if not org:
        return jsonify(error="Organisation not found"), 404
    if status == "VERIFIED" and (org["licence_no"] is None or org["latitude"] is None):
        return jsonify(error="This organisation has not submitted its licence and location details yet"), 409
    if status == "REJECTED" and not note:
        return jsonify(error="Give a reason so the organisation knows what to fix", fields={"note": "Required"}), 400
    execute("""UPDATE ORGANIZATIONS SET verification_status = %s, review_note = %s,
                      reviewed_at = IF(%s = 'PENDING', reviewed_at, NOW()) WHERE org_id = %s""",
            (status, note, status, org_id))
    org["verification_status"] = status
    sync_org_geo(org)
    return jsonify(org_id=org_id, verification_status=status)


@bp.get("/schedules")
def schedules():
    return jsonify(query("SELECT * FROM SCHEDULE_RULE ORDER BY donation_allowed DESC, schedule_code"))


@bp.get("/medicines")
@login_required(verified=False)
def medicines():
    sql = """SELECT m.*, o.org_name AS manufacturer, r.donation_allowed, r.min_shelf_life_days,
                    (SELECT COUNT(*) FROM BATCH b WHERE b.medicine_id = m.medicine_id) AS batch_count
             FROM MEDICINE m JOIN ORGANIZATIONS o ON o.org_id = m.org_id
             JOIN SCHEDULE_RULE r ON r.schedule_code = m.schedule_code"""
    if request.args.get("mine") and g.user["org_type"] == "MANUFACTURER":
        return jsonify(query(sql + " WHERE m.org_id = %s ORDER BY m.brand_name", (g.user["org_id"],)))
    return jsonify(query(sql + " ORDER BY m.brand_name"))


@bp.post("/medicines")
@login_required(org_types=["MANUFACTURER"])
def add_medicine():
    d = request.get_json(silent=True) or {}
    codes = [r["schedule_code"] for r in query("SELECT schedule_code FROM SCHEDULE_RULE")]
    v = V(d).str("brand_name", min_len=2, max_len=100).str("generic_name", min_len=2, max_len=100)
    v.str("strength", required=False, max_len=30).choice("dosage_form", ["Tablet", "Capsule", "Syrup", "Injection", "Ointment", "Drops", "Inhaler", "Powder"])
    v.choice("schedule_code", codes)
    v.str("atc_code", required=False, pattern=RE_ATC, upper=True, msg="ATC code format e.g. N02BE01")
    data = v.done()
    if query("""SELECT 1 FROM MEDICINE WHERE org_id=%s AND brand_name=%s AND strength <=> %s AND dosage_form=%s""",
             (g.user["org_id"], data["brand_name"], data["strength"], data["dosage_form"]), one=True):
        return jsonify(error="This medicine is already registered", fields={"brand_name": "Duplicate"}), 409
    mid = execute("""INSERT INTO MEDICINE (org_id, schedule_code, brand_name, generic_name, strength, dosage_form, atc_code)
                     VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                  (g.user["org_id"], data["schedule_code"], data["brand_name"], data["generic_name"],
                   data["strength"], data["dosage_form"], data["atc_code"]))
    return jsonify(medicine_id=mid), 201
