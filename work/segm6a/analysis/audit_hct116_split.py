from __future__ import annotations

import hashlib
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "cache" / "hct116_full"
RAW_LABEL = ROOT.parents[1] / "data" / "public" / "m6Anet" / "HCT116_full_labelled" / "data.readcount.labelled"
NORM_PATH = Path(r"C:\Users\86157\miniconda3\envs\torch_env\Lib\site-packages\m6anet\model\norm_factors\norm_dict.joblib")
OUT_DIR = ROOT / "experiments" / "protocol_audit"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def coverage_summary(values: np.ndarray) -> dict:
    values = np.asarray(values)
    return {
        "min": int(values.min()),
        "median": float(np.median(values)),
        "mean": float(values.mean()),
        "max": int(values.max()),
        "n_ge_40": int((values >= 40).sum()),
        "n_ge_64": int((values >= 64).sum()),
        "n_ge_128": int((values >= 128).sum()),
    }


def compute_norm_delta(splits: tuple[str, ...], vocab: dict[str, int], norm: dict) -> dict:
    sums = np.zeros((len(vocab), 3), dtype=np.float64)
    sumsq = np.zeros((len(vocab), 3), dtype=np.float64)
    counts = np.zeros(len(vocab), dtype=np.int64)
    for split in splits:
        features = np.load(CACHE / split / "features.npy", mmap_mode="r")
        offsets = np.load(CACHE / split / "offsets.npy")
        kmer_ids = np.load(CACHE / split / "kmer_ids.npy")
        for index in range(len(kmer_ids)):
            arr = np.asarray(features[offsets[index] : offsets[index + 1]], dtype=np.float64)
            for position in range(3):
                kmer_id = int(kmer_ids[index, position])
                values = arr[:, 3 * position : 3 * position + 3]
                sums[kmer_id] += values.sum(axis=0)
                sumsq[kmer_id] += np.square(values).sum(axis=0)
                counts[kmer_id] += len(arr)

    mean = sums / np.maximum(counts[:, None], 1)
    std = np.sqrt(np.maximum(sumsq / np.maximum(counts[:, None], 1) - mean**2, 0.0))
    mean_diffs, std_diffs = [], []
    for kmer, index in vocab.items():
        ref_mean, ref_std = norm[kmer]
        mean_diffs.append(np.abs(mean[index] - np.asarray(ref_mean)))
        std_diffs.append(np.abs(std[index] - np.asarray(ref_std)))
    mean_diffs = np.stack(mean_diffs)
    std_diffs = np.stack(std_diffs)
    return {
        "splits": list(splits),
        "mean_abs_mean_delta": float(mean_diffs.mean()),
        "max_abs_mean_delta": float(mean_diffs.max()),
        "mean_abs_std_delta": float(std_diffs.mean()),
        "max_abs_std_delta": float(std_diffs.max()),
    }


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    cache_meta = json.loads((CACHE / "cache_meta.json").read_text(encoding="utf-8"))
    vocab = cache_meta["kmer_vocab"]

    raw = pd.read_csv(RAW_LABEL)
    raw_summary = {
        "rows_all": int(len(raw)),
        "rows_n_reads_ge_20": int((raw["n_reads"] >= 20).sum()),
        "set_type_counts_all": {str(k): int(v) for k, v in raw["set_type"].value_counts().items()},
        "set_type_counts_n_reads_ge_20": {
            str(k): int(v)
            for k, v in raw.loc[raw["n_reads"] >= 20, "set_type"].value_counts().items()
        },
    }

    meta = {
        split: pd.read_csv(CACHE / split / "site_meta.csv")
        for split in ("Train", "Val", "Test")
    }
    n_reads = {
        split: np.load(CACHE / split / "n_reads.npy")
        for split in ("Train", "Val", "Test")
    }
    labels = {
        split: np.load(CACHE / split / "labels.npy")
        for split in ("Train", "Val", "Test")
    }
    split_summary = {}
    for split, frame in meta.items():
        keys = list(zip(frame["transcript_id"].astype(str), frame["transcript_position"].astype(int)))
        split_summary[split] = {
            "n_sites": int(len(frame)),
            "n_positive": int(labels[split].sum()),
            "positive_rate": float(labels[split].mean()),
            "n_transcripts": int(frame["transcript_id"].nunique()),
            "duplicate_site_keys": int(len(keys) - len(set(keys))),
            "coverage": coverage_summary(n_reads[split]),
            "unique_5mers": int(frame["kmer"].astype(str).str[1:6].nunique()),
        }

    pairwise = {}
    for left, right in (("Train", "Val"), ("Train", "Test"), ("Val", "Test")):
        left_frame, right_frame = meta[left], meta[right]
        left_tx = set(left_frame["transcript_id"].astype(str))
        right_tx = set(right_frame["transcript_id"].astype(str))
        shared_tx = left_tx & right_tx
        shared_sites = set(zip(left_frame["transcript_id"].astype(str), left_frame["transcript_position"].astype(int))) & set(
            zip(right_frame["transcript_id"].astype(str), right_frame["transcript_position"].astype(int))
        )
        left_kmers = set(left_frame["kmer"].astype(str).str[1:6])
        right_kmers = set(right_frame["kmer"].astype(str).str[1:6])
        union_kmers = left_kmers | right_kmers
        right_in_shared = right_frame["transcript_id"].astype(str).isin(shared_tx)
        pairwise[f"{left}_vs_{right}"] = {
            "shared_transcripts": int(len(shared_tx)),
            "right_transcripts": int(len(right_tx)),
            "right_transcript_overlap_fraction": float(len(shared_tx) / max(len(right_tx), 1)),
            "right_sites_in_shared_transcripts": int(right_in_shared.sum()),
            "right_site_overlap_fraction": float(right_in_shared.mean()),
            "shared_exact_sites": int(len(shared_sites)),
            "shared_center_5mers": int(len(left_kmers & right_kmers)),
            "center_5mer_jaccard": float(len(left_kmers & right_kmers) / max(len(union_kmers), 1)),
        }

    norm = joblib.load(NORM_PATH)
    norm_audit = {
        "path": str(NORM_PATH),
        "sha256": sha256(NORM_PATH),
        "n_kmers": int(len(norm)),
        "official_package_source": (
            "m6Anet package default normalization factors; project code loads these "
            "read-only and does not recompute them from Train/Val/Test."
        ),
        "train_only_recompute_delta": compute_norm_delta(("Train",), vocab, norm),
        "all_splits_recompute_delta": compute_norm_delta(("Train", "Val", "Test"), vocab, norm),
    }

    transcript_independence = all(
        pairwise[key]["shared_transcripts"] == 0
        for key in ("Train_vs_Val", "Train_vs_Test", "Val_vs_Test")
    )
    site_independence = all(
        pairwise[key]["shared_exact_sites"] == 0
        for key in ("Train_vs_Val", "Train_vs_Test", "Val_vs_Test")
    )
    duplicates_clear = all(split_summary[s]["duplicate_site_keys"] == 0 for s in ("Train", "Val", "Test"))
    raw_cache_match = (
        raw_summary["rows_n_reads_ge_20"]
        == sum(split_summary[s]["n_sites"] for s in ("Train", "Val", "Test"))
    )
    verdict = (
        "PASS: transcript IDs and exact site keys are disjoint across Train/Val/Test; "
        "there are no duplicate site keys within splits; cache sizes match the raw "
        "labelled table after n_reads >= 20 filtering."
        if transcript_independence and site_independence and duplicates_clear and raw_cache_match
        else "REVIEW: one or more split-independence checks failed; inspect details before main-result claims."
    )

    output = {
        "dataset": "HCT116 full labelled (n_reads >= 20)",
        "raw_label_table": str(RAW_LABEL),
        "raw_summary": raw_summary,
        "split_summary": split_summary,
        "pairwise_checks": pairwise,
        "normalization_factors": norm_audit,
        "checks": {
            "transcript_disjoint": transcript_independence,
            "exact_site_disjoint": site_independence,
            "duplicate_site_keys_clear": duplicates_clear,
            "raw_cache_ge20_count_match": raw_cache_match,
        },
        "verdict": verdict,
    }
    out_path = OUT_DIR / "hct116_split_audit.json"
    out_path.write_text(json.dumps(output, indent=2), encoding="utf-8")

    lines = [
        "# HCT116 Split and Leakage Audit",
        "",
        f"**Verdict:** {verdict}",
        "",
        "## Split summary",
        "",
        "| Split | Sites | Positives | Positive rate | Transcripts | Duplicate site keys | Median reads | Max reads |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for split in ("Train", "Val", "Test"):
        row = split_summary[split]
        lines.append(
            f"| {split} | {row['n_sites']} | {row['n_positive']} | {row['positive_rate']:.4f} | "
            f"{row['n_transcripts']} | {row['duplicate_site_keys']} | "
            f"{row['coverage']['median']:.1f} | {row['coverage']['max']} |"
        )
    lines.extend(
        [
            "",
            "## Pairwise independence",
            "",
            "| Pair | Shared transcripts | Right transcript overlap | Right sites in shared transcripts | Shared exact sites | Shared center 5-mers |",
            "|---|---:|---:|---:|---:|---:|",
        ]
    )
    for name, row in pairwise.items():
        lines.append(
            f"| {name} | {row['shared_transcripts']} | {row['right_transcript_overlap_fraction']:.4f} | "
            f"{row['right_sites_in_shared_transcripts']} | {row['shared_exact_sites']} | {row['shared_center_5mers']} |"
        )
    lines.extend(
        [
            "",
            "## Normalization factors",
            "",
            f"- Source: `{NORM_PATH}`",
            f"- SHA256: `{norm_audit['sha256']}`",
            "- The project loads the m6Anet package normalization factors read-only and does not recompute them from the evaluation splits.",
            f"- Train-only recomputation delta: mean mean-delta={norm_audit['train_only_recompute_delta']['mean_abs_mean_delta']:.6f}, "
            f"mean std-delta={norm_audit['train_only_recompute_delta']['mean_abs_std_delta']:.6f}.",
            f"- All-splits recomputation delta: mean mean-delta={norm_audit['all_splits_recompute_delta']['mean_abs_mean_delta']:.6f}, "
            f"mean std-delta={norm_audit['all_splits_recompute_delta']['mean_abs_std_delta']:.6f}.",
            "",
            "Interpretation: the official package normalization factors are an external dependency shared by our model and m6Anet baseline. They are not exact train-only estimates from this cache, so their historical provenance cannot be proven from the package file alone; a train-only-normalization sensitivity experiment should be considered if a reviewer requests strict end-to-end split isolation.",
        ]
    )
    (OUT_DIR / "hct116_split_audit.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines), flush=True)
    print("saved", out_path, flush=True)


if __name__ == "__main__":
    main()
