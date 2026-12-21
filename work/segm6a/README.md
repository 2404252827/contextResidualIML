# segm6a 项目说明

本目录用于开发以 m6Anet 为强 baseline 的 context-aware residual m6A detection 模型。官方 `m6anet/` 源码保持不变，仅作为数据处理参考、baseline 和评价标准。

ContextResidualMIL 是 m6Anet read-level MIL 框架的 context-aware 扩展：保留 m6Anet-compatible read branch 和 noisy-OR 聚合，并加入 9 维位置对比特征、motif-aware soft segmentation、read-context Transformer、gated attention/multi-statistic pooling 和 residual calibration。模型不加载 m6Anet 预训练权重，端到端随机初始化训练。

项目当前结果以根目录 `PROJECT_STATE.md` 为准，最终模型 manifest 为 `final_model_manifest.json`。

## 最终模型

- 主配置：`configs/context_residual_final.yaml`
- 模型 manifest：`final_model_manifest.json`
- 最终 checkpoints：`experiments/final_model/seed42..46/best_model.pt`
- 最终 ensemble：`experiments/final_model/ensemble_context_residual_final.json/.npz`
- 训练：seeds 42–46，5 epochs，batch size 512，2 training views，20 reads/site
- 评估：每个 checkpoint 5 个独立 20-read view；5-model × 5-view ensemble；view seeds 42、123、2024

最终 ensemble 结果：

| Metric | Value |
|---|---:|
| ROC AUC | **0.93902 ± 0.00104** |
| PR AUC | **0.53694 ± 0.00224** |
| Accuracy | **0.96399 ± 0.00125** |
| Precision | 0.57628 ± 0.02353 |
| Recall | 0.53406 ± 0.03815 |
| F1 | **0.55322 ± 0.00889** |
| MCC | **0.53554 ± 0.00741** |

相对 m6Anet（ROC 0.91979 / PR 0.48329），paired bootstrap 为 ΔPR = **+0.05475**（95% CI +0.03818 至 +0.07188），ΔROC = **+0.01868**（95% CI +0.01317 至 +0.02434）。

## 最终模型消融

脚本：`run_final_ablation.ps1`、`summarize_final_ablation.py`
配置：`configs/final_ablations/without_{segmentation,transformer,consistency}.yaml`
结果：`experiments/final_ablation/summary.md`

| Variant | Single ROC | Single PR | Ensemble ROC | Ensemble PR | ΔEnsemble PR | Bootstrap ΔPR 95% CI |
|---|---:|---:|---:|---:|---:|---:|
| **ContextResidualMIL (full)** | **0.9322 ± 0.0011** | **0.5204 ± 0.0086** | **0.9390 ± 0.0010** | **0.5369 ± 0.0022** | — | — |
| w/o segmentation | 0.9314 ± 0.0035 | 0.5156 ± 0.0080 | 0.9390 ± 0.0004 | 0.5305 ± 0.0034 | -0.0064 | [-0.0130, +0.0004] |
| w/o Transformer | 0.9306 ± 0.0029 | 0.5187 ± 0.0084 | 0.9355 ± 0.0010 | 0.5291 ± 0.0034 | -0.0079 | [-0.0158, -0.0016] |
| w/o consistency | 0.9317 ± 0.0015 | 0.5193 ± 0.0079 | 0.9386 ± 0.0011 | 0.5369 ± 0.0025 | -0.0000 | [-0.0013, +0.0010] |

解释：Transformer 的 ensemble PR 下降 CI 不跨 0；segmentation 为方向性但边界性贡献；consistency 没有实际 ensemble PR 收益，定位为辅助训练正则项，不宣称是核心性能模块。

## P0 协议审计与对照

- 数据审计：`experiments/protocol_audit/hct116_split_audit.md`
  - Train/Val/Test：84,259 / 21,433 / 17,559 sites
  - Transcript overlap 全部为 0；exact site overlap 全部为 0；split 内重复 key 为 0
  - `n_reads >= 20` 的计数与原始 labelled 表一致
- 训练协议对齐 m6Anet：`experiments/matched_protocol/m6anet_matched_protocol_5seed.md`
  - 5 seeds、5 epochs、5 views、3 个评估 view seed：ROC/PR = **0.90778 / 0.45952**
  - 去掉欠拟合 seed43 的收敛 4-seed 敏感性：**0.91392 / 0.48356**
  - 最终模型相对收敛 4-seed m6Anet：ΔPR **+0.05314**，95% CI [+0.03594, +0.06937]
- 机制控制：`experiments/protocol_audit/mechanism_controls.md`
  - Read 顺序反转后输出不变，验证置换等变性
  - 位置块旋转 ΔPR -0.3596；k-mer ID 置零 ΔPR -0.3150
- 参数匹配宽 MLP：`experiments/baseline_mlp_wide_cached_5seed/`
  - 141,985 参数（最终模型 144,855 参数）；ensemble ROC/PR = **0.86274 / 0.34368**，明显低于最终模型

## 论文级统计与 coverage/校准

脚本：`build_paper_statistics.py`、`evaluate_official_m6anet_reference.py`
结果目录：`experiments/final_analysis/`

- `official_m6anet_reference.json/.npz`：官方 m6Anet 在相同 5-view 协议下的参考和 paired bootstrap
- `paper_statistics.json/.md`：主表、消融、coverage 分层和校准
- 最终模型 coverage-stratified PR：20–49 reads `0.5604`、50–99 `0.5245`、100–199 `0.5821`、200+ `0.5586`；各层均高于 m6Anet
- 最终模型 Brier `0.0709` / ECE `0.1396`；m6Anet 为 `0.0813 / 0.1666`

## 固定窗口与参数匹配 baseline

- `models/baseline_fixed_window.py`
- `train_baselines_cached.py`
- `evaluate_baseline_ensemble.py`
- `configs/baseline_mlp.yaml`、`configs/baseline_cnn.yaml`、`configs/baseline_mlp_wide.yaml`
- `run_baselines_cached_5seed.ps1`、`run_baseline_mlp_wide.ps1`

| 模型 | 单模型 ROC | 单模型 PR | Ensemble ROC | Ensemble PR |
|---|---:|---:|---:|---:|
| Fixed-window MLP MIL | 0.8257 ± 0.0050 | 0.3000 ± 0.0087 | 0.8251 ± 0.0010 | 0.3032 ± 0.0030 |
| Fixed-window CNN MIL | 0.8382 ± 0.0008 | 0.2909 ± 0.0049 | 0.8385 ± 0.0014 | 0.2935 ± 0.0041 |
| Wide MLP MIL（141,985 参数） | 0.8614 ± 0.0024 | 0.3384 ± 0.0074 | 0.8627 ± 0.0018 | 0.3437 ± 0.0036 |

## HepG2 外部验证与系统泛化

### 全量 external matched 零样本

使用 `evaluate_external_validation.py`、`configs/context_residual_final.yaml`、最终 seeds 42–46；结果：`experiments/external_validation/hepg2_gse121942_control_matched.json/.md/.npz`。

| 模型 | Ensemble ROC AUC | Ensemble PR AUC |
|---|---:|---:|
| ContextResidualMIL | **0.5418 ± 0.0009** | **0.1819 ± 0.0005** |
| m6Anet（同协议） | 0.5310 ± 0.0021 | 0.1807 ± 0.0007 |
| Δ（final − m6Anet） | +0.0108 | +0.0012，bootstrap 95% CI [-0.0042, +0.0072] |

结论：HepG2 全量 matched 集上两个模型都接近随机，不能宣称可靠的零样本跨细胞系泛化。

### HepG2 matched 5-seed 域内系统泛化

脚本：`run_hepg2_multiseed.ps1`、`evaluate_hepg2_generalization.py`
配置：`configs/hepg2_context_pilot.yaml`
结果：`experiments/hepg2_pilot/generalization_analysis.md/.json/.npz`

| 设置 | 模型 | ROC AUC | PR AUC | Accuracy | F1 | MCC |
|---|---|---:|---:|---:|---:|---:|
| HCT116 → HepG2 零样本 | ContextResidualMIL | 0.5521 ± 0.0055 | 0.1890 ± 0.0044 | — | — | — |
| HCT116 → HepG2 零样本 | m6Anet | 0.5324 ± 0.0007 | 0.1799 ± 0.0009 | — | — | — |
| HepG2 域内 5-seed | ContextResidualMIL | **0.6768 ± 0.0023** | **0.3141 ± 0.0021** | 0.7023 ± 0.0126 | 0.3440 ± 0.0186 | 0.1796 ± 0.0224 |
| HepG2 域内 5-seed | m6Anet | 0.5628 ± 0.0046 | 0.1967 ± 0.0049 | 0.2470 ± 0.0178 | 0.2964 ± 0.0030 | 0.0724 ± 0.0107 |

域内 ContextResidualMIL 相对 m6Anet：ΔPR = **+0.1184**（95% CI +0.0414 至 +0.2039），ΔROC = **+0.1229**（95% CI +0.0603 至 +0.1904）。in-domain minus zero-shot gap 为 ΔROC +0.1247 / ΔPR +0.1251；m6Anet 为 +0.0304 / +0.0168。4 个 coverage 层中 ContextResidualMIL 均优于 m6Anet。

限制：Test 只有 618 sites / 103 positives，且同时改变细胞系、测序 run 和标签 assay（miCLIP），不能解释为纯跨 chemistry 泛化。

### HepG2 natural-prevalence 补充分析

脚本：`build_hepg2_natural_cache.py`、`analysis/evaluate_hepg2_natural_prevalence.py`
结果：`experiments/hepg2_pilot/natural_prevalence_analysis.md/.json/.npz`

- Natural Test：36,172 sites（103 positive + 36,069 negative_background），prevalence 0.2848%
- 与 matched Test 共享相同的 103 个 positive site key，并增加 35,554 个 negative_background sites；Val/Test transcript 不重叠
- Zero-shot：ContextResidualMIL ROC/PR = 0.4931 / 0.0028；m6Anet = 0.4663 / 0.0026；差异不显著
- In-domain：ContextResidualMIL = **0.6804 / 0.0084**；m6Anet = 0.5522 / 0.0036；ΔPR +0.0052（95% CI +0.0012 至 +0.0112），ΔROC +0.1282（95% CI +0.0622 至 +0.1942）
- `negative_background` 并非实验验证阴性；0.28% prevalence 下 F1/MCC 阈值不稳定，因此本分析以 ROC/PR 为主

## 推理期鲁棒性

脚本：`analysis/evaluate_robustness.py`（一键：`run_robustness.ps1`）
结果：`experiments/robustness/robustness_summary.md/.json`、`robustness_metrics.csv`
图：`figures/figS1_robustness.py` → `C:\Users\86157\Desktop\NCU作业\论文\图片\{png,pdf,svg}\Figure_S1_robustness.*`

协议：在冻结 HCT116 Test（17,559 sites；734 positives）上做推理期扰动，不重训、不微调；ROC/PR AUC 为阈值无关指标。评估 3 个 view seed（42、123、2024）；ContextResidualMIL 和 wide MLP 为 5-model × 5-view ensemble，m6Anet 为 1-model × 5-view reference。Clean 条件与 `paper_statistics.json` 主表数值完全一致（差值 0）。

- Read subsampling（20→15→10→5 reads，取 20-read 随机 view 的嵌套 k 子集）：ContextResidualMIL PR AUC 0.5369 → 0.5368 → 0.5311 → 0.4999；5 reads 时 ROC/PR = 0.9236 / 0.4999，仍高于 20-read m6Anet（0.9198 / 0.4833）和 wide MLP（0.8627 / 0.3437）。
- Gaussian feature noise（σ=0.05/0.10/0.20，归一化特征）：对 σ≤0.20 基本不敏感；ContextResidualMIL PR AUC 0.5369 → 0.5369 → 0.5363 → 0.5360，ROC AUC 0.9390 → 0.9390 → 0.9386 → 0.9380。
- Flank dropout（p=0.10/0.25/0.50）：ContextResidualMIL PR AUC 0.5369 → 0.5333 → 0.5208 → 0.4995；在所有水平下保持最高。
- 结论：ContextResidualMIL 在所有扰动水平下保持最高绝对性能；低 read 数和 flank 缺失下逐步下降但仍领先；σ≤0.20 的归一化特征噪声影响很小。相对降幅并非在所有条件下都小于 m6Anet（例如 5 reads 时 ΔPR 为 -0.0370 vs m6Anet -0.0281），论文应表述为“绝对性能保持领先”，而不是“相对降幅更小”。

## 其他探索分支

- k-mer segmentation：`models/kmer_segmentation_mil.py`、`train_kmer_segmentation.py`、`configs/kmer_segmentation.yaml`、`run_kmer_segmentation.ps1`；当前不是主线。
- 训练/信号增强与更多 read 搜索：`configs/exp_*.yaml`、`analysis/summarize_extension_search.py`；结果在 `experiments/extension_search/extension_summary.md`。
- HEK293T 方向暂缓：预检缓存已删除，未下载 38GB raw archive；未来重启前需先验证上游工具链。

## 目录与数据

最终项目主要目录：

```text
segm6a/
├── configs/        最终模型、消融、baseline 和 HepG2 配置
├── models/         ContextResidualMIL、固定窗口 baseline 等模型
├── datasets/       原始数据和缓存 DataLoader
├── analysis/       审计、匹配 baseline、自然 prevalence、机制控制、鲁棒性脚本
├── figures/        论文图脚本（Figure 1–5 + Supplementary Figure S1）
├── paper_build/    中文 Word 构建、引文核查和质量检查脚本
├── cache/          数据缓存（Git 忽略）
├── experiments/    实验输出（Git 忽略）
├── final_model_manifest.json
└── README.md
```

数据来源：

- HCT116 labelled data：`D:/Program_projects/m6Anet/data/public/m6Anet/HCT116_full_labelled`
- HCT116 cache：`D:/Program_projects/m6Anet/work/segm6a/cache/hct116_full`
- HepG2 processed data：`D:/Program_projects/m6Anet/data/public/m6Anet/SGNex_HepG2_directRNA_replicate6_run1`
- HepG2 matched external cache：`D:/Program_projects/m6Anet/work/segm6a/cache/hepg2_gse121942_matched`
- HepG2 natural-prevalence cache：`D:/Program_projects/m6Anet/work/segm6a/cache/hepg2_natural_prevalence`

## 重要原则

- 不修改官方 m6Anet 源码；
- 所有新模型代码放在 `work/segm6a/`；
- 将 ContextResidualMIL 定位为 m6Anet 的 context-aware extension，不宣称完全独立发明；
- 当前最终模型只保留无版本号的正式配置与结果路径；
- 中文 Word 已于 2026-12-20 全面修订；英文 CBC 投稿稿与 CBC 投稿材料包已准备（目标期刊 Computational Biology and Chemistry，尚未投稿）；论文图片已按最终结果重新生成并新增 Supplementary Figure S1（鲁棒性）。
