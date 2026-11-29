"""Prescription upload -> OCR (Tesseract) -> fuzzy medicine matching (rapidfuzz) -> nearby stock.

The image and the raw OCR text are encrypted with AES-256-GCM before they are
stored in MongoDB (GridFS); nothing from a prescription ever goes on-chain.
"""
import io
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
MATCH_THRESHOLD = 60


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


def match_medicines(text):
    meds = query("SELECT medicine_id, brand_name, generic_name, strength FROM MEDICINE")
    lines = [l.strip() for l in text.splitlines() if len(l.strip()) >= 3]
    found = {}
    for line in lines:
        low = line.lower()
        for m in meds:
            for name in (m["brand_name"], m["generic_name"]):
                score = fuzz.partial_ratio(name.lower(), low) if len(low) >= len(name) else fuzz.ratio(name.lower(), low)
                if score >= MATCH_THRESHOLD and score > found.get(m["medicine_id"], {}).get("score", 0):
                    found[m["medicine_id"]] = {"raw_name": line[:80], "matched_medicine_id": m["medicine_id"],
                                               "matched_name": f"{m['brand_name']} ({m['generic_name']} {m['strength'] or ''})".strip(),
                                               "score": score, "confidence": round(score / 100, 2)}
    return sorted(found.values(), key=lambda x: -x["score"])


def nearby_stock(medicine_ids, origin):
    if not medicine_ids:
        return []
    marks = ",".join(["%s"] * len(medicine_ids))
    rows = query(f"""SELECT h.org_id, h.org_name, h.brand_name, b.medicine_id, SUM(h.quantity_available) AS units,
                            MIN(h.days_to_expiry) AS soonest_expiry_days
                     FROM v_current_holdings h JOIN BATCH b ON b.batch_id = h.batch_id
                     WHERE h.org_type = 'PHARMACY' AND h.days_to_expiry > 0 AND b.status = 'ACTIVE'
                       AND b.medicine_id IN ({marks})
                     GROUP BY h.org_id, h.org_name, h.brand_name, b.medicine_id""", tuple(medicine_ids))
    dist = rank_orgs_by_distance(origin, {r["org_id"] for r in rows})
    for r in rows:
        r["distance_km"] = dist.get(r["org_id"])
    return sorted(rows, key=lambda r: r["distance_km"] if r["distance_km"] is not None else 1e9)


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
                   nearby_stock=nearby_stock([e["matched_medicine_id"] for e in extracted], origin)), 201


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
