# segm6a 项目说明

本目录用于开发以 m6Anet 为强 baseline 的 context-aware residual m6A detection 模型。官方源码 `m6anet/` 保持不动，仅作为数据处理参考、强 baseline 和评价标准。

项目当前状态、真实指标和下一步计划以根目录的 `PROJECT_STATE.md` 为准。

## 当前主线

主方法：`ContextResidualMILModel`

核心文件：

- `models/context_residual_mil.py`：当前主线模型
- `datasets/hct116_dataset.py`：原始 labelled 数据读取
- `datasets/cached_hct116_dataset.py`：预处理缓存读取
- `train_context_residual.py`：主线训练
- `evaluate_context_model.py`：单 checkpoint 评估
- `evaluate_context_ensemble.py`：多模型、多视角 ensemble 评估
- `run_v1_multiseed.ps1`：运行 seed 43 / 44
- `configs/context_residual_minimal.yaml`：当前主配置

模型输入为每个 site 的 20 条 read、3 位置 × 3 统计量特征，经过冻结 m6Anet 分支、soft segmentation、read-context Transformer、multi-pooling 和残差修正后输出 site-level 概率。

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
├── configs/        训练配置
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
- 所有比较使用相同 HCT116 数据划分和评价脚本；
- 不恢复已被移除的旧 3 位置独立 segmentation 方案；
- 最终实验矩阵以 `PROJECT_STATE.md` 中的下一步计划为准。
