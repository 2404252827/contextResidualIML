from __future__ import annotations
import re
from pathlib import Path
from typing import Iterable
from lxml import etree
from latex2mathml.converter import convert
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ARTICLE_DIR = Path(r"C:\Users\86157\Desktop\NCU作业\论文\文章")
FIG_DIR = Path(r"C:\Users\86157\Desktop\NCU作业\论文\图片\png")


def parse_bib(path: Path) -> dict[str, dict]:
    text = path.read_text(encoding="utf-8")
    entries: dict[str, dict] = {}
    for m in re.finditer(r"@(\w+)\{([^,]+),\s*\n(.*?)\n\}", text, re.S):
        etype, key, body = m.group(1).lower(), m.group(2).strip(), m.group(3)
        fields: dict[str, str] = {"_type": etype}
        for line in body.splitlines():
            fm = re.match(r"\s*(\w+)\s*=\s*\{(.*)\},?\s*$", line)
            if fm:
                fields[fm.group(1)] = fm.group(2).strip()
        entries[key] = fields
    return entries


def _clean_braces(s: str) -> str:
    s = s.replace("{", "").replace("}", "")
    s = re.sub(r"\s+", " ", s).strip()
    return s


def format_reference(key: str, fields: dict) -> str:
    authors = _clean_braces(fields.get("author", "Anonymous"))
    names = [a.strip() for a in authors.split(" and ") if a.strip()]
    if len(names) > 6:
        authors = ", ".join(names[:6]) + ", et al."
    else:
        authors = ", ".join(names)
    title = _clean_braces(fields.get("title", "")).rstrip(". ")
    venue = _clean_braces(fields.get("journal") or fields.get("booktitle") or "")
    year = _clean_braces(fields.get("year", ""))
    volume = _clean_braces(fields.get("volume", ""))
    number = _clean_braces(fields.get("number", ""))
    pages = _clean_braces(fields.get("pages", "")).replace("--", "–")
    doi = _clean_braces(fields.get("doi", ""))
    note = _clean_braces(fields.get("note", ""))

    author_part = authors if authors.endswith(".") else authors + "."
    parts = [f"{author_part} {title}."]
    if venue:
        parts.append(f"{venue}, {year}" if year else venue)
    elif year:
        parts.append(str(year))
    tail = []
    if volume:
        tail.append(volume + (f"({number})" if number else ""))
    if pages:
        tail.append(pages)
    if tail:
        parts[-1] = parts[-1] + ", " + ", ".join(tail)
    out = " ".join(parts).rstrip(".") + "."
    if doi:
        out += f" https://doi.org/{doi}"
    elif "arXiv" in note:
        out += f" {note}"
    return out


def build_citation_map(blocks: list[tuple]) -> tuple[dict[str, int], list[str]]:
    order: list[str] = []
    def scan(s: str):
        if not isinstance(s, str):
            return
        for m in re.finditer(r"\{c:([^}]+)\}", s):
            for k in [x.strip() for x in m.group(1).split(",") if x.strip()]:
                if k not in order:
                    order.append(k)
    for block in blocks:
        for item in block:
            if isinstance(item, str):
                scan(item)
            elif isinstance(item, (list, tuple)):
                for sub in item:
                    if isinstance(sub, str):
                        scan(sub)
                    elif isinstance(sub, (list, tuple)):
                        for s in sub:
                            scan(s)
    return {k: i + 1 for i, k in enumerate(order)}, order


def resolve_citations(text: str, cite_map: dict[str, int]) -> str:
    if not isinstance(text, str):
        return text
    def repl(m):
        keys = [k.strip() for k in m.group(1).split(",") if k.strip()]
        nums = sorted({cite_map[k] for k in keys if k in cite_map})
        return "[" + ", ".join(str(n) for n in nums) + "]" if nums else ""
    return re.sub(r"\{c:([^}]+)\}", repl, text)


OMML_XSL_PATH = Path(r"C:\Program Files\Microsoft Office\root\Office16\MML2OMML.XSL")
_OMML_XSL = None


def _omml_xsl():
    global _OMML_XSL
    if _OMML_XSL is None:
        if not OMML_XSL_PATH.exists():
            raise FileNotFoundError(f"MML2OMML.XSL not found: {OMML_XSL_PATH}")
        _OMML_XSL = etree.XSLT(etree.parse(str(OMML_XSL_PATH)))
    return _OMML_XSL


def latex_to_omml(latex: str):
    """Convert a LaTeX math string to a native Word OMML element."""
    mathml = convert(latex)
    transformed = _omml_xsl()(etree.fromstring(mathml.encode("utf-8")))
    root = transformed.getroot()
    if root is None:
        raise ValueError(f"Failed to convert LaTeX to OMML: {latex}")
    return root


def add_rich_text(paragraph, text: str, font_name: str, size: float | None = None,
                  bold=False, italic=False, color=None):
    """Add text to a paragraph, converting $...$ segments to inline OMML equations."""
    parts = re.split(r"(\$[^$]+\$)", str(text))
    for part in parts:
        if not part:
            continue
        if len(part) >= 2 and part.startswith("$") and part.endswith("$"):
            paragraph._p.append(latex_to_omml(part[1:-1]))
        else:
            run = paragraph.add_run(part)
            set_run_font(run, font_name, size, bold=bold, italic=italic, color=color)


def set_run_font(run, name: str, size: float | None = None, bold=None, italic=None, color=None):
    run.font.name = name
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), name)
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic
    if color is not None:
        run.font.color.rgb = RGBColor(*color)


def create_document(lang: str = "zh") -> Document:
    doc = Document()
    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(1.5)
    sec.bottom_margin = Cm(1.5)
    sec.left_margin = Cm(1.5)
    sec.right_margin = Cm(1.5)
    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    normal.font.size = Pt(10.5)
    normal.paragraph_format.line_spacing = 1.25
    normal.paragraph_format.space_after = Pt(4)
    return doc


def add_title(doc: Document, title: str, author: str = "", lang: str = "zh"):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(8)
    r = p.add_run(title)
    set_run_font(r, "Arial" if lang == "zh" else "Times New Roman", 16, bold=True, color=(0, 0, 0))
    if author:
        p2 = doc.add_paragraph()
        p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p2.paragraph_format.space_after = Pt(10)
        r2 = p2.add_run(author)
        set_run_font(r2, "宋体" if lang == "zh" else "Times New Roman", 10.5, color=(80, 80, 80))


def add_heading(doc: Document, text: str, level: int = 1, lang: str = "zh"):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10 if level == 1 else 6)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    size = {1: 14, 2: 12, 3: 11}.get(level, 11)
    r = p.add_run(text)
    set_run_font(r, "黑体" if lang == "zh" else "Arial", size, bold=True, color=(0, 0, 0))
    return p


def add_paragraph(doc: Document, text: str, lang: str = "zh", first_indent: bool = True,
                  size: float = 10.5, bold: bool = False, italic: bool = False,
                  align=WD_ALIGN_PARAGRAPH.JUSTIFY):
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.space_after = Pt(4)
    if first_indent:
        p.paragraph_format.first_line_indent = Cm(0.74 if lang == "zh" else 0.5)
    add_rich_text(p, text, "宋体" if lang == "zh" else "Times New Roman", size,
                  bold=bold, italic=italic)
    return p


def add_equation(doc: Document, latex: str):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(3)
    p.paragraph_format.space_after = Pt(5)
    p.paragraph_format.keep_together = True
    p._p.append(latex_to_omml(latex))
    return p


def add_figure(doc: Document, image_path: Path, caption: str, width_cm: float = 16.5, lang: str = "zh"):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.space_before = Pt(5)
    p.paragraph_format.space_after = Pt(2)
    run = p.add_run()
    run.add_picture(str(image_path), width=Cm(width_cm))
    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.space_after = Pt(7)
    add_rich_text(cap, caption, "宋体" if lang == "zh" else "Times New Roman", 9, italic=False, color=(40, 40, 40))


def _shade_cell(cell, fill: str):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill)
    tcPr.append(shd)


def add_table(doc: Document, caption: str, headers: list[str], rows: list[list[str]],
              font_size: float = 8.5, lang: str = "zh", widths_cm: list[float] | None = None):
    if caption:
        cap = doc.add_paragraph()
        cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cap.paragraph_format.keep_with_next = True
        cap.paragraph_format.space_before = Pt(5)
        cap.paragraph_format.space_after = Pt(2)
        add_rich_text(cap, caption, "宋体" if lang == "zh" else "Times New Roman", 9, bold=False, color=(40, 40, 40))
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = True
    hdr = table.rows[0].cells
    for i, h in enumerate(headers):
        hdr[i].text = ""
        p = hdr[i].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        add_rich_text(p, str(h), "宋体" if lang == "zh" else "Times New Roman", font_size, bold=True)
        _shade_cell(hdr[i], "D9E2F3")
    for row in rows:
        cells = table.add_row().cells
        for i, val in enumerate(row):
            cells[i].text = ""
            p = cells[i].paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if i > 0 else WD_ALIGN_PARAGRAPH.LEFT
            add_rich_text(p, str(val), "宋体" if lang == "zh" else "Times New Roman", font_size, bold=False)
    if widths_cm:
        for row in table.rows:
            for i, w in enumerate(widths_cm):
                row.cells[i].width = Cm(w)
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(3)
    return table


def add_keywords(doc: Document, text: str, lang: str = "zh"):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(3)
    p.paragraph_format.space_after = Pt(8)
    r = p.add_run(text)
    set_run_font(r, "宋体" if lang == "zh" else "Times New Roman", 10, bold=False)
    return p


def add_references(doc: Document, keys: list[str], entries: dict[str, dict], lang: str = "zh"):
    add_heading(doc, "参考文献" if lang == "zh" else "References", 1, lang)
    for i, k in enumerate(keys, 1):
        text = f"[{i}] {format_reference(k, entries[k])}"
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Cm(0.75)
        p.paragraph_format.first_line_indent = Cm(-0.75)
        p.paragraph_format.space_after = Pt(2)
        r = p.add_run(text)
        set_run_font(r, "宋体" if lang == "zh" else "Times New Roman", 8.8)


def build_document(blocks: list[tuple], out_path: Path, entries: dict[str, dict], lang: str = "zh"):
    cite_map, cited_order = build_citation_map(blocks)
    # include any uncited bibliography entries at the end
    all_order = list(cited_order)
    for k in entries:
        if k not in all_order:
            all_order.append(k)
    doc = create_document(lang)
    for block in blocks:
        kind = block[0]
        if kind == "title":
            add_title(doc, resolve_citations(block[1], cite_map), resolve_citations(block[2] if len(block) > 2 else "", cite_map), lang)
        elif kind == "h1":
            add_heading(doc, resolve_citations(block[1], cite_map), 1, lang)
        elif kind == "h2":
            add_heading(doc, resolve_citations(block[1], cite_map), 2, lang)
        elif kind == "h3":
            add_heading(doc, resolve_citations(block[1], cite_map), 3, lang)
        elif kind == "p":
            add_paragraph(doc, resolve_citations(block[1], cite_map), lang=lang)
        elif kind == "eq":
            add_equation(doc, block[1])
        elif kind == "keywords":
            add_keywords(doc, resolve_citations(block[1], cite_map), lang=lang)
        elif kind == "figure":
            img = FIG_DIR / block[1]
            add_figure(doc, img, resolve_citations(block[2], cite_map), lang=lang)
        elif kind == "table":
            _, caption, headers, rows = block[:4]
            font_size = block[4] if len(block) > 4 else 8.5
            widths = block[5] if len(block) > 5 else None
            add_table(doc, resolve_citations(caption, cite_map),
                      [resolve_citations(h, cite_map) for h in headers],
                      [[resolve_citations(c, cite_map) for c in row] for row in rows],
                      font_size=font_size, lang=lang, widths_cm=widths)
        elif kind == "refs":
            add_references(doc, all_order, entries, lang)
        else:
            raise ValueError(f"unknown block {kind}")
    doc.save(str(out_path))
    return cite_map, all_order
