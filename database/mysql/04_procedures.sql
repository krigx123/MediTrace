USE meditrace;
DROP PROCEDURE IF EXISTS sp_transfer_custody;
DROP PROCEDURE IF EXISTS sp_generate_expiry_alerts;
DROP PROCEDURE IF EXISTS sp_match_redistribution;
DELIMITER //

-- Moves units of a batch between organisations. Only the current holder can
-- send and never more than it holds. Must be called inside a transaction;
-- the caller commits only after the blockchain transaction succeeded.
CREATE PROCEDURE sp_transfer_custody(
  IN p_batch_id INT, IN p_from_org INT, IN p_to_org INT,
  IN p_qty INT, IN p_tx_hash CHAR(66), OUT p_transfer_id INT)
BEGIN
  DECLARE v_have INT DEFAULT NULL;
  DECLARE v_status VARCHAR(10);

  IF p_qty IS NULL OR p_qty <= 0 THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Quantity must be positive';
  END IF;
  IF p_from_org = p_to_org THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Sender and receiver must differ';
  END IF;
  SELECT status INTO v_status FROM BATCH WHERE batch_id = p_batch_id;
  IF v_status IS NULL THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Unknown batch';
  ELSEIF v_status = 'RECALLED' THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Batch is recalled and cannot be transferred';
  END IF;

  SELECT quantity_available INTO v_have
  FROM STOCK WHERE batch_id = p_batch_id AND org_id = p_from_org
  FOR UPDATE;                                       -- row lock prevents double spending

  IF v_have IS NULL OR v_have = 0 THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Sender is not a current holder of this batch';
  ELSEIF v_have < p_qty THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Transfer quantity exceeds available stock';
  END IF;

  UPDATE STOCK SET quantity_available = quantity_available - p_qty
  WHERE batch_id = p_batch_id AND org_id = p_from_org;

  INSERT INTO STOCK (batch_id, org_id, quantity_available) VALUES (p_batch_id, p_to_org, p_qty)
  ON DUPLICATE KEY UPDATE quantity_available = quantity_available + VALUES(quantity_available);

  INSERT INTO CUSTODY_TRANSFER (batch_id, from_org_id, to_org_id, quantity, tx_hash, status)
  VALUES (p_batch_id, p_from_org, p_to_org, p_qty, p_tx_hash, 'CONFIRMED');
  SET p_transfer_id = LAST_INSERT_ID();
END//

-- Inserts one alert per (stock, level) when stock enters the 90/60/30-day window.
CREATE PROCEDURE sp_generate_expiry_alerts()
BEGIN
  INSERT IGNORE INTO EXPIRY_ALERT (stock_id, alert_level, generated_on)
  SELECT s.stock_id, lv.level, CURDATE()
  FROM STOCK s
  JOIN BATCH b ON b.batch_id = s.batch_id
  JOIN (SELECT 30 AS level UNION ALL SELECT 60 UNION ALL SELECT 90) lv
       ON DATEDIFF(b.expiry_date, CURDATE()) BETWEEN 0 AND lv.level
  WHERE s.quantity_available > 0 AND b.status = 'ACTIVE';

  -- alerts on stock that has expired or been emptied are closed
  UPDATE EXPIRY_ALERT ea
  JOIN STOCK s ON s.stock_id = ea.stock_id
  JOIN BATCH b ON b.batch_id = s.batch_id
  SET ea.status = 'CLOSED'
  WHERE ea.status <> 'CLOSED' AND (s.quantity_available = 0 OR b.expiry_date < CURDATE());
END//

-- Matches a listing to an NGO request while enforcing the donation-safety rules.
CREATE PROCEDURE sp_match_redistribution(
  IN p_listing_id INT, IN p_request_id INT, IN p_qty INT, IN p_distance_km DECIMAL(7,2),
  OUT p_redistribution_id INT)
BEGIN
  DECLARE v_listing_med INT; DECLARE v_request_med INT;
  DECLARE v_offered INT; DECLARE v_needed INT;
  DECLARE v_l_status VARCHAR(10); DECLARE v_r_status VARCHAR(10);
  DECLARE v_allowed BOOLEAN; DECLARE v_min_life INT; DECLARE v_days INT;
  DECLARE v_already_l INT; DECLARE v_already_r INT;

  SELECT b.medicine_id, l.quantity_offered, l.status, r.donation_allowed, r.min_shelf_life_days,
         DATEDIFF(b.expiry_date, CURDATE())
    INTO v_listing_med, v_offered, v_l_status, v_allowed, v_min_life, v_days
  FROM DONATION_LISTING l
  JOIN STOCK s ON s.stock_id = l.stock_id
  JOIN BATCH b ON b.batch_id = s.batch_id
  JOIN MEDICINE m ON m.medicine_id = b.medicine_id
  JOIN SCHEDULE_RULE r ON r.schedule_code = m.schedule_code
  WHERE l.listing_id = p_listing_id
  FOR UPDATE;

  SELECT medicine_id, quantity_needed, status INTO v_request_med, v_needed, v_r_status
  FROM DONATION_REQUEST WHERE request_id = p_request_id FOR UPDATE;

  IF v_listing_med IS NULL OR v_request_med IS NULL THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Listing or request not found';
  END IF;
  IF v_l_status <> 'OPEN' OR v_r_status NOT IN ('OPEN','PARTIAL') THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Listing or request is no longer open';
  END IF;
  IF v_listing_med <> v_request_med THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Listing and request are for different medicines';
  END IF;
  IF NOT v_allowed THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Donation blocked: restricted drug schedule';
  END IF;
  IF v_days < v_min_life THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Donation blocked: remaining shelf life below minimum';
  END IF;

  SELECT COALESCE(SUM(quantity_matched),0) INTO v_already_l FROM REDISTRIBUTION
   WHERE listing_id = p_listing_id AND status <> 'CANCELLED';
  SELECT COALESCE(SUM(quantity_matched),0) INTO v_already_r FROM REDISTRIBUTION
   WHERE request_id = p_request_id AND status <> 'CANCELLED';
  IF p_qty IS NULL OR p_qty <= 0 OR p_qty > v_offered - v_already_l OR p_qty > v_needed - v_already_r THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Matched quantity exceeds what is offered or needed';
  END IF;

  INSERT INTO REDISTRIBUTION (listing_id, request_id, quantity_matched, distance_km)
  VALUES (p_listing_id, p_request_id, p_qty, p_distance_km);
  SET p_redistribution_id = LAST_INSERT_ID();

  UPDATE DONATION_LISTING SET status = IF(v_already_l + p_qty >= v_offered, 'MATCHED', 'OPEN')
   WHERE listing_id = p_listing_id;
  UPDATE DONATION_REQUEST SET status = IF(v_already_r + p_qty >= v_needed, 'MATCHED', 'PARTIAL')
   WHERE request_id = p_request_id;
END//
DELIMITER ;
