-- =====================================================================
-- MediTrace - Component 4 Test, Part A: SQL queries (MySQL 8.x)
-- Database: meditrace (load database/mysql/*.sql and `python manage.py seed` first)
-- Each block starts with "-- @Qn | title"; run_component4.py runs them one by one.
-- =====================================================================
USE meditrace;

-- @Q1 | Provenance timeline of one batch (multi-table join with role-named FKs)
SELECT t.transfer_time, fo.org_name AS from_org, tg.org_name AS to_org, t.quantity,
       LEFT(t.tx_hash, 18) AS tx_hash
FROM CUSTODY_TRANSFER t
JOIN BATCH b          ON b.batch_id = t.batch_id
JOIN ORGANIZATIONS fo ON fo.org_id  = t.from_org_id
JOIN ORGANIZATIONS tg ON tg.org_id  = t.to_org_id
WHERE b.batch_no = 'SP-PCM-2601'
ORDER BY t.transfer_time, t.transfer_id;

-- @Q2 | Current holders of a batch (who still has units right now)
SELECT o.org_name, o.org_type, s.quantity_available
FROM STOCK s
JOIN BATCH b         ON b.batch_id = s.batch_id
JOIN ORGANIZATIONS o ON o.org_id   = s.org_id
WHERE b.batch_no = 'SP-PCM-2601' AND s.quantity_available > 0
ORDER BY s.quantity_available DESC;

-- @Q3 | Stock expiring in the next 60 days, soonest first (date arithmetic)
SELECT m.brand_name, b.batch_no, o.org_name, s.quantity_available,
       DATEDIFF(b.expiry_date, CURDATE()) AS days_left
FROM STOCK s
JOIN BATCH b         ON b.batch_id    = s.batch_id
JOIN MEDICINE m      ON m.medicine_id = b.medicine_id
JOIN ORGANIZATIONS o ON o.org_id      = s.org_id
WHERE s.quantity_available > 0
  AND b.expiry_date BETWEEN CURDATE() AND CURDATE() + INTERVAL 60 DAY
ORDER BY days_left, m.brand_name;

-- @Q4 | Units held per organisation type, only types holding 1000+ units (GROUP BY + HAVING)
SELECT o.org_type, COUNT(DISTINCT s.batch_id) AS batches, SUM(s.quantity_available) AS total_units
FROM STOCK s
JOIN ORGANIZATIONS o ON o.org_id = s.org_id
WHERE s.quantity_available > 0
GROUP BY o.org_type
HAVING SUM(s.quantity_available) >= 1000
ORDER BY total_units DESC;

-- @Q5 | Batches never transferred out of the manufacturer (correlated NOT EXISTS)
SELECT b.batch_no, m.brand_name, b.expiry_date
FROM BATCH b
JOIN MEDICINE m ON m.medicine_id = b.medicine_id
WHERE NOT EXISTS (SELECT 1 FROM CUSTODY_TRANSFER t WHERE t.batch_id = b.batch_id);

-- @Q6 | Open listings that are safe to donate (rules read from SCHEDULE_RULE, not hard-coded)
SELECT l.listing_id, m.brand_name, m.schedule_code, b.batch_no, l.quantity_offered,
       DATEDIFF(b.expiry_date, CURDATE()) AS days_left, r.min_shelf_life_days
FROM DONATION_LISTING l
JOIN STOCK s         ON s.stock_id      = l.stock_id
JOIN BATCH b         ON b.batch_id      = s.batch_id
JOIN MEDICINE m      ON m.medicine_id   = b.medicine_id
JOIN SCHEDULE_RULE r ON r.schedule_code = m.schedule_code
WHERE l.status = 'OPEN' AND b.status = 'ACTIVE'
  AND r.donation_allowed = TRUE
  AND DATEDIFF(b.expiry_date, CURDATE()) >= r.min_shelf_life_days;

-- @Q7 | Counterfeit alerts raised in the last 30 days, by type
SELECT alert_type, COUNT(*) AS alerts
FROM COUNTERFEIT_ALERT
WHERE raised_at >= NOW() - INTERVAL 30 DAY
GROUP BY alert_type
ORDER BY alerts DESC;

-- @Q8 | Audit trigger test: dispense 10 units, then read the row the trigger wrote
SET @sid := (SELECT s.stock_id FROM STOCK s JOIN BATCH b ON b.batch_id = s.batch_id
             JOIN ORGANIZATIONS o ON o.org_id = s.org_id
             WHERE b.batch_no = 'SP-PCM-2601' AND o.org_name = 'CarePlus Pharmacy');
UPDATE STOCK SET quantity_available = quantity_available - 10 WHERE stock_id = @sid;
SELECT audit_id, stock_id, change_type, old_quantity, new_quantity,
       new_quantity - old_quantity AS quantity_change, changed_at
FROM STOCK_AUDIT WHERE stock_id = @sid ORDER BY audit_id DESC LIMIT 1;

-- @Q9 | Business rules inside a stored procedure: over-quantity transfer is rejected
CALL sp_transfer_custody((SELECT batch_id FROM BATCH WHERE batch_no = 'SP-PCM-2601'),
                         (SELECT org_id FROM ORGANIZATIONS WHERE org_name = 'CarePlus Pharmacy'),
                         (SELECT org_id FROM ORGANIZATIONS WHERE org_name = 'Seva Health Trust'),
                         999999, CONCAT('0x', REPEAT('0', 64)), @tid);

-- @Q10 | Integrity constraints: a duplicate batch number is rejected by UNIQUE(batch_no)
INSERT INTO BATCH (medicine_id, batch_no, mfg_date, expiry_date, quantity_produced, batch_hash, reg_tx_hash, registered_by)
SELECT medicine_id, batch_no, mfg_date, expiry_date, 1, batch_hash, CONCAT('0x', REPEAT('f', 64)), registered_by
FROM BATCH WHERE batch_no = 'SP-PCM-2601';

-- @Q11 | Top pharmacy per medicine by units held (window function RANK)
SELECT brand_name, org_name, units
FROM (SELECT m.brand_name, o.org_name, SUM(s.quantity_available) AS units,
             RANK() OVER (PARTITION BY m.medicine_id ORDER BY SUM(s.quantity_available) DESC) AS rnk
      FROM STOCK s
      JOIN BATCH b         ON b.batch_id    = s.batch_id
      JOIN MEDICINE m      ON m.medicine_id = b.medicine_id
      JOIN ORGANIZATIONS o ON o.org_id      = s.org_id
      WHERE o.org_type = 'PHARMACY' AND s.quantity_available > 0
      GROUP BY m.medicine_id, m.brand_name, o.org_name) ranked
WHERE rnk = 1
ORDER BY units DESC;

-- @Q12 | Scheduled event + derived attributes: the nightly job and the alerts it produced
SELECT EVENT_NAME, STATUS, INTERVAL_VALUE, INTERVAL_FIELD, EVENT_DEFINITION
FROM information_schema.EVENTS WHERE EVENT_SCHEMA = 'meditrace';
CALL sp_generate_expiry_alerts();
SELECT ea.alert_level, COUNT(*) AS stock_lines, SUM(s.quantity_available) AS units
FROM EXPIRY_ALERT ea JOIN STOCK s ON s.stock_id = ea.stock_id
WHERE ea.status <> 'CLOSED'
GROUP BY ea.alert_level ORDER BY ea.alert_level;
