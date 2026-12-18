# m6Anet 项目状态

更新时间：2026-12-18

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

### 外部验证数据状态（待选择，尚未下载正式数据）

- HCT116 replicate 4 run 3 已删除，不再作为第二数据集或第二 chemistry 的外部验证。
- HEK293T 原始 FAST5 约 38 GB，不采用原始数据处理路线。
- `data\public\external_validation\` 保存 HEK293T/Arabidopsis 标签表，仅作为候选标签参考，尚无匹配的 read-level processed 特征。
- 新的大文件下载必须先得到用户确认。

### 其他数据

- 训练来源 processed m6Anet：`data\public\m6Anet\SGNex_Hct116_directRNA_replicate3_run1_full`
- 外部验证标签表：`data\public\external_validation`
- 候选数据集调研文件（待确认）：`data\public\external_candidates\m6A_Atlas`、`data\public\external_candidates\liftover`、`data\public\m6Anet\SGNex_HepG2_directRNA_replicate6_run1`（仅 `data.info`）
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

### 3. 固定窗口 MIL baseline

代码：

- `work\segm6a\models\baseline_fixed_window.py`
- `work\segm6a\train_baselines.py`
- `work\segm6a\run_baselines.ps1`

| 模型 | Test ROC AUC | Test PR AUC | F1 | MCC |
|---|---:|---:|---:|---:|
| m6Anet（`avg_loss` checkpoint） | 0.9067 | 0.4701 | - | - |
| 固定窗口 MLP MIL | 0.7606 | 0.2445 | 0.3178 | 0.2866 |
| 固定窗口 1D CNN MIL | 0.8455 | 0.3562 | 0.3936 | 0.3778 |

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

### 7. k-mer segmentation 探索

- 代码：`work\segm6a\models\kmer_segmentation_mil.py`、`work\segm6a\train_kmer_segmentation.py`
- `kmer_segmentation_smoke`：1 epoch，Test ROC AUC 0.9005，Test PR AUC 0.4270
- `kmer_segmentation_mil`：目前只有 `best_model.pt`，没有完整训练指标和日志

该方向目前为探索性分支，不是当前主线。

### 8. 外部验证候选数据集筛选（待用户确认）

已移除：

- HCT116 replicate 4 run 3 的原始数据、缓存和专用运行脚本已删除。它只是同细胞系、同 chemistry 的独立 run，不足以作为论文中的第二数据集/第二 chemistry 验证。

已调研候选：

1. **A549（已检查，不采用）**：rep5 在 `n_reads >= 20` 仅 50 个 positive transcript sites；rep6 为 227 个（205 个 unique atlas sites），仍偏少且 PR 估计会很噪声。两套 `data.info` 已删除，不保留。
2. **HepG2（覆盖度充足，首选候选）**：SG-NEx HepG2 replicate 6 run 1 有 1,564,890 个位点，其中 `n_reads >= 20` 247,181 个，共 25,882,857 条 read。m6A-Atlas HepG2 标签经 hg19→hg38 和 GTF 映射后，与 HepG2 `data.info` 匹配：GSE73405 Control 子集在 `n_reads >= 20` 有 **2,148** 个 positive transcript pairs（1,314 个 unique genomic sites），全部 HepG2 标签有 6,696 pairs（4,199 个 unique sites）。因此选择 HepG2 作为第二细胞系/跨 assay 外部验证；仍需下载 `data.json`（2,448.4 MB，当前未下载），等待用户确认。
3. **NanoBaseLib curlcake / ENA PRJEB82528 RNA004 curlcake**：可能提供不同 chemistry，但 Zenodo/ENA 下载速度很慢或需要额外信号预处理，暂不作为首选。
4. **HEK293T 原始数据**：单个 replicate 压缩 FAST5 约 38 GB，用户已明确不采用。

通用脚本 `work\segm6a\prepare_external_dataset.py` 和 `work\segm6a\evaluate_external_validation.py` 保留，待确定数据集后再生成专用一键脚本。**在用户确认候选数据集之前，不下载新的大文件、不运行正式外部评估。**

调研阶段已下载的小文件（不是正式外部验证数据）：
- `data\public\external_candidates\m6A_Atlas\`：m6A-Atlas 人类基础位点表和相对甲基化表
- `data\public\m6Anet\SGNex_HepG2_directRNA_replicate6_run1\`：仅 `data.info`（用于覆盖度检查，69 MB）
- `data\public\external_candidates\liftover\`：`hg19ToHg38.over.chain.gz`（225 KB）
- 失败的 A549 rep5/rep6 候选 `data.info` 已删除

## 已移除的探索性内容

- 早期独立的 3 位置 segmentation-aware 模型代码、配置、启动脚本和实验结果
- 额外的特征裁剪逻辑和相关配置；最终模型始终直接使用 m6Anet 风格归一化特征
- 早期通用模型骨架、占位训练/评估/推理脚本、trial/smoke 结果和未引用诊断文件
- 根目录英文官方 `README.md`，项目说明统一使用本地中文文档
- 本次外部数据调查产生的临时网页、cookie/JS 文件和参考源码下载

## 当前状态

- 正式 m6Anet 复现、固定窗口 baseline 和 ContextResidualMIL 主模型均已完成
- 最终 5-seed 主实验和论文级一因子消融已完成
- 最终主模型 ensemble：ROC AUC 0.9379，PR AUC 0.5306
- HCT116 replicate 4 run 3 已删除，不再作为外部验证数据
- 第二数据集外部验证首选 HepG2（2,148 个 `n_reads >= 20` 阳性位点）；正式使用需先得到用户对 `data.json` 2.45 GB 下载的确认
- 尚无跨细胞系或跨 chemistry 的正式外部评估结果
- 当前没有仍在运行的训练进程
- 还没有使用原始 FAST5 长电流窗口

## 下一步

1. 向用户汇报 HepG2 覆盖度检查结果，等待是否下载 HepG2 `data.json`（2.45 GB）的确认；未确认前不下载
2. 获得确认后，下载对应数据集，构建外部缓存并运行最终 5-seed ensemble vs m6Anet 的正式外部评估
3. 基于 `experiments\final_ablation\summary.*` 整理最终论文主表和消融表
4. 补充 coverage-stratified、F1/MCC 和校准分析（如论文需要）
5. 生成最终图表和论文方法部分文字
6. 每次确定最终配置和实验后及时做 Git commit，保持代码、配置和文档同步
7. 根据最终结果决定是否升级到原始 FAST5 长信号方向
