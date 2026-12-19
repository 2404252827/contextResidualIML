from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import yaml
from sklearn.metrics import average_precision_score, roc_auc_score, accuracy_score, precision_score, recall_score, f1_score, matthews_corrcoef
from torch.utils.data import DataLoader

from datasets import CachedHCT116BagDataset
from datasets.cached_hct116_dataset import _worker_init_fn
from models import FixedWindowMILModel


def set_seed(seed: int):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def load_config(path: str | Path) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def choose_threshold(labels, probs):
    best_threshold = 0.5
    best_f1 = -1.0
    for threshold in np.linspace(0.05, 0.95, 91):
        f1 = f1_score(labels, (probs >= threshold).astype(np.int64), zero_division=0)
        if f1 > best_f1:
            best_f1 = float(f1)
            best_threshold = float(threshold)
    return best_threshold


def compute_metrics(labels, probs, threshold):
    preds = (probs >= threshold).astype(np.int64)
    return {
        "roc_auc": float(roc_auc_score(labels, probs)) if len(np.unique(labels)) > 1 else None,
        "pr_auc": float(average_precision_score(labels, probs)) if len(np.unique(labels)) > 1 else None,
        "accuracy": float(accuracy_score(labels, preds)),
        "precision": float(precision_score(labels, preds, zero_division=0)),
        "recall": float(recall_score(labels, preds, zero_division=0)),
        "f1": float(f1_score(labels, preds, zero_division=0)),
        "mcc": float(matthews_corrcoef(labels, preds)),
        "threshold": float(threshold),
    }


def run_eval(model, loader, device, n_views: int, criterion=None):
    model.eval()
    probs = []
    labels = []
    loss_sum = 0.0
    n = 0
    with torch.no_grad():
        for batch in loader:
            x = batch["features"].to(device)
            y = batch["label"].to(device)
            b, v, r, d = x.shape
            out = model(x.reshape(b * v, r, d))
            logits = out["site_logits"].reshape(b, v)
            if criterion is not None:
                loss = criterion(logits.mean(dim=1), y)
                loss_sum += float(loss.item()) * len(y)
            probs.append(out["site_probs"].reshape(b, v).detach().cpu().numpy())
            labels.append(y.detach().cpu().numpy())
            n += len(y)
    probs = np.concatenate(probs, axis=0)
    labels = np.concatenate(labels, axis=0)
    chosen = choose_threshold(labels, probs.mean(axis=1))
    metrics = compute_metrics(labels, probs.mean(axis=1), chosen)
    metrics["loss"] = loss_sum / max(n, 1) if criterion is not None else None
    metrics["view_pr_auc"] = [float(average_precision_score(labels, probs[:, i])) for i in range(probs.shape[1])]
    metrics["view_roc_auc"] = [float(roc_auc_score(labels, probs[:, i])) for i in range(probs.shape[1])]
    return metrics, probs, labels


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--cache-dir", default=None)
    parser.add_argument("--norm-path", default=None)
    parser.add_argument("--epochs", type=int, default=None)
    parser.add_argument("--batch-size", type=int, default=None)
    parser.add_argument("--num-workers", type=int, default=None)
    parser.add_argument("--device", default=None)
    parser.add_argument("--save-dir", required=True)
    args = parser.parse_args()

    cfg = load_config(args.config)
    if args.cache_dir:
        cfg["cache_dir"] = args.cache_dir
    if args.norm_path:
        cfg["norm_path"] = args.norm_path
    if args.epochs is not None:
        cfg["epochs"] = args.epochs
    if args.batch_size is not None:
        cfg["batch_size"] = args.batch_size
    if args.num_workers is not None:
        cfg["num_workers"] = args.num_workers
    if args.device is not None:
        cfg["device"] = args.device
    cfg["seed"] = int(args.seed)
    cfg["sample_mode"] = "random"
    set_seed(cfg["seed"])
    device = torch.device(cfg.get("device", "cuda") if torch.cuda.is_available() else "cpu")

    train_ds = CachedHCT116BagDataset(
        cfg["cache_dir"], split="Train", max_reads=cfg.get("max_reads", 20), n_views=1,
        sample_mode="random", seed=cfg["seed"], deterministic_views=False,
        normalize=True, norm_path=cfg["norm_path"],
    )
    val_ds = CachedHCT116BagDataset(
        cfg["cache_dir"], split="Val", max_reads=cfg.get("max_reads", 20), n_views=5,
        sample_mode="random", seed=cfg["seed"], deterministic_views=True,
        normalize=True, norm_path=cfg["norm_path"],
    )
    test_ds = CachedHCT116BagDataset(
        cfg["cache_dir"], split="Test", max_reads=cfg.get("max_reads", 20), n_views=5,
        sample_mode="random", seed=cfg["seed"], deterministic_views=True,
        normalize=True, norm_path=cfg["norm_path"],
    )
    train_loader = DataLoader(
        train_ds, batch_size=cfg["batch_size"], shuffle=True, num_workers=cfg["num_workers"],
        pin_memory=torch.cuda.is_available(), worker_init_fn=_worker_init_fn,
        persistent_workers=cfg["num_workers"] > 0,
    )
    val_loader = DataLoader(
        val_ds, batch_size=cfg["batch_size"], shuffle=False, num_workers=cfg["num_workers"],
        pin_memory=torch.cuda.is_available(), worker_init_fn=_worker_init_fn,
        persistent_workers=cfg["num_workers"] > 0,
    )
    test_loader = DataLoader(test_ds, batch_size=cfg["batch_size"], shuffle=False, num_workers=0, pin_memory=torch.cuda.is_available())

    print({"Train": len(train_ds), "Val": len(val_ds), "Test": len(test_ds)}, flush=True)
    labels = train_ds.labels.astype(np.float64)
    n_pos = float(labels.sum())
    n_neg = float(len(labels) - n_pos)
    pos_weight = n_neg / max(n_pos, 1.0)
    print("train positives", int(n_pos), "negatives", int(n_neg), "pos_weight", pos_weight, flush=True)

    model = FixedWindowMILModel(
        encoder_type=cfg["encoder_type"], input_dim=9,
        hidden_dim=cfg.get("hidden_dim", 64), dropout=cfg.get("dropout", 0.2),
    ).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=float(cfg["lr"]), weight_decay=float(cfg.get("weight_decay", 0.0)))
    criterion = nn.BCEWithLogitsLoss(pos_weight=torch.tensor(pos_weight, device=device) if cfg.get("use_pos_weight", True) else None)

    save_dir = Path(args.save_dir)
    save_dir.mkdir(parents=True, exist_ok=True)
    best_val = -1.0
    best_epoch = 0
    stale = 0
    patience = int(cfg.get("patience", 5))
    history = []
    for epoch in range(1, int(cfg["epochs"]) + 1):
        model.train()
        total_loss = 0.0
        n = 0
        for batch in train_loader:
            x = batch["features"].to(device)
            y = batch["label"].to(device)
            b, v, r, d = x.shape
            optimizer.zero_grad(set_to_none=True)
            out = model(x.reshape(b * v, r, d))
            loss = criterion(out["site_logits"].reshape(b, v).mean(dim=1), y)
            loss.backward()
            optimizer.step()
            total_loss += float(loss.item()) * len(y)
            n += len(y)
        val_metrics, _, _ = run_eval(model, val_loader, device, 5, criterion)
        rec = {"epoch": epoch, "train_loss": total_loss / max(n, 1), "val": val_metrics}
        history.append(rec)
        print(f"Epoch {epoch}/{cfg['epochs']} loss={rec['train_loss']:.5f} val_pr={val_metrics['pr_auc']:.5f} val_roc={val_metrics['roc_auc']:.5f}", flush=True)
        if val_metrics["pr_auc"] is not None and val_metrics["pr_auc"] > best_val:
            best_val = float(val_metrics["pr_auc"])
            best_epoch = epoch
            stale = 0
            torch.save({"model_state": model.state_dict(), "config": cfg, "epoch": epoch, "val_metrics": val_metrics}, save_dir / "best_model.pt")
        else:
            stale += 1
            if stale >= patience:
                print("Early stopping", flush=True)
                break
    checkpoint = torch.load(save_dir / "best_model.pt", map_location=device, weights_only=False)
    model.load_state_dict(checkpoint["model_state"])
    test_metrics, test_probs, test_labels = run_eval(model, test_loader, device, 5, criterion)
    threshold = float(checkpoint["val_metrics"]["threshold"])
    test_metrics = compute_metrics(test_labels, test_probs.mean(axis=1), threshold)
    test_metrics["view_pr_auc"] = [float(average_precision_score(test_labels, test_probs[:, i])) for i in range(test_probs.shape[1])]
    test_metrics["view_roc_auc"] = [float(roc_auc_score(test_labels, test_probs[:, i])) for i in range(test_probs.shape[1])]
    summary = {
        "encoder_type": cfg["encoder_type"], "seed": int(cfg["seed"]),
        "best_epoch": int(checkpoint["epoch"]), "best_val": checkpoint["val_metrics"],
        "test": test_metrics, "config": cfg,
    }
    (save_dir / "metrics.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    (save_dir / "history.json").write_text(json.dumps(history, indent=2), encoding="utf-8")
    np.savez_compressed(save_dir / "test_predictions.npz", probs=test_probs, labels=test_labels)
    print("TEST", json.dumps(test_metrics, indent=2), flush=True)
    print("saved", save_dir, flush=True)


if __name__ == "__main__":
    main()