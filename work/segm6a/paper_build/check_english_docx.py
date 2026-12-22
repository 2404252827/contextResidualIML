from __future__ import annotations

import argparse
import json
import re
import zipfile
from pathlib import Path

from docx import Document

ROOT = Path(__file__).resolve().parents[1]
EXP = ROOT / "experiments"
PAPER_DIR = Path(r"C:\Users\86157\Desktop\NCU作业\论文")
DEFAULT_DOCX = PAPER_DIR / "投稿_CBC" / "Required_Upload" / "Manuscript_CBC.docx"


def pm(d):
    return f"{float(d['mean']):.4f} ± {float(d['std']):.4f}"


def pf(m, s):
    return f"{float(m):.4f} ± {float(s):.4f}"


def um(s):
    return s.replace("-", "−")


def cell(tb, r, c):
    return tb.rows[r].cells[c].text.strip().replace("\n", " ")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--docx", default=str(DEFAULT_DOCX))
    args = ap.parse_args()
    docx_path = Path(args.docx)
    doc = Document(docx_path)
    stats = json.loads((EXP / "final_analysis" / "paper_statistics.json").read_text(encoding="utf-8"))
    ablation = json.loads((EXP / "final_ablation" / "summary.json").read_text(encoding="utf-8"))
    gen = json.loads((EXP / "hepg2_pilot" / "generalization_analysis.json").read_text(encoding="utf-8"))
    ext = json.loads((EXP / "external_validation" / "hepg2_gse121942_control_matched.json").read_text(encoding="utf-8"))
    rob = json.loads((EXP / "robustness" / "robustness_summary.json").read_text(encoding="utf-8"))
    errors = []
    def check(cond, msg):
        if not cond:
            errors.append(msg)

    check(len(doc.inline_shapes) == 6, f"expected 6 figures, got {len(doc.inline_shapes)}")
    check(len(doc.tables) == 8, f"expected 8 tables, got {len(doc.tables)}")
    with zipfile.ZipFile(docx_path) as z:
        media = [n for n in z.namelist() if n.startswith("word/media/")]
        xml = z.read("word/document.xml").decode("utf-8")
    check(len(media) == 6, f"expected 6 media files, got {len(media)}")
    check(xml.count("<m:oMath") >= 50, f"expected OMML equations, got {xml.count('<m:oMath')}")
    check(xml.count("<m:acc") > 0 and xml.count("<m:nary") > 0 and "<m:f>" in xml, "missing OMML accents/n-ary/fraction")

    texts = [p.text for p in doc.paragraphs] + [c.text for tb in doc.tables for row in tb.rows for c in row.cells]
    all_text = "\n".join(texts)

    required_headings = [
        "Abstract", "1 Introduction", "2 Related Work", "3 Methods", "4 Results",
        "5 Discussion and Limitations", "6 Conclusions", "Declarations",
        "CRediT authorship contribution statement", "Declaration of competing interest",
        "Funding", "Data availability", "Use of AI-assisted technologies", "Acknowledgements",
        "References", "Appendix A. Evaluation details", "Appendix B. Supplementary tables",
        "Appendix C. Inference-time robustness",
    ]
    for h in required_headings:
        check(h in all_text, f"missing heading: {h}")
    check("This research received no specific grant from any funding agency" in all_text, "funding statement missing")
    check("no known competing financial interests" in all_text, "competing-interest statement missing")
    check("[To be completed by the authors.]" not in all_text, "funding placeholder remains")
    check("[Authors to confirm before submission.]" not in all_text, "competing-interest placeholder remains")
    for s in [
        "Xiang Li", "Derong Xu", "Nanchang University", "999 Xuefu Avenue",
        "Jiangxi 330031, China", "ncu_lixiang@163.com", "0009-0007-5283-0857",
        "xudr@ncu.edu.cn", "0000-0002-3991-6329",
        "https://github.com/2404252827/contextResidualIML",
        "intermediate derived artifacts that can be regenerated from the public raw datasets and analysis code",
    ]:
        check(s in all_text, f"missing author/data statement: {s}")
    check("generative AI-assisted tools for code documentation, language editing, manuscript drafting and formatting, and figure preparation" in all_text, "AI-use disclosure statement missing")
    check("[authors to complete" not in all_text, "Scheme C placeholder remains")
    check("[Authors to confirm" not in all_text, "AI disclosure placeholder remains")
    check("[to be completed]" not in all_text, "author e-mail or ORCID placeholder remains")
    check("[Date]" not in all_text, "submission date placeholder remains")

    ordered_paragraphs = [p.text.strip() for p in doc.paragraphs]
    abstract_idx = ordered_paragraphs.index("Abstract")
    keywords_idx = next(i for i, t in enumerate(ordered_paragraphs) if t.startswith("Keywords:"))
    abstract = " ".join(t for t in ordered_paragraphs[abstract_idx + 1:keywords_idx] if t)
    abstract_words = re.findall(r"\b[\wµμσΔα]+(?:[-’'][\w]+)*\b", abstract, re.UNICODE)
    check(150 <= len(abstract_words) <= 250, f"abstract word count outside 150-250: {len(abstract_words)}")
    check("{c:" not in abstract and "[" not in abstract, "abstract contains citation markers")

    keyword_line = ordered_paragraphs[keywords_idx]
    keywords = [k.strip() for k in keyword_line.split(":", 1)[1].split(";") if k.strip()]
    check(len(keywords) == 6, f"keyword count must be 6, got {len(keywords)}")
    check("robustness" not in keywords, "unexpected robustness keyword remains")
    for kw in keywords:
        check(" and " not in kw.lower() and " of " not in kw.lower(), f"keyword contains disallowed connector: {kw}")

    author_paragraph = next((p for p in doc.paragraphs if "Xiang Li" in p.text and "Derong Xu" in p.text and "Nanchang University" in p.text), None)
    check(author_paragraph is not None, "missing author/affiliation paragraph")
    if author_paragraph is not None:
        superscripts = [r.text for r in author_paragraph.runs if r.font.superscript]
        check(any("a" in t for t in superscripts) and any("*" in t for t in superscripts), "affiliation/corresponding superscripts missing")

    ref_start = ordered_paragraphs.index("References")
    appendix_start = next(i for i in range(ref_start + 1, len(ordered_paragraphs)) if ordered_paragraphs[i].startswith("Appendix A."))
    ref_entries = [t for t in ordered_paragraphs[ref_start + 1:appendix_start] if t]
    check(len(ref_entries) == 36, f"expected 36 author-year references, got {len(ref_entries)}")
    check(ref_entries and ref_entries[0].startswith("Boulias,"), "reference list does not start alphabetically with Boulias")
    check(ref_entries and ref_entries[-1].startswith("Zou,"), "reference list does not end alphabetically with Zou")
    check(not any(re.match(r"^\[\d+\]", t) for t in ref_entries), "numeric reference prefixes remain")
    ref_surnames = [re.match(r"^[^,]+", t).group(0).casefold() for t in ref_entries if re.match(r"^[^,]+", t)]
    check(ref_surnames == sorted(ref_surnames), "reference list is not alphabetically ordered")

    body_text = "\n".join(t for t in ordered_paragraphs if t)
    check("{c:" not in body_text, "unresolved citation placeholder")
    check(not re.findall(r"\[\d+(?:,\s*\d+)*\]", body_text), "numeric in-text citations remain")
    for citation in [
        "(Hendra et al., 2022)", "(Vaswani et al., 2017)",
        "(Garalde et al., 2018; Workman et al., 2019)",
        "(Zhang and Hamada, 2018; Zhou et al., 2016)",
    ]:
        check(citation in body_text, f"missing expected author-year citation: {citation}")
    check(len(re.findall(r"\([^()]*?(?:19|20)\d{2}[a-z]?\)", body_text)) >= 20, "too few author-year citations")

    main_eq_numbers = []
    appendix_eq_numbers = []
    for para in doc.paragraphs:
        if para._p.xpath(".//m:oMath"):
            t = para.text.strip()
            if re.fullmatch(r"\(\d+\)", t):
                main_eq_numbers.append(t)
            elif re.fullmatch(r"\([A-Z]\.\d+\)", t):
                appendix_eq_numbers.append(t)
    check(main_eq_numbers == [f"({i})" for i in range(1, 9)], f"main equation numbering mismatch: {main_eq_numbers}")
    check(appendix_eq_numbers == ["(A.1)"], f"appendix equation numbering mismatch: {appendix_eq_numbers}")

    table_labels = []
    for t in ordered_paragraphs:
        m = re.match(r"^(Table (?:[A-C]\.)?\d+\.)", t)
        if m:
            table_labels.append(m.group(1))
    expected_table_labels = [
        "Table 1.", "Table 2.", "Table 3.", "Table B.1.", "Table B.2.",
        "Table B.3.", "Table B.4.", "Table C.1.",
    ]
    check(table_labels == expected_table_labels, f"table numbering/order mismatch: {table_labels}")
    for stale_label in ["Table A1", "Table A2", "Table A3", "Table A4", "Table A5", "Table A.1", "Table A.2", "Table A.3", "Table A.4", "Table A.5"]:
        check(stale_label not in all_text, f"stale appendix table label remains: {stale_label}")

    check("TableGrid" not in xml, "Table Grid style remains")
    check("<w:shd" not in xml, "table shading remains")
    check('<w:left w:val="single"' not in xml and '<w:right w:val="single"' not in xml, "vertical table rules remain")
    check('<w:top w:val="single"' in xml and '<w:bottom w:val="single"' in xml, "horizontal table rules missing")
    check("Figure Figure" not in all_text and "Table Table" not in all_text, "duplicated Figure/Table prefixes")

    map_main = [("m6anet", 1), ("baseline_mlp", 2), ("baseline_cnn", 3), ("baseline_mlp_wide", 4), ("context_residual_final", 5)]
    t2 = doc.tables[1]
    for key, row in map_main:
        e = stats["main_table"][key]
        em = e["ensemble_metrics"]
        expected = [pm(e["single_roc"]), pm(e["single_pr"]), pf(e["ensemble_roc"], e["ensemble_roc_std"]), pf(e["ensemble_pr"], e["ensemble_pr_std"]), pm(em["f1"]), pm(em["mcc"])]
        got = [cell(t2, row, j) for j in range(1, 7)]
        check(got == expected, f"Table 2 {key} mismatch: {got} != {expected}")

    t3 = doc.tables[2]
    full_pr = float(stats["ablation"]["context_residual_final"]["ensemble_pr"]["mean"])
    ab_map = [("context_residual_final", None), ("without_segmentation", "without_segmentation"), ("without_transformer", "without_transformer"), ("without_consistency", "without_consistency")]
    for row, (key, comp) in enumerate(ab_map, 1):
        a = stats["ablation"][key]
        d = float(a["ensemble_pr"]["mean"]) - full_pr
        if comp is None:
            ds, cis = "0.0000", "—"
        else:
            ds = um(f"{d:.4f}")
            b = ablation["comparisons"][comp]["bootstrap_vs_main"]["delta_pr_auc"]
            cis = um(f"[{b['ci95_low']:+.4f}, {b['ci95_high']:+.4f}]")
        expected = [pm(a["single_roc"]), pm(a["single_pr"]), pm(a["ensemble_roc"]), pm(a["ensemble_pr"]), ds, cis]
        got = [cell(t3, row, j) for j in range(1, 7)]
        check(got == expected, f"Table 3 {key} mismatch: {got} != {expected}")

    t_a2 = doc.tables[4]
    for key, row in map_main:
        em = stats["main_table"][key]["ensemble_metrics"]
        expected = [pm(em["precision"]), pm(em["recall"]), pm(em["f1"]), pm(em["mcc"])]
        got = [cell(t_a2, row, j) for j in range(1, 5)]
        check(got == expected, f"Table B.2 {key} mismatch: {got} != {expected}")

    t_a3 = doc.tables[5]
    cov_labels = ["20-49", "50-99", "100-199", "200-+"]
    for row, ck in enumerate(cov_labels, 1):
        f = next(r for r in stats["coverage"]["final"] if r["coverage"] == ck)
        m = next(r for r in stats["coverage"]["m6anet"] if r["coverage"] == ck)
        expected = [f"{f['n_sites']:,}", str(f["n_positive"]), f"{f['roc_auc']:.4f}", f"{f['pr_auc']:.4f}", f"{m['roc_auc']:.4f}", f"{m['pr_auc']:.4f}"]
        got = [cell(t_a3, row, j) for j in range(1, 7)]
        check(got == expected, f"Table B.3 {ck} mismatch: {got} != {expected}")

    t_a4 = doc.tables[6]
    fm = stats["main_table"]["context_residual_final"]; mm = stats["main_table"]["m6anet"]; em = ext["summary"]["matched"]
    rows_a4 = [
        [pf(fm["ensemble_roc"], fm["ensemble_roc_std"]), pf(fm["ensemble_pr"], fm["ensemble_pr_std"]), pf(mm["ensemble_roc"], mm["ensemble_roc_std"]), pf(mm["ensemble_pr"], mm["ensemble_pr_std"])],
        [pm(em["final_ensemble_roc"]), pm(em["final_ensemble_pr"]), pm(em["m6anet_roc"]), pm(em["m6anet_pr"])],
        [pm(gen["zero_shot"]["context_residual"]["roc_auc"]), pm(gen["zero_shot"]["context_residual"]["pr_auc"]), pm(gen["zero_shot"]["m6anet"]["roc_auc"]), pm(gen["zero_shot"]["m6anet"]["pr_auc"])],
        [pm(gen["in_domain"]["context_residual"]["roc_auc"]), pm(gen["in_domain"]["context_residual"]["pr_auc"]), pm(gen["in_domain"]["m6anet"]["roc_auc"]), pm(gen["in_domain"]["m6anet"]["pr_auc"])],
    ]
    for row, expected in enumerate(rows_a4, 1):
        got = [cell(t_a4, row, j) for j in range(1, 5)]
        check(got == expected, f"Table B.4 row {row} mismatch: {got} != {expected}")

    t_a5 = doc.tables[7]
    panels = rob["panels"]
    methods = ["ContextResidualMIL", "m6Anet", "Wide MLP (parameter-matched)"]
    def row_for(panel, xval):
        p = panels[panel]; idx = p["x"].index(xval)
        vals = [pm({"mean": p["methods"][m]["pr_auc_mean"][idx], "std": p["methods"][m]["pr_auc_std"][idx]}) for m in methods]
        return vals + [um(f"{p['methods']['ContextResidualMIL']['delta_pr_mean'][idx]:.4f}")]
    expected_rows = [row_for("read_subsampling", 20), row_for("read_subsampling", 10), row_for("read_subsampling", 5), row_for("gaussian_noise", 0.20), row_for("flank_dropout", 0.50)]
    expected_rows[0][-1] = "—"
    for row, expected in enumerate(expected_rows, 1):
        got = [cell(t_a5, row, j) for j in range(1, 5)]
        check(got == expected, f"Table C.1 row {row} mismatch: {got} != {expected}")

    must_contain = ["0.9390 ± 0.0010", "0.5369 ± 0.0022", "0.9198 ± 0.0007", "0.4833 ± 0.0040", "0.8627 ± 0.0018", "0.3437 ± 0.0036", "+0.0547", "+0.0382", "+0.0719", "0.6768 ± 0.0023", "0.3141 ± 0.0021", "0.5628 ± 0.0046", "0.1967 ± 0.0049", "0.4999 ± 0.0062", "0.5360 ± 0.0031", "Supplementary Figure S1"]
    for s in must_contain:
        check(s in all_text, f"missing expected text: {s}")
    for s in ["0.9379", "0.5306", "0.5584", "0.5441", "0.5504", "0.5315", "0.5240", "0.5237", "0.5283"]:
        check(s not in all_text, f"stale number present: {s}")

    check("$" not in all_text, "unresolved $ delimiter")
    bad = []
    for text in texts:
        for m in re.finditer(r"\S*[\^_]\S*", text):
            tok = m.group(0).strip(".,;:()[]")
            if "paper_statistics.json" in tok or "n_reads" in tok or "avg_loss" in tok or "@" in tok:
                continue
            bad.append(tok)
    check(not bad, f"raw math tokens remain: {bad[:10]}")

    if errors:
        print("ENGLISH_DOCX_CHECK: FAIL")
        for e in errors:
            print(" -", e)
        raise SystemExit(1)
    print("ENGLISH_DOCX_CHECK: PASS")
    print(f"docx={docx_path} paragraphs={len(doc.paragraphs)} tables={len(doc.tables)} images={len(doc.inline_shapes)} refs={len(ref_entries)} omath={xml.count('<m:oMath')}")


if __name__ == "__main__":
    main()