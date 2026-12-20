# Facts

Source: `work/segm6a/models/context_residual_mil.py`, `work/segm6a/configs/context_residual_final.yaml`, `work/segm6a/final_model_manifest.json`.

## Input and feature branches

- "Site bag20 reads × 9 features": each site is a bag of up to 20 direct-RNA reads (`max_reads: 20`); each read has 9 normalized features (`input_dim = 9`, three positions × three statistics).
- "m6Anet-compatibleread branch (MLP)": read-level MLP that mirrors the m6Anet read encoder (linear 150 → 32 → read logit) and feeds noisy-OR site pooling.
- "Motif + 3-positionsoft segmentation": motif-conditioned softmax over the left, center and right positions, producing position weights, a segment representation and a segmentation read logit.
- "Position contrast (9)": per-read 9-dimensional contrast vector computed from the three current statistics.
- "center−left · center−right · left−right": the three contrast groups; each contains center − left, center − right and left − right for the three statistics.

## Context and calibration

- "Read-contextTransformer": one Transformer encoder layer (4 heads, hidden dimension 96) over the read tokens in a site bag; permutation-equivariant across reads.
- "Attention pooling +multi-statistic summary": gated attention pooling over context tokens plus sorted read-logit summaries (mean, std, quantiles, top-k means and exceedance rates).
- "Residual calibration MLPΔ = f(site features)": site-level MLP that outputs the residual Δ from the attention-pooled read representation, sorted summaries, motif context, contrast bag mean/std and branch logits.
- "Siteprobabilityσ(base + Δ)": final site probability is sigmoid(base noisy-OR site logit + Δ).
- "base site logit (noisy-OR)": bypass of the m6Anet-compatible read branch to a noisy-OR site logit, which is added to Δ.
- "segmentation summary": segmentation-branch summary passed to the residual calibration MLP.
- "contrast summary (bag mean/std)": bag mean and standard deviation of the 9-dimensional position-contrast vector, passed to the residual calibration MLP.
- "permutation-equivariant": the read-context Transformer operates on a set of reads without using read order.

## Caption facts

- Consistency regularization (`consistency_weight: 0.05`) is an auxiliary training term and is not part of the inference path shown in this schematic.
- The model is trained end-to-end from random initialization in the final configuration (`m6anet_checkpoint: null`, `freeze_base: false`); the base branch is m6Anet-compatible by architecture, not a loaded pretrained checkpoint.
