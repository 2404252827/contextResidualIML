$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root
$Python = "C:\Users\86157\miniconda3\envs\torch_env\python.exe"
$BaseOut = "experiments\ablation_combo_search_long"
New-Item -ItemType Directory -Force -Path $BaseOut | Out-Null
$Variant = "from_scratch_no_clip"
$Config = "configs\combo_from_scratch_no_clip.yaml"
$Checkpoints = @()
foreach ($Seed in 42, 43, 44) {
    $Out = Join-Path $BaseOut ("{0}_seed{1}" -f $Variant, $Seed)
    New-Item -ItemType Directory -Force -Path $Out | Out-Null
    $MetricsPath = Join-Path $Out "metrics.json"
    $Checkpoints += (Join-Path $Out "best_model.pt")
    if (Test-Path -LiteralPath $MetricsPath) {
        Write-Host "[skip train] long $Variant seed=$Seed"
        continue
    }
    Write-Host "[train] long $Variant seed=$Seed epochs=20"
    & $Python -u train_context_residual.py `
        --config $Config `
        --epochs 20 `
        --batch-size 512 `
        --num-workers 4 `
        --seed $Seed `
        --eval-views 5 `
        --save-dir $Out *> (Join-Path $Out "train.log")
    if ($LASTEXITCODE -ne 0) { throw "Training failed: long $Variant seed=$Seed" }
}
$EnsembleOut = Join-Path $BaseOut ("ensemble_{0}.json" -f $Variant)
if (-not (Test-Path -LiteralPath $EnsembleOut)) {
    $Resolved = $Checkpoints | ForEach-Object { (Resolve-Path -LiteralPath $_).Path }
    $CheckpointList = $Resolved -join ","
    Write-Host "[eval] long $Variant ensemble"
    & $Python -u evaluate_context_ensemble.py `
        --checkpoints "$CheckpointList" `
        --config $Config `
        --view-seeds '42,123,2024' `
        --n-views 5 `
        --batch-size 512 `
        --bootstrap 1000 `
        --output $EnsembleOut *> (Join-Path $BaseOut ("ensemble_{0}.log" -f $Variant))
    if ($LASTEXITCODE -ne 0) { throw "Ensemble evaluation failed: long $Variant" }
}
Write-Host "BEST_COMBO_LONG_CONTROL_COMPLETE"
