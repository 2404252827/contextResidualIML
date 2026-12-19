from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np

from evaluate_context_model import paired_bootstrap


BASE = Path(__file__).resolve().parent
ROOT = BASE / "experiments" / "final_ablation_contrast"
CONTRAST_EXP = BASE / "experiments" / "extension_search"
SEEDS = [42, 43, 44, 45, 46]
MAIN = "context_residual_contrast"
ABLATIONS = ["without_segmentation", "without_transformer", "without_consistency"]
VARIANTS = [MAIN] + ABLATIONS


def mean_std(values: list[float]) -> dict:
    arr = np.asarray(values, dtype=np.float64)
    return {
        "mean": float(arr.mean()),
        "std": float(arr.std(ddof=1)) if len(arr) > 1 else 0.0,
    }


def paths_for(name: str) -> tuple[Path, Path]:
    if name == MAIN:
        return CONTRAST_EXP / "exp_contrast_seed{seed}" / "metrics.json", CONTRAST_EXP / "ensemble_exp_contrast.json"
    return ROOT / f"{name}_seed{{seed}}" / "metrics.json", ROOT / f"ensemble_{name}.json"


def load_variant(name: str) -> dict:
    metric_template, ensemble_path = paths_for(name)
    per_seed = []
    for seed in SEEDS:
        path = Path(str(metric_template).format(seed=seed))
        if not path.exists():
            raise FileNotFoundError(f"Missing metrics: {path}")
        metrics = json.loads(path.read_text(encoding="utf-8"))
        per_seed.append(
            {
                "seed": seed,
                "best_epoch": int(metrics["best_epoch"]),
                "val_pr_auc": float(metrics["best_val"]["pr_auc"]),
                "test_roc_auc": float(metrics["test"]["roc_auc"]),
                "test_pr_auc": float(metrics["test"]["pr_auc"]),
                "test_f1": float(metrics["test"]["f1"]),
                "test_mcc": float(metrics["test"]["mcc"]),
            }
        )
    if not ensemble_path.exists():
        raise FileNotFoundError(f"Missing ensemble: {ensemble_path}")
    ensemble = json.loads(ensemble_path.read_text(encoding="utf-8"))
    ens_mean = ensemble["mean_over_seeds"]
    ensemble_per_seed = {
        int(item["view_seed"]): item["ensemble"] for item in ensemble["per_seed"]
    }
    return {
        "per_seed": per_seed,
        "single_roc": mean_std([row["test_roc_auc"] for row in per_seed]),
        "single_pr": mean_std([row["test_pr_auc"] for row in per_seed]),
        "single_f1": mean_std([row["test_f1"] for row in per_seed]),
        "single_mcc": mean_std([row["test_mcc"] for row in per_seed]),
        "best_epoch": mean_std([row["best_epoch"] for row in per_seed]),
        "ensemble_roc": {
            "mean": float(ens_mean["ensemble_roc_auc_mean"]),
            "std": float(ens_mean["ensemble_roc_auc_std"]),
        },
        "ensemble_pr": {
            "mean": float(ens_mean["ensemble_pr_auc_mean"]),
            "std": float(ens_mean["ensemble_pr_auc_std"]),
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
    main_runs = {row["seed"]: row for row in main_result["per_seed"]}
    main_npz = np.load(CONTRAST_EXP / "ensemble_exp_contrast.npz")
    y_main = main_npz["y_true"]
    p_main = main_npz["final_probs"]

    comparisons = {}
    for name in VARIANTS:
        result = results[name]
        runs = {row["seed"]: row for row in result["per_seed"]}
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
                y_main, npz["final_probs"], p_main, n_boot=1000, seed=42
            )
        comparisons[name] = {
            "delta_single_pr_auc": paired_stats(paired_single_pr),
            "delta_single_roc_auc": paired_stats(paired_single_roc),
            "delta_ensemble_pr_auc": float(delta_ens_pr),
            "delta_ensemble_roc_auc": float(delta_ens_roc),
            "bootstrap_vs_main": bootstrap,
        }

    summary = {
        "seeds": SEEDS,
        "main": MAIN,
        "variants": results,
        "comparisons": comparisons,
    }
    (ROOT / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    rows = []
    for name in VARIANTS:
        result = results[name]
        comp = comparisons[name]
        boot = comp["bootstrap_vs_main"]
        rows.append(
            {
                "variant": name,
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
            }
        )
    with open(ROOT / "summary.csv", "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    lines = [
        "# Position-Contrast Final Ablation Summary",
        "",
        "5 seeds (42-46), 5 independent 20-read views per checkpoint, and 5-model x 5-view ensemble with 3 evaluation view seeds. Deltas are ablation minus full contrast model.",
        "",
        "| Variant | Best ep | Single ROC | Single PR | Delta single PR | Ensemble ROC | Ensemble PR | Delta ensemble PR | Bootstrap Delta PR 95% CI |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in rows:
        boot = "—" if row["variant"] == MAIN else f"[{row['bootstrap_delta_pr_ci95_low']:+.4f}, {row['bootstrap_delta_pr_ci95_high']:+.4f}]"
        lines.append(
            f"| {row['variant']} | {row['best_epoch_mean']:.1f} | "
            f"{row['single_roc_auc_mean']:.4f} +/- {row['single_roc_auc_std']:.4f} | "
            f"{row['single_pr_auc_mean']:.4f} +/- {row['single_pr_auc_std']:.4f} | "
            f"{row['paired_delta_single_pr_mean']:+.4f} | "
            f"{row['ensemble_roc_auc_mean']:.4f} +/- {row['ensemble_roc_auc_std']:.4f} | "
            f"{row['ensemble_pr_auc_mean']:.4f} +/- {row['ensemble_pr_auc_std']:.4f} | "
            f"{row['delta_ensemble_pr_vs_main']:+.4f} | {boot} |"
        )
    (ROOT / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines), flush=True)


if __name__ == "__main__":
    main()
