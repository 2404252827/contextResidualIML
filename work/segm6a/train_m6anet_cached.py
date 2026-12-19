from __future__ import annotations

import argparse
import json
import time
from collections import OrderedDict
from pathlib import Path

import numpy as np
import torch
from torch.utils.data import DataLoader

from datasets import CachedHCT116BagDataset
from datasets.cached_hct116_dataset import BalancedSiteSampler, _worker_init_fn
from models import ContextResidualMILModel
from train_baselines import choose_threshold, compute_metrics, load_config, set_seed


def official_m6anet_state(model: ContextResidualMILModel) -> OrderedDict:
    """Export the base branch using the official m6Anet checkpoint key names."""
    return OrderedDict(
        [
            ("read_level_encoder.1.embedding_layer.weight", model.base_kmer_embedding.weight.detach().cpu()),
            ("read_level_encoder.3.layers.0.weight", model.base_features[0].weight.detach().cpu()),
            ("read_level_encoder.3.layers.0.bias", model.base_features[0].bias.detach().cpu()),
            ("read_level_encoder.3.layers.1.weight", model.base_features[1].weight.detach().cpu()),
            ("read_level_encoder.3.layers.1.bias", model.base_features[1].bias.detach().cpu()),
            ("read_level_encoder.3.layers.1.running_mean", model.base_features[1].running_mean.detach().cpu()),
            ("read_level_encoder.3.layers.1.running_var", model.base_features[1].running_var.detach().cpu()),
            ("read_level_encoder.3.layers.1.num_batches_tracked", model.base_features[1].num_batches_tracked.detach().cpu()),
            ("read_level_encoder.4.layers.0.weight", model.base_features[3].weight.detach().cpu()),
            ("read_level_encoder.4.layers.0.bias", model.base_features[3].bias.detach().cpu()),
            ("pooling_filter.probability_layer.0.weight", model.base_head.weight.detach().cpu()),
            ("pooling_filter.probability_layer.0.bias", model.base_head.bias.detach().cpu()),
        ]
    )


def forward_base(model: ContextResidualMILModel, x: torch.Tensor, kmer_ids: torch.Tensor):
    _, read_logits = model._base_forward(x, kmer_ids)
    read_probs = torch.sigmoid(read_logits)
    # Exact sigmoid-product pooling used by m6Anet's SigmoidProdPooling.
    site_probs = 1.0 - torch.prod(1.0 - read_probs, dim=1)
    return site_probs, site_probs


def evaluate_base(model, loader, device, criterion):
    model.eval()
    probs, labels = [], []
    loss_sum = 0.0
    n_sites = 0
    with torch.no_grad():
        for batch in loader:
            x = batch["features"].to(device)
            k = batch["kmer_ids"].to(device)
            y = batch["label"]
            b, views, reads, dim = x.shape
            flat_probs, _ = forward_base(
                model,
                x.reshape(b * views, reads, dim),
                k.unsqueeze(1).expand(-1, views, -1).reshape(b * views, 3),
            )
            view_probs = flat_probs.reshape(b, views)
            site_probs = view_probs.mean(dim=1)
            loss_sum += float(criterion(site_probs, y.to(device)).item()) * len(y)
            n_sites += len(y)
            probs.append(site_probs.cpu().numpy())
            labels.append(y.numpy())
    probs = np.concatenate(probs)
    labels = np.concatenate(labels)
    threshold = choose_threshold(labels, probs)
    metrics = compute_metrics(labels, probs, threshold)
    metrics["loss"] = loss_sum / max(n_sites, 1)
    return metrics


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Fast m6Anet training on the project feature cache using the exact "
            "m6Anet read encoder, motif embedding, and sigmoid-product pooling."
        )
    )
    parser.add_argument("--config", required=True, help="YAML containing cache_dir/norm_path")
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--epochs", type=int, default=10)
    parser.add_argument("--batch-size", type=int, default=256)
    parser.add_argument("--num-workers", type=int, default=4)
    parser.add_argument("--lr", type=float, default=0.0004)
    parser.add_argument("--eval-views", type=int, default=5)
    parser.add_argument("--save-dir", required=True)
    args = parser.parse_args()

    cfg = load_config(args.config)
    set_seed(args.seed)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    train_ds = CachedHCT116BagDataset(
        cfg["cache_dir"],
        split="Train",
        max_reads=20,
        n_views=1,
        sample_mode="random",
        seed=args.seed,
        deterministic_views=False,
        normalize=True,
        norm_path=cfg["norm_path"],
    )
    val_ds = CachedHCT116BagDataset(
        cfg["cache_dir"],
        split="Val",
        max_reads=20,
        n_views=args.eval_views,
        sample_mode="random",
        seed=args.seed,
        deterministic_views=True,
        normalize=True,
        norm_path=cfg["norm_path"],
    )
    sampler = BalancedSiteSampler(train_ds.labels, seed=args.seed)
    train_loader = DataLoader(
        train_ds,
        batch_size=args.batch_size,
        sampler=sampler,
        num_workers=args.num_workers,
        pin_memory=torch.cuda.is_available(),
        worker_init_fn=_worker_init_fn,
        persistent_workers=args.num_workers > 0,
    )
    val_loader = DataLoader(
        val_ds,
        batch_size=args.batch_size,
        shuffle=False,
        num_workers=args.num_workers,
        pin_memory=torch.cuda.is_available(),
        worker_init_fn=_worker_init_fn,
        persistent_workers=args.num_workers > 0,
    )

    model = ContextResidualMILModel(
        input_dim=9,
        num_positions=3,
        stats_dim=3,
        use_segmentation=False,
        use_transformer=False,
        freeze_base=False,
        residual_init_zero=False,
    ).to(device)
    base_parameters = (
        list(model.base_kmer_embedding.parameters())
        + list(model.base_features.parameters())
        + list(model.base_head.parameters())
    )
    optimizer = torch.optim.Adam(base_parameters, lr=args.lr, weight_decay=0.0)
    train_criterion = torch.nn.BCELoss()
    val_criterion = torch.nn.BCELoss()

    save_dir = Path(args.save_dir)
    save_dir.mkdir(parents=True, exist_ok=True)
    history = []
    best_loss = float("inf")
    best_epoch = 0
    best_state = None
    start_time = time.time()

    for epoch in range(1, args.epochs + 1):
        model.train()
        loss_sum = 0.0
        n_sites = 0
        for batch in train_loader:
            x = batch["features"].to(device)
            k = batch["kmer_ids"].to(device)
            y = batch["label"].to(device)
            b, views, reads, dim = x.shape
            flat_probs, _ = forward_base(
                model,
                x.reshape(b * views, reads, dim),
                k.unsqueeze(1).expand(-1, views, -1).reshape(b * views, 3),
            )
            if views > 1:
                site_probs = flat_probs.reshape(b, views).mean(dim=1)
            else:
                site_probs = flat_probs.reshape(b)
            loss = train_criterion(site_probs, y)
            optimizer.zero_grad(set_to_none=True)
            loss.backward()
            optimizer.step()
            loss_sum += float(loss.item()) * len(y)
            n_sites += len(y)

        val_metrics = evaluate_base(model, val_loader, device, val_criterion)
        record = {
            "epoch": epoch,
            "train_loss": loss_sum / max(n_sites, 1),
            "val": val_metrics,
            "elapsed_sec": time.time() - start_time,
        }
        history.append(record)
        print(
            f"epoch={epoch}/{args.epochs} train_loss={record['train_loss']:.5f} "
            f"val_loss={val_metrics['loss']:.5f} val_pr={val_metrics['pr_auc']:.5f} "
            f"val_roc={val_metrics['roc_auc']:.5f}",
            flush=True,
        )
        if val_metrics["loss"] < best_loss:
            best_loss = float(val_metrics["loss"])
            best_epoch = epoch
            best_state = official_m6anet_state(model)

    torch.save(best_state, save_dir / "avg_loss.pt")
    (save_dir / "metrics.json").write_text(
        json.dumps(
            {
                "model": "m6Anet-compatible cached training",
                "seed": args.seed,
                "best_epoch": best_epoch,
                "best_val": history[best_epoch - 1]["val"],
                "history": history,
                "config": {
                    "cache_dir": cfg["cache_dir"],
                    "epochs": args.epochs,
                    "batch_size": args.batch_size,
                    "lr": args.lr,
                    "eval_views": args.eval_views,
                    "seed": args.seed,
                },
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"saved {save_dir / 'avg_loss.pt'}", flush=True)


if __name__ == "__main__":
    main()
