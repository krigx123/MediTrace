"""Report text shared by the component documents and the final report."""
import json
import os

from docx_lib import fig

HERE = os.path.dirname(os.path.abspath(__file__))
RESULTS = json.load(open(os.path.join(HERE, "..", "..", "queries", "component4", "output", "results.json")))["results"]
RES = {r["id"]: r for r in RESULTS}

ABSTRACT = [
    "Counterfeit medicines and large-scale wastage of near-expiry medicines exist side by side in the pharmaceutical supply "
    "chain, and both arise from the same gap: there is no trustworthy, shared and verifiable record of each medicine batch. "
    "This project designs and implements **MediTrace**, a database-driven medicine provenance and redistribution system "
    "that follows every batch from the manufacturer to the pharmacy, detects tampered, cloned or unknown batches at the moment "
    "a pack is scanned, and redirects near-expiry stock to verified NGOs and charitable clinics before it is wasted.",
    "MediTrace uses a polyglot architecture. Structured, transactional data (organisations, users, medicines, batches, stock, "
    "custody transfers, alerts and redistribution) lives in **MySQL 8** in thirteen relations normalised to BCNF and protected "
    "by CHECK, UNIQUE and foreign-key constraints, triggers, stored procedures, a scheduled event and role-based GRANTs. "
    "High-volume and unstructured data (QR scan logs, prescription images with OCR output and geo-located organisations) "
    "lives in **MongoDB**, using JSON-schema validators, GridFS and a 2dsphere index. An **Ethereum smart contract** "
    "(Solidity, Hardhat) stores the SHA-256 fingerprint of every batch and emits an event for every custody transfer, so "
    "that the custody history can be audited independently of the database administrator.",
    "When a batch is scanned, the system recomputes the hash of the MySQL record and compares it with the fingerprint "
    "on the blockchain, classifying the pack as genuine, tampered, duplicate (cloned label) or unknown, and logging every "
    "scan. A nightly MySQL event flags stock 90, 60 and 30 days before expiry; pharmacies list eligible stock, NGOs raise "
    "requests, and a stored procedure matches them while blocking Schedule H/H1/X drugs and stock with too little shelf "
    "life, with donors ranked by distance using MongoDB's $geoNear. A React interface with role-specific dashboards, QR "
    "scanning, maps and prescription OCR completes a working prototype that addresses patient safety and medicine waste.",
]

OBJECTIVES = [
    "To design a normalised (BCNF) relational database that records organisations, medicines, batches, stock and the full "
    "chain of custody of every batch, with integrity enforced by constraints, triggers and stored procedures.",
    "To make the custody history tamper-evident by registering a SHA-256 fingerprint of each batch and every custody transfer "
    "on an Ethereum smart contract, and to verify a pack against it in under three seconds when its QR code is scanned.",
    "To detect counterfeit, cloned (duplicate) and unknown batches automatically and raise alerts for regulatory inspectors.",
    "To reduce medicine wastage by automatically flagging stock that is 90/60/30 days from expiry and matching it with the "
    "nearest verified NGO or clinic, while enforcing donation-safety rules (drug schedule and minimum shelf life).",
    "To use a document database (MongoDB) for scan logs, prescription images/OCR and geo-spatial queries alongside the "
    "relational core, and to demonstrate a clean integration of SQL, NoSQL and blockchain data.",
    "To generate on-demand reports from both the SQL and the NoSQL store (with parameters, CSV export and print), and to "
    "forecast which stock will expire unsold from each pharmacy's own dispensing history so that it can be redistributed early.",
    "To provide a secure, role-based web interface (manufacturer, distributor, pharmacy, NGO/clinic, inspector) with "
    "validated forms, dashboards and reports.",
]

SCOPE = (
    "The scope of MediTrace covers the movement of finished medicine batches between licensed manufacturers, distributors, "
    "pharmacies and registered NGOs/charitable clinics in one region (the prototype is seeded with organisations in "
    "Bengaluru), supervised by regulatory inspectors. It includes organisation onboarding and licence verification, "
    "medicine and batch registration, custody transfer, dispensing, QR-based verification by any user or member of the "
    "public, near-expiry alerts, donation listing, NGO requests, geo-ranked matching and shipment, and assistive "
    "prescription OCR. The blockchain runs on a local Hardhat/Ganache network, and organisation wallets are development "
    "accounts managed by the server. Payments, patient records, raw-material (API) traceability and integration with "
    "government track-and-trace portals are out of scope, and the design can be migrated to a permissioned network such as "
    "Hyperledger Fabric. No patient-identifying data is ever written on-chain."
)

SOFTWARE_REQ = {
    "Client-Side": ["A modern web browser (Chrome, Firefox, Edge, Safari) with JavaScript enabled.",
                    "A camera (laptop or phone) for QR-code scanning (optional, codes can also be typed).",
                    "MetaMask wallet extension (optional, for organisations that wish to sign with their own wallet)."],
    "Server-Side / Development": ["Relational database: MySQL 8.0 (InnoDB, event scheduler enabled).",
                                  "NoSQL database: MongoDB 7.0 with GridFS.",
                                  "Backend: Python 3.11+ with Flask 3, PyMySQL, PyMongo, web3.py, bcrypt, PyJWT, cryptography (AES-GCM) and NumPy (forecast).",
                                  "Blockchain: Solidity 0.8.24 smart contract compiled and run with Hardhat (local Ethereum, chain id 31337).",
                                  "OCR: Tesseract 5 with pytesseract and rapidfuzz for fuzzy medicine-name matching.",
                                  "Frontend: React 18 with Vite, React Router, Chart.js, Leaflet (OpenStreetMap) and html5-qrcode.",
                                  "Tools: MySQL Workbench, MongoDB Compass, Docker Compose, Git, VS Code; OS: Windows, Ubuntu or macOS."],
}
HARDWARE_REQ = {
    "Client-Side": ["Any desktop, laptop or smartphone able to run a modern browser; a rear camera for scanning on mobile."],
    "Server-Side": ["Intel Core i5 / Ryzen 5 or better, 8 GB RAM (16 GB recommended for running MySQL, MongoDB, the Hardhat node "
                    "and the Flask server together), 10 GB free SSD space, and network access for clients."],
}

FUNCTIONAL = [
    ("User Authentication and Role Management", [
        "Organisations register with name, type, drug-licence / NGO registration number, address and location; an administrator account is created with a bcrypt-hashed password.",
        "A regulatory inspector verifies or rejects each organisation's licence. Unverified organisations can log in but cannot transact.",
        "Users log in with a username or e-mail; the server issues a signed JWT valid for 8 hours. Five failed attempts lock the account for five minutes.",
        "Access is decided by the organisation type (manufacturer, distributor, pharmacy, NGO/clinic) and the user role (admin, staff, inspector)."]),
    ("Medicine and Batch Registration", [
        "Manufacturers register medicines with brand, generic name, strength, dosage form, ATC code and drug schedule.",
        "Manufacturers register batches (batch number, manufacturing and expiry dates, quantity). The system computes a SHA-256 fingerprint, records it on the blockchain, stores the transaction hash in MySQL and creates the initial stock.",
        "Duplicate batch numbers are rejected by the UNIQUE constraint and by the smart contract; a QR code is generated for each batch."]),
    ("Custody Transfer and Stock Management", [
        "A holder transfers units of a batch to another verified organisation. The transfer is signed by the sender's custody wallet, recorded on-chain and in CUSTODY_TRANSFER.",
        "Only a current holder can transfer, and never more than it holds (checked by the contract and by the stored procedure sp_transfer_custody under a row lock).",
        "Pharmacies and clinics record units dispensed to patients. Every stock change is written to STOCK_AUDIT by triggers."]),
    ("Batch Verification and Counterfeit Detection", [
        "Any user, or a member of the public without logging in, scans the QR code or types the batch number.",
        "The system recomputes the hash of the MySQL record, compares it with the hash on the blockchain and returns GENUINE, TAMPERED, DUPLICATE or UNKNOWN with the provenance timeline and current holders.",
        "Every scan is logged in MongoDB; non-genuine scans raise a COUNTERFEIT_ALERT that inspectors investigate and resolve. Inspectors can recall a batch."]),
    ("Near-Expiry Alerts and Redistribution", [
        "A MySQL EVENT runs every night and inserts EXPIRY_ALERT rows for stock that is 90, 60 and 30 days from expiry.",
        "Pharmacies and distributors list near-expiry stock for donation; NGOs and clinics raise requests for medicines.",
        "Candidates are ranked by distance with a MongoDB $geoNear query; sp_match_redistribution blocks restricted schedules (H, H1, X) and stock below the minimum shelf life. Auto-matching matches all open requests greedily.",
        "The donor ships the matched quantity as an on-chain custody transfer; the NGO confirms receipt, which closes the listing and request."]),
    ("Reports and Waste-Risk Forecast", [
        "Users choose a report from a catalogue of 13 SQL and 5 MongoDB reports, enter its parameters (for example a batch number or a number of days) and view the result as a table, the exact SQL or aggregation pipeline that produced it, a CSV download or a printable / PDF page.",
        "Reports are scoped automatically: organisations see only their own data, inspectors see the whole network; parameters are type-checked and bound, never concatenated.",
        "For every pharmacy or clinic stock line the system fits a linear trend to the last 30 days of net sales (audited stock decreases minus transfers out) and projects it to the expiry date, giving the units expected to expire unsold, a risk level and a recommendation.",
        "Pharmacies can auto-list the forecast surplus of donatable stock (within 120 days of expiry) for donation in one step; every listing still passes the normal donation rules."]),
    ("Prescription OCR and Dashboards", [
        "Users upload a prescription image; Tesseract extracts the text and rapidfuzz matches medicine names with a confidence score for user confirmation; nearby pharmacies with stock are suggested.",
        "Role-specific dashboards show stock, near-expiry units, scan results, counterfeit alerts, redistribution status and transfers; a map shows the verified network."]),
]

NON_FUNCTIONAL = [
    ("Security", "Passwords hashed with bcrypt (cost 12) with a live strength meter at sign-up; JWT authentication and automatic sign-out after 15 minutes of inactivity; reports run only from a fixed catalogue with bound parameters; role- and organisation-based authorisation on every API; parameterised SQL only; MySQL GRANT/REVOKE roles; append-only audit trail; AES-256-GCM encryption of prescription images and OCR text; security headers; no patient data on-chain."),
    ("Data integrity", "Schema in BCNF; PRIMARY/FOREIGN/UNIQUE/CHECK constraints; immutable batch fingerprint enforced by trigger; cross-store consistency through batch_no, batch_hash and tx_hash."),
    ("Performance", "Batch verification completes in under 3 seconds; indexes on expiry_date, (batch_id, transfer_time), raised_at and MongoDB (batch_no, scanned_at) and 2dsphere indexes."),
    ("Reliability", "Every multi-step operation runs in a MySQL transaction that is rolled back if the blockchain transaction fails; clear error messages when a store is unreachable; /api/health reports the status of all three stores."),
    ("Usability", "Responsive interface for desktop and mobile; inline validation messages; demo accounts; public verification page."),
    ("Scalability and maintainability", "Layered architecture (UI, REST API, services, data gateways); SQL scripts versioned in the repository; one-command Docker Compose deployment; contract can be moved to a permissioned network."),
    ("Legal and safety", "Aligned with the Digital Personal Data Protection Act 2023 (data minimisation, encryption); donation rules follow the drug schedules of the Drugs and Cosmetics Rules; OCR is assistive only and needs user confirmation."),
]

ENTITIES = [
    ("ORGANIZATIONS", "Strong", "Every participant in the supply chain: manufacturer, distributor, pharmacy or NGO/clinic, with licence number, verification status, custody wallet and location."),
    ("USER_ACCOUNT", "Strong", "Login accounts. A user belongs to one organisation (inspectors belong to none) and has the role ADMIN, STAFF or INSPECTOR."),
    ("SCHEDULE_RULE", "Strong", "Drug schedule (OTC, G, H, H1, X) with the donation policy: whether donation is allowed and the minimum remaining shelf life."),
    ("MEDICINE", "Strong", "A product of one manufacturer, classified under one schedule (brand, generic name, strength, dosage form, ATC code)."),
    ("BATCH", "Strong", "A manufactured lot of a medicine with batch number, dates, quantity, SHA-256 fingerprint and registration transaction hash. days_to_expiry is derived."),
    ("STOCK", "Associative", "Resolves ORGANIZATIONS M:N BATCH (holds); carries quantity_available for the (batch, organisation) pair."),
    ("CUSTODY_TRANSFER", "Strong", "Movement of a quantity of one batch from one organisation (sender role) to another (receiver role) with its blockchain tx_hash."),
    ("STOCK_AUDIT", "Strong (existence-dependent)", "Append-only history of every change to a stock line, written by triggers."),
    ("EXPIRY_ALERT", "Strong", "Flag raised by the nightly event when a stock line enters the 90/60/30-day window."),
    ("COUNTERFEIT_ALERT", "Strong", "Raised when a scan is TAMPERING, DUPLICATE or UNKNOWN; batch_id is NULL for unknown codes."),
    ("DONATION_LISTING", "Strong", "Near-expiry stock offered for donation by a pharmacy or distributor."),
    ("DONATION_REQUEST", "Strong", "A request by an NGO/clinic for a quantity of a medicine."),
    ("REDISTRIBUTION", "Associative", "Resolves DONATION_LISTING M:N DONATION_REQUEST (matched_with) with quantity, distance and status; linked 1:1 to the shipping transfer."),
]

RELATIONSHIPS = [
    ("R1", "employs", "ORGANIZATIONS – USER_ACCOUNT", "1 : N", "Partial on user side (inspectors have no organisation)"),
    ("R2", "manufactures", "ORGANIZATIONS – MEDICINE", "1 : N", "Total on MEDICINE; organisation must be a manufacturer"),
    ("R3", "classified_as", "SCHEDULE_RULE – MEDICINE", "1 : N", "Total on MEDICINE"),
    ("R4", "has_batch", "MEDICINE – BATCH", "1 : N", "Total on BATCH"),
    ("R5", "registers", "USER_ACCOUNT – BATCH", "1 : N", "Registering manufacturer user"),
    ("R6", "holds", "ORGANIZATIONS – BATCH", "M : N", "Resolved by STOCK (quantity_available)"),
    ("R7", "audited_by", "STOCK – STOCK_AUDIT", "1 : N", "Total on STOCK_AUDIT"),
    ("R8 / R9", "sends / receives", "ORGANIZATIONS – CUSTODY_TRANSFER", "1 : N (x2)", "Two roles: from_org and to_org (must differ)"),
    ("R10", "moves", "BATCH – CUSTODY_TRANSFER", "1 : N", "Every transfer concerns one batch"),
    ("R11", "triggers", "STOCK – EXPIRY_ALERT", "1 : N", "At most one alert per level per stock line"),
    ("R12", "flags", "BATCH – COUNTERFEIT_ALERT", "1 : N", "Partial: unknown codes have no batch"),
    ("R13", "raised_by", "USER_ACCOUNT – COUNTERFEIT_ALERT", "1 : N", "Partial: public scans have no user"),
    ("R14", "lists", "STOCK – DONATION_LISTING", "1 : N", "Only eligible stock can be listed"),
    ("R15", "raises", "ORGANIZATIONS – DONATION_REQUEST", "1 : N", "Organisation must be an NGO/clinic"),
    ("R16", "requests", "MEDICINE – DONATION_REQUEST", "1 : N", "Request is for one medicine"),
    ("R17", "matched_with", "DONATION_LISTING – DONATION_REQUEST", "M : N", "Resolved by REDISTRIBUTION"),
    ("R18", "shipped_by", "CUSTODY_TRANSFER – REDISTRIBUTION", "1 : 1", "Optional until the donation ships (transfer_id UNIQUE)"),
]

MAPPING = [
    ("1", "Strong entity → relation with its key as PK", "All 13 entities, e.g. BATCH(batch_id PK, …)"),
    ("2", "1:N relationship → FK on the N side", "org_id in USER_ACCOUNT and MEDICINE, medicine_id in BATCH, batch_id in CUSTODY_TRANSFER, stock_id in EXPIRY_ALERT …"),
    ("3", "M:N relationship → separate relation with both FKs", "R6 → STOCK(batch_id, org_id, quantity_available) with UNIQUE(batch_id, org_id); R17 → REDISTRIBUTION(listing_id, request_id, …)"),
    ("4", "1:1 relationship → FK with UNIQUE", "R18 → REDISTRIBUTION.transfer_id UNIQUE (NULL until shipped)"),
    ("5", "Recursive / repeated roles → role-named FKs", "CUSTODY_TRANSFER.from_org_id and to_org_id both reference ORGANIZATIONS"),
    ("6", "Derived attributes are not stored", "days_to_expiry, expiry status and quantity_change are computed in views/queries"),
    ("7", "Composite attribute → atomic columns", "location → latitude, longitude (mirrored as a GeoJSON point in MongoDB)"),
    ("8", "Multivalued attribute → separate relation", "alert levels {30,60,90} → one EXPIRY_ALERT row per (stock, level)"),
]

SCHEMA = [
    ("SCHEDULE_RULE", "schedule_code (PK), donation_allowed, min_shelf_life_days, description"),
    ("ORGANIZATIONS", "org_id (PK), org_name, org_type, licence_no (UQ), verification_status, wallet_address (UQ), address, city, state, contact_email, latitude, longitude, created_at"),
    ("USER_ACCOUNT", "user_id (PK), org_id (FK → ORGANIZATIONS, NULL for inspectors), username (UQ), email (UQ), password_hash, role, wallet_address (UQ), is_active, created_at"),
    ("MEDICINE", "medicine_id (PK), org_id (FK → ORGANIZATIONS), schedule_code (FK → SCHEDULE_RULE), brand_name, generic_name, strength, dosage_form, atc_code; UQ(org_id, brand_name, strength, dosage_form)"),
    ("BATCH", "batch_id (PK), medicine_id (FK → MEDICINE), batch_no (UQ), mfg_date, expiry_date, quantity_produced, batch_hash, reg_tx_hash (UQ), registered_by (FK → USER_ACCOUNT), registered_at, status"),
    ("STOCK", "stock_id (PK), batch_id (FK → BATCH), org_id (FK → ORGANIZATIONS), quantity_available, updated_at; UQ(batch_id, org_id)"),
    ("CUSTODY_TRANSFER", "transfer_id (PK), batch_id (FK → BATCH), from_org_id (FK), to_org_id (FK), quantity, transfer_time, tx_hash (UQ), status"),
    ("STOCK_AUDIT", "audit_id (PK), stock_id (FK → STOCK), change_type, old_quantity, new_quantity, changed_by (FK → USER_ACCOUNT), changed_at"),
    ("EXPIRY_ALERT", "alert_id (PK), stock_id (FK → STOCK), alert_level, generated_on, status; UQ(stock_id, alert_level)"),
    ("COUNTERFEIT_ALERT", "cf_alert_id (PK), batch_id (FK → BATCH, nullable), scanned_code, alert_type, raised_by (FK → USER_ACCOUNT), raised_at, resolution_status"),
    ("DONATION_LISTING", "listing_id (PK), stock_id (FK → STOCK), quantity_offered, listed_on, status"),
    ("DONATION_REQUEST", "request_id (PK), requesting_org_id (FK → ORGANIZATIONS), medicine_id (FK → MEDICINE), quantity_needed, requested_on, status"),
    ("REDISTRIBUTION", "redistribution_id (PK), listing_id (FK), request_id (FK), transfer_id (FK, UQ), quantity_matched, distance_km, matched_on, status"),
]

FDS = [
    ("SCHEDULE_RULE", "schedule_code → donation_allowed, min_shelf_life_days, description", "schedule_code"),
    ("ORGANIZATIONS", "org_id → all; licence_no → org_id; wallet_address → org_id", "org_id, licence_no, wallet_address"),
    ("USER_ACCOUNT", "user_id → all; username → user_id; email → user_id; wallet_address → user_id", "user_id, username, email, wallet_address"),
    ("MEDICINE", "medicine_id → all; (org_id, brand_name, strength, dosage_form) → medicine_id", "medicine_id, (org_id, brand_name, strength, dosage_form)"),
    ("BATCH", "batch_id → all; batch_no → batch_id; reg_tx_hash → batch_id", "batch_id, batch_no, reg_tx_hash"),
    ("STOCK", "stock_id → all; (batch_id, org_id) → stock_id, quantity_available, updated_at", "stock_id, (batch_id, org_id)"),
    ("CUSTODY_TRANSFER", "transfer_id → all; tx_hash → transfer_id", "transfer_id, tx_hash"),
    ("STOCK_AUDIT", "audit_id → stock_id, change_type, old_quantity, new_quantity, changed_by, changed_at", "audit_id"),
    ("EXPIRY_ALERT", "alert_id → all; (stock_id, alert_level) → alert_id", "alert_id, (stock_id, alert_level)"),
    ("COUNTERFEIT_ALERT", "cf_alert_id → all", "cf_alert_id"),
    ("DONATION_LISTING", "listing_id → all", "listing_id"),
    ("DONATION_REQUEST", "request_id → all", "request_id"),
    ("REDISTRIBUTION", "redistribution_id → all; transfer_id → redistribution_id (when not NULL)", "redistribution_id, transfer_id"),
]

QUERY_NOTES = {
    "Q1": "One row per hop in time order, each with its blockchain transaction hash: Sunrise → KarnaMed → CarePlus / WellCare → Seva (donation).",
    "Q2": "Only organisations that still hold units of SP-PCM-2601, largest holding first.",
    "Q3": "Every stock line expiring within 60 days, soonest first; SP-CTZ-2602 (18 days) heads the list.",
    "Q4": "WHERE removes empty stock lines before grouping (cheaper than filtering after), and HAVING keeps only organisation types holding 1000+ units, so NGO_CLINIC (800 units) is excluded.",
    "Q5": "SP-ALP-2601 (Schedule X) is the only batch still entirely at the manufacturer.",
    "Q6": "Only OPEN listings for donatable schedules whose shelf life is at least the schedule's minimum. The limit comes from SCHEDULE_RULE instead of a hard-coded 30.",
    "Q7": "Counts per alert type raised by the verification scans: 2 UNKNOWN, 2 DUPLICATE, 1 TAMPERING.",
    "Q8": "The AFTER UPDATE trigger wrote an audit row with old 550 → new 540. quantity_change is derived in the query, not stored.",
    "Q9": "The procedure signals SQLSTATE 45000 'Transfer quantity exceeds available stock', so no row is changed.",
    "Q10": "MySQL rejects the duplicate batch number with error 1062 (UNIQUE key BATCH.batch_no). The smart contract rejects it as well (DUPLICATE_BATCH).",
    "Q11": "RANK() OVER (PARTITION BY medicine) returns the pharmacy holding the most units of each medicine.",
    "Q12": "The nightly event ev_daily_expiry_scan calls sp_generate_expiry_alerts(); the summary shows the open alerts per level.",
    "M1": "Acknowledged insert with a new ObjectId; the $jsonSchema validator accepts the document.",
    "M2": "Only TAMPERED / DUPLICATE / UNKNOWN scans from the last 7 days, newest first, with a projection.",
    "M3": "One document per result with its count (GENUINE 6, DUPLICATE 2, UNKNOWN 2, TAMPERED 1).",
    "M4": "The three NGOs nearest to CarePlus Pharmacy within 15 km, ordered by distance (3.52, 12.24, 12.34 km).",
    "M5": "Lists the prescription awaiting review with OCR confidences, then confirms it: matchedCount 1, modifiedCount 1.",
    "M6": "Scans per day per result, using $dateToString on scanned_at.",
    "M7": "The winning plan is FETCH ← IXSCAN on batch_no_1_scanned_at_-1, so the lookup uses the index and needs no in-memory sort.",
}

SCREENS = [
    ("login.png", "MediTrace login page with demo accounts"),
    ("register.png", "Organisation registration form"),
    ("mfr-dashboard.png", "Manufacturer dashboard"),
    ("mfr-medicines.png", "Medicine catalogue with schedule-based donation eligibility"),
    ("mfr-batches.png", "Batch register with blockchain transaction hashes and QR codes"),
    ("form-batch-success.png", "Batch registered on-chain with its QR code"),
    ("batch-detail.png", "Batch provenance page: SHA-256 in MySQL vs on-chain, custody timeline, live on-chain events"),
    ("pharmacy-dashboard.png", "Pharmacy dashboard (stock by expiry, scans, redistribution)"),
    ("pharmacy-inventory.png", "Pharmacy inventory with dispense, donation eligibility and custody transfer"),
    ("transfers.png", "Custody history with blockchain transaction hashes"),
    ("verify-genuine.png", "Verification result: genuine batch"),
    ("verify-tampered.png", "Verification result: tampering detected (MySQL record edited, hash mismatch)"),
    ("verify-duplicate.png", "Verification result: duplicate / cloned label"),
    ("verify-unknown.png", "Verification result: unknown batch code"),
    ("pharmacy-expiry.png", "Near-expiry alerts generated by the nightly MySQL event"),
    ("pharmacy-donations.png", "Donor view: donation listings and shipments"),
    ("ngo-candidates.png", "NGO view: safe donors ranked by distance ($geoNear)"),
    ("ngo-donations.png", "NGO view: requests and redistribution status"),
    ("ocr-result.png", "Prescription OCR with matched medicines and nearby stock"),
    ("pharmacy-dashboard-forecast.png", "Pharmacy dashboard with the waste-risk forecast card"),
    ("forecast.png", "Waste-risk forecast: projected sales vs. units expected to expire unsold, with 30-day sales sparklines"),
    ("report-sql.png", "Reports: a parameterised MySQL report with its SQL shown"),
    ("report-mongo.png", "Reports: a MongoDB $geoNear report with its aggregation pipeline"),
    ("report-print.png", "Reports: printable / PDF layout of a generated report"),
    ("inspector-dashboard.png", "Inspector (regulator) network-wide dashboard"),
    ("inspector-forecast.png", "Inspector: network-wide waste-risk forecast"),
    ("inspector-orgs.png", "Inspector: organisation licence verification"),
    ("inspector-counterfeit.png", "Inspector: counterfeit alerts and suspicious scans from MongoDB"),
    ("inspector-donations.png", "Inspector: network-wide redistribution and auto-match"),
    ("audit.png", "Append-only stock audit log written by triggers"),
    ("map.png", "Network map from the MongoDB organization_geo collection"),
]

REFERENCES = [
    "Kumar et al., \"A research and enhancement strategy for detecting counterfeit medications utilizing blockchain technology\", IET Blockchain, 2025. DOI: 10.1049/blc2.70003",
    "Pang et al., \"Blockchain Technology Transforms the Pharmaceutical Supply Chain\", SAGE Journals, 2025. DOI: 10.1177/2694104X251349034",
    "\"Leveraging blockchain for combatting drug counterfeiting in the pharmaceutical sector\", Cogent Business & Management, 2025. DOI: 10.1080/23311975.2025.2551811",
    "Ben Abdelghani et al., \"Blockchain-Integrated Technologies to Address Counterfeit Drugs in the Pharmaceutical Supply Chain\", 2025.",
    "Swetha, Mokhithraa and Manikandan, \"Medicine Expiry and Donation System: Implementation with AI and OCR\", SmartCom 2026, Springer LNNS vol. 1989. DOI: 10.1007/978-3-032-26905-8_16",
    "Kanyari et al., \"Disposal Practices of Unused and Expired Medicines Among the General Public and Pharmacies: A Mixed-Method Study in the Odisha State of Eastern India\", Cureus, 2024. DOI: 10.7759/cureus.52359",
    "Köksoy, \"Unused, expired pharmaceuticals and their disposal practices among the general public in Burdur-Türkiye: a cross-sectional study\", BMC Public Health, 2024. DOI: 10.1186/s12889-024-18788-0",
    "R. Elmasri and S. B. Navathe, Fundamentals of Database Systems, 7th ed., Pearson, 2016.",
    "A. Silberschatz, H. F. Korth and S. Sudarshan, Database System Concepts, 7th ed., McGraw-Hill, 2019.",
    "Oracle Corporation, MySQL 8.0 Reference Manual: Stored Programs, Triggers and the Event Scheduler. https://dev.mysql.com/doc/refman/8.0/en/",
    "MongoDB Inc., MongoDB Manual: Geospatial Queries, $geoNear and Schema Validation. https://www.mongodb.com/docs/manual/",
    "Solidity Documentation, version 0.8.24. https://docs.soliditylang.org/",
    "Government of India, The Digital Personal Data Protection Act, 2023.",
    "Government of India, The Drugs and Cosmetics Rules, 1945: Schedules G, H, H1 and X.",
]
