"""Near-expiry redistribution: listings, NGO requests, geo-ranked matching, shipping and receipt."""
from flask import Blueprint, g, jsonify, request

from db import execute, get_db, query, transaction
from security import login_required
from services import BusinessError, org_point, rank_orgs_by_distance, transfer
from validation import V

bp = Blueprint("donations", __name__, url_prefix="/api/donations")


# ---------------- listings (pharmacies / distributors) ----------------
@bp.get("/listings")
@login_required(verified=False)
def listings():
    if g.user["role"] == "INSPECTOR" or g.user["org_type"] == "NGO_CLINIC":
        return jsonify(query("SELECT * FROM v_donatable_listings ORDER BY days_to_expiry"))
    return jsonify(query("""SELECT l.*, b.batch_no, m.brand_name, DATEDIFF(b.expiry_date, CURDATE()) AS days_to_expiry,
                                   (SELECT COALESCE(SUM(quantity_matched),0) FROM REDISTRIBUTION rd
                                     WHERE rd.listing_id = l.listing_id AND rd.status <> 'CANCELLED') AS matched_qty
                            FROM DONATION_LISTING l JOIN STOCK s ON s.stock_id = l.stock_id
                            JOIN BATCH b ON b.batch_id = s.batch_id JOIN MEDICINE m ON m.medicine_id = b.medicine_id
                            WHERE s.org_id = %s ORDER BY l.listed_on DESC""", (g.user["org_id"],)))


@bp.post("/listings")
@login_required(org_types=["PHARMACY", "DISTRIBUTOR"])
def create_listing():
    d = request.get_json(silent=True) or {}
    data = V(d).int("stock_id", min_val=1).int("quantity_offered", min_val=1).done()
    s = query("""SELECT s.stock_id, s.quantity_available, r.donation_allowed, r.min_shelf_life_days, m.schedule_code,
                        DATEDIFF(b.expiry_date, CURDATE()) AS days_left, b.status,
                        (SELECT COALESCE(SUM(quantity_offered),0) FROM DONATION_LISTING l
                          WHERE l.stock_id = s.stock_id AND l.status IN ('OPEN','MATCHED')) AS already_listed
                 FROM STOCK s JOIN BATCH b ON b.batch_id = s.batch_id JOIN MEDICINE m ON m.medicine_id = b.medicine_id
                 JOIN SCHEDULE_RULE r ON r.schedule_code = m.schedule_code
                 WHERE s.stock_id = %s AND s.org_id = %s""", (data["stock_id"], g.user["org_id"]), one=True)
    if not s:
        return jsonify(error="Stock line not found in your inventory"), 404
    if not s["donation_allowed"]:
        return jsonify(error=f"Donation blocked: Schedule {s['schedule_code']} medicines cannot be donated"), 422
    if s["days_left"] < s["min_shelf_life_days"]:
        return jsonify(error=f"Donation blocked: only {s['days_left']} days of shelf life left "
                             f"(minimum {s['min_shelf_life_days']})"), 422
    if s["status"] != "ACTIVE":
        return jsonify(error="Recalled batches cannot be donated"), 422
    free = s["quantity_available"] - s["already_listed"]
    if data["quantity_offered"] > free:
        return jsonify(error=f"Only {free} units can still be listed", fields={"quantity_offered": f"Max {free}"}), 400
    lid = execute("INSERT INTO DONATION_LISTING (stock_id, quantity_offered) VALUES (%s,%s)",
                  (data["stock_id"], data["quantity_offered"]))
    execute("UPDATE EXPIRY_ALERT SET status = 'LISTED' WHERE stock_id = %s AND status IN ('OPEN','ACKNOWLEDGED')",
            (data["stock_id"],))
    return jsonify(listing_id=lid), 201


@bp.post("/listings/<int:listing_id>/cancel")
@login_required
def cancel_listing(listing_id):
    execute("""UPDATE DONATION_LISTING l JOIN STOCK s ON s.stock_id = l.stock_id SET l.status = 'CANCELLED'
               WHERE l.listing_id = %s AND s.org_id = %s AND l.status = 'OPEN'""", (listing_id, g.user["org_id"]))
    return jsonify(listing_id=listing_id, status="CANCELLED")


# ---------------- requests (NGOs / clinics) ----------------
@bp.get("/requests")
@login_required(verified=False)
def requests_():
    sql = """SELECT dr.*, m.brand_name, m.generic_name, o.org_name AS ngo_name,
                    (SELECT COALESCE(SUM(quantity_matched),0) FROM REDISTRIBUTION rd
                      WHERE rd.request_id = dr.request_id AND rd.status <> 'CANCELLED') AS matched_qty
             FROM DONATION_REQUEST dr JOIN MEDICINE m ON m.medicine_id = dr.medicine_id
             JOIN ORGANIZATIONS o ON o.org_id = dr.requesting_org_id"""
    if g.user["org_type"] == "NGO_CLINIC":
        return jsonify(query(sql + " WHERE dr.requesting_org_id = %s ORDER BY dr.requested_on DESC", (g.user["org_id"],)))
    return jsonify(query(sql + " WHERE dr.status IN ('OPEN','PARTIAL') ORDER BY dr.requested_on DESC"))


@bp.post("/requests")
@login_required(org_types=["NGO_CLINIC"])
def create_request():
    d = request.get_json(silent=True) or {}
    data = V(d).int("medicine_id", min_val=1).int("quantity_needed", min_val=1, max_val=100000).done()
    m = query("""SELECT m.brand_name, r.donation_allowed, m.schedule_code FROM MEDICINE m
                 JOIN SCHEDULE_RULE r ON r.schedule_code = m.schedule_code WHERE m.medicine_id = %s""",
              (data["medicine_id"],), one=True)
    if not m:
        return jsonify(error="Unknown medicine"), 404
    if not m["donation_allowed"]:
        return jsonify(error=f"Schedule {m['schedule_code']} medicines cannot be requested through donation"), 422
    rid = execute("INSERT INTO DONATION_REQUEST (requesting_org_id, medicine_id, quantity_needed) VALUES (%s,%s,%s)",
                  (g.user["org_id"], data["medicine_id"], data["quantity_needed"]))
    return jsonify(request_id=rid), 201


def _candidates(req):
    rows = query("""SELECT v.*, v.quantity_offered - COALESCE((SELECT SUM(quantity_matched) FROM REDISTRIBUTION rd
                          WHERE rd.listing_id = v.listing_id AND rd.status <> 'CANCELLED'), 0) AS remaining
                    FROM v_donatable_listings v WHERE v.medicine_id = %s""", (req["medicine_id"],))
    rows = [r for r in rows if r["remaining"] > 0 and r["donor_org_id"] != req["requesting_org_id"]]
    dist = rank_orgs_by_distance(org_point(req["requesting_org_id"]), {r["donor_org_id"] for r in rows})
    for r in rows:
        r["distance_km"] = dist.get(r["donor_org_id"])
    # nearest first, then soonest expiry (use it before it is wasted)
    rows.sort(key=lambda r: (r["distance_km"] if r["distance_km"] is not None else 1e9, r["days_to_expiry"]))
    return rows


def _get_request(request_id):
    req = query("SELECT * FROM DONATION_REQUEST WHERE request_id = %s", (request_id,), one=True)
    if not req:
        raise BusinessError("Request not found", 404)
    return req


@bp.get("/requests/<int:request_id>/candidates")
@login_required
def candidates(request_id):
    return jsonify(_candidates(_get_request(request_id)))


def _match(listing_id, request_id, qty, distance):
    with transaction() as cur:
        cur.callproc("sp_match_redistribution", (listing_id, request_id, qty, distance, 0))
        cur.execute("SELECT @_sp_match_redistribution_4 AS id")
        return cur.fetchone()["id"]


@bp.post("/match")
@login_required(org_types=["NGO_CLINIC"], inspector=True)
def match():
    d = request.get_json(silent=True) or {}
    data = V(d).int("listing_id", min_val=1).int("request_id", min_val=1).int("quantity", min_val=1).done()
    req = _get_request(data["request_id"])
    if g.user["role"] != "INSPECTOR" and req["requesting_org_id"] != g.user["org_id"]:
        return jsonify(error="Not your request"), 403
    cand = next((c for c in _candidates(req) if c["listing_id"] == data["listing_id"]), None)
    rid = _match(data["listing_id"], data["request_id"], data["quantity"], cand["distance_km"] if cand else None)
    return jsonify(redistribution_id=rid), 201


@bp.post("/auto-match")
@login_required(org_types=["NGO_CLINIC"], inspector=True)
def auto_match():
    """Greedy automatic matching: each open request takes the nearest safe listings first."""
    where = "" if g.user["role"] == "INSPECTOR" else " AND requesting_org_id = %s"
    params = () if g.user["role"] == "INSPECTOR" else (g.user["org_id"],)
    reqs = query("SELECT * FROM DONATION_REQUEST WHERE status IN ('OPEN','PARTIAL')" + where + " ORDER BY requested_on", params)
    made = []
    for req in reqs:
        need = req["quantity_needed"] - query("""SELECT COALESCE(SUM(quantity_matched),0) AS q FROM REDISTRIBUTION
                                                 WHERE request_id = %s AND status <> 'CANCELLED'""",
                                              (req["request_id"],), one=True)["q"]
        for c in _candidates(req):
            if need <= 0:
                break
            qty = min(need, c["remaining"])
            try:
                rid = _match(c["listing_id"], req["request_id"], qty, c["distance_km"])
            except Exception as e:  # a rule fired inside the procedure: skip this listing
                continue
            made.append({"redistribution_id": rid, "request_id": req["request_id"], "listing_id": c["listing_id"],
                         "quantity": qty, "donor": c["donor_name"], "distance_km": c["distance_km"]})
            need -= qty
    return jsonify(matches=made)


# ---------------- redistribution lifecycle ----------------
@bp.get("/redistributions")
@login_required(verified=False)
def redistributions():
    sql = """SELECT rd.*, b.batch_no, m.brand_name, donor.org_name AS donor_name, donor.org_id AS donor_org_id,
                    ngo.org_name AS ngo_name, ngo.org_id AS ngo_org_id, t.tx_hash
             FROM REDISTRIBUTION rd
             JOIN DONATION_LISTING l ON l.listing_id = rd.listing_id JOIN STOCK s ON s.stock_id = l.stock_id
             JOIN BATCH b ON b.batch_id = s.batch_id JOIN MEDICINE m ON m.medicine_id = b.medicine_id
             JOIN ORGANIZATIONS donor ON donor.org_id = s.org_id
             JOIN DONATION_REQUEST dr ON dr.request_id = rd.request_id
             JOIN ORGANIZATIONS ngo ON ngo.org_id = dr.requesting_org_id
             LEFT JOIN CUSTODY_TRANSFER t ON t.transfer_id = rd.transfer_id"""
    if g.user["role"] == "INSPECTOR":
        return jsonify(query(sql + " ORDER BY rd.matched_on DESC"))
    oid = g.user["org_id"]
    return jsonify(query(sql + " WHERE %s IN (s.org_id, dr.requesting_org_id) ORDER BY rd.matched_on DESC", (oid,)))


@bp.post("/redistributions/<int:rid>/ship")
@login_required(org_types=["PHARMACY", "DISTRIBUTOR"])
def ship(rid):
    r = query("""SELECT rd.*, s.org_id AS donor_org_id, dr.requesting_org_id, b.batch_no
                 FROM REDISTRIBUTION rd JOIN DONATION_LISTING l ON l.listing_id = rd.listing_id
                 JOIN STOCK s ON s.stock_id = l.stock_id JOIN BATCH b ON b.batch_id = s.batch_id
                 JOIN DONATION_REQUEST dr ON dr.request_id = rd.request_id WHERE rd.redistribution_id = %s""", (rid,), one=True)
    if not r or r["donor_org_id"] != g.user["org_id"]:
        return jsonify(error="Redistribution not found"), 404
    if r["status"] != "MATCHED":
        return jsonify(error="Already shipped or closed"), 409
    t = transfer(r["batch_no"], r["donor_org_id"], r["requesting_org_id"], r["quantity_matched"])
    execute("UPDATE REDISTRIBUTION SET status = 'IN_TRANSIT', transfer_id = %s WHERE redistribution_id = %s",
            (t["transfer_id"], rid))
    return jsonify(t)


@bp.post("/redistributions/<int:rid>/receive")
@login_required(org_types=["NGO_CLINIC"])
def receive(rid):
    r = query("""SELECT rd.*, dr.requesting_org_id FROM REDISTRIBUTION rd JOIN DONATION_REQUEST dr
                 ON dr.request_id = rd.request_id WHERE rd.redistribution_id = %s""", (rid,), one=True)
    if not r or r["requesting_org_id"] != g.user["org_id"]:
        return jsonify(error="Redistribution not found"), 404
    if r["status"] != "IN_TRANSIT":
        return jsonify(error="Only in-transit donations can be received"), 409
    execute("UPDATE REDISTRIBUTION SET status = 'DELIVERED' WHERE redistribution_id = %s", (rid,))
    # close the listing / request once everything matched has been delivered
    execute("""UPDATE DONATION_LISTING l SET l.status = 'CLOSED' WHERE l.listing_id = %s AND l.status = 'MATCHED'
               AND NOT EXISTS (SELECT 1 FROM REDISTRIBUTION x WHERE x.listing_id = l.listing_id
                               AND x.status IN ('MATCHED','IN_TRANSIT'))""", (r["listing_id"],))
    execute("""UPDATE DONATION_REQUEST q SET q.status = 'CLOSED' WHERE q.request_id = %s AND q.status = 'MATCHED'
               AND NOT EXISTS (SELECT 1 FROM REDISTRIBUTION x WHERE x.request_id = q.request_id
                               AND x.status IN ('MATCHED','IN_TRANSIT'))""", (r["request_id"],))
    return jsonify(redistribution_id=rid, status="DELIVERED")
