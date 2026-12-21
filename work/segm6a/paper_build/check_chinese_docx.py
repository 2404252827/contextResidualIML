from __future__ import annotations

import argparse
import json
import re
import sys
import zipfile
from pathlib import Path

from docx import Document

ROOT = Path(__file__).resolve().parents[1]
EXP = ROOT / "experiments"
ARTICLE_DIR = Path(r"C:\Users\86157\Desktop\NCU作业\论文\文章")
DEFAULT_DOCX = ARTICLE_DIR / "ContextResidualMIL_Manuscript_CN.docx"


def pm(d: dict) -> str:
    return f"{float(d['mean']):.4f} ± {float(d['std']):.4f}"


def pf(mean: float, std: float) -> str:
    return f"{float(mean):.4f} ± {float(std):.4f}"


def um(s: str) -> str:
    return s.replace("-", "−")


def cell(tb, r, c):
    return tb.rows[r].cells[c].text.strip().replace("\n", " ")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--docx", default=str(DEFAULT_DOCX))
    args = parser.parse_args()
    docx_path = Path(args.docx)
    doc = Document(docx_path)
    stats = json.loads((EXP / "final_analysis" / "paper_statistics.json").read_text(encoding="utf-8"))
    ablation = json.loads((EXP / "final_ablation" / "summary.json").read_text(encoding="utf-8"))
    gen = json.loads((EXP / "hepg2_pilot" / "generalization_analysis.json").read_text(encoding="utf-8"))
    ext = json.loads((EXP / "external_validation" / "hepg2_gse121942_control_matched.json").read_text(encoding="utf-8"))
    rob = json.loads((EXP / "robustness" / "robustness_summary.json").read_text(encoding="utf-8"))

    errors = []

    def check(cond: bool, msg: str) -> None:
        if not cond:
            errors.append(msg)

    # Structure
    check(len(doc.inline_shapes) == 6, f"expected 6 figures, got {len(doc.inline_shapes)}")
    check(len(doc.tables) == 8, f"expected 8 tables, got {len(doc.tables)}")
    with zipfile.ZipFile(docx_path) as z:
        media = [n for n in z.namelist() if n.startswith("word/media/")]
        doc_xml = z.read("word/document.xml").decode("utf-8")
    check(len(media) == 6, f"expected 6 embedded media files, got {len(media)}")
    omml_count = doc_xml.count("<m:oMath")
    check(omml_count >= 50, f"expected native OMML equations (>=50), got {omml_count}")
    check(doc_xml.count("<m:acc") > 0 and doc_xml.count("<m:nary") > 0 and "<m:f>" in doc_xml,
          "native OMML structures (accents/n-ary/fraction) not found")

    texts = [p.text for p in doc.paragraphs] + [
        c.text for tb in doc.tables for row in tb.rows for c in row.cells
    ]
    all_text = "\n".join(texts)

    required_headings = [
        "摘要", "1 引言", "2 相关工作", "3 方法", "4 实验", "5 讨论与局限性", "6 结论",
        "4.4 消融实验", "4.6 HepG2 系统泛化分析", "4.7 机制控制与推理期鲁棒性",
        "4.8 证据总结", "附录A 评估细节", "附录B 补充表格", "附录C 推理期鲁棒性",
    ]
    for h in required_headings:
        check(h in all_text, f"missing heading: {h}")

    # References 1..36 contiguous
    ref_nums = []
    for p in doc.paragraphs:
        m = re.match(r"^\[(\d+)\]\s", p.text.strip())
        if m:
            ref_nums.append(int(m.group(1)))
    check(ref_nums == list(range(1, 37)), f"reference numbering not 1..36: count={len(ref_nums)}")

    # Table row counts
    expected_rows = [17, 6, 5, 6, 6, 5, 5, 6]
    check([len(tb.rows) for tb in doc.tables] == expected_rows,
          f"table row counts {[len(tb.rows) for tb in doc.tables]} != {expected_rows}")

    # Table 2: main results
    map_main = [
        ("m6Anet", "m6anet"),
        ("固定窗口 MLP MIL", "baseline_mlp"),
        ("固定窗口 CNN MIL", "baseline_cnn"),
        ("宽 MLP MIL（参数匹配）", "baseline_mlp_wide"),
        ("ContextResidualMIL", "context_residual_final"),
    ]
    t2 = doc.tables[1]
    for i, (label, key) in enumerate(map_main, 1):
        e = stats["main_table"][key]
        em = e["ensemble_metrics"]
        expected = [
            label, pm(e["single_roc"]), pm(e["single_pr"]),
            pf(e["ensemble_roc"], e["ensemble_roc_std"]),
            pf(e["ensemble_pr"], e["ensemble_pr_std"]),
            pm(em["f1"]), pm(em["mcc"]),
        ]
        got = [cell(t2, i, j) for j in range(7)]
        check(got == expected, f"Table 2 row {label} mismatch: got={got} expected={expected}")

    # Table 3: ablation
    ab_map = [
        ("ContextResidualMIL（完整）", "context_residual_final", None),
        ("w/o segmentation", "without_segmentation", "without_segmentation"),
        ("w/o Transformer", "without_transformer", "without_transformer"),
        ("w/o consistency", "without_consistency", "without_consistency"),
    ]
    t3 = doc.tables[2]
    full_pr = float(stats["ablation"]["context_residual_final"]["ensemble_pr"]["mean"])
    for i, (label, key, comp_key) in enumerate(ab_map, 1):
        a = stats["ablation"][key]
        dpr = float(a["ensemble_pr"]["mean"]) - full_pr
        if comp_key is None:
            dpr_s, ci_s = "0.0000", "—"
        else:
            dpr_s = um(f"{dpr:.4f}")
            b = ablation["comparisons"][comp_key]["bootstrap_vs_main"]["delta_pr_auc"]
            ci_s = um(f"[{b['ci95_low']:+.4f}, {b['ci95_high']:+.4f}]")
        expected = [label, pm(a["single_roc"]), pm(a["single_pr"]),
                    pm(a["ensemble_roc"]), pm(a["ensemble_pr"]), dpr_s, ci_s]
        got = [cell(t3, i, j) for j in range(7)]
        check(got == expected, f"Table 3 row {label} mismatch: got={got} expected={expected}")

    # Table A2 (doc.tables[4]) threshold metrics
    t_a2 = doc.tables[4]
    for i, (label, key) in enumerate(map_main, 1):
        em = stats["main_table"][key]["ensemble_metrics"]
        expected = [label, pm(em["precision"]), pm(em["recall"]), pm(em["f1"]), pm(em["mcc"])]
        got = [cell(t_a2, i, j) for j in range(5)]
        check(got == expected, f"Table A2 row {label} mismatch: got={got} expected={expected}")

    # Table A3 coverage
    t_a3 = doc.tables[5]
    cov_labels = ["20-49", "50-99", "100-199", "200-+"]
    cov_display = ["20–49", "50–99", "100–199", "200+"]
    for i, (ck, disp) in enumerate(zip(cov_labels, cov_display), 1):
        f = next(r for r in stats["coverage"]["final"] if r["coverage"] == ck)
        m = next(r for r in stats["coverage"]["m6anet"] if r["coverage"] == ck)
        expected = [disp, f"{f['n_sites']:,}", str(f["n_positive"]),
                    f"{f['roc_auc']:.4f}", f"{f['pr_auc']:.4f}",
                    f"{m['roc_auc']:.4f}", f"{m['pr_auc']:.4f}"]
        got = [cell(t_a3, i, j) for j in range(7)]
        check(got == expected, f"Table A3 row {disp} mismatch: got={got} expected={expected}")

    # Table A4 internal/external settings
    t_a4 = doc.tables[6]
    fm = stats["main_table"]["context_residual_final"]
    mm = stats["main_table"]["m6anet"]
    em = ext["summary"]["matched"]
    rows_a4 = [
        ["HCT116 内部", pf(fm["ensemble_roc"], fm["ensemble_roc_std"]), pf(fm["ensemble_pr"], fm["ensemble_pr_std"]),
         pf(mm["ensemble_roc"], mm["ensemble_roc_std"]), pf(mm["ensemble_pr"], mm["ensemble_pr_std"])],
        ["HepG2 外部全量，零样本", pm(em["final_ensemble_roc"]), pm(em["final_ensemble_pr"]),
         pm(em["m6anet_roc"]), pm(em["m6anet_pr"])],
        ["HepG2 5-seed pilot，零样本", pm(gen["zero_shot"]["context_residual"]["roc_auc"]), pm(gen["zero_shot"]["context_residual"]["pr_auc"]),
         pm(gen["zero_shot"]["m6anet"]["roc_auc"]), pm(gen["zero_shot"]["m6anet"]["pr_auc"])],
        ["HepG2 5-seed pilot，域内", pm(gen["in_domain"]["context_residual"]["roc_auc"]), pm(gen["in_domain"]["context_residual"]["pr_auc"]),
         pm(gen["in_domain"]["m6anet"]["roc_auc"]), pm(gen["in_domain"]["m6anet"]["pr_auc"])],
    ]
    for i, expected in enumerate(rows_a4, 1):
        got = [cell(t_a4, i, j) for j in range(5)]
        check(got == expected, f"Table A4 row {i} mismatch: got={got} expected={expected}")

    # Table A5 robustness summary
    t_a5 = doc.tables[7]
    panels = rob["panels"]
    methods = ["ContextResidualMIL", "m6Anet", "Wide MLP (parameter-matched)"]
    def row_for(panel_name, xval, label):
        p = panels[panel_name]
        idx = p["x"].index(xval)
        vals = [pm({"mean": p["methods"][m]["pr_auc_mean"][idx], "std": p["methods"][m]["pr_auc_std"][idx]}) for m in methods]
        d = p["methods"]["ContextResidualMIL"]["delta_pr_mean"][idx]
        return [label] + vals + [um(f"{d:.4f}")]
    rows_a5 = [
        row_for("read_subsampling", 20, "Clean（20 reads）"),
        row_for("read_subsampling", 10, "10 reads"),
        row_for("read_subsampling", 5, "5 reads"),
        row_for("gaussian_noise", 0.20, "Gaussian noise σ = 0.20"),
        row_for("flank_dropout", 0.50, "Flank dropout p = 0.50"),
    ]
    # clean delta is 0.0000 in source; display is em dash
    rows_a5[0][-1] = "—"
    for i, expected in enumerate(rows_a5, 1):
        got = [cell(t_a5, i, j) for j in range(5)]
        check(got == expected, f"Table A5 row {i} mismatch: got={got} expected={expected}")

    # Key text strings and stale/forbidden checks
    must_contain = [
        "0.9390 ± 0.0010", "0.5369 ± 0.0022", "0.9198 ± 0.0007", "0.4833 ± 0.0040",
        "0.8627 ± 0.0018", "0.3437 ± 0.0036", "141,985", "144,855",
        "+0.0547", "+0.0382", "+0.0719", "−0.0064", "−0.0079",
        "0.0709", "0.1396", "0.0813", "0.1666", "0.5418", "0.1819",
        "0.6768", "0.3141", "0.5628", "0.1967", "0.6804", "0.0084",
        "0.9236", "0.4999", "0.5360", "0.4995", "0.4501", "0.3328",
        "natural-prevalence", "negative_background", "Supplementary Figure S1",
        "绝对性能保持领先", "置换等变",
    ]
    for s in must_contain:
        check(s in all_text, f"missing expected text/number: {s}")

    must_not_contain = [
        "0.9379", "0.5306", "0.5584", "0.5441", "0.5504", "0.5315",
        "0.5240", "0.5237", "0.5283", "三个置信区间均低于零",
        "小规模域内 pilot", "小规模域内", "总而言之", "是一把双刃剑",
        "深入探讨", "多维度视角", "strain", "显著提升",
    ]
    for s in must_not_contain:
        check(s not in all_text, f"stale/forbidden text present: {s}")

    # No raw LaTeX-like math markers should remain in prose/table text.
    check("$" not in all_text, "unresolved $ math delimiter in document text")
    allowed_code = ("n_reads", "avg_loss", "negative_background", "paper_statistics.json")
    bad_math_tokens = []
    for text in texts:
        for m in re.finditer(r"\S*[\^_]\S*", text):
            tok = m.group(0).strip("，。；：、（）()[]【】")
            if any(a in tok for a in allowed_code) or "@" in tok:
                continue
            bad_math_tokens.append(tok)
    check(not bad_math_tokens, f"raw math tokens remain: {bad_math_tokens[:12]}")

    # Common writing-style check for banned phrases (case-insensitive)
    for phrase in ["总而言之", "是一把双刃剑", "深入探讨", "多维度视角"]:
        check(phrase not in all_text, f"banned phrase present: {phrase}")

    if errors:
        print("CHINESE_DOCX_CHECK: FAIL")
        for e in errors:
            print(" -", e)
        raise SystemExit(1)
    print("CHINESE_DOCX_CHECK: PASS")
    print(f"docx={docx_path} paragraphs={len(doc.paragraphs)} tables={len(doc.tables)} images={len(doc.inline_shapes)} refs={len(ref_nums)}")


if __name__ == "__main__":
    main()
