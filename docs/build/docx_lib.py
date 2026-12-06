"""python-docx helpers that reproduce the RVCE DBMS mini-project report format:
A4, Times New Roman 12 pt, justified text, page border, red running header with the
project title, footer 'RV College of Engineering | 2025-2026 | Page No n', roman
numbering for front matter and arabic numbering from Chapter 1."""
import os
import re

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

HERE = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(HERE, "..", "figures")
PROJECT = "MediTrace – Medicine Provenance and Redistribution System"
TITLE = "MediTrace: Medicine Provenance and Redistribution System with Blockchain Verification"
TEAM = [("ADVIK AGGARWAL", "1RV24CS019"), ("AKSHAT KAWARIA", "1RV24CS025")]
GUIDE = "Dr Sneha M, Associate Professor"
YEAR = "2025-2026"
GOLD = RGBColor(0x9C, 0x8C, 0x5A)
RED = RGBColor(0xC0, 0x00, 0x00)
BLUE = RGBColor(0x2F, 0x54, 0x96)


def fig(*parts):
    return os.path.join(FIG, *parts)


class Report:
    def __init__(self, running_title=PROJECT):
        self.doc = Document()
        self.running_title = running_title
        self.fig_no = 0
        self.tab_no = 0
        self.figures = []   # (no, caption)
        self.tables = []
        self.headings = []  # (level, text)
        self._setup_styles()
        s = self.doc.sections[0]
        self._page_setup(s)
        self._border(s)

    # ------------------------------------------------------------ setup
    def _setup_styles(self):
        st = self.doc.styles["Normal"]
        st.font.name = "Times New Roman"
        st.font.size = Pt(12)
        st.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
        pf = st.paragraph_format
        pf.space_after = Pt(6)
        pf.line_spacing = 1.15
        for name, size in (("Heading 1", 16), ("Heading 2", 14), ("Heading 3", 12)):
            h = self.doc.styles[name]
            h.font.name = "Times New Roman"
            rf = h.element.rPr.rFonts
            rf.set(qn("w:eastAsia"), "Times New Roman")
            for a in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
                rf.attrib.pop(qn(a), None)
            h.font.size = Pt(size)
            h.font.bold = True
            h.font.color.rgb = RGBColor(0, 0, 0)
            h.paragraph_format.space_before = Pt(12)
            h.paragraph_format.space_after = Pt(6)
            h.paragraph_format.keep_with_next = True

    def _page_setup(self, s):
        s.page_height, s.page_width = Cm(29.7), Cm(21.0)
        s.top_margin = s.bottom_margin = Cm(2.3)
        s.left_margin = s.right_margin = Cm(2.0)
        s.header_distance = s.footer_distance = Cm(1.1)

    def _border(self, s):
        pgBorders = OxmlElement("w:pgBorders")
        pgBorders.set(qn("w:offsetFrom"), "page")
        for side in ("top", "left", "bottom", "right"):
            b = OxmlElement(f"w:{side}")
            b.set(qn("w:val"), "single"); b.set(qn("w:sz"), "6"); b.set(qn("w:space"), "24"); b.set(qn("w:color"), "000000")
            pgBorders.append(b)
        s._sectPr.append(pgBorders)

    @staticmethod
    def _field(run, instr):
        for tag, text in (("begin", None), (None, instr), ("separate", None), (None, "1"), ("end", None)):
            if tag:
                el = OxmlElement("w:fldChar"); el.set(qn("w:fldCharType"), tag); run._r.append(el)
            elif text == instr:
                el = OxmlElement("w:instrText"); el.set(qn("xml:space"), "preserve"); el.text = instr; run._r.append(el)
            else:
                el = OxmlElement("w:t"); el.text = text; run._r.append(el)

    def _page_numbers(self, s, fmt=None, start=None):
        pg = s._sectPr.find(qn("w:pgNumType"))
        if pg is None:
            pg = OxmlElement("w:pgNumType"); s._sectPr.append(pg)
        if fmt:
            pg.set(qn("w:fmt"), fmt)
        if start is not None:
            pg.set(qn("w:start"), str(start))

    def _header_footer(self, s, with_header=True, footer_style="full"):
        s.header.is_linked_to_previous = False
        s.footer.is_linked_to_previous = False
        hp = s.header.paragraphs[0]
        hp.text = ""
        if with_header:
            hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            r = hp.add_run(self.running_title); r.font.size = Pt(9.5); r.font.color.rgb = RED
            pPr = hp._p.get_or_add_pPr(); bdr = OxmlElement("w:pBdr"); b = OxmlElement("w:bottom")
            b.set(qn("w:val"), "thickThinSmallGap"); b.set(qn("w:sz"), "18"); b.set(qn("w:space"), "1"); b.set(qn("w:color"), "000000")
            bdr.append(b); pPr.append(bdr)
        fp = s.footer.paragraphs[0]
        fp.text = ""
        if footer_style == "none":
            return
        if footer_style == "center":
            fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
            self._field(fp.add_run(), "PAGE")
            return
        pPr = fp._p.get_or_add_pPr(); bdr = OxmlElement("w:pBdr"); t = OxmlElement("w:top")
        t.set(qn("w:val"), "single"); t.set(qn("w:sz"), "6"); t.set(qn("w:space"), "4"); t.set(qn("w:color"), "4472C4")
        bdr.append(t); pPr.append(bdr)
        tabs = OxmlElement("w:tabs")
        for pos, val in ((4800, "center"), (9600, "right")):
            tb = OxmlElement("w:tab"); tb.set(qn("w:val"), val); tb.set(qn("w:pos"), str(pos)); tabs.append(tb)
        pPr.append(tabs)
        for txt in ("RV College of Engineering", "\t" + YEAR, "\tPage No "):
            r = fp.add_run(txt); r.bold = True; r.font.size = Pt(10)
        r = fp.add_run(); r.bold = True; r.font.size = Pt(10)
        self._field(r, "PAGE")

    def new_section(self, numbering=None, start=None, header=True, footer="full"):
        s = self.doc.add_section(WD_SECTION.NEW_PAGE)
        self._page_setup(s)
        self._header_footer(s, header, footer)
        self._page_numbers(s, numbering, start)
        return s

    def first_section(self, header=False, footer="none"):
        self._header_footer(self.doc.sections[0], header, footer)

    # ------------------------------------------------------------ text
    def p(self, text, bold=False, italic=False, align="justify", size=None, indent=True, color=None, after=6, keep=False):
        para = self.doc.add_paragraph()
        para.alignment = {"justify": WD_ALIGN_PARAGRAPH.JUSTIFY, "center": WD_ALIGN_PARAGRAPH.CENTER,
                          "left": WD_ALIGN_PARAGRAPH.LEFT, "right": WD_ALIGN_PARAGRAPH.RIGHT}[align]
        if indent and align == "justify":
            para.paragraph_format.first_line_indent = Cm(1.0)
        para.paragraph_format.space_after = Pt(after)
        if keep:
            para.paragraph_format.keep_with_next = True
        self._rich(para, text, bold, italic, size, color)
        return para

    @staticmethod
    def _rich(para, text, bold=False, italic=False, size=None, color=None):
        # **bold** and `code` inline markup
        for tok in re.split(r"(\*\*[^*]+\*\*|`[^`]+`)", text):
            if not tok:
                continue
            if tok.startswith("**"):
                r = para.add_run(tok[2:-2]); r.bold = True
            elif tok.startswith("`"):
                r = para.add_run(tok[1:-1]); r.font.name = "Consolas"; r.font.size = Pt(10)
                r._element.rPr.rFonts.set(qn("w:eastAsia"), "Consolas")
            else:
                r = para.add_run(tok); r.bold = bold
            r.italic = italic or r.italic
            if size:
                r.font.size = Pt(size)
            if color:
                r.font.color.rgb = color

    def bullets(self, items, style="List Bullet"):
        for it in items:
            para = self.doc.add_paragraph(style=style)
            para.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            para.paragraph_format.space_after = Pt(3)
            self._rich(para, it)

    def numbered(self, items):
        self.bullets(items, "List Number")

    def chapter(self, no, title, new_page=True):
        if new_page and self.headings:
            self.page_break()
        para = self.doc.add_paragraph()
        r = para.add_run(f"CHAPTER {no}"); r.bold = True; r.font.size = Pt(16)
        h = self.doc.add_heading(title, level=1)
        h.alignment = WD_ALIGN_PARAGRAPH.CENTER
        self.headings.append((1, f"{no}. {title}", f"CHAPTER {no}"))

    def plain_heading(self, title, new_page=True, underline=True):
        if new_page:
            self.page_break()
        para = self.doc.add_paragraph(); para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = para.add_run(title); r.bold = True; r.underline = underline; r.font.size = Pt(16)
        para.paragraph_format.space_after = Pt(12)
        return para

    def h2(self, text):
        self.doc.add_heading(text, level=2)
        self.headings.append((2, text, text))

    def h3(self, text):
        self.doc.add_heading(text, level=3)

    def page_break(self):
        self.doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

    # ------------------------------------------------------------ figures & tables
    def figure(self, path, caption, width_cm=16.5, max_height_cm=21):
        from PIL import Image
        path = _optimised(path)
        w, h = Image.open(path).size
        width = width_cm
        if h / w * width > max_height_cm:
            width = max_height_cm * w / h
        para = self.doc.add_paragraph(); para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        para.paragraph_format.keep_with_next = True
        para.add_run().add_picture(path, width=Cm(width))
        self.fig_no += 1
        cap = self.doc.add_paragraph(); cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = cap.add_run(f"Figure {self.fig_no}: {caption}"); r.italic = True; r.font.size = Pt(10); r.font.color.rgb = BLUE
        self.figures.append((self.fig_no, caption))
        return self.fig_no

    def table(self, header, rows, widths=None, caption=None, size=10, header_fill="D9E2F3"):
        if caption:
            self.tab_no += 1
            cp = self.doc.add_paragraph(); cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
            cp.paragraph_format.keep_with_next = True
            r = cp.add_run(f"Table {self.tab_no}: {caption}"); r.italic = True; r.font.size = Pt(10); r.font.color.rgb = BLUE
            self.tables.append((self.tab_no, caption))
        t = self.doc.add_table(rows=1, cols=len(header))
        t.style = "Table Grid"
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        for i, htxt in enumerate(header):
            c = t.rows[0].cells[i]
            c.text = ""
            run = c.paragraphs[0].add_run(str(htxt)); run.bold = True; run.font.size = Pt(size)
            self._shade(c, header_fill)
        for row in rows:
            cells = t.add_row().cells
            for i, val in enumerate(row):
                cells[i].text = ""
                self._rich(cells[i].paragraphs[0], str(val), size=size)
        if widths:
            self._widths(t, widths)
        # repeat header row on page breaks
        trPr = t.rows[0]._tr.get_or_add_trPr(); th = OxmlElement("w:tblHeader"); th.set(qn("w:val"), "true"); trPr.append(th)
        self.doc.add_paragraph().paragraph_format.space_after = Pt(2)
        return t

    @staticmethod
    def _widths(t, widths):
        t.autofit = False
        tblPr = t._tbl.tblPr
        lay = OxmlElement("w:tblLayout"); lay.set(qn("w:type"), "fixed"); tblPr.append(lay)
        for i, w in enumerate(widths):
            t.columns[i].width = Cm(w)
            for cell in t.columns[i].cells:
                cell.width = Cm(w)

    @staticmethod
    def _shade(cell, fill):
        tcPr = cell._tc.get_or_add_tcPr(); sh = OxmlElement("w:shd")
        sh.set(qn("w:val"), "clear"); sh.set(qn("w:color"), "auto"); sh.set(qn("w:fill"), fill); tcPr.append(sh)

    def code(self, text, size=8.5):
        t = self.doc.add_table(rows=1, cols=1); t.style = "Table Grid"
        c = t.rows[0].cells[0]; self._shade(c, "F2F2F2"); c.text = ""
        para = c.paragraphs[0]
        lines = text.rstrip("\n").split("\n")
        for i, line in enumerate(lines):
            r = para.add_run(line); r.font.name = "Consolas"; r.font.size = Pt(size)
            r._element.rPr.rFonts.set(qn("w:eastAsia"), "Consolas")
            if i < len(lines) - 1:
                r.add_break()
        self.doc.add_paragraph().paragraph_format.space_after = Pt(2)

    # ------------------------------------------------------------ front matter
    def cover(self, subtitle="Mini - Project Report", component=None):
        d = self.doc
        for txt, size, bold in (("RV COLLEGE OF ENGINEERING®, BENGALURU-560059", 16, False),
                                ("(Autonomous Institution Affiliated to VTU, Belagavi)", 15, False)):
            self.p(txt, align="center", size=size, bold=bold, after=4)
        self.p("", after=4)
        self.p("DEPARTMENT OF COMPUTER SCIENCE AND ENGINEERING", align="center", bold=True, size=14, after=10)
        para = d.add_paragraph(); para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        para.add_run().add_picture(fig("rvce_logo.png"), width=Cm(3.6))
        self.p("", after=6)
        self.p("MediTrace: Medicine Provenance and Redistribution System with Blockchain Verification", align="center", bold=True, size=16, after=4)
        self.p(subtitle, align="center", bold=True, italic=True, size=13, after=4)
        if component:
            self.p(component, align="center", italic=True, size=12, after=4)
        self.p("", after=8)
        self.p("Submitted by", align="center", bold=True, italic=True, size=12, after=8)
        for name, usn in TEAM:
            para = d.add_paragraph(); para.alignment = WD_ALIGN_PARAGRAPH.CENTER
            para.paragraph_format.space_after = Pt(2)
            r = para.add_run(f"{name:<22}"); r.bold = True; r.font.color.rgb = GOLD
            r = para.add_run("          " + usn); r.bold = True; r.font.color.rgb = GOLD
        self.p("", after=10)
        self.p("in partial fulfillment for the requirement of 3rd Semester", align="center", bold=True, italic=True, after=6)
        self.p("DATABASE MANAGEMENT SYSTEMS (CD252IA)", align="center", bold=True, italic=True, after=10)
        self.p("Under the Guidance of", align="center", bold=True, after=8)
        for line in (GUIDE, "COMPUTER SCIENCE ENGINEERING", "R.V. COLLEGE OF ENGINEERING"):
            self.p(line, align="center", bold=True, color=GOLD, after=1)
        self.p("", after=14)
        self.p(f"Academic Year {YEAR}", align="center", bold=True, after=0)

    def certificate(self):
        self.page_break()
        self.p("RV COLLEGE OF ENGINEERING®, BENGALURU 560059 (Autonomous Institution Affiliated to VTU, Belagavi)", align="center", bold=True, after=8)
        self.p("DEPARTMENT OF COMPUTER SCIENCE AND ENGINEERING", align="center", bold=True, size=14, after=8)
        para = self.doc.add_paragraph(); para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        para.add_run().add_picture(fig("rvce_logo.png"), width=Cm(3.3))
        self.p("CERTIFICATE", align="center", bold=True, size=14, after=8)
        names = " and ".join(f"{n.title()} ({u})" for n, u in TEAM)
        self.p(f"Certified that the project work titled **‘{TITLE}’** is carried out by {names} who are bonafide students "
               "of R. V. College of Engineering, Bengaluru, in partial fulfillment of the curriculum requirement of 3rd Semester "
               f"**Database Management Systems (CD252IA)** Laboratory Mini Project during the academic year **{YEAR}**. It is certified "
               "that all corrections/suggestions indicated for the internal Assessment have been incorporated in the report. The report "
               "has been approved as it satisfies the academic requirements in all respect laboratory mini-project work prescribed by the "
               "institution.", indent=False)
        for _ in range(4):
            self.p("", after=4)
        t = self.doc.add_table(rows=3, cols=2)
        for i, (a, b) in enumerate((("Signature of Faculty In-charge", "Head of the Department"),
                                    ("Dr. Sneha M", "Dr. Shanta Rangaswamy"), ("Dept. of CSE, RVCE", "Dept. of CSE, RVCE"))):
            for j, txt in enumerate((a, b)):
                c = t.rows[i].cells[j]; c.text = ""; para = c.paragraphs[0]; para.alignment = WD_ALIGN_PARAGRAPH.CENTER
                r = para.add_run(txt); r.bold = True
        for _ in range(3):
            self.p("", after=4)
        para = self.p("External Examination", align="center", bold=True, after=8)
        para.runs[0].underline = True
        t = self.doc.add_table(rows=3, cols=2)
        for i, (a, b) in enumerate((("Name of Examiners", "Signature with date"), ("1", ""), ("2", ""))):
            for j, txt in enumerate((a, b)):
                c = t.rows[i].cells[j]; c.text = ""; r = c.paragraphs[0].add_run(txt); r.bold = True
                c.paragraphs[0].paragraph_format.space_after = Pt(18)

    def acknowledgement(self):
        self.plain_heading("Acknowledgement", new_page=False)
        for txt in (
            "Any achievement, be it scholastic or otherwise does not depend solely on the individual efforts but on the guidance, "
            "encouragement and cooperation of intellectuals, elders and friends. A number of personalities, in their own capacities "
            "have helped us in carrying out this project work. We would like to take this opportunity to thank them all.",
            "We deeply express our sincere gratitude to our guide **Dr. Sneha M, Associate Professor**, Department of CSE, RVCE, "
            "Bengaluru, for her able guidance, regular source of encouragement and assistance throughout this project.",
            "We would like to thank **Dr. Shanta Rangaswamy, Head of Department**, Computer Science & Engineering, R.V.C.E, Bengaluru, "
            "for her valuable suggestions and expert advice.",
            "First and foremost, we would like to thank **Dr. Subramanya. K. N, Principal**, R.V.C.E, Bengaluru, for his moral support "
            "towards completing our project work.",
            "We thank our Parents, and all the Faculty members of Department of Computer Science & Engineering for their constant "
            "support and encouragement.",
            "Last, but not the least, we would like to thank our peers and friends who provided us with valuable suggestions to "
            "improve our project."):
            self.p(txt, indent=False)

    def toc(self, entries=None, figures=False):
        """Static table of contents. entries: [(level, text, page)]"""
        self.plain_heading("Table of Contents" if not figures else "List of Figures")
        if figures:
            rows = entries or []
            self.table(["Figure No", "Figure Name", "Page No."], rows, widths=[2.2, 11.8, 2.4], size=11, header_fill="FFFFFF")
            return
        t = self.doc.add_table(rows=0, cols=2)
        for level, text, page in (entries or []):
            cells = t.add_row().cells
            p0 = cells[0].paragraphs[0]; p0.paragraph_format.space_after = Pt(1)
            if level == 2:
                p0.paragraph_format.left_indent = Cm(1.0)
            r = p0.add_run(text); r.font.size = Pt(12 if level < 2 else 11); r.bold = level == 0
            p1 = cells[1].paragraphs[0]; p1.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            r = p1.add_run(str(page)); r.font.size = Pt(11)
        if entries:
            self._widths(t, [14.5, 2.0])

    def save(self, path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.doc.save(path)


def _optimised(path, max_w=1900):
    """Downscales large images (and stores UI screenshots as JPEG) so documents stay small."""
    from PIL import Image
    cache = os.path.join(HERE, ".cache"); os.makedirs(cache, exist_ok=True)
    im = Image.open(path)
    screenshot = os.sep + "screens" + os.sep in path
    if im.width <= max_w and not screenshot:
        return path
    out = os.path.join(cache, os.path.basename(os.path.dirname(path)) + "_" + os.path.splitext(os.path.basename(path))[0] + (".jpg" if screenshot else ".png"))
    if not os.path.exists(out) or os.path.getmtime(out) < os.path.getmtime(path):
        if im.width > max_w:
            im = im.resize((max_w, round(im.height * max_w / im.width)), Image.LANCZOS)
        if screenshot:
            im.convert("RGB").save(out, quality=85, optimize=True)
        else:
            im.save(out, optimize=True)
    return out


def to_pdf(docx_path):
    import subprocess
    outdir = os.path.dirname(docx_path)
    subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", outdir, docx_path],
                   check=True, capture_output=True, timeout=240)
    return docx_path[:-5] + ".pdf"


def find_pages(pdf_path, needles):
    """Physical (1-based) page on which each needle first appears, searching from the end of front matter."""
    import subprocess
    text = subprocess.run(["pdftotext", "-layout", pdf_path, "-"], capture_output=True, text=True).stdout
    pages = text.split("\f")
    out = {}
    for key, needle, start in needles:
        norm = re.sub(r"\s+", " ", needle).strip()
        for i in range(start, len(pages)):
            if norm in re.sub(r"\s+", " ", pages[i]):
                out[key] = i + 1
                break
    return out, len(pages)
