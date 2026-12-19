from __future__ import annotations

import argparse
import json
import mmap
from pathlib import Path

import numpy as np
import pandas as pd

from build_hepg2_pilot import split_transcripts
from datasets.cached_hct116_dataset import _five_mers_from_seven_mer
from datasets.hct116_dataset import _build_kmer_vocab


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Build a natural-prevalence HepG2 Val/Test cache using all eligible "
            "positive and negative_background sites in the transcript-level split."
        )
    )
    parser.add_argument("--processed-dir", required=True)
    parser.add_argument("--labels-csv", required=True)
    parser.add_argument("--output-cache", required=True)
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
    fractions = tuple(float(x) for x in args.fractions.split(","))
    split_of, split_summary = split_transcripts(merged, fractions, args.seed)
    merged["split_id"] = merged["transcript_id"].map(split_of).astype(int)

    output_cache = Path(args.output_cache)
    output_cache.mkdir(parents=True, exist_ok=True)
    cache_meta = {
        "dataset_name": "HepG2_replicate6_run1_GSE121942_Control_natural_prevalence",
        "processed_dir": str(processed_dir.resolve()),
        "labels_csv": str(Path(args.labels_csv).resolve()),
        "positive_definition": "GSE121942 Control GSEA label mapped to processed transcript sites",
        "negative_definition": "all eligible processed sites absent from the GSE121942 Control positive list (negative_background)",
        "split_name": "Test",
        "min_reads": 20,
        "feature_dim": 9,
        "num_positions": 3,
        "selection": "all positive and negative_background sites in Val/Test transcripts",
        "split_method": "same transcript-level split_transcripts(seed=42, 0.70/0.15/0.15) as pilot",
        "split_summary": split_summary,
        "splits": {},
    }

    vocab = _build_kmer_vocab()
    json_path = processed_dir / "data.json"
    with open(json_path, "rb") as handle:
        mm = mmap.mmap(handle.fileno(), 0, access=mmap.ACCESS_READ)
        try:
            for split_id, split_name in ((1, "Val"), (2, "Test")):
                split_df = merged[merged.split_id == split_id].reset_index(drop=True)
                n_sites = len(split_df)
                total_reads = int(split_df["n_reads"].sum())
                split_dir = output_cache / split_name
                split_dir.mkdir(parents=True, exist_ok=True)
                features = np.lib.format.open_memmap(
                    split_dir / "features.npy",
                    mode="w+",
                    dtype=np.float32,
                    shape=(total_reads, 9),
                )
                offsets = np.empty(n_sites + 1, dtype=np.int64)
                offsets[0] = 0
                kmer_ids = np.zeros((n_sites, 3), dtype=np.int64)
                site_labels = np.empty(n_sites, dtype=np.float32)
                site_nr = np.empty(n_sites, dtype=np.int32)
                site_rows = []
                for index, row in enumerate(split_df.itertuples(index=False)):
                    tid = str(row.transcript_id)
                    pos_key = str(int(row.transcript_position))
                    obj = json.loads(mm[int(row.start) : int(row.end)])
                    pos_info = obj[tid][pos_key]
                    kmer, arr = next(iter(pos_info.items()))
                    arr = np.asarray(arr, dtype=np.float32)
                    if arr.ndim != 2 or arr.shape[1] != 9 or len(arr) != int(row.n_reads):
                        raise ValueError(
                            f"Bad feature shape for {tid}:{pos_key}: {arr.shape}, n_reads={row.n_reads}"
                        )
                    start = int(offsets[index])
                    end = start + len(arr)
                    features[start:end] = arr
                    offsets[index + 1] = end
                    kmer_ids[index] = _five_mers_from_seven_mer(kmer, vocab)
                    label = int(row.modification_status)
                    site_labels[index] = float(label)
                    site_nr[index] = len(arr)
                    site_rows.append(
                        {
                            "transcript_id": tid,
                            "transcript_position": int(row.transcript_position),
                            "kmer": kmer,
                            "n_reads": len(arr),
                            "label": label,
                            "original_set_type": str(row.set_type),
                        }
                    )
                    if (index + 1) % 10000 == 0 or index + 1 == n_sites:
                        print(f"[{split_name}] parsed {index + 1:,}/{n_sites:,}", flush=True)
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
                    "positive_rate": float(site_labels.mean()),
                    "n_reads_total": int(total_reads),
                }
                cache_meta["splits"][split_name] = stats
                print(split_name, stats, flush=True)
        finally:
            mm.close()

    (output_cache / "cache_meta.json").write_text(
        json.dumps(cache_meta, indent=2), encoding="utf-8"
    )
    print("saved", output_cache, flush=True)


if __name__ == "__main__":
    main()
