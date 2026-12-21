"""Real nearby healthcare places from OpenStreetMap.

GET /api/places/nearby?lat=..&lng=..&radius_km=3&refresh=0
    Fetches hospitals, clinics, pharmacies / chemists, labs and blood banks, and NGOs / seva trusts
    around a point from the Overpass API, stores them in MongoDB `osm_places` (GeoJSON, 2dsphere)
    and answers with a $geoNear query, nearest first. A fetch is remembered in `osm_fetches`
    (TTL 24 h), so the same area is not fetched again until then. If every Overpass server is
    unreachable, places already stored for that area are returned with `stale: true`.
GET /api/places/geocode?q=Jayanagar%20Bengaluru
    Place / address search via Nominatim (OpenStreetMap), for "search any location".

Only the coordinates and the search text leave the server; no user data is sent.
"""
import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

from flask import Blueprint, jsonify, request
from pymongo import ASCENDING, GEOSPHERE

from db import mongo
from security import login_required

bp = Blueprint("places", __name__, url_prefix="/api/places")

OVERPASS_URLS = [u.strip() for u in os.environ.get(
    "OVERPASS_URLS",
    "https://overpass-api.de/api/interpreter,https://maps.mail.ru/osm/tools/overpass/api/interpreter,"
    "https://overpass.private.coffee/api/interpreter").split(",") if u.strip()]
NOMINATIM_URL = os.environ.get("NOMINATIM_URL", "https://nominatim.openstreetmap.org/search")
USER_AGENT = "MediTrace/1.0 (academic DBMS project; healthcare map)"
CACHE_HOURS = 24
_indexes_ready = False

CATEGORIES = {
    "hospital": "Hospital",
    "clinic": "Clinic / doctor",
    "pharmacy": "Pharmacy / chemist",
    "lab": "Lab / blood bank",
    "ngo": "NGO / seva trust",
}
NGO_WORDS = "seva|sewa|trust|charitable|charity|foundation|ngo|welfare|ashram|mission|samithi|samiti|dharmarth"
NGO_NAME_RE = re.compile(r"\b(" + NGO_WORDS + r")\b", re.I)
NOT_NGO_OFFICE = {"government", "company", "financial", "insurance", "estate_agent", "lawyer", "it", "telecommunication",
                  "employment_agency", "political_party", "diplomatic", "educational_institution"}
NOT_NGO_AMENITY = {"bank", "atm", "place_of_worship", "school", "college", "university", "fuel", "restaurant", "cafe",
                   "fast_food", "townhall", "police", "post_office", "courthouse", "parking", "bicycle_rental"}


def overpass_query(lat, lng, radius_m):
    a = f"(around:{radius_m},{lat:.6f},{lng:.6f})"
    return f"""[out:json][timeout:25];
(
  nwr{a}["amenity"~"^(pharmacy|hospital|clinic|doctors|dentist|social_facility|nursing_home)$"];
  nwr{a}["shop"~"^(chemist|medical_supply)$"];
  nwr{a}["healthcare"];
  nwr{a}["office"~"^(ngo|charity|foundation)$"];
  nwr{a}["social_facility"];
  nwr{a}["name"~"{NGO_WORDS}",i]["amenity"];
  nwr{a}["name"~"{NGO_WORDS}",i]["office"];
);
out center tags 600;"""


def categorize(t):
    amenity, shop, hc, office = t.get("amenity", ""), t.get("shop", ""), t.get("healthcare", ""), t.get("office", "")
    name = t.get("name", "").lower()
    if amenity == "hospital" or hc == "hospital":
        return "hospital"
    if amenity == "pharmacy" or shop in ("chemist", "medical_supply") or hc == "pharmacy":
        return "pharmacy"
    if hc in ("laboratory", "blood_donation", "blood_bank", "sample_collection") or "diagnostic" in name or "blood bank" in name:
        return "lab"
    if office in ("ngo", "charity", "foundation") or amenity in ("social_facility", "nursing_home") or t.get("social_facility"):
        return "ngo"
    if amenity in ("clinic", "doctors", "dentist") or hc:
        return "clinic"
    if NGO_NAME_RE.search(name) and office not in NOT_NGO_OFFICE and amenity not in NOT_NGO_AMENITY:
        return "ngo"
    return None


def address_of(t):
    if t.get("addr:full"):
        return t["addr:full"]
    parts = [t.get("addr:housenumber"), t.get("addr:street"), t.get("addr:suburb") or t.get("addr:neighbourhood"),
             t.get("addr:city"), t.get("addr:postcode")]
    return ", ".join(p for p in parts if p) or None


def http_json(url, data=None, timeout=30):
    req = urllib.request.Request(url, data=data, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def fetch_overpass(lat, lng, radius_m, budget_s=40):
    """Tries each Overpass server in turn within a total time budget; one more round after a short pause
    if a server said it was busy (429 / 502 / 504)."""
    body = urllib.parse.urlencode({"data": overpass_query(lat, lng, radius_m)}).encode()
    deadline = time.time() + budget_s
    errors = []
    for attempt in range(2):
        busy = False
        for url in OVERPASS_URLS:
            left = deadline - time.time()
            if left < 3:
                break
            host = urllib.parse.urlparse(url).netloc
            try:
                d = http_json(url, data=body, timeout=min(30, left))
                if "elements" in d:
                    return d["elements"], url
                errors.append(f"{host}: unexpected answer")
            except urllib.error.HTTPError as e:
                busy = busy or e.code in (429, 502, 503, 504)
                errors.append(f"{host}: HTTP {e.code}{' (busy)' if e.code in (429, 502, 503, 504) else ''}")
            except Exception as e:  # noqa: BLE001 - try the next server
                errors.append(f"{host}: {'timed out' if 'timed out' in str(e) else type(e).__name__}")
        if not busy or deadline - time.time() < 8:
            break
        time.sleep(3)
    raise RuntimeError("; ".join(errors[-4:]))


def ensure_indexes(db):
    global _indexes_ready
    if _indexes_ready:
        return
    db.osm_places.create_index([("location", GEOSPHERE)])
    db.osm_places.create_index("osm_id", unique=True)
    db.osm_places.create_index([("category", ASCENDING)])
    db.osm_fetches.create_index("fetched_at", expireAfterSeconds=CACHE_HOURS * 3600)
    db.osm_fetches.create_index("key", unique=True)
    load_snapshot(db)
    _indexes_ready = True


def to_doc(e, now=None):
    """One Overpass element -> one osm_places document (None if it is not a named healthcare / NGO place)."""
    t = e.get("tags") or {}
    cat = categorize(t)
    lat = e.get("lat") or (e.get("center") or {}).get("lat")
    lng = e.get("lon") or (e.get("center") or {}).get("lon")
    name = t.get("name") or t.get("name:en") or t.get("operator")
    if not cat or lat is None or lng is None or not name:
        return None
    return {
        "osm_id": f"{e['type']}/{e['id']}", "name": name, "category": cat,
        "kind": t.get("amenity") or t.get("shop") or t.get("healthcare") or t.get("office") or t.get("social_facility"),
        "address": address_of(t), "phone": t.get("phone") or t.get("contact:phone"),
        "website": t.get("website") or t.get("contact:website"), "opening_hours": t.get("opening_hours"),
        "emergency": t.get("emergency"), "speciality": t.get("healthcare:speciality"),
        "location": {"type": "Point", "coordinates": [float(lng), float(lat)]}, "updated_at": now or datetime.now(timezone.utc),
    }


def store_docs(db, docs):
    from pymongo import UpdateOne
    ops = [UpdateOne({"osm_id": d["osm_id"]}, {"$set": d}, upsert=True) for d in docs if d]
    if ops:
        db.osm_places.bulk_write(ops, ordered=False)
    return len(ops)


def store(db, elements):
    now = datetime.now(timezone.utc)
    return store_docs(db, [to_doc(e, now) for e in elements])


SNAPSHOT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                        "database", "mongo", "osm_places_snapshot.json.gz")


def load_snapshot(db):
    """Loads the bundled snapshot of real OpenStreetMap places (made with fetch_osm_places.py) when the
    collection is empty, so the map has data even when the public Overpass servers are busy."""
    import gzip
    if db.osm_places.estimated_document_count() or not os.path.exists(SNAPSHOT):
        return 0
    with gzip.open(SNAPSHOT, "rt", encoding="utf-8") as f:
        snap = json.load(f)
    now = datetime.now(timezone.utc)
    for d in snap["places"]:
        d["updated_at"] = now
    return store_docs(db, snap["places"])


def km_between(lat1, lng1, lat2, lng2):
    import math
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lng2 - lng1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(a))


def covering_fetch(db, lat, lng, radius_km):
    """A fetch from the last 24 h whose circle already contains the requested circle, if any."""
    for f in db.osm_fetches.find({"center": {"$exists": True}}):
        if km_between(lat, lng, f["center"]["lat"], f["center"]["lng"]) + radius_km <= f["radius_km"] + 0.05:
            return f
    return None


_bg_lock = threading.Lock()
_bg_running = set()
_last_error = {}


def live_fetch(db, lat, lng, radius_km, budget_s):
    elements, url = fetch_overpass(lat, lng, int(radius_km * 1000), budget_s=budget_s)
    n = store(db, elements)
    key = f"{lat:.3f},{lng:.3f},{int(radius_km * 1000)}"
    db.osm_fetches.update_one({"key": key}, {"$set": {
        "key": key, "center": {"lat": lat, "lng": lng}, "radius_km": radius_km,
        "fetched_at": datetime.now(timezone.utc), "count": n, "server": url}}, upsert=True)
    return db.osm_fetches.find_one({"key": key})


def start_background_fetch(lat, lng, radius_km):
    """Refreshes an area in a background thread. Skipped for 2 minutes after the servers failed."""
    if time.time() - _last_error.get("at", 0) < 120:
        return False
    key = f"{lat:.2f},{lng:.2f},{radius_km}"
    with _bg_lock:
        if key in _bg_running or len(_bg_running) >= 2:
            return key in _bg_running
        _bg_running.add(key)

    def work():
        try:
            live_fetch(mongo(), lat, lng, radius_km, budget_s=60)
            _last_error.clear()
        except Exception as e:  # noqa: BLE001
            _last_error.update(msg=str(e), at=time.time())
        finally:
            with _bg_lock:
                _bg_running.discard(key)

    threading.Thread(target=work, daemon=True).start()
    return True


@bp.get("/nearby")
@login_required(verified=False)
def nearby():
    try:
        lat = float(request.args["lat"])
        lng = float(request.args["lng"])
        radius_km = float(request.args.get("radius_km", 3))
    except (KeyError, ValueError):
        return jsonify(error="lat, lng (and optional radius_km) are required numbers"), 400
    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        return jsonify(error="lat/lng out of range"), 400
    radius_km = min(max(radius_km, 0.5), 10)
    radius_m = int(radius_km * 1000)
    db = mongo()
    ensure_indexes(db)

    # Already fetched in the last 24 h (same spot, or a bigger circle around it) -> serve from MongoDB.
    # Otherwise: if places are saved for this area, answer with them at once and refresh in the
    # background; only an area with nothing saved waits for the live fetch.
    cached = covering_fetch(db, lat, lng, radius_km)
    source, stale, error, refreshing, t0 = "cache", False, None, False, time.time()
    if not cached or request.args.get("refresh") == "1":
        has_saved = db.osm_places.count_documents(
            {"location": {"$geoWithin": {"$centerSphere": [[lng, lat], radius_km / 6371]}}}, limit=1)
        if has_saved and request.args.get("refresh") != "1":
            refreshing = start_background_fetch(lat, lng, radius_km)
            source, stale = "stored", True
            error = _last_error.get("msg") if not refreshing else None
        else:
            try:
                cached = live_fetch(db, lat, lng, radius_km, budget_s=25 if has_saved else 45)
                source = urllib.parse.urlparse(cached["server"]).netloc
            except Exception as e:  # noqa: BLE001
                _last_error.update(msg=str(e), at=time.time())
                stale, error, source = True, str(e), "stored"
    fetched = cached

    pipeline = [
        {"$geoNear": {"near": {"type": "Point", "coordinates": [lng, lat]}, "distanceField": "dist_m",
                      "maxDistance": radius_m, "spherical": True}},
        {"$limit": 800},
        {"$project": {"_id": 0, "updated_at": 0}},
    ]
    places = list(db.osm_places.aggregate(pipeline))
    for p in places:
        p["lng"], p["lat"] = p.pop("location")["coordinates"]
        p["distance_km"] = round(p.pop("dist_m") / 1000, 2)
    counts = {c: 0 for c in CATEGORIES}
    for p in places:
        counts[p["category"]] = counts.get(p["category"], 0) + 1

    # MediTrace's own organisations inside the same circle (organization_geo), for comparison
    orgs = list(db.organization_geo.aggregate([
        {"$geoNear": {"near": {"type": "Point", "coordinates": [lng, lat]}, "distanceField": "dist_m",
                      "maxDistance": radius_m, "spherical": True, "query": {"verification_status": "VERIFIED"}}},
        {"$project": {"_id": 0}}]))
    for o in orgs:
        o["lng"], o["lat"] = o.pop("location")["coordinates"]
        o["distance_km"] = round(o.pop("dist_m") / 1000, 2)

    return jsonify(origin={"lat": lat, "lng": lng}, radius_km=radius_km, places=places, counts=counts,
                   categories=CATEGORIES, orgs=orgs, source=source, stale=stale, error=error,
                   fetched_at=fetched["fetched_at"].isoformat() if fetched else None,
                   refreshing=refreshing, took_ms=int((time.time() - t0) * 1000))


@bp.get("/geocode")
@login_required(verified=False)
def geocode():
    q = (request.args.get("q") or "").strip()
    if len(q) < 3 or len(q) > 200:
        return jsonify(error="Type at least 3 characters"), 400
    url = NOMINATIM_URL + "?" + urllib.parse.urlencode({"q": q, "format": "jsonv2", "limit": 6, "addressdetails": 0})
    try:
        rows = http_json(url, timeout=15)
    except Exception as e:  # noqa: BLE001
        return jsonify(error=f"Location search unavailable ({type(e).__name__})"), 502
    return jsonify([{"label": r.get("display_name"), "lat": float(r["lat"]), "lng": float(r["lon"]),
                     "type": r.get("type")} for r in rows])


# ---------- map tiles, fetched by the server ----------
# Browsers like Brave strip the Referer header, and tile.openstreetmap.org then answers "Access blocked".
# The server fetches tiles with a proper User-Agent, keeps them on disk (shared by every user) and falls
# back to Esri's World Street Map if OpenStreetMap refuses.
TILE_DIR = os.environ.get("TILE_CACHE_DIR", os.path.join(os.path.dirname(os.path.dirname(__file__)), "tile_cache"))
TILE_SOURCES = [
    ("osm", "https://tile.openstreetmap.org/{z}/{x}/{y}.png"),
    ("esri", "https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}"),
]


@bp.get("/tiles/<int:z>/<int:x>/<int:y>.png")
def tile(z, x, y):
    from flask import Response, send_file
    if not (0 <= z <= 19 and 0 <= x < 2 ** z and 0 <= y < 2 ** z):
        return jsonify(error="tile out of range"), 400
    path = os.path.join(TILE_DIR, str(z), str(x), f"{y}.png")
    if os.path.exists(path) and time.time() - os.path.getmtime(path) < 30 * 86400:
        return send_file(path, mimetype="image/png", max_age=7 * 86400)
    for _name, url in TILE_SOURCES:
        try:
            req = urllib.request.Request(url.format(z=z, x=x, y=y), headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=10) as r:
                if r.status != 200 or not r.headers.get("Content-Type", "").startswith("image/"):
                    continue
                data = r.read()
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path + ".tmp", "wb") as f:
                f.write(data)
            os.replace(path + ".tmp", path)
            resp = Response(data, mimetype=r.headers.get("Content-Type", "image/png"))
            resp.headers["Cache-Control"] = "public, max-age=604800"
            return resp
        except Exception:  # noqa: BLE001 - try the next source
            continue
    if os.path.exists(path):  # stale copy is better than nothing
        return send_file(path, mimetype="image/png")
    return jsonify(error="tile unavailable"), 502
