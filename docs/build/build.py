"""Builds every component document and the final report into docs/ (DOCX + PDF).

    python docs/build/build.py            # all
    python docs/build/build.py final c4   # selected
"""
import os
import sys

import chapters as ch
from content import QUERY_NOTES, RESULTS, SCHEMA
from docx_lib import PROJECT, TEAM, Report, fig, find_pages, to_pdf

DOCS = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ROMAN = ["i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x"]


# ---------------------------------------------------------------- full reports (RVCE format)
FULL_CHAPTERS = [ch.ch1_introduction, ch.ch2_srs, ch.ch3_er, ch.ch4_dfd, ch.ch5_normalization, ch.ch6_forms,
                 ch.ch7_conclusion, ch.references, ch.appendix]
MIDTERM_CHAPTERS = [ch.ch1_introduction, ch.ch2_srs, ch.ch3_er, ch.ch4_dfd, ch.ch5_normalization]


def compose(subtitle, chapter_fns, toc=None, lof=None, extra=None, component=None):
    r = Report()
    r.first_section(header=False, footer="none")
    r.cover(subtitle, component)
    r.certificate()
    r.new_section(numbering="lowerRoman", start=1, header=False, footer="center")
    r.acknowledgement()
    ch.abstract(r)
    r.toc(toc or [])
    r.toc(lof or [], figures=True)
    r.new_section(numbering="decimal", start=1, header=True, footer="full")
    for i, fn in enumerate(chapter_fns, 1):
        fn(r, i)
    if extra:
        extra(r, len(chapter_fns) + 1)
    return r


def build_full(name, subtitle, chapter_fns, extra=None, component=None):
    path = os.path.join(DOCS, name + ".docx")
    # pass 1: placeholder page numbers (same number of rows so pagination does not move)
    r = compose(subtitle, chapter_fns, extra=extra, component=component)
    heads, figs = r.headings, r.figures
    fm = [(0, "Acknowledgement", "i"), (0, "Abstract", "ii"), (0, "Table of Contents", "iii"), (0, "List of Figures", "iv")]
    toc = fm + [(lvl, txt, "00") for lvl, txt, _ in heads]
    lof = [(str(n), c, "00") for n, c in figs]
    r = compose(subtitle, chapter_fns, toc, lof, extra=extra, component=component)
    r.save(path)
    pdf = to_pdf(path)
    # locate pages
    _, total = find_pages(pdf, [])
    found, _ = find_pages(pdf, [("body", "CHAPTER 1", 3)])
    body = found["body"]
    needles = [(f"h{i}", key, body - 1) for i, (_, _, key) in enumerate(heads)]
    needles += [(f"f{n}", f"Figure {n}:", body - 1) for n, _ in figs]
    needles += [("ack", "Acknowledgement", 1), ("abs", "Abstract", 1), ("toc", "Table of Contents", 1), ("lof", "Figure No Figure Name", 1)]
    pages, _ = find_pages(pdf, needles)
    # chapter sub-headings: search after their chapter page
    chap_page = body
    for i, (lvl, _, key) in enumerate(heads):
        if lvl == 1:
            chap_page = pages.get(f"h{i}", chap_page)
        else:
            p2, _ = find_pages(pdf, [(f"h{i}", key, chap_page - 1)])
            pages[f"h{i}"] = p2.get(f"h{i}", chap_page)
    front_start = pages.get("ack", 3)
    rom = lambda k: ROMAN[pages[k] - front_start] if k in pages else "i"
    fm = [(0, "Acknowledgement", rom("ack")), (0, "Abstract", rom("abs")), (0, "Table of Contents", rom("toc")), (0, "List of Figures", rom("lof"))]
    toc = fm + [(lvl, txt, pages.get(f"h{i}", body) - body + 1) for i, (lvl, txt, _) in enumerate(heads)]
    lof = [(str(n), c, pages.get(f"f{n}", body) - body + 1) for n, c in figs]
    r = compose(subtitle, chapter_fns, toc, lof, extra=extra, component=component)
    r.save(path)
    to_pdf(path)
    print(f"  {name}: {total} pages")


# ---------------------------------------------------------------- short component documents
def component_doc(title, subtitle):
    r = Report()
    r._header_footer(r.doc.sections[0], True, "full")
    r.p("RV College of Engineering®, Bengaluru – 59 · Department of Computer Science and Engineering", align="center", bold=True, after=2)
    r.p("Database Management Systems Lab (CD252IA) · Academic Year 2025-2026", align="center", after=10)
    r.p(title, align="center", bold=True, size=17, after=2)
    r.p(subtitle, align="center", italic=True, size=12, after=8)
    r.table(["USN", "Name"], [(u, n.title()) for n, u in TEAM], widths=[5, 7], size=11)
    r.p("Project: **MediTrace – Medicine Provenance and Redistribution System with Blockchain Verification** · Guide: Dr Sneha M, "
        "Associate Professor", align="center", indent=False, after=10)
    return r


def save_component(r, name):
    path = os.path.join(DOCS, name + ".docx")
    r.save(path)
    to_pdf(path)
    print("  " + name)


def rubric_table(r, rows):
    r.table(["Rubric criterion", "Marks", "Where it is addressed"], rows, widths=[5.0, 1.6, 10.0], size=9.5, header_fill="E2EFDA")


def viva(r, qas):
    r.h2("Viva preparation")
    for q, a in qas:
        r.p(f"**Q. {q}**", indent=False, after=1)
        r.p(a, indent=False, after=6)


# ---- Component 4
def build_c4():
    r = component_doc("Component 4: Test – SQL and NoSQL Queries", "Revised test: 12 MySQL queries and 7 MongoDB queries, executed on the live MediTrace databases")
    rubric_table(r, [
        ("Write-up: correct queries, simple and optimal", "5", "Each query uses the minimum joins, filters before grouping, sargable predicates on indexed columns, and reads rules from tables instead of constants (Part A, Part B)"),
        ("Execution of SQL queries", "10", "All 12 SQL queries executed with the mysql client on MySQL 8.0; outputs below (Q9 and Q10 deliberately show rule enforcement)"),
        ("Execution of NoSQL queries", "5", "All 7 queries executed with mongosh on MongoDB 7.0; outputs below"),
    ])
    r.h2("What changed from the previous version of this test")
    r.table(["Earlier query", "Problem", "Revision"], [
        ("Q4 HAVING SUM(quantity) > 0", "HAVING repeated a filter that belongs in WHERE, so empty stock lines were grouped and then discarded", "Filter in WHERE before grouping; HAVING now expresses a real group condition (≥ 1000 units)"),
        ("Q6 DATEDIFF(...) >= 30", "Minimum shelf life hard-coded; recalled batches not excluded", "Reads r.min_shelf_life_days from SCHEDULE_RULE and requires b.status = 'ACTIVE'"),
        ("Q8 trigger inserting quantity_change", "quantity_change is derivable (new − old) and was removed from STOCK_AUDIT to satisfy 3NF; CREATE TRIGGER failed if it already existed", "The trigger lives in the schema scripts; the test exercises it and derives quantity_change in the SELECT"),
        ("M4 $near with 10 km", "No distance in the output, and only one NGO lies within 10 km of the pharmacy", "$geoNear returns distance_km, with the radius set to 15 km so the three nearest NGOs appear"),
        ("M5 ObjectId(\"<id>\")", "Placeholder id: the query could not run as written", "findOne picks the pending prescription and updateOne uses its real _id"),
        ("—", "No stored procedure, constraint, window function or index evidence", "Added Q9 (procedure SIGNAL), Q10 (UNIQUE), Q11 (RANK window), Q12 (EVENT) and M6, M7 (date aggregation, explain plan)"),
    ], widths=[3.6, 6.3, 6.7], size=8.5)
    r.h2("Setup")
    r.p("Database: `meditrace`, loaded from database/mysql/01_schema.sql … 07_reference_data.sql and seeded through the "
        "application with `python manage.py reset` (11 organisations, 8 medicines, 11 batches, 23 on-chain transfers, scans, "
        "alerts and donations). The queries live in queries/component4/sql_queries.sql and nosql_queries.js, and "
        "`python queries/component4/run_component4.py` re-runs all of them and saves each output.", indent=False)
    for part, lang in (("Part A: SQL queries (MySQL 8.0)", "sql"), ("Part B: NoSQL queries (MongoDB 7.0)", "js")):
        r.h2(part)
        for x in [x for x in RESULTS if x["lang"] == lang]:
            r.h3(f"{x['id']}. {x['title']}")
            r.p(f"**Result:** {QUERY_NOTES[x['id']]}", indent=False)
            r.figure(fig("component4", f"{x['id']}.png"), f"Execution of {x['id']} with its real output", width_cm=16.5, max_height_cm=12)
    viva(r, [
        ("Why filter in WHERE rather than HAVING in Q4?", "WHERE removes rows before grouping, so fewer rows are aggregated. HAVING is only for conditions on aggregates, such as SUM(quantity) ≥ 1000."),
        ("Why NOT EXISTS in Q5 instead of NOT IN?", "NOT EXISTS stops at the first matching transfer per batch, uses the (batch_id, transfer_time) index, and is not affected by NULLs, whereas NOT IN returns nothing if the subquery yields a NULL."),
        ("How do you know the MongoDB query is optimal?", "M7's explain() shows IXSCAN on the compound (batch_no, scanned_at) index with no SORT stage, so neither a collection scan nor an in-memory sort is needed."),
        ("Why does Q9 return an error, and is that a correct result?", "Yes. The procedure must refuse to move more units than the sender holds; SIGNAL SQLSTATE '45000' aborts it without changing any rows, which is the expected behaviour."),
    ])
    save_component(r, "Component_4_Test_SQL_NoSQL_Queries")


# ---- Component 6
def build_c6():
    r = component_doc("Component 6: Normalization", "Functional dependencies, 1NF → 2NF → 3NF → BCNF for every MediTrace relation")
    rubric_table(r, [
        ("1NF and 2NF", "2", "Sections 1.3–1.4: repeating groups removed; partial dependencies on (org_id, batch_no) removed; all 13 relations satisfy 2NF"),
        ("3NF (and BCNF)", "2", "Sections 1.5–1.6: five transitive dependencies removed; every determinant is a candidate key (Table of FDs)"),
        ("File maintenance and updating", "2", "This document, the SQL scripts in database/mysql and the full report in docs/"),
        ("Viva: concepts, mapping, communication", "4", "Viva preparation section"),
    ])
    r.headings.append((0, "", ""))  # so the first chapter does not page-break
    ch.ch5_normalization(r, 1, with_query_report=False)
    r.h2("1.7 Proof in the implementation")
    r.p("The normalised design is exactly what database/mysql/01_schema.sql creates. Candidate keys are declared as PRIMARY "
        "KEY or UNIQUE, so the DBMS itself rejects any row that would violate a dependency (for example, a second stock row "
        "for the same (batch_id, org_id), or a second alert for the same (stock_id, alert_level)). Derived values "
        "(days_to_expiry, expiry status, quantity_change) are computed in the views v_batch_status and v_current_holdings and in "
        "queries, never stored.", indent=False)
    r.p("The standalone versions of Figures 0–3 (with their own titles, for printing) are in docs/figures/normalization/.", indent=False)
    viva(r, [
        ("What anomaly would the unnormalised STOCK_RAW cause?", "Update anomaly: changing CarePlus's licence number means editing every stock row. Insertion anomaly: a new pharmacy cannot be recorded until it holds stock. Deletion anomaly: selling the last unit of the only batch deletes the pharmacy's details."),
        ("Why is STOCK in 2NF only after decomposition?", "With key (org_id, batch_no), org_name depends only on org_id and expiry_date only on batch_no, which are partial dependencies. After the split only quantity_available remains, and it depends on the whole pair."),
        ("Which transitive dependency mattered most?", "medicine_id → schedule_code → donation_allowed. Keeping the donation policy in MEDICINE would have to be repeated for every Schedule H product and could become inconsistent; SCHEDULE_RULE stores it once and the matching procedure reads it."),
        ("Why remove quantity_change from STOCK_AUDIT?", "(old_quantity, new_quantity) → quantity_change, and that determinant is not a key. Storing it risks inconsistency; computing it costs one subtraction."),
        ("Is every relation in BCNF?", "Yes. Every FD's left side is a primary key or a UNIQUE column or set (licence_no, batch_no, tx_hash, (batch_id, org_id), …), which makes it a superkey."),
        ("Is city → state a dependency?", "No. City names repeat across states (Aurangabad in Maharashtra and Bihar), so ORGANIZATIONS is not decomposed further."),
    ])
    save_component(r, "Component_6_Normalization")


# ---- Component 7
def build_c7():
    def progress(r, no):
        r.chapter(no, "Implementation Status and Next Steps")
        r.p("By the midterm the complete database layer and a working prototype are in place:", indent=False)
        r.bullets(["MySQL schema (13 tables, 5 views, 7 triggers, 3 procedures, 1 event, 6 roles) in database/mysql.",
                   "MongoDB collections with $jsonSchema validators, GridFS and 2dsphere / compound indexes.",
                   "MediTraceRegistry smart contract deployed on a local Hardhat node and integrated through web3.py.",
                   "Flask API and React UI for all five roles; seed data created through the API, including 44 days of replayed dispensing history.",
                   "Report generation inside the application: 13 SQL and 5 MongoDB reports with parameters, CSV export and print/PDF (Section 5.8).",
                   "Waste-risk forecast from dispensing history, and 24 automated end-to-end tests that all pass."])
        r.table(["Rubric criterion (Component 7)", "Marks", "Where it is addressed in this report"], [
            ("Objective and scope", "5", "Chapter 1: Sections 1.1 Objective and 1.2 Scope"),
            ("Software requirement specification", "5", "Chapter 2: software, hardware, functional (2.3.1–2.3.7) and non-functional requirements"),
            ("ER diagram, relational schema, normalization, report for the queries", "5", "Chapter 3 (ER diagram, mapping); Chapter 5 (schema, UNF→BCNF with Figures, query report 5.7, report generation 5.8)"),
            ("Detailed design with data flow diagrams", "5", "Chapter 4: DFD Level 0, Level 1, three Level-2 DFDs, architecture and cross-store integration"),
        ], widths=[6.0, 1.4, 9.2], size=9.5, caption="Component 7 rubric coverage")
        r.p("Remaining for the final evaluation: forms and security review, demonstration rehearsal, and the final report.", indent=False)
    build_full("Component_7_Midterm_Report", "Midterm Report", MIDTERM_CHAPTERS, extra=progress, component="Component 7: Midterm Report Evaluation")
    print("    (rubric: objectives & scope → Ch 1, SRS → Ch 2, ER/schema/normalization + query report → Ch 3 & 5, detailed design with DFD → Ch 4)")


# ---- Component 8
def build_c8():
    r = component_doc("Component 8: Design of Forms, Security and Validation", "How MediTrace protects identities, records and prescriptions, and how every form validates input")
    rubric_table(r, [
        ("Implementation: use of modern engineering tools", "2", "React + Vite, Flask, MySQL 8 roles/triggers/procedures, MongoDB validators, Solidity/Hardhat, bcrypt, JWT, AES-GCM, Tesseract, Docker (Sections 1 and 3)"),
        ("Front-end design", "2", "Validated forms with inline errors, role-based navigation, screenshots (Section 2.2)"),
        ("File maintenance and updating", "2", "This document, source code and the final report"),
        ("Viva", "4", "Viva preparation section"),
    ])
    r.h2("1. Tools and technologies used")
    r.table(["Layer", "Tool", "Used for"], [
        ("Front end", "React 18, Vite, React Router", "single-page UI with role-based routes and reusable validated form components"),
        ("Front end", "Chart.js, Leaflet, html5-qrcode", "dashboards, network map, camera QR scanning"),
        ("API", "Flask 3, PyJWT, bcrypt", "REST endpoints, token authentication, password hashing"),
        ("Database", "MySQL 8: CHECK, UNIQUE, FK, triggers, procedures, EVENT, roles", "integrity and authorisation inside the DBMS"),
        ("Database", "MongoDB 7: $jsonSchema validators, GridFS, 2dsphere", "validated documents, encrypted images, geo queries"),
        ("Blockchain", "Solidity 0.8.24, Hardhat, web3.py", "tamper-evident batch fingerprints and custody events"),
        ("Crypto", "SHA-256, AES-256-GCM (cryptography), keccak256", "fingerprints, encryption at rest, on-chain keys"),
        ("OCR", "Tesseract 5, rapidfuzz", "prescription text extraction and fuzzy matching"),
        ("Analytics", "NumPy (least-squares trend), SQL views", "waste-risk forecast from the audit trail"),
        ("Reports", "Parameterised report catalogue, CSV, print CSS", "safe on-demand SQL and MongoDB reports"),
        ("DevOps", "Docker Compose, Playwright", "one-command deployment, automated UI checks and screenshots"),
    ], widths=[2.6, 6.0, 8.0], size=9)
    r.headings.append((0, "", ""))
    ch.ch6_forms(r, 2)
    r.h2("3. Database-level security (GRANT / REVOKE)")
    r.code(open(os.path.join(DOCS, "..", "database", "mysql", "06_roles.sql")).read(), size=7.5)
    viva(r, [
        ("Why validate on both client and server?", "Client checks give instant feedback, but anyone can call the API directly, so the server repeats every rule, and the database enforces the critical ones again with constraints and procedures."),
        ("How is SQL injection prevented?", "Every statement is parameterised (cursor.execute(sql, params)), so input is always sent as data and never parsed as SQL."),
        ("How does the system detect that someone edited a batch in MySQL?", "The SHA-256 of (batch_no, medicine_id, mfg_date, expiry_date, quantity) is stored on-chain at registration. On every scan it is recomputed from MySQL; any edit changes the hash, so the scan reports TAMPERED and raises an alert."),
        ("Why bcrypt and not SHA-256 for passwords?", "bcrypt is deliberately slow and salted per user, which makes brute-force and rainbow-table attacks impractical; SHA-256 is fast and is meant for integrity fingerprints."),
        ("Users can generate reports. Could someone use that to run their own SQL?", "No. Only reports from a fixed catalogue can run; the user supplies values, not SQL. Each value is type- and range-checked and passed as a bound parameter, the report must be allowed for the user's role, and the server adds the user's organisation as a scope."),
        ("Why sign users out after 15 minutes of inactivity?", "Pharmacy and clinic terminals are shared; an unattended signed-in screen would let anyone transfer or dispense stock. The token also expires after 8 hours regardless."),
        ("What stops one pharmacy from moving another's stock?", "The API filters by the caller's org_id from the JWT; the stored procedure locks and checks the sender's own STOCK row; and the contract requires the transaction to be signed by the holder's wallet."),
    ])
    save_component(r, "Component_8_Forms_Security_Validation")


# ---- Component 9 & 11
def demo_script(r, no):
    r.chapter(no, "Demonstration Script")
    r.p("A 10-minute demonstration that touches every rubric item. Start the stack with `docker compose up --build` (or the "
        "local steps in README.md) and open http://localhost:5000. All passwords are Meditrace@123.", indent=False)
    r.table(["#", "Log in as", "Show", "Point to make"], [
        ("1", "—", "Public /verify/SP-PCM-2601", "Anyone can verify a pack; hash recomputed from MySQL equals the on-chain hash"),
        ("2", "sunrise", "Medicines → Batches → register SP-PCM-2604", "Validation, SHA-256 written on-chain, tx hash stored, QR code; duplicate batch number rejected"),
        ("3", "sunrise", "Inventory → transfer to KarnaMed", "Signed custody transfer; audit row by trigger; Custody history"),
        ("4", "karnamed", "Verify SP-PCM-2603", "TAMPERED: its expiry date was edited directly in MySQL; counterfeit alert raised"),
        ("5", "greencross", "Verify SP-ALP-2601", "DUPLICATE: genuine code but never sent to this pharmacy (cloned label)"),
        ("6", "careplus", "Dashboard → Expiry alerts → Inventory: List for donation", "Nightly EVENT; Schedule H1 and < 30-day stock blocked"),
        ("7", "hope", "Redistribution → Find donors → Accept", "$geoNear ranking, sp_match_redistribution rules"),
        ("8", "careplus / hope", "Ship, then Confirm receipt", "Donation is an on-chain transfer; listing and request close"),
        ("9", "seva", "Prescription OCR", "Tesseract + fuzzy match, nearby stock, AES-encrypted storage"),
        ("9a", "wellcare", "Waste forecast → Auto-list surplus", "Sales trend from the audit trail projected to expiry; surplus listed for donation in one click"),
        ("9b", "wellcare / inspector", "Reports → run 2–3 reports (SQL and MongoDB), Show SQL, Export CSV, Print", "Generating reports for the queries from inside the application"),
        ("10", "inspector", "Organisations, Counterfeit alerts, Batches → Recall, Audit log", "Regulator view, GRANT-based roles, append-only audit"),
        ("11", "MySQL Workbench / Compass", "Run queries/component4 files", "Same SQL + NoSQL queries in the database tools"),
    ], widths=[0.8, 2.6, 6.2, 7.0], size=9)


def build_c9():
    build_full("Component_9_Draft_Report", "Draft Report", FULL_CHAPTERS, extra=demo_script, component="Component 9: Demo and Draft Report")


def build_final():
    build_full("Component_11_Final_Report", "Mini - Project Report", FULL_CHAPTERS)


# ---- Component 10
def build_c10():
    r = component_doc("Component 10: Innovative Experiment", "Societal concern, recent trends and automation in MediTrace")
    rubric_table(r, [
        ("Societal concern", "4", "Section 1: counterfeit medicines and medicine waste; measurable outcomes in the prototype"),
        ("Recent trends used", "3", "Section 2: blockchain (Ethereum smart contract), AI (OCR + fuzzy text matching), predictive analytics (sales-trend forecast), geo-spatial NoSQL"),
        ("Automation techniques used", "2", "Section 3: MySQL EVENT, triggers, stored procedures, forecast-driven auto-listing, auto-matching, automated tests and deployment"),
        ("Presentation and reporting", "1", "Section 4 and the demonstration script"),
    ])
    r.h2("1. Societal concern addressed")
    r.p("**Patient safety.** Falsified and substandard medicines harm patients and erode trust. In MediTrace any patient, pharmacist "
        "or inspector can scan a pack, without an account, and learn within seconds whether the batch is genuine, has been tampered "
        "with, carries a cloned label or was never registered. Every suspicious scan becomes a counterfeit alert for the regulator, "
        "who can recall the batch so it can no longer be transferred, sold or donated.", indent=False)
    r.p("**Medicine waste and access.** Indian studies show that most unused medicines end up in household waste. MediTrace finds "
        "near-expiry stock automatically and moves it to NGOs and charitable clinics that need it. In the seeded demo network, "
        "1,600 units of paracetamol, cetirizine and metformin were matched to three NGOs within 3.5–19 km instead of being "
        "discarded.", indent=False)
    r.p("**Acting before alerts are too late.** Expiry alerts at 30 days often leave too little time to donate. The waste-risk forecast "
        "looks at how fast each pharmacy actually sells each batch and flags, months in advance, the units that will still be on the shelf "
        "on the expiry date; in the demo network it identifies 3,259 such units across 9 stock lines and recommends listing the donatable "
        "part now.", indent=False)
    r.p("**Safe donation.** Informal donation can be dangerous. The rules are data in SCHEDULE_RULE and are enforced by the database: "
        "prescription-only and habit-forming drugs (Schedules H, H1 and X) and stock with less than the minimum shelf life can "
        "never be listed or matched. The demo shows an antibiotic (H1) and an 18-day-old cetirizine batch being refused.", indent=False)
    r.p("**Privacy.** Prescriptions are encrypted at rest and never written on-chain, following the DPDP Act 2023.", indent=False)
    r.h2("2. Recent trends integrated")
    r.table(["Trend", "How MediTrace uses it", "Where"], [
        ("Blockchain / smart contracts", "Solidity contract MediTraceRegistry stores keccak256(batch_no) → SHA-256 fingerprint, rejects duplicates, tracks holdings per wallet and emits CustodyTransferred events; transactions signed with web3.py", "blockchain/contracts, backend/chain.py, Verify and Batch pages"),
        ("AI: OCR + NLP-style fuzzy matching", "Tesseract OCR reads prescriptions; rapidfuzz partial-ratio matching maps noisy text to catalogue medicines with a confidence score; low-confidence results need confirmation", "backend/routes/prescriptions.py, Prescription OCR page"),
        ("Predictive analytics (ML-style regression)", "Least-squares linear trend fitted to 30 days of each line's net sales (from the audit trail), projected day by day to expiry; risk classes HIGH / MEDIUM / LOW and recommendations", "backend/routes/forecast.py, Waste forecast page, dashboard"),
        ("Geo-spatial NoSQL", "GeoJSON points with a 2dsphere index; $geoNear ranks donors and pharmacies by real distance", "services.rank_orgs_by_distance, Redistribution page, map"),
        ("Polyglot persistence", "MySQL for transactions, MongoDB for logs, images and geo data, blockchain for proof, linked by batch_no, hash and tx_hash", "Chapter 4 of the report"),
        ("QR / mobile-first verification", "QR code per batch; camera scanning in the browser", "Batches and Verify pages"),
    ], widths=[3.4, 9.0, 4.2], size=9)
    r.figure(fig("screens", "verify-tampered.png"), "Blockchain-backed tamper detection", width_cm=15.5, max_height_cm=9.5)
    r.figure(fig("screens", "ocr-result.png"), "AI-assisted prescription reading with nearby stock", width_cm=14, max_height_cm=11)
    r.figure(fig("screens", "forecast.png"), "Predictive waste-risk forecast from each pharmacy's sales trend", width_cm=15, max_height_cm=11)
    r.h2("3. Automation techniques")
    r.table(["Technique", "What it automates"], [
        ("MySQL EVENT ev_daily_expiry_scan", "Runs sp_generate_expiry_alerts() every night: inserts 90/60/30-day alerts and closes alerts for empty or expired stock, with no human action"),
        ("Triggers", "trg_stock_audit_ins/upd write the audit trail on every stock change; trg_batch_immutable blocks edits to fingerprints; audit table protected against UPDATE/DELETE"),
        ("Stored procedures", "sp_transfer_custody (atomic, locked, validated transfer); sp_match_redistribution (safety-checked matching that updates listing and request status)"),
        ("Forecast-driven auto-listing", "One click lists the forecast surplus of every donatable, high/medium-risk line within 120 days of expiry, after the same rule checks as a manual listing"),
        ("Auto-match", "One click (NGO or inspector) matches every open request with the nearest safe listings, greedily by distance and then by soonest expiry"),
        ("Automatic counterfeit alerts", "Every non-genuine scan inserts a COUNTERFEIT_ALERT and a MongoDB scan log"),
        ("Pipeline automation", "manage.py reset builds schema, validators, deploys the contract and seeds data through the API; run_component4.py re-runs and records all test queries; Playwright scripts capture UI screenshots; Docker Compose starts all services"),
    ], widths=[4.6, 12.0], size=9)
    r.h2("4. Results")
    r.table(["Measure (seeded demo network)", "Value"], [
        ("Batches registered on-chain / custody transfers on-chain", "11 / 23 (+ donation shipments)"),
        ("Dispensing history replayed and audited", "44 days, 3,555 units, every change written to STOCK_AUDIT by triggers"),
        ("Scans classified", "GENUINE, TAMPERED, DUPLICATE and UNKNOWN all detected correctly"),
        ("Verification time (local)", "well under 1 s per scan (target 3 s)"),
        ("Near-expiry alerts generated by the event", "38 open stock-level alerts (3 at 30 days, 14 at 60, 21 at 90)"),
        ("Units forecast to expire unsold (network)", "3,259 units in 9 high/medium-risk lines (15 lines forecast)"),
        ("Units redirected to NGOs by matching", "1,600 units over 7 matches to 3 NGOs (3.5–18.9 km)"),
        ("Reports available in the application", "18 (13 SQL, 5 MongoDB), all with CSV and PDF output"),
        ("Unsafe donations blocked", "Schedule H1 antibiotic and an 18-day batch rejected by the rules"),
    ], widths=[9, 7.6], size=9.5)
    save_component(r, "Component_10_Innovative_Experiment")


def build_guide():
    r = component_doc("Evaluation Guide: Components 7 to 11", "Every rubric row of Components 7–11 mapped to the evidence in the reports and to a live demonstration step")
    r.p("Use this guide during evaluation: for each rubric row it names the report section that answers it, what to show in the running "
        "application (log-ins use password Meditrace@123), and the viva points to make. Start the system with run.bat / start.bat "
        "(Windows) or docker compose up.", indent=False)
    sections = [
        ("Component 7: Midterm Report Evaluation (20 marks)", "Component_7_Midterm_Report", [
            ("Objective and scope (5)", "Ch 1.1 (7 objectives), Ch 1.2 scope and exclusions", "Dashboard of any role: the objectives are visible as working features"),
            ("Software requirement specification (5)", "Ch 2: 2.1 software, 2.2 hardware, 2.3.1–2.3.7 functional, 2.4 non-functional", "Point to validation and role checks as each requirement is shown"),
            ("ER diagram, relational schema and normalization; report for the queries (5)", "Ch 3 ER diagram (Chen, legend, MongoDB collections), mapping table, Ch 5 schema, Figures 0–3 (UNF→3NF), 5.7 query report, 5.8 report generation", "Reports page: run a SQL and a MongoDB report"),
            ("Detailed design with data flow diagrams (5)", "Ch 4: DFD Level 0, Level 1 (7 processes), Level 2 for verification, redistribution and reports/forecast; architecture; cross-store linkage", "Walk one flow end to end: verify SP-PCM-2603 → alert"),
        ]),
        ("Component 8: Design of Forms, Security and Validation (10 marks)", "Component_8_Forms_Security_Validation", [
            ("Use of modern engineering tools (2)", "C8 Section 1 tools table; Section 3 GRANT script", "Show health bar (MySQL, MongoDB, blockchain), Docker / run.bat start"),
            ("Front-end design (2)", "C8 Section 2.2 forms table and screenshots", "Register (password meter, field errors), batch form (date rules), transfer (over-quantity), report parameter range error"),
            ("File maintenance and updating (2)", "All component files in docs/ as DOCX + PDF; source on GitHub", "—"),
            ("Viva: concepts (2), mapping (1), communication (1)", "C8 viva section", "SQL injection, bcrypt vs SHA-256, tamper detection, report whitelist, idle sign-out"),
        ]),
        ("Component 9: Demo and Draft Report (30 marks)", "Component_9_Draft_Report", [
            ("Demonstration (5)", "Draft report, final chapter: 10-minute demonstration script", "Follow the script"),
            ("Objective and scope (5)", "Ch 1", "—"),
            ("Software requirement specification (5)", "Ch 2", "—"),
            ("ER diagram and schema (5)", "Ch 3 and Figure 3 (3NF schema with FK arrows)", "—"),
            ("Relational schema and normalization: generating report for the queries (5)", "Ch 5.2–5.6 normalization, 5.7 query report, 5.8 report generation module", "Reports page: run, show SQL / pipeline, Export CSV, Print"),
            ("Detailed design and integration of SQL and NoSQL (5)", "Ch 4.1–4.4: DFDs, architecture, cross-store linkage table", "Verify a batch: MySQL record + chain hash + MongoDB scan log; redistribution uses MySQL rules + MongoDB $geoNear"),
        ]),
        ("Component 10: Innovative Experiment (10 marks)", "Component_10_Innovative_Experiment", [
            ("Societal concern (4)", "C10 Section 1: counterfeit medicines, medicine waste, safe donation, privacy", "Tampered / duplicate scans; donation rules blocking H1 and short-dated stock"),
            ("Recent trends used (3)", "C10 Section 2: blockchain, OCR + fuzzy matching (AI), sales-trend forecast (predictive analytics), geo-spatial NoSQL", "Batch detail on-chain events; prescription OCR; Waste forecast page"),
            ("Automation techniques used (2)", "C10 Section 3: EVENT, triggers, procedures, auto-listing, auto-matching, automated tests", "Run expiry scan; Auto-list surplus; Auto-match"),
            ("Presentation and reporting (1)", "C10 Section 4 results table; Reports page", "Export a report as CSV / PDF"),
        ]),
        ("Component 11: Demo and Final Report (10 marks)", "Component_11_Final_Report", [
            ("Demonstration (5)", "Final report appendix (snapshots of every page)", "Full demo as in the C9 script"),
            ("Formatting of hardcopy of report (5)", "Final report follows the prescribed RVCE format: cover, certificate, acknowledgement, abstract, TOC, list of figures, Chapters 1–7, references, appendix; running header, page border, footer with page numbers", "Print Component_11_Final_Report.pdf (A4)"),
        ]),
    ]
    for title, doc, rows in sections:
        r.h2(title)
        r.p(f"Document: **{doc}.pdf / .docx**", indent=False)
        r.table(["Rubric row (marks)", "Evidence in the report", "Show in the demo"], rows, widths=[4.4, 6.8, 5.4], size=9, header_fill="E2EFDA")
    viva(r, [
        ("Why three data stores instead of one?", "MySQL enforces transactional integrity (constraints, triggers, procedures); MongoDB suits append-only scan logs, encrypted images and geo queries; the blockchain gives a record no administrator can silently edit. batch_no, batch_hash and tx_hash link them."),
        ("How does the forecast work, and is it machine learning?", "It is a least-squares linear regression on 30 days of each line's daily net sales (from the audit trail), projected to the expiry date; lines with too little history use the 30-day average. It is a simple predictive model, chosen because it is explainable and needs no training data beyond the line itself."),
        ("How are reports generated safely?", "From a whitelisted catalogue: role check, typed and bounded parameters, bound query parameters, server-added organisation scope; MongoDB reports are pipelines built in code."),
        ("What happens if the blockchain node is down?", "Writes that need the chain fail cleanly and the MySQL transaction rolls back; verification returns 'unavailable'; the health bar turns red. Reports and read-only pages still work."),
        ("How is the 3NF claim proved?", "The FD table in Chapter 5: every determinant is a primary key or a UNIQUE column, and the DDL declares those keys, so the DBMS itself enforces them."),
    ])
    save_component(r, "Evaluation_Guide_Components_7_to_11")


TARGETS = {"c4": build_c4, "c6": build_c6, "c7": build_c7, "c8": build_c8, "c9": build_c9, "c10": build_c10, "final": build_final, "guide": build_guide}

if __name__ == "__main__":
    sel = sys.argv[1:] or list(TARGETS)
    for k in sel:
        print("building", k)
        TARGETS[k]()
