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

## 推理期鲁棒性（补充实验）

脚本：`work/segm6a/analysis/evaluate_robustness.py`（一键：`work/segm6a/run_robustness.ps1`）
结果：`work/segm6a/experiments/robustness/robustness_summary.md/.json`、`robustness_metrics.csv`
图：`work/segm6a/figures/figS1_robustness.py` → `C:\Users\86157\Desktop\NCU作业\论文\图片\{png,pdf,svg}\Figure_S1_robustness.*`

协议：HCT116 Test（17,559 sites；734 positives），推理期扰动，不重训；阈值无关 ROC/PR AUC；3 个 view seeds（42、123、2024）；ContextResidualMIL 与 wide MLP 为 5-seed × 5-view ensemble，m6Anet 为 1-model × 5-view reference。Clean 条件与 `paper_statistics.json` 主表完全一致（三个方法差值均为 0）。

- Read subsampling：PR AUC 20/15/10/5 reads = 0.5369 / 0.5368 / 0.5311 / 0.4999；5 reads 时 ROC/PR = 0.9236 / 0.4999，仍高于 20-read m6Anet（0.9198 / 0.4833）和 wide MLP（0.8627 / 0.3437）。
- Gaussian feature noise：σ=0.05/0.10/0.20 时 PR AUC = 0.5369 / 0.5363 / 0.5360（clean 0.5369）；ROC AUC = 0.9390 / 0.9386 / 0.9380；对 σ≤0.20 的归一化特征噪声基本不敏感。
- Flank dropout：p=0.10/0.25/0.50 时 PR AUC = 0.5333 / 0.5208 / 0.4995；在所有水平下保持最高。
- 结论：ContextResidualMIL 在所有扰动水平下保持最高绝对性能；低 read 数与 flank 缺失下逐步下降但仍领先，σ≤0.20 的归一化特征噪声影响很小。相对降幅并非在所有条件下都小于 m6Anet（例如 5 reads 时 ΔPR -0.0370 vs m6Anet -0.0281），因此应表述为“绝对性能保持领先”，而不是“相对降幅更小”。

## 其他探索

- 数据增强、更多 read、40-read 训练：`work/segm6a/experiments/extension_search/extension_summary.md`；未超过最终模型配置
- k-mer segmentation：早期探索分支，当前不是主线
- xPore HEK293T 和 RNA004 公开数据调查已完成；没有找到可直接使用的 processed m6Anet 特征，未下载大文件

## HEK293T 数据预检（暂缓，缓存已删除）

按用户决定，HEK293T 暂不作为当前论文的必要实验。预检缓存目录 `work/segm6a/experiments/hek293t_preflight/` 已删除，没有下载 38GB raw archive；可选预检脚本 `work/segm6a/analysis/preflight_hek293t.py` 保留，未来需要时可重新查询元数据。

已确认的边界：38GB 目标文件 `ERR4706307` 属于 PRJEB40872 的 HEK293T-WT-rep3，是 RNA002 directRNA，不是 RNA004；上游 `minimap2 / samtools / nanopolish / f5c` 当前未安装，D 盘 133.1 GiB free，磁盘和中间文件空间偏紧。若未来重启该方向，先用本地 136MB HCT116 Fast5 小 archive 验证工具链，再决定是否下载 38GB，并另行确认。

## 当前状态

- 最终 ContextResidualMIL 已冻结，配置、checkpoint、manifest 和分析产物均使用无版本号的正式路径
- P0 数据审计、训练协议对齐 m6Anet baseline、完整消融、机制控制和参数匹配 baseline 已完成
- P1 HepG2 matched 5-seed 和 natural-prevalence 分析已完成
- 推理期鲁棒性补充实验已完成（read subsampling、Gaussian feature noise、flank dropout）；clean 条件与主表完全一致
- 当前没有仍在运行的训练进程
- HEK293T 实验暂缓：预检缓存已删除，未下载 38GB raw archive
- 已确认：本研究无专项基金或其他资助；作者无利益冲突；稿件未发表且未一稿多投；所有作者同意投稿；Graphical Abstract/AI 使用声明采用完整披露措辞；Scheme C 采用方案二，说明衍生缓存和 checkpoint 可从公开数据与代码重生成且不用于核验汇总结果；单位地址为南昌大学前湖校区学府大道999号（330031）；通讯作者邮箱为 xudr@ncu.edu.cn、ORCID 为 0000-0002-3991-6329；Cover Letter 投稿日期为 2026-12-22；推荐审稿人非必填，可留空。
- 文章文件夹及重复主稿已删除；英文 CBC 唯一正式稿 `投稿_CBC/Required_Upload/Manuscript_CBC.docx` 与投稿包已按 `格式.txt` 完成格式对齐，包括 ≤250 词摘要、7 个关键词、5 条 highlights、author–year 正文引用与字母顺序参考文献、可编辑编号公式和表格、标准图件命名、Graphical Abstract、Scheme C 数据声明与投稿检查清单，投稿包按 `Required_Upload/`、`Optional_Upload/` 与 `Internal_Checklists/` 分层保存，自动格式检查通过，尚未投稿或发表。图片已于 2026-12-20 按最终模型、最终消融、final_analysis、HepG2 5-seed 和鲁棒性结果重新生成/新增，图注同步至 `C:\Users\86157\Desktop\NCU作业\论文\图片\图注.md`
- 仍未使用原始 FAST5 长电流窗口

## 下一步

1. 所有投稿必填信息已补齐；在 Editorial Manager 注册通讯作者与第一作者账号，选择 Subscription（非 OA）模式并提交，推荐审稿人可留空；投稿后根据审稿意见同步更新英文稿与投稿包
2. HEK293T 方向暂缓：不下载 38GB raw archive；只有用户重启该方向时才先安装和验证上游工具链
3. 若继续提升论文层次，寻找真正独立的第二数据集或跨 chemistry processed 数据；下载前确认文件大小和格式
4. 若需要更严格的 normalization 泄漏控制，增加 train-only normalization sensitivity 实验；当前主实验继续使用 m6Anet 官方共享 factors
5. 原始 FAST5/eventalign 方向仅在主线论文定型后再评估
6. 每次确定最终配置或项目文档后及时 Git commit

## 已清理内容

- 旧迭代主模型配置、checkpoint、消融、统计底稿和分析结果
- 早期开发阶段的模型变体、未使用配置和诊断文件
- 失败的外部候选标签/cache 和临时下载
- 根目录英文官方 README
- 未使用的旧 Word/LaTeX 和临时脚本产物
