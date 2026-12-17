$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$ModelConfig = 'C:\Users\86157\miniconda3\envs\torch_env\Lib\site-packages\m6anet\model\configs\model_configs\prod_pooling.toml'
$TrainConfig = Join-Path $ProjectRoot 'data\public\m6Anet\HCT116_full_labelled\train_config.toml'
$SaveDir = Join-Path $ProjectRoot 'results\m6anet_train_full_50epoch'
$Log = Join-Path $SaveDir 'run.log'
New-Item -ItemType Directory -Force -Path $SaveDir | Out-Null
conda run --no-capture-output -n torch_env m6anet-train `
  --model_config $ModelConfig `
  --train_config $TrainConfig `
  --save_dir $SaveDir `
  --device cuda `
  --lr 0.0004 `
  --seed 25 `
  --epochs 50 `
  --num_workers 4 `
  --save_per_epoch 10 `
  --num_iterations 1 *>&1 | Tee-Object -FilePath $Log
