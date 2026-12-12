# Detached, resumable F/G batch: run specs sequentially (sole GPU coordinator), then hidden-score the batch.
#   & E:\CSC2108Local\ops\detach.ps1 "powershell.exe -NoProfile -ExecutionPolicy Bypass -File <repo>\fg\ops\run_batch.ps1 -Specs <specs.json> -Batch <name>"
# Creates <study>\ops-logs\GPU_BATCH_ACTIVE while running (other agents keep Docker use light while it exists).
# Stop between runs: New-Item <study>\ops-logs\STOP_<batch>
param([Parameter(Mandatory = $true)][string]$Specs, [Parameter(Mandatory = $true)][string]$Batch,
      [string]$Repo = 'E:\VS Code Projects\CSC2108Project\ar-fg', [string]$Study = 'E:\CSC2108Local\fg-study',
      [string]$LedgerProfile = 'fg', [switch]$NoEvaluate)
$ErrorActionPreference = 'Continue'
Set-Location $Repo
. "$Repo\local_baseline\env.ps1"
$env:CSC2108_STUDY_ROOT = $Study
$env:CSC2108_LEDGER_PROFILE = $LedgerProfile
$env:PYTHONIOENCODING = 'utf-8'
$env:PYTHONUTF8 = '1'
$py = 'E:\CSC2108Local\.venv\Scripts\python.exe'
$ops = Join-Path $Study 'ops-logs'
New-Item -ItemType Directory -Force $ops | Out-Null
$log = Join-Path $ops "batch-$Batch.log"
$marker = Join-Path $ops 'GPU_BATCH_ACTIVE'
function Log($m) { "$((Get-Date).ToString('s')) $m" | Add-Content -Encoding utf8 $log }
if (Test-Path $marker) { Log "another batch holds $marker ($(Get-Content $marker)); refusing"; exit 2 }
"$Batch pid=$PID $((Get-Date).ToString('s'))" | Set-Content -Encoding utf8 $marker
try {
    try { $null = Invoke-RestMethod 'http://127.0.0.1:11435/api/version' -TimeoutSec 15; Log 'ollama ok' }
    catch { Log "ollama NOT reachable: $_"; exit 3 }
    Log "batch $Batch start ($Specs)"
    & $py -m fg batch $Specs --stop (Join-Path $ops "STOP_$Batch") 2>&1 | ForEach-Object { "$_" } | Out-File -Append -Encoding utf8 $log
    Log "batch exit $LASTEXITCODE"
    if (-not $NoEvaluate) {
        & $py -m fg evaluate (Join-Path $Study "runs\$Batch") 2>&1 | ForEach-Object { "$_" } | Out-File -Append -Encoding utf8 $log
        Log "evaluate exit $LASTEXITCODE"
    }
} finally {
    Remove-Item -Force $marker -ErrorAction SilentlyContinue
    Log "batch $Batch done"
    "$Batch" | Set-Content -Encoding utf8 (Join-Path $ops "DONE_$Batch")
}
