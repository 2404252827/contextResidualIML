from __future__ import annotations

import argparse
import re
import subprocess
import sys
import zipfile
from pathlib import Path

from docx import Document
from PIL import Image

HERE = Path(__file__).resolve().parent
DEFAULT_PACKAGE = Path(r"C:\Users\86157\Desktop\NCU作业\论文\投稿_CBC")


def cell_text(table, row, col):
    return table.rows[row].cells[col].text.strip()


def check_docx_xml(path: Path):
    with zipfile.ZipFile(path) as z:
        xml = z.read("word/document.xml").decode("utf-8")
    return xml


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--package-dir", default=str(DEFAULT_PACKAGE))
    args = ap.parse_args()
    pkg = Path(args.package_dir)
    errors: list[str] = []

    def check(cond, msg):
        if not cond:
            errors.append(msg)

    required = [
        "README.md",
        "Submission_File_Manifest.md",
        "01_Manuscript/Manuscript_CBC.docx",
        "02_Title_Page/Title_Page_CBC.docx",
        "03_Cover_Letter/Cover_Letter_CBC.docx",
        "04_Highlights/Highlights_CBC.docx",
        "05_Declarations/Declarations_CBC.docx",
        "06_Figures/Figure_Captions_CBC.docx",
        "Graphical_Abstract/Graphical_Abstract_CBC.pdf",
        "Graphical_Abstract/Graphical_Abstract_CBC.png",
        "07_Supplementary/Supplementary_Materials_CBC.docx",
        "07_Supplementary/Figure_S1.pdf",
        "07_Supplementary/Figure_S1.png",
        "07_Supplementary/robustness_metrics.csv",
        "08_Checklists/Submission_Checklist.md",
        "08_Checklists/Author_and_Reviewer_Info.md",
        "08_Checklists/Placeholders_to_Complete.md",
        "08_Checklists/Data_Availability_Statement_CBC.md",
    ]
    for rel in required:
        check((pkg / rel).exists(), f"missing required file: {rel}")

    # No duplicate document preview PDFs or legacy long-form figure names.
    for rel in [
        "01_Manuscript/Manuscript_CBC.pdf",
        "02_Title_Page/Title_Page_CBC.pdf",
        "03_Cover_Letter/Cover_Letter_CBC.pdf",
        "04_Highlights/Highlights_CBC.pdf",
        "05_Declarations/Declarations_CBC.pdf",
        "07_Supplementary/Supplementary_Materials_CBC.pdf",
    ]:
        check(not (pkg / rel).exists(), f"duplicate preview PDF remains: {rel}")
    for p in (pkg / "06_Figures").glob("*"):
        check(not any(legacy in p.name for legacy in ["architecture", "main_performance", "ablation", "coverage_calibration", "external_validation"]),
              f"legacy figure filename remains: {p.name}")

    # Manuscript structural check.
    manuscript = pkg / "01_Manuscript" / "Manuscript_CBC.docx"
    if manuscript.exists():
        proc = subprocess.run(
            [sys.executable, "-X", "utf8", "-B", str(HERE / "check_english_docx.py"), "--docx", str(manuscript)],
            capture_output=True, text=True, encoding="utf-8",
        )
        check(proc.returncode == 0, "manuscript checker failed: " + (proc.stdout + proc.stderr).strip())

    # Title page requirements.
    title_path = pkg / "02_Title_Page" / "Title_Page_CBC.docx"
    if title_path.exists():
        title_doc = Document(title_path)
        title_text = "\n".join(p.text for p in title_doc.paragraphs)
        for s in ["ContextResidualMIL", "Xiang Li", "Derong Xu", "ncu_lixiang@163.com", "0009-0007-5283-0857", "999 Xuefu Avenue", "330031", "Corresponding author", "E-mail: [to be completed]"]:
            check(s in title_text, f"title page missing: {s}")
        author_par = next((p for p in title_doc.paragraphs if "Xiang Li" in p.text and "Derong Xu" in p.text), None)
        check(author_par is not None, "title page author line missing")
        if author_par is not None:
            sup = [r.text for r in author_par.runs if r.font.superscript]
            check(any("a" in x for x in sup) and any("*" in x for x in sup), "title page author superscripts missing")
        keywords = next((p.text for p in title_doc.paragraphs if p.text.startswith("nanopore direct RNA sequencing;")), "")
        check(len([x for x in keywords.split(";") if x.strip()]) == 7, "title page keyword count is not 7")

    # Highlights: 3-5 bullets and each <=85 characters.
    highlights_path = pkg / "04_Highlights" / "Highlights_CBC.docx"
    if highlights_path.exists():
        hdoc = Document(highlights_path)
        bullets = [p.text.strip() for p in hdoc.paragraphs if p.style and p.style.name == "List Bullet" and p.text.strip()]
        check(3 <= len(bullets) <= 5, f"highlights count outside 3-5: {len(bullets)}")
        for b in bullets:
            check(len(b) <= 85, f"highlight exceeds 85 characters ({len(b)}): {b}")

    # Captions and declarations.
    captions_path = pkg / "06_Figures" / "Figure_Captions_CBC.docx"
    if captions_path.exists():
        ctext = "\n".join(p.text for p in Document(captions_path).paragraphs)
        for label in ["Figure 1.", "Figure 2.", "Figure 3.", "Figure 4.", "Figure 5.", "Supplementary Figure S1."]:
            check(label in ctext, f"missing figure caption: {label}")
    decl_path = pkg / "05_Declarations" / "Declarations_CBC.docx"
    if decl_path.exists():
        dtext = "\n".join(p.text for p in Document(decl_path).paragraphs)
        for s in ["CRediT", "competing interest", "Funding", "Data availability", "Scheme C", "Acknowledgements", "AI-assisted"]:
            check(s.lower() in dtext.lower(), f"declarations missing: {s}")

    # Figures and Graphical Abstract.
    for i in range(1, 6):
        for ext in ["pdf", "png"]:
            f = pkg / "06_Figures" / f"Figure_{i}.{ext}"
            check(f.exists() and f.stat().st_size > 1000, f"missing or empty Figure_{i}.{ext}")
    ga_png = pkg / "Graphical_Abstract" / "Graphical_Abstract_CBC.png"
    ga_pdf = pkg / "Graphical_Abstract" / "Graphical_Abstract_CBC.pdf"
    if ga_png.exists():
        with Image.open(ga_png) as im:
            check(im.width >= 1328, f"Graphical Abstract width below 1328 px: {im.width}")
            check(im.width >= im.height, f"Graphical Abstract is not landscape: {im.size}")
            dpi = im.info.get("dpi", (0, 0))
            check(round(dpi[0]) >= 300, f"Graphical Abstract DPI below 300: {dpi}")
    check(ga_pdf.exists() and ga_pdf.stat().st_size > 1000, "Graphical Abstract PDF missing or empty")

    # Supplementary figure, table, source data, and file inventory.
    for ext in ["pdf", "png"]:
        f = pkg / "07_Supplementary" / f"Figure_S1.{ext}"
        check(f.exists() and f.stat().st_size > 1000, f"missing Figure_S1.{ext}")
    supp_docx = pkg / "07_Supplementary" / "Supplementary_Materials_CBC.docx"
    if supp_docx.exists():
        sdoc = Document(supp_docx)
        sxml = check_docx_xml(supp_docx)
        stext = "\n".join(p.text for p in sdoc.paragraphs) + "\n" + "\n".join(c.text for t in sdoc.tables for row in t.rows for c in row.cells)
        check(len(sdoc.tables) == 1, f"supplementary table count is not 1: {len(sdoc.tables)}")
        check("Table C.1" in stext, "supplementary Table C.1 missing")
        check("Figure_S1.pdf" in stext and "Source_Data" in stext and "robustness_metrics.csv" in stext, "supplementary file inventory incomplete")
        check("TableGrid" not in sxml and "<w:shd" not in sxml, "supplementary table contains grid style or shading")
        check('<w:left w:val="single"' not in sxml and '<w:right w:val="single"' not in sxml, "supplementary table has vertical rules")
    source_dir = pkg / "07_Supplementary" / "Source_Data"
    check(source_dir.exists() and len(list(source_dir.glob("*.csv"))) >= 9, "source-data CSV inventory incomplete")

    # No package DOCX should contain legacy Table Grid styling or shading.
    for docx_path in pkg.rglob("*.docx"):
        xml = check_docx_xml(docx_path)
        check("TableGrid" not in xml, f"Table Grid remains in {docx_path.name}")
        check("<w:shd" not in xml, f"shading remains in {docx_path.name}")

    # Submission notes and data policy.
    placeholders = (pkg / "08_Checklists" / "Placeholders_to_Complete.md").read_text(encoding="utf-8") if (pkg / "08_Checklists" / "Placeholders_to_Complete.md").exists() else ""
    for item in ["e-mail", "ORCID", "Funding", "Scheme C", "reviewers"]:
        check(item.lower() in placeholders.lower(), f"placeholder checklist missing: {item}")
    data_statement = (pkg / "08_Checklists" / "Data_Availability_Statement_CBC.md").read_text(encoding="utf-8") if (pkg / "08_Checklists" / "Data_Availability_Statement_CBC.md").exists() else ""
    check("Scheme C" in data_statement and "https://github.com/2404252827/contextResidualIML" in data_statement, "Scheme C data statement incomplete")
    readme = (pkg / "README.md").read_text(encoding="utf-8") if (pkg / "README.md").exists() else ""
    check("Graphical_Abstract" in readme and "Subscription / non-OA" in readme, "package README incomplete")

    if errors:
        print("CBC_PACKAGE_CHECK: FAIL")
        for e in errors:
            print(" -", e)
        raise SystemExit(1)
    print("CBC_PACKAGE_CHECK: PASS")
    print(f"package={pkg}")


if __name__ == "__main__":
    main()
