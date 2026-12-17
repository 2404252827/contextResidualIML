$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

New-Item -ItemType Directory -Force -Path "experiments\baseline_mlp" | Out-Null
New-Item -ItemType Directory -Force -Path "experiments\baseline_cnn" | Out-Null

Write-Host "Training fixed-window MLP MIL baseline..."
conda run --no-capture-output -n torch_env python train_baselines.py `
  --config configs\baseline_mlp.yaml `
  --epochs 20 `
  --batch-size 256 `
  --num-workers 4 `
  --save-dir experiments\baseline_mlp *>&1 | Tee-Object -FilePath experiments\baseline_mlp\train.log

Write-Host "Training fixed-window 1D CNN MIL baseline..."
conda run --no-capture-output -n torch_env python train_baselines.py `
  --config configs\baseline_cnn.yaml `
  --epochs 20 `
  --batch-size 256 `
  --num-workers 4 `
  --save-dir experiments\baseline_cnn *>&1 | Tee-Object -FilePath experiments\baseline_cnn\train.log
