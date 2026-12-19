from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import torch
import yaml
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    f1_score,
    matthews_corrcoef,
    precision_score,
    recall_score,
    roc_auc_score,
)
from torch.utils.data import DataLoader

from datasets import CachedHCT116BagDataset
from models import ContextResidualMILModel
from train_baselines import choose_threshold


def load_yaml(path: str | Path) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def build_model(cfg: dict, checkpoint_path: str | Path, device: torch.device):
    model = ContextResidualMILModel(
        input_dim=9,
        num_positions=3,
        stats_dim=3,
        hidden_dim=cfg.get("hidden_dim", 96),
        dropout=cfg.get("dropout", 0.15),
        transformer_layers=cfg.get("transformer_layers", 1),
        transformer_heads=cfg.get("transformer_heads", 4),
        use_segmentation=cfg.get("use_segmentation", True),
        use_transformer=cfg.get("use_transformer", True),
        use_contrast=cfg.get("use_contrast", False),
        freeze_base=bool(cfg.get("freeze_base", bool(cfg.get("m6anet_checkpoint")))),
        residual_init_zero=True,
    ).to(device)
    checkpoint = torch.load(checkpoint_path, map_location=device, weights_only=False)
    model.load_state_dict(checkpoint["model_state"])
    model.eval()
    return model, checkpoint


def infer(
    model,
    dataset,
    device: torch.device,
    batch_size: int = 512,
    num_workers: int = 0,
):
    loader = DataLoader(
        dataset,
        batch_size=batch_size,
        shuffle=False,
        num_workers=num_workers,
        pin_memory=torch.cuda.is_available(),
    )
    final_probs, base_probs, labels, n_reads = [], [], [], []
    with torch.no_grad():
        for batch in loader:
            x = batch["features"].to(device)
            k = batch["kmer_ids"].to(device)
            b, v, r, d = x.shape
            out = model(
                x.reshape(b * v, r, d),
                k.unsqueeze(1).expand(-1, v, -1).reshape(b * v, 3),
            )
            final_probs.append(out["site_probs"].reshape(b, v).cpu().numpy())
            base_probs.append(out["base_site_probs"].reshape(b, v).cpu().numpy())
            labels.append(batch["label"].numpy())
            n_reads.append(batch["n_reads"].numpy())
    return (
        np.concatenate(final_probs),
        np.concatenate(base_probs),
        np.concatenate(labels),
        np.concatenate(n_reads),
    )


def infer_many(
    models,
    dataset,
    device: torch.device,
    batch_size: int = 512,
    num_workers: int = 4,
):
    """Run multiple models over one DataLoader pass and retain per-model views."""
    for model in models:
        model.eval()
    loader = DataLoader(
        dataset,
        batch_size=batch_size,
        shuffle=False,
        num_workers=num_workers,
        pin_memory=torch.cuda.is_available(),
    )
    final_probs = [[] for _ in models]
    base_probs = [[] for _ in models]
    labels, n_reads = [], []
    with torch.no_grad():
        for batch in loader:
            x = batch["features"].to(device)
            k = batch["kmer_ids"].to(device)
            b, v, r, d = x.shape
            flat_x = x.reshape(b * v, r, d)
            flat_k = k.unsqueeze(1).expand(-1, v, -1).reshape(b * v, 3)
            for index, model in enumerate(models):
                out = model(flat_x, flat_k)
                final_probs[index].append(
                    out["site_probs"].reshape(b, v).cpu().numpy()
                )
                base_probs[index].append(
                    out["base_site_probs"].reshape(b, v).cpu().numpy()
                )
            labels.append(batch["label"].numpy())
            n_reads.append(batch["n_reads"].numpy())
    return (
        [np.concatenate(parts) for parts in final_probs],
        [np.concatenate(parts) for parts in base_probs],
        np.concatenate(labels),
        np.concatenate(n_reads),
    )


def threshold_metrics(y: np.ndarray, p: np.ndarray, threshold: float) -> dict:
    pred = (p >= threshold).astype(np.int64)
    return {
        "accuracy": float(accuracy_score(y, pred)),
        "precision": float(precision_score(y, pred, zero_division=0)),
        "recall": float(recall_score(y, pred, zero_division=0)),
        "f1": float(f1_score(y, pred, zero_division=0)),
        "mcc": float(matthews_corrcoef(y, pred)),
        "threshold": float(threshold),
    }


def ensemble_metrics(y: np.ndarray, probs: np.ndarray, threshold: float) -> dict:
    p = probs.mean(axis=1)
    result = {
        "roc_auc": float(roc_auc_score(y, p)),
        "pr_auc": float(average_precision_score(y, p)),
    }
    result.update(threshold_metrics(y, p, threshold))
    result["view_pr_auc"] = [float(average_precision_score(y, probs[:, i])) for i in range(probs.shape[1])]
    result["view_roc_auc"] = [float(roc_auc_score(y, probs[:, i])) for i in range(probs.shape[1])]
    return result


def paired_bootstrap(y, p_final, p_base, n_boot=1000, seed=42):
    rng = np.random.default_rng(seed)
    n = len(y)
    ap_final, ap_base, ap_diff = [], [], []
    roc_final, roc_base, roc_diff = [], [], []
    for _ in range(n_boot):
        idx = rng.integers(0, n, size=n)
        yy = y[idx]
        if yy.sum() == 0 or yy.sum() == len(yy):
            continue
        f = p_final[idx]
        b = p_base[idx]
        af, ab = average_precision_score(yy, f), average_precision_score(yy, b)
        rf, rb = roc_auc_score(yy, f), roc_auc_score(yy, b)
        ap_final.append(af); ap_base.append(ab); ap_diff.append(af - ab)
        roc_final.append(rf); roc_base.append(rb); roc_diff.append(rf - rb)

    def summary(values):
        arr = np.asarray(values)
        return {
            "mean": float(arr.mean()),
            "ci95_low": float(np.percentile(arr, 2.5)),
            "ci95_high": float(np.percentile(arr, 97.5)),
        }

    return {
        "n_bootstrap": len(ap_diff),
        "final_pr_auc": summary(ap_final),
        "base_pr_auc": summary(ap_base),
        "delta_pr_auc": summary(ap_diff),
        "p_delta_pr_positive": float(np.mean(np.asarray(ap_diff) > 0)),
        "final_roc_auc": summary(roc_final),
        "base_roc_auc": summary(roc_base),
        "delta_roc_auc": summary(roc_diff),
        "p_delta_roc_positive": float(np.mean(np.asarray(roc_diff) > 0)),
    }


def coverage_strata(y, p, n_reads):
    bins = [(20, 49), (50, 99), (100, 199), (200, 10**9)]
    out = []
    for lo, hi in bins:
        mask = (n_reads >= lo) & (n_reads <= hi)
        if mask.sum() == 0 or len(np.unique(y[mask])) < 2:
            continue
        out.append(
            {
                "coverage": f"{lo}-{hi if hi < 10**9 else '+'}",
                "n_sites": int(mask.sum()),
                "n_positive": int(y[mask].sum()),
                "pr_auc": float(average_precision_score(y[mask], p[mask])),
                "roc_auc": float(roc_auc_score(y[mask], p[mask])),
            }
        )
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkpoint", required=True)
    parser.add_argument("--config", required=True)
    parser.add_argument("--view-seeds", default="42,123,2024")
    parser.add_argument("--n-views", type=int, default=5)
    parser.add_argument("--batch-size", type=int, default=512)
    parser.add_argument("--bootstrap", type=int, default=1000)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    cfg = load_yaml(args.config)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model, checkpoint = build_model(cfg, args.checkpoint, device)
    seeds = [int(x.strip()) for x in args.view_seeds.split(",") if x.strip()]

    per_seed = []
    first_seed_data = None
    for seed in seeds:
        val_ds = CachedHCT116BagDataset(
            cfg["cache_dir"],
            split="Val",
            max_reads=cfg.get("max_reads", 20),
            n_views=args.n_views,
            sample_mode="random",
            seed=seed,
            deterministic_views=True,
            normalize=cfg.get("normalize", True),
            norm_path=cfg["norm_path"],
        )
        test_ds = CachedHCT116BagDataset(
            cfg["cache_dir"],
            split="Test",
            max_reads=cfg.get("max_reads", 20),
            n_views=args.n_views,
            sample_mode="random",
            seed=seed,
            deterministic_views=True,
            normalize=cfg.get("normalize", True),
            norm_path=cfg["norm_path"],
        )
        val_final, val_base, val_y, _ = infer(model, val_ds, device, args.batch_size)
        test_final, test_base, test_y, test_n = infer(model, test_ds, device, args.batch_size)
        th_final = choose_threshold(val_y, val_final.mean(axis=1))
        th_base = choose_threshold(val_y, val_base.mean(axis=1))

        record = {
            "view_seed": seed,
            "n_views": args.n_views,
            "val_threshold_final": float(th_final),
            "val_threshold_base": float(th_base),
            "final": ensemble_metrics(test_y, test_final, th_final),
            "base": ensemble_metrics(test_y, test_base, th_base),
        }
        record["final"]["single_view_mean_pr_auc"] = float(np.mean(record["final"]["view_pr_auc"]))
        record["final"]["single_view_mean_roc_auc"] = float(np.mean(record["final"]["view_roc_auc"]))
        record["base"]["single_view_mean_pr_auc"] = float(np.mean(record["base"]["view_pr_auc"]))
        record["base"]["single_view_mean_roc_auc"] = float(np.mean(record["base"]["view_roc_auc"]))
        per_seed.append(record)
        print(
            f"seed={seed} FINAL PR={record['final']['pr_auc']:.5f} ROC={record['final']['roc_auc']:.5f} "
            f"BASE PR={record['base']['pr_auc']:.5f} ROC={record['base']['roc_auc']:.5f}",
            flush=True,
        )
        if first_seed_data is None:
            first_seed_data = (test_y, test_final.mean(axis=1), test_base.mean(axis=1), test_n)

    final_pr = np.array([r["final"]["pr_auc"] for r in per_seed])
    final_roc = np.array([r["final"]["roc_auc"] for r in per_seed])
    base_pr = np.array([r["base"]["pr_auc"] for r in per_seed])
    base_roc = np.array([r["base"]["roc_auc"] for r in per_seed])
    y0, pf0, pb0, n0 = first_seed_data
    boot = paired_bootstrap(y0, pf0, pb0, n_boot=args.bootstrap, seed=42)
    summary = {
        "checkpoint": str(Path(args.checkpoint).resolve()),
        "checkpoint_epoch": int(checkpoint.get("epoch", -1)),
        "selection": "validation PR AUC",
        "evaluation": f"{args.n_views} independent 20-read views per site; probabilities averaged across views",
        "per_seed": per_seed,
        "mean_over_seeds": {
            "final_pr_auc_mean": float(final_pr.mean()),
            "final_pr_auc_std": float(final_pr.std(ddof=1)) if len(final_pr) > 1 else 0.0,
            "final_roc_auc_mean": float(final_roc.mean()),
            "final_roc_auc_std": float(final_roc.std(ddof=1)) if len(final_roc) > 1 else 0.0,
            "base_pr_auc_mean": float(base_pr.mean()),
            "base_pr_auc_std": float(base_pr.std(ddof=1)) if len(base_pr) > 1 else 0.0,
            "base_roc_auc_mean": float(base_roc.mean()),
            "base_roc_auc_std": float(base_roc.std(ddof=1)) if len(base_roc) > 1 else 0.0,
        },
        "bootstrap_first_seed": boot,
        "coverage_strata_final": coverage_strata(y0, pf0, n0),
        "coverage_strata_base": coverage_strata(y0, pb0, n0),
    }
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("BOOTSTRAP", json.dumps(boot, indent=2), flush=True)
    print("saved", out_path, flush=True)


if __name__ == "__main__":
    main()
