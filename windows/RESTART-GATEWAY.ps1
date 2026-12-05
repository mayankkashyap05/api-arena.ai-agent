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

if (Get-GatewayRecord) {
  $stopArgs = @{}
  if ($StateDirectory) { $stopArgs['StateDirectory'] = $StateDirectory }
  & (Join-Path $PSScriptRoot 'STOP-GATEWAY.ps1') @stopArgs
}

$startArgs = @{
  Port = $Port
  Upstream = $Upstream
}
if ($NewToken) { $startArgs['NewToken'] = $true }
if ($TraceLifecycle) { $startArgs['TraceLifecycle'] = $true }
if ($StateDirectory) { $startArgs['StateDirectory'] = $StateDirectory }
& (Join-Path $PSScriptRoot 'START-GATEWAY.ps1') @startArgs
