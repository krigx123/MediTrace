"""Business logic shared by several routes (custody transfer, geo sync, ranking)."""
import math

import chain
from db import mongo, query, transaction


class BusinessError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.message, self.status = message, status


# ---------------- organisations / geo ----------------
def sync_org_geo(org):
    """Mirror an organisation's location into MongoDB (GeoJSON point, 2dsphere index)."""
    if org.get("latitude") is None or org.get("longitude") is None:
        return
    mongo().organization_geo.update_one(
        {"org_id": org["org_id"]},
        {"$set": {"org_id": org["org_id"], "name": org["org_name"], "org_type": org["org_type"],
                  "city": org.get("city"), "verification_status": org.get("verification_status"),
                  "location": {"type": "Point", "coordinates": [float(org["longitude"]), float(org["latitude"])]}}},
        upsert=True)


def org_point(org_id):
    doc = mongo().organization_geo.find_one({"org_id": org_id})
    return doc["location"]["coordinates"] if doc else None


def rank_orgs_by_distance(origin_lnglat, org_ids, max_km=None):
    """MongoDB $geoNear: returns {org_id: distance_km} for the given organisations, nearest first."""
    if not origin_lnglat or not org_ids:
        return {}
    stage = {"near": {"type": "Point", "coordinates": origin_lnglat}, "distanceField": "dist_m",
             "spherical": True, "query": {"org_id": {"$in": list(org_ids)}}}
    if max_km:
        stage["maxDistance"] = max_km * 1000
    out = {}
    for d in mongo().organization_geo.aggregate([{"$geoNear": stage}]):
        out[d["org_id"]] = round(d["dist_m"] / 1000, 2)
    return out


def haversine_km(a, b):
    lng1, lat1, lng2, lat2 = map(math.radians, [a[0], a[1], b[0], b[1]])
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


# ---------------- custody transfer ----------------
def transfer(batch_no, from_org_id, to_org_id, qty):
    """Atomic custody transfer: lock stock row -> validate -> on-chain tx -> stored procedure -> commit.
    If the blockchain call fails, the MySQL transaction is rolled back."""
    batch = query("SELECT batch_id, batch_no, status FROM BATCH WHERE batch_no = %s", (batch_no,), one=True)
    if not batch:
        raise BusinessError("Unknown batch number", 404)
    if batch["status"] == "RECALLED":
        raise BusinessError("Batch is recalled and cannot be transferred")
    orgs = {o["org_id"]: o for o in query(
        "SELECT org_id, org_name, org_type, wallet_address, verification_status FROM ORGANIZATIONS WHERE org_id IN (%s, %s)",
        (from_org_id, to_org_id))}
    if to_org_id not in orgs:
        raise BusinessError("Receiving organisation not found", 404)
    if from_org_id == to_org_id:
        raise BusinessError("Sender and receiver must differ")
    receiver = orgs[to_org_id]
    if receiver["verification_status"] != "VERIFIED":
        raise BusinessError("Receiving organisation is not verified")
    if receiver["org_type"] == "MANUFACTURER":
        raise BusinessError("Stock cannot be sent back to a manufacturer through custody transfer")

    with transaction() as cur:
        cur.execute("SELECT quantity_available FROM STOCK WHERE batch_id = %s AND org_id = %s FOR UPDATE",
                    (batch["batch_id"], from_org_id))
        row = cur.fetchone()
        if not row or row["quantity_available"] == 0:
            raise BusinessError("Your organisation is not a current holder of this batch")
        if row["quantity_available"] < qty:
            raise BusinessError(f"Only {row['quantity_available']} units available")
        tx_hash = chain.transfer_custody(orgs[from_org_id]["wallet_address"], receiver["wallet_address"], batch_no, qty)
        cur.callproc("sp_transfer_custody", (batch["batch_id"], from_org_id, to_org_id, qty, tx_hash, 0))
        cur.execute("SELECT @_sp_transfer_custody_5 AS transfer_id")
        transfer_id = cur.fetchone()["transfer_id"]
    return {"transfer_id": transfer_id, "tx_hash": tx_hash, "batch_no": batch_no, "quantity": qty,
            "to_org": receiver["org_name"]}
