-- =====================================================================
-- MediTrace : relational core (MySQL 8.x)
-- 13 relations, all in BCNF. Run order: 01 -> 06.
-- =====================================================================
DROP DATABASE IF EXISTS meditrace;
CREATE DATABASE meditrace CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE meditrace;

-- Donation policy per drug schedule (removes the transitive dependency
-- medicine_id -> schedule_code -> donation_allowed from MEDICINE).
CREATE TABLE SCHEDULE_RULE (
  schedule_code        VARCHAR(10)  PRIMARY KEY,
  donation_allowed     BOOLEAN      NOT NULL,
  min_shelf_life_days  SMALLINT     NOT NULL DEFAULT 30,
  description          VARCHAR(255),
  CONSTRAINT chk_rule_shelf CHECK (min_shelf_life_days >= 0)
);

CREATE TABLE ORGANIZATIONS (
  org_id               INT AUTO_INCREMENT PRIMARY KEY,
  org_name             VARCHAR(120) NOT NULL,
  org_type             ENUM('MANUFACTURER','DISTRIBUTOR','PHARMACY','NGO_CLINIC') NOT NULL,
  licence_no           VARCHAR(40)  NULL UNIQUE,      -- NULL until the org submits its verification details
  verification_status  ENUM('PENDING','VERIFIED','REJECTED') NOT NULL DEFAULT 'PENDING',
  wallet_address       CHAR(42)     UNIQUE,          -- custody wallet used on-chain
  address              VARCHAR(255),
  city                 VARCHAR(60),
  state                VARCHAR(60),
  contact_email        VARCHAR(120),
  latitude             DECIMAL(9,6),
  longitude            DECIMAL(9,6),
  created_at           DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  details_submitted_at DATETIME     NULL,             -- step 2 of onboarding done: queued for inspector review
  reviewed_at          DATETIME     NULL,             -- last VERIFIED / REJECTED decision
  review_note          VARCHAR(255) NULL,             -- inspector's reason (e.g. why it was rejected)
  CONSTRAINT chk_org_lat CHECK (latitude  IS NULL OR latitude  BETWEEN -90  AND 90),
  CONSTRAINT chk_org_lng CHECK (longitude IS NULL OR longitude BETWEEN -180 AND 180)
);

-- role is the user's privilege level inside the organisation; *what* the
-- user can do (manufacture, distribute, dispense, receive) comes from
-- ORGANIZATIONS.org_type, so it is not repeated here.
CREATE TABLE USER_ACCOUNT (
  user_id              INT AUTO_INCREMENT PRIMARY KEY,
  org_id               INT NULL,                       -- NULL for regulator inspectors
  username             VARCHAR(40)  NOT NULL UNIQUE,
  email                VARCHAR(120) NOT NULL UNIQUE,
  password_hash        CHAR(60)     NOT NULL,          -- bcrypt
  role                 ENUM('ADMIN','STAFF','INSPECTOR') NOT NULL DEFAULT 'STAFF',
  wallet_address       CHAR(42)     UNIQUE,
  is_active            BOOLEAN      NOT NULL DEFAULT TRUE,
  created_at           DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_user_org FOREIGN KEY (org_id) REFERENCES ORGANIZATIONS(org_id) ON DELETE RESTRICT,
  CONSTRAINT chk_user_org CHECK ((role = 'INSPECTOR' AND org_id IS NULL) OR (role <> 'INSPECTOR' AND org_id IS NOT NULL))
);

CREATE TABLE MEDICINE (
  medicine_id          INT AUTO_INCREMENT PRIMARY KEY,
  org_id               INT          NOT NULL,          -- manufacturer
  schedule_code        VARCHAR(10)  NOT NULL,
  brand_name           VARCHAR(100) NOT NULL,
  generic_name         VARCHAR(100) NOT NULL,
  strength             VARCHAR(30),
  dosage_form          VARCHAR(30),
  atc_code             VARCHAR(10),
  CONSTRAINT fk_med_org   FOREIGN KEY (org_id) REFERENCES ORGANIZATIONS(org_id) ON DELETE RESTRICT,
  CONSTRAINT fk_med_sched FOREIGN KEY (schedule_code) REFERENCES SCHEDULE_RULE(schedule_code) ON DELETE RESTRICT,
  CONSTRAINT uq_med UNIQUE (org_id, brand_name, strength, dosage_form)
);

CREATE TABLE BATCH (
  batch_id             INT AUTO_INCREMENT PRIMARY KEY,
  medicine_id          INT          NOT NULL,
  batch_no             VARCHAR(40)  NOT NULL UNIQUE,   -- duplicate batches rejected
  mfg_date             DATE         NOT NULL,
  expiry_date          DATE         NOT NULL,
  quantity_produced    INT          NOT NULL,
  batch_hash           CHAR(64)     NOT NULL,          -- SHA-256 of canonical record
  reg_tx_hash          CHAR(66)     NOT NULL UNIQUE,   -- blockchain registration tx
  registered_by        INT          NOT NULL,
  registered_at        DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  status               ENUM('ACTIVE','RECALLED') NOT NULL DEFAULT 'ACTIVE',
  CONSTRAINT fk_batch_med  FOREIGN KEY (medicine_id)   REFERENCES MEDICINE(medicine_id) ON DELETE RESTRICT,
  CONSTRAINT fk_batch_user FOREIGN KEY (registered_by) REFERENCES USER_ACCOUNT(user_id) ON DELETE RESTRICT,
  CONSTRAINT chk_batch_dates CHECK (expiry_date > mfg_date),
  CONSTRAINT chk_batch_qty   CHECK (quantity_produced > 0)
);
CREATE INDEX idx_batch_expiry ON BATCH(expiry_date);

-- Associative entity resolving ORGANIZATIONS M:N BATCH ("holds")
CREATE TABLE STOCK (
  stock_id             INT AUTO_INCREMENT PRIMARY KEY,
  batch_id             INT          NOT NULL,
  org_id               INT          NOT NULL,
  quantity_available   INT          NOT NULL DEFAULT 0,
  updated_at           DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT fk_stock_batch FOREIGN KEY (batch_id) REFERENCES BATCH(batch_id) ON DELETE RESTRICT,
  CONSTRAINT fk_stock_org   FOREIGN KEY (org_id)   REFERENCES ORGANIZATIONS(org_id) ON DELETE RESTRICT,
  CONSTRAINT uq_stock UNIQUE (batch_id, org_id),
  CONSTRAINT chk_stock_qty CHECK (quantity_available >= 0)
);
CREATE INDEX idx_stock_org ON STOCK(org_id);

CREATE TABLE CUSTODY_TRANSFER (
  transfer_id          INT AUTO_INCREMENT PRIMARY KEY,
  batch_id             INT          NOT NULL,
  from_org_id          INT          NOT NULL,
  to_org_id            INT          NOT NULL,
  quantity             INT          NOT NULL,
  transfer_time        DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  tx_hash              CHAR(66)     NOT NULL UNIQUE,
  status               ENUM('PENDING','CONFIRMED','FAILED') NOT NULL DEFAULT 'CONFIRMED',
  CONSTRAINT fk_ct_batch FOREIGN KEY (batch_id)    REFERENCES BATCH(batch_id) ON DELETE RESTRICT,
  CONSTRAINT fk_ct_from  FOREIGN KEY (from_org_id) REFERENCES ORGANIZATIONS(org_id) ON DELETE RESTRICT,
  CONSTRAINT fk_ct_to    FOREIGN KEY (to_org_id)   REFERENCES ORGANIZATIONS(org_id) ON DELETE RESTRICT,
  CONSTRAINT chk_ct_orgs CHECK (from_org_id <> to_org_id),
  CONSTRAINT chk_ct_qty  CHECK (quantity > 0)
);
CREATE INDEX idx_ct_batch_time ON CUSTODY_TRANSFER(batch_id, transfer_time);

-- Audit trail written only by triggers. quantity_change is NOT stored:
-- it is derivable (new_quantity - old_quantity) and would break 3NF.
CREATE TABLE STOCK_AUDIT (
  audit_id             BIGINT AUTO_INCREMENT PRIMARY KEY,
  stock_id             INT          NOT NULL,
  change_type          ENUM('INSERT','UPDATE') NOT NULL,
  old_quantity         INT          NULL,
  new_quantity         INT          NOT NULL,
  changed_by           INT          NULL,
  changed_at           DATETIME(3)  NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  CONSTRAINT fk_audit_stock FOREIGN KEY (stock_id)   REFERENCES STOCK(stock_id) ON DELETE CASCADE,
  CONSTRAINT fk_audit_user  FOREIGN KEY (changed_by) REFERENCES USER_ACCOUNT(user_id) ON DELETE SET NULL
);

CREATE TABLE EXPIRY_ALERT (
  alert_id             INT AUTO_INCREMENT PRIMARY KEY,
  stock_id             INT          NOT NULL,
  alert_level          SMALLINT     NOT NULL,          -- 30 / 60 / 90 days
  generated_on         DATE         NOT NULL,
  status               ENUM('OPEN','ACKNOWLEDGED','LISTED','CLOSED') NOT NULL DEFAULT 'OPEN',
  CONSTRAINT fk_ea_stock FOREIGN KEY (stock_id) REFERENCES STOCK(stock_id) ON DELETE RESTRICT,
  CONSTRAINT uq_ea UNIQUE (stock_id, alert_level),
  CONSTRAINT chk_ea_level CHECK (alert_level IN (30, 60, 90))
);

CREATE TABLE COUNTERFEIT_ALERT (
  cf_alert_id          INT AUTO_INCREMENT PRIMARY KEY,
  batch_id             INT          NULL,              -- NULL when code is unknown
  scanned_code         VARCHAR(80)  NOT NULL,
  alert_type           ENUM('TAMPERING','DUPLICATE','UNKNOWN') NOT NULL,
  raised_by            INT          NULL,
  raised_at            DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  resolution_status    ENUM('OPEN','INVESTIGATING','RESOLVED','FALSE_POSITIVE') NOT NULL DEFAULT 'OPEN',
  CONSTRAINT fk_cf_batch FOREIGN KEY (batch_id)  REFERENCES BATCH(batch_id) ON DELETE RESTRICT,
  CONSTRAINT fk_cf_user  FOREIGN KEY (raised_by) REFERENCES USER_ACCOUNT(user_id) ON DELETE SET NULL
);
CREATE INDEX idx_cf_raised ON COUNTERFEIT_ALERT(raised_at);

CREATE TABLE DONATION_LISTING (
  listing_id           INT AUTO_INCREMENT PRIMARY KEY,
  stock_id             INT          NOT NULL,
  quantity_offered     INT          NOT NULL,
  listed_on            DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  status               ENUM('OPEN','MATCHED','CLOSED','CANCELLED') NOT NULL DEFAULT 'OPEN',
  CONSTRAINT fk_dl_stock FOREIGN KEY (stock_id) REFERENCES STOCK(stock_id) ON DELETE RESTRICT,
  CONSTRAINT chk_dl_qty CHECK (quantity_offered > 0)
);

CREATE TABLE DONATION_REQUEST (
  request_id           INT AUTO_INCREMENT PRIMARY KEY,
  requesting_org_id    INT          NOT NULL,          -- NGO / clinic
  medicine_id          INT          NOT NULL,
  quantity_needed      INT          NOT NULL,
  requested_on         DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  status               ENUM('OPEN','PARTIAL','MATCHED','CLOSED') NOT NULL DEFAULT 'OPEN',
  CONSTRAINT fk_dr_org FOREIGN KEY (requesting_org_id) REFERENCES ORGANIZATIONS(org_id) ON DELETE RESTRICT,
  CONSTRAINT fk_dr_med FOREIGN KEY (medicine_id)       REFERENCES MEDICINE(medicine_id) ON DELETE RESTRICT,
  CONSTRAINT chk_dr_qty CHECK (quantity_needed > 0)
);

-- Associative entity resolving DONATION_LISTING M:N DONATION_REQUEST
CREATE TABLE REDISTRIBUTION (
  redistribution_id    INT AUTO_INCREMENT PRIMARY KEY,
  listing_id           INT          NOT NULL,
  request_id           INT          NOT NULL,
  transfer_id          INT          NULL UNIQUE,       -- 1:1 with the shipping transfer
  quantity_matched     INT          NOT NULL,
  distance_km          DECIMAL(7,2),
  matched_on           DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  status               ENUM('MATCHED','IN_TRANSIT','DELIVERED','CANCELLED') NOT NULL DEFAULT 'MATCHED',
  CONSTRAINT fk_rd_listing  FOREIGN KEY (listing_id)  REFERENCES DONATION_LISTING(listing_id) ON DELETE RESTRICT,
  CONSTRAINT fk_rd_request  FOREIGN KEY (request_id)  REFERENCES DONATION_REQUEST(request_id) ON DELETE RESTRICT,
  CONSTRAINT fk_rd_transfer FOREIGN KEY (transfer_id) REFERENCES CUSTODY_TRANSFER(transfer_id) ON DELETE RESTRICT,
  CONSTRAINT chk_rd_qty CHECK (quantity_matched > 0)
);
