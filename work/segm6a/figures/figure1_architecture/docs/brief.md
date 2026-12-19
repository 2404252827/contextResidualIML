# Brief

A single-panel overview of ContextResidualMIL: a site bag of 20 reads enters an m6Anet-compatible read branch and a motif-aware 3-position segmentation branch; both feed a read-context Transformer, whose outputs support attention pooling and a residual calibration MLP. The base site logit (noisy-OR) and the residual Δ are combined to produce the final site probability.

# Spec

Skeleton: left-to-right pipeline with two input branches and two bypasses (base site logit, segmentation summary).
Hero: none, the figure is a block diagram of the model architecture.
Canvas: 180 × 100 mm.
Relations: input -> base branch and segmentation branch; both branches -> read-context Transformer; base branch -> base site logit -> output; segmentation branch -> segmentation summary -> residual MLP; Transformer -> attention pooling and residual MLP; attention pooling -> residual MLP; residual MLP -> Δ -> output.
