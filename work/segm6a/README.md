# segm6a 项目说明

本目录用于开发以 m6Anet 为强 baseline 的 context-aware residual m6A detection 模型。官方源码 `m6anet/` 保持不动，仅作为数据处理参考、强 baseline 和评价标准。

ContextResidualMIL 是在 m6Anet read-level MIL 框架上的扩展，而不是完全脱离 m6Anet 的独立架构：它继承 m6Anet 的输入形式、read-level 编码器和 noisy-OR 聚合思想，并新增位置对比特征、motif-aware soft segmentation、read-context Transformer、多统计量聚合和残差校准。当前冻结主配置为 `context_residual_final_v2.yaml`；它不加载 m6Anet 权重、端到端随机初始化训练，但结构上仍保留 m6Anet-compatible read branch。

项目当前状态和最终结果以根目录的 `PROJECT_STATE.md` 为准。

## 当前主线

主方法：`ContextResidualMILModel`

当前冻结主配置：`configs/context_residual_final_v2.yaml`（v1 `context_residual_final.yaml` 保留为历史参考）

核心文件：

- `models/context_residual_mil.py`：主模型
- `datasets/hct116_dataset.py`：原始 labelled 数据读取
- `datasets/cached_hct116_dataset.py`：预处理缓存读取
- `train_context_residual.py`：主模型训练入口
- `configs/hepg2_context_pilot_v2.yaml`：HepG2 v2 域内 pilot 配置
- `evaluate_context_model.py`：单 checkpoint 评估
- `evaluate_context_ensemble.py`：多模型、多视角 ensemble 评估
- `run_final_ablation.ps1`：v1 历史 5-seed 主模型和消融实验
- `summarize_final_ablation.py`：v1 历史消融汇总与配对 bootstrap
- `train_baselines_cached.py`：5-seed 缓存 baseline 训练
- `evaluate_baseline_ensemble.py`：5-model × 5-view baseline ensemble 评估
- `evaluate_official_m6anet_reference.py`：官方 m6Anet 同协议参考与 paired bootstrap
- `build_paper_statistics.py`：统一主表、coverage 分层与校准汇总
- `run_baselines_cached_5seed.ps1`：MLP/CNN 5-seed cached baseline 一键脚本
- `run_v1_multiseed.ps1`：早期多 seed 运行脚本
- `run_baselines.ps1`：早期单 seed/strided baseline 运行脚本（历史对照）
- `train_m6anet_cached.py`：使用项目缓存复现与官方实现等价的 m6Anet 训练（用于 HepG2 5-seed 域内基线）
- `evaluate_hepg2_generalization.py`：HepG2 零样本与域内 5-seed 系统泛化评估
- `run_hepg2_multiseed.ps1`：HepG2 ContextResidualMIL/m6Anet 5-seed 训练与评估一键脚本（默认 v2，可用 `-ModelVersion v1` 复现历史）
- `analysis/summarize_extension_search.py`：汇总位置对比、增强和更多 read 的性能补强结果
- `analysis/audit_hct116_split.py`：HCT116 数据划分/重复/归一化因子审计
- `analysis/evaluate_matched_m6anet.py`：训练协议对齐的 m6Anet 5-seed 评估
- `analysis/mechanism_controls.py`：read 顺序、位置块和 motif 负向控制
- `build_hepg2_natural_cache.py`、`analysis/evaluate_hepg2_natural_prevalence.py`：HepG2 natural-prevalence 补充分析
- `run_contrast_ablation.ps1`、`summarize_contrast_ablation.py`：v2 一因子消融与配对 bootstrap
- `run_baseline_mlp_wide.ps1`：参数匹配宽 MLP baseline

模型输入为每个 site 的 20 条 read、3 位置 × 3 统计量归一化特征，经过 m6Anet-compatible read branch、soft segmentation、read-context Transformer、multi-pooling 和残差修正后输出 site-level 概率。

## 性能补强探索（位置对比 / 增强 / 更多 read）

配置：`configs/exp_contrast.yaml`、`exp_aug_only.yaml`、`exp_contrast_aug.yaml`、`exp_contrast_r40.yaml`

结果：`experiments/extension_search/extension_summary.md`

位置对比特征为每条 read 增加 center−left、center−right、left−right 共 9 维差异，并将其 bag mean/std 加入 site MLP。Seed-42 单模型对照显示：原 final 0.92754 ROC / 0.51716 PR；位置对比提升到 0.93173 / 0.52374；仅增强为 0.92994 / 0.52000；位置对比 + 增强为 0.93105 / 0.52120；位置对比 + 40-read 训练为 ROC 0.93468 / PR 0.51523。增强没有叠加收益，40-read 的 ROC 提升没有转化为 PR 提升。

五 seed 位置对比候选（seeds 42–46）：

| 指标 | 单模型均值 | 5-model × 5-view ensemble |
|---|---:|---:|
| ROC AUC | 0.93224 ± 0.00110 | **0.93902 ± 0.00104** |
| PR AUC | 0.52037 ± 0.00856 | **0.53694 ± 0.00224** |
| Accuracy | 0.96258 ± 0.00252 | **0.96399 ± 0.00125** |
| F1 | 0.54611 ± 0.00622 | **0.55322 ± 0.00889** |
| MCC | 0.52810 ± 0.00578 | **0.53554 ± 0.00741** |

相对 m6Anet（ROC 0.91979 / PR 0.48329），paired bootstrap 为 ΔPR +0.05475（95% CI +0.03818 至 +0.07188），ΔROC +0.01868（95% CI +0.01317 至 +0.02434）。该配置现已冻结为 v2 最终主模型：`configs/context_residual_final_v2.yaml`，manifest 为 `final_v2_model_manifest.json`。

## v2 最终主模型消融与 P0 逻辑闭环

脚本：`run_contrast_ablation.ps1`、`summarize_contrast_ablation.py`

配置：

- `configs/context_residual_final_v2.yaml`：冻结主模型
- `configs/final_ablations_contrast/without_segmentation.yaml`
- `configs/final_ablations_contrast/without_transformer.yaml`
- `configs/final_ablations_contrast/without_consistency.yaml`

结果：`experiments/final_ablation_contrast/summary.md`

协议：seeds 42–46，5 epochs，5 个 20-read view，5-model × 5-view ensemble，3 个评估 view seed。

| Variant | Single ROC | Single PR | Ensemble ROC | Ensemble PR | ΔEnsemble PR | Bootstrap ΔPR 95% CI |
|---|---:|---:|---:|---:|---:|---:|
| **ContextResidualMIL v2 (full)** | **0.9322 ± 0.0011** | **0.5204 ± 0.0086** | **0.9390 ± 0.0010** | **0.5369 ± 0.0022** | — | — |
| w/o segmentation | 0.9314 ± 0.0035 | 0.5156 ± 0.0080 | 0.9390 ± 0.0004 | 0.5305 ± 0.0034 | -0.0064 | [-0.0130, +0.0004] |
| w/o Transformer | 0.9306 ± 0.0029 | 0.5187 ± 0.0084 | 0.9355 ± 0.0010 | 0.5291 ± 0.0034 | -0.0079 | [-0.0158, -0.0016] |
| w/o consistency | 0.9317 ± 0.0015 | 0.5193 ± 0.0079 | 0.9386 ± 0.0011 | 0.5369 ± 0.0025 | -0.0000 | [-0.0013, +0.0010] |

解释：Transformer 的 ensemble PR 下降 CI 不跨 0；segmentation 为方向性但边界性贡献；consistency 没有实际 ensemble PR 收益，只能作为辅助训练正则项。v1 消融（`experiments/final_ablation/summary.md`）保留为历史参考，不再作为当前最终模型结果。

### P0 协议审计与对照

- 数据审计：`experiments/protocol_audit/hct116_split_audit.md`。Train/Val/Test transcript overlap=0、exact site overlap=0、split 内重复=0，`n_reads >= 20` 计数与原始 labelled 表一致。
- 训练协议对齐 m6Anet：`experiments/matched_protocol/m6anet_matched_protocol_5seed.md`。5-seed 5-epoch ensemble ROC/PR = **0.90778 / 0.45952**；去掉欠拟合 seed43 的收敛 4-seed 敏感性为 **0.91392 / 0.48356**；v2 相对收敛 4-seed m6Anet 的 ΔPR = **+0.05314**，95% CI [+0.03594, +0.06937]。
- 机制控制：`experiments/protocol_audit/mechanism_controls_contrast.md`。read 顺序反转数值不变；位置块旋转使 PR 下降 0.3596；k-mer ID 置零使 PR 下降 0.3150。
- 参数匹配宽 MLP：141,985 参数（v2 为 144,855 参数），ensemble ROC/PR = **0.86274 / 0.34368**，远低于 v2。结果在 `experiments/baseline_mlp_wide_cached_5seed/`。

## v1 论文级主表与统计（历史底稿，尚未按用户授权更新为 v2）

脚本：`build_paper_statistics.py`、`evaluate_official_m6anet_reference.py`

结果目录：`experiments/final_analysis/`

- `official_m6anet_reference.json/.npz`：官方 m6Anet `avg_loss` 在相同 5-view 协议下的参考结果，以及 final seed-42 ensemble 与 m6Anet 的 paired bootstrap
- `paper_statistics.json`：完整统计（主表、消融、bootstrap、coverage、校准）
- `paper_statistics.md`：可读汇总表

统一协议：同一 HCT116 Test split（17,559 sites，734 positive）；m6Anet 为 1 model × 5 views，MLP/CNN 与 ContextResidualMIL 为 5-seed × 5-view ensemble；ensemble 列在 3 个评估 view seed（42、123、2024）上汇总。5-seed 方法的单模型列为 5 个训练 seed 的 mean ± s.d.，m6Anet 单模型/ensemble 列与所有 ensemble 列为 3 个评估 view seed 的 mean ± s.d.。

| 方法 | 单模型 ROC | 单模型 PR | Ensemble ROC | Ensemble PR | Ensemble F1 | Ensemble MCC |
|---|---:|---:|---:|---:|---:|---:|
| m6Anet（官方 `avg_loss`） | 0.9198 ± 0.0007 | 0.4833 ± 0.0040 | 0.9198 ± 0.0007 | 0.4833 ± 0.0040 | 0.5177 ± 0.0054 | 0.4963 ± 0.0059 |
| Fixed-window MLP MIL | 0.8257 ± 0.0050 | 0.3000 ± 0.0087 | 0.8251 ± 0.0010 | 0.3032 ± 0.0030 | 0.3659 ± 0.0078 | 0.3411 ± 0.0045 |
| Fixed-window CNN MIL | 0.8382 ± 0.0008 | 0.2909 ± 0.0049 | 0.8385 ± 0.0014 | 0.2935 ± 0.0041 | 0.3548 ± 0.0042 | 0.3259 ± 0.0041 |
| **ContextResidualMIL (final)** | **0.9300 ± 0.0022** | **0.5123 ± 0.0061** | **0.9379 ± 0.0008** | **0.5306 ± 0.0022** | **0.5504 ± 0.0127** | **0.5315 ± 0.0124** |

Paired bootstrap（final vs m6Anet，seed 42，1,000 次）：ΔPR = +0.0492，95% CI [+0.0309, +0.0674]，P(ΔPR>0) = 1.000；ΔROC = +0.0178，95% CI [+0.0129, +0.0237]。

Coverage-stratified 与校准结果见 `experiments/final_analysis/paper_statistics.md`：final 在 4 个 coverage 层的 PR 均高于 m6Anet；final Brier 0.0717 / ECE 0.1450，m6Anet 0.0813 / 0.1666。

## 固定窗口 baseline

当前论文主表使用 5-seed cached 协议：

- `models/baseline_fixed_window.py`
- `train_baselines_cached.py`
- `evaluate_baseline_ensemble.py`
- `configs/baseline_mlp.yaml`
- `configs/baseline_cnn.yaml`
- `run_baselines_cached_5seed.ps1`

结果位于 `experiments/baseline_mlp_cached_5seed/` 和 `experiments/baseline_cnn_cached_5seed/`。协议为 seeds 42–46、每模型 5 epochs、同一 HCT116 cache 和 Test split、随机 20-read view、5-model × 5-view ensemble、3 个评估 view seed。

| 模型 | 单模型 ROC | 单模型 PR | Ensemble ROC | Ensemble PR | Ensemble F1 | Ensemble MCC |
|---|---:|---:|---:|---:|---:|---:|
| Fixed-window MLP MIL | 0.8257 ± 0.0050 | 0.3000 ± 0.0087 | 0.8251 ± 0.0010 | 0.3032 ± 0.0030 | 0.3659 ± 0.0078 | 0.3411 ± 0.0045 |
| Fixed-window CNN MIL | 0.8382 ± 0.0008 | 0.2909 ± 0.0049 | 0.8385 ± 0.0014 | 0.2935 ± 0.0041 | 0.3548 ± 0.0042 | 0.3259 ± 0.0041 |
| Wide MLP（141,985 参数，参数匹配） | 0.8614 ± 0.0024 | 0.3384 ± 0.0074 | 0.8627 ± 0.0018 | 0.3437 ± 0.0036 | — | — |

早期 `experiments/baseline_mlp/` 和 `experiments/baseline_cnn/` 是单 seed + strided sampling 的历史结果，仅作历史对照，不进入论文主表。

## k-mer 探索分支

- `models/kmer_segmentation_mil.py`
- `train_kmer_segmentation.py`
- `configs/kmer_segmentation.yaml`
- `run_kmer_segmentation.ps1`

该分支当前不是主线，完整实验尚未收尾。

## HepG2 外部验证与 5-seed 系统泛化（v2）

HCT116 replicate 4 run 3 已删除，因为它只是同一细胞系、同一 chemistry 的独立 run，不能作为第二数据集/第二 chemistry 验证。最终选择 SG-NEx HepG2 replicate 6 run 1 作为外部数据，并使用 m6A-Atlas GSE121942 Control（HepG2 miCLIP）作为正交外部标签。HepG2 分析已经切换到冻结主模型 v2。

### 全量 external matched（4,116 sites；686 positive，零样本）

使用 `evaluate_external_validation.py`、`configs/context_residual_final_v2.yaml`、v2 seeds 42–46；结果：`experiments/external_validation/hepg2_gse121942_control_matched_v2.json/.md/.npz`。

| 模型 | Ensemble ROC AUC | Ensemble PR AUC |
|---|---:|---:|
| ContextResidualMIL v2 | **0.5418 ± 0.0009** | **0.1819 ± 0.0005** |
| m6Anet（同协议） | 0.5310 ± 0.0021 | 0.1807 ± 0.0007 |
| Δ（v2 − m6Anet） | +0.0108 | +0.0012，bootstrap 95% CI [-0.0042, +0.0072] |

结论：HepG2 全量 matched 集上两个模型都接近随机，v2 没有可靠的零样本跨细胞系泛化能力。v1 历史结果为 ROC/PR = 0.5374 / 0.1808。

### HepG2 5-seed 域内系统泛化（v2）

脚本：`run_hepg2_multiseed.ps1`、`evaluate_hepg2_generalization.py`；v2 域内配置：`configs/hepg2_context_pilot_v2.yaml`；结果：`experiments/hepg2_pilot/generalization_analysis_v2.md/.json/.npz`。

- 数据：Train 2,880（480 pos）/ Val 618（103 pos）/ Test 618（103 pos），transcript-level 严格不相交
- ContextResidualMIL v2 与 m6Anet 均使用 seeds 42–46、10 epochs、5 个独立 20-read view、5-model × 5-view ensemble、3 个评估 view seed
- m6Anet 训练由 `train_m6anet_cached.py` 在项目 cache 上完成，前向与官方 m6Anet 等价

| 设置 | 模型 | ROC AUC | PR AUC | Accuracy | F1 | MCC |
|---|---|---:|---:|---:|---:|---:|
| HCT116 → HepG2 零样本 | ContextResidualMIL v2 | 0.5521 ± 0.0055 | 0.1890 ± 0.0044 | — | — | — |
| HCT116 → HepG2 零样本 | m6Anet | 0.5324 ± 0.0007 | 0.1799 ± 0.0009 | — | — | — |
| HepG2 域内 5-seed | ContextResidualMIL v2 | **0.6768 ± 0.0023** | **0.3141 ± 0.0021** | 0.7023 ± 0.0126 | 0.3440 ± 0.0186 | 0.1796 ± 0.0224 |
| HepG2 域内 5-seed | m6Anet | 0.5628 ± 0.0046 | 0.1967 ± 0.0049 | 0.2470 ± 0.0178 | 0.2964 ± 0.0030 | 0.0724 ± 0.0107 |

v2 域内相对 m6Anet 的 ensemble 增益为 ROC +0.1229、PR +0.1184；paired bootstrap ΔPR = +0.1184（95% CI +0.0414 至 +0.2039），ΔROC = +0.1229（95% CI +0.0603 至 +0.1904）。in-domain minus zero-shot 的 v2 gap 为 ΔROC +0.1247 / ΔPR +0.1251，m6Anet 为 +0.0304 / +0.0168。四个 coverage 层中 v2 域内均优于 m6Anet；高覆盖层（>=128 reads）ROC/PR = 0.7392 / 0.4298，m6Anet 为 0.4556 / 0.1512。限制是 test 仅有 618 sites / 103 positives，且同时改变细胞系、测序 run 和标签 assay。

### HepG2 natural-prevalence 补充分析（v2）

使用 `build_hepg2_natural_cache.py` 和 `analysis/evaluate_hepg2_natural_prevalence.py`，从现有 HepG2 processed 数据构建 natural-prevalence Val/Test cache。natural Test 为 36,172 sites（103 positive + 36,069 negative_background），prevalence 0.2848%，包含与 matched Test 完全相同的 103 个 positive site key。

| Setting | Model | ROC AUC | PR AUC |
|---|---|---:|---:|
| Zero-shot | ContextResidualMIL v2 | 0.4931 | 0.0028 |
| Zero-shot | m6Anet（50-epoch reference） | 0.4663 | 0.0026 |
| In-domain | ContextResidualMIL v2 | **0.6804** | **0.0084** |
| In-domain | m6Anet（5-seed cached） | 0.5522 | 0.0036 |

域内 paired bootstrap ΔPR = +0.0052（95% CI +0.0012 至 +0.0112），ΔROC = +0.1282（95% CI +0.0622 至 +0.1942）；zero-shot 差异不显著。`negative_background` 并非实验验证阴性，且 0.28% prevalence 下 F1/MCC 阈值不稳定，因此只作为 matched 设计的敏感性补充。结果：`experiments/hepg2_pilot/natural_prevalence_analysis_v2.md/.json/.npz`。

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

HepG2 外部验证数据位于：

```text
D:/Program_projects/m6Anet/data/public/m6Anet/SGNex_HepG2_directRNA_replicate6_run1
D:/Program_projects/m6Anet/data/public/external_candidates/m6A_Atlas
D:/Program_projects/m6Anet/data/public/external_candidates/liftover
```

HepG2 matched 外部验证缓存位于：

```text
D:/Program_projects/m6Anet/work/segm6a/cache/hepg2_gse121942_matched
```

## 重要原则

- 不修改官方 `D:\Program_projects\m6Anet\m6anet` 源码；
- 所有新模型代码放在 `work/segm6a/`；
- 将 ContextResidualMIL 定位为 m6Anet 框架的 context-aware 扩展，不宣称完全独立发明；
- 所有比较使用相同 HCT116 数据划分和评价脚本；
- 当前冻结最终模型为 v2：使用官方 normalization factors 和 9 维位置对比特征，不再增加额外特征裁剪；
- v1 结果只作为历史参考；v2 主模型、消融、匹配 m6Anet baseline、审计和 HepG2 分析以 `PROJECT_STATE.md` 为准；
- 按用户要求，论文/Word 暂不改动；项目侧补齐证据后再等待用户明确授权同步论文。
