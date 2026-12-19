from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

from datasets import CachedHCT116BagDataset
from evaluate_context_model import build_model, infer, load_yaml, paired_bootstrap
from models import ContextResidualMILModel, load_m6anet_into_context_model


def metric_pair(y: np.ndarray, probs: np.ndarray) -> dict:
    return {
        "roc_auc": float(roc_auc_score(y, probs)),
        "pr_auc": float(average_precision_score(y, probs)),
    }


def mean_std(values: list[float]) -> dict:
    arr = np.asarray(values, dtype=np.float64)
    return {
        "mean": float(arr.mean()),
        "std": float(arr.std(ddof=1)) if len(arr) > 1 else 0.0,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache-dir", required=True)
    parser.add_argument("--config", default="configs/context_residual_final.yaml")
    parser.add_argument("--checkpoints", required=True)
    parser.add_argument("--m6anet-checkpoint", default="results/m6anet_train_full_50epoch/avg_loss.pt")
    parser.add_argument("--m6anet-checkpoints", default="", help="Optional comma-separated checkpoints for a multi-seed m6Anet ensemble")
    parser.add_argument("--view-seeds", default="42,123,2024")
    parser.add_argument("--n-views", type=int, default=5)
    parser.add_argument("--batch-size", type=int, default=512)
    parser.add_argument("--bootstrap", type=int, default=1000)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    import torch

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    cfg = load_yaml(args.config)
    checkpoint_paths = [x.strip() for x in args.checkpoints.split(",") if x.strip()]
    if not checkpoint_paths:
        raise ValueError("At least one checkpoint is required")
    models = [build_model(cfg, path, device)[0] for path in checkpoint_paths]

    base_checkpoints = (
        [x.strip() for x in args.m6anet_checkpoints.split(",") if x.strip()]
        if args.m6anet_checkpoints
        else [args.m6anet_checkpoint]
    )
    base_models = []
    for base_checkpoint in base_checkpoints:
        base_model = ContextResidualMILModel(
            use_segmentation=False,
            use_transformer=False,
            freeze_base=True,
        ).to(device)
        load_m6anet_into_context_model(base_model, base_checkpoint, map_location="cpu")
        base_model.eval()
        base_models.append(base_model)

    cache_dir = Path(args.cache_dir)
    cache_meta_path = cache_dir / "cache_meta.json"
    cache_meta = json.loads(cache_meta_path.read_text(encoding="utf-8")) if cache_meta_path.exists() else {}
    split_name = cache_meta.get("split_name", "Test")
    meta = pd.read_csv(cache_dir / split_name / "site_meta.csv")
    original_set_type = meta.get("original_set_type", pd.Series(["External"] * len(meta))).astype(str)
    all_labels = np.load(cache_dir / split_name / "labels.npy")

    set_types = set(original_set_type)
    masks = {}

    # Generic external-validation groups (e.g. HepG2: positive + matched/background negatives).
    if {"positive", "negative_matched"}.issubset(set_types):
        masks["matched"] = original_set_type.isin(["positive", "negative_matched"]).to_numpy()
    negative_types = {value for value in set_types if value.startswith("negative_")}
    if "positive" in set_types and negative_types:
        masks["all_eligible"] = original_set_type.isin({"positive", *negative_types}).to_numpy()

    # Backward-compatible split-based subsets.
    if "Test" in set_types:
        masks["heldout_test"] = (original_set_type == "Test").to_numpy()
    if "Val" in set_types:
        masks["heldout_val"] = (original_set_type == "Val").to_numpy()
    if "Train" in set_types:
        masks["seen_train_positions"] = (original_set_type == "Train").to_numpy()

    if not masks:
        masks["all"] = np.ones(len(meta), dtype=bool)

    valid_masks = {}
    for subset_name, mask in masks.items():
        subset_labels = all_labels[mask]
        n_subset = len(subset_labels)
        n_positive = int(subset_labels.sum())
        if n_subset > 0 and 0 < n_positive < n_subset:
            valid_masks[subset_name] = mask
        else:
            print(
                f"[skip subset] {subset_name}: sites={n_subset}, positives={n_positive}",
                flush=True,
            )
    masks = valid_masks
    if not masks:
        raise ValueError("External validation data must contain at least one subset with both positive and negative sites")

    seeds = [int(x.strip()) for x in args.view_seeds.split(",") if x.strip()]
    per_seed = []
    bootstrap_data = None
    first_view_predictions = None

    for view_seed in seeds:
        dataset = CachedHCT116BagDataset(
            cache_dir,
            split=split_name,
            max_reads=20,
            n_views=args.n_views,
            sample_mode="random",
            seed=view_seed,
            deterministic_views=True,
            normalize=cfg.get("normalize", True),
            norm_path=cfg["norm_path"],
        )
        model_probs = []
        for model in models:
            probs, _, labels, n_reads = infer(model, dataset, device, args.batch_size)
            model_probs.append(probs)
        base_prob_list = []
        for base_model in base_models:
            _, model_base_probs, labels, n_reads = infer(
                base_model, dataset, device, args.batch_size
            )
            base_prob_list.append(model_base_probs)
        base_probs = np.mean(np.stack(base_prob_list, axis=0), axis=0)

        probs_stack = np.stack(model_probs, axis=0)
        final_ensemble_probs = probs_stack.mean(axis=0)

        if first_view_predictions is None:
            first_view_predictions = {
                "view_seed": int(view_seed),
                "y_true": labels.astype(np.float32).copy(),
                "final_ensemble_probs": final_ensemble_probs.mean(axis=1).astype(np.float32),
                "m6anet_probs": base_probs.mean(axis=1).astype(np.float32),
                "n_reads": n_reads.astype(np.int32).copy(),
                "original_set_type": original_set_type.to_numpy(dtype=str),
            }

        record = {
            "view_seed": view_seed,
            "n_models": len(models),
            "n_views_per_model": args.n_views,
            "subsets": {},
        }
        for subset_name, mask in masks.items():
            y = labels[mask]
            final = final_ensemble_probs[mask]
            base = base_probs[mask]
            per_model = [model_probs[i][mask] for i in range(len(models))]
            single_metrics = [metric_pair(y, p.mean(axis=1)) for p in per_model]
            ensemble_metric = metric_pair(y, final.mean(axis=1))
            base_metric = metric_pair(y, base.mean(axis=1))
            record["subsets"][subset_name] = {
                "n_sites": int(len(y)),
                "n_positive": int(y.sum()),
                "final_single_models": single_metrics,
                "final_single_roc_mean": float(np.mean([m["roc_auc"] for m in single_metrics])),
                "final_single_pr_mean": float(np.mean([m["pr_auc"] for m in single_metrics])),
                "final_single_roc_std": float(np.std([m["roc_auc"] for m in single_metrics], ddof=1)) if len(single_metrics) > 1 else 0.0,
                "final_single_pr_std": float(np.std([m["pr_auc"] for m in single_metrics], ddof=1)) if len(single_metrics) > 1 else 0.0,
                "final_ensemble": ensemble_metric,
                "m6anet": base_metric,
                "delta_ensemble_vs_m6anet": {
                    "roc_auc": ensemble_metric["roc_auc"] - base_metric["roc_auc"],
                    "pr_auc": ensemble_metric["pr_auc"] - base_metric["pr_auc"],
                },
            }
            if bootstrap_data is None:
                bootstrap_data = {name: None for name in masks}
            if bootstrap_data.get(subset_name) is None:
                bootstrap_data[subset_name] = (y, final.mean(axis=1), base.mean(axis=1))
        per_seed.append(record)
        print(f"view_seed={view_seed} done", flush=True)

    subset_names = list(masks)
    summary_subsets = {}
    for subset_name in subset_names:
        ens_pr = [r["subsets"][subset_name]["final_ensemble"]["pr_auc"] for r in per_seed]
        ens_roc = [r["subsets"][subset_name]["final_ensemble"]["roc_auc"] for r in per_seed]
        base_pr = [r["subsets"][subset_name]["m6anet"]["pr_auc"] for r in per_seed]
        base_roc = [r["subsets"][subset_name]["m6anet"]["roc_auc"] for r in per_seed]
        single_pr = [r["subsets"][subset_name]["final_single_pr_mean"] for r in per_seed]
        single_roc = [r["subsets"][subset_name]["final_single_roc_mean"] for r in per_seed]
        y0, pf0, pb0 = bootstrap_data[subset_name]
        summary_subsets[subset_name] = {
            "n_sites": int(len(y0)),
            "n_positive": int(y0.sum()),
            "final_single_pr": mean_std(single_pr),
            "final_single_roc": mean_std(single_roc),
            "final_ensemble_pr": mean_std(ens_pr),
            "final_ensemble_roc": mean_std(ens_roc),
            "m6anet_pr": mean_std(base_pr),
            "m6anet_roc": mean_std(base_roc),
            "delta_ensemble_pr": mean_std([a - b for a, b in zip(ens_pr, base_pr)]),
            "delta_ensemble_roc": mean_std([a - b for a, b in zip(ens_roc, base_roc)]),
            "bootstrap_first_view_seed": paired_bootstrap(y0, pf0, pb0, n_boot=args.bootstrap, seed=42),
        }

    output = {
        "cache_dir": str(cache_dir),
        "cache_meta": cache_meta,
        "checkpoints": checkpoint_paths,
        "m6anet_checkpoint": args.m6anet_checkpoint,
        "m6anet_checkpoints": base_checkpoints,
        "view_seeds": seeds,
        "per_view_seed": per_seed,
        "summary": summary_subsets,
    }
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(output, indent=2), encoding="utf-8")
    np.savez_compressed(
        output_path.with_suffix(".npz"),
        y_true=first_view_predictions["y_true"],
        final_ensemble_probs=first_view_predictions["final_ensemble_probs"],
        m6anet_probs=first_view_predictions["m6anet_probs"],
        n_reads=first_view_predictions["n_reads"],
        original_set_type=first_view_predictions["original_set_type"],
        view_seed=np.asarray(first_view_predictions["view_seed"], dtype=np.int32),
    )

    lines = [
        "# External Validation Summary",
        "",
        f"Cache: {cache_dir}",
        f"View seeds: {seeds}; models: {len(models)}; views per model: {args.n_views}",
        "Bootstrap CI uses the first view seed; positive ΔPR means final ensemble > m6Anet.",
        "",
        "| Subset | Sites | Pos | Final Single ROC | Final Single PR | Final Ensemble ROC | Final Ensemble PR | m6Anet ROC | m6Anet PR | ΔEns PR | Bootstrap ΔPR 95% CI |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for name in subset_names:
        s = summary_subsets[name]
        boot = s["bootstrap_first_view_seed"]["delta_pr_auc"]
        lines.append(
            f"| {name} | {s['n_sites']} | {s['n_positive']} | "
            f"{s['final_single_roc']['mean']:.4f} ± {s['final_single_roc']['std']:.4f} | "
            f"{s['final_single_pr']['mean']:.4f} ± {s['final_single_pr']['std']:.4f} | "
            f"{s['final_ensemble_roc']['mean']:.4f} ± {s['final_ensemble_roc']['std']:.4f} | "
            f"{s['final_ensemble_pr']['mean']:.4f} ± {s['final_ensemble_pr']['std']:.4f} | "
            f"{s['m6anet_roc']['mean']:.4f} ± {s['m6anet_roc']['std']:.4f} | "
            f"{s['m6anet_pr']['mean']:.4f} ± {s['m6anet_pr']['std']:.4f} | "
            f"{s['delta_ensemble_pr']['mean']:+.4f} | "
            f"[{boot['ci95_low']:+.4f}, {boot['ci95_high']:+.4f}] |"
        )
    (output_path.with_suffix(".md")).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines), flush=True)
    print("saved", output_path, flush=True)


if __name__ == "__main__":
    main()
