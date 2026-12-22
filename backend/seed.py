"""Demo data. Every write goes through the real REST API (Flask test client), so
batch hashes are real SHA-256 values, transactions are real blockchain
transactions, and every stock change is audited by the MySQL triggers."""
import io
import os
import random
import time
from datetime import date, timedelta

import db

import pymysql
from PIL import Image, ImageDraw, ImageFont

import config
from app import app

T = date.today()
PW = config.DEMO_PASSWORD

ORGS = [
    # name, type, licence, city, lat, lng, admin username
    ("Sunrise Pharma Ltd", "MANUFACTURER", "KA-MFG-2019-0141", "Peenya, Bengaluru", 13.0285, 77.5197, "sunrise"),
    ("MedLife Generics Pvt Ltd", "MANUFACTURER", "KA-MFG-2020-0388", "Bommasandra, Bengaluru", 12.8166, 77.6930, "medlife"),
    ("KarnaMed Distributors", "DISTRIBUTOR", "KA-WHL-2021-1177", "Yeshwanthpur, Bengaluru", 13.0237, 77.5460, "karnamed"),
    ("SouthStar Pharma Logistics", "DISTRIBUTOR", "KA-WHL-2018-0923", "Whitefield, Bengaluru", 12.9698, 77.7500, "southstar"),
    ("CarePlus Pharmacy", "PHARMACY", "KA-RET-2022-5521", "Jayanagar, Bengaluru", 12.9250, 77.5938, "careplus"),
    ("WellCare Pharmacy", "PHARMACY", "KA-RET-2021-4410", "Indiranagar, Bengaluru", 12.9784, 77.6408, "wellcare"),
    ("GreenCross Pharmacy", "PHARMACY", "KA-RET-2023-6102", "Malleshwaram, Bengaluru", 13.0035, 77.5709, "greencross"),
    ("Seva Health Trust", "NGO_CLINIC", "NGO-KA-80G-2017-332", "Koramangala, Bengaluru", 12.9352, 77.6245, "seva"),
    ("Hope Rural Clinic", "NGO_CLINIC", "NGO-KA-12A-2019-871", "Kengeri, Bengaluru", 12.9081, 77.4823, "hope"),
    ("Asha Free Clinic", "NGO_CLINIC", "NGO-KA-12A-2020-415", "Hebbal, Bengaluru", 13.0358, 77.5970, "asha"),
    ("QuickMeds Pharmacy", "PHARMACY", "KA-RET-2026-7788", "BTM Layout, Bengaluru", 12.9166, 77.6101, "quickmeds"),  # stays PENDING
]

MEDICINES = {
    "sunrise": [
        ("Paracip 500", "Paracetamol", "500 mg", "Tablet", "OTC", "N02BE01"),
        ("Cetirin 10", "Cetirizine", "10 mg", "Tablet", "OTC", "R06AE07"),
        ("ORS-Plus", "Oral Rehydration Salts", "21 g", "Powder", "OTC", "A07CA"),
        ("Amoxil-S 500", "Amoxicillin", "500 mg", "Capsule", "H1", "J01CA04"),
        ("Alprazam 0.5", "Alprazolam", "0.5 mg", "Tablet", "X", "N05BA12"),
    ],
    "medlife": [
        ("Glucomet 500", "Metformin", "500 mg", "Tablet", "G", "A10BA02"),
        ("Vitacal D3", "Calcium + Vitamin D3", "500 mg", "Tablet", "OTC", "A12AX"),
        ("Salbu Inhaler", "Salbutamol", "100 mcg", "Inhaler", "H", "R03AC02"),
    ],
}

# batch_no, maker, brand, months since mfg, days to expiry, qty
BATCHES = [
    ("SP-PCM-2601", "sunrise", "Paracip 500", 20, 45, 5000),
    ("SP-PCM-2602", "sunrise", "Paracip 500", 4, 540, 8000),
    ("SP-CTZ-2601", "sunrise", "Cetirin 10", 22, 75, 3000),
    ("SP-CTZ-2602", "sunrise", "Cetirin 10", 23, 18, 1200),
    ("SP-ORS-2601", "sunrise", "ORS-Plus", 10, 380, 4000),
    ("SP-AMX-2601", "sunrise", "Amoxil-S 500", 18, 50, 2500),
    ("SP-ALP-2601", "sunrise", "Alprazam 0.5", 6, 400, 600),
    ("ML-MET-2601", "medlife", "Glucomet 500", 21, 60, 6000),
    ("ML-VIT-2601", "medlife", "Vitacal D3", 8, 300, 3500),
    ("ML-SAL-2601", "medlife", "Salbu Inhaler", 15, 85, 900),
    ("SP-PCM-2603", "sunrise", "Paracip 500", 2, 700, 2000),  # will be tampered with directly in MySQL
]

# batch_no, from, to, qty
TRANSFERS = [
    ("SP-PCM-2601", "sunrise", "karnamed", 3000), ("SP-PCM-2601", "karnamed", "careplus", 1200),
    ("SP-PCM-2601", "karnamed", "wellcare", 800), ("SP-PCM-2602", "sunrise", "southstar", 5000),
    ("SP-PCM-2602", "southstar", "greencross", 1500), ("SP-PCM-2602", "southstar", "careplus", 1000),
    ("SP-CTZ-2601", "sunrise", "karnamed", 2000), ("SP-CTZ-2601", "karnamed", "wellcare", 900),
    ("SP-CTZ-2601", "karnamed", "greencross", 600), ("SP-CTZ-2602", "sunrise", "southstar", 1000),
    ("SP-CTZ-2602", "southstar", "careplus", 400), ("SP-ORS-2601", "sunrise", "karnamed", 2500),
    ("SP-ORS-2601", "karnamed", "careplus", 700), ("SP-AMX-2601", "sunrise", "southstar", 2000),
    ("SP-AMX-2601", "southstar", "wellcare", 600), ("ML-MET-2601", "medlife", "southstar", 4000),
    ("ML-MET-2601", "southstar", "careplus", 1500), ("ML-MET-2601", "southstar", "greencross", 1000),
    ("ML-VIT-2601", "medlife", "karnamed", 2000), ("ML-VIT-2601", "karnamed", "wellcare", 800),
    ("ML-SAL-2601", "medlife", "karnamed", 600), ("ML-SAL-2601", "karnamed", "greencross", 200),
    ("SP-PCM-2603", "sunrise", "karnamed", 1000),
]


# Average units dispensed per day at each pharmacy stock line during the replayed history.
# Chosen so that some lines will sell out in time and others are forecast to expire unsold.
DAILY_SALES = {
    ("careplus", "SP-PCM-2601"): 9, ("careplus", "SP-PCM-2602"): 12, ("careplus", "SP-CTZ-2602"): 4,
    ("careplus", "SP-ORS-2601"): 3, ("careplus", "ML-MET-2601"): 15,
    ("wellcare", "SP-PCM-2601"): 5, ("wellcare", "SP-CTZ-2601"): 3, ("wellcare", "SP-AMX-2601"): 6, ("wellcare", "ML-VIT-2601"): 2,
    ("greencross", "SP-PCM-2602"): 10, ("greencross", "SP-CTZ-2601"): 1, ("greencross", "ML-MET-2601"): 8, ("greencross", "ML-SAL-2601"): 1,
}
HISTORY_DAYS = 44


def at_day(offset, hour=11):
    """Simulated MySQL clock: `offset` days from today (negative = past)."""
    d = T + timedelta(days=offset)
    db.SIMULATED_NOW = int(time.mktime((d.year, d.month, d.day, hour, 0, 0, 0, 0, -1)))


class Client:
    def __init__(self):
        self.c = app.test_client()
        self.tokens = {}

    def login(self, username):
        if username not in self.tokens:
            pw = config.INSPECTOR_PASSWORD if username == "inspector" else PW
            r = self.c.post("/api/auth/login", json={"username": username, "password": pw})
            assert r.status_code == 200, r.json
            self.tokens[username] = r.json["token"]
        return {"Authorization": "Bearer " + self.tokens[username]}

    def call(self, method, url, user=None, expect=(200, 201), **kw):
        headers = self.login(user) if user else {}
        r = getattr(self.c, method)(url, headers=headers, **kw)
        if r.status_code not in expect:
            raise RuntimeError(f"{method.upper()} {url} -> {r.status_code}: {r.json}")
        return r.json


def prescription_image():
    img = Image.new("RGB", (1400, 900), "white")
    d = ImageDraw.Draw(img)
    font = None
    for path in ("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
                 "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        if os.path.exists(path):
            font = ImageFont.truetype(path, 44)
            break
    font = font or ImageFont.load_default()
    lines = ["Dr. A. Rao, MBBS - City Health Clinic", "Date: " + T.isoformat(), "",
             "Rx", "1. Paracip 500 tablet  1-0-1 x 5 days", "2. Cetirin 10 tablet  0-0-1 x 3 days",
             "3. ORS-Plus sachet after each loose stool", "", "Review after one week"]
    for i, line in enumerate(lines):
        d.text((80, 60 + i * 85), line, fill="black", font=font)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf


def run():
    api = Client()
    root = pymysql.connect(host=config.MYSQL["host"], port=config.MYSQL["port"], user=config.MYSQL_ROOT_USER,
                           password=config.MYSQL_ROOT_PASSWORD, database=config.MYSQL["database"], autocommit=True)

    at_day(-60, 10)
    org_ids = {}
    for name, typ, lic, city, lat, lng, user in ORGS:
        # Step 1: basic sign-up (name, type, city, admin account)
        r = api.call("post", "/api/auth/register", json={
            "org_name": name, "org_type": typ, "city": "Bengaluru",
            "username": user, "email": f"admin@{user}.example.org", "password": PW})
        org_ids[user] = r["org_id"]
        api.tokens[user] = r["token"]
        # Step 2: verification details submitted after the account exists
        api.call("post", "/api/auth/verification", user=user, json={
            "licence_no": lic, "address": city.split(",")[0].strip(), "city": "Bengaluru", "state": "Karnataka",
            "contact_email": f"{user}@example.org", "latitude": lat, "longitude": lng})
    # One organisation that has only done step 1 (shows "details missing" in the inspector's queue)
    r = api.call("post", "/api/auth/register", json={
        "org_name": "NewLeaf Chemists", "org_type": "PHARMACY", "city": "Bengaluru",
        "username": "newleaf", "email": "admin@newleaf.example.org", "password": PW})
    print(f"  {len(org_ids)} organisations registered")

    # Regulator inspector (no organisation) - created directly: inspectors are not self-registered
    from security import hash_password
    with root.cursor() as cur:
        cur.execute("INSERT INTO USER_ACCOUNT (org_id, username, email, password_hash, role) VALUES (NULL,%s,%s,%s,'INSPECTOR')",
                    ("inspector", "inspector@cdsco.example.gov.in", hash_password(config.INSPECTOR_PASSWORD)))
    for user, oid in org_ids.items():
        if user not in ("quickmeds",):
            api.call("post", f"/api/orgs/{oid}/verification", user="inspector", json={"status": "VERIFIED"})
    api.call("post", "/api/auth/users", user="careplus",
             json={"username": "careplus_staff", "email": "staff@careplus.example.org", "password": PW, "role": "STAFF"})
    print("  organisations verified by inspector")

    med_ids = {}
    for maker, meds in MEDICINES.items():
        for brand, generic, strength, form, sched, atc in meds:
            r = api.call("post", "/api/medicines", user=maker, json={
                "brand_name": brand, "generic_name": generic, "strength": strength, "dosage_form": form,
                "schedule_code": sched, "atc_code": atc})
            med_ids[brand] = r["medicine_id"]
    print(f"  {len(med_ids)} medicines")

    for i, (batch_no, maker, brand, months, days_left, qty) in enumerate(BATCHES):
        at_day(-58 + i // 4, 10 + i % 4)
        api.call("post", "/api/batches", user=maker, json={
            "medicine_id": med_ids[brand], "batch_no": batch_no, "mfg_date": (T - timedelta(days=30 * months)).isoformat(),
            "expiry_date": (T + timedelta(days=days_left)).isoformat(), "quantity_produced": qty})
    print(f"  {len(BATCHES)} batches registered on-chain")

    for i, (batch_no, frm, to, qty) in enumerate(TRANSFERS):
        at_day(-55 + i // 4, 9 + i % 4 * 2)
        api.call("post", "/api/transfers", user=frm, json={"batch_no": batch_no, "to_org_id": org_ids[to], "quantity": qty})
    print(f"  {len(TRANSFERS)} custody transfers recorded on-chain")

    # business rule demonstrations (expected to be rejected)
    api.call("post", "/api/transfers", user="careplus", expect=(400, 422),
             json={"batch_no": "SP-PCM-2601", "to_org_id": org_ids["seva"], "quantity": 99999})
    api.call("post", "/api/batches", user="sunrise", expect=(409,), json={
        "medicine_id": med_ids["Paracip 500"], "batch_no": "SP-PCM-2601", "mfg_date": T.isoformat(),
        "expiry_date": (T + timedelta(days=300)).isoformat(), "quantity_produced": 10})

    # daily pharmacy sales over the last HISTORY_DAYS days (each one audited by the stock trigger)
    rng = random.Random(2526)
    stock_ids = {}
    for user in {u for u, _ in DAILY_SALES}:
        for s_ in api.call("get", "/api/stock", user=user):
            stock_ids[(user, s_["batch_no"])] = s_["stock_id"]
    sold = 0
    for day in range(-HISTORY_DAYS, 0):
        for (user, batch_no), rate in DAILY_SALES.items():
            qty = max(0, round(rate * rng.uniform(0.4, 1.6)))
            if qty:
                at_day(day, rng.randint(9, 20))
                api.call("post", f"/api/stock/{stock_ids[(user, batch_no)]}/dispense", user=user, json={"quantity": qty})
                sold += qty
    print(f"  {HISTORY_DAYS} days of dispensing history replayed ({sold} units sold)")
    db.SIMULATED_NOW = None

    api.call("post", "/api/alerts/expiry/run", user="inspector")
    print("  expiry alerts generated")

    # pharmacies list near-expiry stock for donation
    for user, batch_no, qty in (("careplus", "SP-PCM-2601", 600), ("careplus", "ML-MET-2601", 500),
                                ("wellcare", "SP-CTZ-2601", 400), ("greencross", "SP-CTZ-2601", 300),
                                ("wellcare", "SP-PCM-2601", 300)):
        s = {x["batch_no"]: x for x in api.call("get", "/api/stock", user=user)}[batch_no]
        api.call("post", "/api/donations/listings", user=user, json={"stock_id": s["stock_id"], "quantity_offered": qty})
    # blocked listings: Schedule H1 antibiotic and a batch with 18 days left
    s = {x["batch_no"]: x for x in api.call("get", "/api/stock", user="wellcare")}["SP-AMX-2601"]
    api.call("post", "/api/donations/listings", user="wellcare", expect=(422,), json={"stock_id": s["stock_id"], "quantity_offered": 50})
    s = {x["batch_no"]: x for x in api.call("get", "/api/stock", user="careplus")}["SP-CTZ-2602"]
    api.call("post", "/api/donations/listings", user="careplus", expect=(422,), json={"stock_id": s["stock_id"], "quantity_offered": 50})

    for user, brand, qty in (("seva", "Paracip 500", 500), ("hope", "Cetirin 10", 350),
                             ("asha", "Glucomet 500", 300), ("hope", "Paracip 500", 250), ("asha", "Cetirin 10", 200)):
        api.call("post", "/api/donations/requests", user=user, json={"medicine_id": med_ids[brand], "quantity_needed": qty})
    m = api.call("post", "/api/donations/auto-match", user="inspector")
    print(f"  {len(m['matches'])} redistribution matches made (geo-ranked)")

    # ship two matches on-chain, mark one delivered
    reds = api.call("get", "/api/donations/redistributions", user="careplus")
    shipped = 0
    for r in reds:
        if r["status"] == "MATCHED" and shipped < 2:
            api.call("post", f"/api/donations/redistributions/{r['redistribution_id']}/ship", user="careplus")
            shipped += 1
            if shipped == 1:
                ngo_user = {v: k for k, v in org_ids.items()}[r["ngo_org_id"]]
                api.call("post", f"/api/donations/redistributions/{r['redistribution_id']}/receive", user=ngo_user)

    # scans: genuine, unknown, duplicate (cloned label) and tampering
    for code, user in (("SP-PCM-2601", "careplus"), ("MEDITRACE:ML-MET-2601", "greencross"),
                       ("SP-CTZ-2601", "wellcare"), ("SP-PCM-2602", None), ("ML-VIT-2601", "wellcare"),
                       ("FAKE-PCM-0001", "careplus"), ("XX-123-999", None),
                       ("SP-ALP-2601", "careplus"), ("ML-SAL-2601", "seva")):
        api.call("post", "/api/verify", user=user, json={"code": code})
    with root.cursor() as cur:   # simulate an insider editing the expiry date straight in MySQL
        cur.execute("UPDATE BATCH SET expiry_date = expiry_date + INTERVAL 365 DAY WHERE batch_no = 'SP-PCM-2603'")
    api.call("post", "/api/verify", user="karnamed", json={"code": "SP-PCM-2603"})
    print("  verification scans logged (genuine / unknown / duplicate / tampered)")

    r = api.c.post("/api/prescriptions", headers=api.login("seva"),
                   data={"image": (prescription_image(), "prescription.png", "image/png")},
                   content_type="multipart/form-data")
    print("  prescription OCR:", r.status_code, [e["matched_name"] for e in (r.json or {}).get("extracted_medicines", [])])
    # Recent sign-ups for the inspector's review queue (oldest submission = highest priority)
    for days, hour, (name, typ, lic, area, lat, lng, user) in (
            (-3, 16, ("FastRx Pharma", "PHARMACY", "KA-RET-2026-8120", "Banashankari", 12.9255, 77.5468, "fastrx")),
            (-2, 11, ("Jeevan Seva Trust Clinic", "NGO_CLINIC", "NGO-KA-12A-2026-311", "Yelahanka", 13.1007, 77.5963, "jeevan")),
            (-1, 15, ("CityCare Chemists", "PHARMACY", "KA-RET-2026-9031", "Indiranagar", 12.9784, 77.6408, "citycare"))):
        at_day(days, hour)
        r = api.call("post", "/api/auth/register", json={
            "org_name": name, "org_type": typ, "city": "Bengaluru",
            "username": user, "email": f"admin@{user}.example.org", "password": PW})
        api.tokens[user] = r["token"]
        api.call("post", "/api/auth/verification", user=user, json={
            "licence_no": lic, "address": area, "city": "Bengaluru", "state": "Karnataka",
            "contact_email": f"{user}@example.org", "latitude": lat, "longitude": lng})
        org_ids[user] = r["org_id"]
    at_day(-1, 18)
    api.call("post", f"/api/orgs/{org_ids['fastrx']}/verification", user="inspector",
             json={"status": "REJECTED", "note": "Licence number does not match the state drug controller register"})
    print("  review queue: 3 waiting, 1 rejected, 1 with details missing")
    db.SIMULATED_NOW = None
    root.close()
    shown = PW if config.SHOW_DEMO_LOGINS else "(DEMO_PASSWORD)"
    print(f"Seed complete. Log in with any of: {', '.join(list(org_ids) + ['newleaf'])} / password {shown}; inspector / "
          + ("same password" if config.INSPECTOR_PASSWORD == PW else "INSPECTOR_PASSWORD"))
