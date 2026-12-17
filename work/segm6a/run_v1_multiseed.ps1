$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root
$Python = "C:\Users\86157\miniconda3\envs\torch_env\python.exe"
foreach ($Seed in 43, 44) {
    $Out = "experiments\context_residual_v1_seed$Seed"
    New-Item -ItemType Directory -Force -Path $Out | Out-Null
    & $Python -u train_context_residual.py --config configs\context_residual_minimal.yaml --epochs 5 --batch-size 512 --num-workers 4 --seed $Seed --eval-views 3 --save-dir $Out *> (Join-Path $Out "train.log")
}