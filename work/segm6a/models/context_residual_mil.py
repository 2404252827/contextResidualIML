from __future__ import annotations

import torch
import torch.nn as nn
import torch.nn.functional as F

from .baseline_fixed_window import noisy_or


def _sorted_summary(x: torch.Tensor) -> torch.Tensor:
    """Permutation-invariant order-statistic summary of a read bag.

    x: [B, R] read logits. Returns [B, 20] features:
    mean/std/max/min, 25/50/75% quantiles, top-k means, and exceedance rates.
    """
    s = torch.sort(x, dim=-1, descending=True).values
    b, r = s.shape
    mean = s.mean(dim=-1, keepdim=True)
    std = s.std(dim=-1, unbiased=False, keepdim=True).clamp_min(1e-4)
    top = torch.stack(
        [s[:, : min(k, r)].mean(dim=-1) for k in (1, 2, 3, 5, 10, r)],
        dim=-1,
    )
    q_positions = [0.25, 0.50, 0.75]
    quantiles = torch.stack(
        [s[:, min(int(round(q * (r - 1))), r - 1)] for q in q_positions], dim=-1
    )
    fracs = torch.stack(
        [
            (s > -2.0).float().mean(dim=-1),
            (s > -1.0).float().mean(dim=-1),
            (s > 0.0).float().mean(dim=-1),
            (s > 1.0).float().mean(dim=-1),
        ],
        dim=-1,
    )
    return torch.cat([mean, std, s[:, :1], s[:, -1:], quantiles, top, fracs], dim=-1)


class ContextResidualMILModel(nn.Module):
    """Context-aware residual MIL model for nanopore m6A detection.

    Components
    ----------
    1. An m6Anet-compatible read branch, frozen by default and optionally
       loaded from an official m6Anet checkpoint. It preserves the baseline
       read evidence and noisy-OR pooling.
    2. A trainable 3-position segmentation branch. Each read's left/centre/right
       positions are encoded jointly with motif embeddings; a softmax over the
       three positions produces interpretable segment weights and an auxiliary
       read/site logit.
    3. A permutation-equivariant read-context Transformer. Each read attends to
       the other reads in the same site bag, allowing outlier rejection and
       within-bag consistency modelling without assuming read order.
    4. Multi-pooling + motif-conditioned residual calibration. The final site
       logit is ``base_site_logit + delta`` where ``delta`` is initialized to
       zero, so training starts exactly at the frozen m6Anet baseline.
    5. Optional position-contrast features. When enabled, each read receives
       center-left, center-right, and left-right differences across the three
       current statistics, and their bag mean/std are appended to the site MLP.
    """

    def __init__(
        self,
        input_dim: int = 9,
        num_positions: int = 3,
        stats_dim: int = 3,
        kmer_vocab: int = 66,
        base_kmer_dim: int = 2,
        motif_dim: int = 8,
        hidden_dim: int = 96,
        dropout: float = 0.15,
        transformer_layers: int = 1,
        transformer_heads: int = 4,
        use_segmentation: bool = True,
        use_transformer: bool = True,
        use_contrast: bool = False,
        freeze_base: bool = True,
        residual_init_zero: bool = True,
    ) -> None:
        super().__init__()
        if input_dim != num_positions * stats_dim:
            raise ValueError("input_dim must equal num_positions * stats_dim")

        self.input_dim = input_dim
        self.num_positions = num_positions
        self.stats_dim = stats_dim
        self.kmer_vocab = kmer_vocab
        self.use_segmentation = use_segmentation
        self.use_transformer = use_transformer
        self.use_contrast = use_contrast
        self.contrast_dim = 9 if use_contrast else 0
        self.freeze_base = freeze_base
        self.hidden_dim = hidden_dim

        # Frozen m6Anet-compatible branch (checkpoint keys are mapped below).
        self.base_kmer_embedding = nn.Embedding(kmer_vocab, base_kmer_dim)
        self.base_features = nn.Sequential(
            nn.Linear(input_dim + num_positions * base_kmer_dim, 150),
            nn.BatchNorm1d(150),
            nn.ReLU(inplace=True),
            nn.Linear(150, 32),
            nn.ReLU(inplace=True),
        )
        self.base_head = nn.Linear(32, 1)
        if self.freeze_base:
            for parameter in list(self.base_kmer_embedding.parameters()) + list(self.base_features.parameters()) + list(self.base_head.parameters()):
                parameter.requires_grad_(False)

        # Trainable motif embeddings for the new branches.
        self.motif_embedding = nn.Embedding(kmer_vocab, motif_dim)

        if use_segmentation:
            self.position_encoder = nn.Sequential(
                nn.Linear(stats_dim + motif_dim, 32),
                nn.LayerNorm(32),
                nn.GELU(),
                nn.Linear(32, 32),
                nn.GELU(),
            )
            self.position_embedding = nn.Parameter(torch.zeros(1, num_positions, 32))
            self.position_score = nn.Linear(32, 1)
            self.segment_read_head = nn.Linear(32, 1)
        else:
            self.position_encoder = None
            self.position_embedding = None
            self.position_score = None
            self.segment_read_head = None

        # Context token input dimension:
        # normalized x (9) + relative x (9) + base hidden (32) + z0 (1) + z_rel (1)
        # + segment repr (32) + seg logit (1) + position weights (3)
        # + motif embedding flattened (24)
        ctx_in_dim = (9 + 9 + self.contrast_dim + 32 + 1 + 1 + (32 + 1 + 3 if use_segmentation else 0) + num_positions * motif_dim)
        self.ctx_proj = nn.Sequential(
            nn.Linear(ctx_in_dim, hidden_dim),
            nn.LayerNorm(hidden_dim),
            nn.GELU(),
            nn.Dropout(dropout),
        )
        if use_transformer:
            layer = nn.TransformerEncoderLayer(
                d_model=hidden_dim,
                nhead=transformer_heads,
                dim_feedforward=hidden_dim * 2,
                dropout=dropout,
                activation="gelu",
                batch_first=True,
                norm_first=True,
            )
            self.context_encoder = nn.TransformerEncoder(layer, num_layers=transformer_layers, enable_nested_tensor=False)
        else:
            self.context_encoder = None
        self.ctx_read_head = nn.Sequential(
            nn.LayerNorm(hidden_dim),
            nn.Linear(hidden_dim, hidden_dim // 2),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(hidden_dim // 2, 1),
        )
        self.ctx_read_scale = nn.Parameter(torch.tensor(1.0))

        # Gated attention pooling (ABMIL-style, interpretable read weights).
        self.attn_score = nn.Linear(hidden_dim, hidden_dim // 2)
        self.attn_gate = nn.Linear(hidden_dim, hidden_dim // 2)
        self.attn_norm = nn.LayerNorm(hidden_dim // 2)
        self.attn_out = nn.Linear(hidden_dim // 2, 1)

        # Summary features: bag repr + three sorted read-logit summaries
        # (32 each) + four pooling logits/probs + motif context (24).
        summary_dim = 17 * (3 if use_segmentation else 2)
        site_in_dim = hidden_dim + summary_dim + (4 if use_segmentation else 3) + 2 + 2 + num_positions * motif_dim + 2 * self.contrast_dim
        self.site_mlp = nn.Sequential(
            nn.Linear(site_in_dim, 128),
            nn.LayerNorm(128),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(128, 64),
            nn.GELU(),
            nn.Dropout(dropout * 0.5),
            nn.Linear(64, 1),
        )
        if residual_init_zero:
            nn.init.zeros_(self.site_mlp[-1].weight)
            nn.init.zeros_(self.site_mlp[-1].bias)

    def train(self, mode: bool = True):
        super().train(mode)
        if self.freeze_base:
            # Keep the frozen baseline branch (including BatchNorm statistics) in
            # evaluation mode while the new branches train.
            self.base_kmer_embedding.train(False)
            self.base_features.train(False)
            self.base_head.train(False)
        return self

    def _base_forward(self, features: torch.Tensor, kmer_ids: torch.Tensor):
        b, r, _ = features.shape
        kmer_emb = self.base_kmer_embedding(kmer_ids.long()).reshape(b, 1, -1).expand(b, r, -1)
        x = torch.cat([features, kmer_emb], dim=-1).reshape(b * r, -1)
        h = self.base_features(x).reshape(b, r, -1)
        z = self.base_head(h).squeeze(-1)
        return h, z

    def _segment_branch(
        self,
        x: torch.Tensor,
        kmer_ids: torch.Tensor,
        motif_emb: torch.Tensor,
    ):
        b, r, _ = x.shape
        pos_x = x.reshape(b, r, self.num_positions, self.stats_dim)
        pos_k = motif_emb.unsqueeze(1).expand(-1, r, -1, -1)
        pos_in = torch.cat([pos_x, pos_k], dim=-1)
        pos_h = self.position_encoder(pos_in.reshape(-1, self.num_positions, self.stats_dim + motif_emb.shape[-1]))
        pos_h = pos_h + self.position_embedding
        pos_scores = self.position_score(pos_h).squeeze(-1)  # [B*R, P]
        pos_weights = torch.softmax(pos_scores, dim=-1).reshape(b, r, self.num_positions)
        pos_h_flat = pos_h.reshape(b, r, self.num_positions, -1)
        seg_repr = (pos_h_flat * pos_weights.unsqueeze(-1)).sum(dim=2)
        seg_logit = self.segment_read_head(seg_repr).squeeze(-1)
        return seg_repr, seg_logit, pos_weights

    def forward(self, features: torch.Tensor, kmer_ids: torch.Tensor) -> dict:
        b, r, _ = features.shape
        if kmer_ids.ndim == 2:
            kmer_ids = kmer_ids.unsqueeze(1).expand(-1, r, -1)
        elif kmer_ids.ndim == 3 and kmer_ids.shape[1] == r:
            pass
        else:
            raise ValueError("kmer_ids must be [B,3] or [B,R,3]")

        # The base branch sees the exact normalized features used by m6Anet.
        base_h, base_read_logit = self._base_forward(features, kmer_ids[:, 0])
        base_read_probs = torch.sigmoid(base_read_logit)
        base_site_probs, base_site_logit = noisy_or(base_read_probs)

        # Context branches use normalized features and richer motifs.
        x = features
        motif_emb = self.motif_embedding(kmer_ids[:, 0].long())  # [B,P,motif_dim]
        motif_flat = motif_emb.reshape(b, 1, -1).expand(b, r, -1)

        if self.use_segmentation:
            seg_repr, seg_read_logit, pos_weights = self._segment_branch(x, kmer_ids[:, 0], motif_emb)
            seg_probs = torch.sigmoid(seg_read_logit)
            seg_site_probs, seg_site_logit = noisy_or(seg_probs)
        else:
            seg_repr = None
            seg_read_logit = None
            pos_weights = None
            seg_site_probs, seg_site_logit = base_site_probs, base_site_logit

        bag_mean = x.mean(dim=1, keepdim=True)
        bag_std = x.std(dim=1, unbiased=False, keepdim=True).clamp_min(1e-3)
        x_rel = (x - bag_mean) / bag_std
        z_mean = base_read_logit.mean(dim=1, keepdim=True)
        z_std = base_read_logit.std(dim=1, unbiased=False, keepdim=True).clamp_min(1e-3)
        z_rel = (base_read_logit - z_mean) / z_std

        contrast = None
        if self.use_contrast:
            left = x[..., 0:3]
            center = x[..., 3:6]
            right = x[..., 6:9]
            contrast = torch.cat([center - left, center - right, left - right], dim=-1)

        token_parts = [
            x,
            x_rel,
        ]
        if self.use_contrast:
            token_parts.append(contrast)
        token_parts.extend([
            base_h,
            base_read_logit.unsqueeze(-1),
            z_rel.unsqueeze(-1),
        ])
        if self.use_segmentation:
            token_parts.extend([seg_repr, seg_read_logit.unsqueeze(-1), pos_weights])
        token_parts.append(motif_flat)
        token_in = torch.cat(token_parts, dim=-1)
        tokens = self.ctx_proj(token_in)
        if self.context_encoder is not None:
            tokens = self.context_encoder(tokens)

        ctx_delta = self.ctx_read_head(tokens).squeeze(-1)
        ctx_read_logit = base_read_logit + self.ctx_read_scale * ctx_delta
        ctx_read_probs = torch.sigmoid(ctx_read_logit)
        ctx_site_probs, ctx_site_logit = noisy_or(ctx_read_probs)

        gate = torch.sigmoid(self.attn_gate(tokens))
        score = self.attn_norm(self.attn_score(tokens)) * gate
        attn_weights = torch.softmax(self.attn_out(score).squeeze(-1), dim=-1)
        bag_repr = (tokens * attn_weights.unsqueeze(-1)).sum(dim=1)
        attn_site_logit = self.attn_out(torch.tanh(self.attn_norm(self.attn_score(bag_repr)))).squeeze(-1)

        z0_summary = _sorted_summary(base_read_logit)
        ctx_summary = _sorted_summary(ctx_read_logit)
        site_parts = [bag_repr, z0_summary, ctx_summary]
        if self.use_segmentation:
            site_parts.append(_sorted_summary(seg_read_logit))
        if self.use_contrast:
            site_parts.append(contrast.mean(dim=1))
            site_parts.append(contrast.std(dim=1, unbiased=False).clamp_min(1e-4))
        site_parts.extend([
            base_site_logit.unsqueeze(-1),
            ctx_site_logit.unsqueeze(-1),
            attn_site_logit.unsqueeze(-1),
        ])
        if self.use_segmentation:
            site_parts.append(seg_site_logit.unsqueeze(-1))
        site_parts.extend([
            base_site_probs.unsqueeze(-1),
            ctx_site_probs.unsqueeze(-1),
            z_mean,
            z_std,
            motif_emb.reshape(b, -1),
        ])
        site_features = torch.cat(site_parts, dim=-1)
        delta = self.site_mlp(site_features).squeeze(-1)
        final_site_logit = base_site_logit + delta
        final_site_probs = torch.sigmoid(final_site_logit)

        return {
            "site_logits": final_site_logit,
            "site_probs": final_site_probs,
            "delta": delta,
            "base_site_logits": base_site_logit,
            "base_site_probs": base_site_probs,
            "ctx_site_logits": ctx_site_logit,
            "ctx_site_probs": ctx_site_probs,
            "attn_site_logits": attn_site_logit,
            "seg_site_logits": seg_site_logit,
            "seg_site_probs": seg_site_probs,
            "base_read_logits": base_read_logit,
            "ctx_read_logits": ctx_read_logit,
            "seg_read_logits": seg_read_logit if seg_read_logit is not None else base_read_logit,
            "attn_weights": attn_weights,
            "position_weights": pos_weights if pos_weights is not None else torch.full((b, r, self.num_positions), 1.0 / self.num_positions, device=features.device, dtype=features.dtype),
        }


def load_m6anet_into_context_model(
    model: ContextResidualMILModel,
    checkpoint_path: str,
    map_location: str | torch.device = "cpu",
) -> ContextResidualMILModel:
    state = torch.load(checkpoint_path, map_location=map_location, weights_only=False)
    if isinstance(state, dict) and "model_state" in state:
        state = state["model_state"]

    mapping = {
        "base_kmer_embedding.weight": "read_level_encoder.1.embedding_layer.weight",
        "base_features.0.weight": "read_level_encoder.3.layers.0.weight",
        "base_features.0.bias": "read_level_encoder.3.layers.0.bias",
        "base_features.1.weight": "read_level_encoder.3.layers.1.weight",
        "base_features.1.bias": "read_level_encoder.3.layers.1.bias",
        "base_features.1.running_mean": "read_level_encoder.3.layers.1.running_mean",
        "base_features.1.running_var": "read_level_encoder.3.layers.1.running_var",
        "base_features.1.num_batches_tracked": "read_level_encoder.3.layers.1.num_batches_tracked",
        "base_features.3.weight": "read_level_encoder.4.layers.0.weight",
        "base_features.3.bias": "read_level_encoder.4.layers.0.bias",
        "base_head.weight": "pooling_filter.probability_layer.0.weight",
        "base_head.bias": "pooling_filter.probability_layer.0.bias",
    }
    own = model.state_dict()
    for dst, src in mapping.items():
        if dst not in own:
            raise KeyError(f"Missing destination parameter: {dst}")
        if src not in state:
            raise KeyError(f"Missing source parameter in checkpoint: {src}")
        own[dst].copy_(state[src])
    model.load_state_dict(own)
    return model
