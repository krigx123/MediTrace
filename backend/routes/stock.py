"""Stock, custody transfers and the stock audit trail."""
from flask import Blueprint, g, jsonify, request

from db import query, transaction
from security import login_required
from services import transfer
from validation import RE_BATCH_NO, V

bp = Blueprint("stock", __name__, url_prefix="/api")


@bp.get("/stock")
@login_required(verified=False)
def my_stock():
    if g.user["role"] == "INSPECTOR":
        return jsonify(query("SELECT * FROM v_current_holdings ORDER BY days_to_expiry"))
    return jsonify(query("""SELECT h.*, m.schedule_code, r.donation_allowed, r.min_shelf_life_days,
                                   (SELECT COALESCE(SUM(l.quantity_offered),0) FROM DONATION_LISTING l
                                     WHERE l.stock_id = h.stock_id AND l.status IN ('OPEN','MATCHED')) AS listed_qty
                            FROM v_current_holdings h
                            JOIN BATCH b ON b.batch_id = h.batch_id
                            JOIN MEDICINE m ON m.medicine_id = b.medicine_id
                            JOIN SCHEDULE_RULE r ON r.schedule_code = m.schedule_code
                            WHERE h.org_id = %s ORDER BY h.days_to_expiry""", (g.user["org_id"],)))


@bp.post("/transfers")
@login_required(org_types=["MANUFACTURER", "DISTRIBUTOR", "PHARMACY"])
def create_transfer():
    d = request.get_json(silent=True) or {}
    data = V(d).str("batch_no", pattern=RE_BATCH_NO, upper=True).int("to_org_id", min_val=1) \
               .int("quantity", min_val=1).done()
    result = transfer(data["batch_no"], g.user["org_id"], data["to_org_id"], data["quantity"])
    return jsonify(result), 201


@bp.get("/transfers")
@login_required(verified=False)
def list_transfers():
    sql = """SELECT t.transfer_id, t.transfer_time, b.batch_no, m.brand_name, t.quantity, t.tx_hash, t.status,
                    fo.org_name AS from_org, tg.org_name AS to_org,
                    CASE WHEN t.from_org_id = %s THEN 'OUT' ELSE 'IN' END AS direction
             FROM CUSTODY_TRANSFER t
             JOIN BATCH b ON b.batch_id = t.batch_id JOIN MEDICINE m ON m.medicine_id = b.medicine_id
             JOIN ORGANIZATIONS fo ON fo.org_id = t.from_org_id JOIN ORGANIZATIONS tg ON tg.org_id = t.to_org_id"""
    if g.user["role"] == "INSPECTOR":
        return jsonify(query(sql + " ORDER BY t.transfer_time DESC LIMIT 200", (0,)))
    oid = g.user["org_id"]
    return jsonify(query(sql + " WHERE %s IN (t.from_org_id, t.to_org_id) ORDER BY t.transfer_time DESC LIMIT 200", (oid, oid)))


@bp.get("/audit")
@login_required(verified=False)
def audit():
    sql = """SELECT a.audit_id, a.changed_at, a.change_type, a.old_quantity, a.new_quantity,
                    a.new_quantity - COALESCE(a.old_quantity, 0) AS quantity_change,
                    b.batch_no, o.org_name, u.username AS changed_by
             FROM STOCK_AUDIT a JOIN STOCK s ON s.stock_id = a.stock_id
             JOIN BATCH b ON b.batch_id = s.batch_id JOIN ORGANIZATIONS o ON o.org_id = s.org_id
             LEFT JOIN USER_ACCOUNT u ON u.user_id = a.changed_by"""
    if g.user["role"] == "INSPECTOR":
        return jsonify(query(sql + " ORDER BY a.audit_id DESC LIMIT 300"))
    return jsonify(query(sql + " WHERE s.org_id = %s ORDER BY a.audit_id DESC LIMIT 300", (g.user["org_id"],)))


@bp.post("/stock/<int:stock_id>/dispense")
@login_required(org_types=["PHARMACY", "NGO_CLINIC"])
def dispense(stock_id):
    """Records units sold / dispensed to patients (stock decrease is audited by trigger)."""
    data = V(request.get_json(silent=True) or {}).int("quantity", min_val=1).done()
    with transaction() as cur:
        cur.execute("""SELECT s.quantity_available, b.expiry_date < CURDATE() AS expired, b.status
                       FROM STOCK s JOIN BATCH b ON b.batch_id = s.batch_id
                       WHERE s.stock_id = %s AND s.org_id = %s FOR UPDATE""", (stock_id, g.user["org_id"]))
        row = cur.fetchone()
        if not row:
            return jsonify(error="Stock line not found"), 404
        if row["expired"] or row["status"] == "RECALLED":
            return jsonify(error="Expired or recalled stock must not be dispensed"), 422
        if row["quantity_available"] < data["quantity"]:
            return jsonify(error=f"Only {row['quantity_available']} units available"), 400
        cur.execute("UPDATE STOCK SET quantity_available = quantity_available - %s WHERE stock_id = %s",
                    (data["quantity"], stock_id))
    return jsonify(stock_id=stock_id, dispensed=data["quantity"])
