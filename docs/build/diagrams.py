"""Generates every design figure (Graphviz) into docs/figures/*.png."""
import os
import subprocess

FIG = os.path.join(os.path.dirname(__file__), "..", "figures")
os.makedirs(FIG, exist_ok=True)
FONT = 'fontname="Helvetica"'


def render(name, dot, engine="dot"):
    path = os.path.join(FIG, name)
    subprocess.run([engine, "-Tpng", "-Gdpi=200", "-o", path + ".png"], input=dot.encode(), check=True)
    with open(path + ".dot", "w") as fh:
        fh.write(dot)


# ------------------------------------------------------------------ ER (Chen notation)
ENT = {
    "ORGANIZATIONS": ["org_id*", "org_name", "org_type", "licence_no", "verification_status", "wallet_address", "address", "city", "state", "contact_email", "location(lat,lng)", "created_at"],
    "USER_ACCOUNT": ["user_id*", "username", "email", "password_hash", "role", "wallet_address", "is_active", "created_at"],
    "SCHEDULE_RULE": ["schedule_code*", "donation_allowed", "min_shelf_life_days", "description"],
    "MEDICINE": ["medicine_id*", "brand_name", "generic_name", "strength", "dosage_form", "atc_code"],
    "BATCH": ["batch_id*", "batch_no", "mfg_date", "expiry_date", "quantity_produced", "batch_hash", "reg_tx_hash", "registered_at", "status", "~days_to_expiry"],
    "STOCK": ["stock_id*", "quantity_available", "updated_at"],
    "CUSTODY_TRANSFER": ["transfer_id*", "quantity", "transfer_time", "tx_hash", "status"],
    "STOCK_AUDIT": ["audit_id*", "change_type", "old_quantity", "new_quantity", "changed_at", "~quantity_change"],
    "EXPIRY_ALERT": ["alert_id*", "alert_level", "generated_on", "status"],
    "COUNTERFEIT_ALERT": ["cf_alert_id*", "scanned_code", "alert_type", "raised_at", "resolution_status"],
    "DONATION_LISTING": ["listing_id*", "quantity_offered", "listed_on", "status"],
    "DONATION_REQUEST": ["request_id*", "quantity_needed", "requested_on", "status"],
    "REDISTRIBUTION": ["redistribution_id*", "quantity_matched", "distance_km", "matched_on", "status"],
}
# (id, name, A, cardA, B, cardB, total participation of B side)
REL = [
    ("R1", "employs", "ORGANIZATIONS", "1", "USER_ACCOUNT", "N", False),
    ("R2", "manufactures", "ORGANIZATIONS", "1", "MEDICINE", "N", True),
    ("R3", "classified_as", "SCHEDULE_RULE", "1", "MEDICINE", "N", True),
    ("R4", "has_batch", "MEDICINE", "1", "BATCH", "N", True),
    ("R5", "registers", "USER_ACCOUNT", "1", "BATCH", "N", True),
    ("R6", "holds", "ORGANIZATIONS", "M", "STOCK", "N", True),
    ("R6b", "of_batch", "BATCH", "1", "STOCK", "N", True),
    ("R7", "audited_by", "STOCK", "1", "STOCK_AUDIT", "N", True),
    ("R8", "sends", "ORGANIZATIONS", "1", "CUSTODY_TRANSFER", "N", True),
    ("R9", "receives", "ORGANIZATIONS", "1", "CUSTODY_TRANSFER", "N", True),
    ("R10", "moves", "BATCH", "1", "CUSTODY_TRANSFER", "N", True),
    ("R11", "triggers", "STOCK", "1", "EXPIRY_ALERT", "N", True),
    ("R12", "flags", "BATCH", "1", "COUNTERFEIT_ALERT", "N", False),
    ("R13", "raised_by", "USER_ACCOUNT", "1", "COUNTERFEIT_ALERT", "N", False),
    ("R14", "lists", "STOCK", "1", "DONATION_LISTING", "N", True),
    ("R15", "raises", "ORGANIZATIONS", "1", "DONATION_REQUEST", "N", True),
    ("R16", "requests", "MEDICINE", "1", "DONATION_REQUEST", "N", True),
    ("R17", "matched_with", "DONATION_LISTING", "M", "REDISTRIBUTION", "N", True),
    ("R17b", "fulfils", "DONATION_REQUEST", "1", "REDISTRIBUTION", "N", True),
    ("R18", "shipped_by", "CUSTODY_TRANSFER", "1", "REDISTRIBUTION", "1", False),
]


MONGO = {
    "SCAN_LOGS": ["_id*", "batch_no", "result", "db_hash", "chain_hash", "scanned_at", "~device_info"],
    "PRESCRIPTIONS": ["_id*", "image_id", "ocr_text_enc", "~extracted_medicines", "confirmed_by_user", "uploaded_at"],
    "ORGANIZATION_GEO": ["_id*", "name", "org_type", "~location"],
}
CROSS = [("X1", "scanned_in", "BATCH", "1", "SCAN_LOGS", "N"), ("X2", "scans", "USER_ACCOUNT", "1", "SCAN_LOGS", "N"),
         ("X3", "uploads", "USER_ACCOUNT", "1", "PRESCRIPTIONS", "N"), ("X4", "located_at", "ORGANIZATIONS", "1", "ORGANIZATION_GEO", "1")]


def er_legend():
    d = [f'digraph L {{ rankdir=TB; {FONT}; node[{FONT}, fontsize=11]; nodesep=0.15; ranksep=0.12;',
         'label=<<B>Legend</B>>; labelloc=t; fontsize=13;',
         'subgraph cluster_l { style=rounded; color="#475569"; label="";']
    items = [("e1", 'shape=box, style=filled, fillcolor="#2563eb", fontcolor=white, label="ENTITY", width=1.3', "MySQL entity (table)"),
             ("e2", 'shape=box, style="filled,rounded", fillcolor="#2563eb", fontcolor=white, label="ASSOCIATIVE", width=1.3', "Associative entity (resolves M:N)"),
             ("e3", 'shape=box, style="filled,dashed", fillcolor="#e0e7ff", label="COLLECTION", width=1.3', "MongoDB entity (collection)"),
             ("r1", 'shape=diamond, style=filled, fillcolor="#bbf7d0", label="rel", width=1.0', "Relationship within one store"),
             ("r2", 'shape=diamond, style="filled,dashed", fillcolor="#fef3c7", label="rel", width=1.0', "Cross-store relationship (ID reference, no real FK)"),
             ("a1", 'shape=ellipse, style=filled, fillcolor="#fbcfe8", label=<<U>key</U>>', "Attribute (underlined = key)"),
             ("a2", 'shape=ellipse, style="filled,dashed", fillcolor="#fbcfe8", label="derived"', "Derived attribute / nested document"),
             ("c1", 'shape=plaintext, label="1  N  M"', "Cardinality; double line = total participation")]
    prev = None
    for nid, attrs, text in items:
        d.append(f'subgraph {{ rank=same; "{nid}" [{attrs}]; "{nid}t" [shape=plaintext, label="{text}", fontsize=11]; "{nid}" -> "{nid}t" [style=invis]; }}')
        if prev:
            d.append(f'"{prev}" -> "{nid}" [style=invis];')
        prev = nid
    d.append("} }")
    render("er_legend", "\n".join(d))


def er():
    lines = [f'graph ER {{ layout=neato; overlap=false; sep="+12"; splines=true; {FONT}; node[{FONT}, fontsize=11]; edge[{FONT}, fontsize=12];']
    for e, attrs in ENT.items():
        assoc = e in ("STOCK", "REDISTRIBUTION")
        lines.append(f'"{e}" [shape=box, style="filled{",rounded" if assoc else ""}", fillcolor="#2563eb", fontcolor=white, fontsize=14, penwidth=2];')
        for a in attrs:
            key, derived = a.endswith("*"), a.startswith("~")
            label = a.strip("*~")
            nid = f"{e}.{label}"
            style = "filled,dashed" if derived else "filled"
            lab = f"<<U>{label}</U>>" if key else f'"{label}"'
            lines.append(f'"{nid}" [label={lab}, shape=ellipse, style="{style}", fillcolor="#fbcfe8", fontsize=10, height=0.3];')
            lines.append(f'"{e}" -- "{nid}" [len=1.1, color="#555555"];')
    for rid, name, a, ca, b, cb, total in REL:
        lines.append(f'"{rid}" [label="{rid}\\n{name}", shape=diamond, style=filled, fillcolor="#bbf7d0", fontsize=10];')
        lines.append(f'"{a}" -- "{rid}" [label="{ca}", len=2.2];')
        lines.append(f'"{rid}" -- "{b}" [label="{cb}", len=2.2{", color=\"black:white:black\"" if total else ""}];')
    for e, attrs in MONGO.items():
        lines.append(f'"{e}" [shape=box, style="filled,dashed", fillcolor="#e0e7ff", fontcolor="#1e3a8a", fontsize=14, penwidth=2];')
        for a in attrs:
            key, nested = a.endswith("*"), a.startswith("~")
            label = a.strip("*~")
            lab = f"<<U>{label}</U>>" if key else f'"{label}"'
            lines.append(f'"{e}.{label}" [label={lab}, shape=ellipse, style="{"filled,dashed" if nested else "filled"}", fillcolor="#fbcfe8", fontsize=10, height=0.3];')
            lines.append(f'"{e}" -- "{e}.{label}" [len=1.1, color="#555555"];')
    for rid, name, a, ca, b, cb in CROSS:
        lines.append(f'"{rid}" [label="{name}", shape=diamond, style="filled,dashed", fillcolor="#fef3c7", fontsize=10];')
        lines.append(f'"{a}" -- "{rid}" [label="{ca}", len=2.4, style=dashed];')
        lines.append(f'"{rid}" -- "{b}" [label="{cb}", len=2.4, style=dashed];')
    lines.append("}")
    render("er_diagram_body", "\n".join(lines), engine="neato")
    er_legend()
    # compose: title + diagram + legend in the bottom-right corner
    from PIL import Image, ImageDraw, ImageFont
    body = Image.open(os.path.join(FIG, "er_diagram_body.png")).convert("RGB")
    leg = Image.open(os.path.join(FIG, "er_legend.png")).convert("RGB")
    scale = min(1.0, body.width * 0.30 / leg.width)
    leg = leg.resize((int(leg.width * scale), int(leg.height * scale)))
    title_h = 150
    W, H = body.width, body.height + title_h + leg.height + 60
    out = Image.new("RGB", (W, H), "white")
    out.paste(body, (0, title_h))
    out.paste(leg, (W - leg.width - 40, title_h + body.height + 20))
    dr = ImageDraw.Draw(out)
    try:
        f = ImageFont.truetype("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf", 90)
    except OSError:
        f = ImageFont.load_default()
    dr.text((60, 30), "MediTrace – ER diagram (Chen notation)", fill="black", font=f)
    out.save(os.path.join(FIG, "er_diagram.png"))


# ------------------------------------------------------------------ relational schema
TABLES = {
    "SCHEDULE_RULE": ["PK schedule_code", "donation_allowed", "min_shelf_life_days", "description"],
    "ORGANIZATIONS": ["PK org_id", "org_name", "org_type", "UQ licence_no", "verification_status", "UQ wallet_address", "address", "city", "state", "contact_email", "latitude", "longitude", "created_at"],
    "USER_ACCOUNT": ["PK user_id", "FK org_id", "UQ username", "UQ email", "password_hash", "role", "UQ wallet_address", "is_active", "created_at"],
    "MEDICINE": ["PK medicine_id", "FK org_id", "FK schedule_code", "brand_name", "generic_name", "strength", "dosage_form", "atc_code"],
    "BATCH": ["PK batch_id", "FK medicine_id", "UQ batch_no", "mfg_date", "expiry_date", "quantity_produced", "batch_hash", "UQ reg_tx_hash", "FK registered_by", "registered_at", "status"],
    "STOCK": ["PK stock_id", "FK batch_id", "FK org_id", "quantity_available", "updated_at"],
    "CUSTODY_TRANSFER": ["PK transfer_id", "FK batch_id", "FK from_org_id", "FK to_org_id", "quantity", "transfer_time", "UQ tx_hash", "status"],
    "STOCK_AUDIT": ["PK audit_id", "FK stock_id", "change_type", "old_quantity", "new_quantity", "FK changed_by", "changed_at"],
    "EXPIRY_ALERT": ["PK alert_id", "FK stock_id", "alert_level", "generated_on", "status"],
    "COUNTERFEIT_ALERT": ["PK cf_alert_id", "FK batch_id", "scanned_code", "alert_type", "FK raised_by", "raised_at", "resolution_status"],
    "DONATION_LISTING": ["PK listing_id", "FK stock_id", "quantity_offered", "listed_on", "status"],
    "DONATION_REQUEST": ["PK request_id", "FK requesting_org_id", "FK medicine_id", "quantity_needed", "requested_on", "status"],
    "REDISTRIBUTION": ["PK redistribution_id", "FK listing_id", "FK request_id", "FK/UQ transfer_id", "quantity_matched", "distance_km", "matched_on", "status"],
}
FKS = [("USER_ACCOUNT", "org_id", "ORGANIZATIONS", "org_id"), ("MEDICINE", "org_id", "ORGANIZATIONS", "org_id"),
       ("MEDICINE", "schedule_code", "SCHEDULE_RULE", "schedule_code"), ("BATCH", "medicine_id", "MEDICINE", "medicine_id"),
       ("BATCH", "registered_by", "USER_ACCOUNT", "user_id"), ("STOCK", "batch_id", "BATCH", "batch_id"),
       ("STOCK", "org_id", "ORGANIZATIONS", "org_id"), ("CUSTODY_TRANSFER", "batch_id", "BATCH", "batch_id"),
       ("CUSTODY_TRANSFER", "from_org_id", "ORGANIZATIONS", "org_id"), ("CUSTODY_TRANSFER", "to_org_id", "ORGANIZATIONS", "org_id"),
       ("STOCK_AUDIT", "stock_id", "STOCK", "stock_id"), ("STOCK_AUDIT", "changed_by", "USER_ACCOUNT", "user_id"),
       ("EXPIRY_ALERT", "stock_id", "STOCK", "stock_id"), ("COUNTERFEIT_ALERT", "batch_id", "BATCH", "batch_id"),
       ("COUNTERFEIT_ALERT", "raised_by", "USER_ACCOUNT", "user_id"), ("DONATION_LISTING", "stock_id", "STOCK", "stock_id"),
       ("DONATION_REQUEST", "requesting_org_id", "ORGANIZATIONS", "org_id"), ("DONATION_REQUEST", "medicine_id", "MEDICINE", "medicine_id"),
       ("REDISTRIBUTION", "listing_id", "DONATION_LISTING", "listing_id"), ("REDISTRIBUTION", "request_id", "DONATION_REQUEST", "request_id"),
       ("REDISTRIBUTION", "transfer_id", "CUSTODY_TRANSFER", "transfer_id")]
COLORS = ["#ddd6fe", "#bfdbfe", "#fbcfe8", "#bbf7d0", "#fde68a", "#bfdbfe", "#e9d5ff", "#bbf7d0", "#fbcfe8", "#c7d2fe", "#fde68a", "#e9d5ff", "#bbf7d0"]


def relational():
    lines = [f'digraph R {{ rankdir=LR; nodesep=0.35; ranksep=1.1; splines=true; {FONT}; node[shape=plain, {FONT}]; edge[color="#334155", arrowhead=normal, arrowsize=0.7];']
    for (t, cols), color in zip(TABLES.items(), COLORS):
        rows = []
        for c in cols:
            tag, _, name = c.partition(" ") if c.split(" ")[0] in ("PK", "FK", "UQ", "FK/UQ") else ("", "", c)
            label = f"<U><B>{name}</B></U>" if tag == "PK" else (f"<I>{name}</I>" if "FK" in tag else name)
            rows.append(f'<TR><TD ALIGN="LEFT" PORT="{name}" BGCOLOR="white"><FONT POINT-SIZE="10">{label}</FONT></TD><TD BGCOLOR="white">{("<FONT POINT-SIZE=\"8\" COLOR=\"#64748b\">" + tag + "</FONT>") if tag else " "}</TD></TR>')
        lines.append(f'"{t}" [label=<<TABLE BORDER="1" CELLBORDER="0" CELLSPACING="0" CELLPADDING="4"><TR><TD COLSPAN="2" BGCOLOR="{color}"><B>{t}</B></TD></TR>{"".join(rows)}</TABLE>>];')
    for t, c, rt, rc in FKS:
        lines.append(f'"{t}":"{c}":e -> "{rt}":"{rc}":w;')
    lines.append("}")
    render("relational_schema", "\n".join(lines))


# ------------------------------------------------------------------ DFDs (Gane-Sarson-like)
def ext(n, label):
    return f'"{n}" [label="{label}", shape=box, style="filled", fillcolor="#1f2937", fontcolor=white, fontsize=13];'


def proc(n, label):
    return f'"{n}" [label="{label}", shape=circle, style=filled, fillcolor="#0f766e", fontcolor=white, fontsize=11, width=1.5, fixedsize=true];'


def store(n, label):
    return f'"{n}" [label=<<TABLE BORDER="0" CELLBORDER="1" SIDES="TB" CELLPADDING="6"><TR><TD BGCOLOR="#f1f5f9">{label}</TD></TR></TABLE>>, shape=plain];'


def dfd0():
    d = [f'digraph D0 {{ rankdir=LR; {FONT}; node[{FONT}]; edge[{FONT}, fontsize=10, color="#334155"];',
         ext("MFR", "Manufacturer"), ext("DIST", "Distributor"), ext("PH", "Pharmacy"), ext("NGO", "NGO / Clinic"), ext("INS", "Inspector"), ext("PUB", "Patient / Public"),
         proc("P0", "0.0\\nMediTrace\\nSystem"),
         store("SQL", "MySQL (13 tables)"), store("MDB", "MongoDB (scan_logs, prescriptions, organization_geo)"), ext("BC", "Ethereum blockchain\\n(MediTraceRegistry)"),
         '"MFR" -> "P0" [label="medicines, batches, transfers"]; "P0" -> "MFR" [label="QR codes, tx receipts, alerts"];',
         '"DIST" -> "P0" [label="custody transfers"]; "P0" -> "DIST" [label="stock, provenance"];',
         '"PH" -> "P0" [label="scans, sales, donation listings"]; "P0" -> "PH" [label="verdicts, expiry alerts, matches"];',
         '"NGO" -> "P0" [label="requests, prescriptions, receipts"]; "P0" -> "NGO" [label="ranked donors, OCR results"];',
         '"INS" -> "P0" [label="licence verification, recalls"]; "P0" -> "INS" [label="counterfeit alerts, audit trail"];',
         '"PUB" -> "P0" [label="batch code"]; "P0" -> "PUB" [label="genuine / tampered / unknown"];',
         '"P0" -> "SQL" [dir=both, label="transactional records"]; "P0" -> "MDB" [dir=both, label="logs, images, geo"];',
         '"P0" -> "BC" [dir=both, label="batch hash, custody tx / on-chain hash, events"];', "}"]
    render("dfd_level0", "\n".join(d))


def dfd1():
    d = [f'digraph D1 {{ rankdir=TB; nodesep=0.35; ranksep=0.9; {FONT}; node[{FONT}]; edge[{FONT}, fontsize=9, color="#334155"];',
         ext("ORG", "Organisation users\\n(Mfr / Dist / Pharmacy / NGO)"), ext("INS", "Inspector"), ext("PUB", "Patient / Public"), ext("BC", "Blockchain"),
         proc("P1", "1.0\\nRegister &\\nAuthenticate"), proc("P2", "2.0\\nRegister\\nMedicine & Batch"), proc("P3", "3.0\\nTransfer\\nCustody"),
         proc("P4", "4.0\\nVerify Batch &\\nDetect Counterfeit"), proc("P5", "5.0\\nMonitor Expiry &\\nRedistribute"), proc("P6", "6.0\\nPrescription\\nOCR"), proc("P7", "7.0\\nReports &\\nForecast"),
         store("D1", "D1 ORGANIZATIONS / USER_ACCOUNT"), store("D2", "D2 MEDICINE / SCHEDULE_RULE / BATCH"), store("D3", "D3 STOCK / CUSTODY_TRANSFER / STOCK_AUDIT"),
         store("D4", "D4 COUNTERFEIT_ALERT"), store("D5", "D5 EXPIRY_ALERT / DONATION_* / REDISTRIBUTION"),
         store("D6", "D6 Mongo scan_logs"), store("D7", "D7 Mongo organization_geo"), store("D8", "D8 Mongo prescriptions + GridFS"),
         '"ORG" -> "P1" [label="sign-up, login"]; "INS" -> "P1" [label="verify licence"]; "P1" -> "D1"; "P1" -> "D7" [label="location"]; "P1" -> "ORG" [label="JWT"];',
         '"ORG" -> "P2" [label="medicine, batch details"]; "P2" -> "BC" [label="registerBatch(hash)"]; "BC" -> "P2" [label="tx hash"]; "P2" -> "D2"; "P2" -> "D3" [label="initial stock"];',
         '"ORG" -> "P3" [label="batch, receiver, qty"]; "D3" -> "P3" [label="holding (locked)"]; "P3" -> "BC" [label="transferCustody"]; "P3" -> "D3" [label="transfer + audit"];',
         '"PUB" -> "P4" [label="QR / code"]; "ORG" -> "P4"; "D2" -> "P4" [label="record"]; "BC" -> "P4" [label="on-chain hash"]; "P4" -> "D6" [label="scan log"]; "P4" -> "D4" [label="alert"]; "P4" -> "PUB" [label="verdict"]; "D4" -> "INS";',
         '"D3" -> "P5" [label="stock, expiry"]; "ORG" -> "P5" [label="listings, requests"]; "D7" -> "P5" [label="distances"]; "P5" -> "D5"; "P5" -> "P3" [label="ship donation"];',
         '"ORG" -> "P6" [label="prescription image"]; "D2" -> "P6" [label="catalogue"]; "P6" -> "D8" [label="encrypted image + text"]; "D3" -> "P6" [label="nearby stock"]; "P6" -> "ORG" [label="matches"];',
         '"D3" -> "P7" [label="stock, audit trail"]; "D5" -> "P7" [label="alerts, donations"]; "D6" -> "P7" [label="scan stats"]; "D7" -> "P7" [label="geo"];',
         '"ORG" -> "P7" [label="report + parameters"]; "P7" -> "ORG" [label="table, CSV, PDF, forecast"]; "P7" -> "D5" [label="auto-listed surplus"];',
         "}"]
    render("dfd_level1", "\n".join(d))


def dfd2_verify():
    d = [f'digraph D2a {{ rankdir=TB; nodesep=0.45; {FONT}; node[{FONT}]; edge[{FONT}, fontsize=9, color="#334155"];',
         ext("U", "Scanner\\n(user or public)"), ext("BC", "Blockchain"), ext("INS", "Inspector"),
         proc("P41", "4.1\\nDecode QR /\\nnormalise code"), proc("P42", "4.2\\nFetch DB\\nrecord"), proc("P43", "4.3\\nRe-compute\\nSHA-256"),
         proc("P44", "4.4\\nRead on-chain\\nhash"), proc("P45", "4.5\\nCompare &\\nclassify"), proc("P46", "4.6\\nLog scan &\\nraise alert"),
         store("D2", "D2 BATCH / MEDICINE"), store("D3", "D3 STOCK"), store("D6", "D6 scan_logs"), store("D4", "D4 COUNTERFEIT_ALERT"),
         '"U" -> "P41" [label="MEDITRACE:batch_no"]; "P41" -> "P42" [label="batch_no"]; "D2" -> "P42"; "P42" -> "P43" [label="batch row"];',
         '"P41" -> "P44" [label="batch_no"]; "BC" -> "P44" [label="getBatch()"]; "P43" -> "P45" [label="db hash"]; "P44" -> "P45" [label="chain hash"];',
         '"D3" -> "P45" [label="does scanner hold it?"]; "P45" -> "P46" [label="GENUINE / TAMPERED /\\nDUPLICATE / UNKNOWN"];',
         '"P46" -> "D6"; "P46" -> "D4" [label="if not genuine"]; "D4" -> "INS"; "P46" -> "U" [label="verdict + provenance"];', "}"]
    render("dfd_level2_verify", "\n".join(d))


def dfd2_redistribute():
    d = [f'digraph D2b {{ rankdir=TB; nodesep=0.45; {FONT}; node[{FONT}]; edge[{FONT}, fontsize=9, color="#334155"];',
         ext("EV", "MySQL EVENT\\n(daily)"), ext("PH", "Pharmacy"), ext("NGO", "NGO / Clinic"), ext("BC", "Blockchain"),
         proc("P51", "5.1\\nScan expiry\\nwindows"), proc("P52", "5.2\\nList eligible\\nstock"), proc("P53", "5.3\\nRaise\\nrequest"),
         proc("P54", "5.4\\nRank donors\\n($geoNear)"), proc("P55", "5.5\\nMatch with\\nsafety rules"), proc("P56", "5.6\\nShip &\\nconfirm"),
         store("D3", "D3 STOCK / BATCH"), store("DR", "SCHEDULE_RULE"), store("D5", "D5 EXPIRY_ALERT"), store("DL", "DONATION_LISTING / REQUEST"),
         store("D7", "D7 organization_geo"), store("DRD", "REDISTRIBUTION"), store("DT", "CUSTODY_TRANSFER"),
         '"EV" -> "P51" [label="sp_generate_expiry_alerts()"]; "D3" -> "P51"; "P51" -> "D5" [label="30/60/90 alerts"]; "D5" -> "PH";',
         '"PH" -> "P52" [label="stock, qty"]; "DR" -> "P52" [label="allowed? min shelf life"]; "P52" -> "DL";',
         '"NGO" -> "P53" [label="medicine, qty"]; "P53" -> "DL"; "DL" -> "P54" [label="open listings"]; "D7" -> "P54" [label="distances"];',
         '"P54" -> "P55" [label="ranked candidates"]; "DR" -> "P55"; "P55" -> "DRD" [label="sp_match_redistribution"];',
         '"DRD" -> "P56"; "PH" -> "P56" [label="ship"]; "P56" -> "BC" [label="transferCustody"]; "P56" -> "DT"; "NGO" -> "P56" [label="receipt"];', "}"]
    render("dfd_level2_redistribution", "\n".join(d))


def dfd2_reports():
    d = [f'digraph D2c {{ rankdir=TB; nodesep=0.45; {FONT}; node[{FONT}]; edge[{FONT}, fontsize=9, color="#334155"];',
         ext("U", "Organisation user /\\nInspector"),
         proc("P71", "7.1\\nChoose report\\n& parameters"), proc("P72", "7.2\\nValidate,\\nauthorise & scope"),
         proc("P73", "7.3\\nRun SQL query\\n(bound params)"), proc("P74", "7.4\\nRun MongoDB\\naggregation"),
         proc("P75", "7.5\\nFormat & export\\n(table/CSV/PDF)"), proc("P76", "7.6\\nFit sales trend\\n& project to expiry"),
         proc("P77", "7.7\\nAuto-list\\nforecast surplus"),
         store("RC", "Report catalogue (whitelist)"), store("D3", "D3 STOCK / STOCK_AUDIT / CUSTODY_TRANSFER"), store("DV", "Views v_consumption_30d / v_waste_forecast"),
         store("D5", "D5 DONATION_LISTING / EXPIRY_ALERT"), store("D6", "D6 scan_logs / prescriptions / organization_geo"),
         '"U" -> "P71" [label="report id, values"]; "RC" -> "P71" [label="allowed reports for role"]; "P71" -> "P72";',
         '"P72" -> "U" [label="field errors"]; "P72" -> "P73" [label="MySQL report + org scope"]; "P72" -> "P74" [label="MongoDB report + org scope"];',
         '"D3" -> "P73"; "DV" -> "P73"; "D6" -> "P74"; "P73" -> "P75" [label="rows"]; "P74" -> "P75" [label="documents"]; "P75" -> "U" [label="report, CSV, printable PDF"];',
         '"U" -> "P76" [label="open forecast"]; "D3" -> "P76" [label="30-day daily net sales"]; "DV" -> "P76" [label="baseline rate"]; "P76" -> "U" [label="risk, unsold units, advice"];',
         '"U" -> "P77" [label="auto-list"]; "P76" -> "P77" [label="surplus (donatable, <=120 days)"]; "P77" -> "D5" [label="new listings"];', "}"]
    render("dfd_level2_reports", "\n".join(d))


def architecture():
    d = [f'digraph A {{ rankdir=LR; compound=true; nodesep=0.4; {FONT}; node[{FONT}, shape=box, style="rounded,filled", fillcolor="#f1f5f9"]; edge[{FONT}, fontsize=9];',
         'subgraph cluster_c { label="Client (browser)"; style=rounded; color="#94a3b8"; UI [label="React + Vite SPA\\nChart.js · Leaflet · html5-qrcode"]; }',
         'subgraph cluster_s { label="Application tier (Python Flask)"; style=rounded; color="#94a3b8"; API [label="REST API\\nJWT · bcrypt · validation"]; SVC [label="Services\\ncustody · matching · OCR\\n(Tesseract + rapidfuzz)"]; GW [label="chain.py\\nweb3.py gateway"]; API -> SVC; SVC -> GW; }',
         'subgraph cluster_d { label="Data tier"; style=rounded; color="#94a3b8"; MY [label="MySQL 8\\n13 BCNF tables · views\\ntriggers · procedures · EVENT", fillcolor="#dbeafe"]; MO [label="MongoDB 7\\nscan_logs · prescriptions (GridFS)\\norganization_geo (2dsphere)", fillcolor="#dcfce7"]; ETH [label="Ethereum (Hardhat)\\nMediTraceRegistry.sol", fillcolor="#fef3c7"]; }',
         'UI -> API [label="HTTPS / JSON"]; SVC -> MY [label="PyMySQL\\n(parameterised)"]; SVC -> MO [label="PyMongo"]; GW -> ETH [label="JSON-RPC\\nsigned tx"];', "}"]
    render("architecture", "\n".join(d))


if __name__ == "__main__":
    er(); relational(); dfd0(); dfd1(); dfd2_verify(); dfd2_redistribute(); dfd2_reports(); architecture()
    print("figures written to", os.path.abspath(FIG))
