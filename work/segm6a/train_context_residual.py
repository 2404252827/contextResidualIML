from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from sklearn.metrics import average_precision_score, roc_auc_score

from datasets import build_cached_dataloaders
from models import ContextResidualMILModel, load_m6anet_into_context_model
from train_baselines import choose_threshold, compute_metrics, load_config, set_seed


def augment_features(x: torch.Tensor, cfg: dict) -> torch.Tensor:
    """Apply small, biologically plausible perturbations to normalised read features."""
    if not cfg.get("augment", False):
        return x
    noise = float(cfg.get("aug_noise", 0.0))
    if noise > 0:
        x = x + noise * torch.randn_like(x)
    scale = float(cfg.get("aug_scale", 0.0))
    if scale > 0:
        factor = 1.0 + scale * torch.randn(x.shape[0], x.shape[1], x.shape[2], 1, device=x.device, dtype=x.dtype)
        x = x * factor
    shift = float(cfg.get("aug_shift", 0.0))
    if shift > 0:
        offset = shift * torch.randn(x.shape[0], x.shape[1], x.shape[2], 1, device=x.device, dtype=x.dtype)
        x = x + offset
    p_drop = float(cfg.get("aug_flank_dropout", 0.0))
    if p_drop > 0:
        left_mask = (torch.rand(x.shape[0], x.shape[1], x.shape[2], 1, device=x.device) >= p_drop).to(x.dtype)
        right_mask = (torch.rand(x.shape[0], x.shape[1], x.shape[2], 1, device=x.device) >= p_drop).to(x.dtype)
        x = torch.cat([x[..., 0:3] * left_mask, x[..., 3:6], x[..., 6:9] * right_mask], dim=-1)
    return x


def evaluate(model, loader, device, criterion=None, base_only: bool = False, threshold=None):
    model.eval()
    probs_all, labels_all, base_probs_all = [], [], []
    loss_sum, n = 0.0, 0
    with torch.no_grad():
        for batch in loader:
            x = batch["features"].to(device)
            k = batch["kmer_ids"].to(device)
            y = batch["label"]
            b, v, r, d = x.shape
            out = model(x.reshape(b * v, r, d), k.unsqueeze(1).expand(-1, v, -1).reshape(b * v, 3))
            p = out["site_probs"].reshape(b, v).cpu()
            pp = out["base_site_probs"].reshape(b, v).cpu()
            probs_all.append(p.numpy())
            base_probs_all.append(pp.numpy())
            labels_all.append(y.numpy())
            if criterion is not None:
                logits = out["site_logits"].reshape(b, v)
                loss_sum += float(criterion(logits.mean(1), y.to(device)).item()) * len(y)
                n += len(y)

    probs = np.concatenate(probs_all)
    base_probs = np.concatenate(base_probs_all)
    labels = np.concatenate(labels_all)
    ens_probs = probs.mean(axis=1)
    base_ens_probs = base_probs.mean(axis=1)
    selected = base_ens_probs if base_only else ens_probs
    if threshold is None:
        threshold = choose_threshold(labels, selected)
    metrics = compute_metrics(labels, selected, threshold)
    metrics["loss"] = loss_sum / max(n, 1) if criterion is not None else None

    # Return common ranking metrics for the 5-view ensemble, plus per-view diagnostics.
    metrics["view_pr_auc"] = [
        float(average_precision_score(labels, probs[:, i])) for i in range(probs.shape[1])
    ]
    metrics["view_roc_auc"] = [
        float(roc_auc_score(labels, probs[:, i])) for i in range(probs.shape[1])
    ]
    metrics["base_ensemble_pr_auc"] = float(average_precision_score(labels, base_ens_probs))
    metrics["base_ensemble_roc_auc"] = float(roc_auc_score(labels, base_ens_probs))
    return metrics, probs, labels


def diagnostic_stats(model, loader, device):
    model.eval()
    gate_values, pos_weights, deltas = [], [], []
    with torch.no_grad():
        for batch in loader:
            x = batch["features"].to(device)
            k = batch["kmer_ids"].to(device)
            b, v, r, d = x.shape
            out = model(x.reshape(b * v, r, d), k.unsqueeze(1).expand(-1, v, -1).reshape(b * v, 3))
            gate_values.append(out["attn_weights"].mean(dim=1).cpu().numpy())
            pos_weights.append(out["position_weights"].mean(dim=1).cpu().numpy())
            deltas.append(out["delta"].cpu().numpy())
    return {
        "mean_attention_entropy": float(
            np.mean([-np.sum(p * np.log(np.clip(p, 1e-8, 1.0))) for p in np.concatenate(gate_values)])
        ),
        "mean_position_weights": np.concatenate(pos_weights).mean(axis=0).tolist(),
        "mean_abs_residual_delta": float(np.abs(np.concatenate(deltas)).mean()),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--epochs", type=int, default=None)
    parser.add_argument("--batch-size", type=int, default=None)
    parser.add_argument("--num-workers", type=int, default=None)
    parser.add_argument("--device", default=None)
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--eval-views", type=int, default=None)
    parser.add_argument("--save-dir", default=None)
    parser.add_argument("--balanced-sampler", action="store_true")
    parser.add_argument("--skip-diagnostics", action="store_true")
    args = parser.parse_args()

    cfg = load_config(args.config)
    if args.epochs is not None:
        cfg["epochs"] = args.epochs
    if args.batch_size is not None:
        cfg["batch_size"] = args.batch_size
    if args.num_workers is not None:
        cfg["num_workers"] = args.num_workers
    if args.device is not None:
        cfg["device"] = args.device
    if args.seed is not None:
        cfg["seed"] = args.seed
    if args.eval_views is not None:
        cfg["eval_views"] = args.eval_views
    if args.balanced_sampler:
        cfg["balanced_sampler"] = True

    device = torch.device(cfg.get("device", "cuda") if torch.cuda.is_available() else "cpu")
    set_seed(cfg["seed"])
    datasets, loaders = build_cached_dataloaders(
        cache_dir=cfg["cache_dir"],
        norm_path=cfg["norm_path"],
        batch_size=cfg["batch_size"],
        num_workers=cfg["num_workers"],
        max_reads=cfg["max_reads"],
        train_views=cfg.get("train_views", 2),
        eval_views=cfg.get("eval_views", 5),
        seed=cfg["seed"],
        normalize=cfg["normalize"],
        balanced_train_sampler=cfg.get("balanced_sampler", False),
    )
    print({k: len(v) for k, v in datasets.items()}, flush=True)


    freeze_base = bool(cfg.get("freeze_base", bool(cfg.get("m6anet_checkpoint"))))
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
        freeze_base=freeze_base,
        residual_init_zero=True,
    ).to(device)
    checkpoint_path = cfg.get("m6anet_checkpoint")
    if checkpoint_path:
        load_m6anet_into_context_model(model, checkpoint_path, map_location="cpu")
        if freeze_base:
            print("loaded frozen m6Anet branch", flush=True)
        else:
            print("loaded m6Anet branch; base branch is trainable", flush=True)
    else:
        print("training all branches from random initialization", flush=True)
    trainable = sum(p.numel() for p in model.parameters() if p.requires_grad)
    total = sum(p.numel() for p in model.parameters())
    print(f"trainable parameters: {trainable:,}/{total:,}", flush=True)

    lr = float(cfg["lr"])
    optimizer = torch.optim.AdamW(
        [p for p in model.parameters() if p.requires_grad],
        lr=lr,
        weight_decay=float(cfg.get("weight_decay", 0.0)),
    )
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
        optimizer, mode="max", factor=0.5, patience=2, verbose=False
    )
    criterion = nn.BCEWithLogitsLoss()
    train_criterion = criterion
    if cfg.get("use_pos_weight", False):
        train_labels = datasets["Train"].labels.astype(np.float64)
        pos_weight = float((len(train_labels) - train_labels.sum()) / max(train_labels.sum(), 1.0))
        train_criterion = nn.BCEWithLogitsLoss(pos_weight=torch.tensor(pos_weight, device=device))
        print(f"using pos_weight={pos_weight:.3f}", flush=True)
    save_dir = Path(args.save_dir) if args.save_dir else Path(__file__).resolve().parent / "experiments" / "context_residual_mil"
    save_dir.mkdir(parents=True, exist_ok=True)

    # Report the exact frozen baseline first; the residual head starts at zero.
    base_val, _, _ = evaluate(model, loaders["Val"], device, criterion, base_only=True)
    print(f"epoch 0 base val PR={base_val['base_ensemble_pr_auc']:.5f} ROC={base_val['base_ensemble_roc_auc']:.5f}", flush=True)
    best_val = float(base_val["base_ensemble_pr_auc"])
    best_epoch = 0
    best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
    torch.save({"model_state": best_state, "config": cfg, "epoch": 0, "val_metrics": base_val}, save_dir / "best_model.pt")

    history = []
    patience = int(cfg.get("patience", 6))
    stale = 0
    aux_weight = float(cfg.get("aux_seg_weight", 0.1))
    aux_ctx_weight = float(cfg.get("aux_ctx_weight", 0.15))
    aux_attn_weight = float(cfg.get("aux_attn_weight", 0.05))
    consistency_weight = float(cfg.get("consistency_weight", 0.05))
    residual_reg = float(cfg.get("residual_reg", 1e-4))
    rank_weight = float(cfg.get("rank_weight", 0.03))
    start_time = time.time()

    for epoch in range(1, int(cfg["epochs"]) + 1):
        model.train()
        epoch_loss, n = 0.0, 0
        for batch in loaders["Train"]:
            x = batch["features"].to(device)
            k = batch["kmer_ids"].to(device)
            y = batch["label"].to(device)
            b, v, r, d = x.shape
            x = augment_features(x, cfg)

            optimizer.zero_grad(set_to_none=True)
            out = model(x.reshape(b * v, r, d), k.unsqueeze(1).expand(-1, v, -1).reshape(b * v, 3))
            site_logits_v = out["site_logits"].reshape(b, v)
            site_probs_v = out["site_probs"].reshape(b, v)
            seg_logits_v = out["seg_site_logits"].reshape(b, v)
            y_rep = y.unsqueeze(1).expand(-1, v).reshape(-1)

            loss_views = train_criterion(site_logits_v.reshape(-1), y_rep)
            prob_mean = site_probs_v.mean(dim=1).clamp(1e-6, 1 - 1e-6)
            loss_ens = train_criterion(torch.logit(prob_mean), y)
            loss = 0.5 * loss_views + 0.5 * loss_ens

            if v > 1 and consistency_weight > 0:
                loss = loss + consistency_weight * F.mse_loss(site_probs_v[:, 0], site_probs_v[:, 1])
            if aux_weight > 0:
                loss = loss + aux_weight * train_criterion(seg_logits_v.reshape(-1), y_rep)
            if aux_ctx_weight > 0:
                ctx_logits_v = out["ctx_site_logits"].reshape(b, v)
                loss = loss + aux_ctx_weight * train_criterion(ctx_logits_v.reshape(-1), y_rep)
            if aux_attn_weight > 0:
                attn_logits_v = out["attn_site_logits"].reshape(b, v)
                loss = loss + aux_attn_weight * train_criterion(attn_logits_v.reshape(-1), y_rep)
            if rank_weight > 0:
                pos_logits = site_logits_v[y == 1]
                neg_logits = site_logits_v[y == 0]
                if pos_logits.numel() > 0 and neg_logits.numel() > 0:
                    pair_diff = pos_logits.reshape(-1, 1) - neg_logits.reshape(1, -1)
                    loss = loss + rank_weight * F.softplus(-pair_diff).mean()
            if residual_reg > 0:
                loss = loss + residual_reg * (out["delta"] ** 2).mean()

            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=2.0)
            optimizer.step()
            epoch_loss += float(loss.item()) * len(y)
            n += len(y)

        val_metrics, _, _ = evaluate(model, loaders["Val"], device, criterion)
        rec = {
            "epoch": epoch,
            "train_loss": epoch_loss / max(n, 1),
            "val": val_metrics,
            "elapsed_sec": time.time() - start_time,
        }
        history.append(rec)
        print(
            f"Epoch {epoch}/{cfg['epochs']} loss={rec['train_loss']:.5f} "
            f"val_pr={val_metrics['pr_auc']:.5f} val_roc={val_metrics['roc_auc']:.5f} "
            f"base_pr={val_metrics['base_ensemble_pr_auc']:.5f} "
            f"time={rec['elapsed_sec']:.0f}s",
            flush=True,
        )
        torch.save({"model_state": model.state_dict(), "config": cfg, "epoch": epoch, "val_metrics": val_metrics}, save_dir / "last_model.pt")
        if val_metrics["pr_auc"] is not None and val_metrics["pr_auc"] > best_val:
            best_val = float(val_metrics["pr_auc"])
            best_epoch = epoch
            stale = 0
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
            torch.save(
                {"model_state": best_state, "config": cfg, "epoch": epoch, "val_metrics": val_metrics},
                save_dir / "best_model.pt",
            )
        else:
            stale += 1
            if stale >= patience:
                print("Early stopping", flush=True)
                break
        scheduler.step(val_metrics["pr_auc"])

    checkpoint = torch.load(save_dir / "best_model.pt", map_location=device, weights_only=False)
    model.load_state_dict(checkpoint["model_state"])
    test_metrics, test_probs, test_labels = evaluate(model, loaders["Test"], device, criterion, threshold=checkpoint["val_metrics"]["threshold"])
    diag = {} if args.skip_diagnostics else diagnostic_stats(model, loaders["Test"], device)
    summary = {
        "model": "ContextResidualMILModel",
        "best_epoch": int(checkpoint["epoch"]),
        "best_val": checkpoint["val_metrics"],
        "test": test_metrics,
        "diagnostics": diag,
        "config": cfg,
    }
    (save_dir / "metrics.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    (save_dir / "history.json").write_text(json.dumps(history, indent=2), encoding="utf-8")
    np.savez_compressed(save_dir / "test_predictions.npz", probs=test_probs, labels=test_labels)
    print("TEST", json.dumps(test_metrics, indent=2), flush=True)
    print("DIAGNOSTICS", json.dumps(diag, indent=2), flush=True)
    print("saved", save_dir, flush=True)


if __name__ == "__main__":
    main()
