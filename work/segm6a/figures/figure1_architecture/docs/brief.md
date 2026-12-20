# Brief

A single-panel overview of ContextResidualMIL: a site bag of 20 reads enters an m6Anet-compatible read branch, a motif-aware 3-position soft-segmentation branch, and a 9-dimensional position-contrast branch. All three feed a permutation-equivariant read-context Transformer. The base site logit (noisy-OR) bypasses to the output; attention pooling, multi-statistic read summaries, the segmentation summary and the position-contrast bag mean/std feed a residual calibration MLP whose Δ is added to the base site logit.

# Spec

Skeleton: left-to-right pipeline with three input branches and two bypasses (base site logit, branch summaries to the residual calibration MLP).
Hero: none, the figure is a block diagram of the model architecture.
Canvas: 180 × 116 mm.
Relations: input -> base branch, segmentation branch and position-contrast branch; base branch -> read-context Transformer; segmentation branch -> read-context Transformer; position-contrast branch -> read-context Transformer and residual calibration MLP; base branch -> base site logit -> output; segmentation branch -> segmentation summary -> residual calibration MLP; Transformer -> attention pooling and residual calibration MLP; attention pooling -> residual calibration MLP; residual calibration MLP -> Δ -> output.
