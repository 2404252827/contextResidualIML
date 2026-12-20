from pathlib import Path
import json, sys
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

PROJECT = Path(r"D:\Program_projects\m6Anet")
EXP = PROJECT / "work" / "segm6a" / "experiments"
OUT_DIR = Path(r"C:\Users\86157\Desktop\NCU作业\论文\图片")
SKILL_ASSETS = Path(r"C:\Users\86157\.codex\skills\nature-figure-production\assets")
SCIPILOT_SCRIPTS = Path(r"C:\Users\86157\.codex\skills\scipilot-figure-skill\scripts")
sys.path.insert(0, str(SKILL_ASSETS))
sys.path.insert(0, str(SCIPILOT_SCRIPTS))
from nature_style import (new_figure, clean_axes, label_panels, shared_legend,
                          save_all, set_outdir, FS_TICK)
from nature_panels import grouped_bars
from visual_qa import audit_layout, print_report

stats = json.loads((EXP / "final_analysis" / "paper_statistics.json").read_text(encoding="utf-8"))

methods = [
    {"label": "m6Anet", "short": "m6Anet", "stats_key": "m6anet", "plot_key": "m6anet", "color": "#E64B35", "ls": "--", "marker": "s", "lw": 1.0},
    {"label": "Fixed-window MLP", "short": "MLP", "stats_key": "baseline_mlp", "plot_key": "baseline_mlp", "color": "#8491B4", "ls": ":", "marker": "^", "lw": 1.15},
    {"label": "Fixed-window CNN", "short": "CNN", "stats_key": "baseline_cnn", "plot_key": "baseline_cnn", "color": "#00A087", "ls": "-.", "marker": "D", "lw": 1.0},
    {"label": "Wide MLP (parameter-matched)", "short": "Wide MLP", "stats_key": "baseline_mlp_wide", "plot_key": "baseline_mlp_wide", "color": "#B07AA1", "ls": (0, (4, 1.2, 1, 1.2)), "marker": "P", "lw": 1.05},
    {"label": "ContextResidualMIL", "short": "ContextResidualMIL", "stats_key": "context_residual_final", "plot_key": "final", "color": "#3C5488", "ls": "-", "marker": "o", "lw": 1.45},
]
final_m = methods[-1]
m6_m = methods[0]

fig, spec = new_figure("double", height_mm=142, caption_words=220)
gs = fig.add_gridspec(3, 2, height_ratios=[1.0, 1.0, 0.07], width_ratios=[1.0, 1.0])
ax_a = fig.add_subplot(gs[0, 0])
ax_b = fig.add_subplot(gs[0, 1])
ax_c = fig.add_subplot(gs[1, 0])
ax_d = fig.add_subplot(gs[1, 1])
ax_leg = fig.add_subplot(gs[2, :])
ax_leg.set_xticks([])
ax_leg.set_yticks([])

# --- coverage data ---
order_cov = ["20-49", "50-99", "100-199", "200-+"]
cov_final = {r["coverage"]: r for r in stats["coverage"]["final"]}
cov_m6 = {r["coverage"]: r for r in stats["coverage"]["m6anet"]}
y_cov = np.arange(len(order_cov))

def coverage_panel(ax, key, xlim, xticks, xlabel):
    ax.set_xlim(*xlim)
    ax.set_xticks(xticks)
    for i, c in enumerate(order_cov):
        v_m6 = cov_m6[c][key]
        v_f = cov_final[c][key]
        ax.plot([v_m6, v_f], [i, i], color="#BDBDBD", lw=1.0, zorder=1)
        ax.scatter(v_m6, i, s=22, color=m6_m["color"], edgecolors="white", linewidths=0.4, zorder=3)
        ax.scatter(v_f, i, s=26, color=final_m["color"], edgecolors="white", linewidths=0.4, zorder=4)
        delta = v_f - v_m6
        ax.text(0.985, i, f"{delta:+.3f}", transform=ax.get_yaxis_transform(),
                ha="right", va="center", fontsize=6.0, color=final_m["color"])
    ax.set_yticks(y_cov)
    ax.set_yticklabels(["20–49", "50–99", "100–199", "200+"])
    ax.set_ylim(-0.6, len(order_cov) - 0.4)
    ax.invert_yaxis()
    ax.set_xlabel(xlabel)
    clean_axes(ax, grid_axis="x")

coverage_panel(ax_a, "roc_auc", (0.80, 1.00), [0.80, 0.85, 0.90, 0.95, 1.00], "ROC AUC (0.80–1.00)")
ax_a.set_ylabel("Read coverage")
coverage_panel(ax_b, "pr_auc", (0.40, 0.60), [0.40, 0.45, 0.50, 0.55, 0.60], "PR AUC (0.40–0.60)")
ax_b.set_yticklabels([])
ax_b.tick_params(axis="y", left=False, labelleft=False)

# --- calibration reliability diagram ---
ax_c.plot([0, 1], [0, 1], color="#8A8A8A", lw=0.7, ls="--", zorder=1)
for m in methods:
    bins = stats["calibration"][m["plot_key"]]["bins"]
    x = [b["mean_prob"] for b in bins]
    y = [b["frac_positive"] for b in bins]
    ax_c.plot(x, y, color=m["color"], ls=m["ls"], lw=m["lw"], marker=m["marker"],
              markersize=3.3, markerfacecolor=m["color"], markeredgecolor="white",
              markeredgewidth=0.35, zorder=4 if m is final_m else 3)
ax_c.set_xlim(0.0, 1.0)
ax_c.set_ylim(0.0, 1.0)
ax_c.set_xticks([0, 0.25, 0.5, 0.75, 1.0])
ax_c.set_yticks([0, 0.25, 0.5, 0.75, 1.0])
ax_c.set_xlabel("Mean predicted probability")
ax_c.set_ylabel("Observed positive fraction")
clean_axes(ax_c, grid_axis=None)
ax_c.grid(True, linestyle="--", linewidth=0.35, alpha=0.22, zorder=0)
ax_c.set_axisbelow(True)
ax_c.text(0.78, 0.72, "ideal", fontsize=5.5, color="#777777", rotation=45,
          ha="center", va="center")

# --- Brier / ECE bars ---
series = {m["label"]: [stats["calibration"][m["plot_key"]]["brier"],
                       stats["calibration"][m["plot_key"]]["ece"]] for m in methods}
offsets = grouped_bars(
    ax_d,
    x=np.array([0.0, 1.0]),
    series=series,
    colors=[m["color"] for m in methods],
    labels=[""] * len(methods),
    ci=None,
    group_width=0.70,
)
for j, m in enumerate(methods):
    vals = series[m["label"]]
    for g, val in enumerate(vals):
        ax_d.text(g + offsets[j], val + 0.006, f"{val:.3f}", ha="center", va="bottom",
                  fontsize=6.0, color=m["color"])
ax_d.set_xticks([0.0, 1.0])
ax_d.set_xticklabels(["Brier score", "ECE"])
ax_d.set_ylim(0.0, 0.32)
ax_d.set_yticks([0, 0.1, 0.2, 0.3])
ax_d.set_ylabel("Calibration error")
clean_axes(ax_d, grid_axis="y")

# shared legend
handles = [Line2D([0], [0], color=m["color"], lw=m["lw"], ls=m["ls"],
                  marker=m["marker"], markersize=3.2, markerfacecolor=m["color"],
                  markeredgecolor="white", markeredgewidth=0.3) for m in methods]
labels = [m["label"] for m in methods]
shared_legend(fig, handles=handles, labels=labels, ax=ax_leg, ncol=5)

fig.get_layout_engine().set(h_pad=0.04, w_pad=0.075, rect=(0.012, 0.0, 0.985, 0.97))
label_panels(fig, [ax_a, ax_b, ax_c, ax_d], letters=["a", "b", "c", "d"])
fig.canvas.draw()
issues = audit_layout(fig)
print_report(issues)

set_outdir(OUT_DIR)
written = save_all("Figure_4_coverage_calibration", fig=fig, spec=spec, dpi=300,
                   formats=("pdf", "svg", "png"), tight=False, audit=True)
print("WROTE", written)

# source data
src_dir = OUT_DIR / "source_data"
src_dir.mkdir(parents=True, exist_ok=True)
cov_rows = []
for c in order_cov:
    for m, table in [(m6_m, cov_m6), (final_m, cov_final)]:
        r = table[c]
        cov_rows.append({
            "method": m["label"], "coverage": c, "n_sites": r["n_sites"], "n_positive": r["n_positive"],
            "roc_auc": r["roc_auc"], "pr_auc": r["pr_auc"],
            "delta_roc_vs_m6anet": cov_final[c]["roc_auc"] - cov_m6[c]["roc_auc"],
            "delta_pr_vs_m6anet": cov_final[c]["pr_auc"] - cov_m6[c]["pr_auc"],
        })
pd.DataFrame(cov_rows).to_csv(src_dir / "Figure_4_coverage_calibration_coverage.csv", index=False)
cal_rows = []
for m in methods:
    for b in stats["calibration"][m["plot_key"]]["bins"]:
        cal_rows.append({
            "method": m["label"], "bin": b["bin"], "range_low": b["range"][0], "range_high": b["range"][1],
            "n": b["n"], "mean_prob": b["mean_prob"], "frac_positive": b["frac_positive"],
        })
pd.DataFrame(cal_rows).to_csv(src_dir / "Figure_4_coverage_calibration_bins.csv", index=False)
pd.DataFrame([{"method": m["label"], "brier": stats["calibration"][m["plot_key"]]["brier"],
               "ece": stats["calibration"][m["plot_key"]]["ece"]} for m in methods]).to_csv(
    src_dir / "Figure_4_coverage_calibration_summary.csv", index=False)
print("SAVED source data")
