# segm6a 项目说明

本目录用于开发以 m6Anet 为强 baseline 的 context-aware residual m6A detection 模型。官方源码 `m6anet/` 保持不动，仅作为数据处理参考、强 baseline 和评价标准。

ContextResidualMIL 是在 m6Anet read-level MIL 框架上的扩展，而不是完全脱离 m6Anet 的独立架构：它继承 m6Anet 的输入形式、read-level 编码器和 noisy-OR 聚合思想，并新增 motif-aware soft segmentation、read-context Transformer、多统计量聚合和残差校准。最终配置 `context_residual_final.yaml` 不加载 m6Anet 权重、端到端训练，但结构上仍保留 m6Anet-compatible read branch。

项目当前状态和最终结果以根目录的 `PROJECT_STATE.md` 为准。

## 当前主线

主方法：`ContextResidualMILModel`

正式主配置：`configs/context_residual_final.yaml`

核心文件：

- `models/context_residual_mil.py`：主模型
- `datasets/hct116_dataset.py`：原始 labelled 数据读取
- `datasets/cached_hct116_dataset.py`：预处理缓存读取
- `train_context_residual.py`：主模型训练入口
- `evaluate_context_model.py`：单 checkpoint 评估
- `evaluate_context_ensemble.py`：多模型、多视角 ensemble 评估
- `run_final_ablation.ps1`：最终 5-seed 主模型和消融实验
- `summarize_final_ablation.py`：最终消融汇总与配对 bootstrap
- `run_v1_multiseed.ps1`：早期多 seed 运行脚本
- `run_baselines.ps1`：固定窗口 baseline 运行脚本

模型输入为每个 site 的 20 条 read、3 位置 × 3 统计量归一化特征，经过 m6Anet-compatible read branch、soft segmentation、read-context Transformer、multi-pooling 和残差修正后输出 site-level 概率。

## 最终论文级消融

脚本：

`run_final_ablation.ps1`

配置：

- `configs/context_residual_final.yaml`：最终主模型
- `configs/final_ablations/without_segmentation.yaml`
- `configs/final_ablations/without_transformer.yaml`
- `configs/final_ablations/without_consistency.yaml`

结果：`experiments/final_ablation/summary.md`

统一协议：seeds 42-46，5 个 20-read view，5-model × 5-view ensemble，3 个评估 view seed。

| 模型 | Ensemble ROC | Ensemble PR |
|---|---:|---:|
| **ContextResidualMIL (final)** | **0.9379 ± 0.0008** | **0.5306 ± 0.0022** |
| w/o segmentation | 0.9362 ± 0.0008 | 0.5240 ± 0.0042 |
| w/o Transformer | 0.9349 ± 0.0010 | 0.5237 ± 0.0047 |
| w/o consistency | 0.9375 ± 0.0008 | 0.5283 ± 0.0027 |

## 固定窗口 baseline

- `models/baseline_fixed_window.py`
- `train_baselines.py`
- `configs/baseline_mlp.yaml`
- `configs/baseline_cnn.yaml`
- `run_baselines.ps1`

结果位于 `experiments/baseline_mlp/` 和 `experiments/baseline_cnn/`。

## k-mer 探索分支

- `models/kmer_segmentation_mil.py`
- `train_kmer_segmentation.py`
- `configs/kmer_segmentation.yaml`
- `run_kmer_segmentation.ps1`

该分支当前不是主线，完整实验尚未收尾。

## 外部验证（候选数据集待用户确认）

HCT116 replicate 4 run 3 已删除：它只是同一细胞系、同一 chemistry 的独立 run，不能作为论文中的第二数据集/第二 chemistry 验证。HEK293T 原始 FAST5 约 38 GB，也不作为当前路线。

保留的通用脚本：

- `prepare_external_dataset.py`：将外部 processed m6Anet 数据与标签转换为与训练缓存兼容的格式
- `evaluate_external_validation.py`：加载最终 5 个 checkpoint 和 m6Anet baseline，在外部缓存上计算 ROC/PR、配对 bootstrap，并保存 JSON/Markdown/NPZ

当前候选检查结果：

- **A549（不采用）**：rep5 `n_reads >= 20` 仅 50 个 positive sites；rep6 为 227 个 positive transcript pairs；覆盖度不足，rep5/rep6 元数据已删除。
- **HepG2（首选）**：SG-NEx HepG2 rep6 `data.info` 中 `n_reads >= 20` 有 247,181 个位点；m6A-Atlas HepG2 GSE73405 Control 子集匹配到 **2,148** 个 positive transcript pairs（1,314 unique sites），足够做外部评估。
- 采用 HepG2 需下载 `data.json`（2,448.4 MB）；目前未下载，等待用户确认。

已被排除/暂不采用：

- HCT116 其他 replicate/run：同细胞系同 chemistry，已删除
- HEK293T 原始 FAST5：约 38 GB，不采用
- NanoBaseLib/ENA curlcake：下载速度很慢或需要额外预处理，暂不作为首选

## 目录结构

```text
segm6a/
├── datasets/       DataLoader 与缓存读取
├── models/         baseline、ContextResidualMIL 与 k-mer 模型
├── configs/        主配置、消融配置和 baseline 配置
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

完整训练缓存位于：

```text
D:/Program_projects/m6Anet/work/segm6a/cache/hct116_full
```

外部验证候选数据调研文件：

```text
D:/Program_projects/m6Anet/data/public/external_candidates/m6A_Atlas
D:/Program_projects/m6Anet/data/public/external_candidates/liftover
D:/Program_projects/m6Anet/data/public/m6Anet/SGNex_HepG2_directRNA_replicate6_run1
```

HEK293T/Arabidopsis 外部标签表位于：

```text
D:/Program_projects/m6Anet/data/public/external_validation
```

## 重要原则

- 不修改官方 `D:\Program_projects\m6Anet\m6anet` 源码；
- 所有新模型代码放在 `work/segm6a/`；
- 将 ContextResidualMIL 定位为 m6Anet 框架的 context-aware 扩展，不宣称完全独立发明；
- 所有比较使用相同 HCT116 数据划分和评价脚本；
- 最终模型直接使用归一化特征，不再增加额外特征裁剪；
- 最终实验矩阵以 `PROJECT_STATE.md` 中的结果和下一步计划为准。
