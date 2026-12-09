# Shared helpers for the FG3 benchmark ops scripts (dot-source). Windows PowerShell 5.1.
# Logs are written as UTF-8 without BOM through .NET (never `*>>`, which writes UTF-16 in 5.1); child output is
# redirected by cmd.exe, which copies Python's UTF-8 bytes unchanged.
$Fg3VendoredOllama = 'E:\CSC2108Local\vendor\ollama-0.40.19\ollama.exe'
$Fg3PinnedOllama = '0.40.19'
$Fg3Py = 'E:\CSC2108Local\.venv\Scripts\python.exe'
$Fg3Utf8 = New-Object System.Text.UTF8Encoding $false

function Write-Fg3Log([string]$Path, [string]$Message) {
    [System.IO.File]::AppendAllText($Path, "$((Get-Date).ToString('s')) $Message`r`n", $Fg3Utf8)
}

function Set-Fg3Text([string]$Path, [string]$Text) {
    [System.IO.File]::WriteAllText($Path, $Text, $Fg3Utf8)
}

# Run one command line through cmd.exe exactly as written (no PowerShell argument re-quoting); returns the exit code.
function Invoke-Fg3Cmd([string]$CommandLine, [string]$WorkingDirectory) {
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $env:ComSpec
    $psi.Arguments = '/d /s /c "' + $CommandLine + '"'
    $psi.UseShellExecute = $false
    $psi.CreateNoWindow = $true
    $psi.WorkingDirectory = $WorkingDirectory
    $p = [System.Diagnostics.Process]::Start($psi)
    $p.WaitForExit()
    return $p.ExitCode
}

function Get-Fg3OllamaVersion {
    try { return (Invoke-RestMethod 'http://127.0.0.1:11435/api/version' -TimeoutSec 10).version } catch { return $null }
}

# Path of the process listening on 127.0.0.1:11435 (or $null).
function Get-Fg3OllamaExe {
    $conn = Get-NetTCPConnection -LocalPort 11435 -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $conn) { return $null }
    try { return (Get-Process -Id $conn.OwningProcess -ErrorAction Stop).Path } catch { return $null }
}

# Start the project Ollama from the VENDORED 0.40.19 binary only (never the auto-updated shared install, never
# port 11434). Returns $true when 11435 answers the pinned version from the vendored executable.
function Start-Fg3ProjectOllama([string]$Repo, [string]$Ops, [string]$Log) {
    $v = Get-Fg3OllamaVersion
    if ($v) {
        $exe = Get-Fg3OllamaExe
        $ok = ($v -eq $Fg3PinnedOllama) -and $exe -and ((Resolve-Path $exe).Path -eq (Resolve-Path $Fg3VendoredOllama).Path)
        if (-not $ok) { Write-Fg3Log $Log "port 11435 serves version=$v exe=$exe (not the vendored $Fg3PinnedOllama): refusing; human needed" }
        return $ok
    }
    if (-not (Test-Path $Fg3VendoredOllama)) { Write-Fg3Log $Log "vendored Ollama missing at $Fg3VendoredOllama"; return $false }
    . "$Repo\local_baseline\env.ps1"   # OLLAMA_HOST=127.0.0.1:11435, OLLAMA_MODELS=E:\OllamaModels
    $env:OLLAMA_NOPRUNE = '1'
    $cmd = "cmd.exe /d /s /c `"`"$Fg3VendoredOllama`" serve >> `"$Ops\ollama-serve.stdout.log`" 2>> `"$Ops\ollama-serve.stderr.log`"`""
    $procId = & 'E:\CSC2108Local\ops\detach.ps1' $cmd 'E:\CSC2108Local'
    Write-Fg3Log $Log "started vendored Ollama (cmd pid $procId)"
    for ($i = 0; $i -lt 45; $i++) {
        Start-Sleep 2
        $v = Get-Fg3OllamaVersion
        if ($v) {
            Write-Fg3Log $Log "project Ollama answers version $v"
            return ($v -eq $Fg3PinnedOllama)
        }
    }
    Write-Fg3Log $Log 'project Ollama did not come up within 90 s'
    return $false
}

# $true when a GPU_BATCH_ACTIVE marker exists and its pid is alive.
function Test-Fg3GpuMarkerLive([string]$Marker) {
    if (-not (Test-Path $Marker)) { return $false }
    $text = [System.IO.File]::ReadAllText($Marker)
    if ($text -match 'pid=(\d+)') { return [bool](Get-Process -Id ([int]$Matches[1]) -ErrorAction SilentlyContinue) }
    return $true  # unknown format: treat as live (a human decides)
}
