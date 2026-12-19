from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from evaluate_context_model import coverage_strata


BASE = Path(__file__).resolve().parent
EXP = BASE / "experiments"
FINAL_DIR = EXP / "final_ablation"
FINAL_MODEL = EXP / "final_model"


def ms(values):
    arr = np.asarray(values, dtype=np.float64)
    return {"mean": float(arr.mean()), "std": float(arr.std(ddof=1)) if len(arr) > 1 else 0.0}


def metric_mean_std(records, getter):
    return {k: ms([getter(r)[k] for r in records]) for k in ["roc_auc", "pr_auc", "accuracy", "precision", "recall", "f1", "mcc", "threshold"]}


def calibration(y, p, n_bins=10):
    y = np.asarray(y, dtype=np.float64)
    p = np.clip(np.asarray(p, dtype=np.float64), 0.0, 1.0)
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    idx = np.clip(np.digitize(p, edges, right=False) - 1, 0, n_bins - 1)
    rows = []
    ece = 0.0
    for b in range(n_bins):
        mask = idx == b
        if not np.any(mask):
            continue
        n = int(mask.sum())
        mean_p = float(p[mask].mean())
        frac_pos = float(y[mask].mean())
        rows.append({"bin": b, "range": [float(edges[b]), float(edges[b + 1])], "n": n, "mean_prob": mean_p, "frac_positive": frac_pos})
        ece += (n / len(y)) * abs(mean_p - frac_pos)
    return {"brier": float(np.mean((p - y) ** 2)), "ece": float(ece), "bins": rows}


def fmt(stat, digits=4):
    return f"{stat['mean']:.{digits}f} ± {stat['std']:.{digits}f}"


def main():
    final_json_path = FINAL_MODEL / "ensemble_context_residual_final.json"
    final_npz_path = FINAL_MODEL / "ensemble_context_residual_final.npz"
    ablation_json_path = FINAL_DIR / "summary.json"
    ablation_csv_path = FINAL_DIR / "summary.csv"
    m6_json_path = EXP / "final_analysis" / "official_m6anet_reference.json"
    m6_npz_path = EXP / "final_analysis" / "official_m6anet_reference.npz"
    mlp_json_path = EXP / "baseline_mlp_cached_5seed" / "ensemble_baseline_mlp.json"
    mlp_npz_path = EXP / "baseline_mlp_cached_5seed" / "ensemble_baseline_mlp.npz"
    cnn_json_path = EXP / "baseline_cnn_cached_5seed" / "ensemble_baseline_cnn.json"
    cnn_npz_path = EXP / "baseline_cnn_cached_5seed" / "ensemble_baseline_cnn.npz"
    wide_json_path = EXP / "baseline_mlp_wide_cached_5seed" / "ensemble_baseline_mlp_wide.json"
    wide_npz_path = EXP / "baseline_mlp_wide_cached_5seed" / "ensemble_baseline_mlp_wide.npz"

    final = json.loads(final_json_path.read_text(encoding="utf-8"))
    ablation = json.loads(ablation_json_path.read_text(encoding="utf-8"))
    out = {"test_set": {}, "main_table": {}, "ablation": ablation["variants"], "comparisons": ablation["comparisons"], "reference": ablation.get("reference", {}), "paired_bootstrap_final_vs_m6anet": None, "coverage": {}, "calibration": {}}

    fz = np.load(final_npz_path)
    y = fz["y_true"]
    n_reads = fz["n_reads"]
    final_probs = fz["final_probs"]
    out["test_set"] = {"n_sites": int(len(y)), "n_positive": int(y.sum())}

    final_per_seed = final["per_seed"]
    final_ens = metric_mean_std([r["ensemble"] for r in final_per_seed], lambda r: r)
    main_final = ablation["variants"]["context_residual_final"]
    out["main_table"]["context_residual_final"] = {
        "single_roc": main_final["single_roc"], "single_pr": main_final["single_pr"],
        "ensemble_roc": final["mean_over_seeds"]["ensemble_roc_auc_mean"],
        "ensemble_roc_std": final["mean_over_seeds"]["ensemble_roc_auc_std"],
        "ensemble_pr": final["mean_over_seeds"]["ensemble_pr_auc_mean"],
        "ensemble_pr_std": final["mean_over_seeds"]["ensemble_pr_auc_std"],
        "ensemble_metrics": final_ens,
        "n_models": 5,
    }

    if m6_json_path.exists():
        m6 = json.loads(m6_json_path.read_text(encoding="utf-8"))
        m6_metrics = {}
        for metric in ["roc_auc", "pr_auc", "accuracy", "precision", "recall", "f1", "mcc", "threshold"]:
            m6_metrics[metric] = ms([r["metrics"][metric] for r in m6["per_seed"]])
        out["main_table"]["m6anet"] = {
            "single_roc": m6["mean_over_seeds"]["roc_auc"], "single_pr": m6["mean_over_seeds"]["pr_auc"],
            "ensemble_roc": m6["mean_over_seeds"]["roc_auc"]["mean"],
            "ensemble_roc_std": m6["mean_over_seeds"]["roc_auc"]["std"],
            "ensemble_pr": m6["mean_over_seeds"]["pr_auc"]["mean"],
            "ensemble_pr_std": m6["mean_over_seeds"]["pr_auc"]["std"],
            "ensemble_metrics": m6_metrics,
            "n_models": 1,
        }
        out["paired_bootstrap_final_vs_m6anet"] = m6.get("paired_bootstrap_vs_final_seed42")
        if "final_ensemble_seed42" in m6:
            out["main_table"]["final_seed42_threshold_metrics"] = m6["final_ensemble_seed42"]
        if m6_npz_path.exists():
            mz = np.load(m6_npz_path)
            m6_probs = mz["m6anet_probs"]
            out["coverage"]["final"] = coverage_strata(y, final_probs, n_reads)
            out["coverage"]["m6anet"] = coverage_strata(y, m6_probs, n_reads)
            out["calibration"]["final"] = calibration(y, final_probs)
            out["calibration"]["m6anet"] = calibration(y, m6_probs)

    for name, json_path, npz_path in [
        ("baseline_mlp", mlp_json_path, mlp_npz_path),
        ("baseline_cnn", cnn_json_path, cnn_npz_path),
        ("baseline_mlp_wide", wide_json_path, wide_npz_path),
    ]:
        if not json_path.exists():
            continue
        b = json.loads(json_path.read_text(encoding="utf-8"))
        b_metrics = metric_mean_std([r["ensemble"] for r in b["per_seed"]], lambda r: r)
        seed_root = json_path.parent
        seed_single_roc, seed_single_pr = [], []
        for seed in [42, 43, 44, 45, 46]:
            seed_metrics_path = seed_root / f"seed{seed}" / "metrics.json"
            if seed_metrics_path.exists():
                seed_test = json.loads(seed_metrics_path.read_text(encoding="utf-8"))["test"]
                seed_single_roc.append(seed_test["roc_auc"])
                seed_single_pr.append(seed_test["pr_auc"])
        if len(seed_single_roc) == 5:
            single_roc = ms(seed_single_roc)
            single_pr = ms(seed_single_pr)
        else:
            single_roc = {"mean": b["mean_over_seeds"]["single_model_roc_auc_mean"], "std": b["mean_over_seeds"]["single_model_roc_auc_std"]}
            single_pr = {"mean": b["mean_over_seeds"]["single_model_pr_auc_mean"], "std": b["mean_over_seeds"]["single_model_pr_auc_std"]}
        out["main_table"][name] = {
            "single_roc": single_roc,
            "single_pr": single_pr,
            "ensemble_roc": b["mean_over_seeds"]["ensemble_roc_auc_mean"],
            "ensemble_roc_std": b["mean_over_seeds"]["ensemble_roc_auc_std"],
            "ensemble_pr": b["mean_over_seeds"]["ensemble_pr_auc_mean"],
            "ensemble_pr_std": b["mean_over_seeds"]["ensemble_pr_auc_std"],
            "ensemble_metrics": b_metrics,
            "n_models": 5,
        }
        if npz_path.exists():
            bz = np.load(npz_path)
            bp = bz["ensemble_probs"]
            out["coverage"][name] = coverage_strata(y, bp, n_reads)
            out["calibration"][name] = calibration(y, bp)

    out_path = EXP / "final_analysis" / "paper_statistics.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")

    label_map = {
        "m6anet": "m6Anet",
        "baseline_mlp": "Fixed-window MLP MIL",
        "baseline_cnn": "Fixed-window CNN MIL",
        "baseline_mlp_wide": "Wide MLP MIL (parameter-matched)",
        "context_residual_final": "ContextResidualMIL (final)",
    }
    lines = ["# Paper Statistics Summary", "", f"Test sites: {out['test_set']['n_sites']:,}; positives: {out['test_set']['n_positive']:,}", "", "## Main Results", "", "m6Anet: 1 model × 5 views. MLP/CNN and ContextResidualMIL: 5-seed × 5-view ensemble, 3 evaluation view seeds. All use the same HCT116 Test split. Single-model values for 5-seed methods are mean ± s.d. across the 5 training seeds; m6Anet single/ensemble values and all ensemble columns are mean ± s.d. across the 3 evaluation view seeds. Threshold metrics use validation-selected thresholds.", "", "| Method | Single ROC | Single PR | Ensemble ROC | Ensemble PR | Ensemble Precision | Ensemble Recall | Ensemble F1 | Ensemble MCC |", "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for name in ["m6anet", "baseline_mlp", "baseline_cnn", "baseline_mlp_wide", "context_residual_final"]:
        if name not in out["main_table"]:
            continue
        m = out["main_table"][name]
        single_roc = fmt(m["single_roc"]) if isinstance(m["single_roc"], dict) else "—"
        single_pr = fmt(m["single_pr"]) if isinstance(m["single_pr"], dict) else "—"
        ens_roc = f"{m['ensemble_roc']:.4f} ± {m['ensemble_roc_std']:.4f}" if isinstance(m["ensemble_roc"], float) else "—"
        ens_pr = f"{m['ensemble_pr']:.4f} ± {m['ensemble_pr_std']:.4f}" if isinstance(m["ensemble_pr"], float) else "—"
        em = m["ensemble_metrics"]
        lines.append(f"| {label_map.get(name, name)} | {single_roc} | {single_pr} | {ens_roc} | {ens_pr} | {fmt(em['precision'])} | {fmt(em['recall'])} | {fmt(em['f1'])} | {fmt(em['mcc'])} |")
    if out["paired_bootstrap_final_vs_m6anet"]:
        boot = out["paired_bootstrap_final_vs_m6anet"]
        d = boot["delta_pr_auc"]
        lines.extend(["", f"Paired bootstrap final vs m6Anet (seed 42): ΔPR = {d['mean']:+.4f}, 95% CI [{d['ci95_low']:+.4f}, {d['ci95_high']:+.4f}], P(Δ>0)={boot['p_delta_pr_positive']:.3f}."])

    lines.extend(["", "## Ablation", "", "| Variant | Single ROC | Single PR | Ensemble ROC | Ensemble PR | ΔEns PR vs Main | Bootstrap ΔPR 95% CI |", "|---|---:|---:|---:|---:|---:|---:|"])
    for name in ["context_residual_final", "without_segmentation", "without_transformer", "without_consistency"]:
        if name not in out["ablation"]:
            continue
        v = out["ablation"][name]
        comp = out["comparisons"].get(name, {})
        boot = comp.get("bootstrap_vs_main")
        delta = comp.get("delta_ensemble_pr_auc", 0.0)
        ci = "—" if boot is None else f"[{boot['delta_pr_auc']['ci95_low']:+.4f}, {boot['delta_pr_auc']['ci95_high']:+.4f}]"
        lines.append(f"| {name} | {fmt(v['single_roc'])} | {fmt(v['single_pr'])} | {fmt(v['ensemble_roc'])} | {fmt(v['ensemble_pr'])} | {delta:+.4f} | {ci} |")

    if out["coverage"]:
        lines.extend(["", "## Coverage Strata", "", "| Dataset | Coverage | Sites | Pos | ROC | PR |", "|---|---|---:|---:|---:|---:|"])
        for name, rows in out["coverage"].items():
            for r in rows:
                lines.append(f"| {label_map.get(name, name)} | {r['coverage']} | {r['n_sites']} | {r['n_positive']} | {r['roc_auc']:.4f} | {r['pr_auc']:.4f} |")
    if out["calibration"]:
        lines.extend(["", "## Calibration", "", "| Dataset | Brier | ECE |", "|---|---:|---:|"])
        for name, c in out["calibration"].items():
            lines.append(f"| {label_map.get(name, name)} | {c['brier']:.4f} | {c['ece']:.4f} |")

    md_path = out_path.with_suffix(".md")
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines), flush=True)
    print("saved", out_path, md_path, flush=True)


if __name__ == "__main__":
    main()