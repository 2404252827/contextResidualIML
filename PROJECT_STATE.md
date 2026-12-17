# m6Anet 项目状态

更新时间：2026-12-17

## 项目目标

以 m6Anet 为强 baseline，构建 context-aware residual MIL m6A detection 模型，最终形成方法论文。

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

注意：不存在单一 checkpoint 同时取得 0.9122 ROC AUC 和 0.4701 PR AUC。当前 ContextResidual 模型加载的是 `avg_loss.pt`，因此对应的 m6Anet 基线为 **ROC AUC 0.9067、PR AUC 0.4701**。

### 2. DataLoader 与完整数据缓存

文件：

- `work\segm6a\datasets\hct116_dataset.py`
- `work\segm6a\datasets\cached_hct116_dataset.py`
- `work\segm6a\datasets\__init__.py`
- `work\segm6a\tests\test_dataloader.py`

已生成完整数据缓存：

`work\segm6a\cache\hct116_full`

缓存包含 Train / Val / Test 的特征、k-mer ID、标签、read 数和 site 元信息，总大小约 383 MB。每个 site 最多采样 20 条 read，原始特征形状为 `[B, 20, 9]`，在 3 位置模型中重排为 `[B, 20, 3, 3]`。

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

模型流程：

```text
site bag [B, 20, 3, 3]
-> 冻结的 m6Anet read branch
-> motif embedding + 3 位置 soft segmentation
-> permutation-equivariant read-context Transformer
-> attention pooling 与多统计量聚合
-> noisy-OR
-> 基于 m6Anet site logit 的残差修正 delta
-> site probability
```

关键设计：

- 加载并冻结完整 50 epoch m6Anet 的 `avg_loss.pt` checkpoint
- 残差修正初始化为 0，模型初始状态等价于 m6Anet
- 训练只使用 site-level 标签
- 采用多视角 read 采样、multi-view consistency、segmentation auxiliary loss 和 residual regularization
- 当前仍使用 m6Anet 的 3 位置 × 3 统计量特征，尚未直接使用原始 FAST5 长电流窗口

### 5. 多 seed 结果

单 checkpoint、3 个 20-read view 平均：

| 实验 | Best epoch | Test ROC AUC | Test PR AUC |
|---|---:|---:|---:|
| ContextResidual seed 42（`context_residual_minimal_12ep`） | 3 | 0.9226 | 0.5020 |
| ContextResidual seed 43（`context_residual_v1_seed43`） | 5 | 0.9293 | 0.5077 |
| ContextResidual seed 44（`context_residual_v1_seed44`） | 2 | 0.9262 | 0.4968 |

3 个模型 × 5 个独立 20-read view 的 ensemble 评估：

结果文件：`work\segm6a\experiments\diagnostics\carmil_v1_3seed_ensemble_evaluation.json`

| 评估对象 | ROC AUC | PR AUC |
|---|---:|---:|
| 冻结 m6Anet 分支，同一多视角协议 | 0.9198 ± 0.0007 | 0.4833 ± 0.0040 |
| ContextResidual 3-model × 5-view ensemble | 0.9292 ± 0.0012 | 0.5128 ± 0.0059 |
| 提升 | +0.0087 | +0.0293 |

第一个评估 seed 的 bootstrap 结果（1000 次）：

- ΔPR AUC：+0.0293，95% CI [0.0200, 0.0386]
- ΔROC AUC：+0.0087，95% CI [0.0051, 0.0120]

### 6. 初步消融

同一 seed 42 配置下的初步结果：

| 实验 | Test ROC AUC | Test PR AUC |
|---|---:|---:|
| 完整 ContextResidual | 0.9226 | 0.5020 |
| 去掉 multi-view consistency | 0.9225 | 0.4928 |
| 去掉 segmentation 分支 | 0.9216 | 0.4904 |
| 去掉 read-context Transformer | 0.9225 | 0.4798 |

当前结论：Transformer 对 PR AUC 的提升最明显，segmentation 和 consistency 也有正向作用。但这些结果主要是单 seed、短训练，仍需补成多 seed 最终消融。

### 7. k-mer segmentation 探索

- 代码：`work\segm6a\models\kmer_segmentation_mil.py`、`work\segm6a\train_kmer_segmentation.py`
- `kmer_segmentation_smoke`：1 epoch，Test ROC AUC 0.9005，Test PR AUC 0.4270
- `kmer_segmentation_mil`：目前只有 `best_model.pt`，没有完整训练指标和日志

该方向目前为探索性分支，不是当前主线。

## 已移除的旧方案

早期独立的 3 位置 segmentation-aware 模型效果不理想，相关代码、配置、启动脚本和实验结果已从项目中删除，不再作为当前路线。当前主线的 segmentation 组件属于 `ContextResidualMILModel` 内部结构，与旧方案不同。

## 当前状态

- 当前主方法是 `ContextResidualMILModel`
- 已有 3 个 seed 的 checkpoint 和 ensemble 评估结果
- 在统一多视角评估协议下，ensemble 相对冻结 m6Anet 分支提升约 +0.0087 ROC AUC、+0.0293 PR AUC
- 当前没有仍在运行的训练进程
- 还没有使用原始 FAST5 长电流窗口
- 当前项目的主要短板已经不在“模型是否能超过 baseline”，而在“最终消融是否完整、评价协议是否统一、文档和版本管理是否收尾”

## 下一步

1. 补跑 `ablation_from_scratch.yaml`，验证不使用 m6Anet 预训练 checkpoint 时模型的独立性能
2. 补跑 `ablation_no_clip.yaml`
3. 将已有消融扩展到多 seed，并固定统一的评估协议
4. 统一报告单 checkpoint、multi-view 和 ensemble 三套结果，避免指标口径混用
5. 生成最终主结果表、消融表和 coverage-stratified 分析图
6. 整理完成后做一次完整 Git commit
7. 根据最终结果决定是否继续升级到原始 FAST5 长信号方向
