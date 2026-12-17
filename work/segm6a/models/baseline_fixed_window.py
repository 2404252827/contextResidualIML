import torch
import torch.nn as nn


def noisy_or(read_probs: torch.Tensor):
    """Stable noisy-OR aggregation in log space.

    If p_i is the probability that read i is modified, the site is modified
    with probability 1 - prod(1 - p_i).
    """
    p = read_probs.clamp(1e-6, 1.0 - 1e-6)
    log_no_mod = torch.log1p(-p).sum(dim=1)
    site_probs = -torch.expm1(log_no_mod)
    site_logits = torch.log(-torch.expm1(log_no_mod)) - log_no_mod
    return site_probs, site_logits


class _ReadMLP(nn.Module):
    def __init__(self, input_dim: int = 9, hidden_dim: int = 64, dropout: float = 0.2):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(input_dim, hidden_dim), nn.ReLU(inplace=True), nn.Dropout(dropout),
            nn.Linear(hidden_dim, hidden_dim // 2), nn.ReLU(inplace=True), nn.Dropout(dropout),
            nn.Linear(hidden_dim // 2, 1),
        )

    def forward(self, features: torch.Tensor) -> torch.Tensor:
        return self.net(features).squeeze(-1)


class _ReadCNN(nn.Module):
    def __init__(self, hidden_dim: int = 64, dropout: float = 0.2):
        super().__init__()
        self.net = nn.Sequential(
            nn.Conv1d(1, hidden_dim // 2, kernel_size=3, padding=1), nn.BatchNorm1d(hidden_dim // 2), nn.ReLU(inplace=True),
            nn.Conv1d(hidden_dim // 2, hidden_dim, kernel_size=3, padding=1), nn.BatchNorm1d(hidden_dim), nn.ReLU(inplace=True),
        )
        self.head = nn.Sequential(
            nn.Dropout(dropout), nn.Linear(hidden_dim * 2, hidden_dim // 2), nn.ReLU(inplace=True), nn.Linear(hidden_dim // 2, 1),
        )

    def forward(self, features: torch.Tensor) -> torch.Tensor:
        x = features.unsqueeze(1)
        h = self.net(x)
        avg = torch.mean(h, dim=-1)
        mx = torch.max(h, dim=-1).values
        return self.head(torch.cat([avg, mx], dim=1)).squeeze(-1)


class FixedWindowMILModel(nn.Module):
    def __init__(self, encoder_type: str = "mlp", input_dim: int = 9, hidden_dim: int = 64, dropout: float = 0.2):
        super().__init__()
        if encoder_type == "mlp":
            self.read_encoder = _ReadMLP(input_dim, hidden_dim, dropout)
        elif encoder_type == "cnn":
            self.read_encoder = _ReadCNN(hidden_dim, dropout)
        else:
            raise ValueError("encoder_type must be mlp or cnn")
        self.encoder_type = encoder_type

    def forward(self, features: torch.Tensor):
        batch, reads, dim = features.shape
        flat = features.reshape(batch * reads, dim)
        read_logits = self.read_encoder(flat).reshape(batch, reads)
        read_probs = torch.sigmoid(read_logits)
        site_probs, site_logits = noisy_or(read_probs)
        return {"site_logits": site_logits, "site_probs": site_probs, "read_logits": read_logits, "read_probs": read_probs}
