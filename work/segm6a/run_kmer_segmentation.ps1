$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root
New-Item -ItemType Directory -Force -Path "experiments\kmer_segmentation_mil" | Out-Null
conda run --no-capture-output -n torch_env python train_kmer_segmentation.py `
  --config configs\kmer_segmentation.yaml `
  --epochs 20 --batch-size 256 --num-workers 4 `
  --save-dir experiments\kmer_segmentation_mil *>&1 | Tee-Object -FilePath experiments\kmer_segmentation_mil\train.log
