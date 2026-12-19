param(
    [ValidateSet("context", "m6anet", "evaluate", "all")]
    [string]$Stage = "all",
    [ValidateSet("v1", "v2")]
    [string]$ModelVersion = "v2"
)

$ErrorActionPreference = "Stop"
$Python = "C:\Users\86157\miniconda3\envs\torch_env\python.exe"
$Root = "D:\Program_projects\m6Anet\work\segm6a"
$Pilot = Join-Path $Root "experiments\hepg2_pilot"
$Seeds = 42..46

if ($ModelVersion -eq "v2") {
    $HepG2Config = "configs\hepg2_context_pilot_v2.yaml"
    $Hct116Config = "configs\context_residual_final_v2.yaml"
    $ContextPrefix = "context_residual_v2_seed"
    $Hct116Pattern = "experiments\extension_search\exp_contrast_seed{0}\best_model.pt"
    $Output = "experiments\hepg2_pilot\generalization_analysis_v2.json"
} else {
    $HepG2Config = "configs\hepg2_context_pilot.yaml"
    $Hct116Config = "configs\context_residual_final.yaml"
    $ContextPrefix = "context_residual_seed"
    $Hct116Pattern = "experiments\final_ablation\context_residual_final_seed{0}\best_model.pt"
    $Output = "experiments\hepg2_pilot\generalization_analysis.json"
}

function Run-ContextTraining {
    foreach ($Seed in $Seeds) {
        $SaveDir = Join-Path $Pilot ("{0}{1}" -f $ContextPrefix, $Seed)
        $Metrics = Join-Path $SaveDir "metrics.json"
        if (Test-Path -LiteralPath $Metrics) {
            Write-Host "[skip context $ModelVersion seed $Seed] $Metrics exists"
            continue
        }
        Write-Host "[train context $ModelVersion seed $Seed]"
        & $Python -B -u train_context_residual.py `
            --config $HepG2Config `
            --seed $Seed `
            --skip-diagnostics `
            --save-dir $SaveDir
        if ($LASTEXITCODE -ne 0) { throw "Context training failed: version=$ModelVersion seed=$Seed" }
    }
}

function Run-M6AnetTraining {
    foreach ($Seed in $Seeds) {
        $SaveDir = Join-Path $Pilot ("m6anet_cached_seed{0}" -f $Seed)
        $Checkpoint = Join-Path $SaveDir "avg_loss.pt"
        if (Test-Path -LiteralPath $Checkpoint) {
            Write-Host "[skip m6anet seed $Seed] $Checkpoint exists"
            continue
        }
        Write-Host "[train m6anet cached seed $Seed]"
        & $Python -B -u train_m6anet_cached.py `
            --config $HepG2Config `
            --seed $Seed `
            --epochs 10 `
            --batch-size 256 `
            --num-workers 0 `
            --lr 0.0004 `
            --eval-views 5 `
            --save-dir $SaveDir
        if ($LASTEXITCODE -ne 0) { throw "m6Anet cached training failed: seed=$Seed" }
    }
}

function Run-Evaluation {
    $Hct116Context = (42..46 | ForEach-Object {
        Join-Path $Root ($Hct116Pattern -f $_)
    }) -join ","
    $HepG2Context = (42..46 | ForEach-Object {
        Join-Path $Pilot ("{0}{1}\best_model.pt" -f $ContextPrefix, $_)
    }) -join ","
    $HepG2M6Anet = (42..46 | ForEach-Object {
        Join-Path $Pilot ("m6anet_cached_seed{0}\avg_loss.pt" -f $_)
    }) -join ","

    & $Python -B -u evaluate_hepg2_generalization.py `
        --hct116-cache "cache\hct116_full" `
        --hepg2-cache "cache\hepg2_pilot_in_domain" `
        --hct116-config $Hct116Config `
        --hepg2-config $HepG2Config `
        --hct116-context-checkpoints $Hct116Context `
        --hct116-m6anet-checkpoint "..\..\results\m6anet_train_full_50epoch\avg_loss.pt" `
        --hepg2-context-checkpoints $HepG2Context `
        --hepg2-m6anet-checkpoints $HepG2M6Anet `
        --view-seeds "42,123,2024" `
        --n-views 5 `
        --batch-size 512 `
        --output $Output
    if ($LASTEXITCODE -ne 0) { throw "HepG2 generalization evaluation failed: version=$ModelVersion" }
}

Set-Location $Root
if ($Stage -in @("context", "all")) { Run-ContextTraining }
if ($Stage -in @("m6anet", "all")) { Run-M6AnetTraining }
if ($Stage -in @("evaluate", "all")) { Run-Evaluation }
