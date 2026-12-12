# Durable sequential GPU queue for the F/G study (the only process that starts live runs).
# Enqueue:  copy a specs file to <study>\queue\<NNN>-<batch>.json   (processed in name order; moved to queue\done\)
# Stop:     New-Item <study>\ops-logs\STOP_QUEUE   (finishes the current run's batch step first, then exits)
# Start:    & E:\CSC2108Local\ops\detach.ps1 "powershell.exe -NoProfile -ExecutionPolicy Bypass -File <repo>\fg\ops\queue_worker.ps1"
param([string]$Repo = 'E:\VS Code Projects\CSC2108Project\ar-fg', [string]$Study = 'E:\CSC2108Local\fg-study',
      [int]$IdleSeconds = 30)
$ErrorActionPreference = 'Continue'
$queue = Join-Path $Study 'queue'
$done = Join-Path $queue 'done'
$ops = Join-Path $Study 'ops-logs'
New-Item -ItemType Directory -Force $queue, $done, $ops | Out-Null
$wlog = Join-Path $ops 'queue-worker.log'
function Log($m) { "$((Get-Date).ToString('s')) $m" | Add-Content -Encoding utf8 $wlog }
$others = Get-CimInstance Win32_Process | Where-Object { $_.ProcessId -ne $PID -and $_.CommandLine -and
    $_.CommandLine -match 'queue_worker\.ps1' }
if ($others) { Log "another queue worker runs (pid $($others.ProcessId -join ',')); exiting"; exit 0 }
Log "queue worker start pid=$PID"
while ($true) {
    if (Test-Path (Join-Path $ops 'STOP_QUEUE')) { Log 'STOP_QUEUE present; exiting'; break }
    $next = Get-ChildItem $queue -Filter '*.json' -File | Sort-Object Name | Select-Object -First 1
    if (-not $next) { Start-Sleep $IdleSeconds; continue }
    $batch = ($next.BaseName -replace '^\d+-', '')
    $marker = Join-Path $ops 'GPU_BATCH_ACTIVE'
    while (Test-Path $marker) { Log "waiting: $marker exists ($(Get-Content $marker))"; Start-Sleep 30 }
    # Keep the project Ollama alive (127.0.0.1:11435 only); never touch the user's app endpoint.
    try { $null = Invoke-RestMethod 'http://127.0.0.1:11435/api/version' -TimeoutSec 15 }
    catch {
        Log "project Ollama down; restarting detached"
        . "$Repo\local_baseline\env.ps1"; $env:OLLAMA_NO_CLOUD = '1'; $env:OLLAMA_NOPRUNE = '1'
        $exe = (Get-Command ollama).Source
        & 'E:\CSC2108Local\ops\detach.ps1' "cmd.exe /c `"`"$exe`" serve >> $ops\ollama-serve.stdout.log 2>> $ops\ollama-serve.stderr.log`"" 'E:\CSC2108Local' | Out-Null
        Start-Sleep 10
    }
    Log "start batch $batch ($($next.FullName))"
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $Repo 'fg\ops\run_batch.ps1') `
        -Specs $next.FullName -Batch $batch -Repo $Repo -Study $Study
    Log "finished batch $batch (exit $LASTEXITCODE)"
    Move-Item -Force $next.FullName (Join-Path $done $next.Name)
}
Log 'queue worker exit'
