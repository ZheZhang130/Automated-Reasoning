# One FG3 benchmark batch (one specs file = one batch = one lane), run detached:
#   & E:\CSC2108Local\ops\detach.ps1 "powershell.exe -NoProfile -ExecutionPolicy Bypass -File <runner>\fg\ops\run_bench.ps1 -Specs <specs.json> -Batch <name> -LedgerProfile fg3 -Lane gpu"
# Steps: preflight (read-only, strict: needs -FreezeManifest and -TaskManifest unless -Dev; exit 5 if not ready) ->
# GPU marker (gpu lane) -> `python -m fg.bench run` (sequential, resumable) -> hidden scoring only when every scheduled
# run finished (bench exit 0) -> DONE_<batch> marker only when hidden scoring succeeded. Stop between runs:
# New-Item <ops>\STOP_<batch>.
# Exit codes: 0 done (scored, DONE marker written), 2 another GPU batch holds the marker, 3 deferred (user's app has a
# model loaded), 4 provenance refused, 5 preflight failed, 6 project Ollama unhealthy, 7 stopped by STOP file,
# 8 incomplete (a run missing or still infra after the rerun cap), 9 ledger refusal / budget exhausted,
# 10 hidden evaluation failed or incomplete (no DONE marker), other = python error.
param([Parameter(Mandatory = $true)][string]$Specs, [Parameter(Mandatory = $true)][string]$Batch,
      [Parameter(Mandatory = $true)][string]$LedgerProfile,
      [ValidateSet('gpu', 'api')][string]$Lane = 'gpu',
      [string]$Repo = 'E:\VS Code Projects\CSC2108Project\ar-fg3-run', [string]$Study = 'E:\CSC2108Local\fg3-study',
      [string]$FreezeManifest = '', [string]$TaskManifest = '', [int]$OuterTimeout = 1000, [int]$MaxInfraReruns = 2,
      [switch]$NoEvaluate, [switch]$SkipPreflight, [switch]$Dev)
$ErrorActionPreference = 'Continue'
. (Join-Path $PSScriptRoot 'fg3_common.ps1')
Set-Location $Repo
. "$Repo\local_baseline\env.ps1"
$env:CSC2108_STUDY_ROOT = $Study
$env:CSC2108_LEDGER_PROFILE = $LedgerProfile
$env:PYTHONIOENCODING = 'utf-8'
$env:PYTHONUTF8 = '1'
$ops = Join-Path $Study 'ops-logs'
New-Item -ItemType Directory -Force $ops | Out-Null
$log = Join-Path $ops "bench-$Batch.log"
$pylog = Join-Path $ops "bench-$Batch.python.log"
$marker = Join-Path $ops 'GPU_BATCH_ACTIVE'
Remove-Item -Force (Join-Path $ops "DONE_$Batch") -ErrorAction SilentlyContinue  # DONE only from this session's scoring
$extra = ''
if ($FreezeManifest) { $extra += " --freeze-manifest `"$FreezeManifest`"" }
Write-Fg3Log $log "batch $Batch lane=$Lane profile=$LedgerProfile repo=$Repo specs=$Specs"

if (-not $SkipPreflight) {
    $pf = "`"$Fg3Py`" -m fg.ops.preflight_fg3 --specs `"$Specs`" --repo `"$Repo`" --study `"$Study`" --json `"$ops\preflight-$Batch.json`""
    if ($FreezeManifest) { $pf += " --freeze-manifest `"$FreezeManifest`"" }
    if ($TaskManifest) { $pf += " --task-manifest `"$TaskManifest`"" }
    if ($Dev) { $pf += ' --dev' }
    $code = Invoke-Fg3Cmd "$pf >> `"$pylog`" 2>&1" $Repo
    Write-Fg3Log $log "preflight exit $code ($ops\preflight-$Batch.json)"
    if ($code -ne 0) { exit 5 }
}

$holdsMarker = $false
if ($Lane -eq 'gpu') {
    if (Test-Fg3GpuMarkerLive $marker) { Write-Fg3Log $log "another GPU batch holds $marker; refusing"; exit 2 }
    Set-Fg3Text $marker "$Batch pid=$PID $((Get-Date).ToString('s'))"
    $holdsMarker = $true
} else {
    Set-Fg3Text (Join-Path $ops "API_BATCH_ACTIVE_$Batch") "$Batch pid=$PID $((Get-Date).ToString('s'))"
}
$code = 1
try {
    $run = "`"$Fg3Py`" -m fg.bench run `"$Specs`" --stop `"$ops\STOP_$Batch`" --outer-timeout $OuterTimeout --max-infra-reruns $MaxInfraReruns$extra"
    $code = Invoke-Fg3Cmd "$run >> `"$pylog`" 2>&1" $Repo
    Write-Fg3Log $log "bench run exit $code"
    if ($code -eq 0 -and -not $NoEvaluate) {
        $batchDir = Join-Path $Study "runs\$Batch"
        $ev = Invoke-Fg3Cmd "`"$Fg3Py`" -m fg.bench evaluate `"$batchDir`" >> `"$pylog`" 2>&1" $Repo
        Write-Fg3Log $log "evaluate exit $ev"
        if ($ev -eq 0) {
            Set-Fg3Text (Join-Path $ops "DONE_$Batch") "$Batch $((Get-Date).ToString('s'))"
        } else {
            Write-Fg3Log $log "hidden evaluation failed or incomplete (exit $ev): no DONE marker"
            $code = 10
        }
    }
} finally {
    if ($holdsMarker) { Remove-Item -Force $marker -ErrorAction SilentlyContinue }
    Remove-Item -Force (Join-Path $ops "API_BATCH_ACTIVE_$Batch") -ErrorAction SilentlyContinue
    Write-Fg3Log $log "batch $Batch finished (exit $code)"
}
exit $code
