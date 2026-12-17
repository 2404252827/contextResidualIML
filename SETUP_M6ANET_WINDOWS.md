# m6Anet Windows 安装与正式训练说明

## 环境

- conda 环境：`torch_env`
- Python：3.10
- PyTorch：2.5.1 + CUDA 11.8
- GPU：NVIDIA GeForce RTX 3050 Laptop GPU
- m6Anet：1.1.1
- 项目目录：`D:\Program_projects\m6Anet`

## 完整数据

- 完整 processed m6Anet：`data/public/m6Anet/SGNex_Hct116_directRNA_replicate3_run1_full`
- 完整 labelled 数据：`data/public/m6Anet/HCT116_full_labelled`
- 论文补充表：`data/public/m6anet_paper_supplementary`
- 参考 GTF：`data/public/annotations`
- 原始 FAST5/FASTQ/BAM：`data/public/SG-NEx`

## 正式训练

脚本：

```powershell
cd D:\Program_projects\m6Anet
.\scripts\run_m6anet_train_full_50epoch.ps1
```

配置：

- epochs：50
- lr：0.0004
- seed：25
- batch size：256
- num_workers：4
- 每 10 epoch 保存模型
- 输出：`results/m6anet_train_full_50epoch`

当前已有一次完整数据 1 epoch 验证结果：`results/m6anet_train_full_1epoch`。该结果只用于确认正式训练链路正常，不是最终论文结果。

## 注意

Windows 上 `m6anet-dataprep` 的 `--n_processes` 至少设为 1。正式数据训练使用完整 `HCT116_full_labelled`，不要再使用已被清理的 300 位点子集或 demo 数据。
