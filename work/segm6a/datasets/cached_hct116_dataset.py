from __future__ import annotations

import json
import mmap
from pathlib import Path
from typing import Optional

import joblib
import numpy as np
import pandas as pd
import torch
from torch.utils.data import DataLoader, Dataset, Sampler

from .hct116_dataset import _build_kmer_vocab


CACHE_VERSION = 1
SPLITS = ("Train", "Val", "Test")


def _five_mers_from_seven_mer(kmer: str, vocab: dict[str, int]) -> list[int]:
    five_mers = [kmer[i : i + 5] for i in range(max(len(kmer) - 4, 0))]
    ids = [vocab.get(x, 0) for x in five_mers[:3]]
    while len(ids) < 3:
        ids.append(0)
    return ids


def build_hct116_cache(
    data_dir: str | Path,
    cache_dir: str | Path,
    min_reads: int = 20,
    force: bool = False,
) -> Path:
    """Convert m6Anet JSON into fast memmap-friendly flattened arrays.

    The cache stores every read of every filtered site (no read subsampling),
    so training can sample fresh 20-read views while evaluation can reproduce
    m6Anet's repeated 20-read subsampling protocol.
    """
    data_dir = Path(data_dir)
    cache_dir = Path(cache_dir)
    marker = cache_dir / "cache_meta.json"
    if marker.exists() and not force:
        print(f"Cache already exists: {cache_dir}")
        return cache_dir

    index_df = pd.read_csv(data_dir / "data.index")
    label_df = pd.read_csv(data_dir / "data.readcount.labelled")
    merged = index_df.merge(
        label_df,
        on=["transcript_id", "transcript_position"],
        how="inner",
        validate="one_to_one",
    )
    vocab = _build_kmer_vocab()

    cache_dir.mkdir(parents=True, exist_ok=True)
    summary = {"version": CACHE_VERSION, "min_reads": min_reads, "splits": {}}

    for split in SPLITS:
        meta = merged[merged["set_type"] == split].copy()
        meta = meta[meta["n_reads"] >= min_reads].copy()
        meta = meta.sort_values(["start", "transcript_id", "transcript_position"]).reset_index(drop=True)
        split_dir = cache_dir / split
        split_dir.mkdir(parents=True, exist_ok=True)

        total_reads = int(meta["n_reads"].sum())
        print(f"[{split}] sites={len(meta):,} reads={total_reads:,} -> {split_dir}")

        features_path = split_dir / "features.npy"
        features = np.lib.format.open_memmap(
            features_path,
            mode="w+",
            dtype=np.float32,
            shape=(total_reads, 9),
        )
        offsets = np.empty(len(meta) + 1, dtype=np.int64)
        offsets[0] = 0
        kmer_ids = np.zeros((len(meta), 3), dtype=np.int64)
        labels = np.empty(len(meta), dtype=np.float32)
        n_reads_arr = np.empty(len(meta), dtype=np.int32)
        kmers = []

        with open(data_dir / "data.json", "rb") as fh:
            mm = mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ)
            for i, row in enumerate(meta.itertuples(index=False)):
                line = mm[int(row.start) : int(row.end)]
                obj = json.loads(line)
                tid = str(row.transcript_id)
                pos_key = str(int(row.transcript_position))
                pos_info = obj[tid][pos_key]
                if len(pos_info) != 1:
                    raise ValueError(f"Expected one k-mer entry for {tid}:{pos_key}")
                kmer, arr = next(iter(pos_info.items()))
                arr = np.asarray(arr, dtype=np.float32)
                if arr.ndim != 2 or arr.shape[1] != 9:
                    raise ValueError(f"Expected [n_reads, 9] for {tid}:{pos_key}, got {arr.shape}")
                if len(arr) != int(row.n_reads):
                    raise ValueError(
                        f"n_reads mismatch for {tid}:{pos_key}: json={len(arr)} csv={row.n_reads}"
                    )

                start = int(offsets[i])
                end = start + len(arr)
                features[start:end] = arr
                offsets[i + 1] = end
                kmer_ids[i] = _five_mers_from_seven_mer(kmer, vocab)
                labels[i] = float(row.modification_status)
                n_reads_arr[i] = len(arr)
                kmers.append(kmer)

                if (i + 1) % 10000 == 0 or i + 1 == len(meta):
                    print(f"  [{split}] parsed {i + 1:,}/{len(meta):,}", flush=True)
            mm.close()

        features.flush()
        del features
        np.save(split_dir / "offsets.npy", offsets)
        np.save(split_dir / "kmer_ids.npy", kmer_ids)
        np.save(split_dir / "labels.npy", labels)
        np.save(split_dir / "n_reads.npy", n_reads_arr)
        pd.DataFrame(
            {
                "transcript_id": meta["transcript_id"].astype(str),
                "transcript_position": meta["transcript_position"].astype(int),
                "kmer": kmers,
                "n_reads": n_reads_arr,
                "label": labels.astype(int),
            }
        ).to_csv(split_dir / "site_meta.csv", index=False)

        summary["splits"][split] = {
            "n_sites": int(len(meta)),
            "n_positive": int(labels.sum()),
            "n_reads_total": int(total_reads),
        }
        print(f"[{split}] done: {summary['splits'][split]}", flush=True)

    summary["kmer_vocab"] = vocab
    summary["feature_dim"] = 9
    summary["num_positions"] = 3
    marker.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Cache ready: {cache_dir}")
    return cache_dir


class CachedHCT116BagDataset(Dataset):
    """Fast variable-read-count bag dataset backed by the flattened cache.

    Each item returns one or more views. A view is a 20-read sample drawn from
    the full read bag without replacement, matching m6Anet's site-level
    training/evaluation unit while allowing multi-view consistency training.
    """

    def __init__(
        self,
        cache_dir: str | Path,
        split: str = "Train",
        max_reads: int = 20,
        n_views: int = 1,
        sample_mode: str = "random",
        seed: int = 42,
        deterministic_views: bool = False,
        normalize: bool = True,
        norm_path: str | Path | None = None,
    ) -> None:
        if split not in SPLITS:
            raise ValueError(f"split must be one of {SPLITS}")
        if sample_mode not in {"random", "strided", "first"}:
            raise ValueError("sample_mode must be random, strided, or first")

        self.cache_dir = Path(cache_dir)
        self.split = split
        self.split_dir = self.cache_dir / split
        self.max_reads = int(max_reads)
        self.n_views = int(n_views)
        self.sample_mode = sample_mode
        self.seed = int(seed)
        self.deterministic_views = bool(deterministic_views)
        self.normalize = bool(normalize)

        self.features = np.load(self.split_dir / "features.npy", mmap_mode="r")
        self.offsets = np.load(self.split_dir / "offsets.npy")
        self.kmer_ids = np.load(self.split_dir / "kmer_ids.npy")
        self.labels = np.load(self.split_dir / "labels.npy")
        self.n_reads = np.load(self.split_dir / "n_reads.npy")

        self.norm_mean = None
        self.norm_std = None
        if self.normalize:
            if norm_path is None:
                raise ValueError("normalize=True requires norm_path")
            norm_dict = joblib.load(norm_path)
            vocab = _build_kmer_vocab()
            self.norm_mean = np.zeros((len(vocab), 3), dtype=np.float32)
            self.norm_std = np.ones((len(vocab), 3), dtype=np.float32)
            for kmer, idx in vocab.items():
                mean, std = norm_dict[kmer]
                self.norm_mean[idx] = np.asarray(mean, dtype=np.float32).reshape(-1)
                self.norm_std[idx] = np.maximum(np.asarray(std, dtype=np.float32).reshape(-1), 1e-6)

    def __len__(self) -> int:
        return len(self.labels)

    def _sample_view(self, start: int, count: int, idx: int, view: int) -> np.ndarray:
        if count <= 0:
            raise ValueError("empty site bag")
        if self.sample_mode == "first":
            local = np.arange(self.max_reads, dtype=np.int64)
            if count < self.max_reads:
                local = local % count
            return start + local

        if self.sample_mode == "strided":
            if count >= self.max_reads:
                local = np.linspace(0, count - 1, self.max_reads).astype(np.int64)
            else:
                local = np.arange(self.max_reads, dtype=np.int64) % count
            return start + local

        if self.deterministic_views:
            rng = np.random.default_rng(self.seed + idx * 1009 + view * 97)
            if count >= self.max_reads:
                local = rng.choice(count, size=self.max_reads, replace=False)
            else:
                local = rng.choice(count, size=self.max_reads, replace=True)
            return start + local.astype(np.int64)

        if count >= self.max_reads:
            local = np.random.choice(count, size=self.max_reads, replace=False)
        else:
            local = np.random.choice(count, size=self.max_reads, replace=True)
        return start + local.astype(np.int64)

    def __getitem__(self, idx: int) -> dict:
        start = int(self.offsets[idx])
        count = int(self.n_reads[idx])
        indices = np.stack([self._sample_view(start, count, idx, v) for v in range(self.n_views)])
        x = np.asarray(self.features[indices], dtype=np.float32)  # [V, max_reads, 9]
        kmer_ids = self.kmer_ids[idx].astype(np.int64)

        if self.normalize:
            mean = self.norm_mean[kmer_ids].reshape(1, 1, 9)
            std = self.norm_std[kmer_ids].reshape(1, 1, 9)
            x = (x - mean) / std

        return {
            "features": torch.from_numpy(x),
            "kmer_ids": torch.from_numpy(kmer_ids),
            "label": torch.tensor(float(self.labels[idx]), dtype=torch.float32),
            "n_reads": torch.tensor(count, dtype=torch.long),
        }



class BalancedSiteSampler(Sampler[int]):
    """Class-balanced site sampler matching m6Anet's ImbalanceOverSampler."""

    def __init__(self, labels: np.ndarray, seed: int = 42) -> None:
        self.labels = np.asarray(labels).astype(np.int64)
        self.pos_idx = np.flatnonzero(self.labels == 1)
        self.neg_idx = np.flatnonzero(self.labels == 0)
        if len(self.pos_idx) == 0 or len(self.neg_idx) == 0:
            raise ValueError("Both classes are required for BalancedSiteSampler")
        self.num_samples = 2 * max(len(self.pos_idx), len(self.neg_idx))
        self.seed = int(seed)

    def __len__(self) -> int:
        return self.num_samples

    def __iter__(self):
        rng = np.random.default_rng(self.seed + int(np.random.randint(0, 10**6)))
        pos_draw = rng.choice(self.pos_idx, size=len(self.neg_idx), replace=True)
        indices = np.concatenate([self.neg_idx, pos_draw])
        rng.shuffle(indices)
        return iter(indices.astype(np.int64).tolist())

def _worker_init_fn(worker_id: int) -> None:
    seed = torch.initial_seed() % (2**32)
    np.random.seed(seed + worker_id)
    torch.manual_seed(seed + worker_id)


def build_cached_dataloaders(
    cache_dir: str | Path,
    norm_path: str | Path | None,
    batch_size: int = 256,
    num_workers: int = 0,
    max_reads: int = 20,
    train_views: int = 2,
    eval_views: int = 5,
    seed: int = 42,
    normalize: bool = True,
    shuffle_train: bool = True,
    balanced_train_sampler: bool = False,
):
    datasets = {
        "Train": CachedHCT116BagDataset(
            cache_dir,
            split="Train",
            max_reads=max_reads,
            n_views=train_views,
            sample_mode="random",
            seed=seed,
            deterministic_views=False,
            normalize=normalize,
            norm_path=norm_path,
        ),
        "Val": CachedHCT116BagDataset(
            cache_dir,
            split="Val",
            max_reads=max_reads,
            n_views=eval_views,
            sample_mode="random",
            seed=seed,
            deterministic_views=True,
            normalize=normalize,
            norm_path=norm_path,
        ),
        "Test": CachedHCT116BagDataset(
            cache_dir,
            split="Test",
            max_reads=max_reads,
            n_views=eval_views,
            sample_mode="random",
            seed=seed,
            deterministic_views=True,
            normalize=normalize,
            norm_path=norm_path,
        ),
    }
    loaders = {}
    for split, ds in datasets.items():
        train_sampler = None
        if split == "Train" and balanced_train_sampler:
            train_sampler = BalancedSiteSampler(ds.labels, seed=seed)
        loaders[split] = DataLoader(
            ds,
            batch_size=batch_size,
            shuffle=(split == "Train" and shuffle_train and train_sampler is None),
            sampler=train_sampler,
            num_workers=num_workers,
            pin_memory=torch.cuda.is_available(),
            worker_init_fn=_worker_init_fn,
            persistent_workers=(num_workers > 0),
        )
    return datasets, loaders