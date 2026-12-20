$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root
$Python = "C:\Users\86157\miniconda3\envs\torch_env\python.exe"
$Output = "experiments\robustness\robustness_summary.json"
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $Output) | Out-Null
& $Python -B -u analysis\evaluate_robustness.py --view-seeds "42,123,2024" --output $Output
if ($LASTEXITCODE -ne 0) { throw "Robustness evaluation failed" }
Write-Host "ROBUSTNESS_COMPLETE"
