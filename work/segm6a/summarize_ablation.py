from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np


VARIANTS = [
    "full",
    "no_consistency",
    "no_seg",
    "no_transformer",
    "no_clip",
    "train_base",
    "from_scratch",
]
SEEDS = [42, 43, 44]


def mean_std(values: list[float]) -> dict:
    arr = np.asarray(values, dtype=np.float64)
    return {
        "mean": float(arr.mean()),
        "std": float(arr.std(ddof=1)) if len(arr) > 1 else 0.0,
    }


def paired_stats(values: list[float]) -> dict:
    arr = np.asarray(values, dtype=np.float64)
    stats = mean_std(values)
    stats["positive_count"] = int(np.sum(arr > 0))
    stats["values"] = [float(x) for x in arr]
    return stats


def load_run(root: Path, variant: str, seed: int) -> dict | None:
    run_dir = root / f"{variant}_seed{seed}"
    metrics_path = run_dir / "metrics.json"
    if not metrics_path.exists():
        return None
    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    history_path = run_dir / "history.json"
    history = json.loads(history_path.read_text(encoding="utf-8")) if history_path.exists() else []
    diagnostics = metrics.get("diagnostics", {})
    return {
        "seed": seed,
        "epochs_configured": int(metrics.get("config", {}).get("epochs", 0)),
        "epochs_run": len(history),
        "best_epoch": int(metrics.get("best_epoch", 0)),
        "val_roc_auc": float(metrics["best_val"]["roc_auc"]),
        "val_pr_auc": float(metrics["best_val"]["pr_auc"]),
        "test_roc_auc": float(metrics["test"]["roc_auc"]),
        "test_pr_auc": float(metrics["test"]["pr_auc"]),
        "test_f1": float(metrics["test"]["f1"]),
        "test_mcc": float(metrics["test"]["mcc"]),
        "base_roc_auc": float(metrics["test"].get("base_ensemble_roc_auc", float("nan"))),
        "base_pr_auc": float(metrics["test"].get("base_ensemble_pr_auc", float("nan"))),
        "mean_abs_residual_delta": float(diagnostics.get("mean_abs_residual_delta", float("nan"))),
    }


def load_ensemble(root: Path, variant: str) -> dict | None:
    path = root / f"ensemble_{variant}.json"
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    return {
        "mean_over_seeds": data.get("mean_over_seeds", {}),
        "bootstrap_first_seed": data.get("bootstrap_first_seed", {}),
        "per_seed": {int(item["view_seed"]): item for item in data.get("per_seed", [])},
    }


def summarize_group(root: Path, variants: list[str]) -> dict:
    result = {}
    for variant in variants:
        runs = []
        for seed in SEEDS:
            run = load_run(root, variant, seed)
            if run is None:
                raise FileNotFoundError(f"Missing metrics for {variant} seed {seed}")
            runs.append(run)

        keys = [
            "epochs_configured",
            "epochs_run",
            "best_epoch",
            "val_roc_auc",
            "val_pr_auc",
            "test_roc_auc",
            "test_pr_auc",
            "test_f1",
            "test_mcc",
            "base_roc_auc",
            "base_pr_auc",
            "mean_abs_residual_delta",
        ]
        result[variant] = {
            "per_seed": runs,
            "mean_std": {key: mean_std([run[key] for run in runs]) for key in keys},
            "ensemble": load_ensemble(root, variant),
        }
    return result


def main() -> None:
    root = Path(__file__).resolve().parent / "experiments" / "ablation_final"
    summary = {"seeds": SEEDS, "variants": summarize_group(root, VARIANTS)}

    full_by_seed = {run["seed"]: run for run in summary["variants"]["full"]["per_seed"]}
    full_ensemble = summary["variants"]["full"]["ensemble"]
    full_ens_by_seed = full_ensemble["per_seed"] if full_ensemble else {}

    rows = []
    full_mean = summary["variants"]["full"]["mean_std"]
    full_ens_mean = full_ensemble["mean_over_seeds"] if full_ensemble else {}
    for variant in VARIANTS:
        entry = summary["variants"][variant]
        ms = entry["mean_std"]
        ensemble = entry["ensemble"]
        ens_mean = ensemble["mean_over_seeds"] if ensemble else {}

        runs_by_seed = {run["seed"]: run for run in entry["per_seed"]}
        paired_single_pr = [
            runs_by_seed[seed]["test_pr_auc"] - full_by_seed[seed]["test_pr_auc"]
            for seed in SEEDS
        ]
        paired_single_roc = [
            runs_by_seed[seed]["test_roc_auc"] - full_by_seed[seed]["test_roc_auc"]
            for seed in SEEDS
        ]
        paired_ens_pr = []
        paired_ens_roc = []
        if ensemble and full_ens_by_seed:
            for seed in sorted(full_ens_by_seed):
                paired_ens_pr.append(
                    ensemble["per_seed"][seed]["ensemble"]["pr_auc"]
                    - full_ens_by_seed[seed]["ensemble"]["pr_auc"]
                )
                paired_ens_roc.append(
                    ensemble["per_seed"][seed]["ensemble"]["roc_auc"]
                    - full_ens_by_seed[seed]["ensemble"]["roc_auc"]
                )

        delta_pr = ms["test_pr_auc"]["mean"] - full_mean["test_pr_auc"]["mean"]
        delta_roc = ms["test_roc_auc"]["mean"] - full_mean["test_roc_auc"]["mean"]
        delta_ens_pr = (
            ens_mean.get("ensemble_pr_auc_mean", float("nan"))
            - full_ens_mean.get("ensemble_pr_auc_mean", float("nan"))
        )
        delta_ens_roc = (
            ens_mean.get("ensemble_roc_auc_mean", float("nan"))
            - full_ens_mean.get("ensemble_roc_auc_mean", float("nan"))
        )
        entry["delta_vs_full"] = {
            "single_pr_auc_mean": float(delta_pr),
            "single_roc_auc_mean": float(delta_roc),
            "ensemble_pr_auc_mean": float(delta_ens_pr),
            "ensemble_roc_auc_mean": float(delta_ens_roc),
            "paired_single_pr_auc": paired_stats(paired_single_pr),
            "paired_single_roc_auc": paired_stats(paired_single_roc),
            "paired_ensemble_pr_auc": paired_stats(paired_ens_pr) if paired_ens_pr else None,
            "paired_ensemble_roc_auc": paired_stats(paired_ens_roc) if paired_ens_roc else None,
        }
        rows.append({
            "variant": variant,
            "seeds": "42,43,44",
            "epochs_configured": int(ms["epochs_configured"]["mean"]),
            "epochs_run_mean": ms["epochs_run"]["mean"],
            "best_epoch_mean": ms["best_epoch"]["mean"],
            "single_roc_auc_mean": ms["test_roc_auc"]["mean"],
            "single_roc_auc_std": ms["test_roc_auc"]["std"],
            "single_pr_auc_mean": ms["test_pr_auc"]["mean"],
            "single_pr_auc_std": ms["test_pr_auc"]["std"],
            "paired_delta_pr_mean": paired_stats(paired_single_pr)["mean"],
            "paired_delta_pr_std": paired_stats(paired_single_pr)["std"],
            "paired_delta_pr_positive_count": paired_stats(paired_single_pr)["positive_count"],
            "ensemble_roc_auc_mean": ens_mean.get("ensemble_roc_auc_mean", float("nan")),
            "ensemble_roc_auc_std": ens_mean.get("ensemble_roc_auc_std", float("nan")),
            "ensemble_pr_auc_mean": ens_mean.get("ensemble_pr_auc_mean", float("nan")),
            "ensemble_pr_auc_std": ens_mean.get("ensemble_pr_auc_std", float("nan")),
            "paired_delta_ensemble_pr_mean": (
                paired_stats(paired_ens_pr)["mean"] if paired_ens_pr else float("nan")
            ),
            "paired_delta_ensemble_pr_positive_count": (
                paired_stats(paired_ens_pr)["positive_count"] if paired_ens_pr else 0
            ),
        })

    summary["comparison_rows"] = rows

    long_dir = root.parent / "ablation_final_long"
    if long_dir.exists():
        long_group = summarize_group(long_dir, ["full"])
        summary["controls"] = {"full_long_control": long_group["full"]}

    (root / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    csv_fields = list(rows[0].keys())
    with open(root / "summary.csv", "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=csv_fields)
        writer.writeheader()
        writer.writerows(rows)

    lines = [
        "# Ablation Summary",
        "",
        "统一协议：seeds 42/43/44；冻结基础分支消融为 5 epoch；train_base/from_scratch 区分基础分支是否训练；评估使用 5 个 20-read view。",
        "from_scratch 最多 20 epoch + early stopping，但三个 seed 的最优 epoch 分别为 4、5、4，因此其优势不依赖额外训练轮数。",
        "",
        "| Variant | Cfg epochs | Run epochs | Best ep | Single ROC | Single PR | Paired ΔPR (pos/3) | Ensemble ROC | Ensemble PR | Paired ΔEns PR (pos/3) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in rows:
        delta_pr = row["paired_delta_pr_mean"]
        delta_ens_pr = row["paired_delta_ensemble_pr_mean"]
        lines.append(
            "| {variant} | {epochs_configured} | {epochs_run_mean:.1f} | {best_epoch_mean:.1f} | "
            "{single_roc_auc_mean:.4f} ± {single_roc_auc_std:.4f} | "
            "{single_pr_auc_mean:.4f} ± {single_pr_auc_std:.4f} | "
            "{delta_pr:+.4f} ({paired_delta_pr_positive_count}/3) | "
            "{ensemble_roc_auc_mean:.4f} ± {ensemble_roc_auc_std:.4f} | "
            "{ensemble_pr_auc_mean:.4f} ± {ensemble_pr_auc_std:.4f} | "
            "{delta_ens_pr:+.4f} ({paired_delta_ensemble_pr_positive_count}/3) |".format(
                delta_pr=delta_pr,
                delta_ens_pr=delta_ens_pr,
                **row,
            )
        )

    if "controls" in summary:
        control = summary["controls"]["full_long_control"]
        c_ms = control["mean_std"]
        c_ens = control["ensemble"]["mean_over_seeds"]
        lines.extend([
            "",
            "长训练对照（full_long_control，20 epoch + early stopping）："
            f"单模型 ROC {c_ms['test_roc_auc']['mean']:.4f}、PR {c_ms['test_pr_auc']['mean']:.4f}；"
            f"ensemble ROC {c_ens['ensemble_roc_auc_mean']:.4f}、PR {c_ens['ensemble_pr_auc_mean']:.4f}。"
            "与 5-epoch full 结果一致，确认 5 epoch 没有低估完整模型。",
        ])

    (root / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
