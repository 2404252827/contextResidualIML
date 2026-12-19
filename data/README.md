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

## 5. HepG2 外部验证数据

### SG-NEx HepG2 directRNA replicate 6 run 1

`public/m6Anet/SGNex_HepG2_directRNA_replicate6_run1`

- 来源：SG-NEx HepG2 directRNA replicate 6 run 1 的 processed m6Anet 数据
- `data.info`：约 65.8 MB
- `data.json`：2,448.4 MB
- 筛选 `n_reads >= 20`：247,181 个位点，19,918,118 条 read
- 用途：HCT116 训练模型的零样本跨细胞系外部验证

### m6A-Atlas 标签与坐标转换

`public/external_candidates/m6A_Atlas/`

- `m6A_Human_Basic_Site_Information.zip`
- 解压后的 `m6A_H.sapiens_basical_information.txt`（m6A-Atlas 人类基础位点表，hg19 坐标）

`public/external_candidates/liftover/hg19ToHg38.over.chain.gz`：UCSC hg19→hg38 坐标转换链文件（225 KB）。

最终使用 **GSE121942 Control**（HepG2 miCLIP）作为外部标签：686 个 positive transcript pairs，匹配 5 个负样本/正样本后得到 4,116 个 external sites。

## 6. 原始 HCT116 数据

`public/SG-NEx/ERR9286494.tar.gz`：原始 FAST5 数据。

`public/SG-NEx/ERR9286494/`：配套 FASTQ 和 transcriptome BAM。

## 7. 已清理的候选数据

以下候选数据因覆盖度不足、标签无信号或未被采用而删除，避免项目堆积：

- A549 rep5/rep6 候选 `data.info`/`data.readcount`：`n_reads >= 20` 阳性位点分别仅 50 / 227
- GSE73405 HepG2 标签集及对应 cache/结果：与 HepG2 特征无关联，改用 GSE121942
- m6A-Atlas 相对甲基化表：未用于最终标签
- HEK293T/Arabidopsis 标签表：未采用
