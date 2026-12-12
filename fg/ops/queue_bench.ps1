# Durable FG3 benchmark queue, one worker per lane (gpu: the only process that starts GPU runs; api: B beside it).
# Enqueue: copy a specs file to <study>\queue-<lane>\<NNN>-<batch>.json (processed in name order). The ledger profile
#          is read from the specs (all specs of a file must share one).
# Stop:    New-Item <study>\ops-logs\STOP_QUEUE_<lane>   (after the current batch; STOP_<batch> stops between runs)
# Start:   & E:\CSC2108Local\ops\detach.ps1 "powershell.exe -NoProfile -ExecutionPolicy Bypass -File <runner>\fg\ops\queue_bench.ps1 -Lane gpu"
# Items end in queue-<lane>\done\ only on exit 0 WITH the batch's DONE_<batch> marker (all runs finished and hidden
# scoring succeeded); stay queued (3 deferred / 6 Ollama restarted, bounded; 7 STOP file, worker exits); or go to
# queue-<lane>\failed\ and stop the worker (any other exit, e.g. 5 preflight, 8 incomplete, 9 ledger refusal,
# 10 hidden evaluation failed: a human decides). -Dev passes --dev to the preflight (pilot/dev only).
param([ValidateSet('gpu', 'api')][string]$Lane = 'gpu',
      [string]$Repo = 'E:\VS Code Projects\CSC2108Project\ar-fg3-run', [string]$Study = 'E:\CSC2108Local\fg3-study',
      [string]$FreezeManifest = '', [string]$TaskManifest = '', [int]$IdleSeconds = 30, [int]$MaxOllamaRestarts = 3,
      [switch]$Dev, [switch]$ExitWhenDrained)
$ErrorActionPreference = 'Continue'
. (Join-Path $PSScriptRoot 'fg3_common.ps1')
$queue = Join-Path $Study "queue-$Lane"
$done = Join-Path $queue 'done'
$failed = Join-Path $queue 'failed'
$ops = Join-Path $Study 'ops-logs'
New-Item -ItemType Directory -Force $queue, $done, $failed, $ops | Out-Null
$wlog = Join-Path $ops "queue-$Lane.log"
$others = Get-CimInstance Win32_Process | Where-Object { $_.ProcessId -ne $PID -and $_.CommandLine -and
    $_.CommandLine -match 'queue_bench\.ps1' -and $_.CommandLine -match "-Lane\s+$Lane" }
if ($others) { Write-Fg3Log $wlog "another $Lane queue worker runs (pid $($others.ProcessId -join ',')); exiting"; exit 0 }
Write-Fg3Log $wlog "queue worker start lane=$Lane pid=$PID repo=$Repo"
$restarts = @{}
while ($true) {
    if (Test-Path (Join-Path $ops "STOP_QUEUE_$Lane")) { Write-Fg3Log $wlog "STOP_QUEUE_$Lane present; exiting"; break }
    $next = Get-ChildItem $queue -Filter '*.json' -File | Sort-Object Name | Select-Object -First 1
    if (-not $next) {
        if ($ExitWhenDrained) { Write-Fg3Log $wlog 'queue drained'; break }
        Start-Sleep $IdleSeconds
        continue
    }
    $batch = ($next.BaseName -replace '^\d+-', '')
    $ledgerProfile = ((Get-Content -Raw -Encoding UTF8 $next.FullName | ConvertFrom-Json) | Select-Object -First 1).ledger_profile
    if (-not $ledgerProfile) { Write-Fg3Log $wlog "$($next.Name): specs carry no ledger_profile; moving to failed"; Move-Item -Force $next.FullName $failed; break }
    if ($Lane -eq 'gpu') {
        $marker = Join-Path $ops 'GPU_BATCH_ACTIVE'
        while (Test-Fg3GpuMarkerLive $marker) { Write-Fg3Log $wlog "waiting: $marker held"; Start-Sleep 30 }
        if ((Test-Path $marker) -and -not (Test-Fg3GpuMarkerLive $marker)) {
            Write-Fg3Log $wlog "stale $marker ($([System.IO.File]::ReadAllText($marker).Trim())); stopping for a human check"; break
        }
        if (-not (Start-Fg3ProjectOllama $Repo $ops $wlog)) { Write-Fg3Log $wlog 'project Ollama not healthy; stopping'; break }
    }
    Write-Fg3Log $wlog "start batch $batch ($($next.FullName)) profile=$ledgerProfile"
    $psArgs = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $PSScriptRoot 'run_bench.ps1'),
              '-Specs', $next.FullName, '-Batch', $batch, '-LedgerProfile', $ledgerProfile, '-Lane', $Lane,
              '-Repo', $Repo, '-Study', $Study)
    if ($FreezeManifest) { $psArgs += @('-FreezeManifest', $FreezeManifest) }
    if ($TaskManifest) { $psArgs += @('-TaskManifest', $TaskManifest) }
    if ($Dev) { $psArgs += @('-Dev') }
    $p = Start-Process -FilePath 'powershell.exe' -ArgumentList ($psArgs | ForEach-Object { if ($_ -match '\s') { "`"$_`"" } else { $_ } }) `
        -NoNewWindow -Wait -PassThru
    $code = $p.ExitCode
    Write-Fg3Log $wlog "finished batch $batch (exit $code)"
    if ($code -eq 0) {
        if (Test-Path (Join-Path $ops "DONE_$batch")) { Move-Item -Force $next.FullName (Join-Path $done $next.Name); continue }
        Write-Fg3Log $wlog "batch $batch exited 0 without DONE_$batch (unscored); treating as failed"
        $code = 10
    }
    if ($code -eq 3) { Write-Fg3Log $wlog 'deferred: the user app has a model loaded; retry in 5 min'; Start-Sleep 300; continue }
    if ($code -eq 6 -and $Lane -eq 'gpu') {
        $restarts[$batch] = 1 + [int]$restarts[$batch]
        if ($restarts[$batch] -le $MaxOllamaRestarts) {
            Write-Fg3Log $wlog "Ollama unhealthy during $batch; restart $($restarts[$batch])/$MaxOllamaRestarts"
            if (Start-Fg3ProjectOllama $Repo $ops $wlog) { continue }
        }
    }
    if ($code -eq 7) { Write-Fg3Log $wlog "batch $batch stopped by STOP_$batch; worker exits"; break }
    Move-Item -Force $next.FullName (Join-Path $failed $next.Name)
    Write-Fg3Log $wlog "batch $batch moved to failed (exit $code); worker stops for a human check"
    break
}
Write-Fg3Log $wlog 'queue worker exit'
