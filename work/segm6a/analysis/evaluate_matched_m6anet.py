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
from evaluate_context_model import (
    ensemble_metrics,
    infer_many,
    load_yaml,
    paired_bootstrap,
)
from models import ContextResidualMILModel, load_m6anet_into_context_model
from train_baselines import choose_threshold


def mean_std(values: list[float]) -> dict:
    arr = np.asarray(values, dtype=np.float64)
    return {
        "mean": float(arr.mean()),
        "std": float(arr.std(ddof=1)) if len(arr) > 1 else 0.0,
    }


def load_m6anet_models(paths: list[Path], device) -> list:
    models = []
    for path in paths:
        model = ContextResidualMILModel(
            use_segmentation=False,
            use_transformer=False,
            freeze_base=True,
        ).to(device)
        load_m6anet_into_context_model(model, str(path), map_location="cpu")
        model.eval()
        models.append(model)
    return models


def load_context_probabilities(path: Path) -> tuple[np.ndarray, np.ndarray]:
    data = np.load(path)
    probs = data["final_probs"]
    if probs.ndim == 2:
        probs = probs.mean(axis=1)
    return data["y_true"], probs.astype(np.float64)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Evaluate a matched-protocol m6Anet baseline on HCT116."
    )
    parser.add_argument("--config", default="configs/context_residual_final.yaml")
    parser.add_argument("--checkpoints", required=True)
    parser.add_argument("--view-seeds", default="42,123,2024")
    parser.add_argument("--n-views", type=int, default=5)
    parser.add_argument("--batch-size", type=int, default=512)
    parser.add_argument("--final-npz", default="experiments/final_model/ensemble_context_residual_final.npz")
    parser.add_argument("--output", default="experiments/matched_protocol/m6anet_matched_protocol_5seed.json")
    args = parser.parse_args()

    import torch

    cfg = load_yaml(args.config)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    paths = [Path(item.strip()) for item in args.checkpoints.split(",") if item.strip()]
    models = load_m6anet_models(paths, device)
    if not models:
        raise ValueError("No m6Anet checkpoints were provided")

    base_param_count = int(
        sum(p.numel() for p in models[0].base_kmer_embedding.parameters())
        + sum(p.numel() for p in models[0].base_features.parameters())
        + sum(p.numel() for p in models[0].base_head.parameters())
    )

    view_seeds = [int(item.strip()) for item in args.view_seeds.split(",") if item.strip()]
    per_view_seed = []
    first_payload = None

    for view_seed in view_seeds:
        val_ds = CachedHCT116BagDataset(
            cfg["cache_dir"],
            split="Val",
            max_reads=cfg.get("max_reads", 20),
            n_views=args.n_views,
            sample_mode="random",
            seed=view_seed,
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
            seed=view_seed,
            deterministic_views=True,
            normalize=cfg.get("normalize", True),
            norm_path=cfg["norm_path"],
        )
        _, val_base, val_y, _ = infer_many(
            models, val_ds, device, args.batch_size, num_workers=0
        )
        _, test_base, test_y, test_n = infer_many(
            models, test_ds, device, args.batch_size, num_workers=0
        )
        val_ensemble = np.mean(np.stack(val_base, axis=0), axis=0)
        test_ensemble = np.mean(np.stack(test_base, axis=0), axis=0)
        threshold = choose_threshold(val_y, val_ensemble.mean(axis=1))
        metrics = ensemble_metrics(test_y, test_ensemble, threshold)

        individual = []
        for path, probs in zip(paths, test_base):
            individual.append(ensemble_metrics(test_y, probs, threshold))
        record = {
            "view_seed": view_seed,
            "n_models": len(models),
            "n_views_per_model": args.n_views,
            "ensemble": metrics,
            "individual_models": individual,
            "individual_roc_mean": float(np.mean([m["roc_auc"] for m in individual])),
            "individual_pr_mean": float(np.mean([m["pr_auc"] for m in individual])),
        }
        per_view_seed.append(record)
        print(
            f"view_seed={view_seed} ensemble ROC={metrics['roc_auc']:.5f} "
            f"PR={metrics['pr_auc']:.5f} Accuracy={metrics['accuracy']:.5f} "
            f"F1={metrics['f1']:.5f} MCC={metrics['mcc']:.5f}",
            flush=True,
        )
        if first_payload is None:
            first_payload = {
                "y_true": test_y.astype(np.float32),
                "m6anet_probs": test_ensemble.mean(axis=1).astype(np.float32),
                "n_reads": test_n.astype(np.int32),
            }

    ensemble_summary = {}
    for key in ("roc_auc", "pr_auc", "accuracy", "precision", "recall", "f1", "mcc", "threshold"):
        ensemble_summary[key] = mean_std(
            [record["ensemble"][key] for record in per_view_seed]
        )

    final_npz = ROOT / args.final_npz
    comparisons = {}
    y0 = first_payload["y_true"]
    m6_probs = first_payload["m6anet_probs"]
    for name, path in (("final_model", final_npz),):
        if not path.exists():
            continue
        y_ref, p_ref = load_context_probabilities(path)
        if len(y_ref) != len(y0) or not np.array_equal(y_ref, y0):
            raise ValueError(f"Labels in {path} are not aligned with the matched m6Anet baseline")
        comparisons[name] = paired_bootstrap(
            y0, p_ref, m6_probs, n_boot=1000, seed=42
        )

    output = {
        "comparison": ("matched-protocol converged-4 m6Anet sensitivity baseline (excludes underfit seed43)" if len(models) == 4 else "matched-protocol 5-model m6Anet baseline (5 epochs, 5 views per model, 3 evaluation view seeds)"),
        "checkpoints": [str(path) for path in paths],
        "n_models": len(models),
        "n_views_per_model": args.n_views,
        "view_seeds": view_seeds,
        "m6anet_base_parameter_count": base_param_count,
        "single_model_summary": {
            "roc_auc": mean_std([r["individual_roc_mean"] for r in per_view_seed]),
            "pr_auc": mean_std([r["individual_pr_mean"] for r in per_view_seed]),
        },
        "ensemble_summary": ensemble_summary,
        "per_view_seed": per_view_seed,
        "paired_bootstrap_first_view_seed": comparisons,
        "protocol_note": (
            "m6Anet uses its official architecture and optimizer hyperparameters "
            "(Adam, lr=4e-4, batch_size=256, 5 epochs), but now shares the training "
            "seeds 42-46, HCT116 split, balanced sampling, 5-view evaluation, and "
            "three evaluation view seeds with ContextResidualMIL."
        ),
    }
    out_path = ROOT / args.output
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(output, indent=2), encoding="utf-8")
    np.savez_compressed(
        out_path.with_suffix(".npz"),
        y_true=first_payload["y_true"],
        m6anet_probs=first_payload["m6anet_probs"],
        n_reads=first_payload["n_reads"],
    )

    title = (
        "# Matched-Protocol m6Anet Converged-4 Sensitivity Baseline"
        if len(models) == 4
        else "# Matched-Protocol m6Anet 5-Model Baseline"
    )
    seed_note = (
        "seeds 42, 44, 45, 46 (seed 43 excluded after validation convergence screen)"
        if len(models) == 4
        else "seeds 42-46"
    )
    lines = [
        title,
        "",
        f"Protocol: HCT116 split; {seed_note}; {len(models)} checkpoints; each trained for 5 epochs; 5 independent 20-read views per model; evaluation view seeds 42, 123, 2024. m6Anet uses its official architecture and optimizer hyperparameters (Adam, lr=4e-4, batch size 256).",
        "",
        f"m6Anet base-branch parameters: {base_param_count:,}",
        "",
        "## Ensemble results",
        "",
        "| Metric | Mean +/- s.d. across view seeds |",
        "|---|---:|",
    ]
    for key in ("roc_auc", "pr_auc", "accuracy", "precision", "recall", "f1", "mcc"):
        value = ensemble_summary[key]
        lines.append(f"| {key} | {value['mean']:.5f} +/- {value['std']:.5f} |")
    lines.extend(["", "## Paired bootstrap vs ContextResidualMIL (first view seed)", ""])
    for name, result in comparisons.items():
        dpr = result["delta_pr_auc"]
        droc = result["delta_roc_auc"]
        lines.append(
            f"- {name} - m6Anet: Delta PR={dpr['mean']:+.5f} "
            f"[{dpr['ci95_low']:+.5f}, {dpr['ci95_high']:+.5f}]; "
            f"Delta ROC={droc['mean']:+.5f} "
            f"[{droc['ci95_low']:+.5f}, {droc['ci95_high']:+.5f}]"
        )
    out_path.with_suffix(".md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines), flush=True)
    print("saved", out_path, flush=True)


if __name__ == "__main__":
    main()
