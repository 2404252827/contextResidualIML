from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from evaluate_context_model import paired_bootstrap


ROOT = Path(__file__).resolve().parents[1]
EXP = ROOT / "experiments"
SEARCH = EXP / "extension_search"


def main() -> None:
    contrast_npz = np.load(SEARCH / "ensemble_exp_contrast.npz")
    m6_npz = np.load(EXP / "final_analysis" / "official_m6anet_reference.npz")
    y = contrast_npz["y_true"]
    y_m6 = m6_npz["y_true"]
    if len(y) != len(y_m6) or not np.array_equal(y, y_m6):
        raise ValueError("Contrast ensemble and m6Anet test labels are not aligned")

    contrast_probs = contrast_npz["final_probs"]
    if contrast_probs.ndim == 2:
        contrast_probs = contrast_probs.mean(axis=1)
    m6_probs = m6_npz["m6anet_probs"]
    if m6_probs.ndim == 2:
        m6_probs = m6_probs.mean(axis=1)

    contrast_summary = json.loads(
        (SEARCH / "ensemble_exp_contrast.json").read_text(encoding="utf-8")
    )
    m6_summary = json.loads(
        (EXP / "final_analysis" / "official_m6anet_reference.json").read_text(
            encoding="utf-8"
        )
    )
    output = {
        "comparison": "5-seed position-contrast ContextResidualMIL ensemble vs m6Anet",
        "contrast_ensemble_mean_over_seeds": contrast_summary["mean_over_seeds"],
        "m6anet_mean_over_seeds": m6_summary["mean_over_seeds"],
        "paired_bootstrap_vs_final_seed42": paired_bootstrap(
            y, contrast_probs, m6_probs, n_boot=1000, seed=42
        ),
    }
    out_path = SEARCH / "official_m6anet_reference_exp_contrast.json"
    out_path.write_text(json.dumps(output, indent=2), encoding="utf-8")
    boot = output["paired_bootstrap_vs_final_seed42"]
    print(
        f"Contrast vs m6Anet: ΔPR={boot['delta_pr_auc']['mean']:+.5f} "
        f"[{boot['delta_pr_auc']['ci95_low']:+.5f}, {boot['delta_pr_auc']['ci95_high']:+.5f}], "
        f"ΔROC={boot['delta_roc_auc']['mean']:+.5f} "
        f"[{boot['delta_roc_auc']['ci95_low']:+.5f}, {boot['delta_roc_auc']['ci95_high']:+.5f}]"
    )
    print("saved", out_path)


if __name__ == "__main__":
    main()
