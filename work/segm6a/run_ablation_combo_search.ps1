$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root
$Python = "C:\Users\86157\miniconda3\envs\torch_env\python.exe"
$BaseOut = "experiments\ablation_combo_search"
$Seeds = @(42, 43, 44)
$Variants = @(
    [pscustomobject]@{ Name = "train_base_no_clip"; Config = "configs\combo_train_base_no_clip.yaml" },
    [pscustomobject]@{ Name = "train_base_no_clip_no_consistency"; Config = "configs\combo_train_base_no_clip_no_consistency.yaml" },
    [pscustomobject]@{ Name = "from_scratch_no_clip"; Config = "configs\combo_from_scratch_no_clip.yaml" },
    [pscustomobject]@{ Name = "from_scratch_no_clip_no_consistency"; Config = "configs\combo_from_scratch_no_clip_no_consistency.yaml" }
)

New-Item -ItemType Directory -Force -Path $BaseOut | Out-Null
foreach ($Variant in $Variants) {
    $Checkpoints = @()
    foreach ($Seed in $Seeds) {
        $Out = Join-Path $BaseOut ("{0}_seed{1}" -f $Variant.Name, $Seed)
        New-Item -ItemType Directory -Force -Path $Out | Out-Null
        $MetricsPath = Join-Path $Out "metrics.json"
        $CheckpointPath = Join-Path $Out "best_model.pt"
        $Checkpoints += $CheckpointPath
        if (Test-Path -LiteralPath $MetricsPath) {
            Write-Host "[skip train] $($Variant.Name) seed=$Seed"
            continue
        }
        Write-Host "[train] variant=$($Variant.Name) seed=$Seed epochs=5"
        $LogPath = Join-Path $Out "train.log"
        & $Python -u train_context_residual.py `
            --config $Variant.Config `
            --epochs 5 `
            --batch-size 512 `
            --num-workers 4 `
            --seed $Seed `
            --eval-views 5 `
            --save-dir $Out *> $LogPath
        if ($LASTEXITCODE -ne 0) { throw "Training failed: variant=$($Variant.Name) seed=$Seed; see $LogPath" }
    }
    $EnsembleOut = Join-Path $BaseOut ("ensemble_{0}.json" -f $Variant.Name)
    if (-not (Test-Path -LiteralPath $EnsembleOut)) {
        $Resolved = $Checkpoints | ForEach-Object { (Resolve-Path -LiteralPath $_).Path }
        $CheckpointList = $Resolved -join ","
        Write-Host "[eval] variant=$($Variant.Name)"
        & $Python -u evaluate_context_ensemble.py `
            --checkpoints "$CheckpointList" `
            --config $Variant.Config `
            --view-seeds '42,123,2024' `
            --n-views 5 `
            --batch-size 512 `
            --bootstrap 1000 `
            --output $EnsembleOut *> (Join-Path $BaseOut ("ensemble_{0}.log" -f $Variant.Name))
        if ($LASTEXITCODE -ne 0) { throw "Ensemble evaluation failed: variant=$($Variant.Name)" }
    } else {
        Write-Host "[skip eval] $($Variant.Name)"
    }
}
& $Python summarize_combo_search.py
if ($LASTEXITCODE -ne 0) { throw "Combo summary failed" }
Write-Host "COMBO_SEARCH_COMPLETE"
