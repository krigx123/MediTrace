"""Batch verification: DB hash vs on-chain hash, scan logging (MongoDB) and counterfeit alerts."""
from datetime import datetime, timezone

from flask import Blueprint, g, jsonify, request

import chain
from db import execute, mongo, query
from security import batch_hash, login_required, optional_user

bp = Blueprint("verify", __name__, url_prefix="/api")


def _clean_code(raw):
    code = (raw or "").strip()
    if code.upper().startswith("MEDITRACE:"):
        code = code[10:]
    if "/verify/" in code:                       # QR may hold a full URL
        code = code.rsplit("/verify/", 1)[1]
    return code.strip().upper()[:80]


@bp.post("/verify")
def verify():
    user = optional_user()
    code = _clean_code((request.get_json(silent=True) or {}).get("code"))
    if not code:
        return jsonify(error="Scan or type a batch code"), 400

    b = query("""SELECT b.*, m.brand_name, m.generic_name, m.strength, m.dosage_form, o.org_name AS manufacturer
                 FROM BATCH b JOIN MEDICINE m ON m.medicine_id = b.medicine_id
                 JOIN ORGANIZATIONS o ON o.org_id = m.org_id WHERE b.batch_no = %s""", (code,), one=True)
    try:
        onchain = chain.get_batch(code)
    except chain.ChainError as e:
        return jsonify(error="Verification unavailable: " + str(e)), 503

    reasons, result, db_hash, recomputed = [], "GENUINE", None, None
    if not b and not onchain:
        result = "UNKNOWN"
        reasons.append("This batch code is not registered in MediTrace or on the blockchain.")
    elif not b and onchain:
        result = "TAMPERED"
        reasons.append("Batch exists on-chain but its database record is missing.")
    else:
        db_hash = b["batch_hash"]
        recomputed = batch_hash(b["batch_no"], b["medicine_id"], b["mfg_date"], b["expiry_date"], b["quantity_produced"])
        if not onchain:
            result = "TAMPERED"
            reasons.append("Database record has no matching on-chain registration.")
        elif recomputed != onchain["batch_hash"] or db_hash != onchain["batch_hash"]:
            result = "TAMPERED"
            reasons.append("Batch details in the database no longer match the fingerprint stored on the blockchain "
                           "(e.g. expiry date, quantity or medicine was altered).")
        elif user and user["role"] != "INSPECTOR" and user["org_type"] in ("PHARMACY", "DISTRIBUTOR", "NGO_CLINIC"):
            held = query("SELECT 1 FROM STOCK WHERE batch_id = %s AND org_id = %s", (b["batch_id"], user["org_id"]), one=True)
            if not held:
                result = "DUPLICATE"
                reasons.append("Genuine code, but it was never transferred to your organisation: "
                               "this pack probably carries a cloned / duplicated label.")

    scan = {
        "batch_no": code, "user_id": user["user_id"] if user else None,
        "org_id": user["org_id"] if user else None, "result": result,
        "db_hash": db_hash, "recomputed_hash": recomputed,
        "chain_hash": onchain["batch_hash"] if onchain else None,
        "scanned_at": datetime.now(timezone.utc),
        "device_info": request.headers.get("User-Agent", "")[:200],
        "channel": (request.get_json(silent=True) or {}).get("channel", "manual"),
    }
    mongo().scan_logs.insert_one(scan)

    alert_id = None
    if result != "GENUINE":
        alert_type = {"TAMPERED": "TAMPERING", "DUPLICATE": "DUPLICATE", "UNKNOWN": "UNKNOWN"}[result]
        alert_id = execute("""INSERT INTO COUNTERFEIT_ALERT (batch_id, scanned_code, alert_type, raised_by)
                              VALUES (%s,%s,%s,%s)""",
                           (b["batch_id"] if b else None, code, alert_type, user["user_id"] if user else None))

    response = {"code": code, "result": result, "reasons": reasons, "alert_id": alert_id,
                "db_hash": db_hash, "recomputed_hash": recomputed,
                "chain_hash": onchain["batch_hash"] if onchain else None}
    if b and result != "UNKNOWN":
        status = query("SELECT days_to_expiry, expiry_status FROM v_batch_status WHERE batch_id = %s", (b["batch_id"],), one=True)
        holders = query("SELECT org_name, org_type, quantity_available FROM v_current_holdings WHERE batch_id = %s",
                        (b["batch_id"],))
        timeline = query("""SELECT t.transfer_time, fo.org_name AS from_org, tg.org_name AS to_org, t.quantity, t.tx_hash
                            FROM CUSTODY_TRANSFER t JOIN ORGANIZATIONS fo ON fo.org_id = t.from_org_id
                            JOIN ORGANIZATIONS tg ON tg.org_id = t.to_org_id
                            WHERE t.batch_id = %s ORDER BY t.transfer_time""", (b["batch_id"],))
        response.update(batch={k: b[k] for k in ("batch_no", "brand_name", "generic_name", "strength", "dosage_form",
                                                  "manufacturer", "mfg_date", "expiry_date", "quantity_produced",
                                                  "reg_tx_hash", "status")},
                        days_to_expiry=status["days_to_expiry"], expiry_status=status["expiry_status"],
                        holders=holders, timeline=timeline)
        if status["expiry_status"] in ("EXPIRED", "RECALLED"):
            response["warnings"] = [f"This batch is {status['expiry_status'].lower()} - do not dispense."]
    return jsonify(response)


@bp.get("/scans")
@login_required(verified=False)
def recent_scans():
    flt = {} if g.user["role"] == "INSPECTOR" else {"org_id": g.user["org_id"]}
    if request.args.get("suspicious"):
        flt["result"] = {"$in": ["TAMPERED", "DUPLICATE", "UNKNOWN"]}
    docs = list(mongo().scan_logs.find(flt, {"_id": 0, "device_info": 0}).sort("scanned_at", -1).limit(100))
    summary = list(mongo().scan_logs.aggregate([{"$match": flt}, {"$group": {"_id": "$result", "scans": {"$sum": 1}}},
                                                {"$sort": {"scans": -1}}]))
    return jsonify(scans=docs, summary=summary)
