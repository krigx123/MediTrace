USE meditrace;

-- Derived attributes days_to_expiry and expiry_status are computed, never stored.
CREATE OR REPLACE VIEW v_batch_status AS
SELECT b.batch_id, b.batch_no, b.medicine_id, m.brand_name, m.generic_name, m.schedule_code,
       b.mfg_date, b.expiry_date, b.quantity_produced, b.status,
       DATEDIFF(b.expiry_date, CURDATE()) AS days_to_expiry,
       CASE WHEN b.status = 'RECALLED'                       THEN 'RECALLED'
            WHEN b.expiry_date <  CURDATE()                  THEN 'EXPIRED'
            WHEN DATEDIFF(b.expiry_date, CURDATE()) <= 90    THEN 'NEAR_EXPIRY'
            ELSE 'VALID' END AS expiry_status
FROM BATCH b JOIN MEDICINE m ON m.medicine_id = b.medicine_id;

-- Who holds what right now
CREATE OR REPLACE VIEW v_current_holdings AS
SELECT s.stock_id, s.batch_id, b.batch_no, m.brand_name, o.org_id, o.org_name, o.org_type,
       s.quantity_available, b.expiry_date, DATEDIFF(b.expiry_date, CURDATE()) AS days_to_expiry
FROM STOCK s
JOIN BATCH b         ON b.batch_id    = s.batch_id
JOIN MEDICINE m      ON m.medicine_id = b.medicine_id
JOIN ORGANIZATIONS o ON o.org_id      = s.org_id
WHERE s.quantity_available > 0;

-- Listings that pass the donation-safety rules (schedule + remaining shelf life)
CREATE OR REPLACE VIEW v_donatable_listings AS
SELECT l.listing_id, l.stock_id, l.quantity_offered, l.listed_on,
       s.org_id AS donor_org_id, o.org_name AS donor_name,
       b.batch_id, b.batch_no, m.medicine_id, m.brand_name, m.schedule_code,
       DATEDIFF(b.expiry_date, CURDATE()) AS days_to_expiry
FROM DONATION_LISTING l
JOIN STOCK s          ON s.stock_id      = l.stock_id
JOIN ORGANIZATIONS o  ON o.org_id        = s.org_id
JOIN BATCH b          ON b.batch_id      = s.batch_id
JOIN MEDICINE m       ON m.medicine_id   = b.medicine_id
JOIN SCHEDULE_RULE r  ON r.schedule_code = m.schedule_code
WHERE l.status = 'OPEN'
  AND b.status = 'ACTIVE'
  AND r.donation_allowed = TRUE
  AND DATEDIFF(b.expiry_date, CURDATE()) >= r.min_shelf_life_days;

-- Net units sold / dispensed per stock line in the last 30 days (derived, never stored):
-- every decrease recorded by the audit trigger, minus what left through custody transfers.
CREATE OR REPLACE VIEW v_consumption_30d AS
SELECT s.stock_id, s.org_id, s.batch_id,
       GREATEST(COALESCE(dec_.units, 0) - COALESCE(out_.units, 0), 0) AS units_30d,
       ROUND(GREATEST(COALESCE(dec_.units, 0) - COALESCE(out_.units, 0), 0) / 30, 2) AS daily_rate
FROM STOCK s
LEFT JOIN (SELECT a.stock_id, SUM(a.old_quantity - a.new_quantity) AS units
           FROM STOCK_AUDIT a
           WHERE a.change_type = 'UPDATE' AND a.new_quantity < a.old_quantity
             AND a.changed_at >= NOW() - INTERVAL 30 DAY
           GROUP BY a.stock_id) dec_ ON dec_.stock_id = s.stock_id
LEFT JOIN (SELECT t.batch_id, t.from_org_id, SUM(t.quantity) AS units
           FROM CUSTODY_TRANSFER t
           WHERE t.transfer_time >= NOW() - INTERVAL 30 DAY
           GROUP BY t.batch_id, t.from_org_id) out_ ON out_.batch_id = s.batch_id AND out_.from_org_id = s.org_id;

-- Baseline waste-risk forecast: units expected to remain unsold on the expiry date
-- if the last 30 days' average rate continues.
CREATE OR REPLACE VIEW v_waste_forecast AS
SELECT s.stock_id, o.org_id, o.org_name, o.org_type, b.batch_no, m.brand_name, m.schedule_code,
       r.donation_allowed, r.min_shelf_life_days, s.quantity_available,
       DATEDIFF(b.expiry_date, CURDATE()) AS days_left, c.daily_rate,
       LEAST(s.quantity_available, ROUND(c.daily_rate * GREATEST(DATEDIFF(b.expiry_date, CURDATE()), 0))) AS projected_sales,
       s.quantity_available - LEAST(s.quantity_available, ROUND(c.daily_rate * GREATEST(DATEDIFF(b.expiry_date, CURDATE()), 0))) AS projected_surplus
FROM STOCK s
JOIN v_consumption_30d c ON c.stock_id = s.stock_id
JOIN BATCH b          ON b.batch_id      = s.batch_id
JOIN MEDICINE m       ON m.medicine_id   = b.medicine_id
JOIN SCHEDULE_RULE r  ON r.schedule_code = m.schedule_code
JOIN ORGANIZATIONS o  ON o.org_id        = s.org_id
WHERE s.quantity_available > 0 AND b.status = 'ACTIVE' AND o.org_type IN ('PHARMACY', 'NGO_CLINIC');
