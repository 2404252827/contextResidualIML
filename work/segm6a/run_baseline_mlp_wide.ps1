$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root
$Python = "C:\Users\86157\miniconda3\envs\torch_env\python.exe"
$Config = "configs\baseline_mlp_wide.yaml"
$OutRoot = "experiments\baseline_mlp_wide_cached_5seed"
New-Item -ItemType Directory -Force -Path $OutRoot | Out-Null
$Checkpoints = @()
foreach ($Seed in 42..46) {
    $SeedDir = Join-Path $OutRoot ("seed{0}" -f $Seed)
    New-Item -ItemType Directory -Force -Path $SeedDir | Out-Null
    $Metrics = Join-Path $SeedDir "metrics.json"
    $Checkpoint = Join-Path $SeedDir "best_model.pt"
    $Checkpoints += $Checkpoint
    if (Test-Path -LiteralPath $Metrics) {
        Write-Host "[skip train] wide MLP seed=$Seed"
        continue
    }
    Write-Host "[train] wide MLP seed=$Seed epochs=5"
    & $Python -B -u train_baselines_cached.py --config $Config --seed $Seed --epochs 5 --save-dir $SeedDir
    if ($LASTEXITCODE -ne 0) { throw "Wide MLP training failed: seed=$Seed" }
}
$CheckpointList = ($Checkpoints | ForEach-Object { (Resolve-Path -LiteralPath $_).Path }) -join ","
$Output = Join-Path $OutRoot "ensemble_baseline_mlp_wide.json"
& $Python -B -u evaluate_baseline_ensemble.py --config $Config --checkpoints "$CheckpointList" --view-seeds "42,123,2024" --n-views 5 --batch-size 512 --output $Output
if ($LASTEXITCODE -ne 0) { throw "Wide MLP ensemble evaluation failed" }
Write-Host "WIDE_MLP_BASELINE_COMPLETE"
