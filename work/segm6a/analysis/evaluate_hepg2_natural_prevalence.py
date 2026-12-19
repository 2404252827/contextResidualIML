from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from evaluate_context_model import load_yaml, paired_bootstrap
from evaluate_hepg2_generalization import (
    coverage_metrics,
    load_context_models,
    load_m6anet_models,
    predict_ensemble,
)
from train_baselines import choose_threshold, compute_metrics


def mean_std(values: list[float]) -> dict:
    arr = np.asarray(values, dtype=np.float64)
    return {
        "mean": float(arr.mean()),
        "std": float(arr.std(ddof=1)) if len(arr) > 1 else 0.0,
    }


def summarize(records: list[dict]) -> dict:
    keys = ("roc_auc", "pr_auc", "accuracy", "precision", "recall", "f1", "mcc", "threshold")
    return {key: mean_std([record[key] for record in records]) for key in keys}


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Supplementary natural-prevalence HepG2 evaluation using all eligible "
            "negative_background sites and held-out Test transcripts."
        )
    )
    parser.add_argument("--natural-cache", default="cache/hepg2_natural_prevalence")
    parser.add_argument("--matched-cache", default="cache/hepg2_pilot_in_domain")
    parser.add_argument("--hct116-config", default="configs/context_residual_final_v2.yaml")
    parser.add_argument("--hepg2-config", default="configs/hepg2_context_pilot_v2.yaml")
    parser.add_argument("--hct116-context-checkpoints", required=True)
    parser.add_argument("--hct116-m6anet-checkpoint", required=True)
    parser.add_argument("--hepg2-context-checkpoints", required=True)
    parser.add_argument("--hepg2-m6anet-checkpoints", required=True)
    parser.add_argument("--view-seeds", default="42")
    parser.add_argument("--n-views", type=int, default=5)
    parser.add_argument("--batch-size", type=int, default=512)
    parser.add_argument("--bootstrap", type=int, default=1000)
    parser.add_argument(
        "--output", default="experiments/hepg2_pilot/natural_prevalence_analysis.json"
    )
    args = parser.parse_args()

    import torch

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    view_seeds = [int(item.strip()) for item in args.view_seeds.split(",") if item.strip()]

    hct116_context = load_context_models(
        args.hct116_config,
        [x.strip() for x in args.hct116_context_checkpoints.split(",") if x.strip()],
        device,
    )
    hct116_m6anet = load_m6anet_models([args.hct116_m6anet_checkpoint], device)
    hepg2_context = load_context_models(
        args.hepg2_config,
        [x.strip() for x in args.hepg2_context_checkpoints.split(",") if x.strip()],
        device,
    )
    hepg2_m6anet = load_m6anet_models(
        [x.strip() for x in args.hepg2_m6anet_checkpoints.split(",") if x.strip()],
        device,
    )

    natural_cache = ROOT / args.natural_cache
    cache_meta = json.loads((natural_cache / "cache_meta.json").read_text(encoding="utf-8"))
    matched_test = pd.read_csv(ROOT / args.matched_cache / "Test" / "site_meta.csv")
    natural_test = pd.read_csv(natural_cache / "Test" / "site_meta.csv")
    matched_pos = set(
        zip(
            matched_test.loc[matched_test["label"] == 1, "transcript_id"].astype(str),
            matched_test.loc[matched_test["label"] == 1, "transcript_position"].astype(int),
        )
    )
    natural_pos = set(
        zip(
            natural_test.loc[natural_test["label"] == 1, "transcript_id"].astype(str),
            natural_test.loc[natural_test["label"] == 1, "transcript_position"].astype(int),
        )
    )
    prevalence_overlap = {
        "matched_test_positives": int(len(matched_pos)),
        "natural_test_positives": int(len(natural_pos)),
        "shared_positive_site_keys": int(len(matched_pos & natural_pos)),
        "added_negative_background_sites": int(
            (natural_test["label"] == 0).sum() - (matched_test["label"] == 0).sum()
        ),
    }
    zero_shot_records = []
    in_domain_records = []
    first_payload = None

    for view_seed in view_seeds:
        # Zero-shot: HCT116-trained models, natural-prevalence HepG2 Test, threshold-free metrics.
        zs_context, zs_y, zs_n = predict_ensemble(
            hct116_context,
            natural_cache,
            "Test",
            args.hct116_config,
            view_seed,
            args.n_views,
            args.batch_size,
            device,
            use_base=False,
        )
        zs_m6, zs_m6_y, zs_m6_n = predict_ensemble(
            hct116_m6anet,
            natural_cache,
            "Test",
            args.hct116_config,
            view_seed,
            args.n_views,
            args.batch_size,
            device,
            use_base=True,
        )
        if not np.array_equal(zs_y, zs_m6_y) or not np.array_equal(zs_n, zs_m6_n):
            raise RuntimeError("Zero-shot predictions are not aligned")
        zs_context_prob = zs_context.mean(axis=1)
        zs_m6_prob = zs_m6.mean(axis=1)
        zero_shot_records.append(
            {
                "view_seed": view_seed,
                "context_residual": compute_metrics(zs_y, zs_context_prob, 0.5),
                "m6anet": compute_metrics(zs_y, zs_m6_prob, 0.5),
                "coverage_context": coverage_metrics(zs_y, zs_context_prob, zs_n, 0.5),
                "coverage_m6anet": coverage_metrics(zs_y, zs_m6_prob, zs_n, 0.5),
            }
        )

        # In-domain: target-domain models, thresholds selected on natural-prevalence Val.
        id_context_val, id_context_val_y, _ = predict_ensemble(
            hepg2_context,
            natural_cache,
            "Val",
            args.hepg2_config,
            view_seed,
            args.n_views,
            args.batch_size,
            device,
            use_base=False,
        )
        id_m6_val, id_m6_val_y, _ = predict_ensemble(
            hepg2_m6anet,
            natural_cache,
            "Val",
            args.hepg2_config,
            view_seed,
            args.n_views,
            args.batch_size,
            device,
            use_base=True,
        )
        context_threshold = choose_threshold(
            id_context_val_y, id_context_val.mean(axis=1)
        )
        m6_threshold = choose_threshold(id_m6_val_y, id_m6_val.mean(axis=1))

        id_context, id_y, id_n = predict_ensemble(
            hepg2_context,
            natural_cache,
            "Test",
            args.hepg2_config,
            view_seed,
            args.n_views,
            args.batch_size,
            device,
            use_base=False,
        )
        id_m6, id_m6_y, id_m6_n = predict_ensemble(
            hepg2_m6anet,
            natural_cache,
            "Test",
            args.hepg2_config,
            view_seed,
            args.n_views,
            args.batch_size,
            device,
            use_base=True,
        )
        if not np.array_equal(id_y, id_m6_y) or not np.array_equal(id_n, id_m6_n):
            raise RuntimeError("In-domain predictions are not aligned")
        context_prob = id_context.mean(axis=1)
        m6_prob = id_m6.mean(axis=1)
        in_domain_records.append(
            {
                "view_seed": view_seed,
                "context_residual": compute_metrics(id_y, context_prob, context_threshold),
                "m6anet": compute_metrics(id_y, m6_prob, m6_threshold),
                "coverage_context": coverage_metrics(id_y, context_prob, id_n, context_threshold),
                "coverage_m6anet": coverage_metrics(id_y, m6_prob, id_n, m6_threshold),
            }
        )

        if first_payload is None:
            first_payload = {
                "y_true": zs_y.astype(np.float32),
                "n_reads": zs_n.astype(np.int32),
                "zero_shot_context": zs_context_prob.astype(np.float32),
                "zero_shot_m6anet": zs_m6_prob.astype(np.float32),
                "in_domain_context": context_prob.astype(np.float32),
                "in_domain_m6anet": m6_prob.astype(np.float32),
            }

        print(
            f"view_seed={view_seed} zero-shot Context ROC={zero_shot_records[-1]['context_residual']['roc_auc']:.5f} "
            f"PR={zero_shot_records[-1]['context_residual']['pr_auc']:.5f}; "
            f"m6Anet ROC={zero_shot_records[-1]['m6anet']['roc_auc']:.5f} "
            f"PR={zero_shot_records[-1]['m6anet']['pr_auc']:.5f}",
            flush=True,
        )
        print(
            f"view_seed={view_seed} in-domain Context ROC={in_domain_records[-1]['context_residual']['roc_auc']:.5f} "
            f"PR={in_domain_records[-1]['context_residual']['pr_auc']:.5f}; "
            f"m6Anet ROC={in_domain_records[-1]['m6anet']['roc_auc']:.5f} "
            f"PR={in_domain_records[-1]['m6anet']['pr_auc']:.5f}",
            flush=True,
        )

    zero_shot_summary = {
        "context_residual": summarize([r["context_residual"] for r in zero_shot_records]),
        "m6anet": summarize([r["m6anet"] for r in zero_shot_records]),
        "coverage_context": zero_shot_records[0]["coverage_context"],
        "coverage_m6anet": zero_shot_records[0]["coverage_m6anet"],
    }
    in_domain_summary = {
        "context_residual": summarize([r["context_residual"] for r in in_domain_records]),
        "m6anet": summarize([r["m6anet"] for r in in_domain_records]),
        "coverage_context": in_domain_records[0]["coverage_context"],
        "coverage_m6anet": in_domain_records[0]["coverage_m6anet"],
    }

    y = first_payload["y_true"]
    in_domain_boot = paired_bootstrap(
        y,
        first_payload["in_domain_context"],
        first_payload["in_domain_m6anet"],
        n_boot=args.bootstrap,
        seed=42,
    )
    zero_shot_boot = paired_bootstrap(
        y,
        first_payload["zero_shot_context"],
        first_payload["zero_shot_m6anet"],
        n_boot=args.bootstrap,
        seed=42,
    )

    matched_path = ROOT / "experiments/hepg2_pilot/generalization_analysis.json"
    matched = json.loads(matched_path.read_text(encoding="utf-8")) if matched_path.exists() else None

    output = {
        "natural_prevalence": {
            "cache": str(natural_cache),
            "cache_meta": cache_meta,
            "matched_test_overlap": prevalence_overlap,
            "zero_shot": zero_shot_summary,
            "in_domain": in_domain_summary,
            "paired_bootstrap_first_view_seed": {
                "zero_shot": zero_shot_boot,
                "in_domain": in_domain_boot,
            },
        },
        "matched_5seed_reference": matched,
        "protocol": {
            "view_seeds": view_seeds,
            "n_views_per_model": args.n_views,
            "threshold_policy": (
                "Zero-shot uses threshold-free ROC/PR; in-domain thresholds are selected "
                "on natural-prevalence Val and applied to natural-prevalence Test."
            ),
            "note": (
                "Negative_background sites are sites absent from the GSE121942 Control "
                "positive list, not experimentally validated negatives; natural-prevalence "
                "metrics are therefore a label-noise sensitivity analysis. With only 0.28% "
                "positives, thresholded F1/MCC are unstable; ROC/PR are the primary metrics."
            ),
        },
    }
    output_path = ROOT / args.output
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(output, indent=2), encoding="utf-8")
    np.savez_compressed(
        output_path.with_suffix(".npz"),
        y_true=first_payload["y_true"],
        n_reads=first_payload["n_reads"],
        zero_shot_context=first_payload["zero_shot_context"],
        zero_shot_m6anet=first_payload["zero_shot_m6anet"],
        in_domain_context=first_payload["in_domain_context"],
        in_domain_m6anet=first_payload["in_domain_m6anet"],
    )

    lines = [
        "# HepG2 Natural-Prevalence Sensitivity Analysis",
        "",
        "This supplementary analysis evaluates all eligible positive and negative_background sites in the held-out HepG2 Val/Test transcripts. Negative_background sites are not experimentally validated negatives, so this is a label-noise sensitivity analysis rather than a replacement for the matched design.",
        "",
        f"Proportion of positives: {cache_meta['splits']['Test']['n_positive']} / {cache_meta['splits']['Test']['n_sites']} = {cache_meta['splits']['Test']['positive_rate']:.5f}",
        "",
        "| Setting | Model | ROC AUC | PR AUC | Accuracy | F1 | MCC |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for setting_name, summary in (("Zero-shot", zero_shot_summary), ("In-domain", in_domain_summary)):
        for method_name, key in (("ContextResidualMIL", "context_residual"), ("m6Anet", "m6anet")):
            s = summary[key]
            if setting_name == "Zero-shot":
                lines.append(
                    f"| {setting_name} | {method_name} | {s['roc_auc']['mean']:.4f} +/- {s['roc_auc']['std']:.4f} | "
                    f"{s['pr_auc']['mean']:.4f} +/- {s['pr_auc']['std']:.4f} | — | — | — |"
                )
            else:
                lines.append(
                    f"| {setting_name} | {method_name} | {s['roc_auc']['mean']:.4f} +/- {s['roc_auc']['std']:.4f} | "
                    f"{s['pr_auc']['mean']:.4f} +/- {s['pr_auc']['std']:.4f} | "
                    f"{s['accuracy']['mean']:.4f} +/- {s['accuracy']['std']:.4f} | "
                    f"{s['f1']['mean']:.4f} +/- {s['f1']['std']:.4f} | "
                    f"{s['mcc']['mean']:.4f} +/- {s['mcc']['std']:.4f} |"
                )
    lines.extend(["", "## Paired bootstrap (first view seed)", ""])
    for name, boot in (("in-domain", in_domain_boot), ("zero-shot", zero_shot_boot)):
        dpr, droc = boot["delta_pr_auc"], boot["delta_roc_auc"]
        lines.append(
            f"- {name}: Delta PR={dpr['mean']:+.4f} [{dpr['ci95_low']:+.4f}, {dpr['ci95_high']:+.4f}], "
            f"Delta ROC={droc['mean']:+.4f} [{droc['ci95_low']:+.4f}, {droc['ci95_high']:+.4f}]"
        )
    output_path.with_suffix(".md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines), flush=True)
    print("saved", output_path, flush=True)


if __name__ == "__main__":
    main()
