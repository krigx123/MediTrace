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
    """Registers an organisation (status PENDING) together with its first ADMIN user."""
    d = request.get_json(silent=True) or {}
    v = V(d)
    v.str("org_name", min_len=3, max_len=120)
    v.choice("org_type", ORG_TYPES)
    v.str("licence_no", pattern=RE_LICENCE, upper=True, msg="5-40 chars: A-Z, 0-9, '/', '-'")
    v.str("address", required=False, max_len=255).str("city", min_len=2, max_len=60).str("state", min_len=2, max_len=60)
    v.str("contact_email", pattern=RE_EMAIL, msg="Enter a valid e-mail")
    v.float("latitude", min_val=-90, max_val=90).float("longitude", min_val=-180, max_val=180)
    v.str("username", pattern=RE_USERNAME, min_len=3, max_len=40, msg="3-40 letters, digits, '_' or '.'")
    v.str("email", pattern=RE_EMAIL, msg="Enter a valid e-mail")
    pw_err = password_strength(d.get("password"))
    v.check(pw_err is None, "password", pw_err or "")
    data = v.done()
    if query("SELECT 1 FROM ORGANIZATIONS WHERE licence_no = %s", (data["licence_no"],), one=True):
        return jsonify(error="An organisation with this licence number already exists", fields={"licence_no": "Already registered"}), 409
    if query("SELECT 1 FROM USER_ACCOUNT WHERE username = %s OR email = %s", (data["username"], data["email"]), one=True):
        return jsonify(error="Username or e-mail already in use", fields={"username": "Already in use"}), 409

    wallet = next_wallet()
    with transaction() as cur:
        cur.execute("""INSERT INTO ORGANIZATIONS (org_name, org_type, licence_no, wallet_address, address, city, state,
                                                  contact_email, latitude, longitude)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (data["org_name"], data["org_type"], data["licence_no"], wallet, data["address"], data["city"],
                     data["state"], data["contact_email"], data["latitude"], data["longitude"]))
        org_id = cur.lastrowid
        cur.execute("""INSERT INTO USER_ACCOUNT (org_id, username, email, password_hash, role)
                       VALUES (%s,%s,%s,%s,'ADMIN')""",
                    (org_id, data["username"], data["email"], hash_password(d["password"])))
    org = query("SELECT * FROM ORGANIZATIONS WHERE org_id = %s", (org_id,), one=True)
    sync_org_geo(org)
    return jsonify(message="Registered. An inspector must verify your licence before you can transact.",
                   org_id=org_id, wallet=wallet), 201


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
