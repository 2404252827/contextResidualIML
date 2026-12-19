from __future__ import annotations
import json, sys
from pathlib import Path
import numpy as np
import torch
from torch.utils.data import Subset, DataLoader
from sklearn.metrics import accuracy_score, average_precision_score, f1_score, matthews_corrcoef, precision_score, recall_score, roc_auc_score

BASE = Path(r"D:\Program_projects\m6Anet\work\segm6a")
sys.path.insert(0, str(BASE))
from datasets import CachedHCT116BagDataset
from evaluate_context_model import build_model, infer
from evaluate_context_ensemble import load_yaml
from train_baselines import choose_threshold
from models import ContextResidualMILModel, load_m6anet_into_context_model

cfg = load_yaml(BASE / "configs/context_residual_final.yaml")
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
final_ckpt = BASE / "experiments/final_ablation/context_residual_final_seed42/best_model.pt"
m6_ckpt = BASE.parent.parent / "results/m6anet_train_full_50epoch/avg_loss.pt"

final_model, _ = build_model(cfg, final_ckpt, device)
m6_model = ContextResidualMILModel(freeze_base=True).to(device)
load_m6anet_into_context_model(m6_model, str(m6_ckpt), map_location="cpu")
m6_model.eval()

# Common high-coverage test subset: sites with at least 128 reads
base128 = CachedHCT116BagDataset(cfg["cache_dir"], split="Test", max_reads=128, n_views=1, sample_mode="random", seed=42, deterministic_views=True, normalize=True, norm_path=cfg["norm_path"])
test_idx = np.where(base128.n_reads >= 128)[0]
print("common test subset:", len(test_idx), "positives", int(base128.labels[test_idx].sum()), flush=True)

rows = []
for R, bs in [(20, 256), (40, 128), (64, 64), (128, 32)]:
    # validation threshold on sites with at least R reads; no replacement
    val_ds = CachedHCT116BagDataset(cfg["cache_dir"], split="Val", max_reads=R, n_views=5, sample_mode="random", seed=42, deterministic_views=True, normalize=True, norm_path=cfg["norm_path"])
    val_idx = np.where(val_ds.n_reads >= R)[0]
    val_sub = Subset(val_ds, val_idx.tolist())
    test_ds = CachedHCT116BagDataset(cfg["cache_dir"], split="Test", max_reads=R, n_views=5, sample_mode="random", seed=42, deterministic_views=True, normalize=True, norm_path=cfg["norm_path"])
    test_sub = Subset(test_ds, test_idx.tolist())

    for name, model, is_base in [("ContextResidualMIL", final_model, False), ("m6Anet", m6_model, True)]:
        vf, vb, vy, _ = infer(model, val_sub, device, bs)
        tf, tb, ty, tn = infer(model, test_sub, device, bs)
        vp = vb if is_base else vf
        tp = tb if is_base else tf
        th = choose_threshold(vy, vp.mean(axis=1))
        p = tp.mean(axis=1)
        pred = (p >= th).astype(int)
        row = {
            "reads": R, "method": name, "n_test": int(len(ty)), "pos": int(ty.sum()),
            "roc_auc": float(roc_auc_score(ty, p)), "pr_auc": float(average_precision_score(ty, p)),
            "accuracy": float(accuracy_score(ty, pred)), "f1": float(f1_score(ty, pred, zero_division=0)),
            "precision": float(precision_score(ty, pred, zero_division=0)), "recall": float(recall_score(ty, pred, zero_division=0)),
            "mcc": float(matthews_corrcoef(ty, pred)), "threshold": float(th),
        }
        rows.append(row)
        print(f"{name:18s} R={R:3d} ROC={row['roc_auc']:.5f} PR={row['pr_auc']:.5f} acc={row['accuracy']:.5f} F1={row['f1']:.5f} MCC={row['mcc']:.5f}", flush=True)
        torch.cuda.empty_cache()

out = BASE / "experiments/more_reads_screen.json"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(rows, indent=2), encoding="utf-8")
print("saved", out)
