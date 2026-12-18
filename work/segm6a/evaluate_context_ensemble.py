from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from datasets import CachedHCT116BagDataset
from evaluate_context_model import (
    build_model,
    coverage_strata,
    ensemble_metrics,
    infer,
    load_yaml,
    paired_bootstrap,
)
from train_baselines import choose_threshold


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkpoints", required=True, help="Comma-separated model checkpoints")
    parser.add_argument("--config", required=True)
    parser.add_argument("--view-seeds", default="42,123,2024")
    parser.add_argument("--n-views", type=int, default=5)
    parser.add_argument("--batch-size", type=int, default=512)
    parser.add_argument("--bootstrap", type=int, default=1000)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    import torch

    cfg = load_yaml(args.config)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    checkpoint_paths = [x.strip() for x in args.checkpoints.split(",") if x.strip()]
    models = []
    for path in checkpoint_paths:
        model, _ = build_model(cfg, path, device)
        models.append(model)
    print(f"loaded {len(models)} models", flush=True)

    seeds = [int(x.strip()) for x in args.view_seeds.split(",") if x.strip()]
    per_seed = []
    first_data = None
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
        val_final_models, test_final_models = [], []
        val_y = test_y = base_test = test_n = None
        base_val = None
        for model in models:
            vf, vb, vy, _ = infer(model, val_ds, device, args.batch_size)
            tf, tb, ty, tn = infer(model, test_ds, device, args.batch_size)
            val_final_models.append(vf)
            test_final_models.append(tf)
            val_y, test_y, test_n = vy, ty, tn
            if base_val is None:
                base_val = vb
            if base_test is None:
                base_test = tb

        val_ens = np.mean(np.stack(val_final_models, axis=0), axis=0)
        test_ens = np.mean(np.stack(test_final_models, axis=0), axis=0)
        th_final = choose_threshold(val_y, val_ens.mean(axis=1))
        th_base = choose_threshold(val_y, base_val.mean(axis=1))
        record = {
            "view_seed": seed,
            "n_models": len(models),
            "n_views_per_model": args.n_views,
            "ensemble": ensemble_metrics(test_y, test_ens, th_final),
            "base": ensemble_metrics(test_y, base_test, th_base),
            "individual_models": [],
        }
        for i, tf in enumerate(test_final_models):
            m = ensemble_metrics(test_y, tf, th_final)
            m["checkpoint"] = checkpoint_paths[i]
            record["individual_models"].append(m)
        per_seed.append(record)
        print(
            f"seed={seed} ENSEMBLE PR={record['ensemble']['pr_auc']:.5f} ROC={record['ensemble']['roc_auc']:.5f} "
            f"BASE PR={record['base']['pr_auc']:.5f} ROC={record['base']['roc_auc']:.5f}",
            flush=True,
        )
        if first_data is None:
            first_data = (test_y, test_ens.mean(axis=1), base_test.mean(axis=1), test_n)

    ens_pr = np.array([r["ensemble"]["pr_auc"] for r in per_seed])
    ens_roc = np.array([r["ensemble"]["roc_auc"] for r in per_seed])
    base_pr = np.array([r["base"]["pr_auc"] for r in per_seed])
    base_roc = np.array([r["base"]["roc_auc"] for r in per_seed])
    y0, pf0, pb0, n0 = first_data
    summary = {
        "checkpoints": checkpoint_paths,
        "evaluation": f"probability average over {len(models)} models x {args.n_views} independent 20-read views",
        "per_seed": per_seed,
        "mean_over_seeds": {
            "ensemble_pr_auc_mean": float(ens_pr.mean()),
            "ensemble_pr_auc_std": float(ens_pr.std(ddof=1)) if len(ens_pr) > 1 else 0.0,
            "ensemble_roc_auc_mean": float(ens_roc.mean()),
            "ensemble_roc_auc_std": float(ens_roc.std(ddof=1)) if len(ens_roc) > 1 else 0.0,
            "base_pr_auc_mean": float(base_pr.mean()),
            "base_pr_auc_std": float(base_pr.std(ddof=1)) if len(base_pr) > 1 else 0.0,
            "base_roc_auc_mean": float(base_roc.mean()),
            "base_roc_auc_std": float(base_roc.std(ddof=1)) if len(base_roc) > 1 else 0.0,
        },
        "bootstrap_first_seed": paired_bootstrap(y0, pf0, pb0, n_boot=args.bootstrap, seed=42),
        "coverage_strata_ensemble": coverage_strata(y0, pf0, n0),
        "coverage_strata_base": coverage_strata(y0, pb0, n0),
    }
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    np.savez_compressed(
        out.with_suffix(".npz"),
        y_true=y0,
        final_probs=pf0,
        base_probs=pb0,
        n_reads=n0,
    )
    print(json.dumps(summary["mean_over_seeds"], indent=2), flush=True)
    print("saved", out, flush=True)


if __name__ == "__main__":
    main()