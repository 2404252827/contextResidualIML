from __future__ import annotations

import json
import mmap
import zlib
import joblib
from itertools import product
from pathlib import Path
from typing import Dict, Optional

import numpy as np
import pandas as pd
import torch
from torch.utils.data import DataLoader, Dataset


def _build_kmer_vocab():
    center_motifs = [["A", "G", "T"], ["G", "A"], ["A"], ["C"], ["A", "C", "T"]]
    flanking = [["G", "A", "C", "T"]]
    seven_mers = ["".join(x) for x in product(*(flanking + center_motifs + flanking))]
    kmers = sorted({s[i:i + 5] for s in seven_mers for i in range(len(s) - 4)})
    return {k: i for i, k in enumerate(kmers)}


class HCT116BagDataset(Dataset):
    """Site-level bag dataset for HCT116 m6A data.

    Each sample is one site:
      - features: [max_reads, feature_dim], one row per read
      - label: site-level modification_status
      - set_type: Train / Val / Test
    """

    def __init__(
        self,
        data_dir: str | Path,
        split: str = "Train",
        max_reads: int = 20,
        min_reads: int = 20,
        sample_mode: str = "strided",
        seed: int = 42,
        normalize: bool = False,
        norm_path: str | Path | None = None,
    ) -> None:
        self.data_dir = Path(data_dir)
        self.split = split
        self.max_reads = max_reads
        self.min_reads = min_reads
        self.sample_mode = sample_mode
        self.seed = seed
        self.kmer_to_int = _build_kmer_vocab()
        self.normalize = normalize
        self.norm_dict = joblib.load(norm_path) if normalize and norm_path is not None else None
        if normalize and self.norm_dict is None:
            raise ValueError("normalize=True requires norm_path")

        if split not in {"Train", "Val", "Test"}:
            raise ValueError("split must be Train, Val, or Test")
        if sample_mode not in {"strided", "first", "random"}:
            raise ValueError("sample_mode must be strided, first, or random")

        self.index_path = self.data_dir / "data.index"
        self.label_path = self.data_dir / "data.readcount.labelled"
        self.json_path = self.data_dir / "data.json"

        for p in (self.index_path, self.label_path, self.json_path):
            if not p.exists():
                raise FileNotFoundError(p)

        index_df = pd.read_csv(self.index_path)
        label_df = pd.read_csv(self.label_path)
        meta = index_df.merge(
            label_df,
            on=["transcript_id", "transcript_position"],
            how="inner",
            validate="one_to_one",
        )
        meta = meta[meta["set_type"] == split].copy()
        meta = meta[meta["n_reads"] >= min_reads].copy()
        meta = meta.sort_values(["start", "transcript_id", "transcript_position"]).reset_index(drop=True)

        self.meta = meta
        self._mmap: Optional[mmap.mmap] = None
        self._file = None

    def __len__(self) -> int:
        return len(self.meta)

    def _ensure_mmap(self) -> mmap.mmap:
        if self._mmap is None:
            self._file = open(self.json_path, "rb")
            self._mmap = mmap.mmap(self._file.fileno(), 0, access=mmap.ACCESS_READ)
        return self._mmap

    def close(self) -> None:
        if self._mmap is not None:
            self._mmap.close()
            self._mmap = None
        if self._file is not None:
            self._file.close()
            self._file = None

    def __getstate__(self):
        state = self.__dict__.copy()
        state["_mmap"] = None
        state["_file"] = None
        return state

    def __setstate__(self, state):
        self.__dict__.update(state)
        self._mmap = None
        self._file = None

    def _read_site(self, row) -> tuple[str, np.ndarray]:
        mm = self._ensure_mmap()
        start = int(row.start)
        end = int(row.end)
        line = mm[start:end]
        obj = json.loads(line)
        tid = str(row.transcript_id)
        pos = str(int(row.transcript_position))
        pos_info = obj[tid][pos]
        if len(pos_info) != 1:
            raise ValueError(f"Expected one k-mer entry for {tid}:{pos}, got {len(pos_info)}")
        kmer, features = next(iter(pos_info.items()))
        features = np.asarray(features, dtype=np.float32)
        if features.ndim != 2:
            raise ValueError(f"Expected 2D features, got {features.shape}")
        return kmer, features

    def _select_read_indices(self, n_reads: int, tid: str, pos: int) -> np.ndarray:
        if n_reads <= self.max_reads:
            return np.arange(n_reads, dtype=np.int64)

        if self.sample_mode == "first":
            return np.arange(self.max_reads, dtype=np.int64)

        if self.sample_mode == "strided":
            return np.linspace(0, n_reads - 1, self.max_reads).astype(np.int64)

        # random, deterministic for a given site
        site_seed = (self.seed + zlib.crc32(f"{tid}:{pos}".encode("utf-8"))) & 0xFFFFFFFF
        rng = np.random.default_rng(site_seed)
        return np.sort(rng.choice(n_reads, size=self.max_reads, replace=False))

    def __getitem__(self, idx: int) -> Dict[str, object]:
        row = self.meta.iloc[idx]
        kmer, features = self._read_site(row)
        five_mers_for_norm = [kmer[i:i + 5] for i in range(max(len(kmer) - 4, 0))]
        if self.normalize:
            means, stds = [], []
            for five_mer in five_mers_for_norm[:3]:
                mean, std = self.norm_dict[five_mer]
                means.append(np.asarray(mean, dtype=np.float32))
                stds.append(np.asarray(std, dtype=np.float32))
            means = np.concatenate(means)
            stds = np.concatenate(stds)
            features = (features - means) / stds
        n_reads = int(features.shape[0])
        selected = self._select_read_indices(n_reads, str(row.transcript_id), int(row.transcript_position))
        selected_features = features[selected]

        if selected_features.shape[0] < self.max_reads:
            pad = np.zeros((self.max_reads - selected_features.shape[0], selected_features.shape[1]), dtype=np.float32)
            selected_features = np.concatenate([selected_features, pad], axis=0)

        # m6Anet uses three 5-mers derived from the 7-mer centered on the candidate site.
        five_mers = [kmer[i:i + 5] for i in range(max(len(kmer) - 4, 0))]
        kmer_ids = [self.kmer_to_int.get(x, 0) for x in five_mers[:3]]
        while len(kmer_ids) < 3:
            kmer_ids.append(0)

        return {
            "features": torch.from_numpy(selected_features),
            "kmer_ids": torch.tensor(kmer_ids, dtype=torch.long),
            "label": torch.tensor(float(row.modification_status), dtype=torch.float32),
            "n_reads": torch.tensor(n_reads, dtype=torch.long),
            "feature_dim": torch.tensor(selected_features.shape[1], dtype=torch.long),
            "transcript_id": str(row.transcript_id),
            "transcript_position": int(row.transcript_position),
            "kmer": kmer,
            "set_type": str(row.set_type),
        }


def build_dataloaders(
    data_dir: str | Path,
    batch_size: int = 16,
    num_workers: int = 0,
    max_reads: int = 20,
    min_reads: int = 20,
    sample_mode: str = "strided",
    seed: int = 42,
    normalize: bool = False,
    norm_path: str | Path | None = None,
):
    """Build Train/Val/Test DataLoaders from the frozen set_type split."""
    datasets = {
        split: HCT116BagDataset(
            data_dir=data_dir,
            split=split,
            max_reads=max_reads,
            min_reads=min_reads,
            sample_mode=sample_mode,
            seed=seed,
            normalize=normalize,
            norm_path=norm_path,
        )
        for split in ("Train", "Val", "Test")
    }

    loaders = {
        split: DataLoader(
            ds,
            batch_size=batch_size,
            shuffle=(split == "Train"),
            num_workers=num_workers,
            pin_memory=torch.cuda.is_available(),
        )
        for split, ds in datasets.items()
    }
    return datasets, loaders
