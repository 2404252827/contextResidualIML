from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from sklearn.metrics import average_precision_score, roc_auc_score
from torch.utils.data import DataLoader, Dataset

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from datasets import CachedHCT116BagDataset
from evaluate_context_model import build_model, load_yaml
from models import (
    ContextResidualMILModel,
    FixedWindowMILModel,
    load_m6anet_into_context_model,
)
from models.baseline_fixed_window import noisy_or


METHODS = [
    "ContextResidualMIL",
    "m6Anet",
    "Wide MLP (parameter-matched)",
]

DEFAULT_CONDITIONS = [
    "clean",
    "read_15",
    "read_10",
    "read_5",
    "noise_0.05",
    "noise_0.10",
    "noise_0.20",
    "flank_0.10",
    "flank_0.25",
    "flank_0.50",
]

PANELS = {
    "read_subsampling": {
        "title": "Read subsampling",
        "xlabel": "Reads retained (out of 20)",
        "x": [20, 15, 10, 5],
        "keys": ["clean", "read_15", "read_10", "read_5"],
        "x_label": ["20", "15", "10", "5"],
    },
    "gaussian_noise": {
        "title": "Gaussian feature noise",
        "xlabel": "Gaussian noise (sigma, normalized units)",
        "x": [0.0, 0.05, 0.10, 0.20],
        "keys": ["clean", "noise_0.05", "noise_0.10", "noise_0.20"],
        "x_label": ["0", "0.05", "0.10", "0.20"],
    },
    "flank_dropout": {
        "title": "Flank dropout",
        "xlabel": "Independent flank dropout probability",
        "x": [0.0, 0.10, 0.25, 0.50],
        "keys": ["clean", "flank_0.10", "flank_0.25", "flank_0.50"],
        "x_label": ["0", "0.10", "0.25", "0.50"],
    },
}


class PerturbDataset(Dataset):
    """Apply an inference-time perturbation to each site's evaluation views.

    The underlying dataset always returns the same 20-read views for a given
    view seed. Read subsampling takes the first k reads of the randomly ordered
    20-read view, so it is a nested, uniformly random k-subset of that view.
    Noise and flank dropout use a deterministic RNG keyed by site index, view
    seed and perturbation level so every method sees exactly the same input.
    """

    def __init__(self, dataset: Dataset, condition: str, level: float | int, seed: int) -> None:
        self.dataset = dataset
        self.condition = condition
        self.level = level
        self.seed = int(seed)

    def __len__(self) -> int:
        return len(self.dataset)

    def __getitem__(self, index: int):
        item = self.dataset[index]
        x = item["features"].clone()
        if self.condition == "clean":
            pass
        elif self.condition == "read_subsampling":
            k = int(self.level)
            if k < 1 or k > x.shape[1]:
                raise ValueError(f"Invalid read count: {k}")
            x = x[:, :k, :]
        elif self.condition == "gaussian_noise":
            sigma = float(self.level)
            if sigma > 0:
                level_id = int(round(sigma * 1000))
                rng = np.random.default_rng(self.seed + index * 1009 + level_id * 104729)
                noise = rng.standard_normal(tuple(x.shape)).astype(np.float32) * sigma
                x = x + torch.from_numpy(noise)
        elif self.condition == "flank_dropout":
            p = float(self.level)
            if p > 0:
                level_id = int(round(p * 1000))
                rng = np.random.default_rng(self.seed + index * 1009 + level_id * 15485863)
                shape = tuple(x.shape)
                left_keep = (rng.random((shape[0], shape[1], 1)) >= p).astype(np.float32)
                right_keep = (rng.random((shape[0], shape[1], 1)) >= p).astype(np.float32)
                left = x[..., 0:3] * torch.from_numpy(left_keep)
                center = x[..., 3:6]
                right = x[..., 6:9] * torch.from_numpy(right_keep)
                x = torch.cat([left, center, right], dim=-1)
        else:
            raise ValueError(f"Unknown condition: {self.condition}")
        item["features"] = x
        return item


def parse_condition_key(key: str) -> tuple[str, float | int]:
    if key == "clean":
        return "clean", 0.0
    if key.startswith("read_"):
        return "read_subsampling", int(key.split("_", 1)[1])
    if key.startswith("noise_"):
        return "gaussian_noise", float(key.split("_", 1)[1])
    if key.startswith("flank_"):
        return "flank_dropout", float(key.split("_", 1)[1])
    raise ValueError(f"Unknown condition key: {key}")


def make_dataset(dataset: Dataset, key: str, seed: int) -> Dataset:
    condition, level = parse_condition_key(key)
    if condition == "clean":
        return dataset
    return PerturbDataset(dataset, condition=condition, level=level, seed=seed)


def evaluate_condition(
    final_models,
    m6anet_model,
    wide_models,
    dataset: Dataset,
    device,
    batch_size: int = 512,
):
    """One DataLoader pass per condition, evaluating all three methods on identical inputs."""
    for model in list(final_models) + list(wide_models) + [m6anet_model]:
        model.eval()
    loader = DataLoader(
        dataset,
        batch_size=batch_size,
        shuffle=False,
        num_workers=0,
        pin_memory=torch.cuda.is_available(),
    )
    final_parts = [[] for _ in final_models]
    m6_parts = []
    wide_parts = [[] for _ in wide_models]
    y_parts = []
    with torch.no_grad():
        for batch in loader:
            x = batch["features"].to(device)
            k = batch["kmer_ids"].to(device)
            b, v, r, d = x.shape
            flat_x = x.reshape(b * v, r, d)
            flat_k = k.unsqueeze(1).expand(-1, v, -1).reshape(b * v, 3)
            y_parts.append(batch["label"].numpy())
            for i, model in enumerate(final_models):
                out = model(flat_x, flat_k)
                final_parts[i].append(out["site_probs"].reshape(b, v).cpu().numpy())
            _, read_logits = m6anet_model._base_forward(flat_x, flat_k)
            site_probs, _ = noisy_or(torch.sigmoid(read_logits))
            m6_parts.append(site_probs.reshape(b, v).cpu().numpy())
            for i, model in enumerate(wide_models):
                out = model(flat_x)
                wide_parts[i].append(out["site_probs"].reshape(b, v).cpu().numpy())
    return (
        [np.concatenate(parts, axis=0) for parts in final_parts],
        np.concatenate(m6_parts, axis=0),
        [np.concatenate(parts, axis=0) for parts in wide_parts],
        np.concatenate(y_parts, axis=0),
    )


def metrics_from_probs(y: np.ndarray, prob_list: list[np.ndarray]) -> dict:
    ens = np.mean(np.stack(prob_list, axis=0), axis=0)  # [N, V]
    p = ens.mean(axis=1)
    return {
        "roc_auc": float(roc_auc_score(y, p)),
        "pr_auc": float(average_precision_score(y, p)),
    }


def mean_std(values: list[float]) -> tuple[float, float]:
    arr = np.asarray(values, dtype=np.float64)
    return float(arr.mean()), float(arr.std(ddof=1)) if len(arr) > 1 else 0.0


def aggregate_per_method(per_seed: dict, seeds: list[int], keys: list[str]) -> dict:
    # Aggregate clean and every perturbation key for one method.
    result = {}
    for key in keys:
        roc = [per_seed[str(seed)][key]["roc_auc"] for seed in seeds]
        pr = [per_seed[str(seed)][key]["pr_auc"] for seed in seeds]
        roc_mean, roc_sd = mean_std(roc)
        pr_mean, pr_sd = mean_std(pr)
        result[key] = {
            "roc_auc_mean": roc_mean,
            "roc_auc_std": roc_sd,
            "pr_auc_mean": pr_mean,
            "pr_auc_std": pr_sd,
        }
    clean = result["clean"]
    for key in keys:
        if key == "clean":
            result[key].update({
                "delta_roc_mean": 0.0,
                "delta_roc_std": 0.0,
                "delta_pr_mean": 0.0,
                "delta_pr_std": 0.0,
            })
            continue
        d_roc = [per_seed[str(seed)][key]["roc_auc"] - per_seed[str(seed)]["clean"]["roc_auc"] for seed in seeds]
        d_pr = [per_seed[str(seed)][key]["pr_auc"] - per_seed[str(seed)]["clean"]["pr_auc"] for seed in seeds]
        d_roc_mean, d_roc_sd = mean_std(d_roc)
        d_pr_mean, d_pr_sd = mean_std(d_pr)
        result[key].update({
            "delta_roc_mean": d_roc_mean,
            "delta_roc_std": d_roc_sd,
            "delta_pr_mean": d_pr_mean,
            "delta_pr_std": d_pr_sd,
        })
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Inference-time robustness evaluation for ContextResidualMIL.")
    parser.add_argument("--config", default=str(ROOT / "configs" / "context_residual_final.yaml"))
    parser.add_argument("--wide-config", default=str(ROOT / "configs" / "baseline_mlp_wide.yaml"))
    parser.add_argument("--view-seeds", default="42,123,2024")
    parser.add_argument("--n-views", type=int, default=5)
    parser.add_argument("--batch-size", type=int, default=512)
    parser.add_argument("--conditions", default=",".join(DEFAULT_CONDITIONS))
    parser.add_argument("--output", default=str(ROOT / "experiments" / "robustness" / "robustness_summary.json"))
    parser.add_argument("--m6anet-checkpoint", default=str(PROJECT / "results" / "m6anet_train_full_50epoch" / "avg_loss.pt"))
    args = parser.parse_args()

    cfg = load_yaml(args.config)
    cfg_wide = load_yaml(args.wide_config)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    seeds = [int(x.strip()) for x in args.view_seeds.split(",") if x.strip()]
    requested = [x.strip() for x in args.conditions.split(",") if x.strip()]
    if "clean" not in requested:
        requested = ["clean"] + requested
    for key in requested:
        parse_condition_key(key)  # validate early

    final_paths = [str(ROOT / "experiments" / "final_model" / f"seed{s}" / "best_model.pt") for s in range(42, 47)]
    wide_paths = [str(ROOT / "experiments" / "baseline_mlp_wide_cached_5seed" / f"seed{s}" / "best_model.pt") for s in range(42, 47)]

    final_models = [build_model(cfg, path, device)[0] for path in final_paths]
    wide_models = []
    for path in wide_paths:
        state = torch.load(path, map_location=device, weights_only=False)
        model = FixedWindowMILModel(
            encoder_type=cfg_wide["encoder_type"],
            input_dim=9,
            hidden_dim=cfg_wide.get("hidden_dim", 64),
            dropout=cfg_wide.get("dropout", 0.2),
        ).to(device)
        model.load_state_dict(state["model_state"])
        model.eval()
        wide_models.append(model)

    m6anet_model = ContextResidualMILModel(freeze_base=True).to(device)
    load_m6anet_into_context_model(m6anet_model, args.m6anet_checkpoint, map_location="cpu")
    m6anet_model.eval()

    print(f"device={device}; view_seeds={seeds}; n_views={args.n_views}; conditions={requested}", flush=True)
    print(f"loaded final={len(final_models)} wide={len(wide_models)} m6anet=1", flush=True)

    per_seed = {str(seed): {} for seed in seeds}
    for seed in seeds:
        base_ds = CachedHCT116BagDataset(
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
        for key in requested:
            t0 = time.time()
            ds = make_dataset(base_ds, key, seed)
            final_probs, m6_probs, wide_probs, y = evaluate_condition(
                final_models,
                m6anet_model,
                wide_models,
                ds,
                device,
                batch_size=args.batch_size,
            )
            row = {
                "ContextResidualMIL": metrics_from_probs(y, final_probs),
                "m6Anet": metrics_from_probs(y, [m6_probs]),
                "Wide MLP (parameter-matched)": metrics_from_probs(y, wide_probs),
            }
            per_seed[str(seed)][key] = row
            elapsed = time.time() - t0
            print(
                f"[seed={seed}] {key:13s} "
                f"final PR={row['ContextResidualMIL']['pr_auc']:.4f} "
                f"m6Anet PR={row['m6Anet']['pr_auc']:.4f} "
                f"wide PR={row['Wide MLP (parameter-matched)']['pr_auc']:.4f} "
                f"({elapsed:.1f}s)",
                flush=True,
            )

    # Aggregate panels.
    all_keys = []
    for panel in PANELS.values():
        for key in panel["keys"]:
            if key not in all_keys:
                all_keys.append(key)
    available_keys = [key for key in all_keys if key in requested]
    aggregated = {}
    for method in METHODS:
        # Build a per-method view of per_seed.
        method_per_seed = {
            str(seed): {key: per_seed[str(seed)][key][method] for key in per_seed[str(seed)]}
            for seed in seeds
        }
        aggregated[method] = aggregate_per_method(method_per_seed, seeds, available_keys)

    panels_out = {}
    for panel_name, panel in PANELS.items():
        selected = [(i, key) for i, key in enumerate(panel["keys"]) if key in available_keys]
        if not selected:
            continue
        keys = [key for _, key in selected]
        panels_out[panel_name] = {
            "title": panel["title"],
            "xlabel": panel["xlabel"],
            "x": [panel["x"][i] for i, _ in selected],
            "x_label": [panel["x_label"][i] for i, _ in selected],
            "keys": keys,
            "methods": {
                method: {
                    "roc_auc_mean": [aggregated[method][key]["roc_auc_mean"] for key in keys],
                    "roc_auc_std": [aggregated[method][key]["roc_auc_std"] for key in keys],
                    "pr_auc_mean": [aggregated[method][key]["pr_auc_mean"] for key in keys],
                    "pr_auc_std": [aggregated[method][key]["pr_auc_std"] for key in keys],
                    "delta_roc_mean": [aggregated[method][key]["delta_roc_mean"] for key in keys],
                    "delta_roc_std": [aggregated[method][key]["delta_roc_std"] for key in keys],
                    "delta_pr_mean": [aggregated[method][key]["delta_pr_mean"] for key in keys],
                    "delta_pr_std": [aggregated[method][key]["delta_pr_std"] for key in keys],
                }
                for method in METHODS
            },
        }

    # Sanity check against the frozen main table (only when all three view seeds are used).
    sanity = {}
    stats_path = ROOT / "experiments" / "final_analysis" / "paper_statistics.json"
    if stats_path.exists():
        stats = json.loads(stats_path.read_text(encoding="utf-8"))
        mapping = {
            "ContextResidualMIL": "context_residual_final",
            "m6Anet": "m6anet",
            "Wide MLP (parameter-matched)": "baseline_mlp_wide",
        }
        for method, stats_key in mapping.items():
            entry = stats["main_table"][stats_key]
            clean_pr = aggregated[method]["clean"]["pr_auc_mean"]
            clean_roc = aggregated[method]["clean"]["roc_auc_mean"]
            sanity[method] = {
                "clean_pr_auc": clean_pr,
                "reference_ensemble_pr": entry["ensemble_pr"],
                "abs_diff_pr": abs(clean_pr - entry["ensemble_pr"]),
                "clean_roc_auc": clean_roc,
                "reference_ensemble_roc": entry["ensemble_roc"],
                "abs_diff_roc": abs(clean_roc - entry["ensemble_roc"]),
            }

    output = {
        "protocol": {
            "description": "Inference-time input-perturbation robustness on the frozen final ContextResidualMIL ensemble.",
            "test_set": {"name": "HCT116 Test", "n_sites": 17559, "n_positive": 734},
            "view_seeds": seeds,
            "n_views_per_model": args.n_views,
            "max_reads_clean": cfg.get("max_reads", 20),
            "threshold_policy": "threshold-free ROC AUC and PR AUC; no validation-threshold transfer",
            "perturbation_timing": "inference only; no model is retrained or fine-tuned",
            "read_subsampling": "nested random k-subset (first k reads of the randomly ordered 20-read evaluation view)",
            "gaussian_noise": "i.i.d. Gaussian noise added to normalized 9-dimensional read features; sigma in normalized units",
            "flank_dropout": "each read independently zeroes its left and right 3-feature blocks with probability p; centre block unchanged",
            "methods": METHODS,
            "final_checkpoints": final_paths,
            "wide_checkpoints": wide_paths,
            "m6anet_checkpoint": args.m6anet_checkpoint,
        },
        "panels": panels_out,
        "aggregated": {method: aggregated[method] for method in METHODS},
        "sanity_check_vs_main_table": sanity,
        "per_seed": per_seed,
    }

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(output, indent=2), encoding="utf-8")

    # Long-form CSV for source data and figure plotting.
    rows = []
    for panel_name, panel in panels_out.items():
        for idx, key in enumerate(panel["keys"]):
            for method in METHODS:
                m = panel["methods"][method]
                rows.append({
                    "panel": panel_name,
                    "x_value": panel["x"][idx],
                    "x_label": panel["x_label"][idx],
                    "condition_key": key,
                    "method": method,
                    "roc_auc_mean": m["roc_auc_mean"][idx],
                    "roc_auc_sd": m["roc_auc_std"][idx],
                    "pr_auc_mean": m["pr_auc_mean"][idx],
                    "pr_auc_sd": m["pr_auc_std"][idx],
                    "delta_roc_mean": m["delta_roc_mean"][idx],
                    "delta_roc_sd": m["delta_roc_std"][idx],
                    "delta_pr_mean": m["delta_pr_mean"][idx],
                    "delta_pr_sd": m["delta_pr_std"][idx],
                })
    csv_path = out_path.with_name("robustness_metrics.csv")
    pd.DataFrame(rows).to_csv(csv_path, index=False)

    # Readable markdown summary.
    lines = [
        "# Input-Perturbation Robustness Summary",
        "",
        "Inference-time perturbations on the frozen HCT116 Test set (17,559 sites; 734 positives).",
        "No model is retrained. Values are threshold-free ROC/PR AUC; mean ± s.d. across evaluation view seeds "
        f"({', '.join(str(s) for s in seeds)}). ContextResidualMIL and the wide MLP baseline use five-seed ensembles; "
        "m6Anet is the one-model, five-view reference.",
        "",
    ]
    for panel_name, panel in panels_out.items():
        lines.append(f"## {panel['title']}")
        lines.append("")
        lines.append(f"X-axis: {panel['xlabel']}.")
        lines.append("")
        lines.append("| Level | Method | PR AUC | ΔPR vs clean | ROC AUC | ΔROC vs clean |")
        lines.append("|---|---|---:|---:|---:|---:|")
        for idx, x_label in enumerate(panel["x_label"]):
            for method in METHODS:
                m = panel["methods"][method]
                lines.append(
                    f"| {x_label} | {method} | "
                    f"{m['pr_auc_mean'][idx]:.4f} ± {m['pr_auc_std'][idx]:.4f} | "
                    f"{m['delta_pr_mean'][idx]:+.4f} ± {m['delta_pr_std'][idx]:.4f} | "
                    f"{m['roc_auc_mean'][idx]:.4f} ± {m['roc_auc_std'][idx]:.4f} | "
                    f"{m['delta_roc_mean'][idx]:+.4f} ± {m['delta_roc_std'][idx]:.4f} |"
                )
        lines.append("")
    lines.append("## Clean sanity check vs paper_statistics.json")
    lines.append("")
    lines.append("| Method | Clean PR (this run) | Reference PR | |Δ| | Clean ROC (this run) | Reference ROC | |Δ| |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|")
    for method, s in sanity.items():
        lines.append(
            f"| {method} | {s['clean_pr_auc']:.5f} | {s['reference_ensemble_pr']:.5f} | {s['abs_diff_pr']:.2e} | "
            f"{s['clean_roc_auc']:.5f} | {s['reference_ensemble_roc']:.5f} | {s['abs_diff_roc']:.2e} |"
        )
    out_path.with_suffix(".md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"saved {out_path}", flush=True)
    print(f"saved {out_path.with_suffix('.md')}", flush=True)
    print(f"saved {csv_path}", flush=True)
    if sanity:
        print("clean sanity check:", json.dumps(sanity, indent=2), flush=True)


if __name__ == "__main__":
    main()
