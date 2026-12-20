# segm6a figures

This directory contains the reproducible scripts for the paper figures. Final exports are written to:

`C:\Users\86157\Desktop\NCU作业\论文\图片\{pdf,svg,png,source_data}`

Scripts:

- `fig2_main_performance.py` — Figure 2: ROC, PR and thresholded F1/MCC comparison against m6Anet, fixed-window MLP/CNN baselines, and the parameter-matched wide MLP baseline.
- `fig3_ablation.py` — Figure 3: paired evaluation-seed delta and paired-bootstrap CI for the final component ablation study.
- `fig4_coverage_calibration.py` — Figure 4: coverage-stratified ROC/PR for ContextResidualMIL versus m6Anet, plus reliability diagrams and Brier/ECE for all five methods.
- `fig5_external_validation.py` — Figure 5: HepG2 systematic generalization analysis (full matched zero-shot, 5-seed zero-shot and 5-seed in-domain pilot).
- `figure1_architecture/` — Figure 1: model overview schematic, including the 9-dimensional position-contrast branch (schematic-figure project; `figure/figure.js` plus `docs/`).
- `figS1_robustness.py` — Supplementary Figure S1: inference-time robustness to read subsampling, Gaussian feature noise and flank dropout.

Common style: Figure 2–5 and Supplementary Figure S1 use the `nature-figure-production` style module and the `scipilot-figure-skill` visual QA; Figure 1 uses the `schematic-figure` engine. All figures use a consistent semantic palette (ContextResidualMIL deep blue, m6Anet orange-red, fixed-window CNN teal, fixed-window MLP lavender, wide MLP muted purple).

All figures read the frozen final artifacts under `work/segm6a/experiments/final_model`, `final_ablation`, `final_analysis`, `external_validation`, `hepg2_pilot`, and `robustness`; no versioned v1/v2 paths are used.
