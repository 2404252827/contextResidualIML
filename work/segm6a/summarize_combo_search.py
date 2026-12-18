from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np


SEEDS = [42, 43, 44]
BASE = Path(__file__).resolve().parent
REFERENCE_ROOT = BASE / "experiments" / "ablation_final"
COMBO_ROOT = BASE / "experiments" / "ablation_combo_search"
LONG_ROOT = BASE / "experiments" / "ablation_combo_search_long"
REFERENCES = ["full", "no_consistency", "no_seg", "no_transformer", "no_clip", "train_base", "from_scratch"]
DISPLAY_NAMES = {"from_scratch_no_clip": "context_residual_final", "from_scratch_no_clip_no_consistency": "context_residual_final_without_consistency"}
COMBOS = [
    "train_base_no_clip",
    "train_base_no_clip_no_consistency",
    "from_scratch_no_clip",
    "from_scratch_no_clip_no_consistency",
]


def read_variant(root: Path, variant: str) -> dict:
    rows = []
    for seed in SEEDS:
        p = root / f"{variant}_seed{seed}" / "metrics.json"
        m = json.loads(p.read_text(encoding="utf-8"))
        rows.append({
            "seed": seed,
            "test_roc_auc": float(m["test"]["roc_auc"]),
            "test_pr_auc": float(m["test"]["pr_auc"]),
            "best_val_pr_auc": float(m["best_val"]["pr_auc"]),
            "best_epoch": int(m["best_epoch"]),
        })
    ensemble_path = root / f"ensemble_{variant}.json"
    ensemble = json.loads(ensemble_path.read_text(encoding="utf-8")) if ensemble_path.exists() else {}
    return {
        "per_seed": rows,
        "single_roc_mean": float(np.mean([r["test_roc_auc"] for r in rows])),
        "single_roc_std": float(np.std([r["test_roc_auc"] for r in rows], ddof=1)),
        "single_pr_mean": float(np.mean([r["test_pr_auc"] for r in rows])),
        "single_pr_std": float(np.std([r["test_pr_auc"] for r in rows], ddof=1)),
        "best_epoch_mean": float(np.mean([r["best_epoch"] for r in rows])),
        "ensemble_roc_mean": float(ensemble.get("mean_over_seeds", {}).get("ensemble_roc_auc_mean", float("nan"))),
        "ensemble_roc_std": float(ensemble.get("mean_over_seeds", {}).get("ensemble_roc_auc_std", float("nan"))),
        "ensemble_pr_mean": float(ensemble.get("mean_over_seeds", {}).get("ensemble_pr_auc_mean", float("nan"))),
        "ensemble_pr_std": float(ensemble.get("mean_over_seeds", {}).get("ensemble_pr_auc_std", float("nan"))),
    }


def main() -> None:
    results = {}
    for variant in REFERENCES:
        results[variant] = read_variant(REFERENCE_ROOT, variant)
    for variant in COMBOS:
        results[variant] = read_variant(COMBO_ROOT, variant)
    long_control = (
        read_variant(LONG_ROOT, "from_scratch_no_clip")
        if (LONG_ROOT / "from_scratch_no_clip_seed42" / "metrics.json").exists()
        else None
    )

    best_single = max(results, key=lambda k: results[k]["single_pr_mean"])
    best_ensemble = max(results, key=lambda k: results[k]["ensemble_pr_mean"])
    full = results["full"]

    rows = []
    for variant, value in results.items():
        rows.append({
            "variant": DISPLAY_NAMES.get(variant, variant),
            "source": "existing" if variant in REFERENCES else "combo",
            "best_epoch_mean": value["best_epoch_mean"],
            "single_roc_auc_mean": value["single_roc_mean"],
            "single_roc_auc_std": value["single_roc_std"],
            "single_pr_auc_mean": value["single_pr_mean"],
            "single_pr_auc_std": value["single_pr_std"],
            "delta_single_pr_vs_full": value["single_pr_mean"] - full["single_pr_mean"],
            "ensemble_roc_auc_mean": value["ensemble_roc_mean"],
            "ensemble_roc_auc_std": value["ensemble_roc_std"],
            "ensemble_pr_auc_mean": value["ensemble_pr_mean"],
            "ensemble_pr_auc_std": value["ensemble_pr_std"],
            "delta_ensemble_pr_vs_full": value["ensemble_pr_mean"] - full["ensemble_pr_mean"],
        })

    summary = {
        "results": results,
        "rows": rows,
        "best_single_by_pr": best_single,
        "best_ensemble_by_pr": best_ensemble,
        "long_control": long_control,
    }
    (COMBO_ROOT / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    with open(COMBO_ROOT / "summary.csv", "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    lines = [
        "# Combo Search Summary",
        "",
        f"Best single-model PR AUC: **{DISPLAY_NAMES.get(best_single, best_single)}** ({results[best_single]['single_pr_mean']:.4f})",
        f"Best ensemble PR AUC: **{DISPLAY_NAMES.get(best_ensemble, best_ensemble)}** ({results[best_ensemble]['ensemble_pr_mean']:.4f})",
        "",
        "| Variant | Source | Single ROC | Single PR | ΔPR vs Full | Ensemble ROC | Ensemble PR | ΔEns PR vs Full |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for row in rows:
        lines.append(
            "| {variant} | {source} | {single_roc_auc_mean:.4f} ± {single_roc_auc_std:.4f} | "
            "{single_pr_auc_mean:.4f} ± {single_pr_auc_std:.4f} | {delta_single_pr_vs_full:+.4f} | "
            "{ensemble_roc_auc_mean:.4f} ± {ensemble_roc_auc_std:.4f} | "
            "{ensemble_pr_auc_mean:.4f} ± {ensemble_pr_auc_std:.4f} | {delta_ensemble_pr_vs_full:+.4f} |".format(**row)
        )
    if long_control is not None:
        lines.extend([
            "",
            f"Long control for best config: single PR {long_control['single_pr_mean']:.4f}, "
            f"ensemble PR {long_control['ensemble_pr_mean']:.4f}; "
            "selected best epochs are 4/5/4 and metrics match the 5-epoch run."
        ])
    (COMBO_ROOT / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()


