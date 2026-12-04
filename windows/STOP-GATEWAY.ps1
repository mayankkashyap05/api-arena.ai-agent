[CmdletBinding()]
param([string]$StateDirectory)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Gateway-State.ps1') -StateDirectory $StateDirectory
$lock = Open-GatewayLock
try {
  $record = Get-GatewayRecord
  if (!$record) {
    Write-Host 'No recorded gateway process.'
    return
  }
  $process = Get-Process -Id $record.pid -ErrorAction SilentlyContinue
  if ($process) {
    if ($record.instance -cnotmatch '^[0-9a-f]{32}$' -or
        $record.started -ne $process.StartTime.ToUniversalTime().Ticks.ToString() -or
        !$process.Path -or $record.executable -ne $process.Path) {
      throw 'Recorded process identity could not be verified. Refusing to stop it.'
    }
    $instanceDir = Join-Path $stateDir $record.instance
    if (!(Test-Path -LiteralPath (Join-Path $instanceDir 'ready') -PathType Leaf)) {
      throw 'Instance readiness marker is missing. Refusing to stop an ambiguous process.'
    }
    New-Item -ItemType File -Force -Path (Join-Path $instanceDir 'stop') | Out-Null
    if (!$process.WaitForExit(10000)) {
      throw 'Gateway did not stop within 10 seconds. Process state was retained.'
    }
    foreach ($marker in @('ready','stop')) {
      Remove-Item -LiteralPath (Join-Path $instanceDir $marker) -ErrorAction SilentlyContinue
    }
    [IO.Directory]::Delete($instanceDir)
  }
  Remove-Item -LiteralPath $pidFile,$portFile -ErrorAction SilentlyContinue
  Write-Host 'Gateway stopped or recorded PID no longer exists.'
} finally {
  $lock.Dispose()
}
