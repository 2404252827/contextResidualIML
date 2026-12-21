from __future__ import annotations

import argparse
import shutil
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.shared import Pt, Cm

ARTICLE_DIR = Path(r"C:\Users\86157\Desktop\NCU作业\论文\文章")
PAPER_DIR = ARTICLE_DIR.parent
FIG_PNG = PAPER_DIR / "图片" / "png"
FIG_PDF = PAPER_DIR / "图片" / "pdf"
SOURCE_DATA = PAPER_DIR / "图片" / "source_data"
ROBUSTNESS_DIR = Path(r"D:\Program_projects\m6Anet\work\segm6a\experiments\robustness")
DEFAULT_PACKAGE = PAPER_DIR / "投稿_CBC"

TITLE = "ContextResidualMIL: a context-aware residual extension of m6Anet for nanopore direct RNA m6A detection"
AUTHORS = "Xiang Li, Derong Xu*"
AFFILIATION = "Nanchang University, Nanchang, Jiangxi, China"

HIGHLIGHTS = [
    "ContextResidualMIL extends m6Anet with read-context and position contrasts.",
    "Five-seed ensembles and a parameter-matched wide MLP strengthen benchmarking.",
    "Transformer ablation is robust; segmentation borderline; consistency is auxiliary.",
    "HepG2 zero-shot transfer fails, whereas in-domain training shows learnable signal.",
    "The model keeps the highest absolute performance under read and flank perturbations.",
]


def set_font(run, size=11, bold=False, italic=False, color=None):
    run.font.name = "Times New Roman"
    run._element.get_or_add_rPr().rFonts.set(
        "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}eastAsia",
        "Times New Roman",
    )
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic
    if color is not None:
        run.font.color.rgb = color


def new_doc() -> Document:
    doc = Document()
    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(2.0)
    sec.bottom_margin = Cm(2.0)
    sec.left_margin = Cm(2.0)
    sec.right_margin = Cm(2.0)
    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(11)
    normal.paragraph_format.space_after = Pt(6)
    return doc


def para(doc, text="", size=11, bold=False, italic=False, align=WD_ALIGN_PARAGRAPH.LEFT, space_after=6):
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.space_after = Pt(space_after)
    r = p.add_run(text)
    set_font(r, size=size, bold=bold, italic=italic)
    return p


def heading(doc, text, size=13):
    return para(doc, text, size=size, bold=True, space_after=6)


def make_title_page(path: Path):
    doc = new_doc()
    para(doc, "Title Page", size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=12)
    para(doc, TITLE, size=15, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=12)
    para(doc, AUTHORS, size=12, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=4)
    para(doc, AFFILIATION, size=11, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=16)
    heading(doc, "Article type")
    para(doc, "Research article")
    heading(doc, "Running title")
    para(doc, "ContextResidualMIL for nanopore m6A detection")
    heading(doc, "Authors and affiliations")
    para(doc, "Xiang Li (first author)\nNanchang University, Nanchang, Jiangxi, China\nE-mail: [to be completed]\nORCID: [to be completed]")
    para(doc, "Derong Xu* (corresponding author)\nNanchang University, Nanchang, Jiangxi, China\nE-mail: [to be completed]\nORCID: [to be completed]\n*Corresponding author")
    heading(doc, "Keywords")
    para(doc, "nanopore direct RNA sequencing; m6A; multiple-instance learning; read-context Transformer; calibration; domain generalization and robustness")
    heading(doc, "Manuscript information")
    para(doc, "Main text figures: 6 (Figures 1–5 and Supplementary Figure S1)\nMain text tables: 8 (Tables 1–3 and Appendix Tables A1–A5)\nReferences: 36\nCode repository: https://github.com/2404252827/contextResidualIML")
    doc.save(str(path))


def make_cover_letter(path: Path):
    doc = new_doc()
    para(doc, "[Date]", size=11, space_after=12)
    para(doc, "Editor-in-Chief\nComputational Biology and Chemistry", size=11, space_after=12)
    para(doc, "Dear Editor-in-Chief,", size=11, space_after=10)
    para(doc, f"We are pleased to submit our manuscript entitled \"{TITLE}\" for consideration as a research article in Computational Biology and Chemistry.", space_after=8)
    para(doc, "Nanopore direct RNA sequencing enables transcriptome-wide m6A detection, but existing supervised methods usually encode each read independently and pool read-level scores without explicitly modeling interactions among reads from the same site. We present ContextResidualMIL, a context-aware residual extension of m6Anet that retains an m6Anet-compatible read branch and noisy-OR anchor while adding 9-dimensional position-contrast features, motif-aware three-position soft segmentation, a permutation-equivariant read-context Transformer, gated attention pooling, multi-statistic read summaries, and residual calibration. Consistency is used only as an auxiliary training regularizer.", space_after=8)
    para(doc, "The study provides a rigorous five-seed evaluation on HCT116, including parameter-matched wide MLP baselines, paired bootstrap analysis, single-factor ablation, coverage-stratified performance, calibration analysis, mechanism controls, and inference-time robustness. ContextResidualMIL achieved ensemble ROC/PR AUC of 0.9390 ± 0.0010 / 0.5369 ± 0.0022, compared with 0.9198 ± 0.0007 / 0.4833 ± 0.0040 for m6Anet and 0.8627 ± 0.0018 / 0.3437 ± 0.0036 for the parameter-matched wide MLP. We also report a systematic HepG2 generalization analysis that distinguishes unreliable zero-shot transfer from learnable in-domain adaptation, with an explicit bundled-domain-shift boundary. Inference-time robustness analysis is provided as a supplementary appendix and figure.", space_after=8)
    para(doc, "We believe the work fits the scope of Computational Biology and Chemistry because it develops and critically evaluates a computational method for nanopore RNA modification detection, with transparent reporting of component contributions, calibration, external generalization, and limitations. The manuscript has not been published elsewhere and is not under consideration by another journal [authors to confirm]. All authors have read and approved the submitted version and agree to its submission [authors to confirm].", space_after=8)
    para(doc, "Suggested reviewers can be provided in the submission system. The code and figure scripts are publicly available at https://github.com/2404252827/contextResidualIML. Competing-interest information is provided in the manuscript declarations [authors to confirm].", space_after=12)
    para(doc, "Sincerely,", space_after=4)
    para(doc, "Derong Xu\nOn behalf of all authors\nNanchang University, Nanchang, Jiangxi, China\nE-mail: [to be completed]")
    doc.save(str(path))


def make_highlights(path: Path):
    for h in HIGHLIGHTS:
        if len(h) > 85:
            raise ValueError(f"Highlight exceeds 85 characters ({len(h)}): {h}")
    doc = new_doc()
    para(doc, "Highlights", size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=12)
    for h in HIGHLIGHTS:
        p = doc.add_paragraph(style="List Bullet")
        p.paragraph_format.space_after = Pt(6)
        r = p.add_run(h)
        set_font(r, size=11)
    para(doc, "Note: each highlight is ≤85 characters including spaces.", size=9, italic=True, space_after=0)
    doc.save(str(path))


def make_declarations(path: Path):
    doc = new_doc()
    para(doc, "Declarations and Author Information", size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=12)
    heading(doc, "CRediT authorship contribution statement")
    para(doc, "Xiang Li: Conceptualization, Methodology, Software, Validation, Formal analysis, Investigation, Data curation, Writing – original draft, Visualization. Derong Xu: Conceptualization, Supervision, Project administration, Writing – review & editing.")
    heading(doc, "Declaration of competing interest")
    para(doc, "The authors declare that they have no known competing financial interests or personal relationships that could have appeared to influence the work reported in this paper. [Authors to confirm before submission.]")
    heading(doc, "Funding")
    para(doc, "[To be completed by the authors.]")
    heading(doc, "Data and code availability")
    para(doc, "The code and figure scripts are publicly available at https://github.com/2404252827/contextResidualIML. HCT116 labelled data and the m6Anet model are available from the m6Anet project and SG-NEx. HepG2 processed data are available from SG-NEx; external labels are from m6A-Atlas and GSE121942. Derived caches, model checkpoints, and full experiment outputs are available from the corresponding author upon reasonable request.")
    heading(doc, "Acknowledgements")
    para(doc, "We thank the developers of m6Anet, SG-NEx, and m6A-Atlas for making data, code, and resources publicly available.")
    heading(doc, "Use of AI-assisted technologies")
    para(doc, "During the preparation of this work, the authors used AI-assisted tools for language editing and code documentation. The authors reviewed and edited all content and take full responsibility for the final manuscript. [Authors to confirm journal policy and wording.]")
    heading(doc, "Author contact details")
    para(doc, "Xiang Li (first author), Nanchang University, Nanchang, Jiangxi, China. E-mail: [to be completed]. ORCID: [to be completed].")
    para(doc, "Derong Xu (corresponding author), Nanchang University, Nanchang, Jiangxi, China. E-mail: [to be completed]. ORCID: [to be completed].")
    doc.save(str(path))


def make_supplementary_docx(path: Path):
    doc = new_doc()
    para(doc, "Supplementary Materials", size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=12)
    para(doc, "ContextResidualMIL: a context-aware residual extension of m6Anet for nanopore direct RNA m6A detection", size=12, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=6)
    para(doc, "Xiang Li, Derong Xu*", size=11, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=12)
    heading(doc, "Supplementary Figure S1")
    img = FIG_PNG / "Figure_S1_robustness.png"
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(str(img), width=Cm(16.5))
    para(doc, "Supplementary Figure S1. Inference-time input-perturbation robustness of ContextResidualMIL. a,d, Read subsampling; b,e, Gaussian feature noise; c,f, flank dropout. Values are threshold-free ROC/PR AUC on the HCT116 test set (17,559 sites; 734 positives), shown as mean ± s.d. across three evaluation view seeds (42, 123, and 2024). ContextResidualMIL and the parameter-matched wide MLP are five-seed ensembles; m6Anet is the one-model, five-view reference. All perturbations were applied at inference only; no model was retrained.", size=9, italic=True, space_after=12)
    heading(doc, "Table A5. Main PR AUC summary for inference-time robustness")
    headers = ["Perturbation", "ContextResidualMIL PR", "m6Anet PR", "Wide MLP PR", "ΔPR (final − clean)"]
    rows = [
        ["Clean (20 reads)", "0.5369 ± 0.0022", "0.4833 ± 0.0040", "0.3437 ± 0.0036", "—"],
        ["10 reads", "0.5311 ± 0.0024", "0.4733 ± 0.0058", "0.3318 ± 0.0010", "−0.0058"],
        ["5 reads", "0.4999 ± 0.0062", "0.4551 ± 0.0060", "0.3071 ± 0.0022", "−0.0370"],
        ["Gaussian noise σ = 0.20", "0.5360 ± 0.0031", "0.4829 ± 0.0072", "0.3391 ± 0.0039", "−0.0010"],
        ["Flank dropout p = 0.50", "0.4995 ± 0.0026", "0.4501 ± 0.0036", "0.3328 ± 0.0065", "−0.0374"],
    ]
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(headers):
        cell = table.rows[0].cells[i]
        cell.text = ""
        r = cell.paragraphs[0].add_run(h)
        set_font(r, size=8.5, bold=True)
    for row in rows:
        cells = table.add_row().cells
        for i, val in enumerate(row):
            cells[i].text = ""
            r = cells[i].paragraphs[0].add_run(val)
            set_font(r, size=8.5)
    para(doc, "Full robustness metrics and source data are provided as CSV files in the Source_Data folder and at https://github.com/2404252827/contextResidualIML.", size=9, italic=True, space_after=0)
    doc.save(str(path))


def make_figure_captions(path: Path):
    doc = new_doc()
    para(doc, "Figure Captions", size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=12)
    captions = [
        ("Figure 1", "Overview of ContextResidualMIL. A site bag of 20 direct RNA reads (9 normalized features per read: three positions × three statistics) enters an m6Anet-compatible read branch, a motif-aware three-position soft-segmentation branch, and a 9-dimensional position-contrast branch (center−left, center−right, and left−right). The three branches feed a permutation-equivariant read-context Transformer; gated attention pooling, multi-statistic read summaries, the segmentation summary, and the bag mean/std of the position-contrast features are combined with the base noisy-OR site logit in a residual calibration MLP. The final site logit is the base site logit plus a residual Δ; consistency is used only as an auxiliary training regularizer and is not part of the inference path."),
        ("Figure 2", "Main performance comparison on the HCT116 test set. a, ROC curves; b, precision–recall curves for m6Anet, fixed-window MLP and CNN MIL baselines, the parameter-matched wide MLP baseline, and ContextResidualMIL. Curves show the evaluation-view-seed-42 ensemble; AUROC and average precision are shown in each panel. c, Ensemble F1 and MCC at validation-selected thresholds, shown as mean ± s.d. across three evaluation view seeds (42, 123, and 2024). The dashed line in b marks the positive prevalence (4.2%). ContextResidualMIL and the fixed-window baselines use five-seed ensembles; m6Anet is the one-model, five-view reference."),
        ("Figure 3", "Ablation analysis. a, Paired difference in ensemble PR AUC between each ablated model and the full ContextResidualMIL model across three evaluation view seeds (42, 123, and 2024); each point is one seed and the vertical bar is the mean. b, Mean difference in ensemble PR AUC with 95% confidence intervals from 1,000 paired bootstrap resamples of seed-42 test predictions. Values are in percentage points of PR AUC (ablation − full); the dashed line marks zero. The Transformer confidence interval excludes zero, the segmentation interval crosses zero, and consistency is close to zero."),
        ("Figure 4", "Coverage-stratified performance and calibration. a, ROC AUC; b, PR AUC for ContextResidualMIL and m6Anet across read-coverage strata (20–49, 50–99, 100–199, and 200+ reads; 7,783, 5,375, 2,481, and 1,920 sites, respectively). Dots show the seed-42 ensemble and numbers at right show the difference (ContextResidualMIL − m6Anet); axes are zoomed to the displayed ranges. c, Reliability diagram (10 probability bins) for five methods; the dashed diagonal indicates perfect calibration. d, Brier score and expected calibration error (ECE) for the seed-42 ensemble of each method."),
        ("Figure 5", "HepG2 systematic generalization analysis. a, ROC curves for ContextResidualMIL and m6Anet on the HepG2 external matched set (4,116 sites; 686 positives) using HCT116-trained models; in-panel values give AUROC and average precision. b, ROC curves on the HepG2 five-seed pilot test set (618 sites; 103 positives) for zero-shot HCT116-trained models (dashed) and in-domain HepG2 models (solid); color denotes method. c, ROC AUC; d, PR AUC across the HCT116 internal test set, HepG2 external matched zero-shot set, and HepG2 pilot under zero-shot and in-domain settings. Bars show mean ± s.d. across three evaluation view seeds (42, 123, and 2024); in-domain models were trained with five seeds for each method."),
        ("Supplementary Figure S1", "Inference-time input-perturbation robustness of ContextResidualMIL. a,d, Read subsampling; b,e, Gaussian feature noise; c,f, flank dropout. Values are threshold-free ROC/PR AUC on the HCT116 test set (17,559 sites; 734 positives), shown as mean ± s.d. across three evaluation view seeds (42, 123, and 2024). ContextResidualMIL and the parameter-matched wide MLP are five-seed ensembles; m6Anet is the one-model, five-view reference. All perturbations were applied at inference only; no model was retrained."),
    ]
    for label, text in captions:
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(8)
        r = p.add_run(f"{label}. {text}")
        set_font(r, size=10)
    doc.save(str(path))


def write_checklists(pkg: Path):
    checklist = """# CBC Submission Checklist

## Must be completed before submission
- [ ] Confirm corresponding author e-mail and ORCID for Derong Xu.
- [ ] Confirm first-author e-mail and ORCID for Xiang Li.
- [ ] Confirm the exact affiliation/address and department for Nanchang University.
- [ ] Confirm the funding statement (currently a placeholder).
- [ ] Confirm the competing-interest statement.
- [ ] Confirm all authors have read and approved the final manuscript.
- [ ] Confirm the manuscript is not published and not under consideration elsewhere.
- [ ] Confirm the final AI-use disclosure wording against the current Elsevier policy.
- [ ] Verify the current Computational Biology and Chemistry Guide for Authors for article type, abstract/word limits, highlights, reference style, figure formats, and title-page requirements.

## Journal and publication route
- [ ] Submit to Computational Biology and Chemistry (Elsevier).
- [ ] Choose the Subscription / non-OA route to avoid an APC; do not select Gold Open Access by mistake.
- [ ] Verify whether any page charges or color charges apply in the current Guide for Authors.

## Files to upload
- [ ] Manuscript_CBC.docx (or the journal-required PDF/LaTeX version)
- [ ] Title_Page_CBC.docx
- [ ] Cover_Letter_CBC.docx
- [ ] Highlights_CBC.docx
- [ ] Figure_Captions_CBC.docx (if the submission system asks for separate captions)
- [ ] Figures 1–5 as separate files (PDF/PNG/TIFF; 300 dpi or vector where possible)
- [ ] Supplementary_Materials_CBC.docx
- [ ] Supplementary Figure S1 and Source Data CSVs
- [ ] Declarations_CBC.docx (if not already covered by the manuscript)

## Suggested reviewers
- [ ] Provide 5–8 independent experts in nanopore RNA modification, m6A detection, or multiple-instance learning.
- [ ] Do not suggest collaborators, recent co-authors, or people from the same institution.
- [ ] Fill the reviewer template in Author_and_Reviewer_Info.md.

## Submission system checks
- [ ] Confirm the order and spelling of all author names.
- [ ] Confirm the corresponding author is marked correctly.
- [ ] Confirm keywords, highlights, and abstract are pasted into the system.
- [ ] Confirm the GitHub repository is public: https://github.com/2404252827/contextResidualIML
- [ ] Confirm all figure/table numbers in the system match the manuscript.
- [ ] Confirm the cover letter is addressed to the Editor-in-Chief and all statements are accurate.
"""
    (pkg / "08_Checklists" / "Submission_Checklist.md").write_text(checklist, encoding="utf-8")

    info = """# Author and Reviewer Information

## Authors

| Order | Name | Role | Affiliation | E-mail | ORCID |
|---:|---|---|---|---|---|
| 1 | Xiang Li | First author | Nanchang University, Nanchang, Jiangxi, China | [to be completed] | [to be completed] |
| 2 | Derong Xu | Corresponding author | Nanchang University, Nanchang, Jiangxi, China | [to be completed] | [to be completed] |

## Suggested reviewers (to be completed by the authors)

| # | Name | Affiliation | E-mail | Expertise | Conflict of interest |
|---:|---|---|---|---|---|
| 1 |  |  |  |  |  |
| 2 |  |  |  |  |  |
| 3 |  |  |  |  |  |
| 4 |  |  |  |  |  |
| 5 |  |  |  |  |  |

Notes:
- Suggest 5–8 independent reviewers with expertise in nanopore direct RNA sequencing, m6A detection, RNA modification, or multiple-instance learning.
- Avoid collaborators, recent co-authors, and people from the same institution.
- Verify institutional e-mail addresses before submission.

## Submission contact

- Corresponding author: Derong Xu, Nanchang University, Nanchang, Jiangxi, China.
- E-mail: [to be completed].
"""
    (pkg / "08_Checklists" / "Author_and_Reviewer_Info.md").write_text(info, encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--package-dir", default=str(DEFAULT_PACKAGE))
    args = ap.parse_args()
    pkg = Path(args.package_dir)
    for sub in ["01_Manuscript", "02_Title_Page", "03_Cover_Letter", "04_Highlights", "05_Declarations", "06_Figures", "07_Supplementary", "08_Checklists"]:
        (pkg / sub).mkdir(parents=True, exist_ok=True)

    manuscript = ARTICLE_DIR / "论文初稿_英文_CBC.docx"
    if not manuscript.exists():
        raise FileNotFoundError(f"English manuscript not found: {manuscript}")
    shutil.copy2(manuscript, pkg / "01_Manuscript" / "Manuscript_CBC.docx")

    make_title_page(pkg / "02_Title_Page" / "Title_Page_CBC.docx")
    make_cover_letter(pkg / "03_Cover_Letter" / "Cover_Letter_CBC.docx")
    make_highlights(pkg / "04_Highlights" / "Highlights_CBC.docx")
    make_declarations(pkg / "05_Declarations" / "Declarations_CBC.docx")
    make_figure_captions(pkg / "06_Figures" / "Figure_Captions_CBC.docx")
    make_supplementary_docx(pkg / "07_Supplementary" / "Supplementary_Materials_CBC.docx")
    write_checklists(pkg)

    fig_names = ["Figure_1_architecture", "Figure_2_main_performance", "Figure_3_ablation", "Figure_4_coverage_calibration", "Figure_5_external_validation"]
    for name in fig_names:
        for ext, src_dir in [("png", FIG_PNG), ("pdf", FIG_PDF)]:
            src = src_dir / f"{name}.{ext}"
            if src.exists():
                shutil.copy2(src, pkg / "06_Figures" / src.name)
    for ext, src_dir in [("png", FIG_PNG), ("pdf", FIG_PDF)]:
        src = src_dir / f"Figure_S1_robustness.{ext}"
        if src.exists():
            shutil.copy2(src, pkg / "07_Supplementary" / src.name)
    for src in [SOURCE_DATA / "Figure_S1_robustness.csv", ROBUSTNESS_DIR / "robustness_metrics.csv"]:
        if src.exists():
            shutil.copy2(src, pkg / "07_Supplementary" / src.name)
    if SOURCE_DATA.exists():
        dest = pkg / "07_Supplementary" / "Source_Data"
        dest.mkdir(parents=True, exist_ok=True)
        for src in SOURCE_DATA.glob("*.csv"):
            shutil.copy2(src, dest / src.name)

    readme = f"""# CBC Submission Package

This folder contains the submission materials for:

**{TITLE}**

Authors: {AUTHORS}  
Affiliation: {AFFILIATION}

## Contents

- `01_Manuscript/Manuscript_CBC.docx` — English manuscript in Elsevier/CBC style with embedded figures, tables, declarations, references, and appendices.
- `02_Title_Page/Title_Page_CBC.docx` — title page with author and affiliation placeholders.
- `03_Cover_Letter/Cover_Letter_CBC.docx` — cover letter draft.
- `04_Highlights/Highlights_CBC.docx` — five highlights (each ≤85 characters).
- `05_Declarations/Declarations_CBC.docx` — CRediT, competing interest, funding placeholder, data/code availability, acknowledgements, and AI-use disclosure.
- `06_Figures/` — separate figure files (PNG/PDF) and figure captions.
- `07_Supplementary/` — Supplementary Figure S1, robust table, source data, and standalone supplementary document.
- `08_Checklists/` — submission checklist and author/reviewer information template.

## Required before submission

Fill `[to be completed]` placeholders for e-mail addresses, ORCID, funding, and any journal-specific declarations. Verify the current CBC Guide for Authors before uploading. Choose the **Subscription / non-OA** route to avoid an APC.
"""
    (pkg / "README.md").write_text(readme, encoding="utf-8")
    print("created CBC submission package:", pkg)


if __name__ == "__main__":
    main()