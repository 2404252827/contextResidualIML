from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np

from evaluate_context_model import paired_bootstrap


BASE = Path(__file__).resolve().parent
ROOT = BASE / "experiments" / "final_ablation"
REFERENCE_ENSEMBLE = BASE / "experiments" / "ablation_final" / "ensemble_full.json"
SEEDS = [42, 43, 44, 45, 46]
MAIN = "context_residual_final"
ABLATIONS = [
    "without_segmentation",
    "without_transformer",
    "without_consistency",
    "with_feature_clipping",
]
VARIANTS = [MAIN] + ABLATIONS


def mean_std(values: list[float]) -> dict:
    arr = np.asarray(values, dtype=np.float64)
    return {
        "mean": float(arr.mean()),
        "std": float(arr.std(ddof=1)) if len(arr) > 1 else 0.0,
    }


def load_variant(name: str) -> dict:
    per_seed = []
    for seed in SEEDS:
        p = ROOT / f"{name}_seed{seed}" / "metrics.json"
        if not p.exists():
            raise FileNotFoundError(f"Missing metrics: {p}")
        m = json.loads(p.read_text(encoding="utf-8"))
        per_seed.append({
            "seed": seed,
            "best_epoch": int(m["best_epoch"]),
            "val_pr_auc": float(m["best_val"]["pr_auc"]),
            "test_roc_auc": float(m["test"]["roc_auc"]),
            "test_pr_auc": float(m["test"]["pr_auc"]),
            "test_f1": float(m["test"]["f1"]),
            "test_mcc": float(m["test"]["mcc"]),
        })

    ensemble_path = ROOT / f"ensemble_{name}.json"
    ensemble = json.loads(ensemble_path.read_text(encoding="utf-8")) if ensemble_path.exists() else {}
    ens_mean = ensemble.get("mean_over_seeds", {})
    ensemble_per_seed = {
        int(item["view_seed"]): item["ensemble"]
        for item in ensemble.get("per_seed", [])
    }
    return {
        "per_seed": per_seed,
        "single_roc": mean_std([r["test_roc_auc"] for r in per_seed]),
        "single_pr": mean_std([r["test_pr_auc"] for r in per_seed]),
        "best_epoch": mean_std([r["best_epoch"] for r in per_seed]),
        "ensemble_roc": {
            "mean": float(ens_mean.get("ensemble_roc_auc_mean", float("nan"))),
            "std": float(ens_mean.get("ensemble_roc_auc_std", float("nan"))),
        },
        "ensemble_pr": {
            "mean": float(ens_mean.get("ensemble_pr_auc_mean", float("nan"))),
            "std": float(ens_mean.get("ensemble_pr_auc_std", float("nan"))),
        },
        "ensemble_per_seed": ensemble_per_seed,
    }


def paired_stats(values: list[float]) -> dict:
    arr = np.asarray(values, dtype=np.float64)
    return {
        "mean": float(arr.mean()),
        "std": float(arr.std(ddof=1)) if len(arr) > 1 else 0.0,
        "positive_count": int(np.sum(arr > 0)),
        "values": [float(v) for v in arr],
    }


def main() -> None:
    results = {name: load_variant(name) for name in VARIANTS}
    main_result = results[MAIN]
    main_runs = {r["seed"]: r for r in main_result["per_seed"]}

    main_npz = np.load(ROOT / f"ensemble_{MAIN}.npz")
    y_main = main_npz["y_true"]
    p_main = main_npz["final_probs"]

    comparisons = {}
    for name in VARIANTS:
        result = results[name]
        runs = {r["seed"]: r for r in result["per_seed"]}
        paired_single_pr = [runs[s]["test_pr_auc"] - main_runs[s]["test_pr_auc"] for s in SEEDS]
        paired_single_roc = [runs[s]["test_roc_auc"] - main_runs[s]["test_roc_auc"] for s in SEEDS]
        delta_ens_pr = result["ensemble_pr"]["mean"] - main_result["ensemble_pr"]["mean"]
        delta_ens_roc = result["ensemble_roc"]["mean"] - main_result["ensemble_roc"]["mean"]

        bootstrap = None
        if name != MAIN:
            npz = np.load(ROOT / f"ensemble_{name}.npz")
            if not np.array_equal(y_main, npz["y_true"]):
                raise ValueError(f"Label mismatch for {name}")
            bootstrap = paired_bootstrap(
                y_main,
                npz["final_probs"],
                p_main,
                n_boot=1000,
                seed=42,
            )

        comparisons[name] = {
            "delta_single_pr_auc": paired_stats(paired_single_pr),
            "delta_single_roc_auc": paired_stats(paired_single_roc),
            "delta_ensemble_pr_auc": float(delta_ens_pr),
            "delta_ensemble_roc_auc": float(delta_ens_roc),
            "bootstrap_vs_main": bootstrap,
        }

    reference = {}
    if REFERENCE_ENSEMBLE.exists():
        ref = json.loads(REFERENCE_ENSEMBLE.read_text(encoding="utf-8"))
        reference = {
            "m6anet_same_protocol": {
                "roc_auc": ref.get("mean_over_seeds", {}).get("base_roc_auc_mean"),
                "pr_auc": ref.get("mean_over_seeds", {}).get("base_pr_auc_mean"),
            },
            "frozen_anchor_ensemble": {
                "roc_auc": ref.get("mean_over_seeds", {}).get("ensemble_roc_auc_mean"),
                "pr_auc": ref.get("mean_over_seeds", {}).get("ensemble_pr_auc_mean"),
            },
        }

    summary = {
        "seeds": SEEDS,
        "main": MAIN,
        "variants": results,
        "comparisons": comparisons,
        "reference": reference,
    }
    (ROOT / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    rows = []
    for name in VARIANTS:
        result = results[name]
        comp = comparisons[name]
        boot = comp["bootstrap_vs_main"]
        rows.append({
            "variant": name,
            "seeds": "42,43,44,45,46",
            "best_epoch_mean": result["best_epoch"]["mean"],
            "single_roc_auc_mean": result["single_roc"]["mean"],
            "single_roc_auc_std": result["single_roc"]["std"],
            "single_pr_auc_mean": result["single_pr"]["mean"],
            "single_pr_auc_std": result["single_pr"]["std"],
            "paired_delta_single_pr_mean": comp["delta_single_pr_auc"]["mean"],
            "paired_delta_single_pr_std": comp["delta_single_pr_auc"]["std"],
            "paired_delta_single_pr_positive_count": comp["delta_single_pr_auc"]["positive_count"],
            "ensemble_roc_auc_mean": result["ensemble_roc"]["mean"],
            "ensemble_roc_auc_std": result["ensemble_roc"]["std"],
            "ensemble_pr_auc_mean": result["ensemble_pr"]["mean"],
            "ensemble_pr_auc_std": result["ensemble_pr"]["std"],
            "delta_ensemble_pr_vs_main": comp["delta_ensemble_pr_auc"],
            "delta_ensemble_roc_vs_main": comp["delta_ensemble_roc_auc"],
            "bootstrap_delta_pr_mean": boot["delta_pr_auc"]["mean"] if boot else 0.0,
            "bootstrap_delta_pr_ci95_low": boot["delta_pr_auc"]["ci95_low"] if boot else 0.0,
            "bootstrap_delta_pr_ci95_high": boot["delta_pr_auc"]["ci95_high"] if boot else 0.0,
            "bootstrap_p_delta_pr_positive": boot["p_delta_pr_positive"] if boot else 0.0,
        })

    with open(ROOT / "summary.csv", "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    lines = [
        "# Final Paper Ablation Summary",
        "",
        "5 seeds (42-46), 5 independent 20-read views per checkpoint, and 5-model × 5-view ensemble with 3 evaluation view seeds.",
        "Single-model and ensemble deltas are variant minus main; negative values mean the ablation is worse.",
        "",
        "| Variant | Best ep | Single ROC | Single PR | ΔPR vs Main | Ensemble ROC | Ensemble PR | ΔEns PR vs Main | Bootstrap ΔPR vs Main (95% CI) | P(ΔPR>0) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in rows:
        if row["variant"] == MAIN:
            boot_text = "—"
            p_text = "—"
        else:
            boot_text = f"[{row['bootstrap_delta_pr_ci95_low']:+.4f}, {row['bootstrap_delta_pr_ci95_high']:+.4f}]"
            p_text = f"{row['bootstrap_p_delta_pr_positive']:.3f}"
        lines.append(
            "| {variant} | {best_epoch_mean:.1f} | "
            "{single_roc_auc_mean:.4f} ± {single_roc_auc_std:.4f} | "
            "{single_pr_auc_mean:.4f} ± {single_pr_auc_std:.4f} | "
            "{paired_delta_single_pr_mean:+.4f} | "
            "{ensemble_roc_auc_mean:.4f} ± {ensemble_roc_auc_std:.4f} | "
            "{ensemble_pr_auc_mean:.4f} ± {ensemble_pr_auc_std:.4f} | "
            "{delta_ensemble_pr_vs_main:+.4f} | "
            "{boot_text} | {p_text} |".format(boot_text=boot_text, p_text=p_text, **row)
        )
    if reference:
        lines.extend([
            "",
            f"Reference m6Anet (same protocol): ROC {reference['m6anet_same_protocol']['roc_auc']:.4f}, "
            f"PR {reference['m6anet_same_protocol']['pr_auc']:.4f}.",
            f"Frozen-anchor full ensemble reference: ROC {reference['frozen_anchor_ensemble']['roc_auc']:.4f}, "
            f"PR {reference['frozen_anchor_ensemble']['pr_auc']:.4f}.",
        ])
    (ROOT / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
