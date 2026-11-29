"""Batch registration (MySQL + blockchain), listing, provenance, QR codes and recall."""
import io
from datetime import date

import qrcode
from flask import Blueprint, g, jsonify, request, send_file

import chain
from db import execute, query, transaction
from security import batch_hash, inspector_only, login_required
from validation import RE_BATCH_NO, V

bp = Blueprint("batches", __name__, url_prefix="/api/batches")


@bp.get("")
@login_required(verified=False)
def list_batches():
    u = g.user
    base = """SELECT v.*, b.batch_hash, b.reg_tx_hash, b.registered_at, o.org_name AS manufacturer
              FROM v_batch_status v JOIN BATCH b ON b.batch_id = v.batch_id
              JOIN MEDICINE m ON m.medicine_id = b.medicine_id JOIN ORGANIZATIONS o ON o.org_id = m.org_id"""
    if u["role"] == "INSPECTOR":
        rows = query(base + " ORDER BY b.registered_at DESC")
    elif u["org_type"] == "MANUFACTURER":
        rows = query(base + " WHERE m.org_id = %s ORDER BY b.registered_at DESC", (u["org_id"],))
    else:
        rows = query(base + """ WHERE b.batch_id IN (SELECT batch_id FROM STOCK WHERE org_id = %s)
                               ORDER BY b.registered_at DESC""", (u["org_id"],))
    return jsonify(rows)


@bp.post("")
@login_required(org_types=["MANUFACTURER"])
def register_batch():
    d = request.get_json(silent=True) or {}
    v = V(d).int("medicine_id", min_val=1).str("batch_no", pattern=RE_BATCH_NO, upper=True,
                                                 msg="4-40 chars: A-Z, 0-9 and '-'")
    v.date("mfg_date").date("expiry_date").int("quantity_produced", min_val=1, max_val=10_000_000)
    data = v.done()
    v = V({})
    v.check(data["mfg_date"] <= date.today(), "mfg_date", "Manufacturing date cannot be in the future")
    v.check(data["expiry_date"] > data["mfg_date"], "expiry_date", "Expiry must be after manufacturing date")
    v.check(data["expiry_date"] > date.today(), "expiry_date", "Cannot register an already-expired batch")
    v.done()
    med = query("SELECT medicine_id FROM MEDICINE WHERE medicine_id = %s AND org_id = %s",
                (data["medicine_id"], g.user["org_id"]), one=True)
    if not med:
        return jsonify(error="Medicine not found for your organisation", fields={"medicine_id": "Invalid"}), 404
    if query("SELECT 1 FROM BATCH WHERE batch_no = %s", (data["batch_no"],), one=True):
        return jsonify(error="Duplicate batch number rejected", fields={"batch_no": "Already registered"}), 409

    h = batch_hash(data["batch_no"], data["medicine_id"], data["mfg_date"], data["expiry_date"], data["quantity_produced"])
    with transaction() as cur:
        # 1) blockchain first: the contract itself rejects duplicates (DUPLICATE_BATCH)
        tx = chain.register_batch(g.user["org_wallet"], data["batch_no"], h, data["quantity_produced"])
        # 2) relational record + initial stock at the manufacturer (audited by trigger)
        cur.execute("""INSERT INTO BATCH (medicine_id, batch_no, mfg_date, expiry_date, quantity_produced,
                                          batch_hash, reg_tx_hash, registered_by)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (data["medicine_id"], data["batch_no"], data["mfg_date"], data["expiry_date"],
                     data["quantity_produced"], h, tx, g.user["user_id"]))
        batch_id = cur.lastrowid
        cur.execute("INSERT INTO STOCK (batch_id, org_id, quantity_available) VALUES (%s,%s,%s)",
                    (batch_id, g.user["org_id"], data["quantity_produced"]))
    return jsonify(batch_id=batch_id, batch_no=data["batch_no"], batch_hash=h, reg_tx_hash=tx), 201


@bp.get("/<batch_no>")
def batch_detail(batch_no):
    """Public provenance page data: batch, holders and the full custody timeline."""
    b = query("""SELECT v.*, b.batch_hash, b.reg_tx_hash, b.registered_at, o.org_name AS manufacturer,
                        o.org_id AS manufacturer_id, m.strength, m.dosage_form, m.atc_code
                 FROM v_batch_status v JOIN BATCH b ON b.batch_id = v.batch_id
                 JOIN MEDICINE m ON m.medicine_id = b.medicine_id JOIN ORGANIZATIONS o ON o.org_id = m.org_id
                 WHERE v.batch_no = %s""", (batch_no,), one=True)
    if not b:
        return jsonify(error="Batch not found"), 404
    timeline = query("""SELECT t.transfer_id, t.transfer_time, t.quantity, t.tx_hash, t.status,
                               fo.org_name AS from_org, fo.org_type AS from_type,
                               tg.org_name AS to_org, tg.org_type AS to_type
                        FROM CUSTODY_TRANSFER t
                        JOIN ORGANIZATIONS fo ON fo.org_id = t.from_org_id
                        JOIN ORGANIZATIONS tg ON tg.org_id = t.to_org_id
                        WHERE t.batch_id = %s ORDER BY t.transfer_time, t.transfer_id""", (b["batch_id"],))
    holders = query("""SELECT org_name, org_type, quantity_available FROM v_current_holdings
                       WHERE batch_id = %s ORDER BY quantity_available DESC""", (b["batch_id"],))
    return jsonify(batch=b, timeline=timeline, holders=holders)


@bp.get("/<batch_no>/chain")
def batch_chain(batch_no):
    """Raw on-chain view (registration + CustodyTransferred events) for transparency."""
    try:
        return jsonify(record=chain.get_batch(batch_no), events=chain.custody_events(batch_no))
    except chain.ChainError as e:
        return jsonify(error=str(e)), 503


@bp.get("/<batch_no>/qr.png")
def batch_qr(batch_no):
    if not query("SELECT 1 FROM BATCH WHERE batch_no = %s", (batch_no,), one=True):
        return jsonify(error="Batch not found"), 404
    img = qrcode.make(f"MEDITRACE:{batch_no}", box_size=8, border=2)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return send_file(buf, mimetype="image/png", download_name=f"{batch_no}.png")


@bp.post("/<batch_no>/recall")
@inspector_only
def recall(batch_no):
    n = execute("UPDATE BATCH SET status = 'RECALLED' WHERE batch_no = %s", (batch_no,))
    return jsonify(batch_no=batch_no, status="RECALLED")
