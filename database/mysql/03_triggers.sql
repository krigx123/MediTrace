USE meditrace;
-- The application sets @app_user_id on its connection so audits know who acted.
DROP TRIGGER IF EXISTS trg_stock_audit_ins;
DROP TRIGGER IF EXISTS trg_stock_audit_upd;
DROP TRIGGER IF EXISTS trg_batch_immutable;
DELIMITER //
CREATE TRIGGER trg_stock_audit_ins AFTER INSERT ON STOCK
FOR EACH ROW
BEGIN
  INSERT INTO STOCK_AUDIT (stock_id, change_type, old_quantity, new_quantity, changed_by)
  VALUES (NEW.stock_id, 'INSERT', NULL, NEW.quantity_available, @app_user_id);
END//

CREATE TRIGGER trg_stock_audit_upd AFTER UPDATE ON STOCK
FOR EACH ROW
BEGIN
  IF OLD.quantity_available <> NEW.quantity_available THEN
    INSERT INTO STOCK_AUDIT (stock_id, change_type, old_quantity, new_quantity, changed_by)
    VALUES (NEW.stock_id, 'UPDATE', OLD.quantity_available, NEW.quantity_available, @app_user_id);
  END IF;
END//

-- The on-chain fingerprint can never be rewritten through the application.
CREATE TRIGGER trg_batch_immutable BEFORE UPDATE ON BATCH
FOR EACH ROW
BEGIN
  IF NEW.batch_hash <> OLD.batch_hash OR NEW.reg_tx_hash <> OLD.reg_tx_hash OR NEW.batch_no <> OLD.batch_no THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'batch_no, batch_hash and reg_tx_hash are immutable';
  END IF;
END//
DELIMITER ;

DROP TRIGGER IF EXISTS trg_audit_no_update;
DROP TRIGGER IF EXISTS trg_audit_no_delete;
DELIMITER //
CREATE TRIGGER trg_audit_no_update BEFORE UPDATE ON STOCK_AUDIT
FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'STOCK_AUDIT is append-only'//
CREATE TRIGGER trg_audit_no_delete BEFORE DELETE ON STOCK_AUDIT
FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'STOCK_AUDIT is append-only'//
DELIMITER ;
