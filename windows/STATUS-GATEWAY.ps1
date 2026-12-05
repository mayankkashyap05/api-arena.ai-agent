[CmdletBinding()]
param([string]$StateDirectory)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Gateway-State.ps1') -StateDirectory $StateDirectory

Write-Host "State directory: $stateDir"
$record = Get-GatewayRecord
if (!$record) {
  Write-Host 'Status: STOPPED (no recorded PID)'
  exit 1
}

$process = Get-Process -Id $record.pid -ErrorAction SilentlyContinue
if (!$process) {
  Write-Host "Status: STALE (recorded PID $($record.pid) is not running)"
  exit 1
}

$verified = ($record.instance -cmatch '^[0-9a-f]{32}$' -and
             $record.started -eq $process.StartTime.ToUniversalTime().Ticks.ToString() -and
             $process.Path -and $record.executable -eq $process.Path)
if (!$verified) {
  Write-Host "Status: IDENTITY_MISMATCH (PID $($record.pid) does not match recorded gateway process)"
  exit 1
}

$port = if (Test-Path -LiteralPath $portFile) { (Get-Content -LiteralPath $portFile -Raw).Trim() } else { [string]$record.port }
$base = "http://127.0.0.1:$port"
$tokenFile = Join-Path $stateDir 'gateway-token.txt'
$headers = @{}
if (Test-Path -LiteralPath $tokenFile) {
  $token = (Get-Content -LiteralPath $tokenFile -Raw).Trim()
  if ($token) { $headers['Authorization'] = "Bearer $token" }
}

try {
  $health = Invoke-RestMethod -Uri "$base/health" -Headers $headers -TimeoutSec 5 -MaximumRedirection 0
} catch {
  Write-Host "Status: UNHEALTHY (PID $($record.pid) alive, health probe failed at $base/health)"
  exit 1
}

$upstreamName = if ($health.upstream -and $health.upstream.name) { $health.upstream.name } else { 'unknown' }
$arenaStatus = if ($health.arena_upstream) { $health.arena_upstream } else { 'ARENA_UPSTREAM_BLOCKED' }
Write-Host "Status: RUNNING"
Write-Host "PID: $($record.pid)"
Write-Host "Base URL: $base"
Write-Host "Upstream: $upstreamName (is_mock=$($health.is_mock); $arenaStatus)"
if ($health.upstream -and $null -ne $health.upstream.worker_pid) {
  Write-Host "Worker PID: $($health.upstream.worker_pid)"
}
Write-Host "Diagnostics log: $(Join-Path $stateDir 'gateway.log')"
$traceFile = Join-Path $stateDir 'gateway-lifecycle.jsonl'
if (Test-Path -LiteralPath $traceFile) {
  Write-Host "Lifecycle trace: $traceFile"
}
exit 0
