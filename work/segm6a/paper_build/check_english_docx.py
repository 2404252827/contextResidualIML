from __future__ import annotations

import argparse
import json
import re
import zipfile
from pathlib import Path

from docx import Document

ROOT = Path(__file__).resolve().parents[1]
EXP = ROOT / "experiments"
ARTICLE_DIR = Path(r"C:\Users\86157\Desktop\NCU作业\论文\文章")
DEFAULT_DOCX = ARTICLE_DIR / "论文初稿_英文_CBC.docx"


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

    for h in ["Abstract", "1 Introduction", "2 Related Work", "3 Methods", "4 Results", "5 Discussion and Limitations", "6 Conclusions", "Declarations", "Appendix A. Evaluation details", "Appendix B. Supplementary tables", "Appendix C. Inference-time robustness"]:
        check(h in all_text, f"missing heading: {h}")
    for s in ["Xiang Li", "Derong Xu", "Nanchang University", "https://github.com/2404252827/contextResidualIML"]:
        check(s in all_text, f"missing author/data statement: {s}")

    ref_nums = []
    for p in doc.paragraphs:
        m = re.match(r"^\[(\d+)\]\s", p.text.strip())
        if m:
            ref_nums.append(int(m.group(1)))
    check(ref_nums == list(range(1, 37)), f"reference numbering not 1..36: {len(ref_nums)}")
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
        check(got == expected, f"Table A2 {key} mismatch: {got} != {expected}")

    t_a3 = doc.tables[5]
    cov_labels = ["20-49", "50-99", "100-199", "200-+"]
    for row, ck in enumerate(cov_labels, 1):
        f = next(r for r in stats["coverage"]["final"] if r["coverage"] == ck)
        m = next(r for r in stats["coverage"]["m6anet"] if r["coverage"] == ck)
        expected = [f"{f['n_sites']:,}", str(f["n_positive"]), f"{f['roc_auc']:.4f}", f"{f['pr_auc']:.4f}", f"{m['roc_auc']:.4f}", f"{m['pr_auc']:.4f}"]
        got = [cell(t_a3, row, j) for j in range(1, 7)]
        check(got == expected, f"Table A3 {ck} mismatch: {got} != {expected}")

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
        check(got == expected, f"Table A4 row {row} mismatch: {got} != {expected}")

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
        check(got == expected, f"Table A5 row {row} mismatch: {got} != {expected}")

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
            if "paper_statistics.json" in tok or "n_reads" in tok or "avg_loss" in tok:
                continue
            bad.append(tok)
    check(not bad, f"raw math tokens remain: {bad[:10]}")

    if errors:
        print("ENGLISH_DOCX_CHECK: FAIL")
        for e in errors:
            print(" -", e)
        raise SystemExit(1)
    print("ENGLISH_DOCX_CHECK: PASS")
    print(f"docx={docx_path} paragraphs={len(doc.paragraphs)} tables={len(doc.tables)} images={len(doc.inline_shapes)} refs={len(ref_nums)} omath={xml.count('<m:oMath')}")


if __name__ == "__main__":
    main()