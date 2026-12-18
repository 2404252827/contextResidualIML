from __future__ import annotations

import argparse
import json
import mmap
from pathlib import Path

import numpy as np
import pandas as pd

from datasets.cached_hct116_dataset import _five_mers_from_seven_mer
from datasets.hct116_dataset import _build_kmer_vocab


def build_external_cache(
    processed_dir: Path,
    label_csv: Path,
    output_cache: Path,
    split_name: str = "Test",
    min_reads: int = 20,
    dataset_name: str | None = None,
) -> Path:
    processed_dir = Path(processed_dir)
    label_csv = Path(label_csv)
    output_cache = Path(output_cache)
    info_path = processed_dir / "data.info"
    json_path = processed_dir / "data.json"
    if not info_path.exists():
        raise FileNotFoundError(info_path)
    if not json_path.exists():
        raise FileNotFoundError(json_path)

    info = pd.read_csv(info_path)
    required_info = {"transcript_id", "transcript_position", "start", "end", "n_reads"}
    if not required_info.issubset(info.columns):
        raise ValueError(f"data.info missing columns: {required_info - set(info.columns)}")

    labels = pd.read_csv(label_csv)
    required_labels = {"transcript_id", "transcript_position", "modification_status"}
    if not required_labels.issubset(labels.columns):
        raise ValueError(f"label CSV missing columns: {required_labels - set(labels.columns)}")

    label_cols = ["transcript_id", "transcript_position", "modification_status"]
    if "set_type" in labels.columns:
        label_cols.append("set_type")
    labels = labels[label_cols].copy()
    labels["transcript_id"] = labels["transcript_id"].astype(str)
    labels["transcript_position"] = labels["transcript_position"].astype(np.int64)
    labels = labels.drop_duplicates(["transcript_id", "transcript_position"], keep="first")

    info = info.copy()
    info["transcript_id"] = info["transcript_id"].astype(str)
    info["transcript_position"] = info["transcript_position"].astype(np.int64)
    merged = info.merge(
        labels,
        on=["transcript_id", "transcript_position"],
        how="inner",
        validate="one_to_one",
    )
    matched_before_min_reads = len(merged)
    merged = merged[merged["n_reads"] >= min_reads].copy()
    if "set_type" not in merged.columns:
        merged["set_type"] = "External"
    merged = merged.sort_values(["start", "transcript_id", "transcript_position"]).reset_index(drop=True)
    if len(merged) == 0:
        raise ValueError("No labelled sites remain after joining processed data and labels")

    json_bytes = int(json_path.stat().st_size)
    info_max_end = int(info["end"].max())
    if info_max_end > json_bytes:
        raise ValueError(
            f"data.json appears incomplete: data.info requires {info_max_end:,} bytes, "
            f"but data.json has {json_bytes:,} bytes"
        )

    vocab = _build_kmer_vocab()
    n_sites = len(merged)
    total_reads = int(merged["n_reads"].sum())
    print(
        f"[{split_name}] matched={matched_before_min_reads:,}, "
        f"kept={n_sites:,}, reads={total_reads:,}",
        flush=True,
    )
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
    n_reads_arr = np.empty(n_sites, dtype=np.int32)
    site_rows = []

    with open(json_path, "rb") as fh:
        mm = mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ)
        try:
            for i, row in enumerate(merged.itertuples(index=False)):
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
                        f"n_reads mismatch for {tid}:{pos_key}: json={len(arr)} info={int(row.n_reads)}"
                    )

                start = int(offsets[i])
                end = start + len(arr)
                features[start:end] = arr
                offsets[i + 1] = end
                kmer_ids[i] = _five_mers_from_seven_mer(kmer, vocab)
                site_labels[i] = float(row.modification_status)
                n_reads_arr[i] = len(arr)
                site_rows.append({
                    "transcript_id": tid,
                    "transcript_position": int(row.transcript_position),
                    "kmer": kmer,
                    "n_reads": len(arr),
                    "label": int(row.modification_status),
                    "original_set_type": str(row.set_type),
                })
                if (i + 1) % 5000 == 0 or i + 1 == n_sites:
                    print(f"[{split_name}] parsed {i + 1:,}/{n_sites:,}", flush=True)
        finally:
            mm.close()

    features.flush()
    del features
    np.save(split_dir / "offsets.npy", offsets)
    np.save(split_dir / "kmer_ids.npy", kmer_ids)
    np.save(split_dir / "labels.npy", site_labels)
    np.save(split_dir / "n_reads.npy", n_reads_arr)
    pd.DataFrame(site_rows).to_csv(split_dir / "site_meta.csv", index=False)

    original_set_types = [r["original_set_type"] for r in site_rows]
    subset_stats = {}
    for set_type, group in merged.groupby("set_type", sort=True):
        subset_stats[str(set_type)] = {
            "n_sites": int(len(group)),
            "n_positive": int(group["modification_status"].sum()),
            "n_reads_total": int(group["n_reads"].sum()),
        }

    summary = {
        "dataset_name": dataset_name or output_cache.name,
        "source_processed_dir": str(processed_dir.resolve()),
        "label_csv": str(label_csv.resolve()),
        "split_name": split_name,
        "min_reads": int(min_reads),
        "matched_sites_before_min_reads": int(matched_before_min_reads),
        "n_sites": int(n_sites),
        "n_positive": int(site_labels.sum()),
        "n_reads_total": int(total_reads),
        "feature_dim": 9,
        "num_positions": 3,
        "data_json_bytes": json_bytes,
        "original_set_type_counts": pd.Series(original_set_types).value_counts().to_dict(),
        "subset_stats": subset_stats,
    }
    (output_cache / "cache_meta.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2), flush=True)
    return output_cache


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--processed-dir", required=True)
    parser.add_argument("--label-csv", required=True)
    parser.add_argument("--output-cache", required=True)
    parser.add_argument("--split-name", default="Test")
    parser.add_argument("--min-reads", type=int, default=20)
    parser.add_argument("--dataset-name", default=None)
    args = parser.parse_args()
    build_external_cache(
        processed_dir=Path(args.processed_dir),
        label_csv=Path(args.label_csv),
        output_cache=Path(args.output_cache),
        split_name=args.split_name,
        min_reads=args.min_reads,
        dataset_name=args.dataset_name,
    )


if __name__ == "__main__":
    main()
