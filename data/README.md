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

## 5. HCT116 外部验证 processed 数据

`public/m6Anet/SGNex_Hct116_directRNA_replicate4_run3_full`

- 来源：SG-NEx HCT116 direct RNA replicate 4 run 3 的 processed m6Anet 数据
- 与训练来源 replicate 3 run 1 相互独立，用于 cross-run 外部验证
- `data.json`：约 2.56 GB
- `data.info`：约 67 MB
- `data.index`：约 64 MB
- `data.readcount`：约 35 MB

与 `HCT116_full_labelled/data.readcount.labelled` 按 `(transcript_id, transcript_position)` 匹配并筛选 `n_reads >= 20` 后，得到 138,652 个位点（阳性 6,548）和 16,800,047 条 read。原始 split 分布：Train 94,923 / Val 23,952 / Test 19,777。

## 6. 外部验证标签表

`public/external_validation/`

- `HEK293T_Table2_m6ACE_labels.csv`：75,369 行，5,044 正样本
- `HEK293T_Table4_split_labels.csv`：72,709 行，4,958 正样本，含 Train/Val/Test
- `Arabidopsis_VIRC_Table5_labels.csv`：379,679 行，5,950 正样本，含 Train/Val/Test

这些表为 genomic coordinate 级别标签，尚无 read-level processed m6Anet `data.json`，不能直接输入当前模型；用于后续跨细胞系/跨 chemistry 验证的数据获取和映射准备。

## 7. 原始 HCT116 数据

`public/SG-NEx/ERR9286494.tar.gz`：原始 FAST5 数据。

`public/SG-NEx/ERR9286494/`：配套 FASTQ 和 transcriptome BAM。
