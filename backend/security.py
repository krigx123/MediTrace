"""Authentication (bcrypt + JWT), authorisation decorators, hashing and AES helpers."""
import functools
import hashlib
import os
import time
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from flask import g, jsonify, request

import config


# ---------- passwords ----------
def hash_password(pw: str) -> str:
    return bcrypt.hashpw(pw.encode(), bcrypt.gensalt(rounds=12)).decode()


def check_password(pw: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(pw.encode(), hashed.encode())
    except ValueError:
        return False


# ---------- tokens ----------
def issue_token(user: dict) -> str:
    payload = {
        "sub": str(user["user_id"]),
        "role": user["role"],
        "org_id": user["org_id"],
        "exp": datetime.now(timezone.utc) + timedelta(hours=config.JWT_TTL_HOURS),
    }
    return jwt.encode(payload, config.JWT_SECRET, algorithm="HS256")


def _load_user_from_token():
    from db import query  # local import avoids a cycle
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        return None
    try:
        payload = jwt.decode(header[7:], config.JWT_SECRET, algorithms=["HS256"])
    except jwt.PyJWTError:
        return None
    return query("""SELECT u.user_id, u.username, u.email, u.role, u.org_id, u.is_active,
                           o.org_name, o.org_type, o.verification_status, o.wallet_address AS org_wallet,
                           (o.licence_no IS NOT NULL AND o.latitude IS NOT NULL) AS details_complete
                    FROM USER_ACCOUNT u LEFT JOIN ORGANIZATIONS o ON o.org_id = u.org_id
                    WHERE u.user_id = %s""", (int(payload["sub"]),), one=True)


def login_required(fn=None, *, org_types=None, inspector=False, verified=True):
    """org_types: allowed ORGANIZATIONS.org_type values; inspector: also allow INSPECTOR users."""
    def deco(f):
        @functools.wraps(f)
        def wrapper(*a, **kw):
            user = _load_user_from_token()
            if not user or not user["is_active"]:
                return jsonify(error="Authentication required"), 401
            g.user = user
            is_inspector = user["role"] == "INSPECTOR"
            if org_types is not None:
                if not ((inspector and is_inspector) or (user["org_type"] in org_types)):
                    return jsonify(error="Your organisation type is not allowed to perform this action"), 403
            if verified and not is_inspector and user["verification_status"] != "VERIFIED":
                return jsonify(error="Your organisation is awaiting licence verification by an inspector"), 403
            # MySQL audit triggers read this session variable
            from db import get_db
            with get_db().cursor() as cur:
                cur.execute("SET @app_user_id = %s", (user["user_id"],))
            return f(*a, **kw)
        return wrapper
    return deco(fn) if fn else deco


def inspector_only(f):
    @functools.wraps(f)
    def wrapper(*a, **kw):
        user = _load_user_from_token()
        if not user or not user["is_active"]:
            return jsonify(error="Authentication required"), 401
        if user["role"] != "INSPECTOR":
            return jsonify(error="Inspector access only"), 403
        g.user = user
        from db import get_db
        with get_db().cursor() as cur:
            cur.execute("SET @app_user_id = %s", (user["user_id"],))
        return f(*a, **kw)
    return wrapper


def optional_user():
    user = _load_user_from_token()
    g.user = user
    return user


# ---------- brute-force protection (per username + IP, in memory) ----------
_failures = {}
MAX_FAILURES, LOCK_SECONDS = 5, 300


def login_locked(key):
    count, until = _failures.get(key, (0, 0))
    return until > time.time()


def record_login_failure(key):
    count, _ = _failures.get(key, (0, 0))
    count += 1
    _failures[key] = (count, time.time() + LOCK_SECONDS if count >= MAX_FAILURES else 0)


def clear_login_failures(key):
    _failures.pop(key, None)


# ---------- hashing ----------
def batch_hash(batch_no, medicine_id, mfg_date, expiry_date, quantity_produced) -> str:
    """SHA-256 over the canonical batch record. Any later edit of these columns in
    MySQL makes the recomputed hash differ from the one stored on-chain."""
    canonical = f"{batch_no}|{int(medicine_id)}|{mfg_date}|{expiry_date}|{int(quantity_produced)}"
    return hashlib.sha256(canonical.encode()).hexdigest()


# ---------- AES-256-GCM for data at rest ----------
def _aes():
    return AESGCM(bytes.fromhex(config.AES_KEY_HEX))


def encrypt(data: bytes) -> bytes:
    nonce = os.urandom(12)
    return nonce + _aes().encrypt(nonce, data, None)


def decrypt(blob: bytes) -> bytes:
    return _aes().decrypt(blob[:12], blob[12:], None)
