"""Design figures in the style of the reference DBMS report (docs/figures/v2/*.png).

    ER diagram      blue entities, green diamonds, pink attributes, legend box, green title banner
    Relational map  one coloured row of cells per relation, FK lines routed to the referenced key
    DFD 0 / 1 / 2   black context diagram; red Level-1 processes; purple Level-2 processes
    Normalization   1NF / 2NF / 3NF before-after steps with FD arrows, BCNF check, final schema, status grid

    python docs/build/figures_v2.py
"""
import os
import subprocess

from PIL import Image, ImageDraw, ImageFont

import diagrams as d0  # entity, relationship and table definitions of the existing design

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "figures", "v2")
os.makedirs(OUT, exist_ok=True)

INTER = "/usr/share/fonts/opentype/inter/Inter-{}.otf"
GREEN_BANNER = "#8CC866"
ENT_BLUE, ENT_EDGE = "#7C8CF0", "#2E3A9E"
REL_GREEN, REL_EDGE = "#7CC35A", "#2F6B1A"
ATTR_PINK, ATTR_EDGE = "#E37BE0", "#8A2B86"
L1_RED, L1_EDGE = "#F07272", "#B02A2A"
L2_PURPLE, L2_EDGE = "#C060DA", "#7A1F95"
PALETTE = ["#7C8CF0", "#F4A23C", "#E37BE0", "#F07272", "#4FB3A5", "#8BC34A", "#9B7FE0", "#E86F9A",
           "#4FA3E0", "#E0A030", "#5DBB8B", "#B07CE0", "#E07B5D"]


def font(size, weight="Regular"):
    return ImageFont.truetype(INTER.format(weight), size)


def gv(dot, name, engine="dot"):
    path = os.path.join(OUT, name + "_body.png")
    subprocess.run([engine, "-Tpng", "-Gdpi=220", "-o", path], input=dot.encode(), check=True)
    with open(os.path.join(OUT, name + ".dot"), "w") as fh:
        fh.write(dot)
    return Image.open(path).convert("RGB")


def banner(width, text, h=None):
    h = h or max(70, width // 28)
    im = Image.new("RGB", (width, h), GREEN_BANNER)
    dr = ImageDraw.Draw(im)
    f = font(int(h * 0.48), "Bold")
    w = dr.textlength(text, font=f)
    dr.text(((width - w) / 2, h * 0.22), text, fill="white", font=f)
    return im


def compose(body, title, level=None, name=None, pad=40):
    """Green banner (60 % of the width, centred), optional underlined 'Level n', then the body."""
    W = body.width + 2 * pad
    ban = banner(int(W * 0.62), title)
    parts = [(ban, (W - ban.width) // 2)]
    if level:
        lh = int(ban.height * 1.1)
        lv = Image.new("RGB", (W, lh), "white")
        dr = ImageDraw.Draw(lv)
        f = font(int(lh * 0.55), "Medium")
        tw = dr.textlength(level, font=f)
        x = (W - tw) / 2
        dr.text((x, lh * 0.12), level, fill="black", font=f)
        dr.line([(x, lh * 0.82), (x + tw, lh * 0.82)], fill="black", width=max(3, lh // 22))
        parts.append((lv, 0))
    parts.append((body, pad))
    H = sum(p.height for p, _ in parts) + pad * (len(parts) + 1)
    out = Image.new("RGB", (W, H), "white")
    y = pad
    for p, x in parts:
        out.paste(p, (x, y))
        y += p.height + pad
    if name:
        out.save(os.path.join(OUT, name + ".png"))
    return out


# ====================================================================== ER diagram
def er():
    F = 'fontname="Inter"'
    L = [f'graph ER {{ layout=neato; overlap=false; sep="+14"; splines=true; {F}; node[{F}, fontsize=11]; edge[{F}, fontsize=12, color="#333333"];']
    for e, attrs in d0.ENT.items():
        assoc = e in ("STOCK", "REDISTRIBUTION")
        L.append(f'"{e}" [shape=box, style="filled{",rounded" if assoc else ""}", fillcolor="{ENT_BLUE}", color="{ENT_EDGE}", '
                 f'fontcolor=white, fontsize=14, penwidth=2.2{", peripheries=2" if assoc else ""}];')
        for a in attrs:
            key, derived = a.endswith("*"), a.startswith("~")
            lab = a.strip("*~")
            txt = f"<<U>{lab}</U>>" if key else f'"{lab}"'
            L.append(f'"{e}.{lab}" [label={txt}, shape=ellipse, style="filled{",dashed" if derived else ""}", fillcolor="{ATTR_PINK}", '
                     f'color="{ATTR_EDGE}", fontcolor=white, fontsize=10, height=0.3, penwidth={2.2 if derived else 1}];')
            L.append(f'"{e}" -- "{e}.{lab}" [len=1.1, color="#555555"];')
    for rid, name, a, ca, b, cb, total in d0.REL:
        L.append(f'"{rid}" [label="{name}", shape=diamond, style=filled, fillcolor="{REL_GREEN}", color="{REL_EDGE}", fontsize=10, fontcolor="#10300a"];')
        L.append(f'"{a}" -- "{rid}" [label="{ca}", len=2.2];')
        L.append(f'"{rid}" -- "{b}" [label="{cb}", len=2.2{", color=\"#222222:white:#222222\"" if total else ""}];')
    for e, attrs in d0.MONGO.items():
        L.append(f'"{e}" [shape=box, style="filled,dashed", fillcolor="#DCE1FF", color="{ENT_EDGE}", fontcolor="{ENT_EDGE}", fontsize=14, penwidth=2.2];')
        for a in attrs:
            key, nested = a.endswith("*"), a.startswith("~")
            lab = a.strip("*~")
            txt = f"<<U>{lab}</U>>" if key else f'"{lab}"'
            L.append(f'"{e}.{lab}" [label={txt}, shape=ellipse, style="filled{",dashed" if nested else ""}", fillcolor="{ATTR_PINK}", '
                     f'color="{ATTR_EDGE}", fontcolor=white, fontsize=10, height=0.3];')
            L.append(f'"{e}" -- "{e}.{lab}" [len=1.1, color="#555555"];')
    for rid, name, a, ca, b, cb in d0.CROSS:
        L.append(f'"{rid}" [label="{name}", shape=diamond, style="filled,dashed", fillcolor="#D8F0C8", color="{REL_EDGE}", fontsize=10];')
        L.append(f'"{a}" -- "{rid}" [label="{ca}", len=2.4, style=dashed];')
        L.append(f'"{rid}" -- "{b}" [label="{cb}", len=2.4, style=dashed];')
    L.append("}")
    body = gv("\n".join(L), "er_diagram", "neato")
    leg = er_legend(int(body.width * 0.24))
    canvas = Image.new("RGB", (body.width + leg.width + 40, max(body.height, leg.height)), "white")
    canvas.paste(body, (0, 0))
    canvas.paste(leg, (body.width + 20, 20))
    compose(canvas, "Entity Relationship Diagram – MediTrace", name="er_diagram")


def er_legend(width):
    s = width / 520
    rows = [("box", ENT_BLUE, "Strong entity (MySQL table)"), ("dbox", ENT_BLUE, "Associative entity (resolves M:N)"),
            ("dash", "#DCE1FF", "MongoDB collection"), ("dia", REL_GREEN, "Relationship"), ("ddia", "#D8F0C8", "Cross-store relationship (ID ref)"),
            ("ell", ATTR_PINK, "Simple attribute"), ("key", ATTR_PINK, "Key attribute (primary key)"), ("dell", ATTR_PINK, "Derived attribute (not stored)"),
            ("dbl", None, "Total participation"), ("sgl", None, "Partial participation"), ("txt", None, "1 / N / M - cardinality ratio")]
    rh = int(46 * s)
    H = int(70 * s) + rh * len(rows) + int(20 * s)
    im = Image.new("RGB", (width, H), "white")
    dr = ImageDraw.Draw(im)
    dr.rounded_rectangle([2, 2, width - 3, H - 3], radius=int(14 * s), outline="#888888", width=max(2, int(2 * s)), fill="#FAFAFA")
    f, fb = font(int(17 * s)), font(int(20 * s), "Bold")
    dr.text(((width - dr.textlength("LEGEND", font=fb)) / 2, 18 * s), "LEGEND", fill="black", font=fb)
    x0, x1 = int(24 * s), int(140 * s)
    for i, (kind, col, text) in enumerate(rows):
        y = int(64 * s) + i * rh
        box = [x0, y, x1 - 10 * s, y + rh - 12 * s]
        cy = (box[1] + box[3]) / 2
        if kind in ("box", "dbox", "dash"):
            dr.rectangle(box, fill=col, outline=ENT_EDGE, width=max(2, int(2 * s)))
            if kind == "dbox":
                dr.rectangle([box[0] + 5 * s, box[1] + 5 * s, box[2] - 5 * s, box[3] - 5 * s], outline=ENT_EDGE, width=max(1, int(1.5 * s)))
        elif kind in ("dia", "ddia"):
            cx = (box[0] + box[2]) / 2
            dr.polygon([(box[0], cy), (cx, box[1]), (box[2], cy), (cx, box[3])], fill=col, outline=REL_EDGE)
        elif kind in ("ell", "key", "dell"):
            dr.ellipse(box, fill=col, outline=ATTR_EDGE, width=max(2, int((3 if kind == "dell" else 1.5) * s)))
            lab = {"ell": "attr", "key": "key", "dell": "derived"}[kind]
            ff = font(int(14 * s))
            tw = dr.textlength(lab, font=ff)
            dr.text(((box[0] + box[2] - tw) / 2, cy - 9 * s), lab, fill="white", font=ff)
            if kind == "key":
                dr.line([((box[0] + box[2] - tw) / 2, cy + 9 * s), ((box[0] + box[2] + tw) / 2, cy + 9 * s)], fill="white", width=2)
        elif kind == "dbl":
            dr.line([(box[0], cy - 4 * s), (box[2], cy - 4 * s)], fill="black", width=max(2, int(2 * s)))
            dr.line([(box[0], cy + 4 * s), (box[2], cy + 4 * s)], fill="black", width=max(2, int(2 * s)))
        elif kind == "sgl":
            dr.line([(box[0], cy), (box[2], cy)], fill="black", width=max(2, int(2 * s)))
        dr.text((x1, cy - 11 * s), text, fill="#222222", font=f)
    return im


# ====================================================================== cell-row drawing (relational map, normalization)
class Rows:
    """Rows of coloured cells (one per relation) on a white canvas; supports FD arrows and FK lines."""

    def __init__(self, scale=2.0):
        self.s = scale
        self.f = font(int(13 * scale), "SemiBold")
        self.fs = font(int(9 * scale), "Medium")
        self.fl = font(int(14 * scale), "Bold")
        self.ops = []      # deferred drawing ops
        self.cells = {}    # (rel, col) -> box
        self.y = int(20 * scale)
        self.w = 0

    def tw(self, text, f=None):
        return ImageDraw.Draw(Image.new("RGB", (1, 1))).textlength(text, font=f or self.f)

    def row(self, rel, cols, color, x=None, label=True, highlight=(), tags=None, cell_w=None, gap_after=60, note=None, note_color="#2E7D32", label_w=260):
        s = self.s
        x = int((x if x is not None else (label_w if label else 20)) * s)
        h = int(34 * s)
        if label:
            self.ops.append(("text", (int(20 * s), self.y + h / 2 - 9 * s), rel.replace("_", "_\n") if len(rel) > 18 else rel, self.fl, "#222222"))
        for c in cols:
            key = c.startswith("*")
            name = c.lstrip("*")
            w = int(cell_w * s) if cell_w else int(max(self.tw(name) + 26 * s, 96 * s))
            box = (x, self.y, x + w, self.y + h)
            self.ops.append(("cell", box, name, key, color, name in highlight, (tags or {}).get(name)))
            self.cells[(rel, name)] = box
            x += w
        if note:
            self.ops.append(("text", (x + int(20 * s), self.y + h / 2 - 8 * s), note, self.fs, note_color))
            x += int(self.tw(note, self.fs) + 40 * s)
        self.w = max(self.w, x + int(20 * s))
        top = self.y
        self.y += h + int(gap_after * s)
        return top

    def text(self, xy, txt, f=None, color="#222222"):
        self.ops.append(("text", (int(xy[0] * self.s), xy[1]), txt, f or self.fl, color))
        self.w = max(self.w, int(xy[0] * self.s + self.tw(txt, f or self.fl) + 20 * self.s))

    def heading(self, txt, color="#111111", f=None, gap=14):
        self.ops.append(("text", (int(20 * self.s), self.y), txt, f or font(int(15 * self.s), "Bold"), color))
        self.y += int((24 + gap) * self.s)

    def fd(self, rel, src, dsts, level=1, label="", color="#111111"):
        self.ops.append(("fd", rel, src, dsts, level, label, color))

    def arrow_down(self, x):
        self.ops.append(("down", int(x * self.s), self.y))
        self.y += int(56 * self.s)

    def render(self, path, extra_w=0, lanes=None):
        s = self.s
        W, H = self.w + int(extra_w * s), self.y + int(10 * s)
        im = Image.new("RGB", (W, H), "white")
        dr = ImageDraw.Draw(im)
        for op in self.ops:
            if op[0] == "cell":
                _, (x0, y0, x1, y1), name, key, color, hl, tag = op
                dr.rectangle([x0, y0, x1, y1], fill=color, outline="white", width=max(2, int(1.5 * s)))
                tx = (x0 + x1 - self.tw(name)) / 2
                ty = y0 + (y1 - y0) / 2 - 10 * s - (5 * s if tag else 0)
                dr.text((tx, ty), name, fill="white", font=self.f)
                if key:
                    dr.line([(tx, ty + 19 * s), (tx + self.tw(name), ty + 19 * s)], fill="white", width=max(2, int(1.3 * s)))
                if tag:
                    tt = self.tw(tag, self.fs)
                    dr.text(((x0 + x1 - tt) / 2, ty + 20 * s), tag, fill="white", font=self.fs)
                if hl:
                    dr.rectangle([x0 - 3 * s, y0 - 3 * s, x1 + 3 * s, y1 + 3 * s], outline="#D32F2F", width=int(3 * s))
            elif op[0] == "text":
                _, xy, txt, f, color = op
                dr.multiline_text(xy, txt, fill=color, font=f, spacing=2)
            elif op[0] == "down":
                _, x, y = op
                dr.line([(x, y + 6 * s), (x, y + 40 * s)], fill="#E040D0", width=int(6 * s))
                dr.polygon([(x - 12 * s, y + 36 * s), (x + 12 * s, y + 36 * s), (x, y + 52 * s)], fill="#E040D0")
            elif op[0] == "fd":
                _, rel, src, dsts, level, label, color = op
                sb = [self.cells[(rel, c)] for c in src]
                db = [self.cells[(rel, c)] for c in dsts]
                ybase = sb[0][3]
                yl = ybase + (10 + 13 * level) * s
                w = max(2, int(1.6 * s))
                xs = [(b[0] + b[2]) / 2 for b in sb]
                xd = [(b[0] + b[2]) / 2 + 6 * s * (level - 1) for b in db]
                for x in xs:
                    dr.line([(x, ybase), (x, yl)], fill=color, width=w)
                lo, hi = min(xs + xd), max(xs + xd)
                dr.line([(lo, yl), (hi, yl)], fill=color, width=w)
                for x in xd:
                    dr.line([(x, yl), (x, ybase + 4 * s)], fill=color, width=w)
                    dr.polygon([(x - 5 * s, ybase + 11 * s), (x + 5 * s, ybase + 11 * s), (x, ybase + 2 * s)], fill=color)
                if label:
                    dr.text((lo - self.tw(label, self.fs) - 6 * s, yl - 7 * s), label, fill=color, font=self.fs)
        if lanes:
            lanes(im, dr)
        im.save(path)
        return im


# ====================================================================== relational map
def relational_map():
    r = Rows(scale=2.0)
    order = list(d0.TABLES)
    tops = {}
    for i, (t, cols) in enumerate(d0.TABLES.items()):
        cc, tags = [], {}
        for c in cols:
            tag, _, name = c.partition(" ") if c.split(" ")[0] in ("PK", "FK", "UQ", "FK/UQ") else ("", "", c)
            cc.append(("*" if tag == "PK" else "") + name)
            if "FK" in tag:
                tags[name] = "FK" if tag == "FK" else "FK, UQ"
            elif tag == "UQ":
                tags[name] = "UQ"
        tops[t] = r.row(t, cc, PALETTE[i % len(PALETTE)], tags=tags, gap_after=34, label_w=250)
    s = r.s
    nfk = len(d0.FKS)
    lane0 = r.w + int(16 * s)

    def lanes(im, dr):
        w = max(2, int(1.4 * s))
        for k, (t, c, rt, rc) in enumerate(d0.FKS):
            src = r.cells[(t, c)]
            dst = r.cells[(rt, rc)]
            lx = lane0 + k * int(11 * s)
            off = (4 + (k % 6) * 4) * s
            sx, sy = (src[0] + src[2]) / 2 + (k % 3 - 1) * 8 * s, src[3]
            dx, dy = (dst[0] + dst[2]) / 2 + (k % 5 - 2) * 7 * s, dst[3]
            col = "#333333"
            dr.line([(sx, sy), (sx, sy + off), (lx, sy + off), (lx, dy + off), (dx, dy + off), (dx, dy + 3 * s)], fill=col, width=w, joint="curve")
            dr.polygon([(dx - 5 * s, dy + 11 * s), (dx + 5 * s, dy + 11 * s), (dx, dy + 2 * s)], fill=col)

    body = r.render(os.path.join(OUT, "relational_map_body.png"), extra_w=nfk * 11 + 30, lanes=lanes)
    compose(body, "ER to Relational Model Map", name="relational_map")


# ====================================================================== normalization
C_ORG, C_BAT, C_STK, C_MED, C_SCH, C_ALR, C_GREY = "#7C8CF0", "#F07272", "#4FB3A5", "#E37BE0", "#F4A23C", "#9B7FE0", "#8E8E8E"


def nf_1nf():
    r = Rows(2.0)
    r.heading("Step 1: 1NF  -  attributes must be atomic, no repeating groups")
    r.heading("Before (violates 1NF)", "#C62828", font(int(12 * r.s), "Bold"), gap=6)
    r.row("ORGANIZATIONS", ["*org_id", "org_name", "org_type", "licence_no", "location"], C_ORG, highlight=("location",), gap_after=26,
          note="location is composite (latitude, longitude)  →  not atomic", note_color="#C62828")
    r.row("EXPIRY_ALERT", ["*stock_id", "alert_levels", "generated_on", "status"], C_ALR, highlight=("alert_levels",), gap_after=26,
          note="alert_levels holds {30, 60, 90} in one cell  →  repeating group", note_color="#C62828")
    r.row("BATCH", ["*batch_no", "brand_name", "expiry_date", "transfers"], C_BAT, highlight=("transfers",), gap_after=10,
          note="transfers is a list of hops  →  repeating group", note_color="#C62828")
    r.arrow_down(560)
    r.heading("After (1NF)", "#2E7D32", font(int(12 * r.s), "Bold"), gap=6)
    r.row("ORGANIZATIONS", ["*org_id", "org_name", "org_type", "licence_no", "latitude", "longitude"], C_ORG, gap_after=26, note="all attributes atomic")
    r.row("EXPIRY_ALERT", ["*stock_id", "*alert_level", "generated_on", "status"], C_ALR, gap_after=26, note="one row per (stock line, level)")
    r.row("CUSTODY_TRANSFER", ["*batch_no", "*tx_hash", "from_org_id", "to_org_id", "quantity", "transfer_time"], C_BAT, gap_after=10,
          note="one row per hop")
    r.render(os.path.join(OUT, "nf_1nf.png"))


def nf_2nf():
    r = Rows(2.0)
    r.heading("Step 2: 2NF  -  remove partial dependencies on a composite key")
    r.heading("Before: STOCK_1NF with PK = (org_id, batch_no)  -  violates 2NF", "#C62828", font(int(12 * r.s), "Bold"), gap=6)
    cols = ["*org_id", "*batch_no", "org_name", "org_type", "licence_no", "brand_name", "expiry_date", "quantity_available"]
    r.row("STOCK_1NF", cols, C_GREY, gap_after=92)
    r.fd("STOCK_1NF", ["org_id"], ["org_name", "org_type", "licence_no"], 1, "FD1 (partial)", "#C62828")
    r.fd("STOCK_1NF", ["batch_no"], ["brand_name", "expiry_date"], 2, "FD2 (partial)", "#C62828")
    r.fd("STOCK_1NF", ["org_id", "batch_no"], ["quantity_available"], 3, "FD3 (full)", "#2E7D32")
    r.ops.append(("text", (int(260 * r.s), r.y - int(26 * r.s)), "FD1: org_id → org_name, org_type, licence_no     FD2: batch_no → brand_name, expiry_date     "
                  "(non-key attributes depend on only part of the key)", r.fs, "#C62828"))
    r.y += int(8 * r.s)
    r.arrow_down(700)
    r.heading("After (2NF): every non-key attribute depends on the whole key", "#2E7D32", font(int(12 * r.s), "Bold"), gap=6)
    r.row("ORGANIZATIONS", ["*org_id", "org_name", "org_type", "licence_no"], C_ORG, gap_after=52)
    r.fd("ORGANIZATIONS", ["org_id"], ["org_name", "org_type", "licence_no"], 1, "FD1")
    r.row("BATCH", ["*batch_id", "batch_no", "brand_name", "expiry_date"], C_BAT, gap_after=52)
    r.fd("BATCH", ["batch_id"], ["batch_no", "brand_name", "expiry_date"], 1, "FD2")
    r.row("STOCK", ["*stock_id", "batch_id", "org_id", "quantity_available"], C_STK, tags={"batch_id": "FK", "org_id": "FK"}, gap_after=40,
          note="UNIQUE (batch_id, org_id)")
    r.fd("STOCK", ["stock_id"], ["batch_id", "org_id", "quantity_available"], 1, "FD3")
    r.render(os.path.join(OUT, "nf_2nf.png"))


def nf_3nf():
    r = Rows(2.0)
    r.heading("Step 3: 3NF  -  remove transitive dependencies")
    r.heading("Before: BATCH_2NF with PK = batch_id  -  violates 3NF", "#C62828", font(int(12 * r.s), "Bold"), gap=6)
    cols = ["*batch_id", "batch_no", "medicine_id", "brand_name", "generic_name", "schedule_code", "donation_allowed", "min_shelf_life_days", "expiry_date"]
    r.row("BATCH_2NF", cols, C_GREY, gap_after=92)
    r.fd("BATCH_2NF", ["batch_id"], ["batch_no", "medicine_id", "expiry_date"], 1, "FD1", "#111111")
    r.fd("BATCH_2NF", ["medicine_id"], ["brand_name", "generic_name", "schedule_code"], 2, "FD2", "#C62828")
    r.fd("BATCH_2NF", ["schedule_code"], ["donation_allowed", "min_shelf_life_days"], 3, "FD3", "#C62828")
    r.ops.append(("text", (int(260 * r.s), r.y - int(26 * r.s)), "Transitive: batch_id → medicine_id → brand_name, generic_name, schedule_code   |   "
                  "medicine_id → schedule_code → donation_allowed, min_shelf_life_days", r.fs, "#C62828"))
    r.y += int(8 * r.s)
    r.arrow_down(700)
    r.heading("After (3NF): each determinant becomes the key of its own relation", "#2E7D32", font(int(12 * r.s), "Bold"), gap=6)
    r.row("BATCH", ["*batch_id", "batch_no", "medicine_id", "expiry_date"], C_BAT, tags={"medicine_id": "FK"}, gap_after=52)
    r.fd("BATCH", ["batch_id"], ["batch_no", "medicine_id", "expiry_date"], 1, "FD1")
    r.row("MEDICINE", ["*medicine_id", "brand_name", "generic_name", "schedule_code"], C_MED, tags={"schedule_code": "FK"}, gap_after=52)
    r.fd("MEDICINE", ["medicine_id"], ["brand_name", "generic_name", "schedule_code"], 1, "FD2")
    r.row("SCHEDULE_RULE", ["*schedule_code", "donation_allowed", "min_shelf_life_days"], C_SCH, gap_after=52)
    r.fd("SCHEDULE_RULE", ["schedule_code"], ["donation_allowed", "min_shelf_life_days"], 1, "FD3")
    r.row("STOCK_AUDIT", ["*audit_id", "stock_id", "old_quantity", "new_quantity", "changed_at"], C_STK, gap_after=40,
          note="quantity_change (= new − old) is derivable and dropped")
    r.fd("STOCK_AUDIT", ["audit_id"], ["stock_id", "old_quantity", "new_quantity", "changed_at"], 1, "FD4")
    r.render(os.path.join(OUT, "nf_3nf.png"))


def table_image(path, header, rows, widths, colors=None, tick_col=None, scale=2.0, header_fill="#7C8CF0"):
    s = scale
    f, fb = font(int(11 * s)), font(int(11 * s), "Bold")
    rh, hh = int(30 * s), int(34 * s)
    W = int(sum(widths) * s) + 2
    H = hh + rh * len(rows) + 2
    im = Image.new("RGB", (W, H), "white")
    dr = ImageDraw.Draw(im)
    x = 0
    for i, (h, w) in enumerate(zip(header, widths)):
        w = int(w * s)
        dr.rectangle([x, 0, x + w, hh], fill=(colors[i] if colors else header_fill), outline="white", width=2)
        tw = dr.textlength(h, font=fb)
        dr.text((x + (w - tw) / 2, hh / 2 - 8 * s), h, fill="white", font=fb)
        x += w
    for r_i, row in enumerate(rows):
        y = hh + r_i * rh
        x = 0
        for c_i, (val, w) in enumerate(zip(row, widths)):
            w = int(w * s)
            dr.rectangle([x, y, x + w, y + rh], fill="#EEF0FB" if r_i % 2 == 0 else "#F7F8FD", outline="white", width=2)
            if tick_col is not None and c_i == tick_col:
                cx, cy, rr = x + w / 2, y + rh / 2, 11 * s
                dr.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill="#22B14C")
                dr.line([(cx - 5 * s, cy), (cx - 1 * s, cy + 5 * s), (cx + 6 * s, cy - 5 * s)], fill="white", width=int(2.6 * s), joint="curve")
            else:
                ff = fb if c_i == 0 else f
                dr.text((x + 8 * s, y + rh / 2 - 8 * s), str(val), fill="#111111", font=ff)
            x += w
    im.save(path)
    return im


def nf_bcnf():
    rows = []
    for rel, fds, cks in [(a, b, c) for a, b, c in __import__("content").FDS]:
        dets = cks
        rows.append((rel, fds if len(fds) < 82 else fds[:79] + "…", dets, "Yes", ""))
    body = table_image(os.path.join(OUT, "nf_bcnf_body.png"), ["Relation", "Non-trivial FDs", "Determinants (candidate keys)", "Superkeys?", "BCNF"],
                       rows, [150, 470, 400, 90, 70], tick_col=4)
    r = Rows(2.0)
    head = Image.new("RGB", (body.width, int(48 * r.s)), "white")
    ImageDraw.Draw(head).text((0, 8 * r.s), "Step 4: BCNF  -  for every non-trivial FD  X → Y,  X must be a superkey", fill="black", font=font(int(15 * r.s), "Bold"))
    foot = Image.new("RGB", (body.width, int(40 * r.s)), "white")
    ImageDraw.Draw(foot).text((0, 10 * r.s), "Result: every determinant is a candidate key, so no relation needs further decomposition (lossless-join and "
                              "dependency-preserving).", fill="#2E7D32", font=font(int(11 * r.s), "SemiBold"))
    out = Image.new("RGB", (body.width, head.height + body.height + foot.height), "white")
    out.paste(head, (0, 0)); out.paste(body, (0, head.height)); out.paste(foot, (0, head.height + body.height))
    out.save(os.path.join(OUT, "nf_bcnf.png"))


FINAL = [  # relation, columns (* = PK), FK columns, candidate-key note
    ("SCHEDULE_RULE", ["*schedule_code", "donation_allowed", "min_shelf_life_days", "description"], [], "CK: schedule_code"),
    ("ORGANIZATIONS", ["*org_id", "org_name", "org_type", "licence_no", "wallet_address", "city", "state", "latitude", "longitude"], [], "CK: org_id, licence_no, wallet_address"),
    ("USER_ACCOUNT", ["*user_id", "org_id", "username", "email", "password_hash", "role", "is_active"], ["org_id"], "CK: user_id, username, email"),
    ("MEDICINE", ["*medicine_id", "org_id", "schedule_code", "brand_name", "generic_name", "strength", "dosage_form"], ["org_id", "schedule_code"], "CK: medicine_id, (org_id, brand, strength, form)"),
    ("BATCH", ["*batch_id", "medicine_id", "batch_no", "mfg_date", "expiry_date", "batch_hash", "reg_tx_hash", "registered_by"], ["medicine_id", "registered_by"], "CK: batch_id, batch_no, reg_tx_hash"),
    ("STOCK", ["*stock_id", "batch_id", "org_id", "quantity_available", "updated_at"], ["batch_id", "org_id"], "CK: stock_id, (batch_id, org_id)"),
    ("CUSTODY_TRANSFER", ["*transfer_id", "batch_id", "from_org_id", "to_org_id", "quantity", "transfer_time", "tx_hash"], ["batch_id", "from_org_id", "to_org_id"], "CK: transfer_id, tx_hash"),
    ("STOCK_AUDIT", ["*audit_id", "stock_id", "change_type", "old_quantity", "new_quantity", "changed_by"], ["stock_id", "changed_by"], "CK: audit_id"),
    ("EXPIRY_ALERT", ["*alert_id", "stock_id", "alert_level", "generated_on", "status"], ["stock_id"], "CK: alert_id, (stock_id, alert_level)"),
    ("COUNTERFEIT_ALERT", ["*cf_alert_id", "batch_id", "scanned_code", "alert_type", "raised_by", "raised_at"], ["batch_id", "raised_by"], "CK: cf_alert_id"),
    ("DONATION_LISTING", ["*listing_id", "stock_id", "quantity_offered", "listed_on", "status"], ["stock_id"], "CK: listing_id"),
    ("DONATION_REQUEST", ["*request_id", "requesting_org_id", "medicine_id", "quantity_needed", "status"], ["requesting_org_id", "medicine_id"], "CK: request_id"),
    ("REDISTRIBUTION", ["*redistribution_id", "listing_id", "request_id", "transfer_id", "quantity_matched", "distance_km"], ["listing_id", "request_id", "transfer_id"], "CK: redistribution_id, transfer_id"),
]


def nf_final():
    r = Rows(2.0)
    for i, (rel, cols, fks, ck) in enumerate(FINAL):
        r.row(rel, cols, PALETTE[i % len(PALETTE)], tags={c: "FK" for c in fks}, gap_after=46, note=ck, note_color="#2E5AAC", label_w=230)
        r.fd(rel, [cols[0].lstrip("*")], [c.lstrip("*") for c in cols[1:]], 1, "FD1")
    r.render(os.path.join(OUT, "nf_final.png"))


def nf_status():
    rels = [t for t, *_ in FINAL]
    short = {"SCHEDULE_RULE": "SCHEDULE\nRULE", "ORGANIZATIONS": "ORGANI-\nZATIONS", "USER_ACCOUNT": "USER\nACCOUNT", "CUSTODY_TRANSFER": "CUSTODY\nTRANSFER",
             "STOCK_AUDIT": "STOCK\nAUDIT", "EXPIRY_ALERT": "EXPIRY\nALERT", "COUNTERFEIT_ALERT": "COUNTER-\nFEIT_ALERT", "DONATION_LISTING": "DONATION\nLISTING",
             "DONATION_REQUEST": "DONATION\nREQUEST", "REDISTRIBUTION": "REDISTRI-\nBUTION"}
    s = 2.0
    cw, lw, hh, rh = int(92 * s), int(80 * s), int(56 * s), int(50 * s)
    W, H = lw + cw * len(rels), hh + rh * 4
    im = Image.new("RGB", (W, H), "white")
    dr = ImageDraw.Draw(im)
    fb, fs = font(int(14 * s), "Bold"), font(int(9.5 * s), "Bold")
    dr.rectangle([0, 0, lw, hh], fill="#A3B1F5", outline="white", width=2)
    for i, t in enumerate(rels):
        x = lw + i * cw
        dr.rectangle([x, 0, x + cw, hh], fill=PALETTE[i % len(PALETTE)], outline="white", width=2)
        txt = short.get(t, t)
        bb = dr.multiline_textbbox((0, 0), txt, font=fs, align="center")
        dr.multiline_text((x + (cw - (bb[2] - bb[0])) / 2, (hh - (bb[3] - bb[1])) / 2), txt, fill="white", font=fs, align="center")
    for j, nf in enumerate(["BCNF", "3NF", "2NF", "1NF"]):
        y = hh + j * rh
        dr.rectangle([0, y, lw, y + rh], fill="#C9D1FA", outline="white", width=2)
        dr.text(((lw - dr.textlength(nf, font=fb)) / 2, y + rh / 2 - 10 * s), nf, fill="#111111", font=fb)
        for i in range(len(rels)):
            x = lw + i * cw
            dr.rectangle([x, y, x + cw, y + rh], fill="#E6E9FB", outline="white", width=2)
            cx, cy, rr = x + cw / 2, y + rh / 2, 14 * s
            dr.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill="#22B14C")
            dr.line([(cx - 6 * s, cy), (cx - 1.5 * s, cy + 6 * s), (cx + 7 * s, cy - 6 * s)], fill="white", width=int(3.2 * s), joint="curve")
    im.save(os.path.join(OUT, "nf_status.png"))


# ====================================================================== DFDs
FG = 'fontname="Inter"'


def store(n, did, label, fs=11):
    return (f'"{n}" [shape=plain, label=<<TABLE BORDER="0" CELLBORDER="1" CELLSPACING="0" CELLPADDING="5" SIDES="TB">'
            f'<TR><TD SIDES="TBR" WIDTH="34"><B>{did}</B></TD><TD SIDES="TB" WIDTH="150"><FONT POINT-SIZE="{fs}">{label}</FONT></TD></TR></TABLE>>];')


def dfd0():
    ext = lambda n, l: f'"{n}" [label=<<B><U>{l}</U></B>>, shape=box, style="filled,rounded", fillcolor="#2B2B2B", fontcolor=white, fontsize=15, width=2.0, height=0.9];'
    d = [f'digraph D0 {{ rankdir=LR; nodesep=0.25; ranksep=1.6; {FG}; node[{FG}]; edge[{FG}, fontsize=11, color="#111111", arrowsize=0.8];',
         ext("MFR", "MANUFACTURER"), ext("DIST", "DISTRIBUTOR"), ext("PH", "PHARMACY"),
         '"P0" [label=<<FONT POINT-SIZE="11">0.0</FONT><BR/><BR/><B>MediTrace<BR/>System</B>>, shape=circle, style=filled, fillcolor="#2B2B2B", fontcolor=white, fontsize=17, width=2.9, fixedsize=true];',
         ext("NGO", "NGO / CLINIC"), ext("INS", "INSPECTOR"), ext("PUB", "PATIENT / PUBLIC"),
         store("D1", "D1", "MySQL Database (13 tables)"), store("D2", "D2", "MongoDB (scan_logs, prescriptions, organization_geo)"),
         '"BC" [label=<<B>Ethereum blockchain</B><BR/>MediTraceRegistry>, shape=box, style="filled,rounded", fillcolor="#2B2B2B", fontcolor=white, fontsize=13];',
         '{ rank=same; MFR; DIST; PH; } { rank=same; NGO; INS; PUB; }',
         '"MFR" -> "P0" [label="medicines, batches, transfers"]; "P0" -> "MFR" [label="QR codes, tx receipts"];',
         '"DIST" -> "P0" [label="custody transfers"]; "P0" -> "DIST" [label="stock, provenance"];',
         '"PH" -> "P0" [label="scans, sales, listings"]; "P0" -> "PH" [label="verdicts, expiry alerts"];',
         '"P0" -> "NGO" [label="ranked donors, OCR results"]; "NGO" -> "P0" [label="requests, prescriptions"];',
         '"P0" -> "INS" [label="counterfeit alerts, audit trail"]; "INS" -> "P0" [label="licence verification, recalls"];',
         '"P0" -> "PUB" [label="genuine / tampered / unknown"]; "PUB" -> "P0" [label="batch code"];',
         '"P0" -> "D1" [dir=both, label="transactional records"]; "P0" -> "D2" [dir=both, label="logs, images, geo"];',
         '"P0" -> "BC" [dir=both, label="batch hash, custody tx"];',
         '{ rank=same; D1; D2; BC; NGO; INS; PUB; }', "}"]
    body = gv("\n".join(d), "dfd_level0")
    compose(body, "Data Flow Diagram", "Level 0", name="dfd_level0")


def proc(n, num, label, fill, edge, w=1.45):
    return (f'"{n}" [label=<<FONT POINT-SIZE="9">{num}</FONT><BR/><B>{label}</B>>, shape=circle, style=filled, fillcolor="{fill}", '
            f'color="{edge}", penwidth=2, fontcolor=white, fontsize=11, width={w}, fixedsize=true];')


def ext_box(n, label, fill, edge):
    return f'"{n}" [label=<<B><U>{label}</U></B>>, shape=box, style="filled,rounded", fillcolor="{fill}", color="{edge}", penwidth=2, fontcolor=white, fontsize=13];'


def dfd1():
    P = lambda n, num, lab: proc(n, num, lab, L1_RED, L1_EDGE)
    d = [f'digraph D1 {{ rankdir=LR; nodesep=0.32; ranksep=1.0; {FG}; node[{FG}]; edge[{FG}, fontsize=9.5, color="#222222", arrowsize=0.7];',
         ext_box("ORG", "ORGANISATION USER", L1_RED, L1_EDGE), ext_box("INS", "INSPECTOR", L1_RED, L1_EDGE),
         ext_box("PUB", "PUBLIC", L1_RED, L1_EDGE), ext_box("BC", "BLOCKCHAIN", L1_RED, L1_EDGE),
         P("P1", "1.0", "Register &amp;<BR/>Authenticate"), P("P2", "2.0", "Register<BR/>Medicine &amp;<BR/>Batch"), P("P3", "3.0", "Transfer<BR/>Custody"),
         P("P4", "4.0", "Verify Batch"), P("P5", "5.0", "Expiry &amp;<BR/>Redistribute"), P("P6", "6.0", "Prescription<BR/>OCR"), P("P7", "7.0", "Reports &amp;<BR/>Forecast"),
         store("D1", "D1", "ORGANIZATIONS / USER_ACCOUNT", 9), store("D2", "D2", "MEDICINE / BATCH", 9), store("D3", "D3", "STOCK / TRANSFER / AUDIT", 9),
         store("D4", "D4", "COUNTERFEIT_ALERT", 9), store("D5", "D5", "EXPIRY_ALERT / DONATION_*", 9),
         store("D6", "D6", "scan_logs (MongoDB)", 9), store("D7", "D7", "organization_geo (MongoDB)", 9), store("D8", "D8", "prescriptions (MongoDB)", 9),
         '"ORG" -> "P1" [label="sign-up, login"]; "INS" -> "P1" [label="verify licence"]; "P1" -> "D1" [label="account"]; "P1" -> "D7" [label="location"];',
         '"ORG" -> "P2" [label="batch details"]; "P2" -> "BC" [label="registerBatch(hash)"]; "P2" -> "D2" [label="batch + tx hash"]; "P2" -> "D3" [label="initial stock"];',
         '"ORG" -> "P3" [label="batch, receiver, qty"]; "P3" -> "BC" [label="transferCustody"]; "P3" -> "D3" [label="transfer + audit"];',
         '"PUB" -> "P4" [label="QR / batch code"]; "D2" -> "P4" [label="record"]; "BC" -> "P4" [label="on-chain hash"]; "P4" -> "D6" [label="scan log"]; '
         '"P4" -> "D4" [label="alert"]; "P4" -> "PUB" [label="verdict"];',
         '"D3" -> "P5" [label="stock, expiry"]; "ORG" -> "P5" [label="listings, requests"]; "D7" -> "P5" [label="distances"]; "P5" -> "D5" [label="alerts, matches"];',
         '"ORG" -> "P6" [label="prescription"]; "P6" -> "D8" [label="encrypted image + text"]; "P6" -> "ORG" [label="matches"];',
         '"D3" -> "P7" [label="stock, audit"]; "D5" -> "P7"; "ORG" -> "P7" [label="report request"]; "P7" -> "ORG" [label="report, forecast"];',
         "}"]
    body = gv("\n".join(d), "dfd_level1")
    compose(body, "Data Flow Diagram", "Level 1", name="dfd_level1")


def dfd2():
    P = lambda n, num, lab: proc(n, num, lab, L2_PURPLE, L2_EDGE, 1.35)
    E = lambda n, lab: ext_box(n, lab, L1_RED, L1_EDGE)
    a = [f'digraph A {{ rankdir=LR; nodesep=0.35; ranksep=0.75; {FG}; node[{FG}]; edge[{FG}, fontsize=9.5, color="#222222", arrowsize=0.7];',
         'labelloc=t; label=<<B>Process 4.0 – Verify Batch &amp; Detect Counterfeit</B>>; fontsize=16;',
         E("U", "SCANNER"), E("BC", "BLOCKCHAIN"), E("INS", "INSPECTOR"),
         P("P41", "4.1", "Decode QR<BR/>/ normalise"), P("P42", "4.2", "Fetch DB<BR/>record"), P("P43", "4.3", "Recompute<BR/>SHA-256"),
         P("P44", "4.4", "Read<BR/>on-chain hash"), P("P45", "4.5", "Compare &amp;<BR/>classify"), P("P46", "4.6", "Log scan &amp;<BR/>raise alert"),
         store("D2", "D2", "BATCH / MEDICINE", 9), store("D3", "D3", "STOCK", 9), store("D6", "D6", "scan_logs", 9), store("D4", "D4", "COUNTERFEIT_ALERT", 9),
         '"U" -> "P41" [label="code"]; "P41" -> "P42" [label="batch_no"]; "D2" -> "P42"; "P42" -> "P43" [label="batch row"]; "P41" -> "P44" [label="batch_no"];',
         '"BC" -> "P44" [label="getBatch()"]; "P43" -> "P45" [label="db hash"]; "P44" -> "P45" [label="chain hash"]; "D3" -> "P45" [label="holder?"];',
         '"P45" -> "P46" [label="verdict"]; "P46" -> "D6"; "P46" -> "D4" [label="if not genuine"]; "D4" -> "INS"; "P46" -> "U" [label="verdict + provenance"];', "}"]
    b = [f'digraph B {{ rankdir=LR; nodesep=0.35; ranksep=0.75; {FG}; node[{FG}]; edge[{FG}, fontsize=9.5, color="#222222", arrowsize=0.7];',
         'labelloc=t; label=<<B>Process 5.0 – Expiry Monitoring &amp; Redistribution</B>>; fontsize=16;',
         E("EV", "MySQL EVENT"), E("PH", "PHARMACY"), E("NGO", "NGO / CLINIC"), E("BC", "BLOCKCHAIN"),
         P("P51", "5.1", "Scan expiry<BR/>windows"), P("P52", "5.2", "List eligible<BR/>stock"), P("P53", "5.3", "Raise<BR/>request"),
         P("P54", "5.4", "Rank donors<BR/>($geoNear)"), P("P55", "5.5", "Match with<BR/>safety rules"), P("P56", "5.6", "Ship &amp;<BR/>confirm"),
         store("D3", "D3", "STOCK / BATCH", 9), store("DR", "D2", "SCHEDULE_RULE", 9), store("D5", "D5", "EXPIRY_ALERT", 9), store("DL", "D5", "DONATION_LISTING / REQUEST", 9),
         store("D7", "D7", "organization_geo", 9), store("DT", "D3", "CUSTODY_TRANSFER", 9),
         '"EV" -> "P51" [label="daily"]; "D3" -> "P51"; "P51" -> "D5" [label="30/60/90 alerts"]; "PH" -> "P52" [label="stock, qty"]; "DR" -> "P52" [label="rules"];',
         '"P52" -> "DL"; "NGO" -> "P53" [label="medicine, qty"]; "P53" -> "DL"; "DL" -> "P54" [label="open listings"]; "D7" -> "P54" [label="distances"];',
         '"P54" -> "P55" [label="ranked donors"]; "DR" -> "P55"; "P55" -> "P56" [label="match"]; "P56" -> "BC" [label="transferCustody"]; "P56" -> "DT";',
         '"P56" -> "NGO" [label="shipment", constraint=false];', '{ rank=same; EV; PH; NGO; } { rank=same; P51; P52; P53; }', "}"]
    ia, ib = gv("\n".join(a), "dfd_level2_verify"), gv("\n".join(b), "dfd_level2_redistribution")
    W = max(ia.width, ib.width)
    sep = Image.new("RGB", (W, 60), "white")
    dr = ImageDraw.Draw(sep)
    for x in range(0, W, 28):
        dr.line([(x, 30), (x + 14, 30)], fill="#AAAAAA", width=3)
    body = Image.new("RGB", (W, ia.height + sep.height + ib.height), "white")
    body.paste(ia, ((W - ia.width) // 2, 0)); body.paste(sep, (0, ia.height)); body.paste(ib, ((W - ib.width) // 2, ia.height + sep.height))
    compose(body, "Data Flow Diagram", "Level 2", name="dfd_level2")


if __name__ == "__main__":
    import sys
    sys.path.insert(0, HERE)
    for fn in (er, relational_map, nf_1nf, nf_2nf, nf_3nf, nf_bcnf, nf_final, nf_status, dfd0, dfd1, dfd2):
        fn()
        print("ok", fn.__name__)
