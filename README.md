# ContextResidualMIL

ContextResidualMIL 是 m6Anet 的上下文感知残差扩展，用于纳米孔 direct RNA 测序的 m6A 检测。本仓库包含最终模型代码、训练与评估脚本、主实验与消融、HepG2 系统泛化分析、推理期鲁棒性分析，以及论文构建和引文核查脚本。

> 论文状态：中文稿已完成全面修订；面向 Computational Biology and Chemistry 的英文投稿稿与投稿材料包已准备，尚未投稿或发表。

## 主要结果

HCT116 留出测试集（17,559 个位点；734 个阳性）：

| 方法 | Ensemble ROC AUC | Ensemble PR AUC |
|---|---:|---:|
| m6Anet | 0.9198 ± 0.0007 | 0.4833 ± 0.0040 |
| 固定窗口 MLP MIL | 0.8251 ± 0.0010 | 0.3032 ± 0.0030 |
| 固定窗口 CNN MIL | 0.8385 ± 0.0014 | 0.2935 ± 0.0041 |
| 宽 MLP MIL（参数匹配） | 0.8627 ± 0.0018 | 0.3437 ± 0.0036 |
| **ContextResidualMIL** | **0.9390 ± 0.0010** | **0.5369 ± 0.0022** |

- 最终模型相对 m6Anet 的 seed-42 配对 bootstrap：ΔPR `+0.0547`（95% CI `+0.0382` 至 `+0.0719`），ΔROC `+0.0187`（95% CI `+0.0132` 至 `+0.0243`）。
- 单因素消融：移除 read-context Transformer 使 ensemble PR AUC 变化 `−0.0079`（95% CI `−0.0158` 至 `−0.0016`）；移除 segmentation 变化 `−0.0064`（95% CI `−0.0130` 至 `+0.0004`）；移除 consistency 变化接近零。
- HepG2：零样本迁移不可靠；HepG2 5-seed 域内训练后，ContextResidualMIL 的 ROC/PR 为 `0.6768 / 0.3141`，m6Anet 为 `0.5628 / 0.1967`。
- 推理期鲁棒性：在 read subsampling、Gaussian feature noise 与 flank dropout 下保持最高绝对性能；5 reads 时 ROC/PR 仍高于 20-read m6Anet。完整结果见 `work/segm6a/experiments/robustness/` 和论文附录 C。

## 目录结构

```text
.
├── m6anet/                        上游 m6Anet 代码（MIT License）
├── scripts/                       数据下载与 Windows 环境辅助脚本
├── work/segm6a/
│   ├── models/                    ContextResidualMIL 与 baseline 模型
│   ├── configs/                   最终模型、消融、baseline 和 HepG2 配置
│   ├── datasets/                  数据缓存与 DataLoader
│   ├── analysis/                  数据审计、机制控制、HepG2 与鲁棒性分析
│   ├── figures/                   Figure 1–5 与 Supplementary Figure S1 绘图脚本
│   ├── paper_build/               中英文 Word 构建、CBC 投稿包、引文核查、自动格式检查与公开论文数据
│   └── experiments/               本地实验输出（Git 忽略）
├── PROJECT_STATE.md               项目状态、最终结果与限制
├── 项目文件说明.md                 项目文件与结果路径说明
├── SETUP_M6ANET_WINDOWS.md        Windows 环境设置
└── LICENSE                        MIT License
```

## 数据与模型权重

原始测序数据、数据缓存、训练 checkpoint、模型权重和大部分实验输出不纳入 Git（见 `.gitignore`）。本地数据路径与最终产物路径记录在 `PROJECT_STATE.md` 和 `work/segm6a/README.md` 中。

## 复现

1. 按 `SETUP_M6ANET_WINDOWS.md` 配置 Windows 与 `torch_env` 环境，并安装 m6Anet 1.1.1。
2. 按 `work/segm6a/README.md` 准备 HCT116 和 HepG2 cache。
3. 使用 `work/segm6a/configs/context_residual_final.yaml` 训练和评估最终模型；其余 baseline、消融、HepG2 与鲁棒性脚本见 `work/segm6a/README.md`。
4. 中文稿可用以下命令重新生成并校验：

```powershell
& 'C:\Users\86157\miniconda3\envs\torch_env\python.exe' -B -u work\segm6a\paper_build\build_chinese_docx.py --output-name 'ContextResidualMIL_Manuscript_CN.docx'
& 'C:\Users\86157\miniconda3\envs\torch_env\python.exe' -B -u work\segm6a\paper_build\check_chinese_docx.py --docx 'C:\Users\86157\Desktop\NCU作业\论文\文章\ContextResidualMIL_Manuscript_CN.docx'
& 'C:\Users\86157\miniconda3\envs\torch_env\python.exe' -B -u work\segm6a\paper_build\build_english_docx.py --output-name 'ContextResidualMIL_Manuscript_CBC.docx'
& 'C:\Users\86157\miniconda3\envs\torch_env\python.exe' -B -u work\segm6a\paper_build\check_english_docx.py --docx 'C:\Users\86157\Desktop\NCU作业\论文\文章\ContextResidualMIL_Manuscript_CBC.docx'
& 'C:\Users\86157\miniconda3\envs\torch_env\python.exe' -B -u work\segm6a\paper_build\build_cbc_submission_package.py
& 'C:\Users\86157\miniconda3\envs\torch_env\python.exe' -B -u work\segm6a\paper_build\check_cbc_submission_package.py
```

## 定位与边界

- ContextResidualMIL 是 m6Anet 的 context-aware residual extension，不是完全脱离 m6Anet 的全新架构。
- consistency 仅作为辅助训练正则，不作为核心性能模块。
- HepG2 同时改变细胞系、测序 run 和标签 assay，属于组合域偏移，不能视为纯跨 chemistry 验证。
- 本项目基于 m6Anet（MIT License，Copyright (c) 2021 Göke Lab）。

## 文档

- `PROJECT_STATE.md`：最终模型、主结果、消融、HepG2、鲁棒性与限制。
- `项目文件说明.md`：目录、脚本和结果文件的详细说明。
- `work/segm6a/README.md`：实验与数据说明。
- `work/segm6a/paper_build/README.md`：Word 构建、引文核查和自动校验说明。