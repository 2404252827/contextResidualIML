$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root
$Python = "C:\Users\86157\miniconda3\envs\torch_env\python.exe"

$DataDir = "..\..\data\public\m6Anet\SGNex_HepG2_directRNA_replicate6_run1"
$AtlasTable = "..\..\data\public\external_candidates\m6A_Atlas\m6A_H.sapiens_basical_information.txt"
$Chain = "..\..\data\public\external_candidates\liftover\hg19ToHg38.over.chain.gz"
$Gtf = "..\..\data\public\annotations\hg38_sequins_SIRV_ERCCs_longSIRVs_corrected.gtf"
$LabelCsv = "cache\hepg2_gse121942_control_labels.csv"
$LabelSummary = "cache\hepg2_gse121942_control_labels_summary.json"
$FullCacheDir = "cache\hepg2_rep6_external_gse121942"
$MatchedCacheDir = "cache\hepg2_gse121942_matched"
$Output = "experiments\external_validation\hepg2_gse121942_control_matched.json"

foreach ($Required in @(
    (Join-Path $DataDir "data.info"),
    (Join-Path $DataDir "data.json"),
    $AtlasTable,
    $Chain,
    $Gtf
)) {
    if (-not (Test-Path -LiteralPath $Required)) { throw "Missing required input: $Required" }
}

if (-not (Test-Path -LiteralPath $LabelCsv)) {
    Write-Host "[prepare labels] HepG2 m6A-Atlas GSE121942 Control"
    & $Python -B -u prepare_hepg2_external_labels.py `
        --atlas-table $AtlasTable `
        --chain $Chain `
        --gtf $Gtf `
        --processed-info (Join-Path $DataDir "data.info") `
        --cell-line HepG2 `
        --primary-gse GSE121942 `
        --min-reads 20 `
        --output-csv $LabelCsv `
        --output-json $LabelSummary
    if ($LASTEXITCODE -ne 0) { throw "HepG2 label preparation failed" }
}

if (-not (Test-Path -LiteralPath (Join-Path $MatchedCacheDir "cache_meta.json"))) {
    if (-not (Test-Path -LiteralPath (Join-Path $FullCacheDir "cache_meta.json"))) {
        Write-Host "[build cache] $FullCacheDir"
        & $Python -B -u prepare_external_dataset.py `
            --processed-dir $DataDir `
            --label-csv $LabelCsv `
            --output-cache $FullCacheDir `
            --split-name Test `
            --min-reads 20 `
            --dataset-name HepG2_replicate6_run1_GSE121942_external
        if ($LASTEXITCODE -ne 0) { throw "HepG2 external cache build failed" }
    }
    Write-Host "[match negatives] 5 matched negatives per GSE121942 Control positive"
    & $Python -B -u select_hepg2_matched_negatives.py `
        --source-cache $FullCacheDir `
        --matched-output $MatchedCacheDir `
        --n-matched-per-positive 5 `
        --seed 42 `
        --overwrite
    if ($LASTEXITCODE -ne 0) { throw "HepG2 matched-negative selection failed" }
} else {
    Write-Host "[skip cache] $MatchedCacheDir"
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
$M6AnetCheckpoint = "..\..\results\m6anet_train_full_50epoch\avg_loss.pt"
if (-not (Test-Path -LiteralPath $M6AnetCheckpoint)) { throw "Missing m6Anet checkpoint: $M6AnetCheckpoint" }
$CheckpointList = $Checkpoints -join ","

Write-Host "[evaluate] HepG2 replicate 6 run 1 external validation (GSE121942 Control, matched negatives)"
& $Python -B -u evaluate_external_validation.py `
    --cache-dir $MatchedCacheDir `
    --config configs\context_residual_final.yaml `
    --checkpoints "$CheckpointList" `
    --m6anet-checkpoint $M6AnetCheckpoint `
    --view-seeds "42,123,2024" `
    --n-views 5 `
    --batch-size 512 `
    --bootstrap 1000 `
    --output $Output
if ($LASTEXITCODE -ne 0) { throw "HepG2 external validation failed" }
Write-Host "HEPG2_EXTERNAL_VALIDATION_COMPLETE"
