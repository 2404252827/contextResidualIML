$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root
$Python = "C:\Users\86157\miniconda3\envs\torch_env\python.exe"
$BaseOut = "experiments\ablation_final"

$Seeds = @(42, 43, 44)
$Variants = @(
    [pscustomobject]@{ Name = "full"; Config = "configs\context_residual_minimal.yaml"; Epochs = 5 },
    [pscustomobject]@{ Name = "no_consistency"; Config = "configs\ablation_no_consistency.yaml"; Epochs = 5 },
    [pscustomobject]@{ Name = "no_seg"; Config = "configs\ablation_no_seg.yaml"; Epochs = 5 },
    [pscustomobject]@{ Name = "no_transformer"; Config = "configs\ablation_no_transformer.yaml"; Epochs = 5 },
    [pscustomobject]@{ Name = "no_clip"; Config = "configs\ablation_no_clip.yaml"; Epochs = 5 },
    [pscustomobject]@{ Name = "train_base"; Config = "configs\ablation_train_base.yaml"; Epochs = 5 },
    [pscustomobject]@{ Name = "from_scratch"; Config = "configs\ablation_from_scratch.yaml"; Epochs = 20 }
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

        Write-Host "[train] variant=$($Variant.Name) seed=$Seed epochs=$($Variant.Epochs)"
        $LogPath = Join-Path $Out "train.log"
        & $Python -u train_context_residual.py `
            --config $Variant.Config `
            --epochs $Variant.Epochs `
            --batch-size 512 `
            --num-workers 4 `
            --seed $Seed `
            --eval-views 5 `
            --save-dir $Out *> $LogPath
        if ($LASTEXITCODE -ne 0) {
            throw "Training failed: variant=$($Variant.Name) seed=$Seed; see $LogPath"
        }
        if (-not (Test-Path -LiteralPath $MetricsPath)) {
            throw "Training finished without metrics.json: $MetricsPath"
        }
    }

    $EnsembleOut = Join-Path $BaseOut ("ensemble_{0}.json" -f $Variant.Name)
    if (-not (Test-Path -LiteralPath $EnsembleOut)) {
        $ResolvedCheckpoints = @()
        foreach ($Checkpoint in $Checkpoints) {
            if (-not (Test-Path -LiteralPath $Checkpoint)) {
                throw "Missing checkpoint: $Checkpoint"
            }
            $ResolvedCheckpoints += (Resolve-Path -LiteralPath $Checkpoint).Path
        }
        $CheckpointList = $ResolvedCheckpoints -join ","
        Write-Host "[eval] variant=$($Variant.Name) checkpoints=$($Checkpoints.Count)"
        $EvalLog = Join-Path $BaseOut ("ensemble_{0}.log" -f $Variant.Name)
        & $Python -u evaluate_context_ensemble.py `
            --checkpoints "$CheckpointList" `
            --config $Variant.Config `
            --view-seeds '42,123,2024' `
            --n-views 5 `
            --batch-size 512 `
            --bootstrap 1000 `
            --output $EnsembleOut *> $EvalLog
        if ($LASTEXITCODE -ne 0) {
            throw "Ensemble evaluation failed: variant=$($Variant.Name); see $EvalLog"
        }
    } else {
        Write-Host "[skip eval] $($Variant.Name)"
    }
}

& $Python summarize_ablation.py
if ($LASTEXITCODE -ne 0) {
    throw "Ablation summary failed"
}
Write-Host "ABLATION_MATRIX_COMPLETE"


