$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$DataDir = Join-Path $ProjectRoot 'data\public\SG-NEx'
$RunDir = Join-Path $DataDir 'ERR9286494'
New-Item -ItemType Directory -Force -Path $RunDir | Out-Null

$base = 'https://sg-nex-data.s3.ap-southeast-1.amazonaws.com/data/sequencing_data_ont'

$files = @(
    @{Url="$base/fast5/SGNex_Hct116_directRNA_replicate6_run1/SGNex_Hct116_directRNA_replicate6_run1.tar.gz"; Path=Join-Path $DataDir 'ERR9286494.tar.gz'},
    @{Url="$base/fastq/SGNex_Hct116_directRNA_replicate6_run1/SGNex_Hct116_directRNA_replicate6_run1.fastq.gz"; Path=Join-Path $RunDir 'SGNex_Hct116_directRNA_replicate6_run1.fastq.gz'},
    @{Url="$base/bam/transcriptome/SGNex_Hct116_directRNA_replicate6_run1/SGNex_Hct116_directRNA_replicate6_run1.bam"; Path=Join-Path $RunDir 'SGNex_Hct116_directRNA_replicate6_run1.transcriptome.bam'}
)

foreach ($f in $files) {
    if (-not (Test-Path -LiteralPath $f.Path)) {
        Write-Host "Downloading $($f.Url)"
        curl.exe -L --retry 3 -o $f.Path $f.Url
    }
}

Get-Item -LiteralPath @($files | ForEach-Object { $_.Path }) | Select-Object FullName, Length
