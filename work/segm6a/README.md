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

## HepG2 外部验证（零样本跨细胞系）

HCT116 replicate 4 run 3 已删除，因为它只是同一细胞系、同一 chemistry 的独立 run，不能作为第二数据集/第二 chemistry 验证。最终选择 SG-NEx HepG2 replicate 6 run 1 作为外部数据，并使用 m6A-Atlas GSE121942 Control（HepG2 miCLIP）作为正交外部标签。

脚本：

- `prepare_external_dataset.py`：将外部 processed m6Anet 数据与标签转换为标准缓存
- `evaluate_external_validation.py`：在外部缓存上比较最终 5-seed ensemble 与 m6Anet，并做 paired bootstrap
- `prepare_hepg2_external_labels.py`：hg19→hg38 liftOver + GTF transcript 映射，生成 HepG2 标签
- `select_hepg2_matched_negatives.py`：按中心 5-mer + read 数区间匹配负样本
- `run_external_hepg2_rep6.ps1`：HepG2 外部验证一键脚本

评估设置：

- 外部数据：`cache/hepg2_gse121942_matched/`（4,116 sites：686 positive + 3,430 matched negative）
- 模型：最终 5 个 `context_residual_final` checkpoint，5 views × 3 view seeds
- baseline：`results/m6anet_train_full_50epoch/avg_loss.pt`
- 输出：`experiments/external_validation/hepg2_gse121942_control_matched.{json,md,npz}`

结果：

| 模型 | ROC AUC | PR AUC |
|---|---:|---:|
| ContextResidualMIL ensemble | 0.5374 ± 0.0012 | 0.1808 ± 0.0009 |
| m6Anet | 0.5310 ± 0.0021 | 0.1807 ± 0.0007 |

结论：同一评估代码在 HCT116 Test 上仍为 ROC 0.9370 / PR 0.5298，但在 HepG2 上两个模型都接近随机水平。当前模型没有表现出可靠的零样本跨细胞系泛化能力，这是需要在论文中如实说明的局限性。此前 GSE73405 标签路径因与特征无关联已放弃并清理。

后续外部数据排查：xPore HEK293T 最小 tar 只包含 gene-level xPore `data.json`（每个 read 仅 event mean）和索引文件，没有 `eventalign.txt`，无法转换成 m6Anet 9 维特征，相关文件已删除。RNA004 目前只有较大的 raw Fast5 或需要预处理的 curlcake 数据，暂无可直接使用的 processed m6Anet 特征。

HepG2 域内训练 pilot（1 seed，transcript-level split，10 epochs）：ContextResidualMIL Test ROC 0.6557 / PR 0.2615，m6Anet 0.5561 / 0.2164；同一 Test 上 HCT116 零样本为 0.5540 / 0.1887（m6Anet 0.5324 / 0.1799）。说明域内训练能明显改善，但 pilot 只有 103 个 test positives，且 m6Anet 训练尚未收敛，需 3–5 seeds 才能作为正式结论。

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
- 最终模型直接使用归一化特征，不再增加额外特征裁剪；
- 最终实验矩阵以 `PROJECT_STATE.md` 中的结果和下一步计划为准。
