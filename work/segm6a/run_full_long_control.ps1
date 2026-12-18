$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root
$Python = "C:\Users\86157\miniconda3\envs\torch_env\python.exe"
$BaseOut = "experiments\ablation_final_long"
New-Item -ItemType Directory -Force -Path $BaseOut | Out-Null
$Checkpoints = @()
foreach ($Seed in 42, 43, 44) {
    $Out = Join-Path $BaseOut ("full_seed{0}" -f $Seed)
    New-Item -ItemType Directory -Force -Path $Out | Out-Null
    $MetricsPath = Join-Path $Out "metrics.json"
    $CheckpointPath = Join-Path $Out "best_model.pt"
    $Checkpoints += $CheckpointPath
    if (Test-Path -LiteralPath $MetricsPath) {
        Write-Host "[skip train] full-long seed=$Seed"
        continue
    }
    Write-Host "[train] full-long seed=$Seed epochs=20"
    $LogPath = Join-Path $Out "train.log"
    & $Python -u train_context_residual.py `
        --config configs\context_residual_minimal.yaml `
        --epochs 20 `
        --batch-size 512 `
        --num-workers 4 `
        --seed $Seed `
        --eval-views 5 `
        --save-dir $Out *> $LogPath
    if ($LASTEXITCODE -ne 0) { throw "Training failed: full-long seed=$Seed" }
}
$EnsembleOut = Join-Path $BaseOut "ensemble_full.json"
if (-not (Test-Path -LiteralPath $EnsembleOut)) {
    $Resolved = $Checkpoints | ForEach-Object { (Resolve-Path -LiteralPath $_).Path }
    $CheckpointList = $Resolved -join ","
    Write-Host "[eval] full-long ensemble"
    & $Python -u evaluate_context_ensemble.py `
        --checkpoints "$CheckpointList" `
        --config configs\context_residual_minimal.yaml `
        --view-seeds '42,123,2024' `
        --n-views 5 `
        --batch-size 512 `
        --bootstrap 1000 `
        --output $EnsembleOut *> (Join-Path $BaseOut "ensemble_full.log")
    if ($LASTEXITCODE -ne 0) { throw "Ensemble evaluation failed: full-long" }
}
Write-Host "FULL_LONG_CONTROL_COMPLETE"
