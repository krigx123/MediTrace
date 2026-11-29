USE meditrace;
SET GLOBAL event_scheduler = ON;
DROP EVENT IF EXISTS ev_daily_expiry_scan;
CREATE EVENT ev_daily_expiry_scan
  ON SCHEDULE EVERY 1 DAY STARTS (CURRENT_DATE + INTERVAL 1 DAY + INTERVAL 1 HOUR)
  COMMENT 'Flags stock entering the 90/60/30-day expiry windows'
  DO CALL sp_generate_expiry_alerts();
