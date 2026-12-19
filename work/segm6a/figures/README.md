# segm6a figures

This directory contains the reproducible scripts for the paper figures. Final exports are written to:

`C:\Users\86157\Desktop\NCU作业\论文\图片\{pdf,svg,png,source_data}`

Scripts:

- `fig2_main_performance.py` — Figure 2: ROC, PR and thresholded F1/MCC comparison.
- `fig3_ablation.py` — Figure 3: paired evaluation-seed delta and bootstrap CI for the ablation study.
- `fig4_coverage_calibration.py` — Figure 4: coverage-stratified ROC/PR, reliability diagram, Brier/ECE.
- `fig5_external_validation.py` — Figure 5: HepG2 zero-shot and in-domain pilot external validation.
- `figure1_architecture/` — Figure 1: model overview schematic (schematic-figure project; `figure/figure.js` plus `docs/`).

Common style: Figure 2–5 use the `nature-figure-production` style module and the `scipilot-figure-skill` visual QA; Figure 1 uses the `schematic-figure` engine. All figures use a consistent semantic palette (ContextResidualMIL deep blue, m6Anet orange-red, CNN teal, MLP lavender).
