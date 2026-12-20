from pathlib import Path
import json
import sys
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from sklearn.metrics import roc_curve, precision_recall_curve, roc_auc_score, average_precision_score

PROJECT = Path(r"D:\Program_projects\m6Anet")
EXP = PROJECT / "work" / "segm6a" / "experiments"
OUT_DIR = Path(r"C:\Users\86157\Desktop\NCU作业\论文\图片")
SCRIPT_DIR = PROJECT / "work" / "segm6a" / "figures"
SCRIPT_DIR.mkdir(parents=True, exist_ok=True)

SKILL_ASSETS = Path(r"C:\Users\86157\.codex\skills\nature-figure-production\assets")
sys.path.insert(0, str(SKILL_ASSETS))
from nature_style import (new_figure, clean_axes, label_panels, shared_legend,
                          save_all, set_outdir, FS_TICK)
from nature_panels import grouped_bars

stats = json.loads((EXP / "final_analysis" / "paper_statistics.json").read_text(encoding="utf-8"))

methods = [
    {
        "label": "m6Anet",
        "short": "m6Anet",
        "stats_key": "m6anet",
        "npz": EXP / "final_analysis" / "official_m6anet_reference.npz",
        "key": "m6anet_probs",
        "color": "#E64B35",
        "ls": "--",
        "lw": 1.05,
        "zorder": 3,
    },
    {
        "label": "Fixed-window MLP",
        "short": "MLP",
        "stats_key": "baseline_mlp",
        "npz": EXP / "baseline_mlp_cached_5seed" / "ensemble_baseline_mlp.npz",
        "key": "ensemble_probs",
        "color": "#8491B4",
        "ls": ":",
        "lw": 1.15,
        "zorder": 2,
    },
    {
        "label": "Fixed-window CNN",
        "short": "CNN",
        "stats_key": "baseline_cnn",
        "npz": EXP / "baseline_cnn_cached_5seed" / "ensemble_baseline_cnn.npz",
        "key": "ensemble_probs",
        "color": "#00A087",
        "ls": "-.",
        "lw": 1.05,
        "zorder": 2,
    },
    {
        "label": "Wide MLP (parameter-matched)",
        "short": "Wide MLP",
        "stats_key": "baseline_mlp_wide",
        "npz": EXP / "baseline_mlp_wide_cached_5seed" / "ensemble_baseline_mlp_wide.npz",
        "key": "ensemble_probs",
        "color": "#B07AA1",
        "ls": (0, (4, 1.2, 1, 1.2)),
        "lw": 1.15,
        "zorder": 2,
    },
    {
        "label": "ContextResidualMIL",
        "short": "ContextResidualMIL",
        "stats_key": "context_residual_final",
        "npz": EXP / "final_model" / "ensemble_context_residual_final.npz",
        "key": "final_probs",
        "color": "#3C5488",
        "ls": "-",
        "lw": 1.45,
        "zorder": 5,
    },
]

y_ref = None
n_reads = None
for m in methods:
    z = np.load(m["npz"])
    y = z["y_true"].astype(int)
    probs = z[m["key"]].astype(float)
    if y_ref is None:
        y_ref = y
        n_reads = z["n_reads"].astype(int)
    else:
        if not np.array_equal(y_ref, y):
            raise RuntimeError(f"label mismatch: {m['label']}")
    if not np.array_equal(n_reads, z["n_reads"].astype(int)):
        raise RuntimeError(f"n_reads mismatch: {m['label']}")
    m["probs"] = probs
    m["fpr"], m["tpr"], _ = roc_curve(y_ref, probs)
    m["roc_auc"] = float(roc_auc_score(y_ref, probs))
    m["precision"], m["recall"], _ = precision_recall_curve(y_ref, probs)
    m["recall"] = m["recall"][::-1]
    m["precision"] = m["precision"][::-1]
    m["ap"] = float(average_precision_score(y_ref, probs))
    em = stats["main_table"][m["stats_key"]]["ensemble_metrics"]
    m["f1_mean"] = float(em["f1"]["mean"])
    m["f1_sd"] = float(em["f1"]["std"])
    m["mcc_mean"] = float(em["mcc"]["mean"])
    m["mcc_sd"] = float(em["mcc"]["std"])
    m["auroc_mean"] = float(stats["main_table"][m["stats_key"]]["ensemble_roc"])
    m["auroc_sd"] = float(stats["main_table"][m["stats_key"]]["ensemble_roc_std"])
    m["ap_mean"] = float(stats["main_table"][m["stats_key"]]["ensemble_pr"])
    m["ap_sd"] = float(stats["main_table"][m["stats_key"]]["ensemble_pr_std"])

prevalence = float(y_ref.mean())

fig, spec = new_figure("double", height_mm=118, caption_words=200)
gs = fig.add_gridspec(3, 2, height_ratios=[1.0, 0.62, 0.075], width_ratios=[1.0, 1.0])
ax_a = fig.add_subplot(gs[0, 0])
ax_b = fig.add_subplot(gs[0, 1])
ax_c = fig.add_subplot(gs[1, :])
ax_leg = fig.add_subplot(gs[2, :])
ax_leg.set_xticks([])
ax_leg.set_yticks([])

# panel a: ROC
ax_a.plot([0, 1], [0, 1], color="#9A9A9A", lw=0.65, ls="--", zorder=1)
for m in methods:
    ax_a.plot(m["fpr"], m["tpr"], color=m["color"], ls=m["ls"],
              lw=m["lw"], zorder=m["zorder"], solid_capstyle="round")
ax_a.set_xlim(-0.01, 1.01)
ax_a.set_ylim(-0.01, 1.01)
ax_a.set_xticks([0, 0.25, 0.5, 0.75, 1.0])
ax_a.set_yticks([0, 0.25, 0.5, 0.75, 1.0])
ax_a.set_xlabel("False positive rate")
ax_a.set_ylabel("True positive rate")
clean_axes(ax_a, grid_axis=None)
ax_a.grid(True, linestyle="--", linewidth=0.35, alpha=0.22, zorder=0)
ax_a.set_axisbelow(True)

# panel b: PR
ax_b.axhline(prevalence, color="#8A8A8A", lw=0.65, ls="--", zorder=1)
for m in methods:
    ax_b.plot(m["recall"], m["precision"], color=m["color"], ls=m["ls"],
              lw=m["lw"], zorder=m["zorder"], solid_capstyle="round")
ax_b.set_xlim(-0.01, 1.01)
ax_b.set_ylim(0.0, 1.02)
ax_b.set_xticks([0, 0.25, 0.5, 0.75, 1.0])
ax_b.set_yticks([0, 0.25, 0.5, 0.75, 1.0])
ax_b.set_xlabel("Recall")
ax_b.set_ylabel("Precision")
clean_axes(ax_b, grid_axis=None)
ax_b.grid(True, linestyle="--", linewidth=0.35, alpha=0.22, zorder=0)
ax_b.set_axisbelow(True)
ax_b.text(0.02, prevalence + 0.025, f"Prevalence = {prevalence:.3f}",
          fontsize=6.0, color="#666666", ha="left", va="bottom")

def metric_table(ax, title, rows, x_left=0.54, x_right=0.97, y_top=0.95, row_h=0.06, fontsize=FS_TICK):
    ax.text(x_left, y_top, title, transform=ax.transAxes, fontsize=fontsize,
            fontweight="bold", color="#333333", ha="left", va="top")
    for i, (label, value, color) in enumerate(rows):
        y = y_top - 0.085 - row_h * i
        ax.text(x_left, y, label, transform=ax.transAxes, fontsize=fontsize,
                color=color, ha="left", va="center")
        ax.text(x_right, y, f"{value:.3f}", transform=ax.transAxes, fontsize=fontsize,
                color=color, ha="right", va="center")

roc_rows = [(m["short"], m["roc_auc"], m["color"]) for m in sorted(methods, key=lambda d: d["roc_auc"], reverse=True)]
ap_rows = [(m["short"], m["ap"], m["color"]) for m in sorted(methods, key=lambda d: d["ap"], reverse=True)]
metric_table(ax_a, "AUROC", roc_rows, y_top=0.42)
metric_table(ax_b, "Average precision", ap_rows, y_top=0.95)

# panel c: F1 and MCC bars
series = {m["label"]: [m["f1_mean"], m["mcc_mean"]] for m in methods}
ci = np.zeros((2, len(methods), 2), dtype=float)
for j, m in enumerate(methods):
    ci[0, j, 0] = m["f1_mean"] - m["f1_sd"]
    ci[0, j, 1] = m["f1_mean"] + m["f1_sd"]
    ci[1, j, 0] = m["mcc_mean"] - m["mcc_sd"]
    ci[1, j, 1] = m["mcc_mean"] + m["mcc_sd"]

grouped_bars(
    ax_c,
    x=np.array([0.0, 1.0]),
    series=series,
    colors=[m["color"] for m in methods],
    labels=[""] * len(methods),
    ci=ci,
    group_width=0.70,
)
ax_c.set_xticks([0.0, 1.0])
ax_c.set_xticklabels(["F1 score", "MCC"])
ax_c.set_ylabel("Score")
ax_c.set_ylim(0.0, 0.64)
ax_c.set_yticks([0, 0.2, 0.4, 0.6])
clean_axes(ax_c, grid_axis="y")
ax_c.text(0.99, 0.96, "mean ± SD (n = 3 view seeds)", transform=ax_c.transAxes,
          fontsize=6.0, color="#666666", ha="right", va="top")

handles = [Line2D([0], [0], color=m["color"], lw=m["lw"], ls=m["ls"]) for m in methods]
labels = [m["label"] for m in methods]
shared_legend(fig, handles=handles, labels=labels, ax=ax_leg, ncol=5)

fig.get_layout_engine().set(h_pad=0.035, w_pad=0.075, rect=(0.012, 0.0, 0.985, 0.975))
label_panels(fig, [ax_a, ax_b, ax_c], letters=["a", "b", "c"])

# scipilot visual QA: missing glyphs, clipping, tick-label overlap
SCIPILOT_SCRIPTS = Path(r"C:\Users\86157\.codex\skills\scipilot-figure-skill\scripts")
sys.path.insert(0, str(SCIPILOT_SCRIPTS))
from visual_qa import audit_layout, print_report
fig.canvas.draw()
issues = audit_layout(fig)
print_report(issues)

set_outdir(OUT_DIR)
written = save_all("Figure_2_main_performance", fig=fig, spec=spec, dpi=300,
                   formats=("pdf", "svg", "png"), tight=False, audit=True)
print("WROTE", written)

src_dir = OUT_DIR / "source_data"
src_dir.mkdir(parents=True, exist_ok=True)
summary = pd.DataFrame([
    {
        "method": m["label"], "auroc_seed42": m["roc_auc"], "ap_seed42": m["ap"],
        "auroc_mean_3seeds": m["auroc_mean"], "auroc_sd_3seeds": m["auroc_sd"],
        "ap_mean_3seeds": m["ap_mean"], "ap_sd_3seeds": m["ap_sd"],
        "f1_mean_3seeds": m["f1_mean"], "f1_sd_3seeds": m["f1_sd"],
        "mcc_mean_3seeds": m["mcc_mean"], "mcc_sd_3seeds": m["mcc_sd"],
    } for m in methods
])
summary.to_csv(src_dir / "Figure_2_main_performance_metrics.csv", index=False)
pred = pd.DataFrame({
    "y_true": y_ref,
    "n_reads": n_reads,
    **{f"{m['short']}_prob": m["probs"] for m in methods},
})
pred.to_csv(src_dir / "Figure_2_main_performance_predictions.csv", index=False)
print("SAVED source data to", src_dir)
