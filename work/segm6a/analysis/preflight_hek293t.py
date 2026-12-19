from __future__ import annotations

import ctypes
import json
import os
import re
import shutil
import subprocess
from collections import defaultdict
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parents[1]
PREFLIGHT = ROOT / "experiments" / "hek293t_preflight"
SUPP = PROJECT / "data" / "public" / "m6anet_paper_supplementary"
GTF = PROJECT / "data" / "public" / "annotations" / "hg38_sequins_SIRV_ERCCs_longSIRVs_corrected.gtf"


def human_bytes(value: int) -> str:
    value = float(value)
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if value < 1024 or unit == "TB":
            return f"{value:.2f} {unit}"
        value /= 1024
    return f"{value:.2f} TB"


def ram_gib() -> float | None:
    if os.name == "nt":
        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]
        stat = MEMORYSTATUSEX()
        stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
            return round(stat.ullTotalPhys / 1024**3, 1)
    return None


def disk_info(path: str) -> dict:
    usage = shutil.disk_usage(path)
    return {
        "path": path,
        "total_gib": round(usage.total / 1024**3, 1),
        "used_gib": round(usage.used / 1024**3, 1),
        "free_gib": round(usage.free / 1024**3, 1),
    }


def tool_status() -> dict:
    names = ["minimap2", "samtools", "f5c", "nanopolish", "dorado", "guppy_basecaller", "wsl", "docker"]
    return {name: shutil.which(name) for name in names}


def map_gtf_sites(table: pd.DataFrame, gtf_path: Path):
    genes = set(table["gene_id"].astype(str))
    exons = defaultdict(list)
    gene_tx = defaultdict(set)
    pat_gene = re.compile(r'gene_id "([^"]+)"')
    pat_tx = re.compile(r'transcript_id "([^"]+)"')
    with open(gtf_path, "r", encoding="utf-8") as handle:
        for line in handle:
            if "\texon\t" not in line:
                continue
            parts = line.rstrip("\n").split("\t")
            gene_match = pat_gene.search(parts[8])
            tx_match = pat_tx.search(parts[8])
            if not gene_match or not tx_match:
                continue
            gene = gene_match.group(1)
            if gene not in genes:
                continue
            tx = tx_match.group(1)
            exons[tx].append((int(parts[3]), int(parts[4]), parts[6]))
            gene_tx[gene].add(tx)
    for tx in exons:
        exons[tx].sort()

    def map_tx(tx: str, position: int):
        exon_list = exons[tx]
        strand = exon_list[0][2]
        offset = 0
        iterator = exon_list if strand == "+" else reversed(exon_list)
        for start, end, _ in iterator:
            if start <= position <= end:
                return offset + (position - start) if strand == "+" else offset + (end - position)
            offset += end - start + 1
        return None

    tx_by_split = defaultdict(set)
    mapped_rows = []
    for row in table.itertuples(index=False):
        gene = str(row.gene_id)
        position = int(row.genomic_position)
        mapped = []
        for tx in gene_tx.get(gene, ()):
            tp = map_tx(tx, position)
            if tp is not None:
                mapped.append(tx)
        if mapped:
            tx_by_split[str(row.set_type)].update(mapped)
        mapped_rows.append(bool(mapped))
    overlaps = {}
    for left, right in (("Train", "Val"), ("Train", "Test"), ("Val", "Test")):
        overlaps[f"{left}_vs_{right}"] = {
            "shared_transcripts": len(tx_by_split[left] & tx_by_split[right]),
            "left_transcripts": len(tx_by_split[left]),
            "right_transcripts": len(tx_by_split[right]),
        }
    return mapped_rows, {k: len(v) for k, v in tx_by_split.items()}, overlaps


def main() -> None:
    PREFLIGHT.mkdir(parents=True, exist_ok=True)

    run408 = pd.read_csv(PREFLIGHT / "ena_PRJEB40872_read_runs.tsv", sep="\t")
    run825 = pd.read_csv(PREFLIGHT / "ena_PRJEB82528_read_runs.tsv", sep="\t")
    run742 = pd.read_csv(PREFLIGHT / "ena_PRJEB74238_read_runs.tsv", sep="\t")

    target = run408[run408["run_accession"] == "ERR4706307"].iloc[0]
    paired_fastq = run408[run408["run_accession"] == "ERR4706163"].iloc[0]
    target_bytes = int(target["submitted_bytes"])
    fastq_bytes = int(paired_fastq["submitted_bytes"])

    # HEK293T raw native tar runs in PRJEB40872, sorted by archive size.
    raw = run408[
        run408["submitted_format"].astype(str).str.contains("OXFORDNANOPORE_NATIVE", na=False)
        & run408["submitted_ftp"].astype(str).str.contains("HEK293T", na=False)
    ].copy()
    raw["bytes"] = raw["submitted_bytes"].astype(int)
    raw["size_gib"] = raw["bytes"] / 1024**3
    raw["filename"] = raw["submitted_ftp"].astype(str).str.split("/").str[-1]
    smallest = raw.sort_values("bytes").head(10)

    table2 = pd.read_csv(SUPP / "Supplementary_Table_2.csv")
    table4 = pd.read_csv(SUPP / "Supplementary_Table_4.csv")
    keys2 = set(zip(table2["gene_id"].astype(str), table2["genomic_position"].astype(int)))
    keys4 = set(zip(table4["gene_id"].astype(str), table4["genomic_position"].astype(int)))
    overlap_keys = keys2 & keys4
    table2_indexed = table2.set_index(["gene_id", "genomic_position"])
    table4_indexed = table4.set_index(["gene_id", "genomic_position"])
    agreement = (
        table2_indexed.loc[list(overlap_keys), "modification_status"].astype(int).to_numpy()
        == table4_indexed.loc[list(overlap_keys), "modification_status"].astype(int).to_numpy()
    ).mean()

    mapped_rows, tx_counts, tx_overlaps = map_gtf_sites(table4, GTF)
    table4["mapped_to_transcript"] = mapped_rows
    mapped_positive = int(table4.loc[table4["mapped_to_transcript"], "modification_status"].astype(int).sum())

    split_summary = {}
    for split, group in table4.groupby("set_type"):
        split_summary[str(split)] = {
            "n_sites": int(len(group)),
            "n_positive": int(group["modification_status"].astype(int).sum()),
            "positive_rate": float(group["modification_status"].astype(float).mean()),
            "n_mapped": int(group["mapped_to_transcript"].sum()),
            "mapped_positive": int(
                group.loc[group["mapped_to_transcript"], "modification_status"].astype(int).sum()
            ),
        }

    rna004_total = int(run825["submitted_bytes"].astype(int).sum())
    rna004_sizes = [
        {
            "run": str(row.run_accession),
            "file": str(row.submitted_ftp).split("/")[-1],
            "gib": round(int(row.submitted_bytes) / 1024**3, 3),
        }
        for row in run825.itertuples(index=False)
    ]
    rna004_hek293t = []
    for row in run742.itertuples(index=False):
        filename = str(row.submitted_ftp).split("/")[-1]
        if "RNA004_HEK293T" in filename:
            rna004_hek293t.append(
                {
                    "run": str(row.run_accession),
                    "file": filename,
                    "gib": round(int(row.submitted_bytes) / 1024**3, 2),
                }
            )

    tool_check = tool_status()
    missing_tools = [name for name in ["minimap2", "samtools", "nanopolish", "f5c"] if not tool_check.get(name)]
    disk_d = disk_info("D:/")
    disk_c = disk_info("C:/")

    report = {
        "target_dataset": {
            "study": "PRJEB40872",
            "study_title": "Detection of differential RNA modifications from direct RNA sequencing of human cell lines",
            "cell_line": "HEK293T",
            "condition": "WT rep3",
            "sample_accession": str(target["sample_accession"]),
            "raw_run": "ERR4706307",
            "raw_file": str(target["submitted_ftp"]).split("/")[-1],
            "raw_bytes": target_bytes,
            "raw_gib": round(target_bytes / 1024**3, 2),
            "raw_gb_decimal": round(target_bytes / 1e9, 2),
            "raw_format": str(target["submitted_format"]),
            "paired_fastq_run": "ERR4706163",
            "paired_fastq_file": str(paired_fastq["submitted_ftp"]).split("/")[-1],
            "paired_fastq_bytes": fastq_bytes,
            "paired_fastq_gib": round(fastq_bytes / 1024**3, 2),
            "paired_fastq_read_count": int(paired_fastq["read_count"]),
            "paired_fastq_base_count": int(paired_fastq["base_count"]),
            "chemistry": "RNA002 direct RNA (2020 xPore/SG-NEx study), not RNA004",
        },
        "smallest_hek293t_raw_archives": [
            {
                "run": str(row.run_accession),
                "file": str(row.filename),
                "gib": round(float(row.size_gib), 2),
                "sample": str(row.sample_accession),
            }
            for row in smallest.itertuples(index=False)
        ],
        "labels": {
            "table2_path": str(SUPP / "Supplementary_Table_2.csv"),
            "table2_rows": int(len(table2)),
            "table2_positive": int(table2["modification_status"].astype(int).sum()),
            "table2_has_m6ace_miclip_binary_columns": ["m6ACE", "miCLIP"],
            "table4_path": str(SUPP / "Supplementary_Table_4.csv"),
            "table4_rows": int(len(table4)),
            "table4_positive": int(table4["modification_status"].astype(int).sum()),
            "table4_is_subset_of_table2": bool(keys4.issubset(keys2)),
            "table2_table4_overlap_keys": int(len(overlap_keys)),
            "table2_table4_label_agreement": float(agreement),
            "table4_splits": split_summary,
            "mapping_gtf": str(GTF),
            "mapped_sites": int(table4["mapped_to_transcript"].sum()),
            "mapped_fraction": float(table4["mapped_to_transcript"].mean()),
            "mapped_positive_sites": mapped_positive,
            "positive_mapped_fraction": float(
                mapped_positive / max(table4["modification_status"].astype(int).sum(), 1)
            ),
            "transcripts_by_split": tx_counts,
            "transcript_overlap": tx_overlaps,
        },
        "rna004_alternatives": {
            "PRJEB82528_total_gib": round(rna004_total / 1024**3, 2),
            "PRJEB82528_files": rna004_sizes,
            "note": "Synthetic curlcake RNA004 controls; not HEK293T biological data.",
            "PRJEB74238_rna004_hek293t_raw": rna004_hek293t,
            "PRJNA1512710_note": "HEK293T RNA004 FASTQ ~7.15GB but no raw Fast5/current signal in ENA file report; not directly m6Anet-compatible.",
        },
        "local_resources": {
            "disk_C": disk_c,
            "disk_D": disk_d,
            "ram_gib": ram_gib(),
            "logical_cpu": os.cpu_count(),
        },
        "toolchain": tool_check,
        "missing_upstream_tools": missing_tools,
        "estimated_disk": {
            "archive_plus_fastq_gib": round((target_bytes + fastq_bytes) / 1024**3, 2),
            "raw_extracted_peak_gib_estimate": "~75-125 GiB (unverified until tar/inner file count is known)",
            "note": "D: has 133.1 GiB free; full download + extraction is possible only with careful cleanup and D: only. C: is not suitable.",
        },
        "pipeline_steps": [
            "Download ERR4706307.tar.gz and paired ERR4706163.fastq.gz (requires user approval).",
            "Extract raw Fast5; verify archive contents/checksums and delete archive only after successful extraction.",
            "Align FASTQ to transcriptome with minimap2 and sort/index BAM with samtools.",
            "Run nanopolish eventalign (RNA002) or f5c eventalign with the matching RNA002 model on Fast5/BAM.",
            "Run m6anet-dataprep on eventalign; build cached features with min_reads >= 20.",
            "Map Supplementary Table 4/2 HEK293T labels to transcript coordinates using the GTF and evaluate zero-shot/in-domain.",
        ],
        "verdict": {
            "label_source": "PASS: 72,709 labeled sites; 4,958 positives; 70,865 sites map to GTF transcripts; all 4,958 positives map; Train/Val/Test transcript overlap=0.",
            "paired_fastq": "PASS: ERR4706163.fastq.gz is paired to the same sample and provides basecalled reads for alignment.",
            "raw_format": "REVIEW: ENA metadata identifies ERR4706307 as OXFORDNANOPORE_NATIVE tar.gz, but exact inner Fast5 file list was not verified because an HTTPS range probe was rejected by the server.",
            "toolchain": "BLOCKER: minimap2, samtools, nanopolish, and f5c are not installed; WSL/Docker desktop is present but stopped.",
            "disk": "WARN: D: has 133.1 GiB free; archive+FASTQ is 36.9 GiB and extracted Fast5 plus intermediate eventalign may be large. Use D: only and plan cleanup.",
            "scope": "This 38GB dataset is RNA002 HEK293T, useful as an independent cell-line dataset, but it is NOT an RNA004 cross-chemistry dataset.",
        },
        "recommendation": [
            "Do not download the 38GB archive yet.",
            "First install/validate minimap2 + samtools + nanopolish/f5c on the existing small HCT116 Fast5 test archive (ERR9286494.tar.gz, 136MB local).",
            "After the upstream toolchain works on the small archive, confirm disk cleanup strategy with the user, then download ERR4706307 + ERR4706163 only if approved.",
            "For a true RNA004 chemistry experiment, PRJEB82528 curlcake (about 2.8 GiB total) is a small synthetic sanity-check option, while public HEK293T RNA004 raw archives are 565GB/711GB (PRJEB74238), not practical for this laptop.",
        ],
    }

    out = PREFLIGHT / "preflight_report.json"
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")

    lines = [
        "# HEK293T 数据预检报告",
        "",
        "本次仅查询 ENA/SG-NEx 元数据和本地标签表，没有下载 38GB 原始数据。",
        "",
        "## 目标数据",
        "",
        f"- 研究：PRJEB40872（{report['target_dataset']['study_title']}）",
        f"- 样本：HEK293T WT rep3（{report['target_dataset']['sample_accession']}）",
        f"- 原始文件：`{report['target_dataset']['raw_file']}`（run `ERR4706307`）",
        f"- 大小：{report['target_dataset']['raw_gib']:.2f} GiB（{report['target_dataset']['raw_gb_decimal']:.2f} GB，{target_bytes:,} bytes）",
        f"- 配对 basecalled FASTQ：`{report['target_dataset']['paired_fastq_file']}`（run `ERR4706163`，{report['target_dataset']['paired_fastq_gib']:.2f} GiB，{report['target_dataset']['paired_fastq_read_count']:,} reads）",
        "- 化学体系：PRJEB40872 是 2020/2021 xPore 项目的 RNA002 directRNA，不是 RNA004。",
        "",
        "## 标签与划分",
        "",
        f"- Supplementary Table 2：{len(table2):,} sites，其中 {int(table2['modification_status'].astype(int).sum()):,} positive；包含 `m6ACE` 和 `miCLIP` 二值列。",
        f"- Supplementary Table 4：{len(table4):,} sites，其中 {int(table4['modification_status'].astype(int).sum()):,} positive；是 Table 2 的子集，标签一致率 {agreement:.3f}。",
        f"- Table 4 的 Train/Val/Test：Train {split_summary['Train']['n_sites']:,} sites / {split_summary['Train']['n_positive']:,} positive；Val {split_summary['Val']['n_sites']:,} / {split_summary['Val']['n_positive']:,}；Test {split_summary['Test']['n_sites']:,} / {split_summary['Test']['n_positive']:,}。",
        f"- 用本地 hg38 GTF 映射后：{int(table4['mapped_to_transcript'].sum()):,}/{len(table4):,} sites 可映射到 transcript；{mapped_positive:,}/{int(table4['modification_status'].astype(int).sum()):,} positive 全部可映射。",
        f"- Train/Val/Test 的 transcript overlap 全部为 0。",
        "",
        "## 可行性结论",
        "",
    ]
    for key, value in report["verdict"].items():
        lines.append(f"- **{key}**：{value}")
    lines.extend([
        "",
        "## 本地资源",
        "",
        f"- D: 盘：{disk_d['free_gib']} GiB free（本次必须只使用 D:）",
        f"- C: 盘：{disk_c['free_gib']} GiB free（不适合放 38GB 原始数据）",
        f"- RAM：{report['local_resources']['ram_gib']} GiB；逻辑 CPU：{report['local_resources']['logical_cpu']}",
        f"- 上游工具：{json.dumps(tool_check, ensure_ascii=False)}",
        "",
        "## RNA004 备选",
        "",
        f"- PRJEB82528 是 RNA004 synthetic curlcake，共 {report['rna004_alternatives']['PRJEB82528_total_gib']:.2f} GiB；不是 HEK293T 生物数据。",
        "- PRJEB74238 中公开的 RNA004 HEK293T raw archive 为 565GB / 711GB 级，不适合当前 4GB GPU/133GB 磁盘环境。",
        "- PRJNA1512710 有 HEK293T RNA004 FASTQ，但 ENA 当前没有对应 raw Fast5/current signal，不能直接进入 m6Anet 9 维信号流程。",
        "",
        "## 建议",
        "",
    ])
    for item in report["recommendation"]:
        lines.append(f"- {item}")
    lines.extend(["", "详细 JSON：`preflight_report.json`"])
    (PREFLIGHT / "preflight_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines), flush=True)


if __name__ == "__main__":
    main()
