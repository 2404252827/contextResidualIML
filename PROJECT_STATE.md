# m6Anet 项目状态

更新时间：2026-12-19

## 项目目标

以 m6Anet 为强 baseline，构建 context-aware residual MIL m6A detection 模型，完成 HCT116 主实验、消融、统计分析和 HepG2 系统泛化分析。

## 项目定位

ContextResidualMIL 是在 m6Anet read-level MIL 框架上的 context-aware 扩展，而不是完全脱离 m6Anet、全由本项目从零设计的全新架构。

- 继承 m6Anet 的输入形式、read-level MLP 编码器和 noisy-OR 聚合思想
- 新增 9 维位置对比特征、motif embedding、3 位置 soft segmentation、read-context Transformer、attention/多统计量聚合和残差校准
- consistency 保留为辅助训练正则项，不作为核心性能模块
- 正式配置 `work/segm6a/configs/context_residual_final.yaml` 不加载 m6Anet 预训练权重，所有分支端到端随机初始化训练，但结构上保留 m6Anet-compatible read branch
- 论文中应表述为 “a context-aware residual extension of m6Anet”

## 环境

- 项目目录：`D:\Program_projects\m6Anet`
- conda 环境：`torch_env`
- Python 3.10
- PyTorch 2.5.1 + CUDA 11.8
- GPU：NVIDIA GeForce RTX 3050 Laptop GPU，4 GB
- m6Anet：1.1.1

## 数据与缓存

### HCT116

- `data/public/m6Anet/HCT116_full_labelled/`
- 232,874 labelled sites；`n_reads >= 20` 后 123,251 sites
- Train 84,259 sites（3,887 positive）
- Val 21,433（969 positive）
- Test 17,559（734 positive）
- cache：`work/segm6a/cache/hct116_full`

### HepG2

- `data/public/m6Anet/SGNex_HepG2_directRNA_replicate6_run1/`
- 外部标签：m6A-Atlas GSE121942 Control（HepG2 miCLIP）
- 全量 matched external cache：`cache/hepg2_gse121942_matched`（4,116 sites；686 positive + 3,430 matched negative）
- 域内 pilot cache：`cache/hepg2_pilot_in_domain`
  - Train 2,880（480 positive）
  - Val 618（103 positive）
  - Test 618（103 positive）
- natural-prevalence cache：`cache/hepg2_natural_prevalence`
  - Val 36,182（103 positive）
  - Test 36,172（103 positive + 36,069 negative_background）
  - Test positive prevalence 0.2848%

## 最终模型

- 配置：`work/segm6a/configs/context_residual_final.yaml`
- manifest：`work/segm6a/final_model_manifest.json`
- checkpoints：`work/segm6a/experiments/final_model/seed42..46/best_model.pt`
- ensemble：`work/segm6a/experiments/final_model/ensemble_context_residual_final.json/.npz`
- 训练：seeds 42–46，5 epochs，batch size 512，2 training views，20 reads/site，AdamW lr=1e-3
- 评估：每个 checkpoint 5 个独立 20-read view；5-model × 5-view ensemble；view seeds 42、123、2024

最终模型单模型均值：

| Metric | Mean ± s.d. |
|---|---:|
| ROC AUC | 0.93224 ± 0.00110 |
| PR AUC | 0.52037 ± 0.00856 |
| Accuracy | 0.96258 ± 0.00252 |
| F1 | 0.54611 ± 0.00622 |
| MCC | 0.52810 ± 0.00578 |

最终模型 5-model × 5-view ensemble：

| Metric | Mean ± s.d. |
|---|---:|
| ROC AUC | **0.93902 ± 0.00104** |
| PR AUC | **0.53694 ± 0.00224** |
| Accuracy | **0.96399 ± 0.00125** |
| Precision | 0.57628 ± 0.02353 |
| Recall | 0.53406 ± 0.03815 |
| F1 | **0.55322 ± 0.00889** |
| MCC | **0.53554 ± 0.00741** |

m6Anet 官方 reference（同评估协议）：ROC 0.91979 ± 0.00075，PR 0.48329 ± 0.00397。

Paired bootstrap（seed 42，1,000 次）：

- ΔPR AUC = **+0.05475**，95% CI [+0.03818, +0.07188]
- ΔROC AUC = **+0.01868**，95% CI [+0.01317, +0.02434]

## 最终模型消融

结果：`work/segm6a/experiments/final_ablation/summary.md`

协议：seeds 42–46，5 epochs，5 views，5-model × 5-view ensemble，3 个评估 view seed。

| Variant | Single ROC | Single PR | Ensemble ROC | Ensemble PR | ΔEnsemble PR | Bootstrap ΔPR 95% CI |
|---|---:|---:|---:|---:|---:|---:|
| **ContextResidualMIL (full)** | **0.9322 ± 0.0011** | **0.5204 ± 0.0086** | **0.9390 ± 0.0010** | **0.5369 ± 0.0022** | — | — |
| w/o segmentation | 0.9314 ± 0.0035 | 0.5156 ± 0.0080 | 0.9390 ± 0.0004 | 0.5305 ± 0.0034 | -0.0064 | [-0.0130, +0.0004] |
| w/o Transformer | 0.9306 ± 0.0029 | 0.5187 ± 0.0084 | 0.9355 ± 0.0010 | 0.5291 ± 0.0034 | -0.0079 | [-0.0158, -0.0016] |
| w/o consistency | 0.9317 ± 0.0015 | 0.5193 ± 0.0079 | 0.9386 ± 0.0011 | 0.5369 ± 0.0025 | -0.0000 | [-0.0013, +0.0010] |

解释：Transformer 的 ensemble PR 下降 CI 不跨 0；segmentation 为方向性但边界性贡献；consistency 没有实际 ensemble PR 收益，只能作为辅助训练正则项。

## P0：协议审计与对照证据

### 数据划分审计

报告：`work/segm6a/experiments/protocol_audit/hct116_split_audit.md`

- Train / Val / Test transcript overlap 全部为 0
- 任意两个 split 的 exact site overlap 全部为 0
- split 内重复 site key 为 0
- `n_reads >= 20` 的计数与原始 labelled 表完全一致
- 归一化因子来自 m6Anet 官方共享文件；项目只读加载，不从当前 split 重新计算。审计报告已记录与 train-only 重算的小偏差和敏感性风险

### 训练协议对齐的 m6Anet baseline

结果：`work/segm6a/experiments/matched_protocol/m6anet_matched_protocol_5seed.md`

- 5 seeds、5 epochs、5 views、3 个评估 view seed
- 全部 5 seed：ROC/PR = **0.90778 / 0.45952**
- 去除欠拟合 seed43 的收敛 4-seed 敏感性：**0.91392 / 0.48356**
- 最终模型相对收敛 4-seed m6Anet：ΔPR = **+0.05314**，95% CI [+0.03594, +0.06937]
- 最终模型相对收敛 4-seed m6Anet：ΔROC = **+0.02582**，95% CI [+0.01887, +0.03291]

### 机制控制

结果：`work/segm6a/experiments/protocol_audit/mechanism_controls.md`

- Read 顺序反转：输出完全不变，验证置换等变性
- 位置块旋转：ΔPR -0.35960，ΔROC -0.12057
- k-mer ID 置零：ΔPR -0.31498，ΔROC -0.13895

### 参数匹配 baseline

结果：`work/segm6a/experiments/baseline_mlp_wide_cached_5seed/ensemble_baseline_mlp_wide.json`

- 宽 MLP 参数：141,985；最终模型参数：144,855
- 宽 MLP ensemble ROC/PR = **0.86274 / 0.34368**
- 固定窗口 MLP：ROC/PR = 0.8251 / 0.3032
- 固定窗口 CNN：ROC/PR = 0.8385 / 0.2935
- m6Anet base：7,697 参数

## 论文级统计、coverage 与校准

结果目录：`work/segm6a/experiments/final_analysis/`

- `paper_statistics.json/.md`：主表、消融、coverage、Brier/ECE
- `official_m6anet_reference.json/.npz`：官方 m6Anet 参考及 paired bootstrap

最终模型 coverage-stratified PR：

| Coverage | Sites | Positives | ROC AUC | PR AUC |
|---|---:|---:|---:|---:|
| 20–49 | 7,783 | 328 | 0.9529 | 0.5604 |
| 50–99 | 5,375 | 193 | 0.9361 | 0.5245 |
| 100–199 | 2,481 | 146 | 0.9320 | 0.5821 |
| 200+ | 1,920 | 67 | 0.8968 | 0.5586 |

每个 coverage 层均高于 m6Anet。最终模型 Brier 0.0709 / ECE 0.1396；m6Anet 为 0.0813 / 0.1666。

## HepG2 外部验证与系统泛化

### 全量 external matched 零样本

结果：`work/segm6a/experiments/external_validation/hepg2_gse121942_control_matched.json/.md/.npz`

| 模型 | ROC AUC | PR AUC |
|---|---:|---:|
| ContextResidualMIL | **0.5418 ± 0.0009** | **0.1819 ± 0.0005** |
| m6Anet | 0.5310 ± 0.0021 | 0.1807 ± 0.0007 |
| Δ（final − m6Anet） | +0.0108 | +0.0012，95% CI [-0.0042, +0.0072] |

结论：全量 HepG2 matched 集上两个模型都接近随机，不能宣称可靠零样本跨细胞系泛化。

### HepG2 matched 5-seed 域内系统泛化

结果：`work/segm6a/experiments/hepg2_pilot/generalization_analysis.md/.json/.npz`

| 设置 | 模型 | ROC AUC | PR AUC | Accuracy | F1 | MCC |
|---|---|---:|---:|---:|---:|---:|
| HCT116 → HepG2 零样本 | ContextResidualMIL | 0.5521 ± 0.0055 | 0.1890 ± 0.0044 | — | — | — |
| HCT116 → HepG2 零样本 | m6Anet | 0.5324 ± 0.0007 | 0.1799 ± 0.0009 | — | — | — |
| HepG2 域内 5-seed | ContextResidualMIL | **0.6768 ± 0.0023** | **0.3141 ± 0.0021** | 0.7023 ± 0.0126 | 0.3440 ± 0.0186 | 0.1796 ± 0.0224 |
| HepG2 域内 5-seed | m6Anet | 0.5628 ± 0.0046 | 0.1967 ± 0.0049 | 0.2470 ± 0.0178 | 0.2964 ± 0.0030 | 0.0724 ± 0.0107 |

- 域内相对 m6Anet：ΔPR = **+0.1184**，95% CI [+0.0414, +0.2039]；ΔROC = **+0.1229**，95% CI [+0.0603, +0.1904]
- In-domain minus zero-shot gap：ContextResidualMIL ΔROC +0.1247 / ΔPR +0.1251；m6Anet +0.0304 / +0.0168
- 4 个 coverage 层中 ContextResidualMIL 均优于 m6Anet

### HepG2 natural-prevalence 补充分析

结果：`work/segm6a/experiments/hepg2_pilot/natural_prevalence_analysis.md/.json/.npz`

- Natural Test：36,172 sites，103 positive + 36,069 negative_background，prevalence 0.2848%
- 与 matched Test 共享完全相同的 103 个 positive site key，并增加 35,554 个 negative_background sites
- 零样本：ROC/PR = 0.4931 / 0.0028（m6Anet 0.4663 / 0.0026），差异不显著
- 域内：ROC/PR = **0.6804 / 0.0084**（m6Anet 0.5522 / 0.0036）
- ΔPR = +0.0052，95% CI [+0.0012, +0.0112]；ΔROC = +0.1282，95% CI [+0.0622, +0.1942]
- `negative_background` 不是实验验证阴性；0.28% prevalence 下 F1/MCC 阈值不稳定，因此本分析以 ROC/PR 为主

### Claim 边界

HepG2 当前支持的正式 claim：

1. HCT116 训练模型在 HepG2 零样本上不可靠；
2. 在目标域内用有限 HepG2 数据训练后，ContextResidualMIL 的 ROC/PR 和 coverage 分层表现优于 m6Anet；
3. HepG2 同时改变细胞系、测序 run 和标签 assay，不能宣称纯跨 chemistry 泛化，也不能把本 pilot 冒充为第二 chemistry 验证。

## 其他探索

- 数据增强、更多 read、40-read 训练：`work/segm6a/experiments/extension_search/extension_summary.md`；未超过最终模型配置
- k-mer segmentation：早期探索分支，当前不是主线
- xPore HEK293T 和 RNA004 公开数据调查已完成；没有找到可直接使用的 processed m6Anet 特征，未下载大文件

## HEK293T 数据预检（38GB 级别，尚未下载）

本次只检索 ENA/SG-NEx metadata、核对了本地标签和运行环境，没有下载 38GB 原始 archive。报告：`work/segm6a/experiments/hek293t_preflight/preflight_report.md/.json`，脚本：`work/segm6a/analysis/preflight_hek293t.py`。

- 目标文件：PRJEB40872 / `ERR4706307` / `HEK293T-WT-rep3.tar.gz`，36.34 GiB（39,015,373,223 bytes），格式 `OXFORDNANOPORE_NATIVE`，是该研究中较小的 HEK293T raw archive。
- 配对 basecalled FASTQ：`ERR4706163` / `HEK293T-WT-rep3.fastq.gz`，0.53 GiB，513,668 reads，能用于对齐。
- 化学体系：该数据是 2020/2021 xPore/SG-NEx 项目的 **RNA002 directRNA**，不是 RNA004；适合做独立细胞系验证，不等于跨 chemistry 验证。
- 标签：本地 Supplementary Table 2 提供 75,369 个 HEK293T sites 的 `m6ACE`/`miCLIP` 二值列和 `modification_status`；Table 4 是其中 72,709 个 sites 的子集，含 Train/Val/Test：48,330 / 12,069 / 12,310，positive 分别为 3,381 / 864 / 713。
- 坐标映射：用本地 hg38 GTF 映射 Table 4 后，70,865/72,709 sites 可映射到 transcript；4,958/4,958 positives 全部可映射；Train/Val/Test 的 transcript overlap 全部为 0。
- 上游工具链：当前未安装 `minimap2`、`samtools`、`nanopolish`、`f5c`；WSL/Docker Desktop 存在但未启动。
- 磁盘/内存：D: 盘约 133.1 GiB free，C: 盘 33.3 GiB free，RAM 13.7 GiB。38GB archive + 解压 Fast5 + eventalign 中间文件会明显压缩剩余空间，必须只用 D: 并规划清理。
- raw archive 内部是否为单个 Fast5 文件列表尚未完全确认；ENA metadata 和文件名支持 native Fast5 tar 判断，但 HTTPS range probe 被服务器关闭，不能替代实际解压校验。
- RNA004 备选：PRJEB82528 synthetic curlcake 约 2.8 GiB，是小型 RNA004 化学体系 sanity check，但不是 HEK293T 生物数据；PRJEB74238 的公开 RNA004 HEK293T raw archives 约 565GB/711GB，不适合当前环境。

预检结论：**标签和配对 FASTQ 可行，但工具链尚未准备好，且磁盘/中间文件风险较高；先不下载 38GB。**

## 当前状态

- 最终 ContextResidualMIL 已冻结，配置、checkpoint、manifest 和分析产物均使用无版本号的正式路径
- P0 数据审计、训练协议对齐 m6Anet baseline、完整消融、机制控制和参数匹配 baseline 已完成
- P1 HepG2 matched 5-seed 和 natural-prevalence 分析已完成
- 当前没有仍在运行的训练进程
- HEK293T 38GB RNA002 数据预检已完成：标签和配对 FASTQ 可用，工具链尚未安装；未下载原始 archive
- 按用户要求，论文、Word、Figure 暂不改动；只在用户明确授权后同步
- 仍未使用原始 FAST5 长电流窗口

## 下一步

1. 用户明确要求时，将项目最终结果同步到论文主表、消融表、HepG2 Results/Limitations、Figure 和 Word 稿
2. 先用本地 136MB HCT116 Fast5 小 archive（`ERR9286494.tar.gz`）安装并验证 minimap2/samtools/nanopolish 或 f5c；验证通过后，再由用户确认是否下载 38GB HEK293T archive 和配对 FASTQ
3. 若目标是真正的 RNA004 跨 chemistry 验证，另行评估 2.8 GiB curlcake 技术 sanity check；565GB/711GB HEK293T RNA004 raw archive 当前不采用
4. 若继续提升论文层次，寻找真正独立的第二数据集或跨 chemistry processed 数据；下载前确认文件大小和格式
5. 若需要更严格的 normalization 泄漏控制，增加 train-only normalization sensitivity 实验；当前主实验继续使用 m6Anet 官方共享 factors
6. 原始 FAST5/eventalign 方向仅在主线论文定型后再评估
7. 每次确定最终配置或项目文档后及时 Git commit

## 已清理内容

- 旧迭代主模型配置、checkpoint、消融、统计底稿和分析结果
- 早期开发阶段的模型变体、未使用配置和诊断文件
- 失败的外部候选标签/cache 和临时下载
- 根目录英文官方 README
- 未使用的旧 Word/LaTeX 和临时脚本产物
