"""Chapter writers. Each takes a docx_lib.Report and appends a chapter in the RVCE format."""
from content import (ABSTRACT, ENTITIES, FDS, FUNCTIONAL, HARDWARE_REQ, MAPPING, NON_FUNCTIONAL, OBJECTIVES, QUERY_NOTES,
                     REFERENCES, RELATIONSHIPS, RES, RESULTS, SCHEMA, SCOPE, SCREENS, SOFTWARE_REQ)
from docx_lib import fig


def abstract(r):
    r.plain_heading("Abstract", new_page=True)
    for t in ABSTRACT:
        r.p(t, indent=False)


def ch1_introduction(r, no=1):
    r.chapter(no, "Introduction")
    for t in (
        "Medicines move through a long chain of custody: a manufacturer produces a batch, distributors move it between "
        "warehouses, and pharmacies and hospitals dispense it to patients. Each party keeps its own records, so when a pack "
        "reaches a patient nobody can independently confirm that the batch is genuine, that its details were not altered, "
        "or where it has been. The WHO estimates that about one in ten medical products in low- and middle-income countries "
        "is substandard or falsified. Meanwhile, large quantities of medicines expire unsold on pharmacy shelves: an Indian "
        "study found that 82.1% of respondents threw unused medicines in the dustbin and only 2.6% returned them to a "
        "pharmacy, while NGOs and charitable clinics struggle to obtain the same medicines.",
        "*MediTrace* is a database-driven system that addresses both problems with one shared, verifiable record of every "
        "batch. Structured, transactional data is kept in a normalised MySQL database, high-volume and unstructured data "
        "(scan logs, prescription images, geo-locations) in MongoDB, and an immutable fingerprint of every batch together "
        "with every custody transfer on an Ethereum smart contract. Because the blockchain copy cannot be edited, any later "
        "change to a batch record in the database is detected the moment a pack is scanned.",
        "The same record of who holds which batch, and until when it is usable, powers the second half of the system: a "
        "scheduled database event flags stock nearing expiry, and a matching procedure safely redistributes it to the "
        "nearest verified NGO or clinic, refusing restricted (Schedule H/H1/X) drugs and stock with too little shelf life."):
        r.p(t.replace("*MediTrace*", "**MediTrace**"))
    r.h2(f"{no}.1 Objective")
    r.p("The primary objectives of the MediTrace project are as follows:", indent=False)
    r.bullets(OBJECTIVES)
    r.h2(f"{no}.2 Scope")
    r.p(SCOPE)


def ch2_srs(r, no=2):
    r.chapter(no, "Software Requirement Specification")
    r.p("A software requirements specification (SRS) describes the software system to be developed. It lays out the "
        "functional and non-functional requirements and the environment the software needs, and serves as the agreement "
        "on what the system must do before design starts. This chapter specifies the requirements of MediTrace.")
    r.h2(f"{no}.1 Software Requirements")
    for k, items in SOFTWARE_REQ.items():
        r.p(f"**{k}:**", indent=False, after=2)
        r.bullets(items)
    r.h2(f"{no}.2 Hardware Requirements")
    for k, items in HARDWARE_REQ.items():
        r.p(f"**{k}:**", indent=False, after=2)
        r.bullets(items)
    r.h2(f"{no}.3 Functional Requirements")
    for i, (title, items) in enumerate(FUNCTIONAL, 1):
        r.h3(f"{no}.3.{i} {title}")
        r.bullets(items)
    r.h2(f"{no}.4 Non-Functional Requirements")
    for i, (title, txt) in enumerate(NON_FUNCTIONAL, 1):
        r.h3(f"{no}.4.{i} {title}")
        r.p(txt, indent=False)


def ch3_er(r, no=3):
    r.chapter(no, "Entity Relationship Diagram")
    r.p("An Entity-Relationship (ER) diagram is a conceptual model of the data: the real-world objects (entities), their "
        "properties (attributes) and the associations between them (relationships), with cardinality and participation "
        "constraints. It is drawn before implementation and is then mapped to relations.")
    r.p("In MediTrace the ER model captures the supply chain (organisations, medicines, batches, stock and custody "
        "transfers), verification (counterfeit alerts) and redistribution (expiry alerts, listings, requests and matches).")
    r.h2(f"{no}.1 Entities used")
    r.table(["Entity", "Type", "Description"], ENTITIES, widths=[3.8, 2.8, 10], caption="Entities of MediTrace")
    r.h2(f"{no}.2 Relationships used")
    r.table(["#", "Relationship", "Entities", "Cardinality", "Participation / notes"], RELATIONSHIPS,
            widths=[1.3, 2.6, 5.2, 2.0, 5.5], size=9.5, caption="Relationships, cardinality and participation")
    r.h2(f"{no}.3 ER Diagram")
    r.p("The ER diagram below uses Chen notation: rectangles are entities (rounded rectangles are associative entities), "
        "diamonds are relationships, ovals are attributes, underlined attributes are keys and dashed ovals are derived "
        "attributes. 1, N and M give the cardinality; a double line means total participation.")
    r.figure(fig("er_diagram.png"), "ER Diagram of MediTrace", width_cm=17, max_height_cm=13.5)
    r.h2(f"{no}.4 Relational Mapping from ER Diagram")
    r.p(f"The ER model was mapped to relations with the standard algorithm. Table {r.tab_no + 1} lists every mapping rule applied, and "
        f"Figure {r.fig_no + 1} shows the resulting relations with their primary keys and the foreign-key references between them.")
    r.table(["Step", "Mapping rule", "Application in MediTrace"], MAPPING, widths=[1.2, 5.3, 10.1], size=9.5,
            caption="ER-to-relational mapping steps")
    r.figure(fig("normalization", "fig3_3nf_bare.png"), "ER to Relational Model mapping of MediTrace (underlined = PK, arrow = FK to the referenced key, dashed = cross-store reference to MongoDB)",
             width_cm=16, max_height_cm=21)


def ch4_dfd(r, no=4):
    r.chapter(no, "Data Flow Diagram")
    r.p("Data Flow Diagrams (DFDs) show how data moves between external entities, processes and data stores. Level 0 "
        "shows the whole system as a single process; each further level decomposes processes into sub-processes. In the "
        "diagrams below, dark rectangles are external entities, circles are processes and open-ended boxes are data stores.")
    r.h2(f"{no}.1 DFD Level 0")
    r.p("The context diagram treats MediTrace as one process (0.0). The external entities are the five kinds of user "
        "(manufacturer, distributor, pharmacy, NGO/clinic, inspector) and the public, plus the Ethereum blockchain. Users send "
        "batches, transfers, scans, listings, requests and prescriptions; the system returns QR codes, verdicts, alerts, "
        "matches and dashboards. Data is persisted in MySQL and MongoDB, and fingerprints and custody events are written to "
        "and read from the blockchain.")
    r.figure(fig("dfd_level0.png"), "DFD Level 0 of MediTrace", width_cm=16.5)
    r.h2(f"{no}.2 DFD Level 1")
    r.p("Level 1 decomposes the system into seven processes: 1.0 registration and authentication, 2.0 medicine and batch "
        "registration, 3.0 custody transfer, 4.0 verification and counterfeit detection, 5.0 expiry monitoring and "
        "redistribution, 6.0 prescription OCR, and 7.0 reports and waste-risk forecast. It shows the data stores each process reads and writes (D1–D5 in "
        "MySQL, D6–D8 in MongoDB) and the two blockchain interactions: registering a batch and transferring custody.")
    r.figure(fig("dfd_level1.png"), "DFD Level 1 of MediTrace", width_cm=15.5, max_height_cm=19)
    r.h2(f"{no}.3 DFD Level 2")
    r.p(f"Level 2 expands the two processes that combine all three data stores. Process 4.0 (Figure {r.fig_no + 1}) decodes the QR "
        "code, fetches the batch from MySQL, recomputes its SHA-256, reads the on-chain hash, checks whether the scanning "
        "organisation ever held the batch, classifies the result, writes a scan log to MongoDB and raises a counterfeit "
        f"alert if needed. Process 5.0 (Figure {r.fig_no + 2}) starts with the nightly MySQL event, applies the SCHEDULE_RULE safety rules "
        "when stock is listed and matched, ranks donors with MongoDB $geoNear, and ships the donation as an on-chain "
        "custody transfer.")
    r.figure(fig("dfd_level2_verify.png"), "DFD Level 2: process 4.0, batch verification and counterfeit detection", width_cm=11, max_height_cm=17)
    r.figure(fig("dfd_level2_redistribution.png"), "DFD Level 2: process 5.0, expiry monitoring and redistribution", width_cm=12, max_height_cm=19)
    r.p(f"Process 7.0 (Figure {r.fig_no + 1}) turns the stored data into reports and forecasts. A requested report is checked against "
        "the whitelisted catalogue for the user's role, its parameters are validated and the organisation scope is added; it then runs "
        "either as a parameterised SQL query (MySQL) or as an aggregation pipeline (MongoDB), and the result is returned as a table, "
        "CSV or printable page. The forecast reads 30 days of daily net sales from STOCK_AUDIT and CUSTODY_TRANSFER, fits a trend, "
        "projects it to each batch's expiry date and can write the donatable surplus back as DONATION_LISTING rows.")
    r.figure(fig("dfd_level2_reports.png"), "DFD Level 2: process 7.0, report generation and waste-risk forecast", width_cm=16.5, max_height_cm=12)
    r.h2(f"{no}.4 System Architecture and Integration of SQL, NoSQL and Blockchain")
    r.p(f"MediTrace is a three-tier application (Figure {r.fig_no + 1}). The React single-page application talks to a Flask REST API "
        "over HTTPS/JSON. The service layer uses PyMySQL for MySQL, PyMongo for MongoDB and web3.py for the smart contract. "
        "Each kind of data is placed in the store that suits it best, and three keys link the stores:")
    r.table(["Link", "MySQL", "MongoDB", "Blockchain"], [
        ("Batch identity", "BATCH.batch_no", "scan_logs.batch_no", "batchKey = keccak256(batch_no)"),
        ("Integrity fingerprint", "BATCH.batch_hash (SHA-256)", "scan_logs.db_hash / chain_hash", "Batch.batchHash"),
        ("Transaction proof", "BATCH.reg_tx_hash, CUSTODY_TRANSFER.tx_hash", "—", "transaction receipt / CustodyTransferred event"),
        ("Organisation", "ORGANIZATIONS.org_id, wallet_address", "organization_geo.org_id", "custody wallet address"),
        ("User", "USER_ACCOUNT.user_id", "scan_logs.user_id, prescriptions.user_id", "—"),
    ], widths=[3.2, 4.6, 4.2, 4.6], size=9.5, caption="Cross-store linkage")
    r.figure(fig("architecture.png"), "System architecture of MediTrace", width_cm=16.5)
    r.p("**Consistency.** Batch registration and custody transfer run inside a MySQL transaction. The stock row is locked "
        "(SELECT … FOR UPDATE), the rules are checked, the blockchain transaction is sent, and only when it succeeds is "
        "the stored procedure called and the transaction committed; a blockchain failure rolls everything back. The smart "
        "contract independently enforces the same rules (duplicate batch, only the holder can transfer, sufficient "
        "quantity), so neither copy can drift without being detected.")


def _schema_table(r):
    r.table(["Relation", "Attributes and keys"], SCHEMA, widths=[3.8, 12.8], size=9.5, caption="Final relational schema (MySQL)")


def ch5_normalization(r, no=5, with_query_report=True):
    r.chapter(no, "Relational Schema and Normalization")
    r.p("A relational schema defines the logical structure of the database: the relations, their attributes, keys and the "
        "constraints between them. MediTrace's schema was derived from the ER model (Chapter 3) and then checked "
        "against the normal forms using functional dependencies, so that every fact is stored once and update, insertion "
        "and deletion anomalies cannot occur.")
    r.h2(f"{no}.1 Relational Model")
    _schema_table(r)
    r.p("Integrity rules are enforced inside the database, not only in the application:", indent=False)
    r.table(["Rule", "Mechanism"], [
        ("Duplicate batch rejected", "UNIQUE(batch_no), UNIQUE(reg_tx_hash) + smart-contract check DUPLICATE_BATCH"),
        ("expiry_date > mfg_date; quantities positive", "CHECK constraints on BATCH, STOCK, CUSTODY_TRANSFER, DONATION_*, REDISTRIBUTION"),
        ("Sender ≠ receiver", "CHECK (from_org_id <> to_org_id)"),
        ("Inspector has no organisation; others must have one", "CHECK on USER_ACCOUNT (role, org_id)"),
        ("Only a current holder transfers, quantity ≤ stock", "Stored procedure sp_transfer_custody with row lock (FOR UPDATE), SIGNAL on violation"),
        ("Batch fingerprint immutable", "BEFORE UPDATE trigger trg_batch_immutable"),
        ("Every stock change audited; audit append-only", "AFTER INSERT/UPDATE triggers on STOCK; BEFORE UPDATE/DELETE triggers on STOCK_AUDIT"),
        ("Near-expiry flagging", "EVENT ev_daily_expiry_scan → sp_generate_expiry_alerts(); UNIQUE(stock_id, alert_level)"),
        ("Donation safety", "sp_match_redistribution and view v_donatable_listings read SCHEDULE_RULE"),
        ("Referential integrity", "Foreign keys ON DELETE RESTRICT (CASCADE only STOCK → STOCK_AUDIT)"),
        ("Least privilege", "Roles r_manufacturer, r_distributor, r_pharmacy, r_ngo, r_inspector, r_app with GRANT"),
    ], widths=[6.0, 10.6], size=9.5, caption="Integrity constraints and where they are enforced")

    r.h2(f"{no}.2 Normalization")
    r.p("Normalization organises relations to remove redundancy. A relation is in **1NF** if all attributes are atomic; "
        "in **2NF** if, in addition, no non-prime attribute depends on part of a candidate key; in **3NF** if no non-prime "
        "attribute depends transitively on a key through another non-prime attribute; and in **BCNF** if the determinant of "
        "every non-trivial functional dependency is a superkey. The walk-through starts from the single wide relation a "
        "pharmacy would naturally keep in a spreadsheet, using real rows from the MediTrace database.")
    r.h3("Functional dependencies")
    r._fd_table = r.tab_no + 1
    r.table(["Relation", "Functional dependencies", "Candidate keys"], FDS, widths=[3.4, 9.0, 4.2], size=9,
            caption="Functional dependencies and candidate keys of the final relations")

    r.figure(fig("normalization", "fig0_unf_bare.png"), "MediTrace schema in Unnormalized Form (UNF): nested relations with repeating groups",
             width_cm=17, max_height_cm=9)
    r.h2(f"{no}.3 First Normal Form (1NF)")
    r.p("Unnormalised relation STOCK_RAW(org_name, org_type, licence_no, batch_no, medicine, schedule, donation_allowed, "
        "mfg_date, expiry_date, quantity, alert_levels, transfers). alert_levels and transfers are repeating groups: one "
        "cell holds several values.")
    r.table(["org_name", "licence_no", "batch_no", "medicine", "schedule", "expiry_date", "qty", "alert_levels", "transfers"], [
        ("CarePlus Pharmacy", "KA-RET-2022-5521", "SP-PCM-2601", "Paracip 500", "OTC", "2027-01-13", "490", "60, 90", "from KarnaMed 1200; to Seva 500"),
        ("CarePlus Pharmacy", "KA-RET-2022-5521", "ML-MET-2601", "Glucomet 500", "G", "2027-01-28", "980", "60, 90", "from SouthStar 1500"),
        ("WellCare Pharmacy", "KA-RET-2021-4410", "SP-PCM-2601", "Paracip 500", "OTC", "2027-01-13", "800", "60, 90", "from KarnaMed 800"),
    ], size=8, caption="UNF: STOCK_RAW with repeating groups (sample rows)")
    r.p("To reach 1NF, each repeating group becomes its own relation with one atomic value per row: one row per "
        "(stock line, alert level) in EXPIRY_ALERT, and one row per hop in CUSTODY_TRANSFER(batch, from_org, to_org, "
        "quantity, time, tx_hash). The composite attribute location is split into atomic latitude and longitude. The "
        "remaining relation STOCK_1NF(org_id, batch_no, org_name, org_type, licence_no, medicine, schedule, "
        "donation_allowed, mfg_date, expiry_date, quantity) has key (org_id, batch_no) and only atomic values.")
    r.table(["stock_id", "alert_level", "generated_on", "status"], [
        ("13", "60", "2026-11-29", "LISTED"), ("13", "90", "2026-11-29", "LISTED"), ("28", "60", "2026-11-29", "LISTED"), ("28", "90", "2026-11-29", "LISTED")],
        size=9, caption="1NF: EXPIRY_ALERT holds one level per row (key: stock_id, alert_level)")
    r.figure(fig("normalization", "fig1_1nf_bare.png"), "MediTrace schema in First Normal Form (1NF): atomic attributes, repeating groups flattened, composite primary keys",
             width_cm=17, max_height_cm=9)

    r.h2(f"{no}.4 Second Normal Form (2NF)")
    r.p("In STOCK_1NF the key is (org_id, batch_no), but most attributes depend on only part of it:")
    r.bullets(["org_id → org_name, org_type, licence_no (partial dependency on the organisation)",
               "batch_no → medicine, schedule, donation_allowed, mfg_date, expiry_date (partial dependency on the batch)",
               "(org_id, batch_no) → quantity (full dependency, the only fact about the pair)"])
    r.p("Removing the partial dependencies gives ORGANIZATIONS(org_id, org_name, org_type, licence_no, …), "
        "BATCH(batch_id, batch_no, medicine_id, mfg_date, expiry_date, …) and the associative relation STOCK(stock_id, "
        "batch_id, org_id, quantity_available) with UNIQUE(batch_id, org_id). quantity_available now depends on the whole "
        "pair. EXPIRY_ALERT is also in 2NF: with key (stock_id, alert_level), generated_on and status depend on the whole key. "
        "Every other relation has a single-attribute primary key, so it cannot have partial dependencies.")
    r.table(["stock_id", "batch_id", "org_id", "quantity_available"], [("13", "1", "5", "490"), ("28", "8", "5", "980"), ("14", "1", "6", "800")],
            size=9, caption="2NF: STOCK keeps only the fact that depends on the whole (batch, organisation) pair")
    r.figure(fig("normalization", "fig2_2nf_bare.png"), "MediTrace schema in Second Normal Form (2NF): partial dependencies removed, surrogate keys introduced; "
             "the notes mark the transitive dependencies that 3NF removes", width_cm=16, max_height_cm=21)

    r.h2(f"{no}.5 Third Normal Form (3NF)")
    r.p("The 2NF relations were then checked for transitive dependencies (key → non-prime attribute → another non-prime "
        "attribute). Five were found during design and removed:")
    r.table(["Relation (before)", "Transitive / redundant dependency", "Decomposition (after)"], [
        ("MEDICINE(medicine_id, …, schedule_code, donation_allowed, min_shelf_life_days)",
         "medicine_id → schedule_code → donation_allowed, min_shelf_life_days",
         "MEDICINE(…, schedule_code FK) + SCHEDULE_RULE(schedule_code, donation_allowed, min_shelf_life_days, description)"),
        ("BATCH(batch_id, medicine_id, brand_name, generic_name, manufacturer, …)",
         "batch_id → medicine_id → brand_name, generic_name, manufacturer",
         "BATCH keeps only medicine_id; medicine details stay in MEDICINE"),
        ("STOCK_AUDIT(audit_id, …, old_quantity, new_quantity, quantity_change)",
         "audit_id → (old_quantity, new_quantity) → quantity_change (derivable)",
         "quantity_change dropped; computed as new_quantity − old_quantity in queries"),
        ("USER_ACCOUNT(user_id, org_id, role = MANUFACTURER/…)",
         "user_id → org_id → org_type, and role repeated org_type",
         "role reduced to privilege level {ADMIN, STAFF, INSPECTOR}; capability taken from ORGANIZATIONS.org_type"),
        ("DONATION_REQUEST(request_id, listing_id, requesting_org_id, …) + REDISTRIBUTION(listing_id, request_id)",
         "redistribution_id → request_id → listing_id duplicates REDISTRIBUTION.listing_id",
         "DONATION_REQUEST asks for a medicine_id; the listing is chosen only in REDISTRIBUTION"),
    ], widths=[5.3, 5.3, 6.0], size=8.5, caption="Transitive dependencies removed to reach 3NF")
    r.p("ORGANIZATIONS was also checked for city → state. City names are not unique across Indian states (for example, "
        "Aurangabad exists in Maharashtra and Bihar), so city does not functionally determine state and no decomposition "
        "is needed. Likewise, CUSTODY_TRANSFER stores only batch_id and the two org_ids, not names or dates that belong to "
        "BATCH or ORGANIZATIONS.")
    r.table(["schedule_code", "donation_allowed", "min_shelf_life_days"], [("OTC", "1", "30"), ("G", "1", "30"), ("H", "0", "0"), ("H1", "0", "0"), ("X", "0", "0")],
            size=9, caption="3NF: SCHEDULE_RULE stores each schedule's donation policy once")
    r.figure(fig("normalization", "fig3_3nf_bare.png"), "MediTrace schema in Third Normal Form (3NF/BCNF): transitive dependencies removed; referential integrity constraints",
             width_cm=16, max_height_cm=21)

    r.h2(f"{no}.6 Boyce-Codd Normal Form (BCNF)")
    r.p(f"For BCNF, every determinant must be a candidate key. In Table {r._fd_table} every left-hand side is a primary key or a column "
        "or column set declared UNIQUE (licence_no, wallet_address, username, email, batch_no, reg_tx_hash, tx_hash, "
        "(batch_id, org_id), (stock_id, alert_level), (org_id, brand_name, strength, dosage_form), transfer_id). No "
        "non-key attribute determines anything else, so all thirteen relations are in BCNF, and therefore also in 3NF, "
        "2NF and 1NF.")
    r.table(["Relation", "1NF", "2NF", "3NF", "BCNF"], [(t, "Yes", "Yes", "Yes", "Yes") for t, _ in SCHEMA], widths=[6, 2, 2, 2, 2],
            size=9.5, caption="Normal form compliance of every relation")
    if with_query_report:
        query_report(r, f"{no}.7")
        report_module(r, f"{no}.8")


def query_report(r, num):
    r.h2(f"{num} Query Report (SQL and NoSQL)")
    r.p("The schema was loaded into MySQL 8.0 and MongoDB 7.0, filled with the seed data (11 organisations, 8 medicines, "
        "11 batches, 23 on-chain custody transfers, scans, alerts and donations), and the test queries were executed. "
        f"Table {r.tab_no + 1} summarises every query and its result. Figures {r.fig_no + 1} to {r.fig_no + 4} show selected executions, and the full set is in "
        "the Component 4 document.")
    rows = [(x["id"], x["title"], QUERY_NOTES.get(x["id"], "")) for x in RESULTS]
    r.table(["#", "Query", "Result obtained"], rows, widths=[1.1, 6.5, 9.0], size=8.5, caption="Summary of SQL and NoSQL queries executed")
    for qid, cap in (("Q1", "Execution of Q1: provenance timeline of batch SP-PCM-2601"),
                     ("Q6", "Execution of Q6: listings that pass the donation-safety rules"),
                     ("Q8", "Execution of Q8: the audit trigger records a stock change"),
                     ("M4", "Execution of M4: nearest NGOs using $geoNear on the 2dsphere index")):
        r.figure(fig("component4", f"{qid}.png"), cap, width_cm=16.5, max_height_cm=10)


def report_module(r, num):
    import sys
    sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__file__), "..", "..", "backend"))
    from routes.reports import CATALOG
    r.h2(f"{num} Report Generation from the Application")
    r.p("The same queries are available to users inside MediTrace through the Reports page, so a report can be generated on demand "
        f"rather than only in a database client. The catalogue below holds {sum(1 for x in CATALOG.values() if x['store'] == 'MySQL')} SQL "
        f"and {sum(1 for x in CATALOG.values() if x['store'] == 'MongoDB')} MongoDB reports. A user picks a report, fills in its parameters "
        "and gets the result table together with the exact SQL statement or aggregation pipeline that produced it, a CSV export and a "
        "print layout that can be saved as PDF. Each report is restricted to the roles that need it, and every non-inspector is "
        "automatically limited to the rows of their own organisation (the `%(scope)s` parameter).")
    rows = [(x["title"], x["store"], ", ".join(p["label"] for p in x["params"]) or "—", x["description"]) for x in CATALOG.values()]
    r.table(["Report", "Store", "Parameters", "What it shows"], rows, widths=[4.4, 1.9, 3.0, 7.3], size=8.5,
            caption="Report catalogue available in the application")
    r.p("Two views support the waste-risk reports and forecast: `v_consumption_30d` derives net units sold per stock line in the "
        "last 30 days (stock decreases recorded by the audit trigger minus custody transfers out), and `v_waste_forecast` turns it "
        "into projected sales and projected surplus at expiry. Both are derived on demand, so nothing that can be computed is stored, "
        "and the normal forms of Section 5.2 are preserved.")
    for shot, cap in (("report-sql.png", "Generated MySQL report (stock expiring within N days) with the SQL that produced it"),
                      ("report-mongo.png", "Generated MongoDB report ($geoNear) with its aggregation pipeline"),
                      ("report-window.png", "Generated report using a window function (top pharmacy per medicine)"),
                      ("report-print.png", "Printable / PDF layout of a generated report")):
        r.figure(fig("screens", shot), cap, width_cm=15.5, max_height_cm=10.5)


def ch6_forms(r, no=6):
    r.chapter(no, "Design of Forms, Security and Validation")
    r.h2(f"{no}.1 Security")
    r.p("Security in MediTrace protects three things: the identity of the organisations that move medicines, the integrity "
        "of the batch and custody records, and the privacy of patient prescriptions. It is applied in layers, so a weakness "
        "in one layer is caught by another.")
    for title, txt in (
        ("Authentication and session management", "Passwords are hashed with bcrypt (cost 12, per-user salt) and never stored "
         "or logged in plain text. A successful login returns a JWT signed with HMAC-SHA256 that expires after 8 hours. Five "
         "failed logins for a username from one address lock it for five minutes, which slows down brute-force attacks. "
         "The login error message does not reveal whether the username exists."),
        ("Authorisation", "Every API endpoint declares which organisation types may call it (for example, only manufacturers "
         "can register batches and only NGOs can raise requests), and organisations that are not yet verified are blocked "
         "from all write operations. Data is always filtered by the caller's org_id, so one pharmacy can never read or change "
         "another's stock. In the database, MySQL roles (r_manufacturer, r_pharmacy, r_ngo, r_inspector, r_app) grant only "
         "the privileges each role needs: for example, a pharmacy role has no INSERT on BATCH, and NGOs can read only the "
         "v_donatable_listings view."),
        ("Integrity and tamper evidence", "The SHA-256 fingerprint of each batch is written to the blockchain, and a "
         "BEFORE UPDATE trigger prevents batch_no, batch_hash and reg_tx_hash from ever being changed through SQL. If anyone "
         "edits a batch's details directly in the database, the recomputed hash no longer matches the chain and the next "
         "scan reports TAMPERED (shown in the demo by editing SP-PCM-2603). Custody transfers must be signed by the sender's "
         "wallet and are checked by the contract. The stock audit trail is append-only: triggers reject UPDATE and DELETE on "
         "STOCK_AUDIT."),
        ("Injection and request safety", "All SQL uses parameterised queries (%s placeholders in PyMySQL); no user input is ever "
         "concatenated into SQL. MongoDB queries are built as dictionaries, never from strings. State-changing operations use "
         "POST with JSON bodies. Responses carry X-Content-Type-Options, X-Frame-Options and Referrer-Policy headers, CORS is "
         "restricted to the front-end origin, and uploads are limited to 5 MB."),
        ("Privacy of prescriptions", "Prescription images (GridFS) and OCR text are encrypted with AES-256-GCM before they reach "
         "MongoDB, and only the uploader or an inspector can read them. Nothing from a prescription and no patient data is "
         "ever written to the blockchain, in line with the DPDP Act 2023."),
        ("Session protection", "Signing up shows a live password-strength meter, and the server rejects passwords shorter than 8 "
         "characters or without both letters and digits. A signed-in session ends automatically after 15 minutes without keyboard or "
         "mouse activity (with a one-minute warning), and every token expires after 8 hours, so an unattended pharmacy terminal "
         "cannot be misused."),
        ("Safe report generation", "Users can never type SQL. Reports run only from a fixed catalogue; each entry lists the roles "
         "allowed to run it, its parameters are type- and range-checked and bound as query parameters, and the caller's "
         "organisation is added as a scope so that one pharmacy cannot read another's data. MongoDB reports are built as "
         "pipelines in code, never from text."),
        ("Reliability", "Multi-step operations are atomic: if the blockchain transaction fails, the MySQL transaction is rolled "
         "back. A health endpoint and the status bar in the UI show whether MySQL, MongoDB and the blockchain are reachable.")):
        r.h3(title)
        r.p(txt)
    r.h2(f"{no}.2 Forms and Validation in MediTrace")
    r.p("Every form validates input twice. The React form checks the rules while the user types and shows the message under "
        "the field. The Flask API repeats every check (validation.py) because a client can be bypassed, and the database "
        "has the final say through constraints, triggers and procedures. Server-side field errors are mapped back to the "
        "same fields in the form.")
    r.table(["Form", "Fields", "Validation rules (client + server + database)"], [
        ("Organisation registration", "name, type, licence no., address, city, state, e-mail, latitude, longitude, username, e-mail, password",
         "required fields; licence 5–40 chars [A-Z0-9/-] and unique; valid e-mails; lat ∈ [−90, 90], lng ∈ [−180, 180] (also CHECK constraints); username 3–40 chars, unique; password ≥ 8 chars with letters and digits; passwords must match"),
        ("Login", "username / e-mail, password", "both required; generic error on failure; lock-out after 5 failures"),
        ("Register medicine", "brand, generic, strength, dosage form, schedule, ATC", "brand and generic required; dosage form and schedule from fixed lists; ATC code pattern (e.g. N02BE01); duplicate product rejected (UNIQUE)"),
        ("Register batch", "medicine, batch no., mfg date, expiry date, quantity", "medicine must belong to the caller; batch no. 4–40 chars and unique (MySQL + contract); mfg ≤ today; expiry > mfg (CHECK) and > today; quantity integer ≥ 1"),
        ("Transfer custody", "batch, receiver, quantity", "caller must hold the batch; quantity ≥ 1 and ≤ available (form, API, procedure under row lock, contract); receiver verified, not a manufacturer and not the sender (CHECK); recalled batches blocked"),
        ("Dispense", "quantity", "≤ available; expired or recalled stock cannot be dispensed; change audited"),
        ("List for donation", "stock line, quantity", "schedule must allow donation; days left ≥ min_shelf_life_days; quantity ≤ available − already listed"),
        ("Donation request", "medicine, quantity", "only donatable schedules offered; quantity 1–100000"),
        ("Match / auto-match", "listing, request, quantity", "same medicine; both open; rules re-checked in sp_match_redistribution; quantity ≤ remaining offered and needed"),
        ("Verify batch", "code (typed or QR)", "MEDITRACE: prefix or URL stripped; normalised to upper case; max 80 chars"),
        ("Prescription upload", "image", "PNG/JPEG/WEBP only, ≤ 5 MB, verified to be a real image; OCR matches need user confirmation"),
        ("Report parameters", "batch no., days, minimum units, km, type", "only reports allowed for the role; integers within each report's min-max range; choices from a fixed list; text trimmed and limited to 60 chars; bound as parameters; org scope added by the server"),
    ], widths=[3.3, 4.3, 9.0], size=8.5, caption="Forms and their validation rules")
    for shot, cap in (("form-register-validation.png", "Registration form showing client-side validation messages"),
                      ("form-password-meter.png", "Password-strength meter on the registration form"),
                      ("report-validation.png", "Report parameter outside its allowed range is rejected"),
                      ("form-login-error.png", "Login with a wrong password"),
                      ("form-batch-validation.png", "Batch form rejecting an expiry date before the manufacturing date and a zero quantity"),
                      ("form-batch-duplicate.png", "Duplicate batch number rejected by the server"),
                      ("form-transfer-validation.png", "Transfer form refusing more units than are in stock"),
                      ("form-transfer-success.png", "Successful custody transfer with its blockchain transaction hash")):
        r.figure(fig("screens", shot), cap, width_cm=15.5, max_height_cm=10.5)


def ch7_conclusion(r, no=7):
    r.chapter(no, "Conclusion")
    r.h2(f"{no}.1 Conclusion")
    for t in (
        "MediTrace shows that one well-designed database can tackle counterfeit medicines and medicine wastage together. "
        "The relational core of thirteen BCNF relations records who made, held and moved every batch, with integrity "
        "enforced inside MySQL by constraints, triggers, stored procedures, a scheduled event and role-based privileges. "
        "MongoDB holds the data that does not fit a fixed schema (scan logs, encrypted prescriptions and geo-located "
        "organisations) and answers the nearest-NGO question with a single $geoNear query. The Ethereum smart contract "
        "holds what must never change, the fingerprint of every batch and every custody transfer, so a scan can prove "
        "whether a database record was altered.",
        "The working prototype covers the full workflow: organisations are verified, batches are registered on-chain with QR "
        "codes, custody is transferred and audited, packs are verified as genuine, tampered, duplicate or unknown, "
        "near-expiry stock is flagged automatically, and safe stock is matched to the nearest NGO and shipped with an "
        "on-chain record. A waste-risk forecast learns each pharmacy's sales trend from the audit trail and flags stock that will "
        "expire unsold early enough to donate it, and a reports module generates 18 parameterised SQL and MongoDB reports with "
        "CSV and PDF output. Prescription OCR helps users find stock nearby. The test queries ran on the live databases and "
        "returned the expected results, including the cases where rules correctly reject invalid operations.",
        "From a database-design point of view the project exercised the whole lifecycle: requirements, ER modelling, "
        "mapping, functional-dependency analysis up to BCNF, physical design with indexes and constraints, procedural SQL, "
        "a document database with validators and geo-indexes, and their integration with a blockchain."):
        r.p(t)
    r.h2(f"{no}.2 Future Enhancements")
    r.bullets([
        "Move the custody ledger to a permissioned network (Hyperledger Fabric) and let each organisation sign with its own wallet (MetaMask or a hardware key).",
        "Integrate GS1 serialisation and the government track-and-trace APIs so that real pack-level codes can be verified.",
        "Use ML to forecast demand per pharmacy, and route near-expiry stock before alerts are needed.",
        "Add a mobile app with offline scanning, and SMS verification for patients without smartphones.",
        "Shard MongoDB scan logs and partition MySQL transfer history by year for nation-wide scale.",
    ])


def references(r, no=8):
    r.chapter(no, "References")
    for i, ref in enumerate(REFERENCES, 1):
        r.p(f"[{i}] {ref}", indent=False, align="left")


def appendix(r, no=9):
    r.chapter(no, "Appendix: Snapshots")
    r.p("The following snapshots were captured from the running MediTrace prototype (React front end served by Flask, with "
        "MySQL 8, MongoDB 7 and a local Hardhat Ethereum node).", indent=False)
    for shot, cap in SCREENS:
        r.figure(fig("screens", shot), cap, width_cm=15.5, max_height_cm=10.5)
