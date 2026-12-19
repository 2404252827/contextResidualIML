# m6Anet 项目状态

更新时间：2026-12-19

## 项目目标

以 m6Anet 为强 baseline，构建 context-aware residual MIL m6A detection 模型，最终形成方法论文。

## 项目定位

ContextResidualMIL 是在 m6Anet read-level MIL 框架上的 context-aware 扩展模型，而不是完全脱离 m6Anet、全由本项目从零设计的全新架构。

- 继承 m6Anet 的输入形式、read-level MLP 编码器和 noisy-OR 聚合思想
- 新增 9 维位置对比特征、motif embedding、3 位置 soft segmentation、read-context Transformer、attention/多统计量聚合和残差校准；consistency 保留为辅助训练正则项
- 当前冻结最终配置为 `configs/context_residual_final_v2.yaml`（position-contrast final）；不加载 m6Anet 预训练权重，所有分支端到端随机初始化，但结构上仍保留 m6Anet-compatible read branch
- 论文中应表述为 “a context-aware residual extension of m6Anet”，不要表述为完全独立发明的新框架

## 环境

- 项目目录：`D:\Program_projects\m6Anet`
- conda 环境：`torch_env`
- Python 3.10
- PyTorch 2.5.1 + CUDA 11.8
- GPU：NVIDIA GeForce RTX 3050 Laptop GPU，4 GB
- m6Anet：1.1.1

## 当前数据

### 完整 labelled 数据

`data\public\m6Anet\HCT116_full_labelled`

筛选 `n_reads >= 20` 后：

- Train：84,259
- Val：21,433
- Test：17,559
- 阳性：Train 3,887，Val 969，Test 734

划分直接使用 `data.readcount.labelled` 中的 `set_type`，不另建 splits.csv。

### 外部验证数据（HepG2 replicate 6 run 1）

`data\public\m6Anet\SGNex_HepG2_directRNA_replicate6_run1` 是 SG-NEx HepG2 directRNA replicate 6 run 1 的 processed m6Anet 数据，已下载 `data.info` 与 `data.json`（2,448.4 MB）。全量 `n_reads >= 20` 位点为 247,181 个，共 19,918,118 条 read。

外部标签来自 m6A-Atlas 人类基础位点表（hg19），通过 `hg19ToHg38.over.chain.gz` 转换到 hg38，再用 hg38 GTF 映射到 transcript 坐标。主标签采用 **GSE121942 Control**（明确为 HepG2 细胞的 miCLIP 数据）：

- GSE121942 Control 匹配到 `n_reads >= 20` 的 positive transcript pairs：**686**（538 个 unique atlas sites）
- 按中心 5-mer + read 数区间为每个 positive 匹配 5 个 negative：3,430 个 matched negatives
- matched 外部评估集：4,116 个位点（686 positive + 3,430 negative），cache 位于 `work\segm6a\cache\hepg2_gse121942_matched`

说明：此前尝试的 GSE73405 标签与 HepG2 特征之间几乎没有信号（单特征 AUC 约 0.49–0.50），已判定不适用于本 HepG2 外部验证，相关 cache、标签文件和结果已删除。

### 其他数据

- 训练来源 processed m6Anet：`data\public\m6Anet\SGNex_Hct116_directRNA_replicate3_run1_full`
- 外部验证 processed m6Anet：`data\public\m6Anet\SGNex_HepG2_directRNA_replicate6_run1`
- 外部验证标签来源：`data\public\external_candidates\m6A_Atlas`（基础位点表）
- 坐标转换文件：`data\public\external_candidates\liftover\hg19ToHg38.over.chain.gz`
- 论文补充表：`data\public\m6anet_paper_supplementary`
- 参考 GTF：`data\public\annotations\hg38_sequins_SIRV_ERCCs_longSIRVs_corrected.gtf`
- 原始 FAST5/FASTQ/BAM：`data\public\SG-NEx`

## 已完成

### 1. m6Anet 完整 50 epoch 复现

结果目录：`results\m6anet_train_full_50epoch`

| Checkpoint 选择方式 | Test ROC AUC | Test PR AUC |
|---|---:|---:|
| `avg_loss` 最佳模型 | 0.9067 | 0.4701 |
| `roc_auc` 最佳模型 | 0.9122 | 0.4598 |
| `pr_auc` 最佳模型 | 0.9078 | 0.4566 |

注意：不存在单一 checkpoint 同时取得 0.9122 ROC AUC 和 0.4701 PR AUC。

### 2. DataLoader 与完整数据缓存

文件：

- `work\segm6a\datasets\hct116_dataset.py`
- `work\segm6a\datasets\cached_hct116_dataset.py`
- `work\segm6a\datasets\__init__.py`
- `work\segm6a\tests\test_dataloader.py`

缓存目录：`work\segm6a\cache\hct116_full`，约 383 MB。每个 site 最多采样 20 条 read，输入特征形状为 `[B, 20, 9]`。

### 3. 固定窗口 MIL baseline（5-seed 同协议）

代码：

- `work\segm6a\models\baseline_fixed_window.py`
- `work\segm6a\train_baselines_cached.py`
- `work\segm6a\evaluate_baseline_ensemble.py`
- `work\segm6a\run_baselines_cached_5seed.ps1`

当前论文用结果使用与主模型一致的缓存数据和评估协议：seeds 42–46，每个模型训练 5 epochs，随机 20-read view，5 个 checkpoint × 5 个 view 做概率平均，在 3 个评估 view seed（42、123、2024）上汇总；所有方法使用同一 HCT116 Test split。

结果目录：

- `work\segm6a\experiments\baseline_mlp_cached_5seed\`
- `work\segm6a\experiments\baseline_cnn_cached_5seed\`

| 模型 | 单模型 ROC | 单模型 PR | Ensemble ROC | Ensemble PR | Ensemble F1 | Ensemble MCC |
|---|---:|---:|---:|---:|---:|---:|
| Fixed-window MLP MIL | 0.8257 ± 0.0050 | 0.3000 ± 0.0087 | 0.8251 ± 0.0010 | 0.3032 ± 0.0030 | 0.3659 ± 0.0078 | 0.3411 ± 0.0045 |
| Fixed-window CNN MIL | 0.8382 ± 0.0008 | 0.2909 ± 0.0049 | 0.8385 ± 0.0014 | 0.2935 ± 0.0041 | 0.3548 ± 0.0042 | 0.3259 ± 0.0041 |

早期 `work\segm6a\experiments\baseline_mlp\`、`baseline_cnn\` 是单 seed + strided sampling 的历史结果（MLP ROC 0.7606 / PR 0.2445；CNN ROC 0.8455 / PR 0.3562），协议与当前主实验不一致，仅作历史对照，不进入论文主表。

### 4. 正式主模型：ContextResidualMIL

正式主配置：`work\segm6a\configs\context_residual_final.yaml`

核心代码：

- `work\segm6a\models\context_residual_mil.py`
- `work\segm6a\train_context_residual.py`
- `work\segm6a\evaluate_context_model.py`
- `work\segm6a\evaluate_context_ensemble.py`
- `work\segm6a\run_final_ablation.ps1`
- `work\segm6a\summarize_final_ablation.py`

模型流程：

```text
site bag [B, 20, 9]
-> m6Anet-compatible read branch
-> motif embedding + 3 位置 soft segmentation
-> read-context Transformer
-> attention pooling 与多统计量聚合
-> noisy-OR
-> 基于 base site logit 的残差修正 delta
-> site probability
```

主配置关键设置：

- 不加载 m6Anet checkpoint，基础分支与新增分支一起从零训练
- 直接使用 m6Anet 风格归一化特征
- use_segmentation：true
- use_transformer：true
- consistency_weight：0.05
- aux_seg_weight：0.1
- residual_reg：0.0001

### 5. 最终 5-seed 主模型结果

统一评估协议：

- seeds：42、43、44、45、46
- 每个 checkpoint：5 个独立 20-read view
- ensemble：5 个 seed checkpoint × 5 个 view，在 3 个评估 view seed 上汇总

最终主模型：

- 单模型：ROC AUC **0.9300 ± 0.0022**，PR AUC **0.5123 ± 0.0061**
- Ensemble：ROC AUC **0.9379 ± 0.0008**，PR AUC **0.5306 ± 0.0022**

相对同一评估协议下的 m6Anet：

- ROC AUC：0.9379 vs 0.9198，**+0.0181**
- PR AUC：0.5306 vs 0.4833，**+0.0473**，相对提升约 **9.8%**
- Paired bootstrap（seed-42 ensemble 预测，1,000 次）：ΔPR = **+0.0492**，95% CI **[+0.0309, +0.0674]**，P(ΔPR>0) = **1.000**；ΔROC = **+0.0178**，95% CI **[+0.0129, +0.0237]**

### 6. 最终论文级消融（5 seeds）

结果目录：

- `work\segm6a\experiments\final_ablation\summary.md`
- `work\segm6a\experiments\final_ablation\summary.json`
- `work\segm6a\experiments\final_ablation\summary.csv`

| 变体 | 单模型 ROC | 单模型 PR | Ensemble ROC | Ensemble PR | ΔEns PR vs Main | Bootstrap ΔPR 95% CI | P(ΔPR>0) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **ContextResidualMIL (final)** | **0.9300 ± 0.0022** | **0.5123 ± 0.0061** | **0.9379 ± 0.0008** | **0.5306 ± 0.0022** | 0.0000 | — | — |
| w/o segmentation | 0.9291 ± 0.0027 | 0.5083 ± 0.0073 | 0.9362 ± 0.0008 | 0.5240 ± 0.0042 | -0.0066 | [-0.0132, -0.0015] | 0.008 |
| w/o Transformer | 0.9289 ± 0.0030 | 0.5138 ± 0.0134 | 0.9349 ± 0.0010 | 0.5237 ± 0.0047 | -0.0069 | [-0.0163, -0.0012] | 0.010 |
| w/o consistency | 0.9292 ± 0.0024 | 0.5093 ± 0.0062 | 0.9375 ± 0.0008 | 0.5283 ± 0.0027 | -0.0023 | [-0.0042, -0.0011] | 0.000 |

结论：

1. Segmentation 分支有稳定正贡献：去掉后 ensemble PR 下降 0.0066，bootstrap CI 完全小于 0。
2. Read-context Transformer 对 ensemble 有稳定正贡献：去掉后 ensemble PR 下降 0.0069，bootstrap CI 完全小于 0。
3. Consistency 有较小但方向稳定的正贡献：去掉后 ensemble PR 下降 0.0023，bootstrap CI 完全小于 0。
4. 所有变体的最优 checkpoint 都出现在 epoch ≤ 5，平均最优 epoch 为 3.4。

### 7. 论文级主表、统计与补充分析（2026-12-19）

汇总脚本：`work\segm6a\build_paper_statistics.py`

输出：

- `work\segm6a\experiments\final_analysis\official_m6anet_reference.json`
- `work\segm6a\experiments\final_analysis\official_m6anet_reference.npz`
- `work\segm6a\experiments\final_analysis\paper_statistics.json`
- `work\segm6a\experiments\final_analysis\paper_statistics.md`

#### 统一主表

m6Anet 使用官方 50 epoch 复现的 `avg_loss` checkpoint（1 个模型 × 5 个 view）；固定窗口 MLP/CNN 与 ContextResidualMIL 使用 5 个训练 seed × 5 个 view。所有方法均在同一 HCT116 Test split（17,559 sites，734 positive）上评估。5-seed 方法的单模型列为 5 个训练 seed 的 mean ± s.d.；m6Anet 单模型/ensemble 列及所有 ensemble 列为 3 个评估 view seed 的 mean ± s.d.。阈值指标使用验证集选择的阈值。

| 方法 | 单模型 ROC | 单模型 PR | Ensemble ROC | Ensemble PR | Ensemble Precision | Ensemble Recall | Ensemble F1 | Ensemble MCC |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| m6Anet（官方 `avg_loss`） | 0.9198 ± 0.0007 | 0.4833 ± 0.0040 | 0.9198 ± 0.0007 | 0.4833 ± 0.0040 | 0.5054 ± 0.0157 | 0.5309 ± 0.0097 | 0.5177 ± 0.0054 | 0.4963 ± 0.0059 |
| Fixed-window MLP MIL | 0.8257 ± 0.0050 | 0.3000 ± 0.0087 | 0.8251 ± 0.0010 | 0.3032 ± 0.0030 | 0.3874 ± 0.0265 | 0.3497 ± 0.0341 | 0.3659 ± 0.0078 | 0.3411 ± 0.0045 |
| Fixed-window CNN MIL | 0.8382 ± 0.0008 | 0.2909 ± 0.0049 | 0.8385 ± 0.0014 | 0.2935 ± 0.0041 | 0.3439 ± 0.0034 | 0.3665 ± 0.0098 | 0.3548 ± 0.0042 | 0.3259 ± 0.0041 |
| **ContextResidualMIL (final)** | **0.9300 ± 0.0022** | **0.5123 ± 0.0061** | **0.9379 ± 0.0008** | **0.5306 ± 0.0022** | **0.5584 ± 0.0116** | **0.5441 ± 0.0366** | **0.5504 ± 0.0127** | **0.5315 ± 0.0124** |

#### Paired bootstrap（final vs m6Anet）

基于 seed-42 ensemble 预测、1,000 次配对 bootstrap：

- ΔROC = +0.0178，95% CI [+0.0129, +0.0237]，P(ΔROC>0) = 1.000
- ΔPR = +0.0492，95% CI [+0.0309, +0.0674]，P(ΔPR>0) = 1.000

#### Coverage-stratified 分析

按每个位点的有效 read 数分 4 层（final vs m6Anet）：

| Coverage | Sites | Pos | final ROC / PR | m6Anet ROC / PR |
|---|---:|---:|---:|---:|
| 20–49 | 7,783 | 328 | 0.9523 / 0.5594 | 0.9380 / 0.5163 |
| 50–99 | 5,375 | 193 | 0.9346 / 0.5211 | 0.9117 / 0.4589 |
| 100–199 | 2,481 | 146 | 0.9297 / 0.5553 | 0.9076 / 0.5019 |
| 200+ | 1,920 | 67 | 0.9023 / 0.5681 | 0.8852 / 0.5024 |

每个 coverage 层中 final 的 PR 均高于 m6Anet；完整 MLP/CNN 分层结果见 `paper_statistics.md`。

#### 校准分析（10 bins）

| 方法 | Brier | ECE |
|---|---:|---:|
| ContextResidualMIL (final) | 0.0717 | 0.1450 |
| m6Anet | 0.0813 | 0.1666 |
| Fixed-window MLP MIL | 0.1292 | 0.2728 |
| Fixed-window CNN MIL | 0.1310 | 0.2879 |

说明：coverage 与校准目前基于各方法 seed-42 ensemble 的 test 概率计算；论文正文使用时应保持与主表一致的 seed 口径。

### 8. k-mer segmentation 探索

- 代码：`work\segm6a\models\kmer_segmentation_mil.py`、`work\segm6a\train_kmer_segmentation.py`
- `kmer_segmentation_smoke`：1 epoch，Test ROC AUC 0.9005，Test PR AUC 0.4270
- `kmer_segmentation_mil`：目前只有 `best_model.pt`，没有完整训练指标和日志

该方向目前为探索性分支，不是当前主线。

### 9. HepG2 外部验证（v1 历史零样本结果）

注：本节保留 v1 全量 external matched 结果；当前冻结 v2 的全量 external matched 与 5-seed HepG2 结果见第 14 节。

评估对象：当时最终 5 个 `context_residual_final` checkpoint 与 m6Anet `avg_loss.pt`，均在 HCT116 上训练，**不在 HepG2 上微调**。每个模型 5 个 20-read view，3 个评估 view seed（42、123、2024），在 HepG2 GSE121942 Control matched 集（4,116 sites，686 positive）上比较：

| 模型 | ROC AUC | PR AUC |
|---|---:|---:|
| ContextResidualMIL ensemble | 0.5374 ± 0.0012 | 0.1808 ± 0.0009 |
| m6Anet（同协议） | 0.5310 ± 0.0021 | 0.1807 ± 0.0007 |
| Δ（ensemble − m6Anet） | +0.0064 | +0.0000，bootstrap 95% CI [-0.0050, +0.0064] |

结果解读：

1. 同一条评估代码在 HCT116 Test 上得到 ensemble ROC 0.9370 / PR 0.5298（m6Anet 0.9192 / 0.4809），说明评估流程本身正确。
2. 在 HepG2 上，模型和 m6Anet 都接近随机水平（matched 集正例率约 16.7%，PR 接近 0.18）；最终模型相对 m6Anet 的 ROC 有小幅方向性提升，但 PR 没有提升且置信区间跨 0。
3. 因此当前结果是**负面的零样本跨细胞系泛化结果**：HCT116 内部的高性能没有可靠迁移到 HepG2，不能据此宣称模型具有稳健跨细胞系泛化能力。
4. 诊断显示特征尺度问题不大：HCT116 与 HepG2 归一化后的 9 维特征分布接近；GSE121942 标签与 HepG2 位点的中心 5-mer 一致率 99.9%。失败更可能来自细胞系/测序 run 域差异、HCT116-only 训练和 miCLIP 标签噪声，而不是数据读取或坐标映射错误。

失败路径的打分与清理：

- GSE73405 标签集：与特征无关联（单特征 AUC 约 0.49–0.50），已删除对应 cache、标签与评估结果。
- A549 rep5/rep6：`n_reads >= 20` 分别仅 50 / 227 个 positive transcript pairs，覆盖度不足，已删除候选元数据。
- HEK293T/Arabidopsis 标签表：未采用，已删除。
- m6A-Atlas 相对甲基化表：未使用，已删除；仅保留基础位点表和坐标转换链文件。

### 10. m6ACE/miCLIP 与 RNA004 公开数据排查（2026-12-19）

为寻找与 m6ACE-seq、miCLIP、RNA004 对应的可用外部数据，完成了公开来源与文件大小调查：

- **xPore HEK293T 最小数据（不兼容，已删除）**：下载并检查 `HEK293T-WT-rep3.tar.gz`（707,471,007 bytes，MD5 校验通过）和 `m6ACE-Seq.csv`（3,321,936 bytes）。tar 内只有 xPore 自己的 `data.json`、`eventalign.index`、`data.index`、`data.readcount`、`data.log`；xPore `data.json` 是 **gene-level（ENSG）+ genomic position + 每个 read 仅一个 event mean** 的格式，不包含 `eventalign.txt`，也不包含 m6Anet 所需的 transcript-level 9 维特征（3 positions × mean/std/dwell）。因此不能直接转为 `ContextResidualMIL` 输入，相关 707 MB 下载和提取文件已删除。
- **RNA004**：SG-NEx/ENA `PRJEB40872` 的 HEK293T raw Fast5 最小 replicate 约 38 GB，不采用；ENA `PRJEB82528` 的 RNA004 curlcake 只有 m6A（503 MB）+ unmodified（230 MB）原始 basecalled Fast5，需额外预处理，当前没有可直接使用的 RNA004 m6Anet `data.json`；m6Anet v2.1 只提供 RNA004 模型权重，不附带特征数据；`PRJEB115320` 有相关研究描述但 ENA API 暂无公开 runs。
- **m6ACE-seq / miCLIP**：本地已有 m6Anet 补充表 Table 2/4 的 HEK293T m6ACE、miCLIP 和 modification_status 标签，以及 m6A-Atlas 人类位点表；但缺少与这些标签匹配的 read-level 特征。xPore 记录中的 `m6ACE-Seq.csv` 可作标签源，但其 tar 数据无法提供 m6Anet 9 维特征。

结论：当前没有找到能直接运行 `ContextResidualMIL` 的 m6ACE-seq/miCLIP/RNA004 processed 特征数据。后续若继续，应优先寻找公开的 `eventalign.txt` 或已处理好的 m6Anet 特征；在用户确认前不下载新的数据。

### 11. HepG2 域内训练 pilot（2026-12-19，历史）

注：本节记录最早的 1-seed pilot；其结论已由第 13 节的 5-seed 系统泛化分析取代，正式论文口径以第 13 节为准。

为区分“零样本域偏移”和“模型不能在第二套数据上学习”，使用已有 HepG2 数据做了一个 1-seed pilot（不下载新数据）：

- 按 transcript 划分 Train / Val / Test，transcript 集合严格不相交；
- 每个 split 使用正样本 + 5 个匹配负样本（中心 5-mer + read 数区间，优先同 transcript）；
- Train：2,880 sites（480 positive）；Val：618（103 positive）；Test：618（103 positive）；
- ContextResidualMIL 与 m6Anet 均训练 10 epochs，训练数据、切分和评估 Test 完全一致；
- 模型配置使用最终 ContextResidualMIL 主配置，m6Anet 使用官方 `prod_pooling.toml` + `ImbalanceOverSampler`。

| 评估设置 | ContextResidualMIL ROC / PR | m6Anet ROC / PR |
|---|---:|---:|
| HCT116 零样本（同一批 HepG2 Test） | 0.5540 / 0.1887 | 0.5324 / 0.1799 |
| HepG2 域内训练（10 epochs，1 seed） | **0.6557 / 0.2615** | 0.5561 / 0.2164 |

域内训练后 ContextResidualMIL 相对 m6Anet 的增量：ROC +0.0996，PR +0.0450；PR 的 bootstrap 95% CI 为 [-0.0104, +0.1228]，置信区间跨 0。结果说明：

1. 零样本失败至少部分是域偏移：在 HepG2 上训练后两个模型都提升。
2. 当前 pilot 下 ContextResidualMIL 学得更快/更好，但由于只有 1 seed、103 个 test positives，且 m6anet 的验证指标在 epoch 10 仍在上升，这只能作为探索性信号，不能作为最终论文结论。
3. 如果继续，应扩展到 3–5 seeds、延长/统一训练预算并报告 mean ± std；否则可以把 HepG2 负结果作为 limitation。

### 12. 性能补强探索：位置对比特征、信号增强与更多 read（2026-12-19）

针对“模型提升是否还可以进一步增强”的问题，我们在不改变主架构的前提下探索了三类低侵入式改动，统一使用 HCT116 cache、20-read view（除非特别说明）、相同训练/验证/测试划分和相同五 seed 协议。

1. **位置对比特征（position contrast，已验证）**：对每条 read 的 3 个位置 × 3 个电流统计量，计算 center−left（3 维）、center−right（3 维）和 left−right（3 维）共 9 维对比特征；将其加入 Transformer read token，并把其 bag mean/std（18 维）加入 site MLP。模型参数量从 141,687 增加到 144,855。旧 checkpoint 在 `use_contrast=false` 下仍保持兼容。
2. **数据/信号增强（已验证，不单独保留）**：在训练 batch 上加入高斯噪声 0.03、随机 scale 0.02、随机 shift 0.02 和左右 flank dropout 0.05；只在训练时启用。
3. **更多 read（已验证，未直接采用）**：先做推理阶段 R=20/40/64/128 筛查，再做匹配的 R=40 训练（`max_reads=40`）。

Seed-42 单模型对照（5 个 eval view，validation 选阈值）：

| 配置 | ROC AUC | PR AUC | Accuracy | F1 | MCC | 结论 |
|---|---:|---:|---:|---:|---:|---|
| 原 final seed 42 | 0.92754 | 0.51716 | 0.96133 | 0.53841 | 0.51823 | 基线 |
| 仅数据增强 | 0.92994 | 0.52000 | 0.96013 | 0.53887 | 0.51836 | 有小幅增益 |
| **仅位置对比** | **0.93173** | **0.52374** | **0.96372** | **0.54271** | **0.52471** | **单 seed 最佳 PR/F1/MCC** |
| 位置对比 + 数据增强 | 0.93105 | 0.52120 | 0.96361 | 0.53929 | 0.52138 | 增强没有叠加收益 |
| 位置对比 + 40-read 训练 | 0.93468 | 0.51523 | 0.96281 | 0.54431 | 0.52511 | ROC 提升，但 PR 下降 |

五 seed（42–46）位置对比候选结果：单模型均值 ROC AUC **0.93224 ± 0.00110**、PR AUC **0.52037 ± 0.00856**、Accuracy **0.96258 ± 0.00252**、F1 **0.54611 ± 0.00622**、MCC **0.52810 ± 0.00578**；5-model × 5-view ensemble 为 ROC AUC **0.93902 ± 0.00104**、PR AUC **0.53694 ± 0.00224**、Accuracy **0.96399 ± 0.00125**、F1 **0.55322 ± 0.00889**、MCC **0.53554 ± 0.00741**。与原 final ensemble（ROC 0.93792 / PR 0.53060 / F1 0.55044 / MCC 0.53154）相比，PR +0.00634、F1 +0.00278、MCC +0.00400；与原 final 单模型均值相比，PR +0.00806、F1 +0.01180、MCC +0.01283。相对于 m6Anet（ROC 0.91979 / PR 0.48329），位置对比候选的 paired bootstrap（首个 view seed，1,000 次）为 ΔPR AUC **+0.05475**（95% CI +0.03818 至 +0.07188），ΔROC AUC **+0.01868**（95% CI +0.01317 至 +0.02434）；置换检验方向一致。

更多 read 的推理筛查在 `n_reads >= 128` 的共同 3,208 个测试位点上，ContextResidualMIL 的 PR AUC 随 R=20/40/64/128 为 0.5425/0.5312/0.5104/0.3940，m6Anet 为 0.5055/0.5445/0.5486/0.5502；直接增加推理 read 数并非稳定增益，且 R=40 匹配训练的 ROC 提升没有转化为 PR 提升。因此保留：**位置对比特征作为性能补强方案；数据增强不叠加，40-read 训练不作为默认配置**。第 14 节进一步完成了位置对比版本的完整一因子消融，并将其冻结为 v2 最终主模型。

结果与代码：`work/segm6a/configs/exp_contrast.yaml`、`work/segm6a/analysis/screen_more_reads.py`、`work/segm6a/experiments/extension_search/extension_summary.md`、`work/segm6a/experiments/extension_search/ensemble_exp_contrast.json`。项目主模型已在第 14 节冻结为 `context_residual_final_v2.yaml`；旧 `context_residual_final.yaml` 仅作为 v1 历史参考。按用户要求，论文主表暂不修改。

### 13. HepG2 系统泛化分析（v1, 5 seeds，2026-12-19，历史）

注：本节记录 v1（无位置对比）的 5-seed 分析；当前冻结 v2 的 HepG2 matched 与 natural-prevalence 结果见第 14 节。

此前 HepG2 只有 1-seed pilot；本轮扩展为 5-seed、5-view、3-evaluation-view-seed 的系统分析，目标是把“零样本失败”拆分为域偏移、目标域可学习性和训练稳定性三部分。

- 数据与划分：同一个 HepG2 pilot cache，Train 2,880 sites（480 positive），Val 618（103 positive），Test 618（103 positive）；transcript-level 严格不相交，正样本按中心 5-mer + read 数区间匹配 5 个负样本。
- 训练：ContextResidualMIL 使用 `context_pilot.yaml`，m6Anet 使用与其官方实现等价的 cached 训练流程（read-level encoder、motif embedding、sigmoid-product pooling、ImbalanceOverSampler；与官方模型前向在相同权重下最大绝对差为 0.0）；两者均使用 seeds 42–46、10 epochs。每个 checkpoint 在 5 个独立 20-read view 上评估，ensemble 汇总 5 个训练 seed × 5 个 view，并在 view seeds 42、123、2024 上报告均值 ± 标准差。
- 阈值：域内指标使用 HepG2 validation 选出的阈值；零样本主比较使用阈值无关的 ROC AUC / PR AUC（固定 0.5 阈值仅作诊断，不进入主结论）。

| 评估设置 | 模型 | ROC AUC | PR AUC | Accuracy | F1 | MCC |
|---|---|---:|---:|---:|---:|---:|
| HCT116 → HepG2 零样本 | ContextResidualMIL | 0.5540 ± 0.0091 | 0.1887 ± 0.0052 | — | — | — |
| HCT116 → HepG2 零样本 | m6Anet | 0.5324 ± 0.0007 | 0.1799 ± 0.0009 | — | — | — |
| HepG2 域内 5-seed | ContextResidualMIL | **0.6750 ± 0.0014** | **0.2910 ± 0.0062** | **0.6424 ± 0.0265** | **0.3737 ± 0.0060** | **0.2158 ± 0.0109** |
| HepG2 域内 5-seed | m6Anet | 0.5628 ± 0.0046 | 0.1967 ± 0.0049 | 0.2470 ± 0.0178 | 0.2964 ± 0.0030 | 0.0724 ± 0.0107 |

系统结论：

1. **零样本失败是真实的组合域偏移**：两个模型在 HepG2 pilot 测试集上都接近随机（ContextResidualMIL ROC 0.5540 / PR 0.1887；m6Anet 0.5324 / 0.1799）。
2. **目标域内 ContextResidualMIL 学习得更充分**：域内训练后提升到 ROC 0.6750 / PR 0.2910；相对 m6Anet 的域内 ensemble 增益为 ROC +0.1122、PR +0.0943。首个 view seed 的 paired bootstrap 为 ΔPR +0.1021（95% CI +0.0334 至 +0.1719），ΔROC +0.1193（95% CI +0.0616 至 +0.1813）。
3. **ContextResidualMIL 的域内增益更大**：相对各自零样本，ContextResidualMIL 的 in-domain gain 为 ΔROC +0.1210 / ΔPR +0.1023，而 m6Anet 为 +0.0304 / +0.0168。
4. **不是只靠基线失败获得优势**：m6Anet 五个 seed 中有两个在固定预算内优化不稳定（seed 43 的验证 loss 10.85；seed 46 的验证 ROC 0.475，即使延长到 30 epochs 仍仅 0.517）。基于 validation screen 仅保留收敛的三个 seed 后，m6Anet 集成 ROC/PR 为 0.5552 / 0.1887，仍低于全部五个 seed 的 0.5628 / 0.1967，说明 ContextResidualMIL 的优势不能解释为排除失败 seed 后的挑选效应。
5. **coverage 分层一致**：域内 ContextResidualMIL 在 20–39、40–63、64–127、>=128 read 四层均优于 m6anet；高覆盖层（>=128）为 ROC 0.7184 / PR 0.4285，m6Anet 为 0.4556 / 0.1512。

限制：pilot Test 仅 618 sites / 103 positives，而且 HepG2 同时改变了细胞系、测序 run 和标签 assay（miCLIP），因此不能单独解释为纯跨 chemistry 效应。完整结果：`work/segm6a/experiments/hepg2_pilot/generalization_analysis.md/.json/.npz`、`m6anet_converged_sensitivity.json`。Figure 5 与中英文 Word 初稿的 HepG2 章节已同步更新。

### 14. P0/P1 论文逻辑闭环补强（2026-12-19）

本轮只补项目代码、实验与项目文档，没有继续修改论文正文。P0 与 P1 的核心缺口已补齐，结果如下。

#### P0-1 HCT116 划分与泄漏审计：PASS

审计脚本：`work/segm6a/analysis/audit_hct116_split.py`；报告：`work/segm6a/experiments/protocol_audit/hct116_split_audit.md`.

- 原始 labelled 表 232,874 行，`n_reads >= 20` 后 123,251 行，与 cache 的 84,259 / 21,433 / 17,559 完全一致。
- Train / Val / Test 分别有 3,662 / 945 / 726 个 transcript；三组之间 transcript overlap 全部为 0。
- 任意两个 split 的精确 `(transcript_id, transcript_position)` overlap 为 0；split 内重复 site key 为 0。
- 三个 split 都覆盖 18 个 center 5-mer（Jaccard=1.0），这是有限 motif 词表的正常现象，不是 site 泄漏。
- 归一化因子是 m6Anet 官方 package 的 `norm_dict.joblib`（SHA256 `e9d206...`），项目只读加载，不从本项目 Train/Val/Test 重新计算。其与当前 cache Train-only 重算结果存在小偏差（mean mean-delta=0.0337，std-delta=0.0221）；作为共享外部依赖保留，并在报告中记录了严格 train-only normalization 的敏感性风险。
- 结论：在可得 metadata 层面，HCT116 主划分通过 transcript-level 和 site-level 独立性审计。

#### P0-2 冻结最终模型：ContextResidualMIL v2（position-contrast final）

已将位置对比版本冻结为 v2：

- 配置：`work/segm6a/configs/context_residual_final_v2.yaml`
- 模型 manifest：`work/segm6a/final_v2_model_manifest.json`
- 5-seed checkpoints：`experiments/extension_search/exp_contrast_seed42..46/best_model.pt`
- 5-model × 5-view ensemble：ROC AUC **0.93902 ± 0.00104**，PR AUC **0.53694 ± 0.00224**，Accuracy **0.96399 ± 0.00125**，F1 **0.55322 ± 0.00889**，MCC **0.53554 ± 0.00741**
- 旧 `context_residual_final.yaml` / `experiments/final_ablation/` 保留为 v1 历史参考，不再作为当前最终主模型。
- v2 以 m6Anet-compatible read branch、noisy-OR anchor、9 维位置对比特征、motif-aware segmentation、read-context Transformer、gated attention/multi-statistic pooling 和 residual calibration 为核心；consistency 保留为辅助训练正则项，不把它当作主要性能模块。

#### P0-3 训练协议对齐的 m6Anet 5-seed baseline

脚本：`work/segm6a/analysis/evaluate_matched_m6anet.py`；结果：`experiments/matched_protocol/m6anet_matched_protocol_5seed.md`。

- HCT116 同一 split；seeds 42–46；5 epochs；5 个独立 20-read view；5-model × 5-view ensemble；3 个评估 view seed。
- m6Anet 使用官方架构与优化超参数（Adam，lr=4e-4，batch size 256），参数量 7,697。
- 全部 5 个 seed 的 5-epoch ensemble：ROC AUC **0.90778 ± 0.00174**，PR AUC **0.45952 ± 0.00265**，F1 **0.50217 ± 0.00652**，MCC **0.48365 ± 0.00456**。
- 其中一个 seed（seed 43）在 5 epoch 内明显欠拟合（单模型 ROC 0.759，其余约 0.906–0.909）。仅保留验证集收敛的 seeds 42/44/45/46 后，m6Anet ensemble 为 ROC AUC **0.91392 ± 0.00180**、PR AUC **0.48356 ± 0.00272**，PR 已与官方 50-epoch reference（0.48329）接近。
- 无论使用全部 5 seed 还是收敛 4-seed 敏感性 baseline，ContextResidualMIL v2 均保持明显优势：相对收敛 4-seed m6Anet 的 paired bootstrap ΔPR = **+0.05314**（95% CI +0.03594 至 +0.06937），ΔROC = **+0.02582**（95% CI +0.01887 至 +0.03291）。
- 结论：主结果的增益不是由“ContextResidualMIL 多 seed 集成而 m6Anet 只有单模型”或“故意让 m6Anet 少训练”造成的；官方 50-epoch m6Anet reference 仍作为主 baseline，5-seed matched-run 作为公平训练预算补充。

#### P0-4 v2 最终模型完整一因子消融

结果：`experiments/final_ablation_contrast/summary.md`。协议：seeds 42–46、5 epochs、5 views、5-model × 5-view ensemble、3 个评估 view seed。

| Variant | Single ROC | Single PR | Ensemble ROC | Ensemble PR | ΔEnsemble PR vs full | Bootstrap ΔPR 95% CI |
|---|---:|---:|---:|---:|---:|---:|
| ContextResidualMIL v2 (full) | 0.9322 ± 0.0011 | 0.5204 ± 0.0086 | 0.9390 ± 0.0010 | 0.5369 ± 0.0022 | — | — |
| w/o segmentation | 0.9314 ± 0.0035 | 0.5156 ± 0.0080 | 0.9390 ± 0.0004 | 0.5305 ± 0.0034 | -0.0064 | [-0.0130, +0.0004] |
| w/o Transformer | 0.9306 ± 0.0029 | 0.5187 ± 0.0084 | 0.9355 ± 0.0010 | 0.5291 ± 0.0034 | -0.0079 | [-0.0158, -0.0016] |
| w/o consistency | 0.9317 ± 0.0015 | 0.5193 ± 0.0079 | 0.9386 ± 0.0011 | 0.5369 ± 0.0025 | -0.0000 | [-0.0013, +0.0010] |

解释：

1. Transformer 的 ensemble PR 下降有 95% CI 不支持 0，是最稳健的模块贡献证据。
2. segmentation 的 PR 方向一致但 CI 跨 0（边界性），论文中应表述为“方向性贡献/互补，不宜宣称单独强显著”。
3. consistency 从 final ablation 中没有可观 ensemble PR 收益，只能表述为辅助正则项；v2 配置保留它是为了保持已冻结 v2 checkpoint 和现有消融矩阵一致，论文中不应把它列为必要模块。

#### P0-5 机制控制与参数匹配 baseline

机制控制：`experiments/protocol_audit/mechanism_controls_contrast.md`（v2 checkpoints，one view，5 models）：

| Condition | ROC AUC | PR AUC | ΔROC | ΔPR |
|---|---:|---:|---:|---:|
| Original | 0.92754 | 0.51574 | 0.00000 | 0.00000 |
| Read order reversed | 0.92754 | 0.51574 | 0.00000 | 0.00000 |
| Position blocks rotated | 0.80697 | 0.15614 | -0.12057 | -0.35960 |
| k-mer IDs zeroed | 0.78858 | 0.20077 | -0.13895 | -0.31498 |

- 反转 read 顺序后概率完全不变，验证了模型的置换等变性。
- 打乱三个位置块或移除 motif identity 会造成大幅下降，说明模型确实利用了位置结构和 motif 信息，而不是只靠参数量。

参数匹配 baseline：`experiments/baseline_mlp_wide_cached_5seed/ensemble_baseline_mlp_wide.json`.

- 宽 MLP 参数 141,985，ContextResidualMIL v2 参数 144,855，规模基本匹配；小固定窗口 MLP 2,753、CNN 10,689、m6Anet 7,697。
- 宽 MLP ensemble ROC/PR = **0.8627 ± 0.0018 / 0.3437 ± 0.0036**，仍明显低于 ContextResidualMIL v2（0.9390 / 0.5369），说明收益不能简单归因于参数量更大。

#### P1-0 v2 最终模型的 HepG2 matched 5-seed 分析

为保持主模型和外部泛化分析一致，HepG2 的 5-seed 域内训练已切换到 v2（位置对比）配置，旧 v1 结果保留为历史参考。

- 全量 external matched zero-shot v2 结果（4,116 sites；686 positive）：ensemble ROC/PR = **0.5418 ± 0.0009 / 0.1819 ± 0.0005**，m6Anet = 0.5310 ± 0.0021 / 0.1807 ± 0.0007；ΔPR = +0.0012（95% CI -0.0042 至 +0.0072），仍不支持可靠的零样本泛化。结果：`experiments/external_validation/hepg2_gse121942_control_matched_v2.json`。
- v2 HepG2 域内 checkpoints：`experiments/hepg2_pilot/context_residual_v2_seed42..46/best_model.pt`
- 配置：`configs/hepg2_context_pilot_v2.yaml`
- 结果：`experiments/hepg2_pilot/generalization_analysis_v2.md/.json/.npz`

| Setting | Model | ROC AUC | PR AUC | Accuracy | F1 | MCC |
|---|---|---:|---:|---:|---:|---:|
| Zero-shot | ContextResidualMIL v2 | 0.5521 ± 0.0055 | 0.1890 ± 0.0044 | — | — | — |
| Zero-shot | m6Anet | 0.5324 ± 0.0007 | 0.1799 ± 0.0009 | — | — | — |
| In-domain | ContextResidualMIL v2 | **0.6768 ± 0.0023** | **0.3141 ± 0.0021** | 0.7023 ± 0.0126 | 0.3440 ± 0.0186 | 0.1796 ± 0.0224 |
| In-domain | m6Anet | 0.5628 ± 0.0046 | 0.1967 ± 0.0049 | 0.2470 ± 0.0178 | 0.2964 ± 0.0030 | 0.0724 ± 0.0107 |

- 域内 v2 相对 m6Anet：ΔPR AUC **+0.1184**（bootstrap 95% CI +0.0414 至 +0.2039），ΔROC AUC **+0.1229**（95% CI +0.0603 至 +0.1904）。
- v2 的 in-domain minus zero-shot gap：ΔROC +0.1247、ΔPR +0.1251；m6Anet 为 +0.0304 / +0.0168。
- 四个 coverage 分层中 v2 均优于 m6Anet；>=128 reads 层 ROC/PR = 0.7392 / 0.4298，m6Anet 为 0.4556 / 0.1512。
- v2 相比 v1 的 matched PR 从 0.2910 提升到 0.3141；F1/MCC 对阈值更敏感，主比较仍以 ROC/PR 为主。

#### P1-1 HepG2 natural-prevalence 补充评估（v2）

自然 prevalence cache：`work/segm6a/cache/hepg2_natural_prevalence/`；v2 结果：`experiments/hepg2_pilot/natural_prevalence_analysis_v2.md/.json/.npz`.

- 使用与 1:5 matched pilot 相同的 transcript-level split；natural Test 共 36,172 sites，其中 103 positive、36,069 `negative_background`，positive prevalence = **0.2848%**。
- natural Test 包含与 matched Test 完全相同的 103 个 positive site key，并增加 35,554 个 negative_background sites；Val/Test transcript overlap=0。
- v2 结果（supplementary，单 view seed 42；5-model × 5-view ensemble）：

| Setting | Model | ROC AUC | PR AUC |
|---|---|---:|---:|
| Zero-shot | ContextResidualMIL v2 | 0.4931 | 0.0028 |
| Zero-shot | m6Anet（50-epoch reference） | 0.4663 | 0.0026 |
| In-domain | ContextResidualMIL v2 | **0.6804** | **0.0084** |
| In-domain | m6Anet（5-seed cached） | 0.5522 | 0.0036 |

- 域内 v2 相对 m6Anet：ΔPR = **+0.0052**（95% CI +0.0012 至 +0.0112），ΔROC = **+0.1282**（95% CI +0.0622 至 +0.1942）。
- 零样本 v2 相对 m6Anet：ΔPR = +0.0001（95% CI -0.0001 至 +0.0004），ΔROC = +0.0268（95% CI -0.0084 至 +0.0632），无显著零样本优势。
- 在 natural-prevalence 的 4 个 coverage 分层中，域内 v2 的 ROC/PR 均高于 m6Anet；>=128 reads 层为 ROC 0.7442 / PR 0.0704，m6Anet 为 0.5055 / 0.0045。
- 限制：`negative_background` 不是实验验证阴性；0.28% prevalence 下 validation-selected F1/MCC 阈值不稳定，因此本分析以 ROC/PR 为主，仅作为 matched 设计的 label-noise/prevalence 敏感性补充。

#### P1-2 claim 冻结

HepG2 当前支持的正式 claim 是：

1. HCT116 练出的模型在 HepG2 零样本上不可靠；
2. 在目标域内用有限 HepG2 数据训练后，ContextResidualMIL 的 ROC/PR 和 coverage 分层表现优于 m6Anet；
3. HepG2 同时改变细胞系、测序 run 和标签 assay，因此不能宣称纯跨 chemistry 泛化，也不能把本 pilot 冒充为第二 chemistry 验证。

## 已移除的探索性内容

- 早期独立的 3 位置 segmentation-aware 模型代码、配置、启动脚本和实验结果
- 额外的特征裁剪逻辑和相关配置；最终模型始终直接使用 m6Anet 风格归一化特征
- 早期通用模型骨架、占位训练/评估/推理脚本、trial/smoke 结果和未引用诊断文件
- 根目录英文官方 `README.md`，项目说明统一使用本地中文文档
- 本次外部数据调查产生的临时网页、cookie/JS 文件和参考源码下载

## 当前状态

- **最终主模型已冻结为 ContextResidualMIL v2（position-contrast final）**：配置 `configs/context_residual_final_v2.yaml`，manifest `final_v2_model_manifest.json`
- v2 HCT116 5-seed ensemble：ROC AUC **0.93902**，PR AUC **0.53694**，Accuracy **96.40%**，F1 **0.55322**，MCC **0.53554**
- v1 旧 final 保留为历史参考：ROC AUC 0.93792 / PR AUC 0.53060 / Accuracy 96.29%；论文尚未按用户要求改动
- P0 数据集审计通过：Train/Val/Test transcript 和精确 site 均无重叠，详见 `experiments/protocol_audit/hct116_split_audit.md`
- 训练协议对齐的 m6Anet 5-seed baseline 已完成：全部 5 seed ROC/PR 0.90778 / 0.45952；validation-converged 4-seed 敏感性 0.91392 / 0.48356；仍低于 v2
- v2 完整一因子消融已完成：w/o transformer PR -0.0079（CI 不跨 0），w/o segmentation -0.0064（CI 约边界），w/o consistency -0.0000（辅助正则项）
- 机制控制完成：read 顺序反转数值不变；位置块旋转 ΔPR -0.3596；k-mer 置零 ΔPR -0.3150
- 参数匹配宽 MLP baseline 完成：141,985 参数，ROC/PR 0.8627 / 0.3437，显著低于 v2
- HepG2 5-seed matched 系统泛化分析已完成并切换到 v2：域内 ContextResidualMIL v2 0.6768 / 0.3141，m6A 0.5628 / 0.1967；zero-shot v2 0.5521 / 0.1890，m6A 0.5324 / 0.1799
- HepG2 natural-prevalence（0.2848%，36,172 sites / 103 positives）v2 补充分析完成：域内 ContextResidualMIL v2 0.6804 / 0.0084，m6A 0.5522 / 0.0036；ΔPR +0.0052，95% CI 不跨 0；zero-shot 无显著优势
- m6ACE/miCLIP 与 RNA004 数据调查已完成：xPore HEK293T 数据不兼容并已删除；未找到可直接使用的 processed 特征
- 当前没有仍在运行的训练进程
- 按用户要求，论文/Word 暂不再改；当前只维护项目代码、实验和项目说明
- 仍未使用原始 FAST5 长电流窗口

## 下一步

1. 项目侧 P0/P1 证据已经补齐；等用户明确要求修改论文时，再统一更新主表、消融表、HepG2 Results/Limitations、Figure/Word 和摘要数字，当前不改论文。
2. 若继续提升论文层次，优先寻找真正独立的第二数据集或跨 chemistry processed 数据；下载前仍需确认文件大小和格式。
3. 如果严格处理归一化泄漏风险，可增加 train-only normalization sensitivity 实验；当前审计已记录风险，但主实验继续使用 m6Anet 官方共享 normalization factors。
4. 保持 v1 与 v2 的模型/结果边界：v2 是当前冻结主模型，v1 只作历史参考；后续不要再把 v1 混入主表。
5. 每次确定最终配置、实验或项目文档后及时做 Git commit，保持代码、配置和文档同步。
6. 原始 FAST5 长信号方向仅在主线论文定型后再评估是否升级。
