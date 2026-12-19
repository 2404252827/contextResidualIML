from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import torch
from torch.utils.data import DataLoader

from datasets import CachedHCT116BagDataset
from evaluate_context_model import ensemble_metrics, load_yaml
from train_baselines import choose_threshold
from models import FixedWindowMILModel


def infer_fixed(model, dataset, device, batch_size=512):
    loader = DataLoader(dataset, batch_size=batch_size, shuffle=False, num_workers=0)
    probs = []
    labels = []
    n_reads = []
    model.eval()
    with torch.no_grad():
        for batch in loader:
            x = batch["features"].to(device)
            b, v, r, d = x.shape
            out = model(x.reshape(b * v, r, d))
            probs.append(out["site_probs"].reshape(b, v).detach().cpu().numpy())
            labels.append(batch["label"].numpy())
            n_reads.append(batch["n_reads"].numpy())
    return np.concatenate(probs, axis=0), np.concatenate(labels, axis=0), np.concatenate(n_reads, axis=0)


def infer_many_fixed(models, dataset, device, batch_size=512, num_workers=4):
    loader = DataLoader(
        dataset,
        batch_size=batch_size,
        shuffle=False,
        num_workers=num_workers,
        pin_memory=torch.cuda.is_available(),
    )
    probs = [[] for _ in models]
    labels, n_reads = [], []
    for model in models:
        model.eval()
    with torch.no_grad():
        for batch in loader:
            x = batch["features"].to(device)
            b, v, r, d = x.shape
            flat_x = x.reshape(b * v, r, d)
            for index, model in enumerate(models):
                out = model(flat_x)
                probs[index].append(
                    out["site_probs"].reshape(b, v).detach().cpu().numpy()
                )
            labels.append(batch["label"].numpy())
            n_reads.append(batch["n_reads"].numpy())
    return (
        [np.concatenate(parts, axis=0) for parts in probs],
        np.concatenate(labels, axis=0),
        np.concatenate(n_reads, axis=0),
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkpoints", required=True, help="Comma-separated checkpoints")
    parser.add_argument("--config", required=True)
    parser.add_argument("--view-seeds", default="42,123,2024")
    parser.add_argument("--n-views", type=int, default=5)
    parser.add_argument("--batch-size", type=int, default=512)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    cfg = load_yaml(args.config)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    paths = [p.strip() for p in args.checkpoints.split(",") if p.strip()]
    models = []
    for path in paths:
        state = torch.load(path, map_location=device, weights_only=False)
        model = FixedWindowMILModel(
            encoder_type=cfg["encoder_type"], input_dim=9,
            hidden_dim=cfg.get("hidden_dim", 64), dropout=cfg.get("dropout", 0.2),
        ).to(device)
        model.load_state_dict(state["model_state"])
        model.eval()
        models.append(model)
    print(f"loaded {len(models)} baseline models", flush=True)

    seeds = [int(x.strip()) for x in args.view_seeds.split(",") if x.strip()]
    per_seed = []
    first_data = None
    for seed in seeds:
        val_ds = CachedHCT116BagDataset(
            cfg["cache_dir"], split="Val", max_reads=cfg.get("max_reads", 20),
            n_views=args.n_views, sample_mode="random", seed=seed,
            deterministic_views=True, normalize=True, norm_path=cfg["norm_path"],
        )
        test_ds = CachedHCT116BagDataset(
            cfg["cache_dir"], split="Test", max_reads=cfg.get("max_reads", 20),
            n_views=args.n_views, sample_mode="random", seed=seed,
            deterministic_views=True, normalize=True, norm_path=cfg["norm_path"],
        )
        val_probs, val_y, _ = infer_many_fixed(
            models, val_ds, device, args.batch_size
        )
        test_probs, test_y, test_n = infer_many_fixed(
            models, test_ds, device, args.batch_size
        )

        val_ens = np.mean(np.stack(val_probs, axis=0), axis=0)
        test_ens = np.mean(np.stack(test_probs, axis=0), axis=0)
        threshold = choose_threshold(val_y, val_ens.mean(axis=1))
        record = {
            "view_seed": seed,
            "n_models": len(models),
            "n_views_per_model": args.n_views,
            "ensemble": ensemble_metrics(test_y, test_ens, threshold),
            "individual_models": [],
        }
        for i, tp in enumerate(test_probs):
            m = ensemble_metrics(test_y, tp, threshold)
            m["checkpoint"] = paths[i]
            record["individual_models"].append(m)
        per_seed.append(record)
        print(
            f"seed={seed} ENSEMBLE PR={record['ensemble']['pr_auc']:.5f} "
            f"ROC={record['ensemble']['roc_auc']:.5f}",
            flush=True,
        )
        if first_data is None:
            first_data = (test_y, test_ens.mean(axis=1), test_n)

    ens_pr = np.array([r["ensemble"]["pr_auc"] for r in per_seed])
    ens_roc = np.array([r["ensemble"]["roc_auc"] for r in per_seed])
    # Match the ContextResidualMIL single-model definition: mean +/- s.d. of each
    # training seed's own test metrics (5 views, validation-selected threshold).
    seed_single_pr, seed_single_roc = [], []
    for path in paths:
        metrics_path = Path(path).with_name("metrics.json")
        if not metrics_path.exists():
            seed_single_pr, seed_single_roc = [], []
            break
        seed_test = json.loads(metrics_path.read_text(encoding="utf-8"))["test"]
        seed_single_roc.append(float(seed_test["roc_auc"]))
        seed_single_pr.append(float(seed_test["pr_auc"]))
    if not seed_single_roc:
        seed_single_pr = [np.mean([m["pr_auc"] for m in r["individual_models"]]) for r in per_seed]
        seed_single_roc = [np.mean([m["roc_auc"] for m in r["individual_models"]]) for r in per_seed]
    single_pr = np.array(seed_single_pr)
    single_roc = np.array(seed_single_roc)
    y0, p0, n0 = first_data
    output = {
        "checkpoints": paths,
        "config": cfg,
        "evaluation": f"probability average over {len(models)} models x {args.n_views} independent 20-read views",
        "per_seed": per_seed,
        "mean_over_seeds": {
            "ensemble_pr_auc_mean": float(ens_pr.mean()),
            "ensemble_pr_auc_std": float(ens_pr.std(ddof=1)) if len(ens_pr) > 1 else 0.0,
            "ensemble_roc_auc_mean": float(ens_roc.mean()),
            "ensemble_roc_auc_std": float(ens_roc.std(ddof=1)) if len(ens_roc) > 1 else 0.0,
            "single_model_pr_auc_mean": float(single_pr.mean()),
            "single_model_pr_auc_std": float(single_pr.std(ddof=1)) if len(single_pr) > 1 else 0.0,
            "single_model_roc_auc_mean": float(single_roc.mean()),
            "single_model_roc_auc_std": float(single_roc.std(ddof=1)) if len(single_roc) > 1 else 0.0,
        },
    }
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(output, indent=2), encoding="utf-8")
    np.savez_compressed(out_path.with_suffix(".npz"), y_true=y0, ensemble_probs=p0, n_reads=n0, view_seed=np.asarray(seeds[0], dtype=np.int32))
    print(json.dumps(output["mean_over_seeds"], indent=2), flush=True)
    print("saved", out_path, flush=True)


if __name__ == "__main__":
    main()