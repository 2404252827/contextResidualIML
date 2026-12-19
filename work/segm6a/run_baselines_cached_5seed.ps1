$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root
$Python = "C:\Users\86157\miniconda3\envs\torch_env\python.exe"
$Seeds = @(42, 43, 44, 45, 46)

foreach ($Encoder in @("mlp", "cnn")) {
    $Config = "configs\baseline_${Encoder}.yaml"
    $OutRoot = "experiments\baseline_${Encoder}_cached_5seed"
    New-Item -ItemType Directory -Force -Path $OutRoot | Out-Null
    $Checkpoints = @()
    foreach ($Seed in $Seeds) {
        $SeedDir = Join-Path $OutRoot ("seed{0}" -f $Seed)
        New-Item -ItemType Directory -Force -Path $SeedDir | Out-Null
        $Metrics = Join-Path $SeedDir "metrics.json"
        $Checkpoint = Join-Path $SeedDir "best_model.pt"
        $Checkpoints += $Checkpoint
        if (Test-Path -LiteralPath $Metrics) {
            Write-Host "[skip train] $Encoder seed=$Seed"
            continue
        }
        Write-Host "[train] $Encoder seed=$Seed epochs=5"
        & $Python -B -u train_baselines_cached.py --config $Config --seed $Seed --epochs 5 --save-dir $SeedDir
        if ($LASTEXITCODE -ne 0) { throw "Baseline training failed: $Encoder seed=$Seed" }
    }
    $CheckpointList = ($Checkpoints | ForEach-Object { (Resolve-Path -LiteralPath $_).Path }) -join ","
    $Output = Join-Path $OutRoot ("ensemble_baseline_{0}.json" -f $Encoder)
    Write-Host "[evaluate] $Encoder 5-seed ensemble"
    & $Python -B -u evaluate_baseline_ensemble.py --config $Config --checkpoints "$CheckpointList" --view-seeds "42,123,2024" --n-views 5 --batch-size 512 --output $Output
    if ($LASTEXITCODE -ne 0) { throw "Baseline ensemble evaluation failed: $Encoder" }
}
Write-Host "BASELINES_CACHED_5SEED_COMPLETE"