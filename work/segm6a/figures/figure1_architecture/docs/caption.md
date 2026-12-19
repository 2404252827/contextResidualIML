# Suggested caption

**Figure 1 | Overview of ContextResidualMIL.** A site bag of 20 direct-RNA reads (9 normalized features per read) is encoded by an m6Anet-compatible read branch and a motif-aware three-position soft-segmentation branch. Both representations feed a permutation-equivariant read-context Transformer; attention pooling and multi-statistic read summaries are combined with the base site logit in a residual calibration MLP. The final site logit is the base noisy-OR logit plus a residual Δ, so the model can refine but not discard the m6Anet-compatible evidence.
