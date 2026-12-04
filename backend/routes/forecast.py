"""Waste-risk forecast: predicts how many units of each stock line will still be on the shelf
when it expires, from the line's own dispensing history.

Model: ordinary least-squares linear trend fitted to the last 30 days of daily net sales
(audited stock decreases minus custody transfers out), projected day by day until expiry and
clamped at zero. Lines with fewer than 7 days of sales fall back to the 30-day average from the
v_consumption_30d view. Forecasts are advisory: they drive recommendations and the optional
auto-listing of surplus for donation, never automatic stock changes.
"""
from datetime import date, timedelta

import numpy as np
from flask import Blueprint, g, jsonify, request

from db import execute, query
from security import login_required

bp = Blueprint("forecast", __name__, url_prefix="/api/forecast")
WINDOW = 30
DONATION_HORIZON = 120   # only stock within this many days of expiry is proposed for donation


def _series(stock_ids):
    """Daily net sales per stock line over the last WINDOW days -> {stock_id: np.array(WINDOW)}."""
    if not stock_ids:
        return {}
    marks = ",".join(["%s"] * len(stock_ids))
    dec = query(f"""SELECT a.stock_id, DATEDIFF(CURDATE(), DATE(a.changed_at)) AS ago, SUM(a.old_quantity - a.new_quantity) AS units
                    FROM STOCK_AUDIT a
                    WHERE a.stock_id IN ({marks}) AND a.change_type = 'UPDATE' AND a.new_quantity < a.old_quantity
                      AND a.changed_at >= CURDATE() - INTERVAL {WINDOW} DAY
                    GROUP BY a.stock_id, ago""", tuple(stock_ids))
    out = query(f"""SELECT s.stock_id, DATEDIFF(CURDATE(), DATE(t.transfer_time)) AS ago, SUM(t.quantity) AS units
                    FROM CUSTODY_TRANSFER t JOIN STOCK s ON s.batch_id = t.batch_id AND s.org_id = t.from_org_id
                    WHERE s.stock_id IN ({marks}) AND t.transfer_time >= CURDATE() - INTERVAL {WINDOW} DAY
                    GROUP BY s.stock_id, ago""", tuple(stock_ids))
    series = {sid: np.zeros(WINDOW) for sid in stock_ids}
    for rows, sign in ((dec, 1), (out, -1)):
        for r in rows:
            idx = WINDOW - int(r["ago"])          # 0 = oldest day, WINDOW-1 = yesterday, WINDOW = today
            if 0 <= idx < WINDOW:
                series[r["stock_id"]][idx] += sign * float(r["units"])
    for sid in series:
        series[sid] = np.clip(series[sid], 0, None)
    return series


def _project(y, days_left):
    """Fits y = a*t + b and sums the predicted (non-negative) daily sales over the next days_left days."""
    active = int((y > 0).sum())
    if active < 7:
        rate = float(y.mean())
        return rate * max(days_left, 0), rate, 0.0, "average"
    t = np.arange(len(y))
    a, b = np.polyfit(t, y, 1)
    future = a * np.arange(len(y), len(y) + max(days_left, 0)) + b
    return float(np.clip(future, 0, None).sum()), float(a * (len(y) - 1) + b), float(a), "linear trend"


def compute(org_id=None):
    rows = query("""SELECT * FROM v_waste_forecast WHERE (%s IS NULL OR org_id = %s) ORDER BY days_left""", (org_id, org_id))
    series = _series([r["stock_id"] for r in rows])
    listed = {r["stock_id"]: int(r["q"]) for r in query(
        """SELECT stock_id, SUM(quantity_offered) AS q FROM DONATION_LISTING WHERE status IN ('OPEN','MATCHED') GROUP BY stock_id""")}
    out = []
    for r in rows:
        qty, days = int(r["quantity_available"]), int(r["days_left"])
        sales, rate_now, trend, method = _project(series[r["stock_id"]], days)
        sales = min(qty, round(sales))
        surplus = qty - sales
        share = surplus / qty if qty else 0
        risk = "EXPIRED" if days < 0 else "HIGH" if share >= 0.5 else "MEDIUM" if share >= 0.15 else "LOW"
        already = listed.get(r["stock_id"], 0)
        donatable = bool(r["donation_allowed"]) and days >= int(r["min_shelf_life_days"])
        if risk in ("LOW",):
            advice = "On track to sell before expiry"
        elif days > DONATION_HORIZON:
            advice = f"Slow-moving: reduce re-orders; re-check in {days - DONATION_HORIZON} days before donating"
        elif donatable and surplus - already > 0:
            advice = f"List {surplus - already} units for donation now"
        elif donatable:
            advice = "Surplus already listed for donation"
        elif not r["donation_allowed"]:
            advice = f"Schedule {r['schedule_code']}: cannot be donated - return to distributor or prioritise dispensing"
        else:
            advice = "Too close to expiry to donate - prioritise dispensing / return"
        sell_out = (qty / rate_now) if rate_now > 0 else None
        out.append({**r, "daily_rate_now": round(rate_now, 2), "trend_per_day": round(trend, 3), "method": method,
                    "projected_sales": sales, "projected_surplus": surplus, "risk": risk, "already_listed": already,
                    "donatable": donatable, "advice": advice,
                    "sell_out_date": (date.today() + timedelta(days=round(sell_out))).isoformat() if sell_out else None,
                    "history": [round(v, 1) for v in series[r["stock_id"]]]})
    order = {"EXPIRED": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
    out.sort(key=lambda x: (order[x["risk"]], -x["projected_surplus"]))
    return out


@bp.get("")
@login_required(verified=False)
def forecast():
    rows = compute(None if g.user["role"] == "INSPECTOR" else g.user["org_id"])
    summary = {k: sum(1 for r in rows if r["risk"] == k) for k in ("HIGH", "MEDIUM", "LOW", "EXPIRED")}
    summary["units_at_risk"] = sum(r["projected_surplus"] for r in rows if r["risk"] in ("HIGH", "MEDIUM", "EXPIRED"))
    return jsonify(rows=rows, summary=summary, window_days=WINDOW)


@bp.post("/auto-list")
@login_required(org_types=["PHARMACY", "DISTRIBUTOR"])
def auto_list():
    """Automation: lists the forecast surplus of every donatable HIGH/MEDIUM-risk line in one step.
    Each listing still passes the same rule checks as a manual listing."""
    made = []
    for r in compute(g.user["org_id"]):
        qty = r["projected_surplus"] - r["already_listed"]
        if r["risk"] in ("HIGH", "MEDIUM") and r["donatable"] and qty > 0 and r["days_left"] <= DONATION_HORIZON:
            lid = execute("INSERT INTO DONATION_LISTING (stock_id, quantity_offered) VALUES (%s,%s)", (r["stock_id"], qty))
            execute("UPDATE EXPIRY_ALERT SET status = 'LISTED' WHERE stock_id = %s AND status IN ('OPEN','ACKNOWLEDGED')", (r["stock_id"],))
            made.append({"listing_id": lid, "batch_no": r["batch_no"], "brand_name": r["brand_name"], "quantity": qty})
    return jsonify(listings=made)
