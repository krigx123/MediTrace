"""Fetch real healthcare places and NGOs from OpenStreetMap around any location.

    python fetch_osm_places.py --place "Bengaluru" --radius-km 15            # into MongoDB osm_places
    python fetch_osm_places.py --lat 12.97 --lng 77.59 --radius-km 15 --snapshot
                                     # also writes database/mongo/osm_places_snapshot.json.gz

A big area is split into tiles of about 4 km so each Overpass query stays small; the tiles are
fetched one at a time with a pause between them, to stay within the public servers' limits.
"""
import argparse
import gzip
import json
import math
import os
import sys
import time
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from routes.places import NOMINATIM_URL, SNAPSHOT, fetch_overpass, http_json, km_between, to_doc  # noqa: E402

TILE_KM = 4.0


def geocode(q):
    rows = http_json(NOMINATIM_URL + "?" + urllib.parse.urlencode({"q": q, "format": "jsonv2", "limit": 1}))
    if not rows:
        sys.exit(f"Place not found: {q}")
    print(f"{q} -> {rows[0]['display_name']}")
    return float(rows[0]["lat"]), float(rows[0]["lon"])


def tile_centres(lat, lng, radius_km):
    """Centres of circles of radius TILE_KM that together cover the requested circle."""
    step = TILE_KM * math.sqrt(2)  # square grid inscribed in each tile circle
    n = math.ceil(radius_km / step)
    dlat = step / 111.32
    dlng = step / (111.32 * math.cos(math.radians(lat)))
    out = []
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            c = (lat + i * dlat, lng + j * dlng)
            if km_between(lat, lng, *c) <= radius_km + TILE_KM:
                out.append(c)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--place")
    ap.add_argument("--lat", type=float)
    ap.add_argument("--lng", type=float)
    ap.add_argument("--radius-km", type=float, default=10)
    ap.add_argument("--snapshot", action="store_true", help="write the bundled snapshot file too")
    ap.add_argument("--no-mongo", action="store_true", help="do not write to MongoDB")
    ap.add_argument("--pause", type=float, default=4, help="seconds between tile requests")
    a = ap.parse_args()
    if a.place:
        a.lat, a.lng = geocode(a.place)
    if a.lat is None or a.lng is None:
        sys.exit("Give --place or --lat and --lng")

    centres = [(a.lat, a.lng)] if a.radius_km <= TILE_KM else tile_centres(a.lat, a.lng, a.radius_km)
    print(f"Fetching {len(centres)} tile(s) around {a.lat:.4f}, {a.lng:.4f} (radius {a.radius_km} km)")
    docs = {}
    for k, (la, ln) in enumerate(centres, 1):
        r = min(a.radius_km, TILE_KM)
        for attempt in range(3):
            try:
                els, url = fetch_overpass(la, ln, int(r * 1000), budget_s=90)
                new = [d for d in (to_doc(e) for e in els) if d and km_between(a.lat, a.lng, d["location"]["coordinates"][1], d["location"]["coordinates"][0]) <= a.radius_km]
                for d in new:
                    docs[d["osm_id"]] = d
                print(f"  [{k}/{len(centres)}] {len(new)} places from {urllib.parse.urlparse(url).netloc} (total {len(docs)})")
                break
            except Exception as e:  # noqa: BLE001
                print(f"  [{k}/{len(centres)}] attempt {attempt + 1} failed: {e}")
                time.sleep(15)
        time.sleep(a.pause)

    places = list(docs.values())
    counts = {}
    for d in places:
        counts[d["category"]] = counts.get(d["category"], 0) + 1
    print(f"{len(places)} places: {counts}")

    if not a.no_mongo:
        from datetime import datetime, timezone

        from db import mongo
        from routes.places import ensure_indexes, store_docs
        db = mongo()
        ensure_indexes(db)
        now = datetime.now(timezone.utc)
        for d in places:
            d["updated_at"] = now
        print(f"Saved {store_docs(db, places)} places to MongoDB osm_places")
    if a.snapshot:
        for d in places:
            d.pop("updated_at", None)
        os.makedirs(os.path.dirname(SNAPSHOT), exist_ok=True)
        with gzip.open(SNAPSHOT, "wt", encoding="utf-8") as f:
            json.dump({"source": "OpenStreetMap contributors (ODbL), via the Overpass API",
                       "centre": {"lat": a.lat, "lng": a.lng}, "radius_km": a.radius_km,
                       "made_at": time.strftime("%Y-%m-%d"), "places": places}, f, ensure_ascii=False, separators=(",", ":"))
        print(f"Wrote {SNAPSHOT} ({os.path.getsize(SNAPSHOT) // 1024} KB)")


if __name__ == "__main__":
    main()
