from __future__ import annotations

import argparse
import json
import mmap
import os
import re
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

from datasets.cached_hct116_dataset import _five_mers_from_seven_mer
from datasets.hct116_dataset import _build_kmer_vocab


READ_BIN_EDGES = [50, 100, 200, 500, 1000]
SPLIT_NAMES = ("Train", "Val", "Test")


def parse_kmer_from_line(mm, start: int, end: int):
    head = mm[start:min(end, start + 300)]
    m = re.search(rb'\{"[^"]+":\{"-?\d+":\{"([ACGTacgt]{7})":', head)
    if m:
        return m.group(1).decode("ascii").upper()
    obj = json.loads(mm[start:end])
    tid = next(iter(obj))
    pos = next(iter(obj[tid]))
    return next(iter(obj[tid][pos]))


def split_transcripts(eligible: pd.DataFrame, fractions: tuple[float, float, float], seed: int):
    grouped = eligible.groupby("transcript_id").agg(
        n_sites=("modification_status", "size"),
        n_pos=("modification_status", "sum"),
    ).reset_index()
    grouped["n_neg"] = grouped["n_sites"] - grouped["n_pos"]
    total_pos = int(grouped["n_pos"].sum())
    total_neg = int(grouped["n_neg"].sum())
    fractions = np.asarray(fractions, dtype=np.float64)
    fractions = fractions / fractions.sum()
    target_pos = total_pos * fractions
    target_neg = total_neg * fractions

    rng = np.random.default_rng(seed)
    split_of = {}
    assigned_pos = np.zeros(3, dtype=np.float64)
    assigned_neg = np.zeros(3, dtype=np.float64)

    pos_group = grouped[grouped["n_pos"] > 0].copy()
    pos_group["_rand"] = rng.random(len(pos_group))
    pos_group = pos_group.sort_values(["n_pos", "_rand"], ascending=[False, True])
    for row in pos_group.itertuples(index=False):
        deficits = (target_pos - assigned_pos) / np.maximum(target_pos, 1.0)
        split_id = int(np.argmax(deficits))
        split_of[str(row.transcript_id)] = split_id
        assigned_pos[split_id] += row.n_pos
        assigned_neg[split_id] += row.n_neg

    zero_group = grouped[grouped["n_pos"] == 0].copy()
    zero_group["_rand"] = rng.random(len(zero_group))
    zero_group = zero_group.sort_values("_rand")
    for row in zero_group.itertuples(index=False):
        deficits = (target_neg - assigned_neg) / np.maximum(target_neg, 1.0)
        split_id = int(np.argmax(deficits))
        split_of[str(row.transcript_id)] = split_id
        assigned_neg[split_id] += row.n_neg

    return split_of, {
        "target_positive": [float(x) for x in target_pos],
        "assigned_positive": [int(x) for x in assigned_pos],
        "assigned_negative": [int(x) for x in assigned_neg],
    }


def match_negatives(split_name: str, pos_positions: np.ndarray, neg_positions: np.ndarray,
                    kmers: np.ndarray, n_reads: np.ndarray, transcript_ids: np.ndarray,
                    n_per_positive: int, seed: int):
    read_bins = np.digitize(n_reads, READ_BIN_EDGES)
    center_kmers = np.array([str(k)[1:6] if len(str(k)) >= 6 else str(k) for k in kmers], dtype=object)
    rng = np.random.default_rng(seed)
    stratum = defaultdict(list)
    stratum_tx = defaultdict(list)
    for idx in neg_positions:
        key = (str(center_kmers[idx]), int(read_bins[idx]))
        stratum[key].append(int(idx))
        stratum_tx[(key[0], key[1], str(transcript_ids[idx]))].append(int(idx))
    for key in list(stratum):
        rng.shuffle(stratum[key])
    for key in list(stratum_tx):
        rng.shuffle(stratum_tx[key])

    used = set()
    selected = []
    quality = defaultdict(int)
    cursor = defaultdict(int)
    cursor_tx = defaultdict(int)

    def take(pool, cursors, key, need, reason):
        arr = pool.get(key, [])
        c = cursors.get(key, 0)
        got = 0
        while c < len(arr) and got < need:
            cand = int(arr[c])
            c += 1
            if cand not in used:
                used.add(cand)
                selected.append(cand)
                got += 1
                quality[reason] += 1
        cursors[key] = c
        return got

    for pos in pos_positions:
        key = (str(center_kmers[pos]), int(read_bins[pos]))
        tx = str(transcript_ids[pos])
        need = n_per_positive
        need -= take(stratum_tx, cursor_tx, (key[0], key[1], tx), need, "same_transcript_same_kmer_bin")
        need -= take(stratum, cursor, key, need, "same_kmer_bin")
        if need > 0:
            tx_pool = [int(i) for i in neg_positions if str(transcript_ids[i]) == tx and int(i) not in used]
            rng.shuffle(tx_pool)
            for cand in tx_pool[:need]:
                used.add(cand)
                selected.append(cand)
                quality["same_transcript_fallback"] += 1
                need -= 1
        if need > 0:
            pool = [int(i) for i in neg_positions if int(i) not in used]
            rng.shuffle(pool)
            for cand in pool[:need]:
                used.add(cand)
                selected.append(cand)
                quality["same_split_fallback"] += 1
                need -= 1
        if need > 0:
            raise RuntimeError(f"[{split_name}] could not match all negatives for positive index {pos}")
    return np.asarray(selected, dtype=np.int64), dict(quality)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--processed-dir", required=True)
    parser.add_argument("--labels-csv", required=True)
    parser.add_argument("--output-cache", required=True)
    parser.add_argument("--output-m6anet-data", required=True)
    parser.add_argument("--n-neg-per-pos", type=int, default=5)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--fractions", default="0.70,0.15,0.15")
    args = parser.parse_args()

    processed_dir = Path(args.processed_dir)
    info = pd.read_csv(processed_dir / "data.info")
    labels = pd.read_csv(args.labels_csv)
    info["transcript_id"] = info["transcript_id"].astype(str)
    info["transcript_position"] = info["transcript_position"].astype(np.int64)
    labels["transcript_id"] = labels["transcript_id"].astype(str)
    labels["transcript_position"] = labels["transcript_position"].astype(np.int64)

    merged = info[["transcript_id", "transcript_position", "start", "end", "n_reads"]].merge(
        labels[["transcript_id", "transcript_position", "modification_status", "set_type"]],
        on=["transcript_id", "transcript_position"],
        how="inner",
        validate="one_to_one",
    )
    merged = merged[merged["set_type"].isin(["positive", "negative_background"])].copy()
    merged = merged.sort_values(["start", "transcript_id", "transcript_position"]).reset_index(drop=True)
    print(f"eligible merged sites: {len(merged):,} (positive={int((merged.modification_status == 1).sum()):,})", flush=True)

    fractions = tuple(float(x) for x in args.fractions.split(","))
    split_of, split_summary = split_transcripts(merged, fractions, args.seed)
    merged["split_id"] = merged["transcript_id"].map(split_of).astype(int)
    print("split summary", json.dumps(split_summary, indent=2), flush=True)
    for sid, name in enumerate(SPLIT_NAMES):
        sub = merged[merged.split_id == sid]
        print(name, "sites", len(sub), "pos", int(sub.modification_status.sum()), flush=True)

    json_path = processed_dir / "data.json"
    kmers = np.empty(len(merged), dtype=object)
    with open(json_path, "rb") as fh:
        mm = mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ)
        try:
            for i, row in enumerate(merged.itertuples(index=False)):
                kmers[i] = parse_kmer_from_line(mm, int(row.start), int(row.end))
                if (i + 1) % 50000 == 0:
                    print(f"[kmer] {i + 1:,}/{len(merged):,}", flush=True)
        finally:
            mm.close()
    merged["kmer"] = kmers

    vocab = _build_kmer_vocab()
    output_cache = Path(args.output_cache)
    output_cache.mkdir(parents=True, exist_ok=True)
    m6anet_data = Path(args.output_m6anet_data)
    m6anet_data.mkdir(parents=True, exist_ok=True)
    m6anet_rows = []
    split_stats = {}
    cache_meta = {
        "dataset_name": "HepG2_replicate6_run1_GSE121942_Control_in_domain_pilot",
        "split_name": "Test",
        "min_reads": 20,
        "feature_dim": 9,
        "num_positions": 3,
        "splits": {},
        "matched_negative_sampling": {
            "n_neg_per_positive": int(args.n_neg_per_pos),
            "seed": int(args.seed),
            "split": "transcript-level",
            "fractions": list(fractions),
            "matching": "center_5mer + n_reads_bin, same transcript preferred",
            "match_quality_counts": {},
        },
    }

    with open(json_path, "rb") as fh:
        mm = mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ)
        try:
            for sid, split_name in enumerate(SPLIT_NAMES):
                split_df = merged[merged.split_id == sid].reset_index(drop=True)
                pos_pos = np.flatnonzero(split_df["modification_status"].to_numpy() == 1)
                neg_pool = np.flatnonzero(split_df["set_type"].to_numpy() == "negative_background")
                matched_neg, quality = match_negatives(
                    split_name, pos_pos, neg_pool,
                    split_df["kmer"].to_numpy(), split_df["n_reads"].to_numpy(dtype=np.int64),
                    split_df["transcript_id"].to_numpy(), args.n_neg_per_pos, args.seed + sid,
                )
                cache_meta["matched_negative_sampling"]["match_quality_counts"][split_name] = quality
                selected = np.sort(np.concatenate([pos_pos, matched_neg]))
                selected_df = split_df.iloc[selected].copy().reset_index(drop=True)
                n_sites = len(selected_df)
                total_reads = int(selected_df["n_reads"].sum())
                split_dir = output_cache / split_name
                split_dir.mkdir(parents=True, exist_ok=True)
                features = np.lib.format.open_memmap(
                    split_dir / "features.npy", mode="w+", dtype=np.float32, shape=(total_reads, 9)
                )
                offsets = np.empty(n_sites + 1, dtype=np.int64)
                offsets[0] = 0
                kmer_ids = np.zeros((n_sites, 3), dtype=np.int64)
                site_labels = np.empty(n_sites, dtype=np.float32)
                site_nr = np.empty(n_sites, dtype=np.int32)
                site_rows = []
                for j, row in enumerate(selected_df.itertuples(index=False)):
                    line = mm[int(row.start):int(row.end)]
                    obj = json.loads(line)
                    tid = str(row.transcript_id)
                    pos_key = str(int(row.transcript_position))
                    pos_info = obj[tid][pos_key]
                    kmer, arr = next(iter(pos_info.items()))
                    arr = np.asarray(arr, dtype=np.float32)
                    if arr.ndim != 2 or arr.shape[1] != 9 or len(arr) != int(row.n_reads):
                        raise ValueError(f"Bad feature shape for {tid}:{pos_key}: {arr.shape}, n_reads={row.n_reads}")
                    start = int(offsets[j])
                    end = start + len(arr)
                    features[start:end] = arr
                    offsets[j + 1] = end
                    kmer_ids[j] = _five_mers_from_seven_mer(kmer, vocab)
                    label = int(row.modification_status)
                    site_labels[j] = float(label)
                    site_nr[j] = len(arr)
                    set_type = "positive" if label == 1 else "negative_matched"
                    site_rows.append({
                        "transcript_id": tid,
                        "transcript_position": int(row.transcript_position),
                        "kmer": kmer,
                        "n_reads": len(arr),
                        "label": label,
                        "original_set_type": set_type,
                    })
                    m6anet_rows.append({
                        "transcript_id": tid,
                        "transcript_position": int(row.transcript_position),
                        "start": int(row.start),
                        "end": int(row.end),
                        "n_reads": int(row.n_reads),
                        "modification_status": label,
                        "set_type": split_name,
                    })
                features.flush()
                del features
                np.save(split_dir / "offsets.npy", offsets)
                np.save(split_dir / "kmer_ids.npy", kmer_ids)
                np.save(split_dir / "labels.npy", site_labels)
                np.save(split_dir / "n_reads.npy", site_nr)
                pd.DataFrame(site_rows).to_csv(split_dir / "site_meta.csv", index=False)
                stats = {
                    "n_sites": int(n_sites),
                    "n_positive": int(site_labels.sum()),
                    "n_negative": int((site_labels == 0).sum()),
                    "n_reads_total": int(total_reads),
                }
                split_stats[split_name] = stats
                cache_meta["splits"][split_name] = stats
                print(split_name, stats, flush=True)
        finally:
            mm.close()

    (output_cache / "cache_meta.json").write_text(json.dumps(cache_meta, indent=2), encoding="utf-8")

    src_json = json_path.resolve()
    dst_json = (m6anet_data / "data.json").resolve()
    if dst_json.exists():
        if not os.path.samefile(src_json, dst_json):
            dst_json.unlink()
            os.link(src_json, dst_json)
    else:
        os.link(src_json, dst_json)
    m6anet_info = pd.DataFrame(m6anet_rows)[
        ["transcript_id", "transcript_position", "start", "end", "n_reads", "modification_status", "set_type"]
    ]
    m6anet_info.to_csv(m6anet_data / "data.info.labelled", index=False)
    # m6Anet 1.1.1 expects data.index + data.readcount.labelled; newer code may use data.info.labelled.
    m6anet_info[["transcript_id", "transcript_position", "start", "end"]].to_csv(m6anet_data / "data.index", index=False)
    m6anet_info[["transcript_id", "transcript_position", "n_reads", "modification_status", "set_type"]].to_csv(
        m6anet_data / "data.readcount.labelled", index=False
    )

    train_config = f'''[loss_function]
loss_function_type = "binary_cross_entropy_loss"

[dataset]
root_dir = "{m6anet_data.resolve().as_posix()}"
min_reads = 20
norm_path = "C:/Users/86157/miniconda3/envs/torch_env/Lib/site-packages/m6anet/model/norm_factors/norm_dict.joblib"
num_neighboring_features = 1

[dataloader.train]
batch_size = 256
sampler = "ImbalanceOverSampler"

[dataloader.val]
batch_size = 256
shuffle = false

[dataloader.test]
batch_size = 256
shuffle = false
'''
    (m6anet_data / "train_config.toml").write_text(train_config, encoding="utf-8")
    print("saved pilot cache", output_cache, flush=True)
    print("saved m6anet pilot data", m6anet_data, flush=True)


if __name__ == "__main__":
    main()