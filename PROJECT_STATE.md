# m6Anet 项目状态

更新时间：2026-12-19

## 项目目标

以 m6Anet 为强 baseline，构建 context-aware residual MIL m6A detection 模型，最终形成方法论文。

## 项目定位

ContextResidualMIL 是在 m6Anet read-level MIL 框架上的 context-aware 扩展模型，而不是完全脱离 m6Anet、全由本项目从零设计的全新架构。

- 继承 m6Anet 的输入形式、read-level MLP 编码器和 noisy-OR 聚合思想
- 新增 motif embedding、3 位置 soft segmentation、read-context Transformer、attention/多统计量聚合和残差校准
- 最终配置不加载 m6Anet 预训练权重，所有分支端到端从随机初始化训练；但结构上仍保留 m6Anet-compatible read branch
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

### 9. HepG2 外部验证（零样本跨细胞系）

评估对象：最终 5 个 `context_residual_final` checkpoint 与 m6Anet `avg_loss.pt`，均在 HCT116 上训练，**不在 HepG2 上微调**。每个模型 5 个 20-read view，3 个评估 view seed（42、123、2024），在 HepG2 GSE121942 Control matched 集（4,116 sites，686 positive）上比较：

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

更多 read 的推理筛查在 `n_reads >= 128` 的共同 3,208 个测试位点上，ContextResidualMIL 的 PR AUC 随 R=20/40/64/128 为 0.5425/0.5312/0.5104/0.3940，m6Anet 为 0.5055/0.5445/0.5486/0.5502；直接增加推理 read 数并非稳定增益，且 R=40 匹配训练的 ROC 提升没有转化为 PR 提升。因此当前推荐保留：**位置对比特征作为已验证的性能补强候选；数据增强不叠加，40-read 训练不作为默认配置**。

结果与代码：`work/segm6a/configs/exp_contrast.yaml`、`work/segm6a/analysis/screen_more_reads.py`、`work/segm6a/experiments/extension_search/extension_summary.md`、`work/segm6a/experiments/extension_search/ensemble_exp_contrast.json`。注意当前正式论文主表仍使用旧 `context_residual_final.yaml`，以保证已有消融矩阵可比；若要正式升级主模型，应在位置对比特征下重新跑 5-seed segmentation / Transformer / consistency 一因子消融后再替换主表。

### 13. HepG2 系统泛化分析（5 seeds，2026-12-19）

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

## 已移除的探索性内容

- 早期独立的 3 位置 segmentation-aware 模型代码、配置、启动脚本和实验结果
- 额外的特征裁剪逻辑和相关配置；最终模型始终直接使用 m6Anet 风格归一化特征
- 早期通用模型骨架、占位训练/评估/推理脚本、trial/smoke 结果和未引用诊断文件
- 根目录英文官方 `README.md`，项目说明统一使用本地中文文档
- 本次外部数据调查产生的临时网页、cookie/JS 文件和参考源码下载

## 当前状态

- 正式 m6Anet 复现、5-seed 同协议固定窗口 baseline 和 ContextResidualMIL 主模型均已完成
- HCT116 内部最终主模型 ensemble：ROC AUC 0.93792 / PR AUC 0.53060 / Accuracy 96.29%（accuracy 已超过 95%；由于类别不平衡，论文主比较应优先看 PR/F1/MCC）
- 性能补强候选已完成：位置对比特征在五 seed 上提升到 ROC AUC 0.93902 / PR AUC 0.53694 / F1 0.55322 / MCC 0.53554；数据增强与 40-read 训练未超过“仅位置对比”，尚未覆盖旧主配置
- 统一主表、paired bootstrap、F1/MCC/Precision/Recall 阈值指标、coverage-stratified 与 Brier/ECE 校准分析已完成，汇总位于 `work\segm6a\experiments\final_analysis\paper_statistics.md`
- HepG2 零样本外部验证已完成：全量 matched 集 ContextResidualMIL ROC 0.5374 / PR 0.1808，m6A 0.5310 / PR 0.1807；说明零样本跨细胞系/assay 泛化弱
- HepG2 5-seed 域内系统分析已完成：ContextResidualMIL ROC 0.6750 / PR 0.2910，m6A 0.5628 / PR 0.1967；in-domain 相对 zero-shot 的增益 ContextResidualMIL 明显大于 m6A（ΔROC +0.1210 vs +0.0304；ΔPR +0.1023 vs +0.0168）
- m6ACE/miCLIP 与 RNA004 数据调查已完成：xPore HEK293T 数据不兼容并已删除；未找到可直接使用的 processed 特征
- 当前没有仍在运行的训练进程
- 中文 Word 更新版已写入 `C:\Users\86157\Desktop\NCU作业\论文\文章\论文初稿_中文_系统泛化更新.docx`；英文 Word 已原地更新 HepG2 章节；Figure 5 已重绘为 5-seed 系统泛化版本
- 仍未使用原始 FAST5 长电流窗口

## 下一步

1. 决定是否将位置对比特征正式升级为主模型；若升级，重新跑 seeds 42–46 下 segmentation / Transformer / consistency 一因子消融，并统一更新主表、消融表、Figure 2/3 和论文文字。
2. 将 HepG2 5-seed 系统泛化分析作为正式的“零样本失败—目标域可学习性—训练稳定性”三层分析写入论文 Results/Limitations；保留 618 sites / 103 positives、组合域偏移和 m6Anet 2/5 seed 不稳定的限制说明。
3. 如继续 m6ACE/miCLIP/RNA004 方向，先寻找可直接使用的 eventalign 或 processed m6Anet 特征；下载前确认文件大小和格式。
4. 更新后的 Word 稿与 Figure 5 需要与最终主表口径同步检查；中文原稿当前被 Word 打开，更新版暂存为 `论文初稿_中文_系统泛化更新.docx`。
5. 每次确定最终配置、实验或论文底稿后及时做 Git commit，保持代码、配置和文档同步。
6. 原始 FAST5 长信号方向仅在主线论文定型后再评估是否升级。
