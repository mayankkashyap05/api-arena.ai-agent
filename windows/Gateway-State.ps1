param([string]$StateDirectory)

$root = Split-Path $PSScriptRoot -Parent
$stateDir = if ($StateDirectory) {
  $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($StateDirectory)
} elseif (Test-Path -LiteralPath (Join-Path $root 'state')) {
  # Preserve legacy state/credentials; migration must be explicit, never rotate
  # credentials or strand a running process merely because software updated.
  Join-Path $root 'state'
} else {
  if (!$env:LOCALAPPDATA) { throw 'LOCALAPPDATA unavailable; pass an explicit protected -StateDirectory.' }
  Join-Path $env:LOCALAPPDATA 'ArenaGateway'
}
$pidFile = Join-Path $stateDir 'gateway.pid'
$portFile = Join-Path $stateDir 'gateway.port'

function Open-GatewayLock {
  New-Item -ItemType Directory -Force -Path $stateDir | Out-Null
  [IO.File]::Open((Join-Path $stateDir 'gateway.lock'), 'OpenOrCreate', 'ReadWrite', 'None')
}

function Get-GatewayRecord {
  if (!(Test-Path -LiteralPath $pidFile)) { return }
  $raw = (Get-Content -LiteralPath $pidFile -Raw).Trim()
  if ($raw -match '^[1-9][0-9]*$') { return @{ pid = [int]$raw } }
  $record = ConvertFrom-Json -InputObject $raw
  if ($record.pid -isnot [int] -and $record.pid -isnot [long]) {
    throw 'Malformed gateway process record. Refusing to act on it.'
  }
  if ($record.pid -le 0 -or $record.pid -gt [int]::MaxValue) {
    throw 'Invalid PID in gateway process record.'
  }
  return $record
}
