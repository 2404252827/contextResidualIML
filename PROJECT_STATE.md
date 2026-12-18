# m6Anet 项目状态

更新时间：2026-12-18

## 项目目标

以 m6Anet 为强 baseline，构建 context-aware residual MIL m6A detection 模型，最终形成方法论文。

## 项目定位

ContextResidualMIL 是在 m6Anet read-level MIL 框架上的 context-aware 扩展模型，而不是完全脱离 m6Anet、全由本项目从零设计的全新架构。

- 继承 m6Anet 的输入形式、read-level MLP 编码器和 noisy-OR 聚合思想
- 新增 motif embedding、3 位置 soft segmentation、read-context Transformer、attention/多统计量聚合和残差校准
- 最终配置不加载 m6Anet 预训练权重，所有分支端到端从随机初始化训练；但结构上仍保留 m6Anet-compatible read branch
- 因此论文中应表述为 “a context-aware residual extension of m6Anet”，不要表述为完全独立发明的新框架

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

### 其他数据

- 完整 processed m6Anet：`data\public\m6Anet\SGNex_Hct116_directRNA_replicate3_run1_full`
- 论文补充表：`data\public\m6anet_paper_supplementary`
- 参考 GTF：`data\public\annotations\hg38_sequins_SIRV_ERCCs_longSIRVs_corrected.gtf`
- 原始 FAST5/FASTQ/BAM：`data\public\SG-NEx`

## 已完成

### 1. m6Anet 完整 50 epoch 复现

结果目录：`results\m6anet_train_full_50epoch`

50 epoch 训练完成，模型权重和测试结果均已保存。不同 checkpoint 选择方式对应的 Test 指标如下：

| Checkpoint 选择方式 | Test ROC AUC | Test PR AUC |
|---|---:|---:|
| `avg_loss` 最佳模型 | 0.9067 | 0.4701 |
| `roc_auc` 最佳模型 | 0.9122 | 0.4598 |
| `pr_auc` 最佳模型 | 0.9078 | 0.4566 |

注意：不存在单一 checkpoint 同时取得 0.9122 ROC AUC 和 0.4701 PR AUC。当前 ContextResidual 模型加载的是 `avg_loss.pt`。

### 2. DataLoader 与完整数据缓存

文件：

- `work\segm6a\datasets\hct116_dataset.py`
- `work\segm6a\datasets\cached_hct116_dataset.py`
- `work\segm6a\datasets\__init__.py`
- `work\segm6a\tests\test_dataloader.py`

已生成完整数据缓存：

`work\segm6a\cache\hct116_full`

缓存包含 Train / Val / Test 的特征、k-mer ID、标签、read 数和 site 元信息，总大小约 383 MB。每个 site 最多采样 20 条 read，原始特征形状为 `[B, 20, 9]`。

### 3. 固定窗口 MIL baseline

代码：

- `work\segm6a\models\baseline_fixed_window.py`
- `work\segm6a\train_baselines.py`
- `work\segm6a\run_baselines.ps1`
- `work\segm6a\configs\baseline_mlp.yaml`
- `work\segm6a\configs\baseline_cnn.yaml`

结果：

| 模型 | Test ROC AUC | Test PR AUC | F1 | MCC |
|---|---:|---:|---:|---:|
| m6Anet（`avg_loss` checkpoint） | 0.9067 | 0.4701 | - | - |
| 固定窗口 MLP MIL | 0.7606 | 0.2445 | 0.3178 | 0.2866 |
| 固定窗口 1D CNN MIL | 0.8455 | 0.3562 | 0.3936 | 0.3778 |

### 4. 当前主线：ContextResidualMIL

核心代码：

- `work\segm6a\models\context_residual_mil.py`
- `work\segm6a\train_context_residual.py`
- `work\segm6a\evaluate_context_model.py`
- `work\segm6a\evaluate_context_ensemble.py`
- `work\segm6a\run_v1_multiseed.ps1`
- `work\segm6a\run_ablation_matrix.ps1`
- `work\segm6a\summarize_ablation.py`

模型流程：

```text
site bag [B, 20, 9]
-> 可选冻结/可训练的 m6Anet read branch
-> motif embedding + 3 位置 soft segmentation
-> permutation-equivariant read-context Transformer
-> attention pooling 与多统计量聚合
-> noisy-OR
-> 基于 base site logit 的残差修正 delta
-> site probability
```

`ContextResidualMILModel` 现已支持 `freeze_base`：

- `freeze_base: true`：加载 m6Anet 权重并冻结基础分支，作为强锚点
- `freeze_base: false` 且提供 checkpoint：加载权重后继续训练基础分支
- `freeze_base: false` 且 checkpoint 为 `null`：所有分支从随机初始化开始训练

当前主配置 `context_residual_minimal.yaml` 仍是：

- `freeze_base: true`
- `clip_value: 2.5`
- `consistency_weight: 0.05`
- `aux_seg_weight: 0.1`
- `residual_reg: 0.0001`

### 5. 统一协议下的主线结果

正式统一评估目录：`work\segm6a\experiments\ablation_final`

统一协议：

- seeds：42、43、44
- 每个 checkpoint：5 个独立 20-read view 平均
- 组件消融：相同 5 epoch、batch size 512、lr 0.001、balanced sampler
- ensemble：3 个 seed checkpoint × 5 个 view，并在 3 个评估 view seed 上取均值和标准差

完整模型（5 epoch，冻结基础分支）结果：

- 单 checkpoint、5-view：
  - ROC AUC：0.9289 ± 0.0032
  - PR AUC：0.5028 ± 0.0063
- 3-seed ensemble：
  - ROC AUC：0.9311 ± 0.0016
  - PR AUC：0.5105 ± 0.0051
- 同一评估流程下的冻结 m6Anet 分支：
  - ROC AUC：0.9198 ± 0.0007
  - PR AUC：0.4833 ± 0.0040
- 完整 ensemble 相对冻结 m6Anet 分支：
  - ROC AUC 提升约 +0.0113
  - PR AUC 提升约 +0.0272
  - 第一个评估 seed 的 bootstrap ΔPR AUC：+0.0277，95% CI [0.0174, 0.0379]
  - 第一个评估 seed 的 bootstrap ΔROC AUC：+0.0103，95% CI [0.0062, 0.0140]

更早的 `carmil_v1_3seed_ensemble_evaluation.json` 结果仍保留为历史记录（ROC 0.9292 / PR 0.5128），但当前统一协议的主表以 `ablation_final/summary.*` 为准。

### 6. 正式多 seed 消融

全部结果见：

- `work\segm6a\experiments\ablation_final\summary.md`
- `work\segm6a\experiments\ablation_final\summary.json`
- `work\segm6a\experiments\ablation_final\summary.csv`

| 变体 | 配置 epoch | 最优 epoch（均值） | 单模型 ROC | 单模型 PR | 配对 ΔPR vs Full（正/3） | Ensemble ROC | Ensemble PR | 配对 ΔEns PR vs Full（正/3） |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| full | 5 | 4.3 | 0.9289 ± 0.0032 | 0.5028 ± 0.0063 | 0.0000 (0/3) | 0.9311 ± 0.0016 | 0.5105 ± 0.0051 | 0.0000 (0/3) |
| no_consistency | 5 | 4.0 | 0.9280 ± 0.0029 | 0.5061 ± 0.0046 | +0.0032 (2/3) | 0.9300 ± 0.0015 | 0.5123 ± 0.0035 | +0.0018 (3/3) |
| no_seg | 5 | 3.3 | 0.9253 ± 0.0019 | 0.4937 ± 0.0076 | -0.0091 (0/3) | 0.9285 ± 0.0016 | 0.5049 ± 0.0064 | -0.0056 (0/3) |
| no_transformer | 5 | 4.3 | 0.9272 ± 0.0024 | 0.5006 ± 0.0106 | -0.0022 (1/3) | 0.9276 ± 0.0012 | 0.5032 ± 0.0050 | -0.0072 (0/3) |
| no_clip | 5 | 4.0 | 0.9284 ± 0.0030 | 0.5089 ± 0.0047 | +0.0061 (3/3) | 0.9302 ± 0.0016 | 0.5153 ± 0.0046 | +0.0048 (3/3) |
| train_base | 5 | 3.3 | 0.9303 ± 0.0019 | 0.5095 ± 0.0080 | +0.0067 (2/3) | 0.9322 ± 0.0015 | 0.5175 ± 0.0057 | +0.0070 (3/3) |
| from_scratch | 20 | 4.3 | 0.9273 ± 0.0022 | 0.5123 ± 0.0057 | +0.0095 (3/3) | 0.9341 ± 0.0014 | 0.5289 ± 0.0046 | +0.0184 (3/3) |

说明：

- `train_base`：加载 m6Anet checkpoint，但解冻基础分支一起训练
- `from_scratch`：不加载 m6Anet checkpoint，所有分支随机初始化训练
- `from_scratch` 最多 20 epoch + early stopping，但三个 seed 的最优 epoch 分别为 4、5、4，实际训练 10、11、10 epoch
- 额外做了 `full_long_control`（20 epoch + early stopping）：单模型 ROC 0.9289、PR 0.5028；ensemble ROC 0.9311、PR 0.5105，与 5 epoch full 完全一致，说明 5 epoch 没有低估完整模型

当前主要消融结论：

1. **segmentation 分支有稳定正贡献**
   - 去掉后单模型 PR 降低 0.0091，ensemble PR 降低 0.0056
   - 三个 seed 和三个评估 seed 方向一致

2. **read-context Transformer 对 ensemble 有正贡献**
   - 去掉后 ensemble PR 降低 0.0072
   - 单模型中位数 Effect 较小且 seed 间波动较大

3. **consistency loss 暂时没有看到收益**
   - 去掉 consistency 后单模型 PR 略升 0.0032，ensemble PR 略升 0.0018
   - 说明当前形式的 consistency 约束没有带来可靠提升，甚至可能略微限制模型

4. **当前 clip=2.5 可能有害**
   - 去掉 clip 后三个 seed 的单模型 PR 和 ensemble PR 均提升
   - 说明裁剪可能损失了有信息的极端特征

5. **训练基础分支明显有利**
   - `train_base` 相比冻结基础分支：ensemble PR +0.0070
   - `from_scratch` 最强：ensemble PR 0.5289，相比冻结 full 提升 +0.0184，相比同一协议 m6Anet 分支提升约 +0.0456

### 7. 组合配置搜索与最优配置

组合搜索结果：

- `work\segm6a\experiments\ablation_combo_search\summary.md`
- `work\segm6a\experiments\ablation_combo_search\summary.json`
- `work\segm6a\experiments\ablation_combo_search\summary.csv`
- `work\segm6a\experiments\ablation_combo_search\diagnostic_analysis.json`

开发搜索阶段目录名仅用于实验追溯，正式论文和配置统一使用 `context_residual_final`。

搜索组合包括：

- `train_base_no_clip`
- `train_base_no_clip_no_consistency`
- `context_residual_final`（开发目录：`from_scratch_no_clip`）
- `from_scratch_no_clip_no_consistency`

| 配置 | Ensemble ROC | Ensemble PR | 相对当前 full 的 PR 变化 |
|---|---:|---:|---:|
| 当前 full（冻结 + clip + consistency） | 0.9311 ± 0.0016 | 0.5105 ± 0.0051 | 0.0000 |
| no_clip | 0.9302 ± 0.0016 | 0.5153 ± 0.0046 | +0.0048 |
| train_base | 0.9322 ± 0.0015 | 0.5175 ± 0.0057 | +0.0070 |
| train_base_no_clip_no_consistency | 0.9333 ± 0.0014 | 0.5200 ± 0.0054 | +0.0095 |
| from_scratch | 0.9341 ± 0.0014 | 0.5289 ± 0.0046 | +0.0184 |
| **ContextResidualMIL (final)** | **0.9349 ± 0.0012** | **0.5299 ± 0.0029** | **+0.0194** |
| ContextResidualMIL w/o consistency | 0.9347 ± 0.0012 | 0.5278 ± 0.0032 | +0.0173 |

最优配置：`configs\context_residual_final.yaml`

- 单模型：ROC AUC 0.9295 ± 0.0029，PR AUC 0.5163 ± 0.0024
- 3-seed ensemble：ROC AUC 0.9349 ± 0.0012，PR AUC 0.5299 ± 0.0029
- 相对当前 full ensemble：ROC AUC +0.0038，PR AUC +0.0194
- 相对同一评估协议下的冻结 m6Anet 分支（0.9198 / 0.4833）：ROC AUC +0.0151，PR AUC +0.0466
- 20 epoch + early stopping 长训练对照结果与 5 epoch 完全一致，三个 seed 最优 epoch 仍为 4、5、4

为什么当前 full 不是最好：

1. **冻结基础分支限制了表示适配**
   - 冻结 full 的验证 PR AUC 峰值均值约 0.4789
   - `train_base` 约 0.4898，`from_scratch` 约 0.5002
   - 冻结时残差平均绝对值约 1.70，from-scratch 约 3.49
   - 说明冻结分支像一个固定的强先验，新增的 context/segmentation 分支只能在它的判断附近做小修正；解冻或从头训练后，基础表示与新分支可以共同适配，模型收益更大

2. **clip=2.5 截断了有信息的尾部特征**
   - 约 2.4% 的标准化特征值超过 ±2.5
   - 约 18.5% 的 read 至少有一个特征被裁剪
   - 去掉 clip 在冻结、train_base 和 from_scratch 设置下整体上都带来正向收益，说明当前裁剪偏强

3. **consistency 不是当前配置落后的主要原因**
   - 在当前 full 中去掉 consistency 略有提升，但在最优 `context_residual_final` 中保留 consistency 反而略好
   - 其影响明显小于基础分支是否训练和是否 clip，因此应作为次要超参数看待

4. **结论**
   - 当前 full 是偏保守配置，适合作为“m6Anet + 小幅残差修正”的起点，但不是最优
   - 当前最优方向是：**from-scratch + 不裁剪 + consistency=0.05**
   - 如果希望保留 m6Anet 预训练影响，次优方案是 `train_base_no_clip_no_consistency`，ensemble PR 为 0.5200

### 8. k-mer segmentation 探索

- 代码：`work\segm6a\models\kmer_segmentation_mil.py`、`work\segm6a\train_kmer_segmentation.py`
- `kmer_segmentation_smoke`：1 epoch，Test ROC AUC 0.9005，Test PR AUC 0.4270
- `kmer_segmentation_mil`：目前只有 `best_model.pt`，没有完整训练指标和日志

该方向目前为探索性分支，不是当前主线。

## 已移除的旧方案

早期独立的 3 位置 segmentation-aware 模型效果不理想，相关代码、配置、启动脚本和实验结果已从项目中删除，不再作为当前路线。当前主线的 segmentation 组件属于 `ContextResidualMILModel` 内部结构，与旧方案不同。

## 当前状态

- 正式 m6Anet 复现、固定窗口 baseline、ContextResidual 主模型和完整多 seed 消融均已完成
- 正式多 seed 消融矩阵和组合配置搜索均已完成
- 正式主配置为 `configs\context_residual_final.yaml`：ensemble ROC 0.9349、PR 0.5299
- 旧配置 `configs\context_residual_minimal.yaml`（冻结基础分支 + clip=2.5 + consistency=0.05）保留为消融基线，不再作为正式主配置
- 当前没有仍在运行的训练进程
- 还没有使用原始 FAST5 长电流窗口

## 下一步

1. 以 `context_residual_final.yaml` 作为正式主配置，用正式命名重跑并固定最终 5-seed 主实验
2. 如果需要保留 m6Anet 预训练联系，将 `train_base_no_clip_no_consistency` 作为可选对照，而不是主结果
3. 用最终选定配置固定最终 5-seed 主结果、ensemble、bootstrap 和 coverage-stratified 分析
4. 增加跨数据集、跨 chemistry 验证
5. 生成最终论文主表、消融表和图表
6. 每次确定最终配置和实验后及时做 Git commit，保持代码、配置和文档同步
7. 根据最终结果决定是否升级到原始 FAST5 长信号方向