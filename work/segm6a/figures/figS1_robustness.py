from pathlib import Path
import json
import sys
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
from nature_style import new_figure, clean_axes, label_panels, shared_legend, save_all, set_outdir, FS_TICK
from visual_qa import audit_layout, print_report

summary = json.loads((EXP / "robustness" / "robustness_summary.json").read_text(encoding="utf-8"))
panels = summary["panels"]

METHOD_STYLE = {
    "ContextResidualMIL": {"color": "#3C5488", "ls": "-", "marker": "o", "lw": 1.35, "zorder": 5},
    "m6Anet": {"color": "#E64B35", "ls": "--", "marker": "s", "lw": 1.1, "zorder": 4},
    "Wide MLP (parameter-matched)": {"color": "#B07AA1", "ls": (0, (4, 1.2, 1, 1.2)), "marker": "^", "lw": 1.1, "zorder": 3},
}
METHOD_ORDER = ["ContextResidualMIL", "m6Anet", "Wide MLP (parameter-matched)"]
PANEL_ORDER = ["read_subsampling", "gaussian_noise", "flank_dropout"]

fig, spec = new_figure("double", height_mm=118, caption_words=210)
gs = fig.add_gridspec(3, 3, height_ratios=[1.0, 1.0, 0.10], width_ratios=[1.0, 1.0, 1.0])
axes = {}
for row in range(2):
    for col in range(3):
        axes[(row, col)] = fig.add_subplot(gs[row, col])
ax_leg = fig.add_subplot(gs[2, :])
ax_leg.set_xticks([])
ax_leg.set_yticks([])

xlims = {
    "read_subsampling": (21.0, 4.0),
    "gaussian_noise": (-0.01, 0.21),
    "flank_dropout": (-0.025, 0.525),
}

for col, panel_name in enumerate(PANEL_ORDER):
    panel = panels[panel_name]
    x = np.asarray(panel["x"], dtype=float)
    for row, metric in enumerate(["pr_auc", "roc_auc"]):
        ax = axes[(row, col)]
        for method in METHOD_ORDER:
            st = METHOD_STYLE[method]
            m = panel["methods"][method]
            y = np.asarray(m[f"{metric}_mean"], dtype=float)
            yerr = np.asarray(m[f"{metric}_std"], dtype=float)
            ax.errorbar(
                x, y, yerr=yerr,
                color=st["color"], linestyle=st["ls"], linewidth=st["lw"],
                marker=st["marker"], markersize=3.6, markerfacecolor=st["color"],
                markeredgecolor="white", markeredgewidth=0.35,
                capsize=2.0, elinewidth=0.7, capthick=0.7,
                zorder=st["zorder"],
            )
        ax.set_xlim(*xlims[panel_name])
        ax.set_xticks(x)
        ax.set_xticklabels(panel["x_label"], fontsize=FS_TICK)
        if panel_name == "read_subsampling":
            ax.set_xlabel("Reads retained (out of 20)")
        elif panel_name == "gaussian_noise":
            ax.set_xlabel("Gaussian noise (σ, normalized units)")
        else:
            ax.set_xlabel("Independent flank dropout probability")
        if row == 0:
            ax.set_ylim(0.24, 0.56)
            ax.set_yticks([0.25, 0.35, 0.45, 0.55])
            if col == 0:
                ax.set_ylabel("PR AUC")
            else:
                ax.tick_params(axis="y", labelleft=False)
        else:
            ax.set_ylim(0.79, 0.95)
            ax.set_yticks([0.80, 0.85, 0.90, 0.95])
            if col == 0:
                ax.set_ylabel("ROC AUC")
            else:
                ax.tick_params(axis="y", labelleft=False)
        clean_axes(ax, grid_axis="y")
        ax.grid(True, linestyle="--", linewidth=0.35, alpha=0.22, zorder=0)
        ax.set_axisbelow(True)

# shared legend
handles = [
    Line2D([0], [0], color=METHOD_STYLE[m]["color"], lw=METHOD_STYLE[m]["lw"],
           ls=METHOD_STYLE[m]["ls"], marker=METHOD_STYLE[m]["marker"], markersize=3.6,
           markerfacecolor=METHOD_STYLE[m]["color"], markeredgecolor="white", markeredgewidth=0.35)
    for m in METHOD_ORDER
]
labels = ["ContextResidualMIL", "m6Anet", "Wide MLP (parameter-matched)"]
shared_legend(fig, handles=handles, labels=labels, ax=ax_leg, ncol=3)

fig.get_layout_engine().set(h_pad=0.05, w_pad=0.06, rect=(0.012, 0.0, 0.985, 0.975))
label_panels(fig, [axes[(0, 0)], axes[(0, 1)], axes[(0, 2)], axes[(1, 0)], axes[(1, 1)], axes[(1, 2)]], letters=["a", "b", "c", "d", "e", "f"])
fig.canvas.draw()
issues = audit_layout(fig)
print_report(issues)

set_outdir(OUT_DIR)
written = save_all("Figure_S1_robustness", fig=fig, spec=spec, dpi=300,
                   formats=("pdf", "svg", "png"), tight=False, audit=True)
print("WROTE", written)

src_dir = OUT_DIR / "source_data"
src_dir.mkdir(parents=True, exist_ok=True)
pd.read_csv(EXP / "robustness" / "robustness_metrics.csv").to_csv(src_dir / "Figure_S1_robustness.csv", index=False)
print("SAVED source data to", src_dir)
