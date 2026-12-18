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

### 外部验证数据（HCT116 replicate 4 run 3）

`data\public\m6Anet\SGNex_Hct116_directRNA_replicate4_run3_full` 是 SG-NEx HCT116 direct RNA replicate 4 run 3 的完整 processed m6Anet 数据，与训练所用 replicate 3 run 1 独立，用于先做 cross-run 外部验证。

将 rep4 run3 的 `data.info` 与 `HCT116_full_labelled\data.readcount.labelled` 按 `(transcript_id, transcript_position)` 做 inner join，并筛选 `n_reads >= 20` 后：

- 匹配位点：138,652（阳性 6,548，阴性 132,104）
- read-level 特征：16,800,047 条 read
- 原始 split：Train 94,923（4,573 阳性）、Val 23,952（1,123 阳性）、Test 19,777（852 阳性）

外部缓存：`work\segm6a\cache\hct116_replicate4_run3_external\Test\`。`site_meta.csv` 保留 `original_set_type`，评估脚本会分别输出：

- `heldout_test`：原始 Test 位点在独立 run 上的表现（主要外部指标）
- `heldout_val`：原始 Val 位点（训练未使用，但用于 checkpoint 选择）
- `seen_train_positions`：训练时见过的位点，用于检查 site memorization
- `all`：全部匹配位点

`data\public\external_validation\` 还保存了 HEK293T 和 Arabidopsis 的标签/划分表：

- `HEK293T_Table2_m6ACE_labels.csv`：75,369 行，5,044 正样本
- `HEK293T_Table4_split_labels.csv`：72,709 行，4,958 正样本，含 Train/Val/Test
- `Arabidopsis_VIRC_Table5_labels.csv`：379,679 行，5,950 正样本，含 Train/Val/Test

这些表是 genomic coordinate 标签，尚无对应的 read-level processed m6Anet `data.json`，因此当前不能直接输入模型；它们作为后续跨细胞系/跨 chemistry 验证的标签准备。

### 其他数据

- 训练来源 processed m6Anet：`data\public\m6Anet\SGNex_Hct116_directRNA_replicate3_run1_full`
- 外部验证 processed m6Anet：`data\public\m6Anet\SGNex_Hct116_directRNA_replicate4_run3_full`
- 外部验证标签表：`data\public\external_validation`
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

### 8. 外部验证数据准备（2026-12-18）

已完成：

- 下载 SG-NEx `SGNex_Hct116_directRNA_replicate4_run3` 官方 4 个文件：`data.info`、`data.index`、`data.json`、`data.readcount`
- 构建外部验证缓存 `work\segm6a\cache\hct116_replicate4_run3_external\Test\`
- 新增通用外部缓存脚本 `work\segm6a\prepare_external_dataset.py`
- 新增外部评估脚本 `work\segm6a\evaluate_external_validation.py`
- 新增一键脚本 `work\segm6a\run_external_hct116_rep4.ps1`
- 已完成缓存构建脚本、DataLoader、5 个最终 checkpoint + m6Anet baseline 加载和评估流程的冒烟测试

外部评估协议：最终 5 个 `context_residual_final` checkpoint × 5 个 20-read view，3 个评估 view seed（42、123、2024），与 `m6anet_train_full_50epoch\avg_loss.pt` 在同一批外部 views 上比较；输出 ROC AUC、PR AUC、paired bootstrap ΔPR，并保存 JSON、Markdown 和预测 NPZ。

**正式外部评估尚未运行，按要求留到明天。** 明天执行：

```powershell
cd D:\Program_projects\m6Anet\work\segm6a
.\run_external_hct116_rep4.ps1
```

预期输出：`work\segm6a\experiments\external_validation\hct116_replicate4_run3.json`、同名 `.md` 和 `.npz`。

说明：该数据集是独立 run 的 HCT116 direct RNA 数据，属于 cross-run 验证；它不等于跨细胞系或跨 chemistry 验证。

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
- HCT116 replicate 4 run 3 外部验证数据和缓存已准备完成；正式外部评估尚未运行
- 目前只有 HCT116 cross-run 外部验证，尚无第二细胞系/第二 chemistry 的 read-level 结果
- 当前没有仍在运行的训练进程
- 还没有使用原始 FAST5 长电流窗口

## 下一步

1. 明天运行 `.\run_external_hct116_rep4.ps1`，完成 HCT116 replicate 4 run 3 外部评估，并对比 heldout_test、heldout_val 和 seen_train_positions
2. 根据外部结果判断 cross-run 泛化与 site memorization，再获取 HEK293T/Arabidopsis 或第二 chemistry 的 read-level processed 数据，补做跨细胞系/跨 chemistry 验证（仅标签表不够）
3. 基于 `experiments\final_ablation\summary.*` 整理最终论文主表和消融表
4. 补充 coverage-stratified、F1/MCC 和校准分析（如论文需要）
5. 生成最终图表和论文方法部分文字
6. 每次确定最终配置和实验后及时做 Git commit，保持代码、配置和文档同步
7. 根据最终结果决定是否升级到原始 FAST5 长信号方向
