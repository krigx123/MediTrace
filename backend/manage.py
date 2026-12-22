"""MediTrace management commands.

    python manage.py init-db          # create MySQL schema, views, triggers, procedures, event, roles
    python manage.py init-mongo       # create MongoDB collections with JSON-schema validators + indexes
    python manage.py deploy-contract  # deploy MediTraceRegistry to the configured node
    python manage.py seed             # demo data (goes through the real API, so hashes/txs are real)
    python manage.py reset            # all of the above, in order
"""
import os
import re
import sys

import pymysql

import config

ROOT = os.path.dirname(os.path.abspath(__file__))
SQL_DIR = os.path.join(ROOT, "..", "database", "mysql")
MONGO_JS = os.path.join(ROOT, "..", "database", "mongo")


def split_sql(text):
    """Splits a .sql file into statements, honouring DELIMITER changes (like the mysql CLI)."""
    stmts, delim, buf = [], ";", []
    for line in text.splitlines():
        m = re.match(r"^\s*DELIMITER\s+(\S+)\s*$", line, re.I)
        if m:
            delim = m.group(1)
            continue
        idx = line.find("--")
        if idx >= 0 and line[:idx].count("'") % 2 == 0:   # drop comments outside string literals
            line = line[:idx].rstrip()
        if not line.strip():
            continue
        buf.append(line)
        joined = "\n".join(buf).rstrip()
        if joined.endswith(delim):
            stmt = joined[: -len(delim)].strip()
            if stmt and not all(l.strip().startswith("--") or not l.strip() for l in stmt.splitlines()):
                stmts.append(stmt)
            buf = []
    rest = "\n".join(buf).strip()
    if rest and not all(l.strip().startswith("--") or not l.strip() for l in rest.splitlines()):
        stmts.append(rest)
    return stmts


def with_configured_passwords(sql):
    """06_roles.sql holds development passwords. Use the configured app password instead, and when it has been
    changed (a deployment), give the two read-only demo accounts MYSQL_RO_PASSWORD or a random one."""
    import secrets
    esc = lambda p: p.replace("\\", "\\\\").replace("'", "''")  # noqa: E731
    app_pw = config.MYSQL["password"]
    sql = sql.replace("IDENTIFIED BY 'meditrace_app_pw'", f"IDENTIFIED BY '{esc(app_pw)}'")
    for literal in ("inspector_pw", "pharmacy_pw"):
        ro = config.MYSQL_RO_PASSWORD or (literal if app_pw == "meditrace_app_pw" else secrets.token_urlsafe(18))
        sql = sql.replace(f"IDENTIFIED BY '{literal}'", f"IDENTIFIED BY '{esc(ro)}'")
    return sql


def init_db():
    try:
        conn = pymysql.connect(host=config.MYSQL["host"], port=config.MYSQL["port"], user=config.MYSQL_ROOT_USER,
                               password=config.MYSQL_ROOT_PASSWORD, autocommit=True)
    except pymysql.err.OperationalError as e:
        if e.args[0] == 1045:
            sys.exit(f"MySQL refused the root login ({config.MYSQL_ROOT_USER}). Put your MySQL root password in "
                     "backend/.env as MYSQL_ROOT_PASSWORD=... (see backend/.env.example) and run this again.")
        sys.exit(f"Cannot reach MySQL at {config.MYSQL['host']}:{config.MYSQL['port']}: {e.args[-1]}")
    for name in sorted(f for f in os.listdir(SQL_DIR) if re.match(r"^0\d_.*\.sql$", f)):
        with open(os.path.join(SQL_DIR, name)) as fh:
            text = fh.read()
        if name.startswith("06_roles"):
            text = with_configured_passwords(text)
        for stmt in split_sql(text):
                with conn.cursor() as cur:
                    cur.execute(stmt)
        print("  applied", name)
    conn.close()
    print("MySQL schema ready.")


def init_mongo():
    from db import ensure_mongo_indexes, mongo
    db = mongo()
    validators = {
        "scan_logs": {"$jsonSchema": {
            "bsonType": "object", "required": ["batch_no", "result", "scanned_at"],
            "properties": {
                "batch_no": {"bsonType": "string"},
                "user_id": {"bsonType": ["int", "long", "null"]},
                "org_id": {"bsonType": ["int", "long", "null"]},
                "result": {"enum": ["GENUINE", "TAMPERED", "DUPLICATE", "UNKNOWN"]},
                "db_hash": {"bsonType": ["string", "null"]},
                "chain_hash": {"bsonType": ["string", "null"]},
                "scanned_at": {"bsonType": "date"}}}},
        "prescriptions": {"$jsonSchema": {
            "bsonType": "object", "required": ["user_id", "image_id", "extracted_medicines", "confirmed_by_user", "uploaded_at"],
            "properties": {
                "user_id": {"bsonType": ["int", "long"]},
                "extracted_medicines": {"bsonType": "array", "items": {
                    "bsonType": "object", "required": ["raw_name", "confidence"],
                    "properties": {"confidence": {"bsonType": ["double", "int"], "minimum": 0, "maximum": 1}}}},
                "confirmed_by_user": {"bsonType": "bool"},
                "uploaded_at": {"bsonType": "date"}}}},
        "organization_geo": {"$jsonSchema": {
            "bsonType": "object", "required": ["org_id", "name", "org_type", "location"],
            "properties": {
                "org_id": {"bsonType": ["int", "long"]},
                "org_type": {"enum": ["MANUFACTURER", "DISTRIBUTOR", "PHARMACY", "NGO_CLINIC"]},
                "location": {"bsonType": "object", "required": ["type", "coordinates"],
                             "properties": {"type": {"enum": ["Point"]},
                                            "coordinates": {"bsonType": "array", "minItems": 2, "maxItems": 2}}}}}},
    }
    for name in ("scan_logs", "prescriptions", "organization_geo", "prescription_images.files", "prescription_images.chunks"):
        db.drop_collection(name)
    for name, validator in validators.items():
        db.create_collection(name, validator=validator)
    ensure_mongo_indexes()
    print("MongoDB collections, validators and indexes ready.")


def deploy_contract():
    import chain
    addr = chain.deploy()
    print("MediTraceRegistry deployed at", addr)


def seed():
    from seed import run
    run()


COMMANDS = {"init-db": init_db, "init-mongo": init_mongo, "deploy-contract": deploy_contract, "seed": seed}

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "help"
    if cmd == "reset":
        for c in ("init-db", "init-mongo", "deploy-contract", "seed"):
            print(f"== {c}")
            COMMANDS[c]()
    elif cmd in COMMANDS:
        COMMANDS[cmd]()
    else:
        print(__doc__)
