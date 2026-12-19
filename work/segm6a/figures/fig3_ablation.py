from pathlib import Path
import json, sys
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

PROJECT = Path(r"D:\Program_projects\m6Anet")
EXP = PROJECT / "work" / "segm6a" / "experiments"
OUT_DIR = Path(r"C:\Users\86157\Desktop\NCU作业\论文\图片")
SKILL_ASSETS = Path(r"C:\Users\86157\.codex\skills\nature-figure-production\assets")
SCIPILOT_SCRIPTS = Path(r"C:\Users\86157\.codex\skills\scipilot-figure-skill\scripts")
sys.path.insert(0, str(SKILL_ASSETS))
sys.path.insert(0, str(SCIPILOT_SCRIPTS))
from nature_style import new_figure, clean_axes, label_panels, save_all, set_outdir, FS_TICK
from visual_qa import audit_layout, print_report

summary = json.loads((EXP / "final_ablation" / "summary.json").read_text(encoding="utf-8"))
variants = [
    ("without_segmentation", "w/o segmentation"),
    ("without_transformer", "w/o Transformer"),
    ("without_consistency", "w/o consistency"),
]

# per-evaluation-seed paired ensemble PR AUC deltas (variant - full)
ens = {}
for name in ["context_residual_final"] + [v[0] for v in variants]:
    ensemble_path = (EXP / "final_model" / "ensemble_context_residual_final.json") if name == "context_residual_final" else (EXP / "final_ablation" / f"ensemble_{name}.json")
    j = json.loads(ensemble_path.read_text(encoding="utf-8"))
    ens[name] = {int(r["view_seed"]): float(r["ensemble"]["pr_auc"]) for r in j["per_seed"]}

seed_deltas = {}
bootstrap = {}
for key, label in variants:
    seeds = sorted(ens["context_residual_final"].keys())
    seed_deltas[key] = np.array([ens[key][s] - ens["context_residual_final"][s] for s in seeds]) * 100.0
    b = summary["comparisons"][key]["bootstrap_vs_main"]["delta_pr_auc"]
    bootstrap[key] = (float(b["mean"]) * 100.0, float(b["ci95_low"]) * 100.0, float(b["ci95_high"]) * 100.0)

fig, spec = new_figure("double", height_mm=82, caption_words=150)
gs = fig.add_gridspec(1, 2, width_ratios=[1.0, 1.0])
ax_a = fig.add_subplot(gs[0, 0])
ax_b = fig.add_subplot(gs[0, 1])

ys = np.arange(len(variants))
blue = "#3C5488"
ink = "#333333"

for ax in (ax_a, ax_b):
    ax.axvline(0.0, color="#8A8A8A", lw=0.7, ls="--", zorder=0)
    ax.set_xlim(-1.85, 0.25)
    ax.set_xticks([-1.5, -1.0, -0.5, 0.0])
    ax.set_ylim(-0.55, len(variants) - 0.45)
    ax.invert_yaxis()
    clean_axes(ax, grid_axis="x")

# panel a: paired evaluation-seed deltas
offsets = np.array([-0.12, 0.0, 0.12])
for i, (key, label) in enumerate(variants):
    vals = seed_deltas[key]
    ax_a.scatter(vals, np.full_like(vals, i) + offsets[:len(vals)], s=13, color=blue, alpha=0.9,
                 edgecolors="white", linewidths=0.35, zorder=4)
    ax_a.plot([vals.mean(), vals.mean()], [i - 0.24, i + 0.24], color=ink, lw=0.9, zorder=5)
ax_a.set_yticks(ys)
ax_a.set_yticklabels([v[1] for v in variants])
ax_a.set_xlabel(r"Δ PR AUC (percentage points)")
ax_a.text(0.02, 0.96, "Paired evaluation seeds (n = 3)", transform=ax_a.transAxes,
          fontsize=6.0, color="#666666", ha="left", va="top")

# panel b: paired bootstrap 95% CI
for i, (key, label) in enumerate(variants):
    mean, lo, hi = bootstrap[key]
    ax_b.errorbar(mean, i, xerr=[[mean - lo], [hi - mean]], fmt="o", color=blue,
                  ecolor=blue, elinewidth=0.8, capsize=2.0, capthick=0.8,
                  markersize=4.2, markerfacecolor=blue, markeredgecolor="white",
                  markeredgewidth=0.35, zorder=4)
ax_b.set_yticks(ys)
ax_b.set_yticklabels([])
ax_b.tick_params(axis="y", left=False, labelleft=False)
ax_b.set_xlabel(r"Δ PR AUC (percentage points)")
ax_b.text(0.02, 0.96, "Paired bootstrap (1,000 resamples)", transform=ax_b.transAxes,
          fontsize=6.0, color="#666666", ha="left", va="top")

fig.get_layout_engine().set(h_pad=0.04, w_pad=0.07, rect=(0.012, 0.06, 0.985, 0.965))
label_panels(fig, [ax_a, ax_b], letters=["a", "b"])
fig.canvas.draw()
issues = audit_layout(fig)
print_report(issues)

set_outdir(OUT_DIR)
written = save_all("Figure_3_ablation", fig=fig, spec=spec, dpi=300,
                   formats=("pdf", "svg", "png"), tight=False, audit=True)
print("WROTE", written)

# source data
src_dir = OUT_DIR / "source_data"
src_dir.mkdir(parents=True, exist_ok=True)
rows = []
for key, label in variants:
    for s, d in zip(sorted(ens["context_residual_final"].keys()), seed_deltas[key]):
        rows.append({"variant": key, "label": label, "view_seed": s, "delta_pr_auc_seed": d / 100.0})
    mean, lo, hi = bootstrap[key]
    rows.append({"variant": key, "label": label, "view_seed": "bootstrap", "delta_pr_auc_mean": mean / 100.0,
                 "ci95_low": lo / 100.0, "ci95_high": hi / 100.0})
pd.DataFrame(rows).to_csv(src_dir / "Figure_3_ablation.csv", index=False)
print("SAVED source data")
