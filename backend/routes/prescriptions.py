"""Prescription upload -> OCR (Tesseract) -> fuzzy medicine matching (rapidfuzz) -> nearby stock.

The image and the raw OCR text are encrypted with AES-256-GCM before they are
stored in MongoDB (GridFS); nothing from a prescription ever goes on-chain.
"""
import io
import re
from datetime import datetime, timezone

from bson import ObjectId
from bson.errors import InvalidId
from flask import Blueprint, g, jsonify, request, send_file
from PIL import Image, ImageOps
from rapidfuzz import fuzz

import config
from db import gridfs, mongo, query
from security import decrypt, encrypt, login_required
from services import org_point, rank_orgs_by_distance

bp = Blueprint("prescriptions", __name__, url_prefix="/api/prescriptions")
ALLOWED = {"image/png", "image/jpeg", "image/webp"}
BRAND_MIN = 85      # a brand name must match at least this well (rapidfuzz score 0-100)
GENERIC_MIN = 85    # same for a generic (salt) name
NUMBERING = re.compile(r"^\s*(?:\d+\s*[.)]|[-*\u2022]|rx\b)\s*", re.I)


def run_ocr(img_bytes):
    import os

    import pytesseract
    if os.environ.get("TESSERACT_CMD"):   # e.g. C:\\Program Files\\Tesseract-OCR\\tesseract.exe on Windows
        pytesseract.pytesseract.tesseract_cmd = os.environ["TESSERACT_CMD"]
    img = Image.open(io.BytesIO(img_bytes))
    img = ImageOps.grayscale(ImageOps.exif_transpose(img))
    if img.width < 1000:  # upscale small photos for better recognition
        img = img.resize((img.width * 2, img.height * 2))
    return pytesseract.image_to_string(img)


def _score(name, line):
    """How well `name` appears in `line` (0-100). Short lines are compared whole, long ones by best substring."""
    name, line = name.lower(), line.lower()
    if len(line) < len(name) * 0.6:
        return 0
    return fuzz.partial_ratio(name, line) if len(line) >= len(name) else fuzz.ratio(name, line)


def _strength_num(text):
    m = re.search(r"(\d+(?:\.\d+)?)\s*(mg|mcg|g|ml|iu)\b", text or "", re.I)
    return m.group(1) if m else None


def _label(m):
    return f"{m['brand_name']} ({m['generic_name']} {m['strength'] or ''})".strip()


def match_medicines(text, meds=None):
    """Turns OCR text into prescription items, in the order they were written.

    Each line gives at most one item. A brand name (e.g. 'Paracip 500') maps to that medicine. A generic
    line right under a brand of the same salt (e.g. 'Paracetamol 500 mg') only confirms that brand. A generic
    name on its own maps to every catalogue brand of that salt and strength, any of which can be dispensed."""
    if meds is None:
        meds = query("SELECT medicine_id, brand_name, generic_name, strength FROM MEDICINE")
    items, seen, last = [], set(), None
    for raw in text.splitlines():
        line = NUMBERING.sub("", raw).strip()
        if len(line) < 3:
            continue
        brand = max(((_score(m["brand_name"], line), m) for m in meds), key=lambda x: x[0], default=(0, None))
        if brand[0] >= BRAND_MIN:
            m = brand[1]
            if m["medicine_id"] in seen:
                continue
            seen.add(m["medicine_id"])
            last = {"raw_name": line[:80], "match_type": "brand", "matched_medicine_id": m["medicine_id"],
                    "medicine_ids": [m["medicine_id"]], "matched_name": _label(m), "brand_name": m["brand_name"],
                    "generic_name": m["generic_name"], "score": brand[0], "confidence": round(brand[0] / 100, 2),
                    "generic_line": None}
            items.append(last)
            continue
        gen = max(((_score(m["generic_name"], line), m) for m in meds), key=lambda x: x[0], default=(0, None))
        if gen[0] < GENERIC_MIN:
            last = None
            continue
        salt = gen[1]["generic_name"].lower()
        if last and last["generic_name"].lower() == salt and not last["generic_line"]:
            last["generic_line"] = line[:80]          # describes the brand on the line above
            continue
        same = [m for m in meds if m["generic_name"].lower() == salt]
        want = _strength_num(line)
        if want:
            same = [m for m in same if _strength_num(m["strength"]) == want] or same
        ids = [m["medicine_id"] for m in same if m["medicine_id"] not in seen]
        if not ids:
            continue
        seen.update(ids)
        names = ", ".join(m["brand_name"] for m in same if m["medicine_id"] in ids)
        last = None
        items.append({"raw_name": line[:80], "match_type": "generic", "matched_medicine_id": ids[0], "medicine_ids": ids,
                      "matched_name": f"{gen[1]['generic_name']} {gen[1]['strength'] or ''}".strip() + f" (any of: {names})",
                      "brand_name": names, "generic_name": gen[1]["generic_name"], "score": gen[0],
                      "confidence": round(gen[0] / 100, 2), "generic_line": None})
    return items


def nearby_pharmacies(items, origin):
    """One entry per pharmacy holding any prescribed item: which items it has (units, nearest expiry) and which
    it lacks. Pharmacies with the most items come first, then the nearest."""
    ids = sorted({i for it in items for i in it["medicine_ids"]})
    if not ids:
        return []
    marks = ",".join(["%s"] * len(ids))
    rows = query(f"""SELECT h.org_id, h.org_name, b.medicine_id, h.brand_name, SUM(h.quantity_available) AS units,
                            MIN(h.days_to_expiry) AS soonest_expiry_days
                     FROM v_current_holdings h JOIN BATCH b ON b.batch_id = h.batch_id
                     WHERE h.org_type = 'PHARMACY' AND h.days_to_expiry > 0 AND b.status = 'ACTIVE'
                       AND h.quantity_available > 0 AND b.medicine_id IN ({marks})
                     GROUP BY h.org_id, h.org_name, b.medicine_id, h.brand_name""", tuple(ids))
    stock = {}
    for r in rows:
        stock.setdefault(r["org_id"], {"org_name": r["org_name"], "by_med": {}})["by_med"][r["medicine_id"]] = r
    dist = rank_orgs_by_distance(origin, set(stock))
    out = []
    for org_id, s in stock.items():
        have, missing = [], []
        for it in items:
            held = [s["by_med"][i] for i in it["medicine_ids"] if i in s["by_med"]]
            if held:
                have.append({"item": it["raw_name"], "brand_name": ", ".join(h["brand_name"] for h in held),
                             "units": int(sum(h["units"] for h in held)),
                             "soonest_expiry_days": min(h["soonest_expiry_days"] for h in held)})
            else:
                missing.append(it["brand_name"] if it["match_type"] == "brand" else it["generic_name"])
        out.append({"org_id": org_id, "org_name": s["org_name"], "distance_km": dist.get(org_id),
                    "covered": len(have), "total": len(items), "medicines": have, "missing": missing})
    out.sort(key=lambda p: (-p["covered"], p["distance_km"] if p["distance_km"] is not None else 1e9))
    return out


@bp.post("")
@login_required(verified=False)
def upload():
    f = request.files.get("image")
    if not f:
        return jsonify(error="Attach a prescription image", fields={"image": "Required"}), 400
    if f.mimetype not in ALLOWED:
        return jsonify(error="Only PNG, JPEG or WEBP images are accepted", fields={"image": "Unsupported type"}), 400
    data = f.read()
    if len(data) > config.MAX_UPLOAD_MB * 1024 * 1024:
        return jsonify(error=f"Image larger than {config.MAX_UPLOAD_MB} MB"), 413
    try:
        Image.open(io.BytesIO(data)).verify()   # rejects files that only pretend to be images
    except Exception:
        return jsonify(error="File is not a valid image"), 400
    try:
        text = run_ocr(data)
    except Exception as e:
        return jsonify(error="OCR engine not available: " + str(e)[:120]), 503
    extracted = match_medicines(text)
    image_id = gridfs().put(encrypt(data), filename=f.filename, content_type=f.mimetype, encrypted=True)
    doc = {"user_id": g.user["user_id"], "org_id": g.user["org_id"], "image_id": image_id,
           "ocr_text_enc": encrypt(text.encode()), "extracted_medicines": extracted,
           "confirmed_by_user": False, "uploaded_at": datetime.now(timezone.utc)}
    pid = mongo().prescriptions.insert_one(doc).inserted_id
    origin = org_point(g.user["org_id"]) if g.user["org_id"] else None
    origin = origin or [77.5946, 12.9716]
    return jsonify(prescription_id=str(pid), ocr_text=text, extracted_medicines=extracted,
                   pharmacies=nearby_pharmacies(extracted, origin)), 201


def _own(pid):
    try:
        doc = mongo().prescriptions.find_one({"_id": ObjectId(pid)})
    except InvalidId:
        return None
    if not doc or (g.user["role"] != "INSPECTOR" and doc["user_id"] != g.user["user_id"]):
        return None
    return doc


@bp.get("")
@login_required(verified=False)
def list_prescriptions():
    docs = mongo().prescriptions.find({"user_id": g.user["user_id"]}, {"ocr_text_enc": 0}).sort("uploaded_at", -1).limit(50)
    out = []
    for d in docs:
        d["_id"] = str(d["_id"])
        d["image_id"] = str(d["image_id"])
        out.append(d)
    return jsonify(out)


@bp.get("/<pid>")
@login_required(verified=False)
def get_prescription(pid):
    doc = _own(pid)
    if not doc:
        return jsonify(error="Not found"), 404
    return jsonify(_id=pid, ocr_text=decrypt(doc["ocr_text_enc"]).decode(),
                   extracted_medicines=doc["extracted_medicines"], confirmed_by_user=doc["confirmed_by_user"],
                   uploaded_at=doc["uploaded_at"])


@bp.get("/<pid>/image")
@login_required(verified=False)
def image(pid):
    doc = _own(pid)
    if not doc:
        return jsonify(error="Not found"), 404
    gf = gridfs().get(doc["image_id"])
    return send_file(io.BytesIO(decrypt(gf.read())), mimetype=gf.content_type)


@bp.post("/<pid>/confirm")
@login_required(verified=False)
def confirm(pid):
    """User confirms (and may correct) the medicines OCR found - OCR is assistive only."""
    doc = _own(pid)
    if not doc:
        return jsonify(error="Not found"), 404
    ids = (request.get_json(silent=True) or {}).get("medicine_ids")
    update = {"confirmed_by_user": True, "confirmed_at": datetime.now(timezone.utc)}
    if isinstance(ids, list):
        update["confirmed_medicine_ids"] = [int(i) for i in ids if str(i).isdigit()]
    mongo().prescriptions.update_one({"_id": doc["_id"]}, {"$set": update})
    return jsonify(prescription_id=pid, confirmed_by_user=True)
