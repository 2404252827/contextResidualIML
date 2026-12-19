from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
EXP = ROOT / "experiments"
SEARCH = EXP / "extension_search"


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def single_metrics(path: Path) -> dict | None:
    data = load_json(path)
    if not data:
        return None
    test = data["test"]
    return {
        "best_epoch": data["best_epoch"],
        "roc_auc": test["roc_auc"],
        "pr_auc": test["pr_auc"],
        "accuracy": test["accuracy"],
        "precision": test["precision"],
        "recall": test["recall"],
        "f1": test["f1"],
        "mcc": test["mcc"],
    }


def delta(a: dict, b: dict) -> dict:
    return {
        key: a[key] - b[key]
        for key in ("roc_auc", "pr_auc", "accuracy", "f1", "mcc")
    }


def main() -> None:
    baseline_path = EXP / "final_ablation" / "context_residual_final_seed42" / "metrics.json"
    baseline = single_metrics(baseline_path)
    if baseline is None:
        raise FileNotFoundError(baseline_path)

    variants = {
        "baseline_seed42": baseline_path,
        "aug_only_seed42": SEARCH / "exp_aug_only_seed42" / "metrics.json",
        "contrast_seed42": SEARCH / "exp_contrast_seed42" / "metrics.json",
        "contrast_aug_seed42": SEARCH / "exp_contrast_aug_seed42" / "metrics.json",
        "contrast_r40_seed42": SEARCH / "exp_contrast_r40_seed42" / "metrics.json",
        "pretrain_contrast_aug_seed42": SEARCH / "exp_pretrain_contrast_aug_seed42" / "metrics.json",
    }
    records = {}
    for name, path in variants.items():
        metrics = single_metrics(path)
        if metrics is not None:
            records[name] = metrics
            if name != "baseline_seed42":
                records[name]["delta_vs_baseline_seed42"] = delta(metrics, baseline)

    contrast_ensemble = load_json(SEARCH / "ensemble_exp_contrast.json")
    contrast_vs_m6anet = load_json(SEARCH / "official_m6anet_reference_exp_contrast.json")
    paper_stats = load_json(EXP / "final_analysis" / "paper_statistics.json")

    output = {
        "purpose": (
            "Seed-42 screening for position-contrast features, signal augmentation, "
            "matched 40-read training, and frozen-m6Anet initialization."
        ),
        "baseline_seed42": baseline,
        "seed42_variants": records,
        "contrast_5seed_ensemble": contrast_ensemble,
        "contrast_5seed_vs_m6anet": contrast_vs_m6anet,
        "current_final_reference": (
            paper_stats["main_table"]["context_residual_final"]
            if paper_stats and "main_table" in paper_stats
            else None
        ),
        "m6anet_reference": (
            paper_stats["main_table"]["m6anet"]
            if paper_stats and "main_table" in paper_stats
            else None
        ),
    }
    (SEARCH / "extension_summary.json").write_text(
        json.dumps(output, indent=2), encoding="utf-8"
    )

    lines = [
        "# Performance Extension Search Summary",
        "",
        "## Seed-42 controlled comparison",
        "",
        "| Variant | Best Epoch | ROC AUC | PR AUC | Accuracy | F1 | MCC | ΔPR vs baseline |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for name, metrics in records.items():
        dpr = metrics.get("delta_vs_baseline_seed42", {}).get("pr_auc", 0.0)
        lines.append(
            f"| {name} | {metrics['best_epoch']} | {metrics['roc_auc']:.5f} | "
            f"{metrics['pr_auc']:.5f} | {metrics['accuracy']:.5f} | "
            f"{metrics['f1']:.5f} | {metrics['mcc']:.5f} | {dpr:+.5f} |"
        )

    if contrast_ensemble:
        mean = contrast_ensemble["mean_over_seeds"]
        lines.extend(
            [
                "",
                "## 5-seed position-contrast ensemble",
                "",
                f"- Ensemble ROC AUC: {mean['ensemble_roc_auc_mean']:.5f} ± {mean['ensemble_roc_auc_std']:.5f}",
                f"- Ensemble PR AUC: {mean['ensemble_pr_auc_mean']:.5f} ± {mean['ensemble_pr_auc_std']:.5f}",
            ]
        )
    if contrast_vs_m6anet:
        boot = contrast_vs_m6anet.get("paired_bootstrap_vs_final_seed42")
        if boot:
            lines.extend(
                [
                    "",
                    "## Paired bootstrap vs m6Anet (first view seed)",
                    "",
                    f"- ΔROC AUC = {boot['delta_roc_auc']['mean']:+.5f}, "
                    f"95% CI [{boot['delta_roc_auc']['ci95_low']:+.5f}, {boot['delta_roc_auc']['ci95_high']:+.5f}]",
                    f"- ΔPR AUC = {boot['delta_pr_auc']['mean']:+.5f}, "
                    f"95% CI [{boot['delta_pr_auc']['ci95_low']:+.5f}, {boot['delta_pr_auc']['ci95_high']:+.5f}]",
                ]
            )
    (SEARCH / "extension_summary.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    print("\n".join(lines), flush=True)
    print("saved", SEARCH / "extension_summary.json", flush=True)


if __name__ == "__main__":
    main()
