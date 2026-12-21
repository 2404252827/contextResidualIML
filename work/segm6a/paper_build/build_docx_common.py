from __future__ import annotations
import re
from collections import defaultdict
from pathlib import Path
from string import ascii_lowercase
from typing import Iterable
from lxml import etree
from latex2mathml.converter import convert
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

PAPER_DIR = Path(r"C:\Users\86157\Desktop\NCU作业\论文")
REQUIRED_UPLOAD_DIR = PAPER_DIR / "投稿_CBC" / "Required_Upload"
FIG_DIR = PAPER_DIR / "图片" / "png"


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


def _author_names(fields: dict) -> list[str]:
    authors = _clean_braces(fields.get("author", "Anonymous"))
    return [a.strip() for a in authors.split(" and ") if a.strip()]


def _surname(name: str) -> str:
    if "," in name:
        return name.split(",", 1)[0].strip()
    parts = name.split()
    return parts[-1] if parts else name


def _citation_identity(fields: dict) -> tuple[str, str, str]:
    names = _author_names(fields)
    surnames = [_surname(n) for n in names] or ["Anonymous"]
    if len(surnames) == 1:
        author_label = surnames[0]
    elif len(surnames) == 2:
        author_label = f"{surnames[0]} and {surnames[1]}"
    else:
        author_label = f"{surnames[0]} et al."
    year = _clean_braces(fields.get("year", "n.d."))
    return surnames[0], year, author_label


def build_citation_labels(entries: dict[str, dict]) -> dict[str, str]:
    grouped: dict[tuple[str, str], list[tuple[str, str]]] = defaultdict(list)
    for key, fields in entries.items():
        surname, year, author_label = _citation_identity(fields)
        grouped[(surname.casefold(), year)].append((key, author_label))
    labels: dict[str, str] = {}
    for (_, year), items in grouped.items():
        ordered = sorted(items, key=lambda item: _clean_braces(entries[item[0]].get("title", "")).casefold())
        multiple = len(ordered) > 1
        for idx, (key, author_label) in enumerate(ordered):
            suffix = ascii_lowercase[idx] if multiple else ""
            labels[key] = f"{author_label}{suffix}, {year}"
    return labels


def reference_sort_key(key: str, entries: dict[str, dict]) -> tuple[str, str, str, str]:
    fields = entries[key]
    surname, year, _ = _citation_identity(fields)
    title = _clean_braces(fields.get("title", ""))
    labels = build_citation_labels(entries)
    return (surname.casefold(), year, labels[key].casefold(), title.casefold())


def _format_author_for_reference(name: str) -> str:
    name = name.strip()
    if "," in name:
        surname, initials = name.split(",", 1)
        return f"{surname.strip()}, {initials.strip()}"
    parts = name.split()
    if len(parts) <= 1:
        return name
    initials = " ".join(parts[:-1])
    return f"{parts[-1]}, {initials}"


def format_reference_author_year(key: str, fields: dict) -> str:
    names = _author_names(fields)
    formatted_names = [_format_author_for_reference(n) for n in names]
    if len(formatted_names) > 6:
        authors = ", ".join(formatted_names[:6]) + ", et al."
    else:
        authors = ", ".join(formatted_names)
    year = _clean_braces(fields.get("year", "n.d."))
    title = _clean_braces(fields.get("title", "")).rstrip(". ")
    venue = _clean_braces(fields.get("journal") or fields.get("booktitle") or "")
    volume = _clean_braces(fields.get("volume", ""))
    number = _clean_braces(fields.get("number", ""))
    pages = _clean_braces(fields.get("pages", "")).replace("--", "–")
    doi = _clean_braces(fields.get("doi", ""))
    url = _clean_braces(fields.get("url", ""))
    note = _clean_braces(fields.get("note", ""))

    out = f"{authors}, {year}." if authors else f"{year}."
    if title:
        out += f" {title}."
    if venue:
        venue_part = venue
        if volume:
            venue_part += f", {volume}" + (f"({number})" if number else "")
        if pages:
            venue_part += f", {pages}"
        out += f" {venue_part}."
    if doi:
        out += f" https://doi.org/{doi}"
    elif url:
        out += f" {url}"
    elif note and ("arXiv" in note or "preprint" in note.lower()):
        out += f" {note}"
    return out.strip()


def format_reference(key: str, fields: dict, style: str = "numeric") -> str:
    if style == "author-year":
        return format_reference_author_year(key, fields)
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


def build_citation_map(blocks: list[tuple], entries: dict[str, dict] | None = None,
                       citation_style: str = "numeric") -> tuple[dict[str, int | str], list[str]]:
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
    if citation_style == "numeric":
        return {k: i + 1 for i, k in enumerate(order)}, order
    if citation_style != "author-year":
        raise ValueError(f"unsupported citation style: {citation_style}")
    if entries is None:
        raise ValueError("entries are required for author-year citations")
    labels = build_citation_labels(entries)
    missing = [k for k in order if k not in labels]
    if missing:
        raise KeyError(f"citation keys missing from bibliography: {missing}")
    return {k: labels[k] for k in order}, order


def resolve_citations(text: str, cite_map: dict[str, int | str],
                      citation_style: str = "numeric") -> str:
    if not isinstance(text, str):
        return text
    def repl(m):
        keys = [k.strip() for k in m.group(1).split(",") if k.strip()]
        if citation_style == "numeric":
            nums = sorted({cite_map[k] for k in keys if k in cite_map})
            return "[" + ", ".join(str(n) for n in nums) + "]" if nums else ""
        labels = sorted({str(cite_map[k]) for k in keys if k in cite_map}, key=str.casefold)
        return "(" + "; ".join(labels) + ")" if labels else ""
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


def add_marked_text(paragraph, text: str, font_name: str, size: float | None = None,
                    bold=None, italic=None, color=None):
    """Add text with ^{...} superscript segments and newline breaks."""
    for token in re.split(r"(\^\{[^}]+\}|\n)", str(text)):
        if not token:
            continue
        if token == "\n":
            paragraph.add_run().add_break()
            continue
        is_superscript = token.startswith("^{") and token.endswith("}")
        content = token[2:-1] if is_superscript else token
        run = paragraph.add_run(content)
        set_run_font(run, font_name, size, bold=bold, italic=italic, color=color)
        if is_superscript:
            run.font.superscript = True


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
        add_marked_text(p2, author, "宋体" if lang == "zh" else "Times New Roman", 10.5, color=(80, 80, 80))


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


def add_equation(doc: Document, latex: str, number: str | None = None):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(3)
    p.paragraph_format.space_after = Pt(5)
    p.paragraph_format.keep_together = True
    p._p.append(latex_to_omml(latex))
    if number is not None:
        r = p.add_run(f"    ({number})")
        set_run_font(r, "Times New Roman", 10.5)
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


def _set_cell_border(cell, top=None, bottom=None, left="nil", right="nil"):
    """Set table-cell borders; used for a clean horizontal-rule table without shading."""
    tcPr = cell._tc.get_or_add_tcPr()
    tcBorders = tcPr.first_child_found_in("w:tcBorders")
    if tcBorders is None:
        tcBorders = OxmlElement("w:tcBorders")
        tcPr.append(tcBorders)
    for edge, value in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        tag = f"w:{edge}"
        element = tcBorders.find(qn(tag))
        if element is None:
            element = OxmlElement(tag)
            tcBorders.append(element)
        if value in (None, "nil"):
            element.set(qn("w:val"), "nil")
        else:
            element.set(qn("w:val"), "single")
            element.set(qn("w:sz"), "6")
            element.set(qn("w:color"), "000000")


def _shade_cell(cell, fill: str):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill)
    tcPr.append(shd)


def split_table_caption(caption: str) -> tuple[str, str | None]:
    """Split a table caption into a short title and notes placed below the table."""
    m = re.match(r"^(Table\s+(?:[A-Z]\.)?\d+\.)\s*(.*)$", caption, re.S)
    if not m:
        return caption, None
    label, rest = m.group(1), m.group(2).strip()
    parts = re.split(r"(?<=\.)\s+", rest, maxsplit=1)
    if len(parts) == 1:
        return f"{label} {parts[0]}".strip(), None
    return f"{label} {parts[0]}".strip(), parts[1].strip()


def add_table(doc: Document, caption: str, headers: list[str], rows: list[list[str]],
              font_size: float = 8.5, lang: str = "zh", widths_cm: list[float] | None = None):
    table_title, table_notes = split_table_caption(caption) if caption else ("", None)
    if table_title:
        cap = doc.add_paragraph()
        cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cap.paragraph_format.keep_with_next = True
        cap.paragraph_format.space_before = Pt(5)
        cap.paragraph_format.space_after = Pt(2)
        add_rich_text(cap, table_title, "宋体" if lang == "zh" else "Times New Roman", 9, bold=False, color=(40, 40, 40))
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = None
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = True
    hdr = table.rows[0].cells
    for i, h in enumerate(headers):
        hdr[i].text = ""
        p = hdr[i].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        add_rich_text(p, str(h), "宋体" if lang == "zh" else "Times New Roman", font_size, bold=True)
        _set_cell_border(hdr[i], top="single", bottom="single", left="nil", right="nil")
    for row in rows:
        cells = table.add_row().cells
        for i, val in enumerate(row):
            cells[i].text = ""
            p = cells[i].paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if i > 0 else WD_ALIGN_PARAGRAPH.LEFT
            add_rich_text(p, str(val), "宋体" if lang == "zh" else "Times New Roman", font_size, bold=False)
    for ri, row in enumerate(table.rows):
        for cell in row.cells:
            top = "single" if ri == 0 else None
            bottom = "single" if ri == 0 or ri == len(table.rows) - 1 else None
            _set_cell_border(cell, top=top, bottom=bottom, left="nil", right="nil")
    if widths_cm:
        for row in table.rows:
            for i, w in enumerate(widths_cm):
                row.cells[i].width = Cm(w)
    if table_notes:
        note = doc.add_paragraph()
        note.alignment = WD_ALIGN_PARAGRAPH.LEFT
        note.paragraph_format.space_before = Pt(2)
        note.paragraph_format.space_after = Pt(5)
        add_rich_text(note, table_notes, "宋体" if lang == "zh" else "Times New Roman", 8, italic=True, color=(55, 55, 55))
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


def add_references(doc: Document, keys: list[str], entries: dict[str, dict], lang: str = "zh",
                   citation_style: str = "numeric"):
    add_heading(doc, "参考文献" if lang == "zh" else "References", 1, lang)
    for i, k in enumerate(keys, 1):
        ref_text = format_reference(k, entries[k], style=citation_style)
        text = f"[{i}] {ref_text}" if citation_style == "numeric" else ref_text
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Cm(0.75)
        p.paragraph_format.first_line_indent = Cm(-0.75)
        p.paragraph_format.space_after = Pt(2)
        r = p.add_run(text)
        set_run_font(r, "宋体" if lang == "zh" else "Times New Roman", 8.8)


def build_document(blocks: list[tuple], out_path: Path, entries: dict[str, dict], lang: str = "zh",
                   citation_style: str = "numeric"):
    cite_map, cited_order = build_citation_map(blocks, entries=entries, citation_style=citation_style)
    if citation_style == "author-year":
        all_order = sorted(entries, key=lambda k: reference_sort_key(k, entries))
    else:
        # include any uncited bibliography entries at the end
        all_order = list(cited_order)
        for k in entries:
            if k not in all_order:
                all_order.append(k)
    doc = create_document(lang)
    for block in blocks:
        kind = block[0]
        if kind == "title":
            add_title(doc, resolve_citations(block[1], cite_map, citation_style), resolve_citations(block[2] if len(block) > 2 else "", cite_map, citation_style), lang)
        elif kind == "h1":
            add_heading(doc, resolve_citations(block[1], cite_map, citation_style), 1, lang)
        elif kind == "h2":
            add_heading(doc, resolve_citations(block[1], cite_map, citation_style), 2, lang)
        elif kind == "h3":
            add_heading(doc, resolve_citations(block[1], cite_map, citation_style), 3, lang)
        elif kind == "p":
            add_paragraph(doc, resolve_citations(block[1], cite_map, citation_style), lang=lang)
        elif kind == "eq":
            add_equation(doc, block[1], block[2] if len(block) > 2 else None)
        elif kind == "keywords":
            add_keywords(doc, resolve_citations(block[1], cite_map, citation_style), lang=lang)
        elif kind == "figure":
            img = FIG_DIR / block[1]
            add_figure(doc, img, resolve_citations(block[2], cite_map, citation_style), lang=lang)
        elif kind == "table":
            _, caption, headers, rows = block[:4]
            font_size = block[4] if len(block) > 4 else 8.5
            widths = block[5] if len(block) > 5 else None
            add_table(doc, resolve_citations(caption, cite_map, citation_style),
                      [resolve_citations(h, cite_map, citation_style) for h in headers],
                      [[resolve_citations(c, cite_map, citation_style) for c in row] for row in rows],
                      font_size=font_size, lang=lang, widths_cm=widths)
        elif kind == "refs":
            add_references(doc, all_order, entries, lang, citation_style=citation_style)
        else:
            raise ValueError(f"unknown block {kind}")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_path))
    return cite_map, all_order
