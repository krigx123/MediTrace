"""Compact deliverables in the RVCE report format:

    MediTrace_Report.docx/.pdf                     full report, under 30 pages
    MediTrace_Forms_Security_Validation.docx/.pdf  2-3 page forms, security and validation note

    python docs/build/compact.py            # both
    python docs/build/compact.py report     # one
"""
import os
import sys

from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

from build import DOCS, build_full
from content import ENTITIES, FDS, RELATIONSHIPS, OBJECTIVES, REFERENCES, SCHEMA, SCOPE
from docx_lib import BLUE, TEAM, Report, _optimised, fig, to_pdf


# ---------------------------------------------------------------- helpers
def side_by_side(r, items, height_cm=9.0, col_cm=8.2):
    """Two (or three) figures in one borderless row, each with its own numbered caption."""
    from PIL import Image
    t = r.doc.add_table(rows=1, cols=len(items))
    t.alignment = 1
    for cell, (path, cap) in zip(t.rows[0].cells, items):
        path = _optimised(path)
        w, h = Image.open(path).size
        width = min(col_cm, height_cm * w / h)
        cell.text = ""
        p = cell.paragraphs[0]; p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        outline(p.add_run().add_picture(path, width=Cm(width)))
        r.fig_no += 1
        c = cell.add_paragraph(); c.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = c.add_run(f"Figure {r.fig_no}: {cap}"); run.italic = True; run.font.size = Pt(9.5); run.font.color.rgb = BLUE
        r.figures.append((r.fig_no, cap))
    r.doc.add_paragraph().paragraph_format.space_after = Pt(0)


def outline(shape, width_emu=9525):
    """Thin (0.75 pt) black border around an inline picture."""
    spPr = shape._inline.graphic.graphicData.pic.spPr
    ln = OxmlElement("a:ln"); ln.set("w", str(width_emu))
    fill = OxmlElement("a:solidFill"); clr = OxmlElement("a:srgbClr"); clr.set("val", "000000")
    fill.append(clr); ln.append(fill); spPr.append(ln)
    return shape


_orig_figure = Report.figure
_orig_chapter = Report.chapter


def _figure_with_border(self, *a, **kw):
    n = _orig_figure(self, *a, **kw)
    outline(self.doc.inline_shapes[-1])
    return n


def _chapter_one_line(self, no, title, new_page=True):
    """Each chapter starts on a new page; number and title on one line, e.g. 'CHAPTER 4 - Data Flow Diagram'."""
    body = self.doc.element.body
    # drop the spacer paragraph left after a table/figure: if it spills onto a new page it would leave an empty page
    while len(body) > 1 and body[-2].tag == qn("w:p") and not "".join(body[-2].itertext()).strip() \
            and not body[-2].findall(".//" + qn("w:drawing")) and not body[-2].findall(".//" + qn("w:br")):
        body.remove(body[-2])
    h = self.doc.add_heading(f"CHAPTER {no} - {title}", level=1)
    # page_break_before (not a break paragraph) so a full previous page never produces an empty page
    h.paragraph_format.page_break_before = bool(new_page and self.headings)
    h.alignment = WD_ALIGN_PARAGRAPH.LEFT
    h.paragraph_format.space_before = Pt(0)
    self.headings.append((1, f"{no}. {title}", f"CHAPTER {no} - "))


def keep_tables_whole(doc):
    """No table is split across pages: rows cannot break and every row is kept with the next."""
    for t in doc.tables:
        rows = t.rows
        for i, row in enumerate(rows):
            trPr = row._tr.get_or_add_trPr()
            cs = OxmlElement("w:cantSplit"); cs.set(qn("w:val"), "true"); trPr.append(cs)
            if i < len(rows) - 1:
                for cell in row.cells:
                    for para in cell.paragraphs:
                        para.paragraph_format.keep_with_next = True


def tight(r, text, **kw):
    kw.setdefault("after", 4)
    return r.p(text, **kw)


# ---------------------------------------------------------------- chapters
def ch1(r, no=1):
    r.chapter(no, "Introduction")
    r.p("Medicines pass from a manufacturer through distributors to pharmacies, and each party keeps its own records. Nobody "
        "can independently confirm that a pack is genuine, that its batch record was not altered, or where it has been; the WHO "
        "estimates that one in ten medical products in low- and middle-income countries is substandard or falsified. At the same "
        "time near-expiry stock is thrown away while NGOs and charitable clinics cannot obtain the same medicines.")
    r.p("**MediTrace** closes both gaps with one verifiable record of every batch. Transactional data lives in a normalised "
        "**MySQL** database (13 relations), high-volume and unstructured data (scan logs, encrypted prescriptions, geo-locations) "
        "in **MongoDB**, and the SHA-256 fingerprint of every batch plus every custody transfer on an **Ethereum** smart contract. "
        "A scan recomputes the fingerprint of the MySQL record and compares it with the chain, so any edit is detected. The same "
        "custody record drives redistribution: a nightly MySQL event flags stock 90/60/30 days before expiry and a stored "
        "procedure matches it to the nearest verified NGO, refusing Schedule H/H1/X drugs and stock with too little shelf life.")
    r.h2(f"{no}.1 Objective")
    r.bullets(OBJECTIVES[:5])
    r.h2(f"{no}.2 Scope")
    r.p("MediTrace covers finished medicine batches moving between licensed manufacturers, distributors, pharmacies and registered "
        "NGOs/clinics in one region (seeded with Bengaluru organisations), supervised by inspectors: onboarding and licence "
        "verification, batch registration, custody transfer, dispensing, public QR verification, expiry alerts, donation matching, "
        "reports and prescription OCR. The chain runs on a local Hardhat network. Payments, patient records and government "
        "track-and-trace integration are out of scope, and no patient data is ever written on-chain.")


def ch2(r, no=2):
    r.chapter(no, "Software Requirement Specification")
    r.p("The SRS states what MediTrace must do and the environment it needs, as the agreed basis for design.")
    r.h2(f"{no}.1 Software Requirements")
    r.bullets([
        "**Client:** modern browser with JavaScript; camera optional for QR scanning.",
        "**Databases:** MySQL 8.0 (InnoDB, event scheduler on); MongoDB 7.0 with GridFS and 2dsphere indexes.",
        "**Backend:** Python 3.11, Flask 3, PyMySQL, PyMongo, web3.py, bcrypt, PyJWT, cryptography (AES-GCM), Tesseract OCR.",
        "**Blockchain:** Solidity 0.8.24 contract MediTraceRegistry on a local Hardhat Ethereum node.",
        "**Frontend:** React 18 + Vite, React Router, Chart.js, Leaflet, html5-qrcode. **Tools:** Docker Compose, Git, MySQL Workbench, Compass.",
    ])
    r.h2(f"{no}.2 Hardware Requirements")
    r.p("**Client:** any desktop, laptop or smartphone with a modern browser. **Server:** Core i5 / Ryzen 5, 8 GB RAM (16 GB "
        "recommended to run MySQL, MongoDB, Hardhat and Flask together), 10 GB SSD.", indent=False)
    r.h2(f"{no}.3 Functional Requirements")
    r.table(["Module", "Requirements"], [
        ("Authentication and roles", "Organisations register with licence and location; an inspector verifies them before they can transact. Login issues an 8-hour JWT; 5 failures lock the account for 5 minutes. Rights follow org_type and role."),
        ("Medicine and batch registration", "Manufacturers register medicines and batches; the batch hash is written on-chain, reg_tx_hash stored in MySQL, initial STOCK created and a QR code issued. Duplicate batch numbers are rejected."),
        ("Custody transfer and stock", "Only a current holder transfers, never more than it holds (contract + sp_transfer_custody under row lock). Dispensing reduces stock; every change is written to STOCK_AUDIT by triggers."),
        ("Verification and counterfeit detection", "Anyone scans a QR code or types a batch no. Result: GENUINE, TAMPERED, DUPLICATE or UNKNOWN with provenance. Scans are logged in MongoDB; non-genuine scans raise a COUNTERFEIT_ALERT."),
        ("Expiry and redistribution", "Nightly EVENT inserts EXPIRY_ALERT rows. Pharmacies list stock, NGOs raise requests, donors are ranked with $geoNear and matched by sp_match_redistribution; shipment is an on-chain custody transfer."),
        ("Reports, forecast, OCR", "18 whitelisted SQL/MongoDB reports with CSV and print; 30-day sales-trend forecast of stock expiring unsold; prescription OCR with fuzzy medicine matching."),
    ], widths=[4.2, 12.4], size=9.5, caption="Functional requirements")
    r.h2(f"{no}.4 Non-Functional Requirements")
    r.bullets([
        "**Security:** bcrypt, JWT, role and organisation checks on every API, parameterised SQL, MySQL GRANT roles, AES-256-GCM for prescriptions, no patient data on-chain.",
        "**Integrity:** BCNF schema; PK/FK/UNIQUE/CHECK constraints; immutable batch fingerprint enforced by trigger.",
        "**Performance:** verification under 3 s; indexes on expiry_date, (batch_id, transfer_time) and MongoDB (batch_no, scanned_at), 2dsphere.",
        "**Reliability:** multi-step operations are transactions rolled back if the blockchain call fails; /api/health reports all three stores.",
        "**Usability and compliance:** responsive UI with inline validation; DPDP Act 2023 data minimisation; donation rules follow drug schedules.",
    ])


def ch3(r, no=3):
    r.chapter(no, "Entity Relationship Diagram")
    r.p("An ER diagram models the entities, their attributes and the relationships between them with cardinality and "
        "participation constraints. In MediTrace it covers the supply chain, verification and redistribution, and also shows "
        "the three MongoDB collections and the cross-store references to them.")
    r.h2(f"{no}.1 Entities used")
    r.table(["Entity", "Type", "Description"], ENTITIES + [
        ("SCAN_LOGS, PRESCRIPTIONS, ORGANIZATION_GEO", "MongoDB", "Scan history with db/chain hashes; encrypted prescription image and OCR text; GeoJSON location of each organisation.")],
        widths=[4.0, 2.6, 10.0], size=9, caption="Entities of MediTrace")
    r.h2(f"{no}.2 Relationships used")
    r.table(["#", "Relationship", "Entities", "Card.", "Participation / notes"], RELATIONSHIPS + [
        ("—", "scanned_in / scans / uploads / located_at", "BATCH, USER_ACCOUNT, ORGANIZATIONS – MongoDB", "1 : N", "Cross-store: ID reference, no enforced FK")],
        widths=[1.2, 3.0, 5.6, 1.6, 5.2], size=8.5, caption="Relationships, cardinality and participation")
    r.h2(f"{no}.3 ER Diagram")
    r.p("Chen notation: rectangles are entities (rounded = associative, dashed = MongoDB collection), diamonds are relationships, "
        "ovals attributes (underlined = key, dashed = derived), double lines total participation.")
    r.figure(fig("er_diagram.png"), "ER Diagram of MediTrace", width_cm=16.5, max_height_cm=16.5)
    r.h2(f"{no}.4 Relational Mapping from ER Diagram")
    r.p("Each strong entity became a relation with its key as primary key; each 1:N relationship became a foreign key on the N side "
        "(e.g. BATCH.medicine_id, CUSTODY_TRANSFER.from_org_id / to_org_id for the two roles of ORGANIZATIONS); each M:N relationship "
        "became an associative relation carrying both keys (STOCK with UNIQUE(batch_id, org_id); REDISTRIBUTION with listing_id and "
        "request_id); the 1:1 shipped_by became REDISTRIBUTION.transfer_id with UNIQUE. Derived attributes (days_to_expiry, "
        "quantity_change) are not stored, and the composite location was split into latitude and longitude.")
    r.figure(fig("relational_schema.png"), "ER to Relational Model mapping of MediTrace (PK, FK and UQ marked; arrows point to the referenced key)",
             width_cm=16.5, max_height_cm=12.5)


def ch4(r, no=4):
    r.chapter(no, "Data Flow Diagram")
    r.p("A DFD shows how data moves between external entities, processes and data stores. Level 0 treats the system as one "
        "process; each lower level decomposes a process into sub-processes.")
    r.h2(f"{no}.1 DFD Level 0")
    r.p("MediTrace (process 0.0) exchanges data with the manufacturer, distributor, pharmacy, NGO/clinic, inspector and the public. "
        "Transactional records go to MySQL (13 tables), logs, images and locations to MongoDB, and batch hashes and custody "
        "transactions to the MediTraceRegistry contract on Ethereum.")
    r.figure(fig("dfd_level0.png"), "DFD Level 0 of MediTrace", width_cm=15.5)
    r.h2(f"{no}.2 DFD Level 1")
    r.p("Level 1 splits the system into seven processes: 1.0 registration and authentication, 2.0 medicine and batch registration, "
        "3.0 custody transfer, 4.0 verification, 5.0 expiry monitoring and redistribution, 6.0 prescription OCR and 7.0 reports and "
        "forecast, with data stores D1–D5 in MySQL and D6–D8 in MongoDB.")
    r.figure(fig("dfd_level1.png"), "DFD Level 1 of MediTrace", width_cm=14, max_height_cm=12)
    r.h2(f"{no}.3 DFD Level 2")
    r.p("Process 4.0 decodes the QR code, fetches the batch, recomputes its SHA-256, reads the on-chain hash, checks the scanner's "
        "custody, classifies the scan, logs it in MongoDB and raises an alert if needed. Process 5.0 starts from the nightly event, "
        "applies SCHEDULE_RULE when stock is listed and matched, ranks donors with $geoNear and ships the donation on-chain.")
    side_by_side(r, [(fig("dfd_level2_verify.png"), "DFD Level 2: 4.0 verification"),
                     (fig("dfd_level2_redistribution.png"), "DFD Level 2: 5.0 redistribution")], height_cm=13.5)


def ch5(r, no=5):
    r.chapter(no, "Relational Schema and Normalization")
    r.p("The relational schema was derived from the ER model and checked against the normal forms using functional dependencies, "
        "so that every fact is stored once and no update, insertion or deletion anomaly can occur.")
    r.h2(f"{no}.1 Relational Model")
    r.table(["Relation", "Attributes and keys"], SCHEMA, widths=[3.8, 12.8], size=8.5, caption="Final relational schema (MySQL)")
    r.table(["Relation", "Functional dependencies (determinant → dependants)"], [(a, b) for a, b, _ in FDS],
            widths=[3.8, 12.8], size=8.5, caption="Functional dependencies of the final relations")
    r._fd_tab = r.tab_no
    r.h2(f"{no}.2 Normalization")
    r.p("The starting point is the data as a user would keep it without design (Figure "
        f"{r.fig_no + 1}): three nested relations ORGANIZATION_UNF, BATCH_UNF and DONATION_UNF whose cells hold repeating groups "
        "(users, holdings with nested alerts, transfers, matches). No foreign key can be declared on such relations.")
    r.figure(fig("normalization", "fig0_unf_bare.png"), "MediTrace schema in Unnormalized Form (UNF): nested relations with repeating groups",
             width_cm=17, max_height_cm=7)
    r.h2(f"{no}.3 First Normal Form (1NF)")
    r.p("Each repeating group is flattened into one row per combination and given a composite key: ORG_USER(org_id, user_id), "
        "ORG_HOLDING_ALERT(org_id, batch_no, alert_level), BATCH_TRANSFER(batch_no, tx_hash) and DONATION_MATCH(request_id, listing_id). "
        "All values are now atomic, but organisation, batch and request details repeat on every row.")
    r.figure(fig("normalization", "fig1_1nf_bare.png"), "MediTrace schema in First Normal Form (1NF)", width_cm=17, max_height_cm=7)
    r.h2(f"{no}.4 Second Normal Form (2NF)")
    r.p("Partial dependencies on part of a composite key are removed: org_id → org_name, org_type, licence_no; batch_no → brand_name, "
        "mfg_date, expiry_date, batch_hash; request_id → ngo_org_id, quantity_needed; listing_id → donor_org_id, batch_no. Each becomes "
        "its own relation with a surrogate key (ORGANIZATIONS, BATCH, DONATION_REQUEST, DONATION_LISTING), and the facts about a pair "
        "remain in associative relations: STOCK(batch_id, org_id) → quantity_available, REDISTRIBUTION(listing_id, request_id) → "
        "quantity_matched, distance_km. The red notes in Figure "
        f"{r.fig_no + 1} mark the transitive dependencies still left.")
    r.figure(fig("normalization", "fig2_2nf_bare.png"), "MediTrace schema in Second Normal Form (2NF) with referential integrity constraints",
             width_cm=14, max_height_cm=17)
    r.h2(f"{no}.5 Third Normal Form (3NF) and BCNF")
    r.p(f"Removing the transitive dependencies in Table {r.tab_no + 1} gives the final schema of Figure {r.fig_no + 1}, "
        f"with every foreign key shown. Every determinant in Table {r._fd_tab} is a primary key or a column declared UNIQUE, so all "
        "13 relations are in **BCNF** and therefore also in 3NF, 2NF and 1NF.")
    r.figure(fig("normalization", "fig3_3nf_bare.png"), "MediTrace schema in Third Normal Form (3NF / BCNF)", width_cm=13, max_height_cm=18)
    r.table(["Relation (2NF)", "Transitive dependency", "3NF decomposition"], [
        ("BATCH", "medicine_id → brand_name, generic_name, schedule_code; schedule_code → donation_allowed",
         "MEDICINE(medicine_id, …, schedule_code) + SCHEDULE_RULE(schedule_code, donation_allowed, min_shelf_life_days)"),
        ("USER_ACCOUNT", "user_id → org_id → org_type, and role repeated org_type", "role reduced to ADMIN / STAFF / INSPECTOR; capability read from ORGANIZATIONS"),
        ("STOCK_AUDIT", "(old_quantity, new_quantity) → quantity_change", "quantity_change dropped; computed in queries"),
        ("DONATION_REQUEST", "listing_id duplicates the path through REDISTRIBUTION", "request asks for medicine_id; listing chosen only in REDISTRIBUTION"),
    ], widths=[3.2, 6.4, 7.0], size=9, caption="Transitive dependencies removed to reach 3NF")


def security_and_forms(r, num="6", sub=True):
    """Shared by Chapter 6 of the report and the standalone note."""
    H = r.h2 if sub else r.h2
    H(f"{num}.1 Security")
    r.p("Security protects the identity of organisations, the integrity of batch and custody records, and the privacy of "
        "prescriptions. It is layered across the UI, the Flask API, MySQL, MongoDB and the blockchain (DFD Level 0).", after=4)
    r.table(["Layer", "Mechanism", "Tables / stores protected"], [
        ("Authentication", "bcrypt (cost 12) password hashes; HMAC-SHA256 JWT valid 8 h; lock-out after 5 failed logins for 5 min; generic error text; auto sign-out after 15 min idle",
         "USER_ACCOUNT.password_hash"),
        ("Authorisation", "Each endpoint lists the allowed org_type/role; unverified organisations cannot write; every query filtered by the caller's org_id",
         "ORGANIZATIONS.verification_status, USER_ACCOUNT.role"),
        ("Database privileges", "MySQL roles r_manufacturer, r_distributor, r_pharmacy, r_ngo, r_inspector, r_app with least-privilege GRANTs (e.g. pharmacy has no INSERT on BATCH; NGO reads only v_donatable_listings)",
         "All 13 relations"),
        ("Integrity / tamper evidence", "SHA-256 batch fingerprint on-chain; trigger trg_batch_immutable blocks edits of batch_no, batch_hash, reg_tx_hash; append-only STOCK_AUDIT (UPDATE/DELETE rejected); transfers signed by the sender's wallet",
         "BATCH, CUSTODY_TRANSFER, STOCK_AUDIT, contract"),
        ("Injection safety", "Parameterised SQL only (%s placeholders); MongoDB filters built as dicts; reports only from a whitelisted catalogue with bound, range-checked parameters",
         "MySQL, MongoDB"),
        ("Privacy", "Prescription image (GridFS) and OCR text encrypted with AES-256-GCM; readable by uploader or inspector only; no patient data on-chain (DPDP Act 2023)",
         "PRESCRIPTIONS"),
        ("Transport and reliability", "POST + JSON for state changes, CORS to the front-end origin, security headers, 5 MB upload limit; MySQL transaction rolled back if the chain call fails",
         "API"),
    ], widths=[3.0, 9.6, 4.0], size=8.5, caption="Security layers of MediTrace")
    if not sub:
        r.page_break()
    H(f"{num}.2 Forms and Validation")
    r.p("Each form validates three times: the React form checks while the user types, the API repeats every check "
        "(validation.py) because a client can be bypassed, and the database has the final say through constraints, triggers and "
        "procedures. Server errors are shown under the same field.", after=4)
    r.table(["Form", "Writes to", "Validation (client + API + database)"], [
        ("Organisation registration", "ORGANIZATIONS, USER_ACCOUNT, organization_geo",
         "required fields; licence 5–40 chars [A-Z0-9/-], UNIQUE; valid e-mail; lat ∈ [−90, 90], lng ∈ [−180, 180] (CHECK); username 3–40 chars, UNIQUE; password ≥ 8 with letters and digits, strength meter, confirmation must match"),
        ("Login", "— (reads USER_ACCOUNT)", "both fields required; generic error; lock-out after 5 failures"),
        ("Register medicine", "MEDICINE", "brand and generic required; dosage form and schedule_code from fixed lists (FK → SCHEDULE_RULE); ATC pattern e.g. N02BE01; UNIQUE(org_id, brand, strength, form)"),
        ("Register batch", "BATCH, STOCK, chain", "medicine owned by caller; batch_no 4–40 chars, UNIQUE in MySQL and contract; mfg ≤ today; expiry > mfg (CHECK) and > today; quantity ≥ 1"),
        ("Transfer custody", "CUSTODY_TRANSFER, STOCK, STOCK_AUDIT, chain", "caller holds batch; 1 ≤ qty ≤ available (form, API, sp_transfer_custody FOR UPDATE, contract); receiver verified, not a manufacturer, ≠ sender (CHECK); recalled batch blocked"),
        ("Dispense", "STOCK, STOCK_AUDIT", "qty ≤ available; expired or recalled stock refused; change audited by trigger"),
        ("List for donation", "DONATION_LISTING", "schedule allows donation; days left ≥ min_shelf_life_days; qty ≤ available − already listed"),
        ("Donation request / match", "DONATION_REQUEST, REDISTRIBUTION", "only donatable medicines; qty 1–100000; same medicine, both open, rules re-checked in sp_match_redistribution"),
        ("Verify batch", "scan_logs, COUNTERFEIT_ALERT", "MEDITRACE: prefix / URL stripped, upper-cased, ≤ 80 chars"),
        ("Prescription upload", "prescriptions (GridFS)", "PNG/JPEG/WEBP only, ≤ 5 MB, decoded to prove it is an image; OCR matches need user confirmation"),
        ("Report parameters", "— (read only)", "report allowed for role; integers within min–max; choices from fixed list; text ≤ 60 chars; bound parameters; org scope added by server"),
    ], widths=[3.2, 3.8, 9.6], size=8.5, caption="Forms, the tables they write and their validation rules")


def ch6(r, no=6):
    r.chapter(no, "Design of Forms, Security and Validation")
    security_and_forms(r, str(no))
    side_by_side(r, [(fig("screens", "form-register-validation.png"), "Registration form validation"),
                     (fig("screens", "form-batch-validation.png"), "Batch form: expiry before mfg date, zero quantity")], height_cm=6.5)
    side_by_side(r, [(fig("screens", "form-transfer-validation.png"), "Transfer refused: more units than in stock"),
                     (fig("screens", "form-batch-duplicate.png"), "Duplicate batch number rejected")], height_cm=6.5)


def ch7(r, no=7):
    r.chapter(no, "Conclusion")
    r.h2(f"{no}.1 Conclusion")
    r.p("MediTrace shows that one well-designed database can address counterfeit medicines and medicine wastage together. Thirteen "
        "BCNF relations record who made, held and moved every batch, with integrity enforced inside MySQL by constraints, triggers, "
        "stored procedures, a scheduled event and role-based privileges. MongoDB holds what does not fit a fixed schema (scan logs, "
        "encrypted prescriptions, geo-located organisations) and answers the nearest-NGO question with one $geoNear query, while the "
        "smart contract holds what must never change, so any altered record is caught at the next scan.")
    r.p("The prototype covers the whole workflow: verified onboarding, on-chain batch registration with QR codes, audited custody "
        "transfer, four-way verification (genuine, tampered, duplicate, unknown), automatic expiry alerts, rule-checked geo-ranked "
        "redistribution, a sales-trend waste forecast and 18 parameterised reports. Every test query ran on the live databases with "
        "the expected result, including the cases where rules correctly reject invalid operations.")
    r.h2(f"{no}.2 Future Enhancements")
    r.bullets(["Move the ledger to a permissioned network (Hyperledger Fabric) with per-organisation wallets.",
               "Integrate GS1 serialisation and government track-and-trace APIs for pack-level codes.",
               "Mobile app with offline scanning and SMS verification; partition transfer history and shard scan logs for scale."])


def refs(r, no=8):
    r.chapter(no, "References")
    for i, ref in enumerate(REFERENCES, 1):
        r.p(f"[{i}] {ref}", indent=False, align="left", after=4)


def appx(r, no=9):
    r.chapter(no, "Appendix: Snapshots")
    r.p("Snapshots from the running prototype (React front end, Flask API, MySQL 8, MongoDB 7, local Hardhat node).", indent=False)
    pairs = [
        (("login.png", "Login page"), ("mfr-batches.png", "Batch register with tx hashes and QR codes")),
        (("batch-detail.png", "Batch provenance: MySQL vs on-chain hash"), ("pharmacy-inventory.png", "Pharmacy inventory")),
        (("verify-genuine.png", "Verification: genuine batch"), ("verify-tampered.png", "Verification: tampering detected")),
        (("ngo-candidates.png", "NGO: donors ranked by distance ($geoNear)"), ("forecast.png", "Waste-risk forecast")),
        (("report-sql.png", "Generated SQL report with its query"), ("inspector-counterfeit.png", "Inspector: counterfeit alerts")),
    ]
    for a, b in pairs:
        side_by_side(r, [(fig("screens", a[0]), a[1]), (fig("screens", b[0]), b[1])], height_cm=6.3)


# ---------------------------------------------------------------- builds
def _compact_toc(self, entries=None, figures=False):
    """Same layout as Report.toc but tighter rows, so the contents fit on one page."""
    self.plain_heading("Table of Contents" if not figures else "List of Figures")
    if figures:
        self.table(["Figure No", "Figure Name", "Page No."], entries or [], widths=[2.2, 11.8, 2.4], size=10, header_fill="FFFFFF")
        return
    t = self.doc.add_table(rows=0, cols=2)
    for level, text, page in (entries or []):
        cells = t.add_row().cells
        for c, val, right in ((cells[0], text, False), (cells[1], str(page), True)):
            p = c.paragraphs[0]; p.paragraph_format.space_after = Pt(0); p.paragraph_format.line_spacing = 1.0
            if right:
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            elif level == 2:
                p.paragraph_format.left_indent = Cm(1.0)
            run = p.add_run(val); run.font.size = Pt(11 if level < 2 else 10); run.bold = level == 0 and not right
    if entries:
        self._widths(t, [14.5, 2.0])


def build_report():
    Report.toc = _compact_toc
    Report.figure = _figure_with_border
    Report.chapter = _chapter_one_line
    build_full("MediTrace_Report", "Mini - Project Report", [ch1, ch2, ch3, ch4, ch5, ch6, ch7, refs, appx])


def build_note():
    r = Report()
    r._header_footer(r.doc.sections[0], True, "full")
    s = r.doc.sections[0]
    s.top_margin = s.bottom_margin = Cm(2.0)
    r.p("RV College of Engineering®, Bengaluru – 59 · Department of Computer Science and Engineering", align="center", bold=True, after=0, size=11)
    r.p("Database Management Systems (CD252IA) · Academic Year 2025-2026", align="center", after=4, size=11)
    r.p("Design of Forms, Security and Validation", align="center", bold=True, size=16, after=0)
    r.p("MediTrace – Medicine Provenance and Redistribution System · " + ", ".join(f"{n.title()} ({u})" for n, u in TEAM),
        align="center", italic=True, size=10.5, after=6)
    r.p("**Basis.** The forms below write exactly the relations of the ER diagram and relational schema (13 MySQL tables, 3 MongoDB "
        "collections), and the security layers follow the data flows of the Level 0 DFD: users → API → MySQL / MongoDB / "
        "Ethereum. Rules are enforced at the latest layer that can be trusted, so the database and the contract reject what the "
        "form would have stopped.", indent=False, after=4)
    security_and_forms(r, "1", sub=False)
    r.h2("1.3 Enforcement in the Database")
    r.bullets([
        "**CHECK:** expiry_date > mfg_date; quantities > 0; from_org_id <> to_org_id; latitude/longitude ranges; inspector has no org_id, others must.",
        "**UNIQUE:** licence_no, wallet_address, username, email, batch_no, reg_tx_hash, tx_hash, (batch_id, org_id), (stock_id, alert_level), transfer_id.",
        "**Triggers and procedures:** trg_batch_immutable; audit triggers on STOCK; append-only STOCK_AUDIT; sp_transfer_custody and sp_match_redistribution SIGNAL on violations.",
        "**Foreign keys:** ON DELETE RESTRICT everywhere (CASCADE only STOCK → STOCK_AUDIT); MongoDB collections use $jsonSchema validators.",
    ])
    side_by_side(r, [(fig("screens", "form-register-validation.png"), "Client-side validation on registration"),
                     (fig("screens", "form-transfer-validation.png"), "Transfer refused: more units than in stock")], height_cm=5.6)
    keep_tables_whole(r.doc)
    path = os.path.join(DOCS, "MediTrace_Forms_Security_Validation.docx")
    r.save(path)
    pdf = to_pdf(path)
    import subprocess
    pages = subprocess.run(["pdfinfo", pdf], capture_output=True, text=True).stdout
    print("  MediTrace_Forms_Security_Validation:", [l for l in pages.splitlines() if l.startswith("Pages")])


TARGETS = {"report": build_report, "note": build_note}

if __name__ == "__main__":
    for k in sys.argv[1:] or list(TARGETS):
        print("building", k)
        TARGETS[k]()
