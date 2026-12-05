[CmdletBinding()]
param(
  [ValidateRange(1,65535)][int]$Port = 8787,
  [ValidateSet('lab','mock','worker','none')][string]$Upstream = 'lab',
  [switch]$NewToken,
  [switch]$TraceLifecycle,
  [string]$StateDirectory
)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Gateway-State.ps1') -StateDirectory $StateDirectory
$lock = Open-GatewayLock
try {
  $previous = Get-GatewayRecord
  if ($previous -and (Get-Process -Id $previous.pid -ErrorAction SilentlyContinue)) {
    throw 'A live PID is recorded. Run STOP-GATEWAY.ps1 or resolve the stale record before starting.'
  }

  $chosen = $null
  foreach ($candidate in $Port..([Math]::Min(65535, $Port + 30))) {
    $listener = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, $candidate)
    $listener.ExclusiveAddressUse = $true
    try {
      $listener.Start()
      $chosen = $candidate
      break
    } catch [Net.Sockets.SocketException] {
      if ($_.Exception.SocketErrorCode -notin @('AddressAlreadyInUse','AccessDenied')) { throw }
    } finally {
      $listener.Stop()
    }
  }
  if (!$chosen) { throw "No free loopback port starting at $Port." }
  if ($chosen -ne $Port) { Write-Host "Port $Port unavailable; using $chosen." }

  $python = Get-Command python,python3 -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
  if (!$python) { throw 'Python 3.11+ was not found on PATH.' }
  & $python.Source -c "import sys; sys.exit(sys.version_info < (3, 11))"
  if ($LASTEXITCODE -ne 0) { throw 'Could not run Python 3.11+.' }

  $tokenFile = Join-Path $stateDir 'gateway-token.txt'
  $adminFile = Join-Path $stateDir 'gateway-admin-token.txt'
  $outLog = Join-Path $stateDir 'gateway.out.log'
  $logFile = Join-Path $stateDir 'gateway.log'
  $traceFile = Join-Path $stateDir 'gateway-lifecycle.jsonl'
  $instance = [Guid]::NewGuid().ToString('N')
  $instanceDir = Join-Path $stateDir $instance
  $names = @('PYTHONPATH','GATEWAY_TOKEN','GATEWAY_ADMIN_TOKEN','GATEWAY_LOG_FILE','GATEWAY_INSTANCE_DIR','GATEWAY_TRACE_FILE')
  $saved = @{}
  foreach ($name in $names) { $saved[$name] = [Environment]::GetEnvironmentVariable($name,'Process') }
  try {
    $env:PYTHONPATH = Join-Path $root 'src'
    $env:GATEWAY_TOKEN = $null
    $env:GATEWAY_ADMIN_TOKEN = $null
    $env:GATEWAY_INSTANCE_DIR = $instanceDir
    $env:GATEWAY_LOG_FILE = $logFile
    # Lifecycle tracing stays off unless explicitly requested. When enabled,
    # the JSONL file is created inside the existing owner-only state directory.
    $env:GATEWAY_TRACE_FILE = if ($TraceLifecycle) { $traceFile } else { $null }
    & $python.Source (Join-Path $PSScriptRoot 'prepare-tokens.py') $tokenFile $adminFile ([int]$NewToken.IsPresent)
    if ($LASTEXITCODE -ne 0) { throw 'Could not prepare private token files. Check the preceding error.' }
    New-Item -ItemType Directory -Path $instanceDir | Out-Null
    $launch = @{
      FilePath = $python.Source
      ArgumentList = @('-X','utf8','-m','gateway','--host','127.0.0.1',
                       '--port',"$chosen",'--upstream',$Upstream,
                       '--token-file',('"' + $tokenFile + '"'),
                       '--admin-token-file',('"' + $adminFile + '"'))
      WorkingDirectory = $root
      PassThru = $true
      WindowStyle = 'Hidden'
      RedirectStandardOutput = $outLog
      RedirectStandardError = "$outLog.err"
    }
    $proc = Start-Process @launch

    $record = @{
      pid = $proc.Id
      started = $proc.StartTime.ToUniversalTime().Ticks.ToString()
      executable = $python.Source
      instance = $instance
      port = $chosen
    }
    $record | ConvertTo-Json -Compress | Set-Content -LiteralPath $pidFile -Encoding Ascii
    $ready = Join-Path $instanceDir 'ready'
    $timer = [Diagnostics.Stopwatch]::StartNew()
    while (!(Test-Path -LiteralPath $ready) -and !$proc.HasExited -and $timer.Elapsed.TotalSeconds -lt 10) {
      Start-Sleep -Milliseconds 100
    }
    if ($proc.HasExited -or !(Test-Path -LiteralPath $ready)) {
      if (!$proc.HasExited) { New-Item -ItemType File -Path (Join-Path $instanceDir 'stop') | Out-Null }
      throw "Gateway did not reach readiness. See $outLog.err and $logFile."
    }

    Set-Content -LiteralPath $portFile -Value $chosen -Encoding Ascii
    Write-Host "Upstream $Upstream (no actual Arena reasoning; ARENA_UPSTREAM_BLOCKED)"
    if ($Upstream -eq 'worker') { Write-Host 'Owned contract worker starts lazily on first inference. Verify worker_pid via authenticated /health.' }
    Write-Host "Gateway ready. Base URL http://127.0.0.1:$chosen"
    Write-Host "Client token file $tokenFile"
    Write-Host "Administrative token file $adminFile"
    Write-Host "Diagnostics $logFile"
    if ($TraceLifecycle) { Write-Host "Sanitized lifecycle trace $traceFile" }
  } finally {
    foreach ($name in $names) { [Environment]::SetEnvironmentVariable($name,$saved[$name],'Process') }
  }
} finally {
  $lock.Dispose()
}
