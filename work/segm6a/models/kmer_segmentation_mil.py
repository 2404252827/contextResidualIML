from __future__ import annotations
import torch
import torch.nn as nn
from .baseline_fixed_window import noisy_or


class _KmerPositionEncoder(nn.Module):
    def __init__(self, stats_dim=3, kmer_dim=2, num_positions=3, hidden_dim=64, dropout=0.2):
        super().__init__()
        self.position_embedding = nn.Parameter(torch.zeros(1, num_positions, hidden_dim))
        self.net = nn.Sequential(nn.Linear(stats_dim+kmer_dim,hidden_dim), nn.LayerNorm(hidden_dim), nn.ReLU(inplace=True), nn.Dropout(dropout), nn.Linear(hidden_dim,hidden_dim), nn.ReLU(inplace=True))

    def forward(self, x): return self.net(x) + self.position_embedding


class KmerSegMILModel(nn.Module):
    def __init__(self, input_dim=9, num_positions=3, stats_dim=3, kmer_vocab=66, kmer_dim=2, hidden_dim=64, dropout=0.2, use_segmentation=True, gate_init_bias=-4.0):
        super().__init__()
        if input_dim != num_positions*stats_dim: raise ValueError('input_dim must equal num_positions * stats_dim')
        self.num_positions=num_positions; self.stats_dim=stats_dim; self.use_segmentation=use_segmentation
        self.kmer_embedding=nn.Embedding(kmer_vocab,kmer_dim)
        self.fixed_features=nn.Sequential(nn.Linear(input_dim+num_positions*kmer_dim,150), nn.BatchNorm1d(150), nn.ReLU(inplace=True), nn.Linear(150,32), nn.ReLU(inplace=True))
        self.fixed_head=nn.Linear(32,1)
        if use_segmentation:
            self.pos_encoder=_KmerPositionEncoder(stats_dim,kmer_dim,num_positions,hidden_dim,dropout)
            self.segmentation_head=nn.Sequential(nn.Linear(hidden_dim,hidden_dim//2), nn.ReLU(inplace=True), nn.Linear(hidden_dim//2,1))
            self.seg_read_proj=nn.Sequential(nn.Linear(hidden_dim,32), nn.ReLU(inplace=True))
            self.seg_read_head=nn.Linear(32,1)
            self.gate=nn.Sequential(nn.Linear(64,32), nn.ReLU(inplace=True), nn.Linear(32,1))
            nn.init.constant_(self.gate[-1].bias, gate_init_bias)

    def _fixed_branch(self,features,kmer_ids):
        kmer_emb=self.kmer_embedding(kmer_ids.long()).reshape(kmer_ids.shape[0],-1)
        h=self.fixed_features(torch.cat([features,kmer_emb],dim=1))
        return h,self.fixed_head(h).squeeze(-1)

    def forward(self,features,kmer_ids):
        batch,reads,_=features.shape; n=batch*reads
        # kmer context is site-level; broadcast it to each read in the bag.
        if kmer_ids.ndim == 2:
            kmer_ids = kmer_ids.unsqueeze(1).expand(-1, reads, -1)
        flat_features=features.reshape(n,-1); flat_kmers=kmer_ids.reshape(n,self.num_positions)
        fixed_h,fixed_logits=self._fixed_branch(flat_features,flat_kmers)
        if not self.use_segmentation:
            segment_weights=torch.full((n,self.num_positions),1.0/self.num_positions,device=features.device,dtype=features.dtype); read_logits=fixed_logits; seg_logits=fixed_logits; gate_values=torch.zeros(n,device=features.device,dtype=features.dtype)
        else:
            stats=flat_features.reshape(n,self.num_positions,self.stats_dim); kmer_emb=self.kmer_embedding(flat_kmers.long()); pos_input=torch.cat([stats,kmer_emb],dim=-1); pos_h=self.pos_encoder(pos_input); seg_logits_3=self.segmentation_head(pos_h).squeeze(-1); segment_weights=torch.softmax(seg_logits_3,dim=1); seg_repr=torch.sum(pos_h*segment_weights.unsqueeze(-1),dim=1); seg_h=self.seg_read_proj(seg_repr); seg_logits=self.seg_read_head(seg_h).squeeze(-1); gate_values=torch.sigmoid(self.gate(torch.cat([fixed_h,seg_h],dim=1)).squeeze(-1)); read_logits=(1.0-gate_values)*fixed_logits+gate_values*seg_logits
        read_probs=torch.sigmoid(read_logits.reshape(batch,reads)); site_probs,site_logits=noisy_or(read_probs)
        fixed_probs=torch.sigmoid(fixed_logits.reshape(batch,reads)); fixed_site_probs,fixed_site_logits=noisy_or(fixed_probs)
        seg_probs=torch.sigmoid(seg_logits.reshape(batch,reads)); seg_site_probs,seg_site_logits=noisy_or(seg_probs)
        return {'site_logits':site_logits,'site_probs':site_probs,'read_logits':read_logits.reshape(batch,reads),'read_probs':read_probs,'segment_weights':segment_weights.reshape(batch,reads,self.num_positions),'fixed_read_logits':fixed_logits.reshape(batch,reads),'seg_read_logits':seg_logits.reshape(batch,reads),'fixed_site_logits':fixed_site_logits,'seg_site_logits':seg_site_logits,'gate':gate_values.reshape(batch,reads)}


def load_m6anet_weights(model, checkpoint_path, map_location='cpu'):
    sd=torch.load(checkpoint_path,map_location=map_location,weights_only=False)
    if isinstance(sd,dict) and 'model_state' in sd: sd=sd['model_state']
    mapping={'kmer_embedding.weight':'read_level_encoder.1.embedding_layer.weight','fixed_features.0.weight':'read_level_encoder.3.layers.0.weight','fixed_features.0.bias':'read_level_encoder.3.layers.0.bias','fixed_features.1.weight':'read_level_encoder.3.layers.1.weight','fixed_features.1.bias':'read_level_encoder.3.layers.1.bias','fixed_features.1.running_mean':'read_level_encoder.3.layers.1.running_mean','fixed_features.1.running_var':'read_level_encoder.3.layers.1.running_var','fixed_features.1.num_batches_tracked':'read_level_encoder.3.layers.1.num_batches_tracked','fixed_features.3.weight':'read_level_encoder.4.layers.0.weight','fixed_features.3.bias':'read_level_encoder.4.layers.0.bias','fixed_head.weight':'pooling_filter.probability_layer.0.weight','fixed_head.bias':'pooling_filter.probability_layer.0.bias'}
    state=model.state_dict()
    for dst,src in mapping.items():
        if dst not in state: raise KeyError(f'Missing destination parameter: {dst}')
        if src not in sd: raise KeyError(f'Missing m6Anet parameter: {src}')
        state[dst].copy_(sd[src])
    model.load_state_dict(state); return model
