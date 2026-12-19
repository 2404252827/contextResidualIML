from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from datasets import CachedHCT116BagDataset
from evaluate_context_model import infer_many, load_yaml
from evaluate_context_model import build_model


class TransformDataset:
    def __init__(self, dataset, mode: str):
        self.dataset = dataset
        self.mode = mode

    def __len__(self):
        return len(self.dataset)

    def __getitem__(self, index: int):
        item = self.dataset[index]
        features = item["features"].clone()
        kmer_ids = item["kmer_ids"].clone()
        if self.mode == "read_order_reversed":
            features = features.flip(1)
        elif self.mode == "position_rotated":
            blocks = features.reshape(features.shape[0], features.shape[1], 3, 3)
            features = blocks[:, :, [1, 2, 0], :].reshape(features.shape)
        elif self.mode == "kmer_zeroed":
            kmer_ids.zero_()
        elif self.mode != "original":
            raise ValueError(f"Unknown transform: {self.mode}")
        item["features"] = features
        item["kmer_ids"] = kmer_ids
        return item


def metrics(y: np.ndarray, probs: np.ndarray) -> dict:
    from sklearn.metrics import average_precision_score, roc_auc_score

    return {
        "roc_auc": float(roc_auc_score(y, probs)),
        "pr_auc": float(average_precision_score(y, probs)),
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Permutation and position-structure controls for ContextResidualMIL."
    )
    parser.add_argument("--config", required=True)
    parser.add_argument("--checkpoints", required=True)
    parser.add_argument("--view-seed", type=int, default=42)
    parser.add_argument("--batch-size", type=int, default=512)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    import torch

    cfg = load_yaml(args.config)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    checkpoints = [item.strip() for item in args.checkpoints.split(",") if item.strip()]
    models = [build_model(cfg, checkpoint, device)[0] for checkpoint in checkpoints]
    dataset = CachedHCT116BagDataset(
        cfg["cache_dir"],
        split="Test",
        max_reads=cfg.get("max_reads", 20),
        n_views=1,
        sample_mode="random",
        seed=args.view_seed,
        deterministic_views=True,
        normalize=cfg.get("normalize", True),
        norm_path=cfg["norm_path"],
    )

    conditions = ("original", "read_order_reversed", "position_rotated", "kmer_zeroed")
    probabilities = {}
    y_true = None
    for condition in conditions:
        wrapped = TransformDataset(dataset, condition)
        finals, _, y, _ = infer_many(
            models, wrapped, device, args.batch_size, num_workers=0
        )
        probs = np.mean(np.stack(finals, axis=0), axis=0).mean(axis=1)
        probabilities[condition] = probs
        y_true = y
        print(condition, metrics(y, probs), flush=True)

    base = probabilities["original"]
    original_metrics = metrics(y_true, base)
    results = {}
    for condition in conditions:
        m = metrics(y_true, probabilities[condition])
        results[condition] = {
            **m,
            "delta_roc_vs_original": m["roc_auc"] - original_metrics["roc_auc"],
            "delta_pr_vs_original": m["pr_auc"] - original_metrics["pr_auc"],
            "mean_abs_prob_delta_vs_original": float(
                np.mean(np.abs(probabilities[condition] - base))
            ),
            "max_abs_prob_delta_vs_original": float(
                np.max(np.abs(probabilities[condition] - base))
            ),
        }

    output = {
        "config": args.config,
        "checkpoints": checkpoints,
        "view_seed": args.view_seed,
        "n_models": len(models),
        "n_views_per_model": 1,
        "results": results,
        "interpretation": (
            "read_order_reversed should be numerically invariant; position_rotated and "
            "kmer_zeroed are negative controls that quantify reliance on position alignment "
            "and motif identity."
        ),
    }
    out_path = ROOT / args.output
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(output, indent=2), encoding="utf-8")

    lines = [
        "# Mechanism Controls",
        "",
        f"Config: `{args.config}`; models: {len(models)}; one evaluation view; view seed {args.view_seed}.",
        "",
        "| Condition | ROC AUC | PR AUC | ΔROC | ΔPR | Mean |Δprob| | Max |Δprob| |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for condition in conditions:
        row = results[condition]
        lines.append(
            f"| {condition} | {row['roc_auc']:.5f} | {row['pr_auc']:.5f} | "
            f"{row['delta_roc_vs_original']:+.5f} | {row['delta_pr_vs_original']:+.5f} | "
            f"{row['mean_abs_prob_delta_vs_original']:.6f} | "
            f"{row['max_abs_prob_delta_vs_original']:.6f} |"
        )
    out_path.with_suffix(".md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines), flush=True)
    print("saved", out_path, flush=True)


if __name__ == "__main__":
    main()
