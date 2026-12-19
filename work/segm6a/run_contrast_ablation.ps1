$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root
$Python = "C:\Users\86157\miniconda3\envs\torch_env\python.exe"
$BaseOut = "experiments\final_ablation_contrast"
$Seeds = @(42, 43, 44, 45, 46)
$Variants = @(
    [pscustomobject]@{ Name = "without_segmentation"; Config = "configs\final_ablations_contrast\without_segmentation.yaml" },
    [pscustomobject]@{ Name = "without_transformer"; Config = "configs\final_ablations_contrast\without_transformer.yaml" },
    [pscustomobject]@{ Name = "without_consistency"; Config = "configs\final_ablations_contrast\without_consistency.yaml" }
)

New-Item -ItemType Directory -Force -Path $BaseOut | Out-Null
foreach ($Variant in $Variants) {
    $Checkpoints = @()
    foreach ($Seed in $Seeds) {
        $Out = Join-Path $BaseOut ("{0}_seed{1}" -f $Variant.Name, $Seed)
        New-Item -ItemType Directory -Force -Path $Out | Out-Null
        $MetricsPath = Join-Path $Out "metrics.json"
        $Checkpoints += (Join-Path $Out "best_model.pt")
        if (Test-Path -LiteralPath $MetricsPath) {
            Write-Host "[skip train] $($Variant.Name) seed=$Seed"
            continue
        }
        Write-Host "[train] contrast ablation=$($Variant.Name) seed=$Seed epochs=5"
        & $Python -B -u train_context_residual.py `
            --config $Variant.Config `
            --epochs 5 `
            --batch-size 512 `
            --num-workers 4 `
            --seed $Seed `
            --eval-views 5 `
            --skip-diagnostics `
            --save-dir $Out *> (Join-Path $Out "train.log")
        if ($LASTEXITCODE -ne 0) { throw "Training failed: variant=$($Variant.Name) seed=$Seed" }
    }

    $EnsembleOut = Join-Path $BaseOut ("ensemble_{0}.json" -f $Variant.Name)
    $PredictionOut = Join-Path $BaseOut ("ensemble_{0}.npz" -f $Variant.Name)
    if (-not (Test-Path -LiteralPath $EnsembleOut) -or -not (Test-Path -LiteralPath $PredictionOut)) {
        $Resolved = $Checkpoints | ForEach-Object { (Resolve-Path -LiteralPath $_).Path }
        $CheckpointList = $Resolved -join ","
        Write-Host "[eval] contrast ablation=$($Variant.Name) checkpoints=$($Checkpoints.Count)"
        & $Python -B -u evaluate_context_ensemble.py `
            --checkpoints "$CheckpointList" `
            --config $Variant.Config `
            --view-seeds "42,123,2024" `
            --n-views 5 `
            --batch-size 512 `
            --bootstrap 1000 `
            --output $EnsembleOut *> (Join-Path $BaseOut ("ensemble_{0}.log" -f $Variant.Name))
        if ($LASTEXITCODE -ne 0) { throw "Ensemble evaluation failed: variant=$($Variant.Name)" }
    } else {
        Write-Host "[skip eval] contrast ablation=$($Variant.Name)"
    }
}

& $Python -B -u summarize_contrast_ablation.py
if ($LASTEXITCODE -ne 0) { throw "Contrast ablation summary failed" }
Write-Host "CONTRAST_ABLATION_COMPLETE"
