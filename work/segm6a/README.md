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

## 外部验证（数据已准备，正式评估待运行）

脚本：

- `prepare_external_dataset.py`：将外部 processed m6Anet 数据与标签转换为与训练缓存兼容的格式
- `evaluate_external_validation.py`：加载最终 5 个 checkpoint 和 m6Anet baseline，在外部缓存上计算 ROC/PR、配对 bootstrap，并保存 JSON/Markdown/NPZ
- `run_external_hct116_rep4.ps1`：HCT116 replicate 4 run 3 一键运行脚本

已准备数据：

- 来源：SG-NEx `SGNex_Hct116_directRNA_replicate4_run3`，与训练来源 replicate 3 run 1 独立
- 标签：`HCT116_full_labelled/data.readcount.labelled`，按 `(transcript_id, transcript_position)` 匹配
- 缓存：`cache/hct116_replicate4_run3_external/Test/`
- `n_reads >= 20`：138,652 个位点（6,548 阳性），16,800,047 条 read
- 原始 split：Train 94,923 / Val 23,952 / Test 19,777

评估时输出 `all`、`heldout_test`、`heldout_val`、`seen_train_positions` 四组结果。`heldout_test` 是主要 cross-run 指标；`seen_train_positions` 用于检查模型是否依赖训练位点记忆。

运行方式（明天执行正式评估）：

```powershell
cd D:\Program_projects\m6Anet\work\segm6a
.\run_external_hct116_rep4.ps1
```

预期输出：`experiments/external_validation/hct116_replicate4_run3.json`、同名 `.md` 和 `.npz`。

限制：这是独立 run 的 HCT116 direct RNA 数据，属于 cross-run 验证，不是跨细胞系或跨 chemistry 验证。HEK293T/Arabidopsis 标签表已保存在 `data/public/external_validation/`，但缺少对应 read-level processed m6Anet `data.json`，暂时不能直接运行。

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

HCT116 外部验证 processed 数据位于：

```text
D:/Program_projects/m6Anet/data/public/m6Anet/SGNex_Hct116_directRNA_replicate4_run3_full
```

外部验证缓存位于：

```text
D:/Program_projects/m6Anet/work/segm6a/cache/hct116_replicate4_run3_external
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
