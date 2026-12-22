from __future__ import annotations

import argparse
import subprocess
import sys
import zipfile
from pathlib import Path

from docx import Document
from PIL import Image

HERE = Path(__file__).resolve().parent
DEFAULT_PACKAGE = Path(r"C:\Users\86157\Desktop\NCU作业\论文\投稿_CBC")


def docx_xml(path: Path):
    with zipfile.ZipFile(path) as z:
        return z.read("word/document.xml").decode("utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--package-dir", default=str(DEFAULT_PACKAGE))
    args = ap.parse_args()
    pkg = Path(args.package_dir)
    errors: list[str] = []

    def check(cond, msg):
        if not cond:
            errors.append(msg)

    required_paths = [
        "投稿包说明.md",
        "文件清单.md",
        "Required_Upload/Manuscript_CBC.docx",
        "Required_Upload/Title_Page_CBC.docx",
        "Required_Upload/Cover_Letter_CBC.docx",
        "Required_Upload/Highlights_CBC.docx",
        "Required_Upload/Graphical_Abstract_CBC.pdf",
        "Required_Upload/Figure_1.pdf",
        "Required_Upload/Figure_2.pdf",
        "Required_Upload/Figure_3.pdf",
        "Required_Upload/Figure_4.pdf",
        "Required_Upload/Figure_5.pdf",
        "Required_Upload/Supplementary_Materials_CBC.docx",
        "Optional_Upload/Declarations_CBC.docx",
        "Optional_Upload/Figure_Captions_CBC.docx",
        "Optional_Upload/Graphical_Abstract_CBC.png",
        "Optional_Upload/Figure_1.png",
        "Optional_Upload/Figure_2.png",
        "Optional_Upload/Figure_3.png",
        "Optional_Upload/Figure_4.png",
        "Optional_Upload/Figure_5.png",
        "Optional_Upload/Figure_S1.pdf",
        "Optional_Upload/Figure_S1.png",
        "Optional_Upload/robustness_metrics.csv",
        "Internal_Checklists/投稿检查清单.md",
        "Internal_Checklists/作者与审稿人信息.md",
        "Internal_Checklists/数据可用性声明_SchemeC.md",
    ]
    for rel in required_paths:
        check((pkg / rel).exists(), f"missing package file: {rel}")

    for legacy in [
        "01_Manuscript", "02_Title_Page", "03_Cover_Letter", "04_Highlights",
        "05_Declarations", "06_Figures", "07_Supplementary", "08_Checklists",
        "Graphical_Abstract",
    ]:
        check(not (pkg / legacy).exists(), f"legacy package directory remains: {legacy}")
    for legacy_file in [
        "README.md", "Submission_File_Manifest.md",
        "Internal_Checklists/Submission_Checklist.md",
        "Internal_Checklists/Author_and_Reviewer_Info.md",
        "Internal_Checklists/Placeholders_to_Complete.md",
        "Internal_Checklists/Data_Availability_Statement_CBC.md",
        "Internal_Checklists/待补信息.md",
    ]:
        check(not (pkg / legacy_file).exists(), f"legacy English internal file remains: {legacy_file}")

    expected_required = {
        "Manuscript_CBC.docx", "Title_Page_CBC.docx", "Cover_Letter_CBC.docx",
        "Highlights_CBC.docx", "Graphical_Abstract_CBC.pdf",
        "Figure_1.pdf", "Figure_2.pdf", "Figure_3.pdf", "Figure_4.pdf", "Figure_5.pdf",
        "Supplementary_Materials_CBC.docx",
    }
    required_dir = pkg / "Required_Upload"
    actual_required = {p.name for p in required_dir.iterdir() if p.is_file()} if required_dir.exists() else set()
    check(actual_required == expected_required, f"Required_Upload file set mismatch: {sorted(actual_required)}")

    optional_dir = pkg / "Optional_Upload"
    if optional_dir.exists():
        for p in optional_dir.iterdir():
            check("README" not in p.name.upper(), f"internal README placed in Optional_Upload: {p.name}")
            check("MANIFEST" not in p.name.upper(), f"internal manifest placed in Optional_Upload: {p.name}")

    manuscript = pkg / "Required_Upload" / "Manuscript_CBC.docx"
    if manuscript.exists():
        proc = subprocess.run(
            [sys.executable, "-X", "utf8", "-B", str(HERE / "check_english_docx.py"), "--docx", str(manuscript)],
            capture_output=True, text=True, encoding="utf-8",
        )
        check(proc.returncode == 0, "manuscript checker failed: " + (proc.stdout + proc.stderr).strip())

    title_path = pkg / "Required_Upload" / "Title_Page_CBC.docx"
    if title_path.exists():
        title_doc = Document(title_path)
        title_text = "\n".join(p.text for p in title_doc.paragraphs)
        for s in [
            "ContextResidualMIL", "Xiang Li", "Derong Xu", "ncu_lixiang@163.com",
            "0009-0007-5283-0857", "999 Xuefu Avenue", "330031",
            "Corresponding author", "xudr@ncu.edu.cn", "0000-0002-3991-6329",
        ]:
            check(s in title_text, f"title page missing: {s}")
        author_par = next((p for p in title_doc.paragraphs if "Xiang Li" in p.text and "Derong Xu" in p.text), None)
        check(author_par is not None, "title page author line missing")
        if author_par is not None:
            sup = [r.text for r in author_par.runs if r.font.superscript]
            check(any("a" in x for x in sup) and any("*" in x for x in sup), "title page author superscripts missing")
        keywords_line = next((p.text.strip() for p in title_doc.paragraphs if p.text.strip().startswith("nanopore direct RNA sequencing;")), "")
        title_keywords = [k.strip() for k in keywords_line.split(";") if k.strip()]
        check(len(title_keywords) == 6, f"title page keyword count must be 6, got {len(title_keywords)}")
        check("robustness" not in title_keywords, "title page still contains robustness keyword")

    highlights_path = pkg / "Required_Upload" / "Highlights_CBC.docx"
    if highlights_path.exists():
        hdoc = Document(highlights_path)
        bullets = [p.text.strip() for p in hdoc.paragraphs if p.style and p.style.name == "List Bullet" and p.text.strip()]
        check(3 <= len(bullets) <= 5, f"highlights count outside 3-5: {len(bullets)}")
        for b in bullets:
            check(len(b) <= 85, f"highlight exceeds 85 characters ({len(b)}): {b}")

    captions_path = pkg / "Optional_Upload" / "Figure_Captions_CBC.docx"
    if captions_path.exists():
        ctext = "\n".join(p.text for p in Document(captions_path).paragraphs)
        for label in ["Figure 1.", "Figure 2.", "Figure 3.", "Figure 4.", "Figure 5.", "Supplementary Figure S1."]:
            check(label in ctext, f"missing figure caption: {label}")

    decl_path = pkg / "Optional_Upload" / "Declarations_CBC.docx"
    if decl_path.exists():
        dtext = "\n".join(p.text for p in Document(decl_path).paragraphs)
        for s in ["CRediT", "competing interest", "Funding", "Data availability", "intermediate derived artifacts", "Acknowledgements", "AI-assisted"]:
            check(s.lower() in dtext.lower(), f"declarations missing: {s}")
        check("generative AI-assisted tools for code documentation, language editing, manuscript drafting and formatting, and figure preparation" in dtext, "declarations AI-use statement missing")
        check("[authors to complete" not in dtext, "declarations Scheme C placeholder remains")
        check("[Authors to confirm" not in dtext, "declarations AI-use placeholder remains")
        check("This research received no specific grant from any funding agency" in dtext, "declarations funding statement missing")
        check("no known competing financial interests" in dtext, "declarations competing-interest statement missing")
        check("xudr@ncu.edu.cn" in dtext and "0000-0002-3991-6329" in dtext, "declarations corresponding-author details missing")
        check("[To be completed by the authors.]" not in dtext, "declarations funding placeholder remains")
        check("[Authors to confirm before submission.]" not in dtext, "declarations competing-interest placeholder remains")

    cover_path = pkg / "Required_Upload" / "Cover_Letter_CBC.docx"
    if cover_path.exists():
        cover_text = "\n".join(p.text for p in Document(cover_path).paragraphs)
        check("not under consideration by another journal." in cover_text, "cover letter duplicate-submission statement missing")
        check("The authors declare no competing interests." in cover_text, "cover letter competing-interest statement missing")
        check("December 22, 2026" in cover_text, "cover letter submission date missing")
        check("xudr@ncu.edu.cn" in cover_text and "0000-0002-3991-6329" in cover_text, "cover letter corresponding-author details missing")
        check("Dear Editor," in cover_text, "cover letter salutation is not Dear Editor")
        check("Dear Editor-in-Chief" not in cover_text, "redundant Dear Editor-in-Chief salutation remains")
        check("not under consideration by another journal [authors to confirm]" not in cover_text, "cover letter duplicate-submission placeholder remains")
        check("All authors have read and approved the submitted version and agree to its submission." in cover_text, "cover letter all-author approval statement missing")
        check("[authors to confirm]" not in cover_text, "cover letter author-confirmation placeholder remains")

    for i in range(1, 6):
        pdf = pkg / "Required_Upload" / f"Figure_{i}.pdf"
        png = pkg / "Optional_Upload" / f"Figure_{i}.png"
        check(pdf.exists() and pdf.stat().st_size > 1000, f"missing required Figure_{i}.pdf")
        check(png.exists() and png.stat().st_size > 1000, f"missing optional Figure_{i}.png")

    ga_pdf = pkg / "Required_Upload" / "Graphical_Abstract_CBC.pdf"
    ga_png = pkg / "Optional_Upload" / "Graphical_Abstract_CBC.png"
    check(ga_pdf.exists() and ga_pdf.stat().st_size > 1000, "required Graphical Abstract PDF missing")
    if ga_png.exists():
        with Image.open(ga_png) as im:
            check(im.width >= 1328, f"Graphical Abstract width below 1328 px: {im.width}")
            check(im.width >= im.height, f"Graphical Abstract is not landscape: {im.size}")
            dpi = im.info.get("dpi", (0, 0))
            check(round(dpi[0]) >= 300, f"Graphical Abstract DPI below 300: {dpi}")
    else:
        check(False, "optional Graphical Abstract PNG missing")

    supp_docx = pkg / "Required_Upload" / "Supplementary_Materials_CBC.docx"
    if supp_docx.exists():
        sdoc = Document(supp_docx)
        sxml = docx_xml(supp_docx)
        stext = "\n".join(p.text for p in sdoc.paragraphs) + "\n" + "\n".join(
            c.text for t in sdoc.tables for row in t.rows for c in row.cells
        )
        check(len(sdoc.tables) == 1, f"supplementary table count is not 1: {len(sdoc.tables)}")
        check("Table C.1" in stext, "supplementary Table C.1 missing")
        check("Figure_S1.pdf" in stext and "Source_Data" in stext and "robustness_metrics.csv" in stext,
              "supplementary file inventory incomplete")
        check("TableGrid" not in sxml and "<w:shd" not in sxml,
              "supplementary table contains grid style or shading")
        check('<w:left w:val="single"' not in sxml and '<w:right w:val="single"' not in sxml,
              "supplementary table has vertical rules")

    for ext in ["pdf", "png"]:
        f = pkg / "Optional_Upload" / f"Figure_S1.{ext}"
        check(f.exists() and f.stat().st_size > 1000, f"missing optional Figure_S1.{ext}")

    source_dir = pkg / "Optional_Upload" / "Source_Data"
    check(source_dir.exists() and len(list(source_dir.glob("*.csv"))) >= 9,
          "optional source-data CSV inventory incomplete")

    for docx_path in pkg.rglob("*.docx"):
        xml = docx_xml(docx_path)
        check("TableGrid" not in xml, f"Table Grid remains in {docx_path.name}")
        check("<w:shd" not in xml, f"shading remains in {docx_path.name}")

    checklist_path = pkg / "Internal_Checklists" / "投稿检查清单.md"
    checklist_text = checklist_path.read_text(encoding="utf-8") if checklist_path.exists() else ""
    for s in [
        "[x] 单位和通信地址已确认：Nanchang University, 999 Xuefu Avenue, Honggutan District, Nanchang, Jiangxi 330031, China。",
        "[x] 通讯作者徐德荣信息已记录：xudr@ncu.edu.cn；ORCID：0000-0002-3991-6329。",
        "[x] 基金声明已确认",
        "[x] 利益冲突声明已确认",
        "[x] 所有作者确认同意最终稿件及其投稿。",
        "[x] AI 使用声明措辞已确认，并已写入稿件和 Declarations。",
        "[x] Scheme C 原因已写入",
        "[x] Cover Letter 投稿日期已填写：December 22, 2026。",
        "[x] 稿件状态已确认：未发表，且未在其他期刊同时投稿。",
    ]:
        check(s in checklist_text, f"submission checklist missing confirmation: {s}")

    author_info_path = pkg / "Internal_Checklists" / "作者与审稿人信息.md"
    author_info = author_info_path.read_text(encoding="utf-8") if author_info_path.exists() else ""
    check("xudr@ncu.edu.cn" in author_info and "0000-0002-3991-6329" in author_info,
          "corresponding-author details missing from author information")
    for text_path in pkg.rglob("*"):
        if text_path.is_file() and text_path.suffix.lower() in {".md", ".txt"}:
            text = text_path.read_text(encoding="utf-8", errors="ignore")
            for token in ["[待补充]", "[to be completed]", "[Date]", "[authors to confirm]", "[authors to complete]"]:
                check(token not in text, f"unresolved placeholder remains in {text_path.name}: {token}")

    data_path = pkg / "Internal_Checklists" / "数据可用性声明_SchemeC.md"
    data_statement = data_path.read_text(encoding="utf-8") if data_path.exists() else ""
    check("Scheme C" in data_statement and "https://github.com/2404252827/contextResidualIML" in data_statement,
          "Scheme C data statement incomplete")
    check("中间派生结果" in data_statement and "可由公开原始数据和分析代码重新生成" in data_statement,
          "Scheme C reason missing from data statement")
    check("待补充" not in data_statement, "Scheme C data statement still contains placeholder language")

    readme = (pkg / "投稿包说明.md").read_text(encoding="utf-8") if (pkg / "投稿包说明.md").exists() else ""
    for s in ["Required_Upload", "Optional_Upload", "Internal_Checklists", "同一张图不要同时上传 PDF 和 PNG", "Subscription / non-OA"]:
        check(s in readme, f"package README missing: {s}")

    manifest = (pkg / "文件清单.md").read_text(encoding="utf-8") if (pkg / "文件清单.md").exists() else ""
    for s in ["必须上传", "可选上传", "本地说明"]:
        check(s in manifest, f"package manifest missing status: {s}")

    if errors:
        print("CBC_PACKAGE_CHECK: FAIL")
        for e in errors:
            print(" -", e)
        raise SystemExit(1)
    print("CBC_PACKAGE_CHECK: PASS")
    print(f"package={pkg}")


if __name__ == "__main__":
    main()
