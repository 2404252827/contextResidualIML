from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from datasets import CachedHCT116BagDataset
from evaluate_context_model import ensemble_metrics, infer, load_yaml, paired_bootstrap
from train_baselines import choose_threshold
from models import ContextResidualMILModel, load_m6anet_into_context_model


def mean_std(values):
    arr = np.asarray(values, dtype=np.float64)
    return {"mean": float(arr.mean()), "std": float(arr.std(ddof=1)) if len(arr) > 1 else 0.0}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache-dir", default="cache/hct116_full")
    parser.add_argument("--config", default="configs/context_residual_final.yaml")
    parser.add_argument("--m6anet-checkpoint", required=True)
    parser.add_argument("--view-seeds", default="42,123,2024")
    parser.add_argument("--n-views", type=int, default=5)
    parser.add_argument("--batch-size", type=int, default=512)
    parser.add_argument("--bootstrap", type=int, default=1000)
    parser.add_argument("--final-npz", default="experiments/final_ablation/ensemble_context_residual_final.npz")
    parser.add_argument("--final-json", default="experiments/final_ablation/ensemble_context_residual_final.json")
    parser.add_argument("--output", default="experiments/final_analysis/official_m6anet_reference.json")
    args = parser.parse_args()

    import torch

    cfg = load_yaml(args.config)
    cfg["cache_dir"] = args.cache_dir
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    base_model = ContextResidualMILModel(freeze_base=True).to(device)
    load_m6anet_into_context_model(base_model, args.m6anet_checkpoint, map_location="cpu")
    base_model.eval()
    seeds = [int(x.strip()) for x in args.view_seeds.split(",") if x.strip()]

    per_seed = []
    first = None
    for seed in seeds:
        val_ds = CachedHCT116BagDataset(
            cfg["cache_dir"], split="Val", max_reads=cfg.get("max_reads", 20),
            n_views=args.n_views, sample_mode="random", seed=seed,
            deterministic_views=True, normalize=cfg.get("normalize", True), norm_path=cfg["norm_path"],
        )
        test_ds = CachedHCT116BagDataset(
            cfg["cache_dir"], split="Test", max_reads=cfg.get("max_reads", 20),
            n_views=args.n_views, sample_mode="random", seed=seed,
            deterministic_views=True, normalize=cfg.get("normalize", True), norm_path=cfg["norm_path"],
        )
        _, val_base, val_y, _ = infer(base_model, val_ds, device, args.batch_size)
        _, test_base, test_y, test_n = infer(base_model, test_ds, device, args.batch_size)
        threshold = choose_threshold(val_y, val_base.mean(axis=1))
        metrics = ensemble_metrics(test_y, test_base, threshold)
        per_seed.append({"view_seed": seed, "metrics": metrics})
        print(f"seed={seed} m6Anet PR={metrics['pr_auc']:.5f} ROC={metrics['roc_auc']:.5f}", flush=True)
        if first is None:
            first = (test_y, test_base.mean(axis=1), test_n)

    y0, m6_probs, n0 = first
    summary = {
        "m6anet_checkpoint": args.m6anet_checkpoint,
        "cache_dir": args.cache_dir,
        "view_seeds": seeds,
        "n_views": args.n_views,
        "per_seed": per_seed,
        "mean_over_seeds": {
            "roc_auc": mean_std([r["metrics"]["roc_auc"] for r in per_seed]),
            "pr_auc": mean_std([r["metrics"]["pr_auc"] for r in per_seed]),
            "f1": mean_std([r["metrics"]["f1"] for r in per_seed]),
            "mcc": mean_std([r["metrics"]["mcc"] for r in per_seed]),
            "precision": mean_std([r["metrics"]["precision"] for r in per_seed]),
            "recall": mean_std([r["metrics"]["recall"] for r in per_seed]),
        },
    }

    final_npz = Path(args.final_npz)
    final_json = Path(args.final_json)
    if final_npz.exists():
        fz = np.load(final_npz)
        fy = fz["y_true"]
        fp = fz["final_probs"]
        if len(fy) != len(y0) or not np.allclose(fy, y0):
            raise ValueError("Final ensemble NPZ and m6Anet reference test labels are not aligned")
        if final_json.exists():
            fj = json.loads(final_json.read_text(encoding="utf-8"))
            f_threshold = float(fj["per_seed"][0]["ensemble"]["threshold"])
        else:
            f_threshold = 0.5
        final_metrics = ensemble_metrics(fy, np.repeat(fp[:, None], 1, axis=1), f_threshold)
        summary["final_ensemble_seed42"] = final_metrics
        summary["paired_bootstrap_vs_final_seed42"] = paired_bootstrap(
            fy, fp, m6_probs, n_boot=args.bootstrap, seed=42
        )

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    np.savez_compressed(
        out_path.with_suffix(".npz"),
        y_true=y0,
        m6anet_probs=m6_probs,
        n_reads=n0,
        view_seed=np.asarray(seeds[0], dtype=np.int32),
    )
    print(json.dumps(summary["mean_over_seeds"], indent=2), flush=True)
    if "paired_bootstrap_vs_final_seed42" in summary:
        print("paired bootstrap", json.dumps(summary["paired_bootstrap_vs_final_seed42"]["delta_pr_auc"], indent=2), flush=True)
    print("saved", out_path, flush=True)


if __name__ == "__main__":
    main()