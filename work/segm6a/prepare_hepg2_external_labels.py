from __future__ import annotations

import argparse
import bisect
import gzip
import json
import re
from collections import defaultdict
from pathlib import Path

import pandas as pd


def parse_chain(chain_path: Path):
    blocks_by_src = defaultdict(list)
    with gzip.open(chain_path, "rt", encoding="utf-8") as fh:
        header = None
        tpos = qpos = None
        for line in fh:
            line = line.rstrip("\n")
            if line.startswith("chain "):
                fields = line.split()
                _, _score, t_name, t_size, t_strand, t_start, t_end, q_name, q_size, q_strand, q_start, q_end, _cid = fields
                t_size = int(t_size)
                t_start = int(t_start)
                t_end = int(t_end)
                q_size = int(q_size)
                q_start = int(q_start)
                q_end = int(q_end)
                header = (t_name, t_size, t_strand, t_start, q_name, q_size, q_strand, q_start)
                tpos, qpos = t_start, q_start
                continue
            if not line or header is None:
                continue
            fields = line.split()
            size = int(fields[0])
            dt = int(fields[1]) if len(fields) > 1 else 0
            dq = int(fields[2]) if len(fields) > 2 else 0
            t_name, _t_size, t_strand, _t_start, q_name, q_size, q_strand, _q_start = header
            if size > 0:
                blocks_by_src[t_name].append((tpos, tpos + size, qpos, t_strand, q_strand, q_size, q_name))
            tpos += size + dt
            qpos += size + dq

    for blocks in blocks_by_src.values():
        blocks.sort(key=lambda item: item[0])
    starts_by_src = {chrom: [b[0] for b in blocks] for chrom, blocks in blocks_by_src.items()}
    return blocks_by_src, starts_by_src


def lift_position(pos1: int, chrom: str, blocks_by_src, starts_by_src):
    src_chrom = chrom[3:] if chrom.startswith("chr") else chrom
    blocks = blocks_by_src.get(src_chrom) or blocks_by_src.get("chr" + src_chrom)
    if not blocks:
        return []
    starts = starts_by_src.get(src_chrom) or starts_by_src.get("chr" + src_chrom)
    pos0 = int(pos1) - 1
    idx = bisect.bisect_right(starts, pos0) - 1
    hits = []
    while idx >= 0 and blocks[idx][0] <= pos0:
        t_start, t_end, q_start, t_strand, q_strand, q_size, q_name = blocks[idx]
        if pos0 < t_end:
            offset = pos0 - t_start if t_strand == "+" else t_end - 1 - pos0
            dst0 = q_start + offset if q_strand == "+" else q_size - 1 - (q_start + offset)
            hits.append((q_name, dst0 + 1))
        idx -= 1
    return sorted(set(hits))


def parse_gtf(gtf_path: Path):
    tx_exons = defaultdict(list)
    tx_meta = {}
    gene_to_tx = defaultdict(list)
    with open(gtf_path, "r", encoding="utf-8") as fh:
        for line in fh:
            if "\texon\t" not in line:
                continue
            parts = line.rstrip("\n").split("\t")
            attrs = parts[8]
            mt = re.search(r'transcript_id "([^"]+)"', attrs)
            mg = re.search(r'gene_id "([^"]+)"', attrs)
            if not mt or not mg:
                continue
            tid = mt.group(1)
            gid = mg.group(1)
            tx_exons[tid].append((int(parts[3]), int(parts[4])))
            tx_meta[tid] = (gid, parts[0], parts[6])
    for tid, exons in tx_exons.items():
        exons.sort(reverse=(tx_meta[tid][2] == "-"))
    for tid, (gid, _chrom, _strand) in tx_meta.items():
        gene_to_tx[gid].append(tid)
    return tx_exons, tx_meta, gene_to_tx


def transcript_position(tid: str, pos: int, tx_exons, tx_meta):
    strand = tx_meta[tid][2]
    cumulative = 0
    for start, end in tx_exons[tid]:
        if start <= pos <= end:
            return cumulative + (pos - start if strand == "+" else end - pos)
        cumulative += end - start + 1
    return None


def condition_is_control(condition: str) -> bool:
    return condition == "Control" or condition.startswith("Control|")


def parse_atlas(atlas_path: Path, cell_line: str):
    rows = []
    with open(atlas_path, "r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            parts = line.rstrip("\n").split(maxsplit=16)
            if len(parts) != 17 or parts[15] != cell_line:
                continue
            rows.append(
                {
                    "atlas_id": parts[0],
                    "chrom": parts[1],
                    "genomic_position": int(parts[2]),
                    "strand": parts[5],
                    "gene_name": parts[6],
                    "gene_id": parts[7],
                    "region": parts[8],
                    "gse": parts[13],
                    "technique": parts[14],
                    "cell_line": parts[15],
                    "condition": parts[16],
                }
            )
    return rows


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--atlas-table", required=True)
    parser.add_argument("--chain", required=True)
    parser.add_argument("--gtf", required=True)
    parser.add_argument("--processed-info", required=True)
    parser.add_argument("--cell-line", default="HepG2")
    parser.add_argument("--primary-gse", default="GSE121942")
    parser.add_argument("--min-reads", type=int, default=20)
    parser.add_argument("--output-csv", required=True)
    parser.add_argument("--output-json", required=True)
    args = parser.parse_args()

    blocks_by_src, starts_by_src = parse_chain(Path(args.chain))
    tx_exons, tx_meta, gene_to_tx = parse_gtf(Path(args.gtf))
    atlas_rows = parse_atlas(Path(args.atlas_table), args.cell_line)

    info = pd.read_csv(args.processed_info)
    info["transcript_id"] = info["transcript_id"].astype(str)
    info["transcript_position"] = info["transcript_position"].astype("int64")
    info = info[info["n_reads"] >= args.min_reads].copy()
    if info.duplicated(["transcript_id", "transcript_position"]).any():
        raise ValueError("processed data.info has duplicate (transcript_id, transcript_position)")
    info_pairs = set(zip(info["transcript_id"], info["transcript_position"]))

    all_hits = []
    lifted_rows = 0
    for row in atlas_rows:
        chrom = row["chrom"]
        dest = lift_position(row["genomic_position"], chrom, blocks_by_src, starts_by_src)
        dest = [(c, p) for c, p in dest if c.replace("chr", "") == chrom.replace("chr", "")]
        if dest:
            lifted_rows += 1
        for _hchrom, hpos in dest:
            for tid in gene_to_tx.get(row["gene_id"], []):
                gid, tx_chrom, tx_strand = tx_meta[tid]
                if tx_chrom.replace("chr", "") != chrom.replace("chr", "") or tx_strand != row["strand"]:
                    continue
                tx_pos = transcript_position(tid, hpos, tx_exons, tx_meta)
                if tx_pos is None:
                    continue
                pair = (tid, tx_pos)
                if pair not in info_pairs:
                    continue
                all_hits.append(
                    {
                        "atlas_id": row["atlas_id"],
                        "transcript_id": tid,
                        "transcript_position": tx_pos,
                        "gse": row["gse"],
                        "technique": row["technique"],
                        "condition": row["condition"],
                    }
                )

    all_hits_df = pd.DataFrame(all_hits)
    if all_hits_df.empty:
        raise ValueError("No m6A-Atlas sites overlap the processed data at the selected min_reads")
    all_labeled_pairs = set(zip(all_hits_df["transcript_id"], all_hits_df["transcript_position"]))
    primary_mask = (all_hits_df["gse"] == args.primary_gse) & all_hits_df["condition"].map(condition_is_control)
    primary_pairs = set(
        zip(
            all_hits_df.loc[primary_mask, "transcript_id"],
            all_hits_df.loc[primary_mask, "transcript_position"],
        )
    )

    labels = info[["transcript_id", "transcript_position", "n_reads"]].copy()
    pairs = list(zip(labels["transcript_id"], labels["transcript_position"]))
    labels["modification_status"] = [1 if p in primary_pairs else 0 for p in pairs]
    labels["set_type"] = [
        "positive" if p in primary_pairs else ("excluded_other_label" if p in all_labeled_pairs else "negative_background")
        for p in pairs
    ]

    output_csv = Path(args.output_csv)
    output_csv.parent.mkdir(parents=True, exist_ok=True)
    labels.to_csv(output_csv, index=False)

    summary = {
        "cell_line": args.cell_line,
        "primary_gse": args.primary_gse,
        "primary_condition": "Control or Control|*",
        "min_reads": int(args.min_reads),
        "atlas_rows": int(len(atlas_rows)),
        "atlas_lifted_to_hg38": int(lifted_rows),
        "atlas_transcript_pairs_matched_to_processed": int(len(all_labeled_pairs)),
        "primary_positive_pairs": int(len(primary_pairs)),
        "primary_positive_unique_atlas": int(
            all_hits_df.loc[primary_mask, "atlas_id"].nunique()
        ),
        "all_labeled_pairs": int(len(all_labeled_pairs)),
        "excluded_other_label_pairs": int((labels["set_type"] == "excluded_other_label").sum()),
        "negative_background_pairs": int((labels["set_type"] == "negative_background").sum()),
        "processed_sites_min_reads": int(len(info)),
        "processed_reads_min_reads": int(info["n_reads"].sum()),
    }
    output_json = Path(args.output_json)
    output_json.parent.mkdir(parents=True, exist_ok=True)
    output_json.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2), flush=True)
    print("saved", output_csv, flush=True)


if __name__ == "__main__":
    main()
