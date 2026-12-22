"""MySQL (PyMySQL) and MongoDB (PyMongo) access helpers.

Every SQL statement in the application is parameterised (%s placeholders);
no user input is ever concatenated into SQL text.
"""
import contextlib

import pymysql
import pymysql.cursors
from flask import g
from gridfs import GridFS
from pymongo.errors import OperationFailure
from pymongo import ASCENDING, DESCENDING, GEOSPHERE, MongoClient

import config

_mongo = None
# Only seed.py sets this (in-process, never reachable over HTTP): a Unix timestamp that MySQL
# uses as NOW() on new connections, so demo history can be replayed on realistic past dates.
SIMULATED_NOW = None


def mysql_conn(autocommit=True):
    return pymysql.connect(**config.MYSQL, autocommit=autocommit, charset="utf8mb4",
                           cursorclass=pymysql.cursors.DictCursor)


def get_db():
    """Per-request MySQL connection; session variable @app_user_id feeds the audit triggers."""
    if "db" not in g:
        g.db = mysql_conn()
        user = getattr(g, "user", None)
        with g.db.cursor() as cur:
            cur.execute("SET @app_user_id = %s", (user["user_id"] if user else None,))
            if SIMULATED_NOW is not None:
                cur.execute("SET TIMESTAMP = %s", (SIMULATED_NOW,))
    return g.db


def close_db(_exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def query(sql, params=None, one=False):
    with get_db().cursor() as cur:
        cur.execute(sql, params or ())
        rows = cur.fetchall()
    return (rows[0] if rows else None) if one else rows


def execute(sql, params=None):
    with get_db().cursor() as cur:
        cur.execute(sql, params or ())
        return cur.lastrowid


@contextlib.contextmanager
def transaction():
    """BEGIN ... COMMIT, or ROLLBACK on any exception (including blockchain failures)."""
    conn = get_db()
    conn.begin()
    try:
        with conn.cursor() as cur:
            yield cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise


def mongo():
    global _mongo
    if _mongo is None:
        _mongo = MongoClient(config.MONGO_URI, serverSelectionTimeoutMS=3000)
    return _mongo[config.MONGO_DB]


def gridfs():
    return GridFS(mongo(), collection="prescription_images")


def ensure_mongo_indexes():
    try:
        _create_mongo_indexes()
    except OperationFailure as e:
        if e.code != 14031:  # OutOfDiskSpace
            raise
        # MongoDB refuses to build indexes with under 500 MB free disk, which small hosted volumes
        # (e.g. Railway's trial 0.5 GB) never have. Our collections are tiny, so lower the limit to 50 MB.
        print("MongoDB: little free disk; lowering indexBuildMinAvailableDiskSpaceMB to 50 and retrying", flush=True)
        mongo().client.admin.command({"setParameter": 1, "indexBuildMinAvailableDiskSpaceMB": 50})
        _create_mongo_indexes()


def _create_mongo_indexes():
    db = mongo()
    db.scan_logs.create_index([("batch_no", ASCENDING), ("scanned_at", DESCENDING)])
    db.scan_logs.create_index([("result", ASCENDING), ("scanned_at", DESCENDING)])
    db.prescriptions.create_index([("user_id", ASCENDING), ("uploaded_at", DESCENDING)])
    db.organization_geo.create_index([("location", GEOSPHERE)])
    db.organization_geo.create_index("org_id", unique=True)
