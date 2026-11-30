"""Draws the normalization figures (UNF, 1NF, 2NF, 3NF) as attribute strips with
foreign-key connectors, in the style of a textbook schema diagram.

Attribute markers:  *name  primary-key part (solid underline)
                    ~name  identifier of a repeating group (dashed underline)
                    ("label", [...])  repeating group (rounded border, may nest)
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle

OUT = os.path.join(os.path.dirname(__file__), "..", "figures", "normalization")
os.makedirs(OUT, exist_ok=True)
FONT = "Liberation Serif"
CH, CELL_H, PAD = 0.56, 2.4, 1.3          # char width, cell height, inner padding (units = 0.1 in)
GROUP_COLORS = ["#b45309", "#1d4ed8", "#047857"]


def text_w(t):
    return max(len(t) * CH + PAD, 4.2)


def flatten(items, depth=0, groups=None, base=0):
    """Returns [(attr, depth)] and groups (label, first_idx, last_idx, depth, member names) with absolute indices."""
    out = []
    groups = [] if groups is None else groups
    for it in items:
        if isinstance(it, tuple):
            start = base + len(out)
            sub, _ = flatten(it[1], depth + 1, groups, start)
            out.extend(sub)
            groups.append((it[0], start, base + len(out) - 1, depth + 1, [x.strip("*~") for x in _names(it[1])]))
        else:
            out.append((it, depth))
    return out, groups


def _names(items):
    res = []
    for it in items:
        if isinstance(it, tuple):
            res.append(it[0])
        else:
            res.append(it)
    return res


class Diagram:
    def __init__(self, title, caption, legend):
        self.title, self.caption, self.legend = title, caption, legend
        self.rels = []      # dicts
        self.fks = []

    def rel(self, name, attrs, note=None, mongo=False):
        self.rels.append({"name": name, "attrs": attrs, "note": note, "mongo": mongo})

    def fk(self, src, sattr, dst, dattr, dashed=False):
        self.fks.append((src, sattr, dst, dattr, dashed))

    # -------------------------------------------------------------- layout
    def layout(self):
        y = 0.0
        x0 = 2.0
        lanes_below = {r["name"]: 0 for r in self.rels}
        for s, _, d, _, _ in self.fks:
            lanes_below[s] += 1
            lanes_below[d] += 1
        self.lane_step = 0.85
        for r in self.rels:
            cells, groups = flatten(r["attrs"])
            maxdepth = max([g[3] for g in groups], default=0)
            y += 3.2                                       # space for relation name
            top = y
            x = x0
            r["cells"] = []
            for a, depth in cells:
                w = text_w(a.strip("*~"))
                r["cells"].append({"name": a.strip("*~"), "raw": a, "x": x, "w": w, "y": top + maxdepth * 0.45, "depth": depth})
                x += w
            r["x0"], r["x1"], r["top"] = x0, x, top
            r["groups"] = groups
            r["maxdepth"] = maxdepth
            bottom = top + CELL_H + 2 * maxdepth * 0.45
            label_lines = len(groups)
            r["bottom"] = bottom
            y = bottom + 0.9 * label_lines
            r["lane_y0"] = y + 0.5
            y += lanes_below[r["name"]] * self.lane_step + 1.6
        self.height = y + 2
        self.width = max(r["x1"] for r in self.rels) + 2 + len(self.fks) * 0.8 + 2

    def cell(self, rel, attr):
        r = next(x for x in self.rels if x["name"] == rel)
        return r, next(c for c in r["cells"] if c["name"] == attr)

    # -------------------------------------------------------------- draw
    def draw(self, filename):
        self._draw(filename, True)
        self._draw(filename.replace(".png", "_bare.png"), False)

    def _draw(self, filename, titled):
        self.layout()
        sc = 0.1
        fig = plt.figure(figsize=(self.width * sc, (self.height + 9) * sc), dpi=220)
        ax = fig.add_axes([0, 0, 1, 1])
        ax.set_xlim(0, self.width)
        ax.set_ylim(self.height + 9, -0.5)
        ax.axis("off")
        if titled:
            ax.text(1, 1.0, self.title, fontsize=13, fontweight="bold", family=FONT, va="top")
            ax.text(1, 3.0, self.caption, fontsize=9.5, family=FONT, va="top", style="italic")
        off = 5.2
        for r in self.rels:
            ax.text(r["x0"], r["top"] + off - 0.7, r["name"] + ("  (MongoDB collection, not relational)" if r["mongo"] else ""),
                    fontsize=10.5, fontweight="bold", family=FONT, va="bottom")
            for c in r["cells"]:
                ax.add_patch(Rectangle((c["x"], c["y"] + off), c["w"], CELL_H, fc="#eef2ff" if r["mongo"] else "#f3f4f6",
                                       ec="#111827", lw=0.8, ls="--" if r["mongo"] else "-"))
                ax.text(c["x"] + c["w"] / 2, c["y"] + off + CELL_H / 2 + 0.05, c["name"], ha="center", va="center", fontsize=8.6, family=FONT)
                if c["raw"].startswith(("*", "~")):
                    tw = len(c["name"]) * CH * 0.92
                    ax.plot([c["x"] + c["w"] / 2 - tw / 2, c["x"] + c["w"] / 2 + tw / 2], [c["y"] + off + CELL_H - 0.55] * 2,
                            color="#111827", lw=0.9, ls="-" if c["raw"][0] == "*" else (0, (2, 1.5)))
            for i, (label, a, b, depth, names) in enumerate(sorted(r["groups"], key=lambda g: g[3])):
                ca, cb = r["cells"][a], r["cells"][b]
                inset = (r["maxdepth"] - depth) * 0.45 + 0.2
                pad = 0.45 * (r["maxdepth"] - depth + 1)
                x_a, x_b = ca["x"] - 0.25 + (depth - 1) * 0.25, cb["x"] + cb["w"] + 0.25 - (depth - 1) * 0.25
                y_a = r["top"] + off + (depth - 1) * 0.45
                h = CELL_H + 2 * (r["maxdepth"] - depth + 1) * 0.45 - 0.0
                col = GROUP_COLORS[(depth - 1) % len(GROUP_COLORS)]
                ax.add_patch(FancyBboxPatch((x_a, y_a), x_b - x_a, h, boxstyle="round,pad=0,rounding_size=0.8",
                                            fc="none", ec=col, lw=1.4))
                ax.text(x_a, r["bottom"] + off + 0.3 + i * 0.9, f"{label} {{ {', '.join(names)} }}",
                        fontsize=7.8, family=FONT, va="top", color=col, fontweight="bold")
            if r["note"]:
                ax.text(r["x0"] + len(r["name"]) * 1.0 + 1.5, r["top"] + off - 0.8, "← " + r["note"], fontsize=8,
                        family=FONT, va="bottom", color="#9a3412", style="italic")
        # foreign keys: down from FK cell -> lane under source -> right channel -> lane under target -> up into PK
        used = {r["name"]: 0 for r in self.rels}
        right = max(r["x1"] for r in self.rels) + 1.5
        for k, (s, sa, d, da, dashed) in enumerate(self.fks):
            rs, cs = self.cell(s, sa)
            rd, cd = self.cell(d, da)
            ls_y = rs["lane_y0"] + used[s] * self.lane_step + off; used[s] += 1
            ld_y = rd["lane_y0"] + used[d] * self.lane_step + off; used[d] += 1
            ch_x = right + k * 0.8
            sx = cs["x"] + cs["w"] / 2 + ((k % 3) - 1) * 0.5
            dx = cd["x"] + cd["w"] / 2 + ((k % 5) - 2) * 0.45
            style = dict(color="#111827", lw=0.9, ls=(0, (3, 2)) if dashed else "-")
            ax.plot([sx, sx, ch_x, ch_x, dx], [rs["bottom"] + off, ls_y, ls_y, ld_y, ld_y], **style)
            ax.annotate("", xy=(dx, rd["bottom"] + off), xytext=(dx, ld_y),
                        arrowprops=dict(arrowstyle="-|>", color="#111827", lw=0.9, ls="--" if dashed else "-",
                                        mutation_scale=7, shrinkA=0, shrinkB=0))
        import textwrap
        ax.text(1, self.height + 4.2, "\n".join(textwrap.wrap(self.legend, int((self.width - 2) / 0.47))),
                fontsize=7.8, family=FONT, va="top", color="#374151")
        fig.savefig(os.path.join(OUT, filename), dpi=220, facecolor="white")
        plt.close(fig)


LEGEND_FK = ("Underlined = primary key (composite keys underline every part). Arrow = foreign key referencing a primary key. "
             "Dashed = cross-store reference to a MongoDB collection (no enforced foreign key).")


def fig0():
    d = Diagram("Figure 0", "MediTrace relational schema in Unnormalized Form (UNF): nested relations with repeating groups; no foreign keys possible.",
                "Underlined = primary key. Dashed underline = identifier of a repeating group. Rounded border = repeating group (set-valued composite attribute): "
                "orange = first-level group, blue = group nested inside it. Repeating groups violate 1NF; the next step flattens each group into one row per combination.")
    d.rel("ORGANIZATION_UNF", ["*org_id", "org_name", "org_type", "licence_no", "city", "state",
                               ("users", ["~user_id", "username", "role"]),
                               ("holdings", ["~batch_no", "brand_name", "expiry_date", "quantity_available",
                                             ("alerts", ["~alert_level", "generated_on"])])])
    d.rel("BATCH_UNF", ["*batch_no", "brand_name", "generic_name", "schedule_code", "donation_allowed", "manufacturer",
                        "mfg_date", "expiry_date", "batch_hash",
                        ("transfers", ["~tx_hash", "from_org_id", "to_org_id", "quantity", "transfer_time"])])
    d.rel("DONATION_UNF", ["*request_id", "ngo_org_id", "ngo_name", "brand_name", "quantity_needed",
                           ("matches", ["~listing_id", "donor_org_id", "donor_name", "batch_no", "quantity_matched", "distance_km"])])
    d.draw("fig0_unf.png")


def fig1():
    d = Diagram("Figure 1", "MediTrace relational schema in First Normal Form (1NF): atomic attributes, repeating groups flattened, composite primary keys.",
                "Underlined = primary key (every underlined attribute is part of a composite key). Each former repeating group now gives one row per "
                "combination, so org, batch and request details repeat: these partial dependencies are removed in 2NF.")
    d.rel("ORG_USER", ["*org_id", "*user_id", "org_name", "org_type", "licence_no", "city", "state", "username", "role"])
    d.rel("ORG_HOLDING_ALERT", ["*org_id", "*batch_no", "*alert_level", "org_name", "org_type", "brand_name", "expiry_date",
                                "quantity_available", "generated_on"])
    d.rel("BATCH_TRANSFER", ["*batch_no", "*tx_hash", "brand_name", "generic_name", "schedule_code", "donation_allowed",
                             "manufacturer", "mfg_date", "expiry_date", "batch_hash", "from_org_id", "to_org_id", "quantity", "transfer_time"])
    d.rel("DONATION_MATCH", ["*request_id", "*listing_id", "ngo_org_id", "ngo_name", "brand_name", "quantity_needed",
                             "donor_org_id", "donor_name", "batch_no", "quantity_matched", "distance_km"])
    d.draw("fig1_1nf.png")


def _mongo(d):
    d.rel("SCAN_LOGS", ["*_id", "batch_no", "user_id", "result", "db_hash", "chain_hash", "scanned_at", "..."], mongo=True)
    d.rel("ORGANIZATION_GEO", ["*_id", "org_id", "name", "org_type", "location (GeoJSON)"], mongo=True)


def fig2():
    d = Diagram("Figure 2", "MediTrace relational schema in Second Normal Form (2NF): partial dependencies removed; surrogate keys introduced; referential integrity constraints displayed.",
                LEGEND_FK + " Remaining transitive dependencies (e.g. medicine_id → brand_name, schedule_code → donation_allowed) are removed in 3NF.")
    d.rel("ORGANIZATIONS", ["*org_id", "org_name", "org_type", "licence_no", "wallet_address", "city", "state", "latitude", "longitude"])
    d.rel("USER_ACCOUNT", ["*user_id", "org_id", "username", "email", "password_hash", "role"],
          note="role repeats org_type through org_id (transitive)")
    d.rel("BATCH", ["*batch_id", "batch_no", "medicine_id", "brand_name", "generic_name", "schedule_code", "donation_allowed",
                    "mfg_date", "expiry_date", "quantity_produced", "batch_hash", "reg_tx_hash"],
          note="medicine_id → brand_name, generic_name, schedule_code → donation_allowed (transitive)")
    d.rel("STOCK", ["*stock_id", "batch_id", "org_id", "quantity_available", "updated_at"])
    d.rel("STOCK_AUDIT", ["*audit_id", "stock_id", "change_type", "old_quantity", "new_quantity", "quantity_change", "changed_by", "changed_at"],
          note="(old_quantity, new_quantity) → quantity_change (derivable)")
    d.rel("EXPIRY_ALERT", ["*alert_id", "stock_id", "alert_level", "generated_on", "status"])
    d.rel("CUSTODY_TRANSFER", ["*transfer_id", "batch_id", "from_org_id", "to_org_id", "quantity", "transfer_time", "tx_hash"])
    d.rel("COUNTERFEIT_ALERT", ["*cf_alert_id", "batch_id", "scanned_code", "alert_type", "raised_by", "raised_at", "resolution_status"])
    d.rel("DONATION_LISTING", ["*listing_id", "stock_id", "quantity_offered", "listed_on", "status"])
    d.rel("DONATION_REQUEST", ["*request_id", "requesting_org_id", "listing_id", "quantity_needed", "requested_on", "status"],
          note="listing_id duplicates the path through REDISTRIBUTION")
    d.rel("REDISTRIBUTION", ["*redistribution_id", "listing_id", "request_id", "quantity_matched", "distance_km", "status"])
    _mongo(d)
    for s, a, t, b in [("USER_ACCOUNT", "org_id", "ORGANIZATIONS", "org_id"), ("STOCK", "batch_id", "BATCH", "batch_id"),
                       ("STOCK", "org_id", "ORGANIZATIONS", "org_id"), ("STOCK_AUDIT", "stock_id", "STOCK", "stock_id"),
                       ("STOCK_AUDIT", "changed_by", "USER_ACCOUNT", "user_id"),
                       ("EXPIRY_ALERT", "stock_id", "STOCK", "stock_id"), ("CUSTODY_TRANSFER", "batch_id", "BATCH", "batch_id"),
                       ("CUSTODY_TRANSFER", "from_org_id", "ORGANIZATIONS", "org_id"), ("CUSTODY_TRANSFER", "to_org_id", "ORGANIZATIONS", "org_id"),
                       ("COUNTERFEIT_ALERT", "batch_id", "BATCH", "batch_id"), ("COUNTERFEIT_ALERT", "raised_by", "USER_ACCOUNT", "user_id"),
                       ("DONATION_LISTING", "stock_id", "STOCK", "stock_id"), ("DONATION_REQUEST", "requesting_org_id", "ORGANIZATIONS", "org_id"),
                       ("DONATION_REQUEST", "listing_id", "DONATION_LISTING", "listing_id"),
                       ("REDISTRIBUTION", "listing_id", "DONATION_LISTING", "listing_id"), ("REDISTRIBUTION", "request_id", "DONATION_REQUEST", "request_id")]:
        d.fk(s, a, t, b)
    d.fk("SCAN_LOGS", "batch_no", "BATCH", "batch_no", dashed=True)
    d.fk("ORGANIZATION_GEO", "org_id", "ORGANIZATIONS", "org_id", dashed=True)
    d.draw("fig2_2nf.png")


def fig3():
    d = Diagram("Figure 3", "MediTrace relational schema in Third Normal Form (3NF / BCNF): transitive dependencies removed; referential integrity constraints displayed.",
                LEGEND_FK + " Every determinant is a candidate key, so all 13 relations are also in BCNF.")
    d.rel("SCHEDULE_RULE", ["*schedule_code", "donation_allowed", "min_shelf_life_days", "description"])
    d.rel("ORGANIZATIONS", ["*org_id", "org_name", "org_type", "licence_no", "verification_status", "wallet_address", "city", "state", "latitude", "longitude"])
    d.rel("USER_ACCOUNT", ["*user_id", "org_id", "username", "email", "password_hash", "role", "is_active"])
    d.rel("MEDICINE", ["*medicine_id", "org_id", "schedule_code", "brand_name", "generic_name", "strength", "dosage_form", "atc_code"])
    d.rel("BATCH", ["*batch_id", "medicine_id", "batch_no", "mfg_date", "expiry_date", "quantity_produced", "batch_hash", "reg_tx_hash", "registered_by", "status"])
    d.rel("STOCK", ["*stock_id", "batch_id", "org_id", "quantity_available", "updated_at"])
    d.rel("STOCK_AUDIT", ["*audit_id", "stock_id", "change_type", "old_quantity", "new_quantity", "changed_by", "changed_at"])
    d.rel("EXPIRY_ALERT", ["*alert_id", "stock_id", "alert_level", "generated_on", "status"])
    d.rel("CUSTODY_TRANSFER", ["*transfer_id", "batch_id", "from_org_id", "to_org_id", "quantity", "transfer_time", "tx_hash", "status"])
    d.rel("COUNTERFEIT_ALERT", ["*cf_alert_id", "batch_id", "scanned_code", "alert_type", "raised_by", "raised_at", "resolution_status"])
    d.rel("DONATION_LISTING", ["*listing_id", "stock_id", "quantity_offered", "listed_on", "status"])
    d.rel("DONATION_REQUEST", ["*request_id", "requesting_org_id", "medicine_id", "quantity_needed", "requested_on", "status"])
    d.rel("REDISTRIBUTION", ["*redistribution_id", "listing_id", "request_id", "transfer_id", "quantity_matched", "distance_km", "status"])
    _mongo(d)
    for s, a, t, b in [("USER_ACCOUNT", "org_id", "ORGANIZATIONS", "org_id"), ("MEDICINE", "org_id", "ORGANIZATIONS", "org_id"),
                       ("MEDICINE", "schedule_code", "SCHEDULE_RULE", "schedule_code"), ("BATCH", "medicine_id", "MEDICINE", "medicine_id"),
                       ("BATCH", "registered_by", "USER_ACCOUNT", "user_id"), ("STOCK", "batch_id", "BATCH", "batch_id"),
                       ("STOCK", "org_id", "ORGANIZATIONS", "org_id"), ("STOCK_AUDIT", "stock_id", "STOCK", "stock_id"),
                       ("STOCK_AUDIT", "changed_by", "USER_ACCOUNT", "user_id"), ("EXPIRY_ALERT", "stock_id", "STOCK", "stock_id"),
                       ("CUSTODY_TRANSFER", "batch_id", "BATCH", "batch_id"), ("CUSTODY_TRANSFER", "from_org_id", "ORGANIZATIONS", "org_id"),
                       ("CUSTODY_TRANSFER", "to_org_id", "ORGANIZATIONS", "org_id"), ("COUNTERFEIT_ALERT", "batch_id", "BATCH", "batch_id"),
                       ("COUNTERFEIT_ALERT", "raised_by", "USER_ACCOUNT", "user_id"), ("DONATION_LISTING", "stock_id", "STOCK", "stock_id"),
                       ("DONATION_REQUEST", "requesting_org_id", "ORGANIZATIONS", "org_id"), ("DONATION_REQUEST", "medicine_id", "MEDICINE", "medicine_id"),
                       ("REDISTRIBUTION", "listing_id", "DONATION_LISTING", "listing_id"), ("REDISTRIBUTION", "request_id", "DONATION_REQUEST", "request_id"),
                       ("REDISTRIBUTION", "transfer_id", "CUSTODY_TRANSFER", "transfer_id")]:
        d.fk(s, a, t, b)
    d.fk("SCAN_LOGS", "batch_no", "BATCH", "batch_no", dashed=True)
    d.fk("ORGANIZATION_GEO", "org_id", "ORGANIZATIONS", "org_id", dashed=True)
    d.draw("fig3_3nf.png")


if __name__ == "__main__":
    fig0(); fig1(); fig2(); fig3()
    print("normalization figures written to", os.path.abspath(OUT))
