# FG3 sequential GPU chain (orchestrator-owned). Each line of the queue file is one batch:
#   classic|<specs.json>|<batch>|<outerTimeoutSeconds>|<eval|noeval>
#   bench|<specs.json>|<batch>|gpu|<eval|noeval>
# Lines are consumed in order; a consumed line is appended to <queue>.done. Edit the queue file between batches to
# add work. Stop after the current batch: New-Item <ops>\STOP_CHAIN. The runner checkout is NOT moved by this script.
param([Parameter(Mandatory = $true)][string]$Queue,
      [string]$Repo = 'E:\VS Code Projects\CSC2108Project\ar-fg3-run', [string]$Study = 'E:\CSC2108Local\fg3-study',
      [string]$LedgerProfile = 'fg3')
$ErrorActionPreference = 'Continue'
$ops = Join-Path $Study 'ops-logs'
$clog = Join-Path $ops 'chains.log'
$py = 'E:\CSC2108Local\.venv\Scripts\python.exe'
$ollamaExe = 'E:\CSC2108Local\vendor\ollama-0.40.19\ollama.exe'
function CLog($m) { "$((Get-Date).ToString('s')) [chain pid=$PID] $m" | Add-Content -Encoding utf8 $clog }
function Ensure-Ollama {
    try { $v = (Invoke-RestMethod 'http://127.0.0.1:11435/api/version' -TimeoutSec 15).version; if ($v -eq '0.40.19') { return $true } ; CLog "unexpected ollama version $v"; return $false }
    catch {
        CLog 'project Ollama down; restarting vendored 0.40.19'
        $cl = "cmd.exe /c `"set OLLAMA_MODELS=E:\OllamaModels&& set OLLAMA_HOST=127.0.0.1:11435&& set TEMP=E:\CSC2108Local\tmp&& set TMP=E:\CSC2108Local\tmp&& `"$ollamaExe`" serve >> $ops\ollama-serve.stdout.log 2>> $ops\ollama-serve.stderr.log`""
        & 'E:\CSC2108Local\ops\detach.ps1' $cl | Out-Null
        Start-Sleep 20
        try { $v = (Invoke-RestMethod 'http://127.0.0.1:11435/api/version' -TimeoutSec 15).version; return ($v -eq '0.40.19') } catch { return $false }
    }
}
$head = (git -C $Repo rev-parse HEAD).Trim()
CLog "chain start queue=$Queue repo=$Repo head=$head profile=$LedgerProfile"
while ($true) {
    if (Test-Path (Join-Path $ops 'STOP_CHAIN')) { CLog 'STOP_CHAIN present; exiting'; break }
    $lines = @(Get-Content $Queue -ErrorAction SilentlyContinue | Where-Object { $_.Trim() -and -not $_.StartsWith('#') })
    if ($lines.Count -eq 0) { CLog 'queue empty; exiting'; break }
    $line = $lines[0]
    $rest = @(Get-Content $Queue | Where-Object { $_ -ne $line })
    Set-Content -Encoding utf8 $Queue $rest
    Add-Content -Encoding utf8 "$Queue.done" "$((Get-Date).ToString('s')) $line"
    $p = $line.Split('|')
    $kind = $p[0]; $specs = $p[1]; $batch = $p[2]
    $nowHead = (git -C $Repo rev-parse HEAD).Trim()
    if ($nowHead -ne $head) { CLog "runner HEAD moved ($head -> $nowHead) mid-chain; refusing"; break }
    if (-not (Ensure-Ollama)) { CLog "ollama not healthy; stopping before $batch"; break }
    $marker = Join-Path $ops 'GPU_BATCH_ACTIVE'
    $waited = 0
    while ((Test-Path $marker) -and $waited -lt 10800) { if ($waited % 600 -eq 0) { CLog "waiting for $marker ($(Get-Content $marker))" }; Start-Sleep 30; $waited += 30 }
    if (Test-Path $marker) { CLog "marker still present after 3h before $batch; stopping"; break }
    if ($kind -eq 'classic') {
        $timeout = $p[3]; $ev = $p[4]
        "$batch pid=$PID $((Get-Date).ToString('s'))" | Set-Content -Encoding utf8 $marker
        $blog = Join-Path $ops "batch-$batch.log"
        CLog "start classic $batch ($specs, outer=$timeout, $ev) @ $head"
        try {
            Push-Location $Repo
            . "$Repo\local_baseline\env.ps1"
            $env:CSC2108_STUDY_ROOT = $Study; $env:CSC2108_LEDGER_PROFILE = $LedgerProfile
            $env:PYTHONIOENCODING = 'utf-8'; $env:PYTHONUTF8 = '1'
            & $py -m fg batch $specs --outer-timeout $timeout --stop (Join-Path $ops "STOP_$batch") 2>&1 | ForEach-Object { "$_" } | Out-File -Append -Encoding utf8 $blog
            CLog "batch $batch exit $LASTEXITCODE"
            if ($ev -eq 'eval') {
                & $py -m fg evaluate (Join-Path $Study "runs\$batch") 2>&1 | ForEach-Object { "$_" } | Out-File -Append -Encoding utf8 $blog
                CLog "evaluate $batch exit $LASTEXITCODE"
            } else { CLog "hidden evaluation of $batch SEALED (deferred)" }
            Pop-Location
        } finally { Remove-Item -Force $marker -ErrorAction SilentlyContinue }
        "$batch" | Set-Content -Encoding utf8 (Join-Path $ops "DONE_$batch")
    } elseif ($kind -eq 'bench') {
        $lane = $p[3]; $ev = $p[4]
        $args2 = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "$Repo\fg\ops\run_bench.ps1", '-Specs', $specs, '-Batch', $batch, '-LedgerProfile', $LedgerProfile, '-Lane', $lane, '-Repo', $Repo, '-Study', $Study)
        if ($ev -ne 'eval') { $args2 += '-NoEvaluate' }
        $args2 += '-Dev'  # FG3 dev/pilot batches only (strict preflight needs a benchmark freeze manifest otherwise)
        CLog "start bench $batch ($specs, lane=$lane, $ev) @ $head"
        & powershell.exe @args2
        CLog "bench $batch exit $LASTEXITCODE"
    } else { CLog "unknown line: $line" }
}
CLog 'chain exit'
