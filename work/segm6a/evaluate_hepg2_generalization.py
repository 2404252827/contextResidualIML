from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from datasets import CachedHCT116BagDataset
from evaluate_context_model import build_model, infer_many, load_yaml, paired_bootstrap
from evaluate_context_ensemble import ensemble_metrics
from models import ContextResidualMILModel, load_m6anet_into_context_model
from train_baselines import choose_threshold, compute_metrics


HCT116_VAL_THRESHOLD = "HCT116 validation (n_reads>=20)"
HEPG2_VAL_THRESHOLD = "HepG2 in-domain validation (n_reads>=20)"
COVERAGE_BINS = [(20, 40), (40, 64), (64, 128), (128, 10**9)]


def parse_paths(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def load_context_models(cfg_path: str, checkpoints: list[str], device) -> list:
    cfg = load_yaml(cfg_path)
    return [build_model(cfg, checkpoint, device)[0] for checkpoint in checkpoints]


def load_m6anet_models(checkpoints: list[str], device) -> list:
    models = []
    for checkpoint in checkpoints:
        model = ContextResidualMILModel(
            use_segmentation=False,
            use_transformer=False,
            freeze_base=True,
        ).to(device)
        load_m6anet_into_context_model(model, checkpoint, map_location="cpu")
        model.eval()
        models.append(model)
    return models


def predict_ensemble(
    models: list,
    cache_dir: str | Path,
    split: str,
    cfg_path: str,
    view_seed: int,
    n_views: int,
    batch_size: int,
    device,
    use_base: bool = False,
):
    cfg = load_yaml(cfg_path)
    dataset = CachedHCT116BagDataset(
        cache_dir,
        split=split,
        max_reads=int(cfg.get("max_reads", 20)),
        n_views=n_views,
        sample_mode="random",
        seed=view_seed,
        deterministic_views=True,
        normalize=bool(cfg.get("normalize", True)),
        norm_path=cfg["norm_path"],
    )
    final_probs, base_probs, labels, n_reads = infer_many(
        models, dataset, device, batch_size, num_workers=0
    )
    selected = base_probs if use_base else final_probs
    ensemble = np.mean(np.stack(selected, axis=0), axis=0)
    return ensemble, labels, n_reads


def mean_std(records: list[dict], key: str) -> dict:
    vals = np.asarray([record[key] for record in records], dtype=np.float64)
    return {
        "mean": float(vals.mean()),
        "std": float(vals.std(ddof=1)) if len(vals) > 1 else 0.0,
    }


def summarize_views(records: list[dict]) -> dict:
    metric_keys = [
        "roc_auc",
        "pr_auc",
        "accuracy",
        "precision",
        "recall",
        "f1",
        "mcc",
        "threshold",
    ]
    available = [key for key in metric_keys if all(key in record for record in records)]
    return {key: mean_std(records, key) for key in available}


def coverage_metrics(
    labels: np.ndarray,
    probs: np.ndarray,
    n_reads: np.ndarray,
    threshold: float,
) -> dict:
    result = {}
    for low, high in COVERAGE_BINS:
        mask = (n_reads >= low) & (n_reads < high)
        y = labels[mask]
        p = probs[mask]
        name = f"{low}-{high - 1}" if high < 10**9 else f">={low}"
        if len(y) < 20 or y.sum() == 0 or y.sum() == len(y):
            result[name] = {
                "n_sites": int(len(y)),
                "n_positive": int(y.sum()),
                "roc_auc": None,
                "pr_auc": None,
            }
            continue
        result[name] = {
            "n_sites": int(len(y)),
            "n_positive": int(y.sum()),
            "roc_auc": float(compute_metrics(y, p, threshold)["roc_auc"]),
            "pr_auc": float(compute_metrics(y, p, threshold)["pr_auc"]),
        }
    return result


def evaluate_setting(
    name: str,
    context_models: list,
    m6anet_models: list,
    test_cache: str | Path,
    test_split: str,
    context_cfg: str,
    m6anet_cfg: str,
    threshold_cache: str | Path | None,
    threshold_split: str,
    view_seeds: list[int],
    n_views: int,
    batch_size: int,
    device,
) -> dict:
    per_view_seed = []
    first_payload = None

    for view_seed in view_seeds:
        # In-domain thresholds are selected on validation. For zero-shot comparison,
        # use a fixed 0.5 diagnostic threshold and rely on threshold-free ROC/PR AUC.
        if threshold_cache is not None:
            context_val, context_val_y, _ = predict_ensemble(
                context_models,
                threshold_cache,
                threshold_split,
                context_cfg,
                view_seed,
                n_views,
                batch_size,
                device,
                use_base=False,
            )
            m6_val, m6_val_y, _ = predict_ensemble(
                m6anet_models,
                threshold_cache,
                threshold_split,
                context_cfg,
                view_seed,
                n_views,
                batch_size,
                device,
                use_base=True,
            )
            context_threshold = choose_threshold(
                context_val_y, context_val.mean(axis=1)
            )
            m6_threshold = choose_threshold(m6_val_y, m6_val.mean(axis=1))
            threshold_source = threshold_split
        else:
            context_threshold = 0.5
            m6_threshold = 0.5
            threshold_source = "fixed_0.5_uncalibrated"

        context_test, y_test, n_test = predict_ensemble(
            context_models,
            test_cache,
            test_split,
            context_cfg,
            view_seed,
            n_views,
            batch_size,
            device,
            use_base=False,
        )
        m6_test, m6_y, m6_n = predict_ensemble(
            m6anet_models,
            test_cache,
            test_split,
            context_cfg,
            view_seed,
            n_views,
            batch_size,
            device,
            use_base=True,
        )
        if not np.array_equal(y_test, m6_y) or not np.array_equal(n_test, m6_n):
            raise RuntimeError("Context and m6Anet test predictions are not aligned")

        context_prob = context_test.mean(axis=1)
        m6_prob = m6_test.mean(axis=1)
        context_record = compute_metrics(y_test, context_prob, context_threshold)
        context_record["threshold_source"] = threshold_source
        context_record["coverage_strata"] = coverage_metrics(
            y_test, context_prob, n_test, context_threshold
        )
        m6_record = compute_metrics(y_test, m6_prob, m6_threshold)
        m6_record["threshold_source"] = threshold_source
        m6_record["coverage_strata"] = coverage_metrics(
            y_test, m6_prob, n_test, m6_threshold
        )
        per_view_seed.append(
            {
                "view_seed": view_seed,
                "context_residual": context_record,
                "m6anet": m6_record,
                "delta": {
                    "roc_auc": context_record["roc_auc"] - m6_record["roc_auc"],
                    "pr_auc": context_record["pr_auc"] - m6_record["pr_auc"],
                    "f1": context_record["f1"] - m6_record["f1"],
                    "mcc": context_record["mcc"] - m6_record["mcc"],
                },
            }
        )
        if first_payload is None:
            first_payload = {
                "y_true": y_test.astype(np.float32),
                "context_probs": context_prob.astype(np.float32),
                "m6anet_probs": m6_prob.astype(np.float32),
                "n_reads": n_test.astype(np.int32),
            }
        print(
            f"[{name}] view_seed={view_seed} "
            f"Context ROC={context_record['roc_auc']:.4f} PR={context_record['pr_auc']:.4f}; "
            f"m6Anet ROC={m6_record['roc_auc']:.4f} PR={m6_record['pr_auc']:.4f}",
            flush=True,
        )

    context_summary = summarize_views(
        [record["context_residual"] for record in per_view_seed]
    )
    m6_summary = summarize_views([record["m6anet"] for record in per_view_seed])
    delta_summary = summarize_views([record["delta"] for record in per_view_seed])

    coverage_names = list(per_view_seed[0]["context_residual"]["coverage_strata"].keys())
    coverage_summary = {}
    for coverage_name in coverage_names:
        coverage_summary[coverage_name] = {
            "n_sites": per_view_seed[0]["context_residual"]["coverage_strata"][coverage_name]["n_sites"],
            "n_positive": per_view_seed[0]["context_residual"]["coverage_strata"][coverage_name]["n_positive"],
            "context": {
                metric: mean_std(
                    [
                        {
                            metric: record["context_residual"]["coverage_strata"][coverage_name][metric]
                            or 0.0
                        }
                        for record in per_view_seed
                    ],
                    metric,
                )
                for metric in ("roc_auc", "pr_auc")
            },
            "m6anet": {
                metric: mean_std(
                    [
                        {
                            metric: record["m6anet"]["coverage_strata"][coverage_name][metric]
                            or 0.0
                        }
                        for record in per_view_seed
                    ],
                    metric,
                )
                for metric in ("roc_auc", "pr_auc")
            },
        }

    y0 = first_payload["y_true"]
    bootstrap = paired_bootstrap(
        y0,
        first_payload["context_probs"],
        first_payload["m6anet_probs"],
        n_boot=1000,
        seed=42,
    )
    return {
        "summary": {
            "context_residual": context_summary,
            "m6anet": m6_summary,
            "delta_context_minus_m6anet": delta_summary,
            "bootstrap_first_view_seed": bootstrap,
            "coverage_strata": coverage_summary,
        },
        "per_view_seed": per_view_seed,
        "payload": first_payload,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--hct116-cache", default="cache/hct116_full")
    parser.add_argument("--hepg2-cache", default="cache/hepg2_pilot_in_domain")
    parser.add_argument("--hct116-config", default="configs/context_residual_final.yaml")
    parser.add_argument("--hepg2-config", default="experiments/hepg2_pilot/context_pilot.yaml")
    parser.add_argument("--hct116-context-checkpoints", required=True)
    parser.add_argument("--hct116-m6anet-checkpoint", required=True)
    parser.add_argument("--hepg2-context-checkpoints", required=True)
    parser.add_argument("--hepg2-m6anet-checkpoints", required=True)
    parser.add_argument("--view-seeds", default="42,123,2024")
    parser.add_argument("--n-views", type=int, default=5)
    parser.add_argument("--batch-size", type=int, default=512)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    import torch

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    view_seeds = [int(item.strip()) for item in args.view_seeds.split(",") if item.strip()]

    hct116_context = load_context_models(
        args.hct116_config,
        parse_paths(args.hct116_context_checkpoints),
        device,
    )
    hct116_m6anet = load_m6anet_models(
        [args.hct116_m6anet_checkpoint], device
    )
    hepg2_context = load_context_models(
        args.hepg2_config,
        parse_paths(args.hepg2_context_checkpoints),
        device,
    )
    hepg2_m6anet = load_m6anet_models(
        parse_paths(args.hepg2_m6anet_checkpoints), device
    )

    zero_shot = evaluate_setting(
        "zero_shot",
        hct116_context,
        hct116_m6anet,
        args.hepg2_cache,
        "Test",
        args.hct116_config,
        args.hct116_config,
        None,
        "Val",
        view_seeds,
        args.n_views,
        args.batch_size,
        device,
    )
    in_domain = evaluate_setting(
        "in_domain",
        hepg2_context,
        hepg2_m6anet,
        args.hepg2_cache,
        "Test",
        args.hepg2_config,
        args.hepg2_config,
        args.hepg2_cache,
        "Val",
        view_seeds,
        args.n_views,
        args.batch_size,
        device,
    )

    def gap(metric: str) -> dict:
        z_context = zero_shot["summary"]["context_residual"][metric]["mean"]
        i_context = in_domain["summary"]["context_residual"][metric]["mean"]
        z_m6 = zero_shot["summary"]["m6anet"][metric]["mean"]
        i_m6 = in_domain["summary"]["m6anet"][metric]["mean"]
        return {
            "context_in_minus_zero": i_context - z_context,
            "m6anet_in_minus_zero": i_m6 - z_m6,
            "context_gain_over_m6anet_zero": z_context - z_m6,
            "context_gain_over_m6anet_in": i_context - i_m6,
        }

    output = {
        "description": (
            "HepG2 systematic generalization analysis: zero-shot HCT116-trained models "
            "versus HepG2 in-domain models, both evaluated on the same HepG2 Test split."
        ),
        "zero_shot": zero_shot["summary"],
        "in_domain": in_domain["summary"],
        "generalization_gaps": {
            "roc_auc": gap("roc_auc"),
            "pr_auc": gap("pr_auc"),
            "f1": gap("f1"),
            "mcc": gap("mcc"),
        },
        "per_view_seed": {
            "zero_shot": zero_shot["per_view_seed"],
            "in_domain": in_domain["per_view_seed"],
        },
        "protocol": {
            "view_seeds": view_seeds,
            "n_views_per_model": args.n_views,
            "max_reads": 20,
            "hct116_context_models": len(hct116_context),
            "hct116_m6anet_models": len(hct116_m6anet),
            "hepg2_context_models": len(hepg2_context),
            "hepg2_m6anet_models": len(hepg2_m6anet),
            "threshold_policy": (
                "In-domain thresholds are selected on HepG2 validation. "
                "Zero-shot ROC/PR are threshold-free; zero-shot F1/MCC use a "
                "fixed 0.5 diagnostic threshold and are not used for the main conclusion."
            ),
        },
    }

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(output, indent=2), encoding="utf-8")
    np.savez_compressed(
        output_path.with_suffix(".npz"),
        zero_shot_y=zero_shot["payload"]["y_true"],
        zero_shot_context=zero_shot["payload"]["context_probs"],
        zero_shot_m6anet=zero_shot["payload"]["m6anet_probs"],
        in_domain_y=in_domain["payload"]["y_true"],
        in_domain_context=in_domain["payload"]["context_probs"],
        in_domain_m6anet=in_domain["payload"]["m6anet_probs"],
        n_reads=zero_shot["payload"]["n_reads"],
    )

    md = [
        "# HepG2 Systematic Generalization Analysis",
        "",
        "评估对象：HCT116 训练的 zero-shot 模型与 HepG2 域内训练模型，在同一个 HepG2 Test split（618 sites，103 positives）上比较。",
        "",
        "| Setting | Model | ROC AUC | PR AUC | Accuracy | F1 | MCC |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for setting_name, setting in [("Zero-shot", zero_shot), ("In-domain", in_domain)]:
        for method_name, key in [("ContextResidualMIL", "context_residual"), ("m6Anet", "m6anet")]:
            s = setting["summary"][key]
            if setting_name == "Zero-shot":
                accuracy = f1 = mcc = "—"
            else:
                accuracy = f"{s['accuracy']['mean']:.4f} ± {s['accuracy']['std']:.4f}"
                f1 = f"{s['f1']['mean']:.4f} ± {s['f1']['std']:.4f}"
                mcc = f"{s['mcc']['mean']:.4f} ± {s['mcc']['std']:.4f}"
            md.append(
                f"| {setting_name} | {method_name} | "
                f"{s['roc_auc']['mean']:.4f} ± {s['roc_auc']['std']:.4f} | "
                f"{s['pr_auc']['mean']:.4f} ± {s['pr_auc']['std']:.4f} | "
                f"{accuracy} | {f1} | {mcc} |"
            )
    md.extend([
        "",
        "Zero-shot 的 Accuracy/F1/MCC 依赖跨域阈值转移，因此表格中不报告；主结论使用阈值无关的 ROC AUC 与 PR AUC。In-domain 指标使用 HepG2 validation 选出的阈值。",
        "",
        "## Generalization gap (in-domain minus zero-shot)",
        "",
        "| Model | ΔROC AUC | ΔPR AUC |",
        "|---|---:|---:|",
    ])
    for method_name, key in [("ContextResidualMIL", "context"), ("m6Anet", "m6anet")]:
        row = output["generalization_gaps"]
        md.append(
            f"| {method_name} | {row['roc_auc'][f'{key}_in_minus_zero']:+.4f} | "
            f"{row['pr_auc'][f'{key}_in_minus_zero']:+.4f} |"
        )
    md.extend([
        "",
        "## Coverage strata (in-domain)",
        "",
        "| Coverage | Sites | Pos | Context ROC | Context PR | m6Anet ROC | m6Anet PR |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ])
    for name, s in in_domain["summary"]["coverage_strata"].items():
        md.append(
            f"| {name} | {s['n_sites']} | {s['n_positive']} | "
            f"{s['context']['roc_auc']['mean']:.4f} ± {s['context']['roc_auc']['std']:.4f} | "
            f"{s['context']['pr_auc']['mean']:.4f} ± {s['context']['pr_auc']['std']:.4f} | "
            f"{s['m6anet']['roc_auc']['mean']:.4f} ± {s['m6anet']['roc_auc']['std']:.4f} | "
            f"{s['m6anet']['pr_auc']['mean']:.4f} ± {s['m6anet']['pr_auc']['std']:.4f} |"
        )
    output_path.with_suffix(".md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md), flush=True)
    print("saved", output_path, flush=True)


if __name__ == "__main__":
    main()
