from pathlib import Path
import json, sys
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
SKILL_ASSETS = Path(r"C:\Users\86157\.codex\skills\nature-figure-production\assets")
SCIPILOT_SCRIPTS = Path(r"C:\Users\86157\.codex\skills\scipilot-figure-skill\scripts")
sys.path.insert(0, str(SKILL_ASSETS))
sys.path.insert(0, str(SCIPILOT_SCRIPTS))
from nature_style import new_figure, clean_axes, label_panels, shared_legend, save_all, set_outdir, FS_TICK
from visual_qa import audit_layout, print_report

stats = json.loads((EXP / "final_analysis" / "paper_statistics.json").read_text(encoding="utf-8"))
ext = json.loads((EXP / "external_validation" / "hepg2_gse121942_control_matched.json").read_text(encoding="utf-8"))
gen = json.loads((EXP / "hepg2_pilot" / "generalization_analysis.json").read_text(encoding="utf-8"))

final_color = "#3C5488"
m6_color = "#E64B35"

def summarize_curves(y, p):
    y = np.asarray(y, dtype=int)
    p = np.asarray(p, dtype=float)
    fpr, tpr, _ = roc_curve(y, p)
    prec, rec, _ = precision_recall_curve(y, p)
    return {
        "y": y, "p": p, "fpr": fpr, "tpr": tpr,
        "rec": rec[::-1], "prec": prec[::-1],
        "auroc": float(roc_auc_score(y, p)), "ap": float(average_precision_score(y, p)),
        "n": int(len(y)), "pos": int(y.sum()),
    }


def load_curves(path, final_key="final_ensemble_probs", m6_key="m6anet_probs"):
    z = np.load(path)
    return {
        "final": summarize_curves(z["y_true"], z[final_key]),
        "m6anet": summarize_curves(z["y_true"], z[m6_key]),
    }

full = load_curves(EXP / "external_validation" / "hepg2_gse121942_control_matched.npz")
gen_npz = np.load(EXP / "hepg2_pilot" / "generalization_analysis.npz")
pz = {
    "final": summarize_curves(gen_npz["zero_shot_y"], gen_npz["zero_shot_context"]),
    "m6anet": summarize_curves(gen_npz["zero_shot_y"], gen_npz["zero_shot_m6anet"]),
}
pm = {
    "final": summarize_curves(gen_npz["in_domain_y"], gen_npz["in_domain_context"]),
    "m6anet": summarize_curves(gen_npz["in_domain_y"], gen_npz["in_domain_m6anet"]),
}

# summary values for bars
def get_pair(d, final_key, m6_key):
    return (float(d[final_key]["mean"]), float(d[final_key]["std"]),
            float(d[m6_key]["mean"]), float(d[m6_key]["std"]))

internal_roc = (
    float(stats["main_table"]["context_residual_final"]["ensemble_roc"]),
    float(stats["main_table"]["context_residual_final"]["ensemble_roc_std"]),
    float(stats["main_table"]["m6anet"]["ensemble_roc"]),
    float(stats["main_table"]["m6anet"]["ensemble_roc_std"]),
)
internal_pr = (
    float(stats["main_table"]["context_residual_final"]["ensemble_pr"]),
    float(stats["main_table"]["context_residual_final"]["ensemble_pr_std"]),
    float(stats["main_table"]["m6anet"]["ensemble_pr"]),
    float(stats["main_table"]["m6anet"]["ensemble_pr_std"]),
)
settings = [
    {"label": "HCT116\ninternal", "roc": internal_roc, "pr": internal_pr},
    {"label": "HepG2 full\nzero-shot", "roc": get_pair(ext["summary"]["matched"], "final_ensemble_roc", "m6anet_roc"),
     "pr": get_pair(ext["summary"]["matched"], "final_ensemble_pr", "m6anet_pr")},
    {"label": "HepG2 5-seed\nzero-shot",
     "roc": (gen["zero_shot"]["context_residual"]["roc_auc"]["mean"], gen["zero_shot"]["context_residual"]["roc_auc"]["std"],
             gen["zero_shot"]["m6anet"]["roc_auc"]["mean"], gen["zero_shot"]["m6anet"]["roc_auc"]["std"]),
     "pr": (gen["zero_shot"]["context_residual"]["pr_auc"]["mean"], gen["zero_shot"]["context_residual"]["pr_auc"]["std"],
            gen["zero_shot"]["m6anet"]["pr_auc"]["mean"], gen["zero_shot"]["m6anet"]["pr_auc"]["std"])},
    {"label": "HepG2 5-seed\nin-domain",
     "roc": (gen["in_domain"]["context_residual"]["roc_auc"]["mean"], gen["in_domain"]["context_residual"]["roc_auc"]["std"],
             gen["in_domain"]["m6anet"]["roc_auc"]["mean"], gen["in_domain"]["m6anet"]["roc_auc"]["std"]),
     "pr": (gen["in_domain"]["context_residual"]["pr_auc"]["mean"], gen["in_domain"]["context_residual"]["pr_auc"]["std"],
            gen["in_domain"]["m6anet"]["pr_auc"]["mean"], gen["in_domain"]["m6anet"]["pr_auc"]["std"])},
]

fig, spec = new_figure("double", height_mm=148, caption_words=220)
gs = fig.add_gridspec(3, 2, height_ratios=[1.0, 1.0, 0.07], width_ratios=[1.0, 1.0])
ax_a = fig.add_subplot(gs[0, 0])
ax_b = fig.add_subplot(gs[0, 1])
ax_c = fig.add_subplot(gs[1, 0])
ax_d = fig.add_subplot(gs[1, 1])
ax_leg = fig.add_subplot(gs[2, :])
ax_leg.set_xticks([])
ax_leg.set_yticks([])

def style_roc(ax):
    ax.plot([0, 1], [0, 1], color="#9A9A9A", lw=0.65, ls="--", zorder=1)
    ax.set_xlim(-0.01, 1.01)
    ax.set_ylim(-0.01, 1.01)
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1.0])
    ax.set_yticks([0, 0.25, 0.5, 0.75, 1.0])
    ax.set_xlabel("False positive rate")
    ax.set_ylabel("True positive rate")
    clean_axes(ax, grid_axis=None)
    ax.grid(True, linestyle="--", linewidth=0.35, alpha=0.22, zorder=0)
    ax.set_axisbelow(True)

# panel a: full external matched set, zero-shot
style_roc(ax_a)
ax_a.plot(full["final"]["fpr"], full["final"]["tpr"], color=final_color, ls="--", lw=1.1, zorder=4)
ax_a.plot(full["m6anet"]["fpr"], full["m6anet"]["tpr"], color=m6_color, ls="--", lw=1.0, zorder=3)
ax_a.text(0.02, 0.96, "HepG2 external matched set\n4,116 sites; 686 positives", transform=ax_a.transAxes,
          fontsize=6.0, color="#666666", ha="left", va="top")
# inset AUROC / AP table (seed-42 curves)
x0, x1 = 0.60, 0.97
yt = 0.36
ax_a.text(x0, yt, "AUROC", transform=ax_a.transAxes, fontsize=6.0, fontweight="bold", color="#333333", ha="left", va="top")
ax_a.text(x1, yt, "AP", transform=ax_a.transAxes, fontsize=6.0, fontweight="bold", color="#333333", ha="right", va="top")
for i, (label, key, color) in enumerate([("ContextResidualMIL", "final", final_color), ("m6Anet", "m6anet", m6_color)]):
    y = yt - 0.09 - 0.075 * i
    ax_a.text(x0, y, label, transform=ax_a.transAxes, fontsize=6.0, color=color, ha="left", va="center")
    ax_a.text(x0 + 0.25, y, f"{full[key]['auroc']:.3f}", transform=ax_a.transAxes, fontsize=6.0, color="#333333", ha="right", va="center")
    ax_a.text(x1, y, f"{full[key]['ap']:.3f}", transform=ax_a.transAxes, fontsize=6.0, color="#333333", ha="right", va="center")

# panel b: HepG2 pilot, zero-shot vs in-domain
style_roc(ax_b)
curves_b = [
    (pz["final"], final_color, "--", 1.0, 3),
    (pz["m6anet"], m6_color, "--", 0.9, 2),
    (pm["final"], final_color, "-", 1.4, 5),
    (pm["m6anet"], m6_color, "-", 1.15, 4),
]
for c, color, ls, lw, zord in curves_b:
    ax_b.plot(c["fpr"], c["tpr"], color=color, ls=ls, lw=lw, zorder=zord)
ax_b.text(0.02, 0.96, "HepG2 5-seed pilot\n618 sites; 103 positives", transform=ax_b.transAxes,
          fontsize=6.0, color="#666666", ha="left", va="top")

# panels c/d: AUROC and AP across settings
def summary_panel(ax, key, ylim, yticks, ylabel):
    x = np.arange(len(settings))
    w = 0.31
    final_vals = [s[key][0] for s in settings]
    final_err = [s[key][1] for s in settings]
    m6_vals = [s[key][2] for s in settings]
    m6_err = [s[key][3] for s in settings]
    ax.bar(x - w / 2, final_vals, width=w, color=final_color, edgecolor="white", linewidth=0.3,
           yerr=final_err, capsize=2.0, error_kw=dict(ecolor="#333333", elinewidth=0.7, capthick=0.7),
           zorder=3)
    ax.bar(x + w / 2, m6_vals, width=w, color=m6_color, edgecolor="white", linewidth=0.3,
           yerr=m6_err, capsize=2.0, error_kw=dict(ecolor="#333333", elinewidth=0.7, capthick=0.7),
           zorder=3)
    ax.set_xlim(-0.55, len(settings) - 0.45)
    ax.set_xticks(x)
    ax.set_xticklabels([s["label"] for s in settings], fontsize=6.5)
    ax.set_ylim(0, ylim)
    ax.set_yticks(yticks)
    ax.set_ylabel(ylabel)
    clean_axes(ax, grid_axis="y")

summary_panel(ax_c, "roc", 1.0, [0, 0.2, 0.4, 0.6, 0.8, 1.0], "ROC AUC")
summary_panel(ax_d, "pr", 0.62, [0, 0.2, 0.4, 0.6], "PR AUC")

# compound legend: color = method, line style = setting
handles = [
    Line2D([0], [0], color=final_color, lw=1.3, ls="-"),
    Line2D([0], [0], color=m6_color, lw=1.2, ls="-"),
    Line2D([0], [0], color="#7A7A7A", lw=1.0, ls="--"),
    Line2D([0], [0], color="#7A7A7A", lw=1.0, ls="-"),
]
labels = ["ContextResidualMIL", "m6Anet", "Zero-shot", "In-domain"]
shared_legend(fig, handles=handles, labels=labels, ax=ax_leg, ncol=4)

fig.get_layout_engine().set(h_pad=0.04, w_pad=0.075, rect=(0.012, 0.0, 0.985, 0.97))
label_panels(fig, [ax_a, ax_b, ax_c, ax_d], letters=["a", "b", "c", "d"])
fig.canvas.draw()
issues = audit_layout(fig)
print_report(issues)

set_outdir(OUT_DIR)
written = save_all("Figure_5_external_validation", fig=fig, spec=spec, dpi=300,
                   formats=("pdf", "svg", "png"), tight=False, audit=True)
print("WROTE", written)

# source data
src_dir = OUT_DIR / "source_data"
src_dir.mkdir(parents=True, exist_ok=True)
rows = []
for s in settings:
    rows.append({
        "setting": s["label"].replace("\n", " "),
        "final_roc_mean": s["roc"][0], "final_roc_sd": s["roc"][1],
        "m6anet_roc_mean": s["roc"][2], "m6anet_roc_sd": s["roc"][3],
        "final_pr_mean": s["pr"][0], "final_pr_sd": s["pr"][1],
        "m6anet_pr_mean": s["pr"][2], "m6anet_pr_sd": s["pr"][3],
    })
pd.DataFrame(rows).to_csv(src_dir / "Figure_5_external_validation_summary.csv", index=False)
curve_rows = []
for setting, data in [("hepg2_external_full", full), ("hepg2_pilot_zeroshot", pz), ("hepg2_pilot_indomain", pm)]:
    for method in ["final", "m6anet"]:
        curve_rows.append({
            "setting": setting, "method": method, "n_sites": data[method]["n"], "n_positive": data[method]["pos"],
            "auroc_seed42": data[method]["auroc"], "ap_seed42": data[method]["ap"],
        })
pd.DataFrame(curve_rows).to_csv(src_dir / "Figure_5_external_validation_curves.csv", index=False)
print("SAVED source data")
