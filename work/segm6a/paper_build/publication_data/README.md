# Publication data

This directory contains the derived data needed to audit the frozen results reported in the manuscripts and figures without shipping large model checkpoints or intermediate caches.

## `figure_source_data/`

Numeric source data for Figures 2–5 and Supplementary Figure S1:

- `Figure_2_main_performance_metrics.csv`
- `Figure_2_main_performance_predictions.csv`
- `Figure_3_ablation.csv`
- `Figure_4_coverage_calibration_bins.csv`
- `Figure_4_coverage_calibration_coverage.csv`
- `Figure_4_coverage_calibration_summary.csv`
- `Figure_5_external_validation_curves.csv`
- `Figure_5_external_validation_summary.csv`
- `Figure_S1_robustness.csv`

## `summary_results/`

Frozen summary artifacts used by the manuscript builders and numerical checks:

- `paper_statistics.json` — main five-seed results, ablation summaries, coverage/calibration statistics, and source values used by `check_english_docx.py` and `check_chinese_docx.py`.
- `ablation_summary.json` — paired bootstrap comparisons for the single-factor ablation.
- `hepg2_generalization_analysis.json` — zero-shot and in-domain HepG2 pilot summaries.
- `hepg2_external_validation.json` — matched HepG2 external-validation summary.
- `robustness_summary.json` and `robustness_metrics.csv` — inference-time perturbation summaries.

Model checkpoints and full intermediate caches are intentionally excluded from Git. Their availability is described in the manuscript's data-availability statement.
