"""End-to-end smoke tests against the live stack (MySQL + MongoDB + Hardhat) with seeded data.

    cd backend && python manage.py reset && python -m pytest -q tests
"""
import pytest

from app import app

PW = "Meditrace@123"
USERS = ["sunrise", "karnamed", "careplus", "seva", "inspector", "quickmeds"]


@pytest.fixture(scope="module")
def c():
    return app.test_client()


def token(c, user):
    r = c.post("/api/auth/login", json={"username": user, "password": PW})
    assert r.status_code == 200, r.json
    return {"Authorization": "Bearer " + r.json["token"]}


def test_health(c):
    h = c.get("/api/health").json
    assert h["mysql"] and h["mongodb"] and h["blockchain"]["contract_deployed"]


def test_wrong_password_rejected(c):
    assert c.post("/api/auth/login", json={"username": "careplus", "password": "nope12345"}).status_code == 401


@pytest.mark.parametrize("user", USERS)
def test_dashboard_for_every_role(c, user):
    assert c.get("/api/dashboard", headers=token(c, user)).status_code == 200


@pytest.mark.parametrize("code,expected", [("SP-PCM-2601", "GENUINE"), ("FAKE-0000", "UNKNOWN"), ("SP-PCM-2603", "TAMPERED")])
def test_verification(c, code, expected):
    assert c.post("/api/verify", json={"code": code}).json["result"] == expected


def test_duplicate_label_detected(c):
    r = c.post("/api/verify", headers=token(c, "greencross"), json={"code": "SP-ALP-2601"})
    assert r.json["result"] == "DUPLICATE"


def test_transfer_more_than_held_is_rejected(c):
    r = c.post("/api/transfers", headers=token(c, "careplus"), json={"batch_no": "SP-PCM-2601", "to_org_id": 8, "quantity": 10 ** 6})
    assert r.status_code in (400, 422)


def test_duplicate_batch_rejected(c):
    meds = c.get("/api/medicines?mine=1", headers=token(c, "sunrise")).json
    r = c.post("/api/batches", headers=token(c, "sunrise"), json={
        "medicine_id": meds[0]["medicine_id"], "batch_no": "SP-PCM-2601", "mfg_date": "2026-01-01",
        "expiry_date": "2030-01-01", "quantity_produced": 10})
    assert r.status_code == 409


def test_unverified_org_cannot_transact(c):
    r = c.post("/api/transfers", headers=token(c, "quickmeds"), json={"batch_no": "SP-PCM-2601", "to_org_id": 8, "quantity": 1})
    assert r.status_code == 403


def test_restricted_schedule_cannot_be_listed(c):
    h = token(c, "wellcare")
    stock = {s["batch_no"]: s for s in c.get("/api/stock", headers=h).json}
    r = c.post("/api/donations/listings", headers=h, json={"stock_id": stock["SP-AMX-2601"]["stock_id"], "quantity_offered": 1})
    assert r.status_code == 422


def test_ngo_candidates_ranked_by_distance(c):
    h = token(c, "hope")
    reqs = c.get("/api/donations/requests", headers=h).json
    cands = c.get(f"/api/donations/requests/{reqs[0]['request_id']}/candidates", headers=h).json
    d = [x["distance_km"] for x in cands if x["distance_km"] is not None]
    assert d == sorted(d)


@pytest.mark.parametrize("user", ["careplus", "inspector", "sunrise", "seva", "karnamed"])
def test_every_report_runs_for_every_role(c, user):
    h = token(c, user)
    catalog = c.get("/api/reports", headers=h).json
    assert catalog
    for rep in catalog:
        r = c.post(f"/api/reports/{rep['id']}", headers=h, json={})
        assert r.status_code == 200, (rep["id"], r.json)


def test_report_scope_and_validation(c):
    h = token(c, "careplus")
    rows = c.post("/api/reports/near_expiry", headers=h, json={"days": 120}).json["rows"]
    assert rows and {r["org_name"] for r in rows} == {"CarePlus Pharmacy"}
    assert c.post("/api/reports/near_expiry", headers=h, json={"days": "x"}).status_code == 400
    assert c.post("/api/reports/units_by_type", headers=h, json={}).status_code == 404   # inspector-only report
    csv_text = c.post("/api/reports/units_by_medicine/csv", headers=h, json={}).data.decode()
    assert csv_text.startswith("MediTrace report")


def test_forecast_flags_slow_moving_stock(c):
    f = c.get("/api/forecast", headers=token(c, "greencross")).json
    by_batch = {r["batch_no"]: r for r in f["rows"]}
    assert by_batch["SP-CTZ-2601"]["risk"] == "HIGH"          # 1 unit/day, 75 days left
    assert by_batch["SP-PCM-2602"]["risk"] == "LOW"           # fast seller, long shelf life
    assert f["summary"]["units_at_risk"] > 0


def test_two_step_registration(c):
    """Sign up with basics only; the inspector can't verify until licence + location are submitted."""
    import time
    tag = str(int(time.time() * 1000))[-8:]
    r = c.post("/api/auth/register", json={"org_name": "Two Step Chemists", "org_type": "PHARMACY", "city": "Mysuru",
                                           "username": f"twostep{tag}", "email": f"twostep{tag}@example.org", "password": "Twostep123"})
    assert r.status_code == 201, r.json
    org_id, h = r.json["org_id"], {"Authorization": "Bearer " + r.json["token"]}
    insp = {"Authorization": "Bearer " + c.post("/api/auth/login", json={"username": "inspector", "password": PW}).json["token"]}
    assert c.post(f"/api/orgs/{org_id}/verification", json={"status": "VERIFIED"}, headers=insp).status_code == 409
    assert c.post("/api/auth/verification", json={"licence_no": "x"}, headers=h).status_code == 400
    ok = c.post("/api/auth/verification", headers=h, json={
        "licence_no": f"KA-RET-{tag}", "address": "12 Sayyaji Rao Road", "city": "Mysuru", "state": "Karnataka",
        "contact_email": "hello@twostep.example.org", "latitude": 12.3051, "longitude": 76.6551})
    assert ok.status_code == 200, ok.json
    assert c.post(f"/api/orgs/{org_id}/verification", json={"status": "VERIFIED"}, headers=insp).status_code == 200


def test_console_is_inspector_only_and_blocks_server_commands(c):
    insp = {"Authorization": "Bearer " + c.post("/api/auth/login", json={"username": "inspector", "password": PW}).json["token"]}
    pharm = {"Authorization": "Bearer " + c.post("/api/auth/login", json={"username": "careplus", "password": PW}).json["token"]}
    assert c.post("/api/console/sql", json={"sql": "SELECT 1;"}, headers=pharm).status_code == 403
    out = c.post("/api/console/sql", json={"sql": "SELECT 1 AS one; DROP DATABASE meditrace;"}, headers=insp).json["blocks"]
    assert "1 row in set" in out[0]["text"] and out[1]["kind"] == "error"
