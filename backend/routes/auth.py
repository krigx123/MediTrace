from flask import Blueprint, g, jsonify, request

import chain
from db import execute, query, transaction
from security import (check_password, clear_login_failures, hash_password, issue_token, login_locked,
                      login_required, record_login_failure)
from services import sync_org_geo
from validation import RE_EMAIL, RE_LICENCE, RE_USERNAME, V, password_strength

bp = Blueprint("auth", __name__, url_prefix="/api/auth")
ORG_TYPES = ["MANUFACTURER", "DISTRIBUTOR", "PHARMACY", "NGO_CLINIC"]


def next_wallet():
    """Assigns the next unused development custody wallet to a new organisation."""
    used = {r["wallet_address"].lower() for r in query("SELECT wallet_address FROM ORGANIZATIONS WHERE wallet_address IS NOT NULL")}
    for i in range(1, len(chain.accounts())):
        addr = chain.wallet_for_index(i)
        if addr.lower() not in used:
            return addr
    raise RuntimeError("No free development wallets left; increase CHAIN_ACCOUNTS")


@bp.post("/register")
def register():
    """Step 1 of onboarding: only the basics. Creates the organisation (PENDING) and its first ADMIN user,
    then signs the user in. Licence, address and location are asked afterwards (POST /verification)."""
    d = request.get_json(silent=True) or {}
    v = V(d)
    v.str("org_name", min_len=3, max_len=120)
    v.choice("org_type", ORG_TYPES)
    v.str("city", min_len=2, max_len=60)
    v.str("username", pattern=RE_USERNAME, min_len=3, max_len=40, msg="3-40 letters, digits, '_' or '.'")
    v.str("email", pattern=RE_EMAIL, msg="Enter a valid e-mail")
    pw_err = password_strength(d.get("password"))
    v.check(pw_err is None, "password", pw_err or "")
    data = v.done()
    if query("SELECT 1 FROM USER_ACCOUNT WHERE username = %s", (data["username"],), one=True):
        return jsonify(error="Username already in use", fields={"username": "Already in use"}), 409
    if query("SELECT 1 FROM USER_ACCOUNT WHERE email = %s", (data["email"],), one=True):
        return jsonify(error="E-mail already in use", fields={"email": "Already in use"}), 409

    wallet = next_wallet()
    with transaction() as cur:
        cur.execute("""INSERT INTO ORGANIZATIONS (org_name, org_type, wallet_address, city, contact_email)
                       VALUES (%s,%s,%s,%s,%s)""",
                    (data["org_name"], data["org_type"], wallet, data["city"], data["email"]))
        org_id = cur.lastrowid
        cur.execute("""INSERT INTO USER_ACCOUNT (org_id, username, email, password_hash, role)
                       VALUES (%s,%s,%s,%s,'ADMIN')""",
                    (org_id, data["username"], data["email"], hash_password(d["password"])))
        user_id = cur.lastrowid
    token = issue_token({"user_id": user_id, "role": "ADMIN", "org_id": org_id})
    return jsonify(message="Account created. Complete your verification details so an inspector can review them.",
                   org_id=org_id, wallet=wallet, token=token), 201


@bp.get("/verification")
@login_required(verified=False)
def get_verification():
    """Step 2: the organisation's verification details (what the inspector will review)."""
    if not g.user["org_id"]:
        return jsonify(error="Inspectors have no organisation"), 400
    org = query("""SELECT org_id, org_name, org_type, licence_no, verification_status, wallet_address, address, city,
                          state, contact_email, latitude, longitude, created_at, details_submitted_at, reviewed_at, review_note
                   FROM ORGANIZATIONS WHERE org_id = %s""", (g.user["org_id"],), one=True)
    return jsonify(org)


@bp.post("/verification")
@login_required(verified=False)
def submit_verification():
    """Step 2: licence / registration number, full address, contact and map location.
    Editable while PENDING or REJECTED; re-submitting after a rejection puts the org back in the queue."""
    if g.user["role"] != "ADMIN" or not g.user["org_id"]:
        return jsonify(error="Only the organisation's admin can submit verification details"), 403
    org = query("SELECT * FROM ORGANIZATIONS WHERE org_id = %s", (g.user["org_id"],), one=True)
    if org["verification_status"] == "VERIFIED":
        return jsonify(error="Already verified. Contact an inspector to change verified details."), 409
    d = request.get_json(silent=True) or {}
    v = V(d)
    v.str("licence_no", pattern=RE_LICENCE, upper=True, msg="5-40 chars: A-Z, 0-9, '/', '-'")
    v.str("address", min_len=5, max_len=255).str("city", min_len=2, max_len=60).str("state", min_len=2, max_len=60)
    v.str("contact_email", pattern=RE_EMAIL, msg="Enter a valid e-mail")
    v.float("latitude", min_val=-90, max_val=90).float("longitude", min_val=-180, max_val=180)
    data = v.done()
    if query("SELECT 1 FROM ORGANIZATIONS WHERE licence_no = %s AND org_id <> %s", (data["licence_no"], org["org_id"]), one=True):
        return jsonify(error="An organisation with this licence number already exists", fields={"licence_no": "Already registered"}), 409
    execute("""UPDATE ORGANIZATIONS SET licence_no=%s, address=%s, city=%s, state=%s, contact_email=%s,
                      latitude=%s, longitude=%s, verification_status='PENDING', details_submitted_at=NOW(),
                      review_note=NULL WHERE org_id=%s""",
            (data["licence_no"], data["address"], data["city"], data["state"], data["contact_email"],
             data["latitude"], data["longitude"], org["org_id"]))
    sync_org_geo(query("SELECT * FROM ORGANIZATIONS WHERE org_id = %s", (org["org_id"],), one=True))
    return jsonify(message="Details submitted. An inspector will verify your licence.")


@bp.post("/login")
def login():
    d = request.get_json(silent=True) or {}
    username = (d.get("username") or "").strip()
    key = f"{username.lower()}|{request.remote_addr}"
    if login_locked(key):
        return jsonify(error="Too many failed attempts. Try again in 5 minutes."), 429
    user = query("SELECT * FROM USER_ACCOUNT WHERE username = %s OR email = %s", (username, username), one=True)
    if not user or not check_password(d.get("password") or "", user["password_hash"]):
        record_login_failure(key)
        return jsonify(error="Invalid username or password"), 401
    if not user["is_active"]:
        return jsonify(error="Account disabled"), 403
    clear_login_failures(key)
    return jsonify(token=issue_token(user))


@bp.get("/me")
@login_required(verified=False)
def me():
    u = dict(g.user)
    return jsonify(u)


@bp.post("/users")
@login_required
def add_user():
    """An organisation ADMIN adds staff accounts to its own organisation."""
    if g.user["role"] != "ADMIN":
        return jsonify(error="Only organisation admins can add users"), 403
    d = request.get_json(silent=True) or {}
    v = V(d).str("username", pattern=RE_USERNAME, min_len=3, max_len=40).str("email", pattern=RE_EMAIL)
    v.choice("role", ["ADMIN", "STAFF"])
    pw_err = password_strength(d.get("password"))
    v.check(pw_err is None, "password", pw_err or "")
    data = v.done()
    uid = execute("INSERT INTO USER_ACCOUNT (org_id, username, email, password_hash, role) VALUES (%s,%s,%s,%s,%s)",
                  (g.user["org_id"], data["username"], data["email"], hash_password(d["password"]), data["role"]))
    return jsonify(user_id=uid), 201


@bp.get("/users")
@login_required(verified=False)
def list_users():
    rows = query("SELECT user_id, username, email, role, is_active, created_at FROM USER_ACCOUNT WHERE org_id = %s ORDER BY user_id",
                 (g.user["org_id"],))
    return jsonify(rows)
