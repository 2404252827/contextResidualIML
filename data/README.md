# 数据说明

当前只保留完整、可用于正式复现和后续建模的数据。

## 1. 完整 processed m6Anet 数据

`public/m6Anet/SGNex_Hct116_directRNA_replicate3_run1_full`

- 来源：SG-NEx HCT116 direct RNA replicate 3 run 1 processed m6Anet 数据
- `data.json`：约 1.56 GB
- `data.index`：约 58 MB
- `data.readcount`：约 32 MB
- 用途：完整 m6Anet 输入源数据

## 2. 完整 HCT116 labelled 数据

`public/m6Anet/HCT116_full_labelled`

- `data.json`：约 1.12 GB
- `data.index`
- `data.readcount.labelled`：read 数、m6A 标签和 train/val/test 划分
- `data.info.labelled`
- `HCT116_genomic_to_transcript_mapping.csv`
- `train_config.toml`

筛选 `n_reads >= 20` 后：

- Train：84,259
- Val：21,433
- Test：17,559
- 阳性位点：Train 3,887，Val 969，Test 734

## 3. 论文补充表

`public/m6anet_paper_supplementary`

完整保留 Supplementary Table 1–7，包括 HCT116、HEK293T、Arabidopsis/KO 相关预测和标签数据。

## 4. 注释文件

`public/annotations/hg38_sequins_SIRV_ERCCs_longSIRVs_corrected.gtf`

用于基因组坐标到转录本坐标的映射。

## 5. 外部验证标签表

`public/external_validation/`

- `HEK293T_Table2_m6ACE_labels.csv`：75,369 行，5,044 正样本
- `HEK293T_Table4_split_labels.csv`：72,709 行，4,958 正样本，含 Train/Val/Test
- `Arabidopsis_VIRC_Table5_labels.csv`：379,679 行，5,950 正样本，含 Train/Val/Test

这些表为 genomic coordinate 级别标签，尚无 read-level processed m6Anet `data.json`，不能直接输入当前模型；用于后续跨细胞系/跨 chemistry 验证的数据获取和映射准备。

## 6. 原始 HCT116 数据

`public/SG-NEx/ERR9286494.tar.gz`：原始 FAST5 数据。

`public/SG-NEx/ERR9286494/`：配套 FASTQ 和 transcriptome BAM。

## 7. 外部验证候选数据集调研文件

以下是筛选第二数据集时保留的候选文件；HepG2 尚未下载 `data.json`，等待用户确认：

- `public/external_candidates/m6A_Atlas/`：m6A-Atlas 人类基础位点表与相对甲基化表
- `public/external_candidates/liftover/hg19ToHg38.over.chain.gz`：hg19→hg38 坐标转换文件（225 KB）
- `public/m6Anet/SGNex_HepG2_directRNA_replicate6_run1/data.info`：HepG2 rep6 元数据（69 MB）；`n_reads >= 20` 有 247,181 个位点，m6A-Atlas HepG2 GSE73405 Control 子集匹配到 2,148 个 positive transcript pairs
- A549 rep5/rep6 覆盖度不足的候选元数据已删除
