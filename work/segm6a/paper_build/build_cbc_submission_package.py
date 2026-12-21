from __future__ import annotations

import argparse
import shutil
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt, Cm
from PIL import Image

from build_docx_common import add_marked_text, add_table as add_cbc_table

ARTICLE_DIR = Path(r"C:\Users\86157\Desktop\NCU作业\论文\文章")
PAPER_DIR = ARTICLE_DIR.parent
FIG_PNG = PAPER_DIR / "图片" / "png"
FIG_PDF = PAPER_DIR / "图片" / "pdf"
REPO_PUBLICATION_DATA = Path(__file__).resolve().parent / "publication_data"
SOURCE_DATA = REPO_PUBLICATION_DATA / "figure_source_data"
ROBUSTNESS_DIR = REPO_PUBLICATION_DATA / "summary_results"
DEFAULT_PACKAGE = PAPER_DIR / "投稿_CBC"

TITLE = "ContextResidualMIL: a context-aware residual extension of m6Anet for nanopore direct RNA m6A detection"
AUTHORS_PLAIN = "Xiang Li, Derong Xu"
AUTHORS_MARKED = "Xiang Li^{a}, Derong Xu^{a,*}"
AFFILIATION = "Nanchang University, 999 Xuefu Avenue, Honggutan District, Nanchang, Jiangxi 330031, China"
FIRST_AUTHOR_EMAIL = "ncu_lixiang@163.com"
FIRST_AUTHOR_ORCID = "0009-0007-5283-0857"
CORRESPONDING_EMAIL = "[to be completed]"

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


def centered_marked(doc, text, size=11, space_after=6):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(space_after)
    add_marked_text(p, text, "Times New Roman", size, color=(40, 40, 40))
    return p


def copy_png_with_dpi(src: Path, dst: Path, dpi: int = 300):
    with Image.open(src) as im:
        im.save(dst, format="PNG", dpi=(dpi, dpi))


def make_title_page(path: Path):
    doc = new_doc()
    para(doc, "Title Page", size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=12)
    para(doc, TITLE, size=15, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=12)
    centered_marked(doc, AUTHORS_MARKED, size=12, space_after=4)
    centered_marked(doc, f"^{{a}} {AFFILIATION}", size=11, space_after=8)
    centered_marked(doc, f"Xiang Li. E-mail: {FIRST_AUTHOR_EMAIL}; ORCID: {FIRST_AUTHOR_ORCID}.", size=10, space_after=4)
    centered_marked(doc, "*Corresponding author: Derong Xu. E-mail: [to be completed].", size=10, space_after=16)

    heading(doc, "Article type")
    para(doc, "Research article")
    heading(doc, "Running title")
    para(doc, "ContextResidualMIL for nanopore m6A detection")
    heading(doc, "Authors and affiliations")
    para(doc, "a. " + AFFILIATION)
    para(doc, f"Xiang Li (first author)\nNanchang University\nE-mail: {FIRST_AUTHOR_EMAIL}\nORCID: {FIRST_AUTHOR_ORCID}")
    para(doc, "Derong Xu (corresponding author)\nNanchang University\nE-mail: [to be completed]\nORCID: [to be completed]")
    para(doc, "*Corresponding author. Responsibility includes communication during peer review, publication, and post-publication inquiries.")
    heading(doc, "Keywords")
    para(doc, "nanopore direct RNA sequencing; m6A; multiple-instance learning; read-context Transformer; calibration; domain generalization; robustness")
    heading(doc, "Manuscript information")
    para(doc, "Main figures: 5 (Figures 1–5)\nSupplementary figures: 1 (Supplementary Figure S1)\nMain tables: 3 (Tables 1–3)\nAppendix tables: 5 (Tables B.1–B.4 and C.1)\nReferences: 36\nCode repository: https://github.com/2404252827/contextResidualIML")
    doc.save(str(path))


def make_cover_letter(path: Path):
    doc = new_doc()
    para(doc, "[Date]", size=11, space_after=12)
    para(doc, "Editor-in-Chief\nComputational Biology and Chemistry", size=11, space_after=12)
    para(doc, "Dear Editor-in-Chief,", size=11, space_after=10)
    para(doc, f"We are pleased to submit our manuscript entitled \"{TITLE}\" for consideration as a research article in Computational Biology and Chemistry.", space_after=8)
    para(doc, "Nanopore direct RNA sequencing enables transcriptome-wide m6A detection, but existing supervised methods usually encode each read independently and pool read-level scores without explicitly modeling interactions among reads from the same site. We present ContextResidualMIL, a context-aware residual extension of m6Anet that retains an m6Anet-compatible read branch and noisy-OR anchor while adding 9-dimensional position-contrast features, motif-aware three-position soft segmentation, a permutation-equivariant read-context Transformer, gated attention pooling, multi-statistic read summaries, and residual calibration. Consistency is used only as an auxiliary training regularizer.", space_after=8)
    para(doc, "The study provides a rigorous five-seed evaluation on HCT116, including parameter-matched wide MLP baselines, paired bootstrap analysis, single-factor ablation, coverage-stratified performance, calibration analysis, mechanism controls, and inference-time robustness. ContextResidualMIL achieved ensemble ROC/PR AUC of 0.9390 ± 0.0010 / 0.5369 ± 0.0022, compared with 0.9198 ± 0.0007 / 0.4833 ± 0.0040 for m6Anet and 0.8627 ± 0.0018 / 0.3437 ± 0.0036 for the parameter-matched wide MLP. We also report a systematic HepG2 generalization analysis that distinguishes unreliable zero-shot transfer from learnable in-domain adaptation, with an explicit bundled-domain-shift boundary. Inference-time robustness analysis is provided in Appendix C and Supplementary Figure S1.", space_after=8)
    para(doc, "This work fits the scope of Computational Biology and Chemistry because it develops and critically evaluates a computational method for nanopore RNA modification detection, with transparent reporting of component contributions, calibration, external generalization, and limitations. The manuscript has not been published elsewhere and is not under consideration by another journal [authors to confirm]. All authors have read and approved the submitted version and agree to its submission [authors to confirm].", space_after=8)
    para(doc, "Suggested reviewers can be provided in the submission system. Code, figure-generation scripts, source data underlying the figures, and summary result files are publicly available at https://github.com/2404252827/contextResidualIML. Competing-interest information is provided in the manuscript declarations [authors to confirm].", space_after=12)
    para(doc, "Sincerely,", space_after=4)
    para(doc, "Derong Xu\nOn behalf of all authors\nNanchang University\n999 Xuefu Avenue, Honggutan District, Nanchang, Jiangxi 330031, China\nE-mail: [to be completed]")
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
    heading(doc, "Data availability")
    para(doc, "All primary datasets analyzed in this study are publicly available from the m6Anet project and SG-NEx (HCT116 and HepG2 processed data), m6A-Atlas, and NCBI GEO accession GSE121942 (external labels). Code, figure-generation scripts, source data underlying Figures 2–5 and Supplementary Figure S1, and summary result files are publicly available at https://github.com/2404252827/contextResidualIML. Derived caches, model checkpoints, and full intermediate experiment outputs were not deposited in a third-party repository because [authors to complete: state the reason required by the journal's Scheme C]; they are available from the corresponding author upon reasonable request.")
    heading(doc, "Use of AI-assisted technologies")
    para(doc, "During the preparation of this work, the authors used AI-assisted tools for language editing and code documentation. The authors reviewed and edited all content and take full responsibility for the final manuscript. [Authors to confirm the final disclosure against the current Elsevier policy.]")
    heading(doc, "Acknowledgements")
    para(doc, "We thank the developers of m6Anet, SG-NEx, and m6A-Atlas for making data, code, and resources publicly available.")
    heading(doc, "Author contact details")
    para(doc, f"Xiang Li (first author), Nanchang University, 999 Xuefu Avenue, Honggutan District, Nanchang, Jiangxi 330031, China. E-mail: {FIRST_AUTHOR_EMAIL}. ORCID: {FIRST_AUTHOR_ORCID}.")
    para(doc, "Derong Xu (corresponding author), Nanchang University, 999 Xuefu Avenue, Honggutan District, Nanchang, Jiangxi 330031, China. E-mail: [to be completed]. ORCID: [to be completed].")
    doc.save(str(path))


def make_supplementary_docx(path: Path):
    doc = new_doc()
    para(doc, "Supplementary Materials", size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=12)
    para(doc, TITLE, size=12, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=6)
    centered_marked(doc, AUTHORS_MARKED, size=11, space_after=2)
    centered_marked(doc, f"^{{a}} {AFFILIATION}", size=9.5, space_after=12)

    heading(doc, "Supplementary Figure S1")
    img = FIG_PNG / "Figure_S1_robustness.png"
    if not img.exists():
        raise FileNotFoundError(img)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(str(img), width=Cm(16.5))
    para(doc, "Supplementary Figure S1. Inference-time input-perturbation robustness of ContextResidualMIL. a,d, Read subsampling; b,e, Gaussian feature noise; c,f, flank dropout. Values are threshold-free ROC/PR AUC on the HCT116 test set (17,559 sites; 734 positives), shown as mean ± s.d. across three evaluation view seeds (42, 123, and 2024). ContextResidualMIL and the parameter-matched wide MLP are five-seed ensembles; m6Anet is the one-model, five-view reference. All perturbations were applied at inference only; no model was retrained.", size=9, italic=True, space_after=12)

    add_cbc_table(
        doc,
        "Table C.1. Main PR AUC summary for inference-time robustness. Values are mean ± s.d. across three evaluation view seeds (42, 123, and 2024); ΔPR is the paired mean difference of ContextResidualMIL relative to the clean condition. Full ROC/PR curve data are provided in Supplementary Figure S1 and supplementary source data.",
        ["Perturbation", "ContextResidualMIL PR ↑", "m6Anet PR ↑", "Wide MLP PR ↑", "ΔPR (final − clean)"],
        [
            ["Clean (20 reads)", "0.5369 ± 0.0022", "0.4833 ± 0.0040", "0.3437 ± 0.0036", "—"],
            ["10 reads", "0.5311 ± 0.0024", "0.4733 ± 0.0058", "0.3318 ± 0.0010", "−0.0058"],
            ["5 reads", "0.4999 ± 0.0062", "0.4551 ± 0.0060", "0.3071 ± 0.0022", "−0.0370"],
            ["Gaussian noise σ = 0.20", "0.5360 ± 0.0031", "0.4829 ± 0.0072", "0.3391 ± 0.0039", "−0.0010"],
            ["Flank dropout p = 0.50", "0.4995 ± 0.0026", "0.4501 ± 0.0036", "0.3328 ± 0.0065", "−0.0374"],
        ],
        font_size=8.5,
        lang="en",
        widths_cm=[3.9, 3.5, 3.0, 3.0, 3.1],
    )

    heading(doc, "Supplementary file inventory")
    inventory = [
        "Supplementary_Materials_CBC.docx — combined supplementary document containing Supplementary Figure S1, Table C.1, and this file inventory.",
        "Figure_S1.pdf / Figure_S1.png — standalone supplementary figure showing inference-time robustness.",
        "Source_Data/*.csv — numeric source data underlying Figures 2–5 and Supplementary Figure S1.",
        "robustness_metrics.csv — long-form metrics for the complete inference-time robustness evaluation.",
    ]
    for item in inventory:
        p = doc.add_paragraph(style="List Bullet")
        p.paragraph_format.space_after = Pt(4)
        r = p.add_run(item)
        set_font(r, size=10)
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
- [ ] Confirm the corresponding author e-mail and ORCID for Derong Xu.
- [x] First-author e-mail and ORCID recorded: ncu_lixiang@163.com; 0009-0007-5283-0857.
- [ ] Confirm the exact department, postal address, and postcode for Nanchang University.
- [ ] Confirm the funding statement (currently a placeholder).
- [ ] Confirm the competing-interest statement.
- [ ] Confirm all authors have read and approved the final manuscript.
- [ ] Confirm the manuscript is not published and not under consideration elsewhere.
- [ ] Confirm the final AI-use disclosure wording against the current Elsevier policy.
- [ ] Complete the journal-required Scheme C reason for not depositing derived caches, checkpoints, and full intermediate outputs.
- [ ] Confirm that no third-party material requiring permission appears in the Graphical Abstract or figures.

## Format checks completed
- [x] Abstract ≤250 words; no citations.
- [x] 7 English keywords; none contains “and” or “of”.
- [x] 5 Highlights; each ≤85 characters including spaces.
- [x] Editable equations numbered (1)–(8); appendix equation (A.1).
- [x] Editable tables numbered Tables 1–3, B.1–B.4, and C.1; no vertical rules or shading.
- [x] Figures supplied as separate files with logical names Figure_1–Figure_5 and Figure_S1.
- [x] Author–year in-text citations and alphabetical reference list (36 references).
- [x] Graphical Abstract supplied separately at landscape aspect ratio and >1328 pixels wide.
- [x] Declarations, CRediT statement, Acknowledgements, and Scheme C data statement included.

## Journal and publication route
- [ ] Submit to Computational Biology and Chemistry (Elsevier).
- [ ] Choose the Subscription / non-OA route to avoid an APC; do not select Gold Open Access by mistake.
- [ ] Verify whether any page charges or color charges apply in the current Guide for Authors.

## Files to upload
- [ ] `01_Manuscript/Manuscript_CBC.docx` — editable manuscript.
- [ ] `02_Title_Page/Title_Page_CBC.docx` — title page with author and affiliation details.
- [ ] `03_Cover_Letter/Cover_Letter_CBC.docx` — cover letter.
- [ ] `04_Highlights/Highlights_CBC.docx` — five highlights.
- [ ] `05_Declarations/Declarations_CBC.docx` — declarations (if not entered directly in the system).
- [ ] `06_Figures/Figure_1.pdf`–`Figure_5.pdf` — preferred vector figure files; PNG versions supplied as alternates.
- [ ] `06_Figures/Figure_Captions_CBC.docx` — standalone captions.
- [ ] `Graphical_Abstract/Graphical_Abstract_CBC.pdf` — preferred Graphical Abstract; PNG version supplied as alternative.
- [ ] `07_Supplementary/Supplementary_Materials_CBC.docx` — combined supplement.
- [ ] `07_Supplementary/Figure_S1.pdf` — supplementary figure.
- [ ] `07_Supplementary/Source_Data/` — source data CSVs.
- [ ] `07_Supplementary/robustness_metrics.csv` — complete robustness metrics.

## Submission-system checks
- [ ] Confirm author order: Xiang Li (first author), Derong Xu (corresponding author).
- [ ] Confirm the corresponding author is marked correctly.
- [ ] Paste the final abstract, keywords, and highlights into the submission system.
- [ ] Confirm the GitHub repository is public: https://github.com/2404252827/contextResidualIML
- [ ] Confirm every figure and table number in the system matches the manuscript.
- [ ] Confirm the cover letter is addressed to the Editor-in-Chief and all statements are accurate.
- [ ] Keep the Journal’s generated submission PDF for final visual inspection before clicking Submit.
"""
    (pkg / "08_Checklists" / "Submission_Checklist.md").write_text(checklist, encoding="utf-8")

    info = f"""# Author and Reviewer Information

## Authors

| Order | Name | Role | Affiliation | E-mail | ORCID |
|---:|---|---|---|---|---|
| 1 | Xiang Li | First author | {AFFILIATION} | {FIRST_AUTHOR_EMAIL} | {FIRST_AUTHOR_ORCID} |
| 2 | Derong Xu | Corresponding author | {AFFILIATION} | [to be completed] | [to be completed] |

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

- Corresponding author: Derong Xu.
- Affiliation: {AFFILIATION}.
- E-mail: [to be completed].
"""
    (pkg / "08_Checklists" / "Author_and_Reviewer_Info.md").write_text(info, encoding="utf-8")

    placeholders = """# Items that cannot be completed without author confirmation

1. Derong Xu e-mail address and ORCID.
2. Exact department name at Nanchang University, if the journal requires departmental affiliation.
3. Funding statement.
4. Confirmation of the competing-interest statement.
5. Confirmation that all authors approved the final version and that the manuscript is not under consideration elsewhere.
6. Journal-required Scheme C reason for not depositing derived caches, model checkpoints, and full intermediate outputs.
7. 5–8 suggested independent reviewers.
8. Confirmation of the AI-use disclosure wording against the current Elsevier policy.

All other CBC formatting items in this package are prepared. Do not upload until the items above are resolved.
"""
    (pkg / "08_Checklists" / "Placeholders_to_Complete.md").write_text(placeholders, encoding="utf-8")

    data_statement = f"""# Data Availability Statement (CBC Scheme C)

All primary datasets analyzed in this study are publicly available from the m6Anet project and SG-NEx (HCT116 and HepG2 processed data), m6A-Atlas, and NCBI GEO accession GSE121942 (external labels). Code, figure-generation scripts, source data underlying Figures 2–5 and Supplementary Figure S1, and summary result files are publicly available at https://github.com/2404252827/contextResidualIML. Derived caches, model checkpoints, and full intermediate experiment outputs were not deposited in a third-party repository because [authors to complete: state the reason required by the journal's Scheme C]; they are available from the corresponding author upon reasonable request.

**Why this needs confirmation:** the supplied CBC guide states that Scheme C applies to this journal. The journal therefore requires either public repository deposit/linking or an explicit reason for data that cannot be shared. The sentence in brackets must be completed before submission.
"""
    (pkg / "08_Checklists" / "Data_Availability_Statement_CBC.md").write_text(data_statement, encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--package-dir", default=str(DEFAULT_PACKAGE))
    args = ap.parse_args()
    pkg = Path(args.package_dir)
    subdirs = [
        "01_Manuscript", "02_Title_Page", "03_Cover_Letter", "04_Highlights",
        "05_Declarations", "06_Figures", "07_Supplementary", "08_Checklists",
        "Graphical_Abstract",
    ]
    for sub in subdirs:
        (pkg / sub).mkdir(parents=True, exist_ok=True)

    # Remove duplicate preview PDFs and legacy long-form figure names from earlier builds.
    stale_relative = [
        "01_Manuscript/Manuscript_CBC.pdf",
        "02_Title_Page/Title_Page_CBC.pdf",
        "03_Cover_Letter/Cover_Letter_CBC.pdf",
        "04_Highlights/Highlights_CBC.pdf",
        "05_Declarations/Declarations_CBC.pdf",
        "06_Figures/Figure_Captions_CBC.pdf",
        "07_Supplementary/Supplementary_Materials_CBC.pdf",
        "07_Supplementary/Figure_S1_robustness.pdf",
        "07_Supplementary/Figure_S1_robustness.png",
        "07_Supplementary/Figure_S1_robustness.csv",
    ]
    for rel in stale_relative:
        target = pkg / rel
        if target.exists():
            target.unlink()

    manuscript = ARTICLE_DIR / "ContextResidualMIL_Manuscript_CBC.docx"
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

    figure_map = [
        ("Figure_1_architecture", "Figure_1"),
        ("Figure_2_main_performance", "Figure_2"),
        ("Figure_3_ablation", "Figure_3"),
        ("Figure_4_coverage_calibration", "Figure_4"),
        ("Figure_5_external_validation", "Figure_5"),
    ]
    legacy_figures = []
    for src_stem, dst_stem in figure_map:
        legacy_figures.extend([f"{src_stem}.pdf", f"{src_stem}.png"])
        src_pdf = FIG_PDF / f"{src_stem}.pdf"
        src_png = FIG_PNG / f"{src_stem}.png"
        if not src_pdf.exists() or not src_png.exists():
            raise FileNotFoundError(f"missing figure source: {src_pdf} / {src_png}")
        shutil.copy2(src_pdf, pkg / "06_Figures" / f"{dst_stem}.pdf")
        copy_png_with_dpi(src_png, pkg / "06_Figures" / f"{dst_stem}.png")
    for name in legacy_figures:
        stale = pkg / "06_Figures" / name
        if stale.exists():
            stale.unlink()

    ga_png_source = FIG_PNG / "Figure_1_architecture.png"
    ga_pdf_source = FIG_PDF / "Figure_1_architecture.pdf"
    with Image.open(ga_png_source) as im:
        if im.width < 1328 or im.width < im.height:
            raise ValueError(f"Graphical Abstract image must be landscape and at least 1328 px wide: {im.size}")
    shutil.copy2(ga_pdf_source, pkg / "Graphical_Abstract" / "Graphical_Abstract_CBC.pdf")
    copy_png_with_dpi(ga_png_source, pkg / "Graphical_Abstract" / "Graphical_Abstract_CBC.png")

    supp_pdf = FIG_PDF / "Figure_S1_robustness.pdf"
    supp_png = FIG_PNG / "Figure_S1_robustness.png"
    if not supp_pdf.exists() or not supp_png.exists():
        raise FileNotFoundError("missing Supplementary Figure S1 source")
    shutil.copy2(supp_pdf, pkg / "07_Supplementary" / "Figure_S1.pdf")
    copy_png_with_dpi(supp_png, pkg / "07_Supplementary" / "Figure_S1.png")

    robustness_csv = ROBUSTNESS_DIR / "robustness_metrics.csv"
    if robustness_csv.exists():
        shutil.copy2(robustness_csv, pkg / "07_Supplementary" / "robustness_metrics.csv")
    if not SOURCE_DATA.exists():
        raise FileNotFoundError(f"source data directory not found: {SOURCE_DATA}")
    dest = pkg / "07_Supplementary" / "Source_Data"
    dest.mkdir(parents=True, exist_ok=True)
    for src in sorted(SOURCE_DATA.glob("*.csv")):
        shutil.copy2(src, dest / src.name)

    (pkg / "Graphical_Abstract" / "README.md").write_text(
        "# Graphical Abstract\n\n"
        "The Graphical Abstract summarizes the ContextResidualMIL architecture and inference path. "
        "`Graphical_Abstract_CBC.pdf` is the preferred vector file; `Graphical_Abstract_CBC.png` is "
        "provided as an alternative and has a landscape aspect ratio with width well above 1328 pixels.\n",
        encoding="utf-8",
    )
    (pkg / "07_Supplementary" / "README.md").write_text(
        "# Supplementary Files\n\n"
        "- `Supplementary_Materials_CBC.docx` — combined supplementary document with Supplementary Figure S1, Table C.1, and the file inventory.\n"
        "- `Figure_S1.pdf` and `Figure_S1.png` — standalone inference-time robustness figure.\n"
        "- `robustness_metrics.csv` — complete long-form metrics for all perturbation conditions.\n"
        "- `Source_Data/` — numeric source data underlying Figures 2–5 and Supplementary Figure S1.\n",
        encoding="utf-8",
    )

    readme = f"""# CBC Submission Package

This folder contains the submission materials for:

**{TITLE}**

Authors: {AUTHORS_PLAIN}<br>
Affiliation: {AFFILIATION}

## Contents

- `01_Manuscript/Manuscript_CBC.docx` — English manuscript in CBC style with embedded figures, editable tables, native Word equations, author–year citations, declarations, references, and appendices.
- `02_Title_Page/Title_Page_CBC.docx` — title page with superscript affiliations, corresponding-author designation, and author-contact placeholders.
- `03_Cover_Letter/Cover_Letter_CBC.docx` — cover letter draft.
- `04_Highlights/Highlights_CBC.docx` — five highlights, each ≤85 characters including spaces.
- `05_Declarations/Declarations_CBC.docx` — CRediT, competing interest, funding placeholder, Scheme C data statement, AI-use disclosure, acknowledgements, and contact details.
- `06_Figures/` — Figures 1–5 as separate PDF and PNG files with standard logical names, plus standalone captions.
- `Graphical_Abstract/` — separate PDF and PNG Graphical Abstract.
- `07_Supplementary/` — Supplementary Figure S1, Table C.1, robustness metrics, source-data CSVs, and a file inventory.
- `08_Checklists/` — submission checklist, author/reviewer template, placeholder list, and data-availability statement draft.

## Required before submission

Complete the items in `08_Checklists/Placeholders_to_Complete.md`. In particular, confirm e-mail addresses, ORCID, funding, competing-interest wording, the Scheme C reason for derived artifacts, and suggested reviewers. Choose the **Subscription / non-OA** route to avoid an APC.
"""
    (pkg / "README.md").write_text(readme, encoding="utf-8")

    manifest = """# Submission File Manifest

| File or folder | Purpose |
|---|---|
| `01_Manuscript/Manuscript_CBC.docx` | Editable English manuscript |
| `02_Title_Page/Title_Page_CBC.docx` | Title page and author details |
| `03_Cover_Letter/Cover_Letter_CBC.docx` | Cover letter |
| `04_Highlights/Highlights_CBC.docx` | Five journal highlights |
| `05_Declarations/Declarations_CBC.docx` | Declarations and author information |
| `06_Figures/Figure_1.pdf`–`Figure_5.pdf` | Preferred vector figure files |
| `06_Figures/Figure_1.png`–`Figure_5.png` | Raster figure alternatives (300 dpi) |
| `06_Figures/Figure_Captions_CBC.docx` | Standalone figure captions |
| `Graphical_Abstract/Graphical_Abstract_CBC.pdf` | Preferred Graphical Abstract |
| `Graphical_Abstract/Graphical_Abstract_CBC.png` | Raster Graphical Abstract alternative |
| `07_Supplementary/Supplementary_Materials_CBC.docx` | Combined supplementary document |
| `07_Supplementary/Figure_S1.pdf` | Supplementary Figure S1 |
| `07_Supplementary/Source_Data/` | Numeric source data for Figures 2–5 and Figure S1 |
| `07_Supplementary/robustness_metrics.csv` | Complete robustness metrics |
| `08_Checklists/Submission_Checklist.md` | Pre-submission checklist |
| `08_Checklists/Author_and_Reviewer_Info.md` | Author and reviewer template |
| `08_Checklists/Placeholders_to_Complete.md` | Items requiring author confirmation |
| `08_Checklists/Data_Availability_Statement_CBC.md` | Scheme C data-statement draft |
"""
    (pkg / "Submission_File_Manifest.md").write_text(manifest, encoding="utf-8")
    print("created CBC submission package:", pkg)


if __name__ == "__main__":
    main()