from __future__ import annotations

import argparse
import shutil
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt, Cm
from PIL import Image

from build_docx_common import add_marked_text, add_table as add_cbc_table

PAPER_DIR = Path(r"C:\Users\86157\Desktop\NCU作业\论文")
REQUIRED_UPLOAD_DIR = PAPER_DIR / "投稿_CBC" / "Required_Upload"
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


def remove_legacy_package_directories(pkg: Path):
    """Remove only the known legacy subfolders after validating they are inside pkg."""
    root = pkg.resolve()
    legacy_dirs = [
        "01_Manuscript", "02_Title_Page", "03_Cover_Letter", "04_Highlights",
        "05_Declarations", "06_Figures", "07_Supplementary", "08_Checklists",
        "Graphical_Abstract",
    ]
    for rel in legacy_dirs:
        target = (pkg / rel).resolve()
        if target == root or not target.is_relative_to(root):
            raise ValueError(f"refusing to clean unsafe package path: {target}")
        if not target.exists():
            continue
        children = sorted(target.rglob("*"), key=lambda x: len(x.parts), reverse=True)
        for child in children:
            if child.is_symlink() or child.is_file():
                child.unlink()
            elif child.is_dir():
                child.rmdir()
        target.rmdir()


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
    para(doc, "This work fits the scope of Computational Biology and Chemistry because it develops and critically evaluates a computational method for nanopore RNA modification detection, with transparent reporting of component contributions, calibration, external generalization, and limitations. The manuscript has not been published elsewhere and is not under consideration by another journal. All authors have read and approved the submitted version and agree to its submission.", space_after=8)
    para(doc, "Suggested reviewers can be provided in the submission system. Code, figure-generation scripts, source data underlying the figures, and summary result files are publicly available at https://github.com/2404252827/contextResidualIML. The authors declare no competing interests.", space_after=12)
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
    para(doc, "The authors declare that they have no known competing financial interests or personal relationships that could have appeared to influence the work reported in this paper.")
    heading(doc, "Funding")
    para(doc, "This research received no specific grant from any funding agency in the public, commercial, or not-for-profit sectors.")
    heading(doc, "Data availability")
    para(doc, "All primary datasets analyzed in this study are publicly available from the m6Anet project and SG-NEx (HCT116 and HepG2 processed data), m6A-Atlas, and NCBI GEO accession GSE121942 (external labels). Code, figure-generation scripts, source data underlying Figures 2–5 and Supplementary Figure S1, and summary result files are publicly available at https://github.com/2404252827/contextResidualIML. Derived caches, model checkpoints, and full intermediate experiment outputs were not deposited in a third-party repository because they are intermediate derived artifacts that can be regenerated from the public raw datasets and analysis code, and they are not required to verify the published summary results. They are available from the corresponding author upon reasonable request.")
    heading(doc, "Use of AI-assisted technologies")
    para(doc, "During the preparation of this work, the authors used generative AI-assisted tools for code documentation, language editing, manuscript drafting and formatting, and figure preparation. After using these tools, the authors reviewed and edited all content and take full responsibility for the final manuscript.")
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
    internal = pkg / "Internal_Checklists"
    internal.mkdir(parents=True, exist_ok=True)
    checklist = """# CBC 投稿检查清单

## 投稿前必须完成
- [ ] 填写通讯作者徐德荣的邮箱和 ORCID。
- [x] 第一作者李响信息已记录：ncu_lixiang@163.com；0009-0007-5283-0857。
- [x] 单位和通信地址已确认：Nanchang University, 999 Xuefu Avenue, Honggutan District, Nanchang, Jiangxi 330031, China。
- [x] 基金声明已确认：无专项基金或其他资助。
- [x] 利益冲突声明已确认：无利益冲突。
- [x] 所有作者确认同意最终稿件及其投稿。
- [x] 稿件状态已确认：未发表，且未在其他期刊同时投稿。
- [x] AI 使用声明措辞已确认，并已写入稿件和 Declarations。
- [x] Scheme C 原因已写入：衍生缓存与 checkpoint 可由公开原始数据和代码重生成，并在合理请求下提供。
- [ ] 填写 Cover Letter 中的投稿日期。
- [ ] 填写 5–8 位推荐审稿人。
- [ ] 确认 Graphical Abstract 和图件不含需要第三方许可的材料。

## 格式检查已完成
- [x] 摘要不超过 250 词，且无引用。
- [x] 7 个英文关键词，不含违规的 “and” 或 “of” 组合。
- [x] 5 条 Highlights，每条不超过 85 个字符（含空格）。
- [x] 公式可编辑，编号为 (1)–(8)，附录公式为 (A.1)。
- [x] 表格可编辑，编号为 Tables 1–3、B.1–B.4 和 C.1，无竖线和阴影。
- [x] 图片按 Figure_1–Figure_5 和 Figure_S1 提供独立文件。
- [x] 正文采用 author–year 引用，参考文献按字母顺序排列，共 36 篇。
- [x] Graphical Abstract 单独提供，横向且宽度大于 1328 像素。
- [x] Declarations、CRediT、Acknowledgements 和 Scheme C 数据声明已包含。

## 期刊与出版模式
- [ ] 投稿至 Computational Biology and Chemistry（Elsevier）。
- [ ] 选择 Subscription / non-OA 模式，避免误选 Gold Open Access。
- [ ] 核对当前 Guide for Authors 中的版面费和彩图费。

## `Required_Upload/`：必须上传
- [ ] `Manuscript_CBC.docx` — 英文主稿。
- [ ] `Title_Page_CBC.docx` — 标题页和作者信息。
- [ ] `Cover_Letter_CBC.docx` — Cover Letter。
- [ ] `Highlights_CBC.docx` — 5 条 Highlights。
- [ ] `Graphical_Abstract_CBC.pdf` — 首选 Graphical Abstract。
- [ ] `Figure_1.pdf`–`Figure_5.pdf` — 5 张主图的首选矢量文件。
- [ ] `Supplementary_Materials_CBC.docx` — 合并补充材料。

## `Optional_Upload/`：系统要求时再上传
- [ ] `Declarations_CBC.docx` — 独立声明文件；正文中也已包含。
- [ ] `Figure_Captions_CBC.docx` — 独立图注；正文中也已包含。
- [ ] `Graphical_Abstract_CBC.png` — Graphical Abstract 的位图备用格式。
- [ ] `Figure_1.png`–`Figure_5.png` — 主图的位图备用格式。
- [ ] `Figure_S1.pdf` / `Figure_S1.png` — 独立 Supplementary Figure S1。
- [ ] `Source_Data/` — 图 2–5 和补充图 S1 的数值源数据。
- [ ] `robustness_metrics.csv` — 完整鲁棒性指标。

## 内部文件（不要上传）
- [ ] `投稿包说明.md`
- [ ] `文件清单.md`
- [ ] `Internal_Checklists/`

## 投稿系统检查
- [ ] 核对作者顺序：李响（第一作者）、徐德荣（通讯作者）。
- [ ] 确认通讯作者标记正确。
- [ ] 将最终摘要、关键词和 Highlights 粘贴到投稿系统。
- [ ] 确认 GitHub 仓库可公开访问：https://github.com/2404252827/contextResidualIML
- [ ] 确认系统中的图号和表号与稿件一致。
- [ ] 确认 Cover Letter 致编辑且所有陈述准确。
- [ ] 提交前查看系统生成的投稿 PDF。
"""
    (internal / "投稿检查清单.md").write_text(checklist, encoding="utf-8")

    info = f"""# 作者与审稿人信息

## 作者

| 顺序 | 姓名 | 角色 | 单位 | 邮箱 | ORCID |
|---:|---|---|---|---|---|
| 1 | 李响 | 第一作者 | {AFFILIATION} | {FIRST_AUTHOR_EMAIL} | {FIRST_AUTHOR_ORCID} |
| 2 | 徐德荣 | 通讯作者 | {AFFILIATION} | [待补充] | [待补充] |

## 推荐审稿人（待作者补充）

| # | 姓名 | 单位 | 邮箱 | 专长 | 是否存在利益冲突 |
|---:|---|---|---|---|---|
| 1 |  |  |  |  |  |
| 2 |  |  |  |  |  |
| 3 |  |  |  |  |  |
| 4 |  |  |  |  |  |
| 5 |  |  |  |  |  |

说明：
- 建议提供 5–8 位独立审稿人，专长覆盖 nanopore direct RNA sequencing、m6A detection、RNA modification 或 multiple-instance learning。
- 避免推荐合作者、近期共同作者和同单位人员。
- 投稿前核实审稿人的机构邮箱。

## 投稿联系人

- 通讯作者：徐德荣。
- 单位：{AFFILIATION}。
- 邮箱：[待补充]。
"""
    (internal / "作者与审稿人信息.md").write_text(info, encoding="utf-8")

    placeholders = """# 仍需作者补充的信息

1. 通讯作者徐德荣的邮箱和 ORCID。
2. 5–8 位推荐审稿人。
3. Cover Letter 中的投稿日期。

以上三项完成后即可上传投稿；其余 CBC 格式项目已准备完毕。
"""
    (internal / "待补信息.md").write_text(placeholders, encoding="utf-8")

    data_statement = """# 数据可用性声明（CBC Scheme C）

本研究使用的主要原始数据集均来自公开来源：m6Anet 项目和 SG-NEx（HCT116 与 HepG2 processed data）、m6A-Atlas，以及 NCBI GEO accession GSE121942（外部标签）。代码、图件生成脚本、图 2–5 与 Supplementary Figure S1 的源数据，以及汇总结果文件已公开于 https://github.com/2404252827/contextResidualIML。

衍生缓存、模型 checkpoint 和完整中间实验输出未存入第三方公共仓库，原因是这些材料属于中间派生结果，可由公开原始数据和分析代码重新生成，且不是核验已发表汇总结果的必需材料。这些材料可在合理请求下向通讯作者索取。

**Scheme C 说明：** CBC 适用的研究数据政策要求公开存缴数据并给出链接；无法存缴时需说明原因。本声明已列出公开数据和代码链接，并给出了衍生材料的未存缴原因。
"""
    (internal / "数据可用性声明_SchemeC.md").write_text(data_statement, encoding="utf-8")



def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--package-dir", default=str(DEFAULT_PACKAGE))
    args = ap.parse_args()
    pkg = Path(args.package_dir)
    pkg.mkdir(parents=True, exist_ok=True)
    remove_legacy_package_directories(pkg)
    root = pkg.resolve()
    legacy_files = [
        "README.md", "Submission_File_Manifest.md",
        "Internal_Checklists/Submission_Checklist.md",
        "Internal_Checklists/Author_and_Reviewer_Info.md",
        "Internal_Checklists/Placeholders_to_Complete.md",
        "Internal_Checklists/Data_Availability_Statement_CBC.md",
    ]
    for rel in legacy_files:
        target = (pkg / rel).resolve()
        if not target.is_relative_to(root):
            raise ValueError(f"refusing to clean unsafe package file: {target}")
        if target.exists():
            target.unlink()

    required_dir = pkg / "Required_Upload"
    optional_dir = pkg / "Optional_Upload"
    internal_dir = pkg / "Internal_Checklists"
    for directory in (required_dir, optional_dir, internal_dir):
        directory.mkdir(parents=True, exist_ok=True)

    manuscript = required_dir / "Manuscript_CBC.docx"
    if not manuscript.exists():
        raise FileNotFoundError(
            "Canonical manuscript not found. Run build_english_docx.py first or place "
            f"Manuscript_CBC.docx in {required_dir}: {manuscript}"
        )

    make_title_page(required_dir / "Title_Page_CBC.docx")
    make_cover_letter(required_dir / "Cover_Letter_CBC.docx")
    make_highlights(required_dir / "Highlights_CBC.docx")
    make_declarations(optional_dir / "Declarations_CBC.docx")
    make_figure_captions(optional_dir / "Figure_Captions_CBC.docx")
    make_supplementary_docx(required_dir / "Supplementary_Materials_CBC.docx")
    write_checklists(pkg)

    figure_map = [
        ("Figure_1_architecture", "Figure_1"),
        ("Figure_2_main_performance", "Figure_2"),
        ("Figure_3_ablation", "Figure_3"),
        ("Figure_4_coverage_calibration", "Figure_4"),
        ("Figure_5_external_validation", "Figure_5"),
    ]
    for src_stem, dst_stem in figure_map:
        src_pdf = FIG_PDF / f"{src_stem}.pdf"
        src_png = FIG_PNG / f"{src_stem}.png"
        if not src_pdf.exists() or not src_png.exists():
            raise FileNotFoundError(f"missing figure source: {src_pdf} / {src_png}")
        shutil.copy2(src_pdf, required_dir / f"{dst_stem}.pdf")
        copy_png_with_dpi(src_png, optional_dir / f"{dst_stem}.png")

    ga_png_source = FIG_PNG / "Figure_1_architecture.png"
    ga_pdf_source = FIG_PDF / "Figure_1_architecture.pdf"
    with Image.open(ga_png_source) as im:
        if im.width < 1328 or im.width < im.height:
            raise ValueError(f"Graphical Abstract image must be landscape and at least 1328 px wide: {im.size}")
    shutil.copy2(ga_pdf_source, required_dir / "Graphical_Abstract_CBC.pdf")
    copy_png_with_dpi(ga_png_source, optional_dir / "Graphical_Abstract_CBC.png")

    supp_pdf = FIG_PDF / "Figure_S1_robustness.pdf"
    supp_png = FIG_PNG / "Figure_S1_robustness.png"
    if not supp_pdf.exists() or not supp_png.exists():
        raise FileNotFoundError("missing Supplementary Figure S1 source")
    shutil.copy2(supp_pdf, optional_dir / "Figure_S1.pdf")
    copy_png_with_dpi(supp_png, optional_dir / "Figure_S1.png")

    robustness_csv = ROBUSTNESS_DIR / "robustness_metrics.csv"
    if robustness_csv.exists():
        shutil.copy2(robustness_csv, optional_dir / "robustness_metrics.csv")
    if not SOURCE_DATA.exists():
        raise FileNotFoundError(f"source data directory not found: {SOURCE_DATA}")
    dest = optional_dir / "Source_Data"
    dest.mkdir(parents=True, exist_ok=True)
    for src in sorted(SOURCE_DATA.glob("*.csv")):
        shutil.copy2(src, dest / src.name)

    readme = f"""# CBC 投稿包说明

本文件夹存放《{TITLE}》的 CBC 投稿材料。

作者：{AUTHORS_PLAIN}<br>
单位：{AFFILIATION}

## `Required_Upload/`：必须上传

- `Manuscript_CBC.docx` — 唯一正式英文主稿，后续修改直接以这份文件为准。
- `Title_Page_CBC.docx` — 标题页、作者单位和通讯作者信息。
- `Cover_Letter_CBC.docx` — Cover Letter。
- `Highlights_CBC.docx` — 5 条 Highlights，每条不超过 85 个字符。
- `Graphical_Abstract_CBC.pdf` — 首选 Graphical Abstract。
- `Figure_1.pdf`–`Figure_5.pdf` — 5 张主图的首选矢量文件。
- `Supplementary_Materials_CBC.docx` — 合并补充材料，包含 Supplementary Figure S1、Table C.1 和补充文件说明。

## `Optional_Upload/`：系统要求时再上传

- `Declarations_CBC.docx` — 独立声明文件；正文中也已包含。
- `Figure_Captions_CBC.docx` — 独立图注；正文中也已包含。
- `Graphical_Abstract_CBC.png` — Graphical Abstract 的位图备用格式。
- `Figure_1.png`–`Figure_5.png` — 主图的位图备用格式。
- `Figure_S1.pdf` / `Figure_S1.png` — 独立 Supplementary Figure S1。
- `Source_Data/` — 图 2–5 和补充图 S1 的数值源数据。
- `robustness_metrics.csv` — 完整鲁棒性指标。

同一张图不要同时上传 PDF 和 PNG。下面的内部文件不要上传。

## `Internal_Checklists/`：不要上传

- `投稿检查清单.md` — 投稿前核对清单。
- `作者与审稿人信息.md` — 作者和推荐审稿人模板。
- `待补信息.md` — 仍需作者补充的项目。
- `数据可用性声明_SchemeC.md` — Scheme C 数据可用性声明。

## 投稿前仍需完成

请查看 `Internal_Checklists/待补信息.md`。目前只需补充通讯作者徐德荣的邮箱和 ORCID、推荐审稿人，以及 Cover Letter 的投稿日期。投稿系统中请选择 **Subscription / non-OA** 模式。
"""
    (pkg / "投稿包说明.md").write_text(readme, encoding="utf-8")

    manifest = """# 投稿文件清单

| 类别 | 路径 | 用途 |
|---|---|---|
| 必须上传 | `Required_Upload/Manuscript_CBC.docx` | 唯一正式英文主稿 |
| 必须上传 | `Required_Upload/Title_Page_CBC.docx` | 标题页和作者信息 |
| 必须上传 | `Required_Upload/Cover_Letter_CBC.docx` | Cover Letter |
| 必须上传 | `Required_Upload/Highlights_CBC.docx` | 5 条 Highlights |
| 必须上传 | `Required_Upload/Graphical_Abstract_CBC.pdf` | 首选 Graphical Abstract |
| 必须上传 | `Required_Upload/Figure_1.pdf`–`Figure_5.pdf` | 5 张主图的首选矢量文件 |
| 必须上传 | `Required_Upload/Supplementary_Materials_CBC.docx` | 合并补充材料 |
| 可选上传 | `Optional_Upload/Declarations_CBC.docx` | 独立声明文件 |
| 可选上传 | `Optional_Upload/Figure_Captions_CBC.docx` | 独立图注 |
| 可选上传 | `Optional_Upload/Graphical_Abstract_CBC.png` | Graphical Abstract 位图备用格式 |
| 可选上传 | `Optional_Upload/Figure_1.png`–`Figure_5.png` | 主图位图备用格式 |
| 可选上传 | `Optional_Upload/Figure_S1.pdf` / `Figure_S1.png` | 独立 Supplementary Figure S1 |
| 可选上传 | `Optional_Upload/Source_Data/` | 数值源数据 |
| 可选上传 | `Optional_Upload/robustness_metrics.csv` | 完整鲁棒性指标 |
| 本地说明 | `投稿包说明.md` | 投稿包总览；不要上传 |
| 本地说明 | `文件清单.md` | 文件清单；不要上传 |
| 本地检查 | `Internal_Checklists/` | 本地检查与作者信息；不要上传 |
"""
    (pkg / "文件清单.md").write_text(manifest, encoding="utf-8")
    print("created CBC submission package:", pkg)


if __name__ == "__main__":
    main()