"""Final DBMS report in the department format (DBMS_Final_Report.docx reference):

    docs/MediTrace_Final_Report.docx / .pdf

Cover and certificate, acknowledgement, abstract, dotted table of contents and list of figures
(roman page numbers, page border), then Chapters 1-8, References and Appendix with the red
running header and the 'RV College of Engineering | year | Page No' footer. Figures come from
docs/figures/v2 (python docs/build/figures_v2.py).

    python docs/build/report_v2.py
"""
import os
import re
import subprocess

from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml.ns import qn
from docx.shared import Cm, Pt
from PIL import Image, ImageDraw, ImageFont

import docx_lib
from compact import keep_tables_whole, outline
from content import ABSTRACT, ENTITIES, FDS, OBJECTIVES, REFERENCES, RELATIONSHIPS, RES, SCHEMA, QUERY_NOTES
from docx_lib import BLUE, GOLD, TEAM, Report, _optimised, fig, find_pages, to_pdf

docx_lib.YEAR = YEAR = "2026-2027"
SEM = "5th"
GUIDE_NAME = "Prof. Rahul Sajjan"
GUIDE = f"{GUIDE_NAME}, Assistant Professor"
HOD = "Dr. Shanta Rangaswamy"
TITLE = "MediTrace: Medicine Provenance and Redistribution System with Blockchain Verification"
RUNNING = "MediTrace – Medicine Provenance and Redistribution System"
V2 = fig("v2")
DOCS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
NAME = "MediTrace_Final_Report"
ROMAN = ["i", "ii", "iii", "iv", "v", "vi", "vii", "viii"]
TEXT_W = 17.0


# ====================================================================== document class
class Final(Report):
    def __init__(self):
        super().__init__(RUNNING)
        self.chapter_keys = []

    def new_section(self, numbering=None, start=None, header=True, footer="full"):
        """A new section gets its own header/footer parts (add_section copies the references of the previous one)."""
        from docx.enum.section import WD_SECTION
        s = self.doc.add_section(WD_SECTION.NEW_PAGE)
        for tag in ("w:headerReference", "w:footerReference"):
            for el in s._sectPr.findall(qn(tag)):
                s._sectPr.remove(el)
        self._page_setup(s)
        self._header_footer(s, header, footer)
        self._page_numbers(s, numbering, start)
        return s

    # ---- headings
    def _strip_spacer(self):
        body = self.doc.element.body
        while len(body) > 1 and body[-2].tag == qn("w:p") and not "".join(body[-2].itertext()).strip() \
                and not body[-2].findall(".//" + qn("w:drawing")) and not body[-2].findall(".//" + qn("w:br")) \
                and not body[-2].findall(".//" + qn("w:sectPr")):
            body.remove(body[-2])

    def chapter(self, no, title, toc_text=None):
        """'CHAPTER n' on the left, title centred below it, always on a new page."""
        self._strip_spacer()
        para = self.doc.add_paragraph()
        para.paragraph_format.page_break_before = True
        para.paragraph_format.keep_with_next = True
        para.paragraph_format.space_after = Pt(0)
        r = para.add_run(f"CHAPTER {no}"); r.bold = True; r.font.size = Pt(14)
        h = self.doc.add_heading(title, level=1)
        h.alignment = WD_ALIGN_PARAGRAPH.CENTER
        h.paragraph_format.space_before = Pt(4)
        self.headings.append((1, f"{no}.", toc_text or title, f"CHAPTER {no}"))

    def back_heading(self, no, title):
        """References / Appendix: a centred heading on a new page, numbered only in the contents."""
        self._strip_spacer()
        h = self.doc.add_heading(title, level=1)
        h.alignment = WD_ALIGN_PARAGRAPH.CENTER
        h.paragraph_format.page_break_before = True
        h.paragraph_format.space_before = Pt(0)
        self.headings.append((1, f"{no}.", title, title))

    def h2(self, text, toc=True):
        h = self.doc.add_heading(text, level=2)
        h.paragraph_format.space_before = Pt(8)
        h.paragraph_format.space_after = Pt(4)
        if toc:
            num, _, rest = text.partition(" ")
            self.headings.append((2, num, rest, text))

    def h3(self, text):
        h = self.doc.add_heading(text, level=3)
        h.paragraph_format.space_before = Pt(6)
        h.paragraph_format.space_after = Pt(3)

    def front_heading(self, title, page_break=True):
        para = self.doc.add_paragraph(); para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        para.paragraph_format.page_break_before = page_break
        para.paragraph_format.space_after = Pt(14)
        r = para.add_run(title); r.bold = True; r.underline = True; r.font.size = Pt(16)

    # ---- figures
    def figure(self, path, caption, width_cm=16.5, max_height_cm=21):
        n = super().figure(path, caption, width_cm, max_height_cm)
        outline(self.doc.inline_shapes[-1])
        return n

    # ---- front matter
    def cover(self):
        P = self.p
        P("RV COLLEGE OF ENGINEERING®, BENGALURU-560059", align="center", size=16, after=2)
        P("(Autonomous Institution Affiliated to VTU, Belagavi)", align="center", size=15, after=14)
        P("DEPARTMENT OF COMPUTER SCIENCE AND ENGINEERING", align="center", bold=True, size=14, after=14)
        para = self.doc.add_paragraph(); para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        para.add_run().add_picture(fig("rvce_logo.png"), width=Cm(3.6))
        P("", after=10)
        P(TITLE, align="center", bold=True, size=18, after=4)
        P("Mini - Project Report", align="center", bold=True, italic=True, size=13, after=22)
        P("Submitted by", align="center", bold=True, italic=True, size=13, after=10)
        t = self.doc.add_table(rows=len(TEAM), cols=2)
        for row, (name, usn) in zip(t.rows, TEAM):
            for cell, txt, al in ((row.cells[0], name, WD_ALIGN_PARAGRAPH.LEFT), (row.cells[1], usn, WD_ALIGN_PARAGRAPH.RIGHT)):
                cell.text = ""; p = cell.paragraphs[0]; p.alignment = al; p.paragraph_format.space_after = Pt(2)
                r = p.add_run(txt); r.bold = True; r.font.color.rgb = GOLD
        t.alignment = 1
        self._widths(t, [6.5, 3.5])
        P("", after=22)
        para = self.doc.add_paragraph(); para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        para.paragraph_format.space_after = Pt(10)
        for txt, sup in (("in partial fulfillment for the requirement of 5", False), ("th", True), (" Semester", False)):
            r = para.add_run(txt); r.bold = True; r.italic = True; r.font.superscript = sup
        P("DATABASE MANAGEMENT SYSTEMS (CD252IA)", align="center", bold=True, italic=True, after=18)
        P("Under the Guidance of", align="center", bold=True, size=13, after=12)
        for line in (GUIDE, "COMPUTER SCIENCE ENGINEERING", "R.V. COLLEGE OF ENGINEERING"):
            P(line, align="center", bold=True, color=GOLD, after=0)
        P("", after=30)
        P(f"Academic Year {YEAR.replace('-', ' - ')}", align="center", bold=True, after=0)

    def certificate(self):
        P = self.p
        para = P("RV COLLEGE OF ENGINEERING®, BENGALURU 560059 (Autonomous Institution Affiliated to VTU, Belagavi)",
                 align="center", bold=True, after=10)
        para.paragraph_format.page_break_before = True
        P("DEPARTMENT OF COMPUTER SCIENCE AND ENGINEERING", align="center", bold=True, size=14, after=10)
        para = self.doc.add_paragraph(); para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        para.add_run().add_picture(fig("rvce_logo.png"), width=Cm(3.3))
        P("CERTIFICATE", align="center", bold=True, size=14, after=10)
        para = self.doc.add_paragraph(); para.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        para.paragraph_format.line_spacing = 1.5
        names = [f"{n.title()} ({u})" for n, u in TEAM]
        parts = [("Certified that the project work titled ", None), (f"‘{TITLE}’", "titlegold"), (" is carried out by ", None),
                 (names[0], "gold"), (" and ", None), (names[1], "gold"),
                 (" who are bonafide students of R. V. College of Engineering, Bengaluru, in partial fulfillment of the curriculum "
                  f"requirement of {SEM} Semester ", None), ("Database Management Systems (CD252IA)", "bold"),
                 (" Laboratory Mini Project during the academic year ", None), (YEAR, "bold"),
                 (". It is certified that all corrections/suggestions indicated for the internal Assessment have been incorporated in "
                  "the report. The report has been approved as it satisfies the academic requirements in all respect laboratory "
                  "mini-project work prescribed by the institution.", None)]
        for txt, kind in parts:
            r = para.add_run(txt)
            if kind in ("bold", "titlegold"):
                r.bold = True
            if kind in ("gold", "titlegold"):
                r.font.color.rgb = GOLD
        for _ in range(5):
            P("", after=6)
        t = self.doc.add_table(rows=3, cols=2)
        for i, pair in enumerate((("Signature of Faculty In-charge", "Head of the Department"), (GUIDE_NAME, HOD),
                                  ("Dept. of CSE, RVCE", "Dept. of CSE, RVCE"))):
            for j, txt in enumerate(pair):
                c = t.rows[i].cells[j]; c.text = ""; p = c.paragraphs[0]; p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.space_after = Pt(0)
                r = p.add_run(txt); r.bold = True
        P("", after=6)
        para = P("External Examination", align="center", bold=True, after=10)
        para.runs[0].underline = True
        t = self.doc.add_table(rows=3, cols=2)
        for i, pair in enumerate((("Name of Examiners", "Signature with date"), ("1", ""), ("2", ""))):
            for j, txt in enumerate(pair):
                c = t.rows[i].cells[j]; c.text = ""; p = c.paragraphs[0]; p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.space_after = Pt(16)
                r = p.add_run(txt); r.bold = True

    def acknowledgement(self):
        self.front_heading("Acknowledgement", page_break=False)
        for txt in (
            f"We would like to express our sincere gratitude to our esteemed guide, **{GUIDE_NAME}**, Assistant Professor, "
            "Department of Computer Science and Engineering, RVCE, for the invaluable guidance, support and encouragement given "
            "throughout this project. The insights and mentorship we received were instrumental in bringing the project to a "
            "successful completion.",
            f"We also extend our heartfelt thanks to **{HOD}**, Head of the Department, CSE, RVCE and **Dr. Ramakanth Kumar P**, "
            "Professor and Dean, CSE Cluster, RVCE, for providing us with the facilities and resources needed to design, "
            "implement and test this system.",
            "Our sincere appreciation also goes to our respected Principal, **Dr. K N Subramanya**, for the constant encouragement "
            "and for fostering an environment that inspires research and innovation.",
            "Lastly, we wish to thank our classmates for their collaboration and our families for their unwavering moral support "
            "throughout this journey."):
            self.p(txt, indent=False, after=10)

    def abstract(self):
        self.front_heading("Abstract")
        for txt in ABSTRACT:
            self.p(txt, indent=False, after=10)

    def _dot_line(self, left, num, text, page, bold=False, indent=0.0, num_w=1.0, size=11):
        """'num<TAB>text.....page' with a dotted right tab; indent is made with a leading tab so every
        right-aligned page number lines up on the margin."""
        para = self.doc.add_paragraph()
        pf = para.paragraph_format
        pf.space_after = Pt(1); pf.line_spacing = 1.0
        ts = pf.tab_stops
        lead = ""
        if indent:
            ts.add_tab_stop(Cm(indent)); lead = "\t"
        if num:
            ts.add_tab_stop(Cm(indent + num_w))
        ts.add_tab_stop(Cm(TEXT_W), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
        txt = lead + (f"{num}\t" if num else "") + text + f"\t{page}"
        r = para.add_run(txt); r.bold = bold; r.font.size = Pt(size)
        return para

    def toc(self, entries):
        """entries: (level, number, text, page); level 0 = front matter."""
        self.front_heading("Table of Contents")
        for level, num, text, page in entries:
            if level == 2:
                self._dot_line(None, num, text, page, indent=0.8, num_w=1.1, size=10.5)
            else:
                self._dot_line(None, num, text, page, bold=True, num_w=1.0 if num else 0)

    def lof(self, entries):
        self.front_heading("List of Figures")
        para = self.doc.add_paragraph()
        para.paragraph_format.tab_stops.add_tab_stop(Cm(2.0))
        para.paragraph_format.tab_stops.add_tab_stop(Cm(TEXT_W), WD_TAB_ALIGNMENT.RIGHT)
        r = para.add_run("Figure No\tFigure Name\tPage No."); r.bold = True; r.font.size = Pt(11)
        for no, cap, page in entries:
            self._dot_line(None, f"{no}.", cap, page, num_w=2.0, size=10.5).paragraph_format.space_after = Pt(4)

    # ---- tables built from mysql client output
    def mysql_table(self, out, caption, size=9, widths=None):
        rows = [ln for ln in out.splitlines() if ln.startswith("|")]
        cells = [[c.strip() for c in ln.strip("|").split("|")] for ln in rows]
        self.table(cells[0], cells[1:], widths=widths, caption=caption, size=size)


# ====================================================================== helpers
def numbered_list(r, items):
    for it in items:
        para = r.doc.add_paragraph(style="List Bullet")
        para.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        para.paragraph_format.space_after = Pt(2)
        r._rich(para, it)


def code(r, text):
    r.code(text, size=8.5)


INTER = "/usr/share/fonts/opentype/inter/Inter-{}.otf"


def screen_grid(name, shots, cols=2, w=1400):
    """2 x 2 grid of desktop screenshots, each labelled (a)..(d), saved to docs/figures/v2."""
    out = os.path.join(V2, name)
    tiles = []
    for f, _ in shots:
        im = Image.open(fig("screens", f)).convert("RGB")
        im = im.crop((0, 0, im.width, min(im.height, round(im.width * 0.625))))
        tiles.append(im.resize((w, round(im.height * w / im.width)), Image.LANCZOS))
    th = max(t.height for t in tiles)
    lab_h, gap = 70, 40
    rows = (len(tiles) + cols - 1) // cols
    canvas = Image.new("RGB", (cols * w + (cols - 1) * gap, rows * (th + lab_h) + (rows - 1) * gap // 2), "white")
    d = ImageDraw.Draw(canvas)
    f = ImageFont.truetype(INTER.format("Medium"), 34)
    for i, (t, (_, label)) in enumerate(zip(tiles, shots)):
        x = (i % cols) * (w + gap); y = (i // cols) * (th + lab_h + gap // 2)
        canvas.paste(t, (x, y))
        d.rectangle([x, y, x + w - 1, y + t.height - 1], outline="#9A9A9A", width=2)
        txt = f"({'abcd'[i]}) {label}"
        tw = d.textlength(txt, font=f)
        d.text((x + (w - tw) / 2, y + t.height + 14), txt, font=f, fill="#222222")
    canvas.save(out)
    return out


# ====================================================================== chapters
SHORT_ENT = {
    "ORGANIZATIONS": "org_id, org_name, org_type, licence_no, verification_status, wallet_address, address and location (latitude, longitude), and the review fields details_submitted_at, reviewed_at and review_note.",
    "USER_ACCOUNT": "user_id, username, email, password_hash and role (ADMIN, STAFF, INSPECTOR); inspectors belong to no organisation.",
    "SCHEDULE_RULE": "schedule_code (OTC, G, H, H1, X) with donation_allowed and min_shelf_life_days.",
    "MEDICINE": "medicine_id, brand_name, generic_name, strength, dosage_form and atc_code of one manufacturer.",
    "BATCH": "batch_id, batch_no, mfg_date, expiry_date, quantity, batch_hash and reg_tx_hash; days_to_expiry is derived.",
    "STOCK": "associative entity for holds, with quantity_available per (batch, organisation).",
    "CUSTODY_TRANSFER": "movement of a quantity of a batch from a sender to a receiver, with its blockchain tx_hash.",
    "STOCK_AUDIT": "append-only history of every stock change (old and new quantity, who, when).",
    "EXPIRY_ALERT": "raised by the nightly event at the 90, 60 and 30-day levels (multivalued alert levels).",
    "COUNTERFEIT_ALERT": "raised by a TAMPERED, DUPLICATE or UNKNOWN scan; batch is NULL for unknown codes.",
    "DONATION_LISTING": "near-expiry stock offered for donation.",
    "DONATION_REQUEST": "an NGO's request for a quantity of a medicine.",
    "REDISTRIBUTION": "associative entity for matched_with, with quantity, distance and status.",
}
SHORT_REL = {"employs": "inspectors have no organisation", "holds": "resolved by STOCK", "sends / receives": "two roles of ORGANIZATIONS",
             "flags": "partial, unknown codes have no batch", "matched_with": "resolved by REDISTRIBUTION",
             "shipped_by": "optional until the donation ships"}

def ch1(r):
    r.chapter(1, "Introduction")
    r.p("Medicines pass from a manufacturer through distributors to pharmacies, and every party keeps its own records. Nobody "
        "can independently confirm that a pack is genuine, that its batch record has not been altered, or where it has been; the "
        "WHO estimates that one in ten medical products in low- and middle-income countries is substandard or falsified. At the "
        "same time, near-expiry stock is thrown away by pharmacies while NGOs and charitable clinics cannot obtain the same "
        "medicines.")
    r.p("This project develops **MediTrace**, a medicine provenance and redistribution system that closes both gaps with one "
        "verifiable record of every batch. A manufacturer registers a batch, each custody transfer is recorded as the batch moves "
        "to a distributor and a pharmacy, and anyone can scan the QR code on a pack to see whether it is genuine and where it has "
        "been. The same custody record drives redistribution: stock nearing expiry is flagged automatically and offered to the "
        "nearest verified NGO.")
    r.p("The system is deliberately database-centred. **MySQL 8** is the authoritative store for organisations, users, medicines, "
        "batches, stock, custody transfers, alerts and donations in thirteen relations normalised to BCNF. **MongoDB 7** stores "
        "high-volume and semi-structured data (scan logs, encrypted prescriptions and the geo-location of every organisation), "
        "where a document model and a 2dsphere index are more convenient than a fixed schema. An **Ethereum smart contract** "
        "holds the SHA-256 fingerprint of every batch and every custody transfer, so the history can be audited independently "
        "of the database administrator.")
    r.p("A key design decision is the separation of authority: the database decides what is valid (constraints, triggers and "
        "stored procedures), while the blockchain proves that what was recorded has not been changed since. A scan recomputes "
        "the fingerprint of the MySQL record and compares it with the chain, so any edit is detected.")
    r.h2("1.1 Objective")
    r.p("The primary objectives of the project are as follows:", indent=False, after=3)
    numbered_list(r, OBJECTIVES)
    r.h2("1.2 Scope")
    r.p("The scope covers the movement of finished medicine batches between licensed manufacturers, distributors, pharmacies and "
        "registered NGOs/clinics in one region (seeded with Bengaluru organisations), supervised by regulatory inspectors: "
        "organisation onboarding and licence verification, medicine and batch registration, custody transfer, dispensing, public "
        "QR verification, near-expiry alerts, donation listing, NGO requests, geo-ranked matching and shipment, reports, a "
        "waste-risk forecast and assistive prescription OCR. It also includes a two-step onboarding with a prioritised "
        "inspector review queue, a network map of real hospitals, clinics, pharmacies and NGOs fetched from OpenStreetMap, and an "
        "inspector-only database console; the system runs locally with Docker Compose or in the cloud on Railway.")
    r.p("The system is a traceability and redistribution platform, not a sales system: payments, patient records, raw-material "
        "traceability and integration with government track-and-trace portals are out of scope. The blockchain runs on a local "
        "Hardhat network, and no patient-identifying data is ever written on-chain.")


def ch2(r):
    r.chapter(2, "Software Requirement Specification")
    r.p("A software requirements specification (SRS) is a description of a software system to be developed. It lays out the "
        "functional and non-functional requirements and establishes the basis for an agreement on how the software product "
        "should function, so that later redesign is reduced.")
    r.p("For MediTrace the SRS captures what each participant in the supply chain must be able to do, the quality attributes the "
        "system must satisfy, and the software and hardware needed to host and use it. The requirements were used directly to "
        "derive the ER model, the data flow diagrams and the validation rules of the following chapters.")
    r.h2("2.1 Software Requirements")
    r.bullets([
        "**Client side:** a modern web browser (Chrome, Firefox, Edge, Safari) with JavaScript; a camera for QR scanning is "
        "optional because codes can also be typed.",
        "**Primary database:** MySQL 8.0 with the InnoDB engine and the event scheduler enabled, for all structured and "
        "transactional data.",
        "**NoSQL database:** MongoDB 7.0 with GridFS, $jsonSchema validators and 2dsphere indexes for scan logs, prescriptions "
        "and organisation locations.",
        "**Back end:** Python 3.11 with Flask 3, PyMySQL, PyMongo, web3.py, bcrypt, PyJWT, cryptography (AES-GCM), NumPy, "
        "Tesseract OCR with pytesseract and rapidfuzz.",
        "**Blockchain:** Solidity 0.8.24 contract MediTraceRegistry compiled and run on a local Hardhat Ethereum node.",
        "**Front end:** React 18 with Vite, React Router, Chart.js, Leaflet (OpenStreetMap) and html5-qrcode.",
        "**Tools:** Docker Compose, Git, MySQL Workbench, MongoDB Compass; Windows, Ubuntu or macOS; Railway for cloud hosting.",
    ])
    r.h2("2.2 Hardware Requirements")
    r.bullets([
        "**Client side:** any desktop, laptop or smartphone that runs a modern browser; a rear camera for scanning on mobile.",
        "**Server side:** Intel Core i5 / Ryzen 5 or better with 8 GB RAM (16 GB recommended to run MySQL, MongoDB, the Hardhat "
        "node and Flask together) and 10 GB of free SSD space.",
        "Network connectivity between the clients and the server.",
    ])
    r.h2("2.3 Functional Requirements")
    groups = [
        ("2.3.1 User Authentication & Role Management", [
            "Organisations must sign up with basic details, then submit licence, address and location; an inspector, notified of "
            "each request (oldest first), must verify them before the organisation can transact, or reject them with a reason.",
            "Users must log in with a username or e-mail and receive a signed JWT valid for 8 hours; five failed attempts lock "
            "the account for five minutes.",
            "Access must depend on the organisation type (manufacturer, distributor, pharmacy, NGO/clinic) and the user role "
            "(admin, staff, inspector)."]),
        ("2.3.2 Medicine and Batch Registration", [
            "Manufacturers must register medicines (brand, generic name, strength, dosage form, ATC code, drug schedule) and batches "
            "(batch number, manufacturing and expiry dates, quantity).",
            "The system must compute a SHA-256 fingerprint of each batch, record it on the blockchain, store the transaction hash "
            "in MySQL, create the initial stock and issue a QR code; duplicate batch numbers must be rejected."]),
        ("2.3.3 Custody Transfer and Stock", [
            "Only a current holder may transfer units of a batch to another verified organisation, and never more than it holds; "
            "the transfer must be recorded on-chain and in CUSTODY_TRANSFER.",
            "Pharmacies and clinics must record units dispensed, and every stock change must be written to STOCK_AUDIT."]),
        ("2.3.4 Verification and Counterfeit Detection", [
            "Anyone, including the public without logging in, must be able to scan a QR code or type a batch number and receive "
            "GENUINE, TAMPERED, DUPLICATE or UNKNOWN with the provenance timeline.",
            "Every scan must be logged in MongoDB, and non-genuine scans must raise a COUNTERFEIT_ALERT for inspectors."]),
        ("2.3.5 Expiry Alerts, Redistribution and Reports", [
            "A nightly job must flag stock 90, 60 and 30 days before expiry; pharmacies list eligible stock, NGOs raise requests, "
            "and matching must block Schedule H/H1/X drugs and stock with too little shelf life.",
            "Donors must be ranked by distance, and the shipment must be an on-chain custody transfer confirmed by the NGO.",
            "Users must be able to run 18 whitelisted SQL and MongoDB reports with parameters, CSV export and print, and see a "
            "30-day sales-trend forecast of stock that will expire unsold.",
            "A map must show real hospitals, clinics, pharmacies and NGOs near any location, fetched from OpenStreetMap."]),
    ]
    for title, items in groups:
        r.h3(title)
        r.bullets(items)
    r.h2("2.4 Non-functional Requirements")
    for title, items in [
        ("2.4.1 Performance", ["Batch verification shall complete in under three seconds; lookups are served from indexes on "
                               "expiry_date, (batch_id, transfer_time) and MongoDB (batch_no, scanned_at)."]),
        ("2.4.2 Security & Privacy", ["Passwords are stored as bcrypt hashes, SQL is parameterised, MySQL roles follow least "
                                      "privilege, and prescriptions are encrypted with AES-256-GCM; no patient data is written "
                                      "on-chain (DPDP Act 2023)."]),
        ("2.4.3 Reliability & Integrity", ["Every multi-step operation runs in a MySQL transaction that is rolled back if the "
                                           "blockchain call fails; the schema is in BCNF and the batch fingerprint is immutable."]),
    ]:
        r.h3(title)
        r.bullets(items)


def ch3(r):
    r.chapter(3, "Entity Relationship Diagram")
    r.p("An Entity-Relationship (ER) diagram is a conceptual representation used in database management systems to model the "
        "structure of a database and the relationships among its entities. It gives a clear picture of how data is organised and "
        "interconnected before implementation, and helps designers analyse data requirements, reduce redundancy and ensure "
        "integrity.")
    r.p("In this project the ER diagram models the medicine supply chain: the organisations and their users, medicines and their "
        "batches, the stock each organisation holds, custody transfers, alerts and the donation workflow. It is the blueprint from "
        "which the relational schema of Chapter 5 is derived.")
    r.h2("3.1 Entities used", toc=False)
    r.p("The following entities are used to organise and manage data in the system:", indent=False, after=3)
    r.bullets([f"**{n.title().replace('_', ' ')}:** {SHORT_ENT[n]}" for n, _, _ in ENTITIES])
    r.p("Together these entities capture registration, custody, verification and redistribution. Three MongoDB collections "
        "(scan_logs, prescriptions and organization_geo) are linked to them by ID reference.", indent=False)
    r.h2("3.2 Relationships used", toc=False)
    r.p("Relationships define how the entities interact:", indent=False, after=3)
    r.bullets([f"**{name.upper()}** ({ents.replace(' – ', '–')}, {card.replace(' ', '')}){': ' + SHORT_REL[name] if name in SHORT_REL else ''}." for _, name, ents, card, _ in RELATIONSHIPS])
    r.h2("3.3 ER Diagram", toc=False)
    r.p("Figure 1 shows the ER diagram, drawn with the notation in its legend: entities, relationships, key, derived and "
        "multivalued attributes, and total and partial participation. The two associative relationships (holds and "
        "matched_with) carry their own attributes, which is why they become relations in the mapping.")
    r.figure(os.path.join(V2, "er_diagram.png"), "ER Diagram of MediTrace", width_cm=16.8, max_height_cm=12)
    r.h2("3.4 Relational Mapping from ER Diagram", toc=False)
    r.p("Relational mapping converts the conceptual ER diagram into relational tables. Each strong entity becomes a table with "
        "its primary key; one-to-many relationships place the key of the one side as a foreign key on the many side; many-to-many "
        "relationships become associative relations carrying both keys; the one-to-one shipped_by relationship becomes a foreign "
        "key with a UNIQUE constraint; the composite location is split into latitude and longitude; and derived attributes are "
        "not stored.")
    r.figure(os.path.join(V2, "relational_map.png"), "ER to Relational Model mapping of MediTrace", width_cm=16.8, max_height_cm=10)
    r.p("ORGANIZATIONS uses org_id as primary key, and USER_ACCOUNT and MEDICINE carry org_id as a foreign key. BATCH references "
        "MEDICINE; STOCK resolves the holds relationship with UNIQUE(batch_id, org_id); CUSTODY_TRANSFER references ORGANIZATIONS "
        "twice, through the role-named keys from_org_id and to_org_id; and REDISTRIBUTION resolves matched_with with listing_id and "
        "request_id plus a UNIQUE transfer_id for the shipment. Together these keys enforce referential integrity between all "
        "entities.")


def ch4(r):
    r.chapter(4, "Data Flow Diagram")
    r.p("Data Flow Diagrams (DFDs) are a graphical representation of how data moves through a system between external entities, "
        "processes and data stores. They break a complex system into simpler processes and are useful for documenting "
        "requirements and supporting database design.")
    r.p("For MediTrace the DFDs show how batch, transfer and scan data enter the system, how they are validated and stored in "
        "MySQL, MongoDB and the blockchain, and how verdicts, alerts and reports flow back to the participants. Three levels are "
        "used, from the context view to the decomposition of the two most important processes.")
    r.h2("4.1 DFD Level 0")
    r.p("The Level 0 diagram represents the whole system as a single process, MediTrace System, with six external entities "
        "(manufacturer, distributor, pharmacy, NGO/clinic, inspector and the public) and three stores: D1, the MySQL database; D2, "
        "MongoDB; and the MediTraceRegistry contract on Ethereum. Manufacturers send medicines, batches and transfers and receive "
        "QR codes and receipts; the public sends a batch code and receives a verdict; inspectors verify licences and receive "
        "counterfeit alerts.")
    r.figure(os.path.join(V2, "dfd_level0.png"), "DFD Level 0 of MediTrace", width_cm=16.8)
    r.h2("4.2 DFD Level 1")
    r.p("The Level 1 diagram decomposes the system into seven processes: 1.0 Register & Authenticate, 2.0 Register Medicine & "
        "Batch, 3.0 Transfer Custody, 4.0 Verify Batch, 5.0 Expiry & Redistribute, 6.0 Prescription OCR and 7.0 Reports & "
        "Forecast. Processes 2.0 and 3.0 write to the blockchain and to D2/D3 in MySQL; 4.0 reads the batch record and the "
        "on-chain hash, logs the scan in D6 (MongoDB) and raises alerts in D4; 5.0 reads stock and distances (D7) and writes "
        "alerts and matches to D5.")
    r.figure(os.path.join(V2, "dfd_level1.png"), "DFD Level 1 of MediTrace", width_cm=16.8)
    r.h2("4.3 DFD Level 2")
    r.p("The Level 2 diagram expands two processes. Process 4.0 decodes the code, fetches the batch record, recomputes its "
        "SHA-256, reads the on-chain hash, checks the scanner's custody, classifies the scan, logs it and raises an alert for "
        "the inspector when it is not genuine. Process 5.0 starts from the nightly event, applies SCHEDULE_RULE when stock is "
        "listed and matched, ranks donors with $geoNear and ships the donation as an on-chain transfer.")
    r.figure(os.path.join(V2, "dfd_level2.png"), "DFD Level 2 of MediTrace (processes 4.0 and 5.0)", width_cm=16.8)


def ch5(r):
    r.chapter(5, "Relational Schema and Normalization")
    r.p("In the relational model, a schema defines the logical structure of the database by specifying tables, their attributes "
        "and the relationships between them. Each table consists of rows (tuples) and columns (attributes), which gives efficient "
        "storage and retrieval while maintaining consistency and integrity.")
    r.h2("5.1 Relational Model")
    r.p("The relational model is obtained by mapping the ER diagram of Chapter 3. Table 1 lists the thirteen relations created "
        "by database/mysql/01_schema.sql, with their keys (PK primary key, FK foreign key, UQ unique).")
    r.table(["Relation", "Attributes and keys"], SCHEMA, widths=[3.6, 13.2], size=8.5, caption="Relations of the MediTrace schema")
    r.p("Two design points are deliberate. STOCK.quantity_available is changed only by stored procedures and audited by "
        "triggers, so it cannot drift from the custody history. BATCH.batch_hash and reg_tx_hash are protected by the trigger "
        "trg_batch_immutable, because the on-chain fingerprint must always match the stored record.")
    r.h2("5.2 Normalization")
    r.p("Normalization organises tables to reduce redundancy and avoid update, insertion and deletion anomalies by decomposing "
        "relations according to their functional dependencies (FDs) and candidate keys. The relations were analysed up to "
        "Boyce–Codd Normal Form. In the figures, FDn arrows run from the determinant to the dependent attributes, red marks the "
        "violation and green the result.")
    r.h2("5.3 First Normal Form (1NF)")
    r.p("A relation is in 1NF when every attribute holds a single atomic value and there are no repeating groups. Kept as a "
        "user would without design, an organisation row held its location as one composite value and its alert levels as a "
        "list. The location was split into latitude and longitude, and each alert level became a separate EXPIRY_ALERT row keyed "
        "by (stock_id, alert_level).")
    r.figure(os.path.join(V2, "nf_1nf.png"), "1NF: splitting the composite location and the multivalued alert levels", width_cm=12.5)
    r.h2("5.4 Second Normal Form (2NF)")
    r.p("2NF removes partial dependencies on part of a composite key. A combined holding table keyed by (batch_no, org_id) has "
        "batch_no → brand_name, expiry_date and org_id → org_name, org_type, while only quantity_available depends on the whole "
        "key. Decomposing it gives BATCH, ORGANIZATIONS and STOCK(batch_id, org_id, quantity_available).")
    r.figure(os.path.join(V2, "nf_2nf.png"), "2NF: removing partial dependencies from a combined holding table", width_cm=12.5)
    r.h2("5.5 Third Normal Form (3NF)")
    r.p("3NF removes transitive dependencies, where a non-key attribute determines another non-key attribute. In a wide batch "
        "table, batch_id → medicine_id → brand_name and medicine_id → schedule_code → donation_allowed are transitive chains. Each "
        "determinant becomes the key of its own relation (MEDICINE, SCHEDULE_RULE), and the derived quantity_change of STOCK_AUDIT "
        "is computed in queries instead of being stored.")
    r.figure(os.path.join(V2, "nf_3nf.png"), "3NF: removing transitive dependencies from a wide batch table", width_cm=12.5)
    r.h2("5.6 Boyce–Codd Normal Form (BCNF)")
    r.p("BCNF requires that for every non-trivial FD X → Y, X is a superkey. Every relation was examined: besides the primary "
        "keys, the only determinants are licence_no, wallet_address, username, email, batch_no, reg_tx_hash, tx_hash, "
        "(batch_id, org_id), (stock_id, alert_level) and transfer_id, all declared UNIQUE and therefore candidate keys. No relation "
        "needs further decomposition, and the decomposition is lossless-join and dependency-preserving.")
    r.figure(os.path.join(V2, "nf_bcnf.png"), "BCNF check: determinants and candidate keys of every relation", width_cm=15.5)
    r.h2("5.7 Final Normalized Schema")
    r.p("Figure 10 shows the final relations with their functional dependencies, and Figure 11 summarises the normal-form status "
        "of every relation. All thirteen relations satisfy 1NF, 2NF, 3NF and BCNF.")
    r.figure(os.path.join(V2, "nf_final.png"), "Final relational schema with functional dependencies", width_cm=14, max_height_cm=9.3)
    r.figure(os.path.join(V2, "nf_status.png"), "Normal-form status of all relations after normalization", width_cm=15)


def ch6(r):
    r.chapter(6, "Design of Forms, Security and Validation")
    r.h2("6.1 Implementation: Modern Tools")
    r.p("The system is implemented with the tools in Table 2. The browser handles presentation and first-line validation, the "
        "Flask API applies the business rules, and the databases and the contract have the final say.")
    r.table(["Layer", "Tools", "Used for"], [
        ("Front end", "React 18, Vite, Chart.js, Leaflet + OpenStreetMap, html5-qrcode", "Role dashboards, forms, maps, QR scanning"),
        ("API server", "Python 3.11, Flask 3, PyMySQL, PyMongo, web3.py", "REST API, validation, database and chain access"),
        ("Databases", "MySQL 8.0 (InnoDB), MongoDB 7.0 (GridFS, 2dsphere)", "Transactional data; scan logs, prescriptions, locations"),
        ("Blockchain", "Solidity 0.8.24, Hardhat", "Batch fingerprints and custody transfers"),
        ("Security", "bcrypt, PyJWT, cryptography (AES-256-GCM), MySQL roles", "Passwords, sessions, encryption, privileges"),
        ("OCR", "Tesseract 5, pytesseract, rapidfuzz", "Prescription text and medicine matching"),
        ("Deployment", "Docker Compose, Railway, Git", "Local one-command start, cloud hosting, version control"),
    ], widths=[2.8, 7.4, 6.6], size=9.5, caption="Tools used in the implementation")
    r.h2("6.2 Front-end Design and Forms")
    r.p("The web application provides screens for login and registration, role dashboards, medicines, batches, inventory, "
        "transfers, verification, expiry alerts, donations, NGO candidates, prescriptions, reports, forecast, audit, the network "
        "map, the organisation review queue and the inspector's database console. Every form checks its fields while the user types, shows the message under the field and disables "
        "submit until the form is valid; the server's answer is shown in the same place.")
    r.h3("6.2.1 Registration and Login Forms")
    r.p("Registration has two steps: **Create account** asks only for the organisation name, type and city and the administrator's "
        "username, e-mail and password (strength meter and confirmation); **Verification details** then collects the licence, "
        "address and map location for the inspector's review queue. Login returns a generic error that does not reveal which "
        "part was wrong.")
    r.h3("6.2.2 Batch Registration and Custody Transfer Forms")
    r.p("The batch form checks the batch number, the dates and the quantity before the hash is written on-chain. The transfer form "
        "offers only verified receivers and limits the quantity to what the sender holds; the stored procedure repeats the check "
        "under a row lock.")
    r.h3("6.2.3 Donation, Verification and Report Forms")
    r.p("Listing a donation is allowed only for donatable schedules with enough shelf life; NGO requests choose a donatable "
        "medicine. The verify form accepts a scanned or typed code, and report forms accept only type-checked parameters within "
        "fixed limits.")
    r.table(["Field", "Front-end rule"], [
        ("Licence number", "Required; 5–40 characters, A–Z, 0–9, / and -"),
        ("Username / e-mail", "Username 3–40 characters; valid e-mail format"),
        ("Password", "At least 8 characters with letters and digits; strength meter; confirmation must match"),
        ("Location", "Latitude −90 to 90, longitude −180 to 180 (picked on the map)"),
        ("Batch number", "Required; 4–40 characters; unique"),
        ("Dates", "Manufacturing date not in the future; expiry after manufacturing and after today"),
        ("Quantity", "Whole number ≥ 1; transfer and dispense ≤ units available"),
        ("Prescription image", "PNG, JPEG or WEBP only; at most 5 MB"),
    ], widths=[4.0, 12.8], size=9.5, caption="Front-end validation rules")
    r.h2("6.3 Security")
    r.p("Because the system holds licences, custody records and prescriptions, security measures address each realistic threat "
        "(Table 4).")
    r.table(["Concern", "Measure in the project"], [
        ("Password theft", "Only bcrypt (cost 12) hashes are stored; five failed logins lock the account for five minutes"),
        ("Session hijack", "HMAC-SHA256 JWT valid for 8 hours; automatic sign-out after 15 minutes of inactivity"),
        ("Unauthorised actions", "Each endpoint lists the allowed organisation types and roles; unverified organisations cannot write; queries are filtered by the caller's org_id"),
        ("Database privileges", "MySQL roles r_manufacturer, r_distributor, r_pharmacy, r_ngo, r_inspector and r_app with least-privilege GRANTs"),
        ("Record tampering", "SHA-256 fingerprint on-chain; trg_batch_immutable; append-only STOCK_AUDIT; transfers signed by the sender's wallet"),
        ("SQL / NoSQL injection", "Parameterised SQL only; MongoDB filters built as dictionaries; reports only from a whitelisted catalogue with bound parameters"),
        ("Privacy of prescriptions", "Image (GridFS) and OCR text encrypted with AES-256-GCM; readable by the uploader or an inspector only; no patient data on-chain"),
        ("Abuse of the API", "CORS limited to the front-end origin, security headers, 5 MB upload limit"),
        ("Database console", "Inspector-only; server-level statements (DROP DATABASE, grants, file access) blocked; every command logged"),
    ], widths=[3.8, 13.0], size=9.5, caption="Security concerns and the measure taken")
    r.h2("6.4 Validation: Three Layers")
    r.p("Data is validated at three independent layers so that an error missed by one is caught by the next (Table 5). The "
        "database layer is the last line of defence and protects integrity even if the application is bypassed.")
    r.table(["Layer", "Where", "What it checks"], [
        ("1. Browser", "React form validators", "Required fields, formats and ranges (Table 3)"),
        ("2. Server", "validation.py and services", "Every browser check again; role and ownership; receiver verified and different from sender; donation rules; report parameters"),
        ("3. Database", "CHECK, UNIQUE, FK, triggers, procedures, contract",
         "expiry > mfg; quantities > 0; from_org ≠ to_org; unique batch_no and tx_hash; SIGNAL on over-quantity transfer or restricted schedule; duplicate batch rejected on-chain"),
    ], widths=[2.4, 4.6, 9.8], size=9.5, caption="Validation layers")
    r.h2("6.5 File Maintenance and Updation")
    r.bullets([
        "**Version control:** a Git repository with backend/, frontend/, blockchain/, database/ and docs/ folders.",
        "**Schema updates:** ordered scripts database/mysql/01_schema.sql to 07_reference_data.sql (tables, views, triggers, "
        "procedures, events, roles, reference data); MongoDB validators and indexes are created at start-up.",
        "**Data reset:** `python manage.py reset` rebuilds both databases and redeploys the contract with the demonstration data.",
        "**Deployment:** Docker Compose locally, or Railway in the cloud with secrets set as environment variables.",
        "**Documents:** README, database design notes, query files with saved outputs, and this report.",
    ])


def ch7(r):
    r.chapter(7, "Results and Analysis")
    r.p("This chapter presents the results obtained from the implemented system: the SQL schema objects and query results on the "
        "demonstration data, the MongoDB results, the validation scenarios and the behaviour of the application, followed by an "
        "analysis of what the results show about the design.")
    r.h2("7.1 Experimental Setup")
    r.p("The system ran on MySQL 8.0, MongoDB 7.0 and a local Hardhat Ethereum node, with the Flask API and the React front end "
        "started by Docker Compose. The demonstration data is created through the application itself by `python manage.py "
        "reset`: 11 verified organisations (and five sign-ups at different stages of review), 8 medicines, 11 batches and 23 on-chain custody transfers, together with scans, alerts and "
        "donations. The queries are in queries/component4/, and `python queries/component4/run_component4.py` re-runs all of them "
        "and saves every output, so each result below can be reproduced.")
    r.h2("7.2 SQL Implementation Results")
    r.h3("7.2.1 Schema Objects")
    r.p("The seven SQL scripts create 13 base tables, 5 views (v_batch_status, v_current_holdings, v_donatable_listings, "
        "v_consumption_30d, v_waste_forecast), 5 triggers (two stock-audit triggers, trg_batch_immutable and two that make "
        "STOCK_AUDIT append-only), 3 stored procedures (sp_transfer_custody, sp_generate_expiry_alerts, "
        "sp_match_redistribution), the scheduled event ev_daily_expiry_scan, 13 named CHECK constraints and 6 roles with "
        "least-privilege GRANTs. Business rules that must never be bypassed are therefore placed in the database itself rather "
        "than only in the application.")
    r.h3("7.2.2 Query Results")
    r.p("Twelve SQL queries demonstrate joins with role-named foreign keys, date arithmetic, GROUP BY with HAVING, correlated "
        "NOT EXISTS, rule-driven filters, triggers, stored procedures, constraints, window functions and the scheduled event "
        "(Appendix B). Two representative results are shown here.")
    r.p("**Provenance timeline of one batch.** CUSTODY_TRANSFER is joined to ORGANIZATIONS twice, once for each role.", indent=False, after=3)
    code(r, RES["Q1"]["query"])
    r.mysql_table(RES["Q1"]["output"], "Custody history of batch SP-PCM-2601 (Q1)", widths=[3.6, 3.9, 3.9, 1.8, 3.6])
    r.p("Each hop carries its blockchain transaction hash: Sunrise Pharma → KarnaMed Distributors → CarePlus / WellCare, and "
        "finally a donation from CarePlus to Seva Health Trust. The same rows are what the verification page shows as the "
        "provenance timeline.")
    r.p("**Units held per organisation type.** WHERE removes empty stock lines before grouping, and HAVING keeps only types "
        "holding at least 1000 units: `WHERE s.quantity_available > 0 … GROUP BY o.org_type HAVING SUM(s.quantity_available) >= 1000`.", indent=False, after=3)
    r.mysql_table(RES["Q4"]["output"], "Units per organisation type (Q4)", widths=[4.5, 3.0, 3.5])
    r.p("NGO_CLINIC holds 800 units and is therefore excluded, which shows the difference between a row filter (WHERE) and a "
        "group filter (HAVING).")
    r.h3("7.2.3 Constraint Enforcement")
    r.p("The integrity rules were tested by attempting invalid operations; in every case the operation was rejected and no "
        "partial data remained (Table 8).")
    r.table(["Attempted operation", "Mechanism", "Outcome"], [
        ("Transfer of 999,999 units of SP-PCM-2601 (Q9)", "sp_transfer_custody, SELECT … FOR UPDATE", "ERROR 1644 (45000): Transfer quantity exceeds available stock"),
        ("Second batch with an existing batch_no (Q10)", "UNIQUE BATCH.batch_no; contract", "ERROR 1062: duplicate entry; contract reverts DUPLICATE_BATCH"),
        ("Change batch_hash of a registered batch", "trg_batch_immutable", "Rejected with SIGNAL"),
        ("UPDATE or DELETE on STOCK_AUDIT", "trg_audit_no_update / no_delete", "Rejected; the audit trail is append-only"),
        ("Batch with expiry before manufacture", "CHECK chk_batch_dates", "Rejected"),
        ("Transfer to the sender itself", "CHECK chk_ct_orgs", "Rejected"),
        ("Listing a Schedule H/H1/X drug for donation", "SCHEDULE_RULE + sp_match_redistribution", "Rejected"),
        ("Chain call fails during a transfer", "MySQL transaction", "Rolled back; stock unchanged"),
    ], widths=[5.6, 5.2, 6.0], size=9, caption="Integrity checks and outcomes")
    r.h2("7.3 NoSQL (MongoDB) Results")
    r.p("MongoDB holds three main collections: scan_logs (every verification with the database and chain hashes), prescriptions "
        "(encrypted image in GridFS with OCR text) and organization_geo (a GeoJSON point per organisation with a 2dsphere index). "
        "osm_places caches real places from OpenStreetMap, and console_log records the inspector's console commands.")
    r.table(["Query", "Result"], [
        ("Scans per result (aggregation pipeline)", "GENUINE 6, DUPLICATE 2, UNKNOWN 2, TAMPERED 1"),
        ("Three nearest NGOs to CarePlus Pharmacy within 15 km ($geoNear)", "Seva Health Trust 3.52 km; Hope Rural Clinic 12.24 km; Asha Free Clinic 12.34 km"),
        ("Batch lookup plan (explain)", "FETCH ← IXSCAN on batch_no_1_scanned_at_-1: no collection scan and no in-memory sort"),
        ("Log a scan (insertOne)", "Acknowledged; the $jsonSchema validator accepts the document"),
        ("Prescription awaiting review (find + updateOne)", "matchedCount 1, modifiedCount 1"),
    ], widths=[6.8, 10.0], size=9, caption="MongoDB query results")
    r.p("The $geoNear result is the input to donation matching: the stored procedure receives the distance with each candidate, "
        "so the nearest eligible NGO is offered first.")
    r.h2("7.4 Testing and Validation Results")
    r.p("The smoke tests in backend/tests/test_smoke.py drive the API end to end against the seeded databases. Table 10 lists "
        "the scenarios they cover with the result the system returned in the demonstration.")
    r.table(["No.", "Scenario", "Expected result", "Evidence"], [
        ("1", "Login with a wrong password", "401 with a generic message", "test_wrong_password_rejected"),
        ("2", "Dashboard for every role", "Role-specific data only", "test_dashboard_for_every_role"),
        ("3", "Scan a genuine, tampered and unknown code", "GENUINE / TAMPERED / UNKNOWN", "test_verification; Figure 12"),
        ("4", "Scan a cloned label at a non-holder", "DUPLICATE and an alert", "test_duplicate_label_detected"),
        ("5", "Transfer more units than held", "Rejected; stock unchanged", "test_transfer_more_than_held…; Q9"),
        ("6", "Register a duplicate batch", "Rejected by MySQL and contract", "test_duplicate_batch_rejected; Q10"),
        ("7", "Unverified organisation tries to write", "403", "test_unverified_org_cannot_transact"),
        ("8", "List a Schedule H drug for donation", "Rejected by donation rules", "test_restricted_schedule_cannot_be_listed"),
        ("9", "NGO candidates for a request", "Ranked by distance", "test_ngo_candidates_ranked_by_distance; M4"),
        ("10", "Every report for every role; bad parameters", "Runs, scoped; invalid input rejected", "test_every_report_runs…; test_report_scope…"),
        ("11", "Waste-risk forecast", "Slow-moving stock flagged", "test_forecast_flags_slow_moving_stock"),
        ("12", "Sign up, then submit licence details", "Queued; no writes until verified", "test_two_step_registration"),
    ], widths=[1.0, 5.6, 4.8, 5.4], size=8.5, caption="Functional and negative test scenarios")
    r.h2("7.5 Application Results")
    r.p("Figures 12 to 17 in the appendix show the application in the same scenarios. Figure 12 shows the four verification "
        "verdicts; Figure 13 shows the forms rejecting invalid input in the browser and on the server; Figure 14 shows the "
        "redistribution flow from expiry alerts to geo-ranked donors and the forecast; and Figure 15 shows the reports, "
        "counterfeit alerts and batch provenance seen by inspectors. Figure 16 shows onboarding and the review queue, and Figure 17 "
        "the network map, prescription OCR and the tamper demonstration in the database console.")
    r.h2("7.6 Analysis and Discussion")
    r.bullets([
        "**Tamper evidence.** Recomputing the fingerprint of the MySQL record and comparing it with the chain detected an edited "
        "record (TAMPERED) and a cloned label (DUPLICATE); the immutability trigger stops the obvious edit inside the database.",
        "**Rules in the database.** Over-quantity transfers, duplicate batches and restricted donations were rejected by the "
        "procedures and constraints themselves, so they hold even if the API is bypassed.",
        "**Normalisation.** Because every fact is stored once (BCNF), a custody transfer changes two STOCK rows and adds one "
        "CUSTODY_TRANSFER row; there is no copy of a holder or a medicine name that could become inconsistent.",
        "**Two databases.** Joins, constraints and transactions stay in MySQL; high-volume scans and geo queries are in MongoDB, "
        "where M7 confirms the compound index serves the lookup.",
    ])
    r.table(["Objective", "Result"], [
        ("Normalised relational design", "ER model mapped to 13 relations in BCNF (Figures 1–11)"),
        ("Tamper-evident custody", "SHA-256 fingerprint and every transfer on-chain; verification in one request"),
        ("Counterfeit detection", "Four verdicts with alerts for inspectors (Figure 12)"),
        ("Reduce wastage", "Nightly 90/60/30-day alerts, rule-checked matching, donors ranked by distance (Figure 14)"),
        ("SQL and NoSQL together", "MySQL for custody; MongoDB for scans, prescriptions and locations (Table 9)"),
        ("Reports and forecast", "18 parameterised reports with CSV and print; 30-day sales-trend forecast (Figure 15)"),
        ("Secure, validated interface", "Three validation layers and the measures of Table 4 (Figure 13)"),
    ], widths=[5.2, 11.6], size=9, caption="Objectives versus results")
    r.p("**Limitations.** The blockchain is a local development network with server-managed wallets, so it shows the design but "
        "not a production ledger. Pack-level serialisation (GS1) is not implemented, so one QR code represents a batch rather than "
        "an individual pack. The forecast is a linear trend over 30 days and is only as good as the recorded dispensing history, "
        "and OCR remains assistive and needs confirmation by the user.", indent=False)


def ch8(r):
    r.chapter(8, "Conclusion")
    r.h2("8.1 Conclusion")
    r.p("MediTrace shows that one well-designed database can address counterfeit medicines and medicine wastage together. "
        "Thirteen BCNF relations record who made, held and moved every batch, with integrity enforced inside MySQL by constraints, "
        "triggers, stored procedures, a scheduled event and role-based privileges.")
    r.p("MongoDB holds what does not fit a fixed schema (scan logs, encrypted prescriptions and geo-located organisations) and "
        "answers the nearest-NGO question with a single $geoNear query, while the smart contract holds what must never change, so "
        "any altered record is caught at the next scan.")
    r.p("The prototype covers the whole workflow: two-step verified onboarding with a prioritised review queue, on-chain batch registration with QR codes, audited custody "
        "transfer, four-way verification, automatic expiry alerts, rule-checked geo-ranked redistribution, a waste-risk forecast, "
        "18 parameterised reports, a map of real nearby healthcare places, and cloud deployment. Every query ran on the live databases with the expected result, including the cases where "
        "the rules correctly reject invalid operations, which shows that the implementation meets the requirements of Chapter 2.")
    r.h2("8.2 Future Enhancements")
    r.bullets(["Move the ledger to a permissioned network such as Hyperledger Fabric with per-organisation wallets.",
               "Integrate GS1 serialisation and government track-and-trace APIs for pack-level codes.",
               "Mobile application with offline scanning and SMS verification for areas with poor connectivity.",
               "Partition the transfer history and shard scan logs for state-wide scale.",
               "A seasonal demand model in place of the linear trend for the waste-risk forecast."])


def references(r):
    r.back_heading(9, "References")
    for i, ref in enumerate(REFERENCES, 1):
        para = r.p(f"[{i}] {ref}", indent=False, align="left", after=5)
        para.paragraph_format.left_indent = Cm(0.8)
        para.paragraph_format.first_line_indent = Cm(-0.8)


APPX = [
    ("appx_verify.png", "Batch verification: genuine, tampered, duplicate label and unknown code",
     "Figure 12 shows the four verdicts of process 4.0. A genuine batch shows matching database and chain hashes with its "
     "provenance; an edited record is reported as tampered; a label scanned at an organisation that does not hold the batch is "
     "reported as a duplicate; and a code that was never registered is unknown. Every non-genuine scan raises a counterfeit alert.",
     [("verify-genuine.png", "Genuine"), ("verify-tampered.png", "Tampered"), ("verify-duplicate.png", "Duplicate label"), ("verify-unknown.png", "Unknown code")]),
    ("appx_forms.png", "Form validation in the browser and on the server",
     "Figure 13 shows the validation layers at work: the registration form flags an invalid licence and a weak password, the "
     "batch form rejects an expiry date before the manufacturing date and a zero quantity, the transfer form refuses more units "
     "than are in stock, and a duplicate batch number is rejected by the server.",
     [("form-register-validation.png", "Registration"), ("form-batch-validation.png", "Batch dates and quantity"),
      ("form-transfer-validation.png", "Transfer above stock"), ("form-batch-duplicate.png", "Duplicate batch number")]),
    ("appx_redistribution.png", "Redistribution: expiry alerts, donation listings, ranked donors and waste-risk forecast",
     "Figure 14 shows process 5.0. The pharmacy sees the 90/60/30-day expiry alerts and lists eligible stock; the NGO sees donors "
     "ranked by distance from the $geoNear query; and the forecast shows the units expected to expire unsold with a "
     "recommendation.",
     [("pharmacy-expiry.png", "Expiry alerts"), ("pharmacy-donations.png", "Donation listings"),
      ("ngo-candidates.png", "Donors ranked by distance"), ("forecast.png", "Waste-risk forecast")]),
    ("appx_reports.png", "Reports, counterfeit alerts and batch provenance",
     "Figure 15 shows how the stored data is presented: an SQL report with the query that produced it, a MongoDB report, the "
     "inspector's counterfeit alerts, and the provenance page of a batch with its on-chain and database hashes.",
     [("report-sql.png", "SQL report"), ("report-mongo.png", "MongoDB report"),
      ("inspector-counterfeit.png", "Counterfeit alerts"), ("batch-detail.png", "Batch provenance")]),
    ("appx_onboarding.png", "Organisation onboarding: two-step sign-up, inspector notification and review queue", "",
     [("onboard-step1.png", "Step 1: create account"), ("onboard-step2.png", "Step 2: verification details"),
      ("inspector-bell.png", "Inspector notification"), ("inspector-queue.png", "Review queue, oldest first")]),
    ("appx_network.png", "Network map, prescription OCR and the tamper demonstration in the database console", "",
     [("network-map.png", "Real nearby places (OpenStreetMap)"), ("ocr-result.png", "OCR with pharmacy coverage"),
      ("terminal-genuine.png", "Console: fingerprint matches"), ("terminal-tamper.png", "Console: tamper detected, cover-up blocked")]),
]


def appendix(r):
    r.back_heading(10, "Appendix: Snapshots")
    r.h2("A. Screenshots with Descriptions", toc=False)
    for i, (name, cap, desc, shots) in enumerate(APPX):
        path = screen_grid(name, shots)
        if i % 2 == 0 and i:
            r.page_break()
        r.figure(path, cap, width_cm=14.2)
    r._strip_spacer()
    para = r.doc.add_heading("B. Reference SQL Query Map", level=2)
    para.paragraph_format.page_break_before = True
    feats = {"Q1": "Multi-table join, role-named FKs", "Q2": "View, filter, sort", "Q3": "Date arithmetic", "Q4": "GROUP BY, HAVING",
             "Q5": "Correlated NOT EXISTS", "Q6": "Rule table join", "Q7": "Aggregation over a time window",
             "Q8": "AFTER UPDATE trigger", "Q9": "Stored procedure, SIGNAL", "Q10": "UNIQUE constraint",
             "Q11": "Window function RANK", "Q12": "EVENT and procedure", "M1": "insertOne with $jsonSchema",
             "M2": "Filter, projection, sort", "M3": "Aggregation pipeline", "M4": "$geoNear on 2dsphere",
             "M5": "find and updateOne", "M6": "$group on a formatted date", "M7": "explain(), compound index"}
    rows = []
    for k in [f"Q{i}" for i in range(1, 13)] + [f"M{i}" for i in range(1, 8)]:
        title = RES[k]["title"]
        title = re.sub(r"\s*\((?:[^()]|\([^)]*\))*\)\s*$", "", title)
        rows.append((k, "MySQL" if k[0] == "Q" else "MongoDB", title, feats[k]))
    r.table(["Query", "Store", "Purpose", "Feature demonstrated"], rows, widths=[1.4, 2.0, 8.4, 5.0], size=8,
            caption="Report queries and the features they demonstrate")


CHAPTERS = [ch1, ch2, ch3, ch4, ch5, ch6, ch7, ch8, references, appendix]


# ====================================================================== build
def compose(toc=None, lof=None):
    r = Final()
    # front matter: page border, no header
    r.first_section(header=False, footer="none")
    r.cover()
    r.certificate()
    r.new_section(numbering="lowerRoman", start=1, header=False, footer="center")
    r.acknowledgement()
    r.abstract()
    r.toc(toc or [])
    r.lof(lof or [])
    s = r.new_section(numbering="decimal", start=1, header=True, footer="full")
    for el in s._sectPr.findall(qn("w:pgBorders")):
        s._sectPr.remove(el)
    for fn in CHAPTERS:
        fn(r)
    keep_tables_whole(r.doc)
    return r


def pdf_pages(pdf):
    text = subprocess.run(["pdftotext", "-layout", pdf, "-"], capture_output=True, text=True).stdout
    return [re.sub(r"\s+", " ", p) for p in text.split("\f")]


def build():
    path = os.path.join(DOCS, NAME + ".docx")
    r = compose()
    heads, figs = r.headings, r.figures
    front = [(0, "", t, "i") for t in ("Acknowledgement", "Abstract", "Table of Contents", "List of Figures")]
    toc = front + [(lvl, num, txt, "00") for lvl, num, txt, _ in heads]
    lof = [(n, c, "00") for n, c in figs]
    for _ in range(2):
        r = compose(toc, lof)
        r.save(path)
        pdf = to_pdf(path)
        pages = pdf_pages(pdf)
        body = next(i for i, p in enumerate(pages) if "CHAPTER 1 Introduction" in p and "Page No" in p)
        front_start = next(i for i, p in enumerate(pages) if "Acknowledgement" in p and "Certified" not in p)

        def find(needle, start):
            n = re.sub(r"\s+", " ", needle)
            return next((i for i in range(start, len(pages)) if n in pages[i]), start)

        fp = {t: ROMAN[find(t if t != "List of Figures" else "Figure No Figure Name", front_start) - front_start]
              for t in ("Acknowledgement", "Abstract", "Table of Contents", "List of Figures")}
        out, cur = [], body
        for lvl, num, txt, key in heads:
            if lvl == 1:
                cur = pg = find(key, cur)
            else:
                pg = find(key, cur)
            out.append((lvl, num, txt, pg - body + 1))
        toc = [(0, "", t, fp[t]) for t in fp] + out
        lof = [(n, c, find(f"Figure {n}: {c[:40]}", body) - body + 1) for n, c in figs]
    print(f"{NAME}: {sum(1 for p in pages if p.strip())} pages")
    return pdf


if __name__ == "__main__":
    build()
