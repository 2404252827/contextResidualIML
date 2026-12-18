$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root
$Python = "C:\Users\86157\miniconda3\envs\torch_env\python.exe"

$CacheDir = "cache\hct116_replicate4_run3_external"
$ProcessedDir = "..\..\data\public\m6Anet\SGNex_Hct116_directRNA_replicate4_run3_full"
$LabelCsv = "..\..\data\public\m6Anet\HCT116_full_labelled\data.readcount.labelled"
$Output = "experiments\external_validation\hct116_replicate4_run3.json"

if (-not (Test-Path -LiteralPath (Join-Path $CacheDir "cache_meta.json"))) {
    $RequiredInputs = @(
        (Join-Path $ProcessedDir "data.info"),
        (Join-Path $ProcessedDir "data.json"),
        $LabelCsv
    )
    foreach ($RequiredInput in $RequiredInputs) {
        if (-not (Test-Path -LiteralPath $RequiredInput)) { throw "Missing input file: $RequiredInput" }
    }
    Write-Host "[build cache] $CacheDir"
    & $Python -u prepare_external_dataset.py `
        --processed-dir $ProcessedDir `
        --label-csv $LabelCsv `
        --output-cache $CacheDir `
        --split-name Test `
        --min-reads 20 `
        --dataset-name HCT116_replicate4_run3_external
    if ($LASTEXITCODE -ne 0) { throw "External cache build failed" }
} else {
    Write-Host "[skip cache] $CacheDir"
}

$Checkpoints = @(
    "experiments\final_ablation\context_residual_final_seed42\best_model.pt",
    "experiments\final_ablation\context_residual_final_seed43\best_model.pt",
    "experiments\final_ablation\context_residual_final_seed44\best_model.pt",
    "experiments\final_ablation\context_residual_final_seed45\best_model.pt",
    "experiments\final_ablation\context_residual_final_seed46\best_model.pt"
)
foreach ($Checkpoint in $Checkpoints) {
    if (-not (Test-Path -LiteralPath $Checkpoint)) { throw "Missing checkpoint: $Checkpoint" }
}
$CheckpointList = $Checkpoints -join ","
$M6AnetCheckpoint = "..\..\results\m6anet_train_full_50epoch\avg_loss.pt"
if (-not (Test-Path -LiteralPath $M6AnetCheckpoint)) { throw "Missing m6Anet checkpoint: $M6AnetCheckpoint" }

Write-Host "[evaluate] HCT116 replicate 4 run 3 external validation"
& $Python -u evaluate_external_validation.py `
    --cache-dir $CacheDir `
    --config configs\context_residual_final.yaml `
    --checkpoints "$CheckpointList" `
    --m6anet-checkpoint $M6AnetCheckpoint `
    --view-seeds "42,123,2024" `
    --n-views 5 `
    --batch-size 512 `
    --bootstrap 1000 `
    --output $Output
if ($LASTEXITCODE -ne 0) { throw "External validation failed" }
Write-Host "EXTERNAL_VALIDATION_COMPLETE"
