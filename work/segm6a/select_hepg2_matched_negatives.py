from __future__ import annotations

import argparse
import json
import shutil
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd


READ_BIN_EDGES = [50, 100, 200, 500, 1000]


def rebuild_cache_meta(cache_dir: Path, site_meta: pd.DataFrame, extra: dict | None = None):
    meta_path = cache_dir / "cache_meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    meta["n_sites"] = int(len(site_meta))
    meta["n_positive"] = int(site_meta["label"].sum()) if "label" in site_meta else int((site_meta["original_set_type"] == "positive").sum())
    meta["n_reads_total"] = int(site_meta["n_reads"].sum())
    meta["original_set_type_counts"] = site_meta["original_set_type"].value_counts().to_dict()
    meta["subset_stats"] = {}
    for set_type, group in site_meta.groupby("original_set_type", sort=True):
        meta["subset_stats"][str(set_type)] = {
            "n_sites": int(len(group)),
            "n_positive": int(group["label"].sum()) if "label" in group else 0,
            "n_reads_total": int(group["n_reads"].sum()),
        }
    if extra:
        meta.update(extra)
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta


def copy_matched_cache(source_dir: Path, target_dir: Path, selected_idx: np.ndarray, match_meta: dict):
    target_split = target_dir / "Test"
    target_split.mkdir(parents=True, exist_ok=True)
    src_split = source_dir / "Test"

    features = np.load(src_split / "features.npy", mmap_mode="r")
    offsets = np.load(src_split / "offsets.npy")
    kmer_ids = np.load(src_split / "kmer_ids.npy")
    labels = np.load(src_split / "labels.npy")
    n_reads = np.load(src_split / "n_reads.npy")
    site_meta = pd.read_csv(src_split / "site_meta.csv")

    selected_idx = np.asarray(selected_idx, dtype=np.int64)
    new_n_reads = n_reads[selected_idx].astype(np.int64)
    new_offsets = np.empty(len(selected_idx) + 1, dtype=np.int64)
    new_offsets[0] = 0
    np.cumsum(new_n_reads, out=new_offsets[1:])
    total_reads = int(new_offsets[-1])

    new_features = np.lib.format.open_memmap(
        target_split / "features.npy",
        mode="w+",
        dtype=np.float32,
        shape=(total_reads, 9),
    )
    for i, src_i in enumerate(selected_idx):
        src_start = int(offsets[src_i])
        src_end = int(offsets[src_i + 1])
        dst_start = int(new_offsets[i])
        dst_end = int(new_offsets[i + 1])
        new_features[dst_start:dst_end] = features[src_start:src_end]
    new_features.flush()
    del new_features

    np.save(target_split / "offsets.npy", new_offsets)
    np.save(target_split / "kmer_ids.npy", kmer_ids[selected_idx])
    np.save(target_split / "labels.npy", labels[selected_idx])
    np.save(target_split / "n_reads.npy", n_reads[selected_idx])
    new_meta = site_meta.iloc[selected_idx].reset_index(drop=True)
    new_meta.to_csv(target_split / "site_meta.csv", index=False)

    cache_meta = {
        "dataset_name": match_meta.get("dataset_name", target_dir.name),
        "split_name": "Test",
        "n_sites": int(len(new_meta)),
        "n_positive": int(new_meta["label"].sum()),
        "n_reads_total": int(total_reads),
        "feature_dim": 9,
        "num_positions": 3,
        "source_cache": str(source_dir.resolve()),
        "subset_stats": {},
        "original_set_type_counts": new_meta["original_set_type"].value_counts().to_dict(),
        "matched_negative_sampling": match_meta,
    }
    for set_type, group in new_meta.groupby("original_set_type", sort=True):
        cache_meta["subset_stats"][str(set_type)] = {
            "n_sites": int(len(group)),
            "n_positive": int(group["label"].sum()),
            "n_reads_total": int(group["n_reads"].sum()),
        }
    (target_dir / "cache_meta.json").write_text(json.dumps(cache_meta, indent=2), encoding="utf-8")
    return cache_meta


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-cache", required=True)
    parser.add_argument("--matched-output", default=None)
    parser.add_argument("--n-matched-per-positive", type=int, default=5)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()

    source_dir = Path(args.source_cache)
    split_dir = source_dir / "Test"
    site_meta = pd.read_csv(split_dir / "site_meta.csv")
    kmer_ids = np.load(split_dir / "kmer_ids.npy")
    labels = np.load(split_dir / "labels.npy")

    required = {"transcript_id", "transcript_position", "kmer", "n_reads", "label", "original_set_type"}
    if not required.issubset(site_meta.columns):
        raise ValueError(f"site_meta missing columns: {required - set(site_meta.columns)}")

    pos_idx = np.flatnonzero(site_meta["original_set_type"].to_numpy() == "positive")
    neg_idx = np.flatnonzero(site_meta["original_set_type"].to_numpy() == "negative_background")
    if len(pos_idx) == 0 or len(neg_idx) == 0:
        raise ValueError("Need both positive and negative_background sites")

    read_bins = np.digitize(site_meta["n_reads"].to_numpy(), READ_BIN_EDGES)
    center_kmer = kmer_ids[:, 1]
    transcript_ids = site_meta["transcript_id"].astype(str).to_numpy()

    stratum = defaultdict(list)
    stratum_tx = defaultdict(list)
    for idx in neg_idx:
        key = (int(center_kmer[idx]), int(read_bins[idx]))
        stratum[key].append(int(idx))
        stratum_tx[(key[0], key[1], transcript_ids[idx])].append(int(idx))

    rng = np.random.default_rng(args.seed)
    for key in list(stratum):
        arr = np.asarray(stratum[key], dtype=np.int64)
        rng.shuffle(arr)
        stratum[key] = arr.tolist()
    for key in list(stratum_tx):
        arr = np.asarray(stratum_tx[key], dtype=np.int64)
        rng.shuffle(arr)
        stratum_tx[key] = arr.tolist()
    cursor = {key: 0 for key in stratum}
    cursor_tx = {key: 0 for key in stratum_tx}

    used = set()
    selected_negatives = []
    quality = defaultdict(int)

    def take_from(key, pool_dict, cursor_dict, remaining, reason):
        nonlocal selected_negatives
        arr = pool_dict.get(key, [])
        c = cursor_dict.get(key, 0)
        took = 0
        while c < len(arr) and took < remaining:
            cand = arr[c]
            c += 1
            if cand not in used:
                used.add(cand)
                selected_negatives.append(cand)
                took += 1
                quality[reason] += 1
        cursor_dict[key] = c
        return took

    target = args.n_matched_per_positive
    for pos in pos_idx:
        key = (int(center_kmer[pos]), int(read_bins[pos]))
        tx = transcript_ids[pos]
        remaining = target
        remaining -= take_from((key[0], key[1], tx), stratum_tx, cursor_tx, remaining, "same_transcript_same_kmer_bin")
        remaining -= take_from(key, stratum, cursor, remaining, "same_kmer_bin")
        if remaining > 0:
            # Last-resort fallback: same transcript, any background site.
            tx_candidates = [int(i) for i in neg_idx if transcript_ids[i] == tx and int(i) not in used]
            rng.shuffle(tx_candidates)
            for cand in tx_candidates[:remaining]:
                used.add(cand)
                selected_negatives.append(cand)
                quality["same_transcript_fallback"] += 1
                remaining -= 1
        if remaining > 0:
            # Final fallback: arbitrary unused background sites.
            unused = np.asarray([int(i) for i in neg_idx if int(i) not in used], dtype=np.int64)
            rng.shuffle(unused)
            for cand in unused[:remaining].tolist():
                used.add(cand)
                selected_negatives.append(cand)
                quality["arbitrary_fallback"] += 1

    selected_negatives = np.asarray(selected_negatives, dtype=np.int64)
    if len(selected_negatives) != len(pos_idx) * target:
        raise RuntimeError(f"Expected {len(pos_idx) * target} matched negatives, got {len(selected_negatives)}")

    updated_meta = site_meta.copy()
    updated_meta.loc[selected_negatives, "original_set_type"] = "negative_matched"
    updated_meta.to_csv(split_dir / "site_meta.csv", index=False)

    match_meta = {
        "n_matched_per_positive": int(target),
        "seed": int(args.seed),
        "matching": "center_5mer + n_reads_bin; same transcript preferred; fallback tracked",
        "n_positive": int(len(pos_idx)),
        "n_matched_negative": int(len(selected_negatives)),
        "n_background_remaining": int((updated_meta["original_set_type"] == "negative_background").sum()),
        "match_quality_counts": dict(quality),
    }
    rebuild_cache_meta(source_dir, updated_meta, {"matched_negative_sampling": match_meta})

    print(json.dumps(match_meta, indent=2), flush=True)
    if args.matched_output:
        matched_output = Path(args.matched_output)
        if matched_output.exists():
            if not args.overwrite:
                raise FileExistsError(f"{matched_output} exists; pass --overwrite")
            shutil.rmtree(matched_output)
        selected_idx = np.sort(np.concatenate([pos_idx, selected_negatives]))
        matched_cache_meta = copy_matched_cache(source_dir, matched_output, selected_idx, match_meta)
        print(json.dumps(matched_cache_meta["subset_stats"], indent=2), flush=True)
        print("saved matched cache", matched_output, flush=True)
    else:
        print("updated full cache site_meta; no subset cache written", flush=True)


if __name__ == "__main__":
    main()
