-- Role-based access control (GRANT / REVOKE). The Flask API connects as
-- meditrace_app; the per-role database accounts are for direct analyst /
-- auditor access and demonstrate least privilege.
USE meditrace;
DROP ROLE IF EXISTS r_manufacturer, r_distributor, r_pharmacy, r_ngo, r_inspector, r_app;
CREATE ROLE r_manufacturer, r_distributor, r_pharmacy, r_ngo, r_inspector, r_app;

-- Supply-chain roles and inspectors may read everything; NGOs only what they need.
GRANT SELECT ON meditrace.* TO r_manufacturer, r_distributor, r_pharmacy, r_inspector;
GRANT SELECT ON meditrace.v_donatable_listings TO r_ngo;
GRANT SELECT ON meditrace.MEDICINE TO r_ngo;
GRANT SELECT, INSERT ON meditrace.DONATION_REQUEST TO r_ngo;

GRANT INSERT ON meditrace.MEDICINE TO r_manufacturer;
GRANT INSERT ON meditrace.BATCH    TO r_manufacturer;
GRANT EXECUTE ON PROCEDURE meditrace.sp_transfer_custody TO r_manufacturer, r_distributor, r_pharmacy;
GRANT INSERT, UPDATE ON meditrace.DONATION_LISTING TO r_pharmacy;
GRANT UPDATE (resolution_status) ON meditrace.COUNTERFEIT_ALERT TO r_inspector;
GRANT UPDATE (status) ON meditrace.BATCH TO r_inspector;       -- recall only
-- Note: no role except r_manufacturer gets INSERT on BATCH, so a pharmacy can never
-- register or edit a batch; nobody but the triggers writes STOCK_AUDIT.

GRANT SELECT, INSERT, UPDATE ON meditrace.* TO r_app;
GRANT EXECUTE ON meditrace.* TO r_app;
-- The audit log stays append-only even for r_app: see trg_audit_no_update / no_delete.

DROP USER IF EXISTS 'meditrace_app'@'%', 'inspector_ro'@'%', 'pharmacy_ro'@'%';
CREATE USER 'meditrace_app'@'%' IDENTIFIED BY 'meditrace_app_pw';
CREATE USER 'inspector_ro'@'%'  IDENTIFIED BY 'inspector_pw';
CREATE USER 'pharmacy_ro'@'%'   IDENTIFIED BY 'pharmacy_pw';
GRANT r_app       TO 'meditrace_app'@'%';
GRANT r_inspector TO 'inspector_ro'@'%';
GRANT r_pharmacy  TO 'pharmacy_ro'@'%';
SET DEFAULT ROLE ALL TO 'meditrace_app'@'%', 'inspector_ro'@'%', 'pharmacy_ro'@'%';
