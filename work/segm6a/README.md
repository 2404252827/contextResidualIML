# segm6a 项目说明

本目录用于开发以 m6Anet 为强 baseline 的 context-aware residual m6A detection 模型。官方源码 `m6anet/` 保持不动，仅作为数据处理参考、强 baseline 和评价标准。

ContextResidualMIL 是在 m6Anet read-level MIL 框架上的扩展，而不是完全脱离 m6Anet 的独立架构：它继承 m6Anet 的输入形式、read-level 编码器和 noisy-OR 聚合思想，并新增 motif-aware soft segmentation、read-context Transformer、多统计量聚合和残差校准。最终配置 `context_residual_final.yaml` 不加载 m6Anet 权重、端到端从零训练，但结构上仍保留 m6Anet-compatible read branch。

项目当前状态、真实指标和下一步计划以根目录的 `PROJECT_STATE.md` 为准。

## 当前主线

主方法：`ContextResidualMILModel`

核心文件：

- `models/context_residual_mil.py`：当前主线模型，支持 `freeze_base`
- `datasets/hct116_dataset.py`：原始 labelled 数据读取
- `datasets/cached_hct116_dataset.py`：预处理缓存读取
- `train_context_residual.py`：主线训练入口
- `evaluate_context_model.py`：单 checkpoint 评估
- `evaluate_context_ensemble.py`：多模型、多视角 ensemble 评估
- `run_v1_multiseed.ps1`：运行早期 seed 43 / 44 主实验
- `run_ablation_matrix.ps1`：运行正式多 seed 消融矩阵
- `run_full_long_control.ps1`：运行完整模型 20 epoch 对照
- `summarize_ablation.py`：汇总消融结果、生成 JSON/CSV/Markdown
- `run_ablation_combo_search.ps1`：运行组合配置搜索
- `run_best_combo_long_control.ps1`：运行最优组合的长期对照
- `summarize_combo_search.py`：汇总组合搜索
- `run_final_ablation.ps1`：运行最终论文级 5-seed 消融和 ensemble 评估
- `summarize_final_ablation.py`：汇总最终消融和配对 bootstrap
- `configs/final_ablations/`：最终主配置的一因子消融配置
- `configs/context_residual_final.yaml`：正式主配置
- `configs/context_residual_minimal.yaml`：旧冻结基础分支对照配置

模型输入为每个 site 的 20 条 read、3 位置 × 3 统计量特征，经过基础 m6Anet 分支、soft segmentation、read-context Transformer、multi-pooling 和残差修正后输出 site-level 概率。

## 消融实验

正式消融脚本：

```powershell
cd D:\Program_projects\m6Anet\work\segm6a
.\run_ablation_matrix.ps1
```

当前统一协议：seeds 42/43/44，5 个 20-read view；组件消融 5 epoch；`from_scratch` 最多 20 epoch + early stopping。

变体：

- `full`：冻结基础分支 + segmentation + Transformer + consistency + clip
- `no_consistency`：去掉 multi-view consistency loss
- `no_seg`：去掉 segmentation 分支
- `no_transformer`：去掉 read-context Transformer
- `no_clip`：不裁剪特征
- `train_base`：加载 m6Anet 权重但解冻基础分支
- `from_scratch`：不加载 m6Anet 权重，所有分支随机初始化

结果目录：`experiments/ablation_final/`，汇总文件为 `summary.md`、`summary.json`、`summary.csv`；长期对照在 `experiments/ablation_final_long/`。

组合配置搜索的最终主配置是 `configs/context_residual_final.yaml`（开发阶段目录名 `from_scratch_no_clip` 仅用于实验追溯）。结果在 `experiments/ablation_combo_search/`，长期对照在 `experiments/ablation_combo_search_long/`。

## 最终论文级消融（5 seeds）

脚本：`run_final_ablation.ps1`；配置：`configs/final_ablations/`；结果：`experiments/final_ablation/summary.md`。

最终主模型：5-seed ensemble ROC 0.9379 ± 0.0008，PR 0.5306 ± 0.0022。

- `without_segmentation`：ensemble PR 0.5240（相对主模型 -0.0066，bootstrap 95% CI [-0.0132, -0.0015]）
- `without_transformer`：ensemble PR 0.5237（-0.0069，[-0.0163, -0.0012]）
- `without_consistency`：ensemble PR 0.5283（-0.0023，[-0.0042, -0.0011]）
- `with_feature_clipping`：ensemble PR 0.5282（-0.0024，[-0.0049, +0.0013]）

## 固定窗口 baseline

- `models/baseline_fixed_window.py`
- `train_baselines.py`
- `configs/baseline_mlp.yaml`
- `configs/baseline_cnn.yaml`
- `run_baselines.ps1`

结果位于 `experiments/baseline_mlp/` 和 `experiments/baseline_cnn/`。

## k-mer 探索分支

k-mer segmentation 仍保留为探索性分支：

- `models/kmer_segmentation_mil.py`
- `train_kmer_segmentation.py`
- `configs/kmer_segmentation.yaml`
- `run_kmer_segmentation.ps1`

该分支目前不是主线，完整实验尚未收尾。

## 目录结构

```text
segm6a/
├── datasets/       DataLoader 与缓存读取
├── models/         baseline、ContextResidualMIL 与 k-mer 模型
├── configs/        训练和消融配置
├── tests/          DataLoader 测试
├── cache/          完整数据缓存（Git 忽略）
├── experiments/    实验输出（Git 忽略）
├── requirements.txt
└── README.md
```

## 数据来源

项目不复制原始数据，统一读取：

```text
D:/Program_projects/m6Anet/data/public/m6Anet/HCT116_full_labelled
```

完整缓存位于：

```text
D:/Program_projects/m6Anet/work/segm6a/cache/hct116_full
```

## 重要原则

- 不修改官方 `D:\Program_projects\m6Anet\m6anet` 源码；
- 所有新模型代码放在 `work/segm6a/`；
- 将 ContextResidualMIL 定位为 m6Anet 框架的 context-aware 扩展，不宣称完全独立发明；
- 所有比较使用相同 HCT116 数据划分和评价脚本；
- 不恢复已被移除的旧 3 位置独立 segmentation 方案；
- 最终实验矩阵以 `PROJECT_STATE.md` 中的下一步计划为准。
