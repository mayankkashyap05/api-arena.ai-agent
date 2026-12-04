<#
.SYNOPSIS
  Smoke-test the running gateway (core checks only; no external network).

.DESCRIPTION
  Reads state\gateway.port written by START-GATEWAY.ps1 (so a port fallback is
  honoured), then verifies: /health answers, mock identity is explicit, auth is
  enforced, an ordinary Messages request returns a mock reply, and admin routes
  reject the ordinary token.

  Exit code 0 = every check passed; 1 = at least one failure.
#>
[CmdletBinding()]
param([string]$StateDirectory)
$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot 'Gateway-State.ps1') -StateDirectory $StateDirectory
$TokenFile = Join-Path $StateDir "gateway-token.txt"

if (-not (Test-Path -LiteralPath $PidFile)) { throw "Gateway not running (no PID file in $StateDir). Run START-GATEWAY.ps1 first." }
if (-not (Test-Path -LiteralPath $PortFile)) { throw "No port file; re-run START-GATEWAY.ps1 so it can record the chosen port." }
if (-not (Test-Path -LiteralPath $TokenFile)) { throw "Token file missing: $TokenFile" }
$port = 0
$recordedPort = (Get-Content -LiteralPath $PortFile -Raw).Trim()
if ($recordedPort -notmatch '^[0-9]{1,5}$' -or
    ![int]::TryParse($recordedPort, [ref]$port) -or $port -lt 1 -or $port -gt 65535) {
  throw 'Invalid TCP port in gateway.port.'
}
$token = (Get-Content -LiteralPath $TokenFile -Raw).Trim()
$base  = "http://127.0.0.1:$port"

$passed = 0; $failed = 0
function Check([string]$Name, [scriptblock]$Test) {
  try {
    & $Test
    Write-Host "  PASS  $Name" -ForegroundColor Green
    $script:passed++
  } catch {
    Write-Host "  FAIL  $Name - $($_.Exception.Message)" -ForegroundColor Red
    $script:failed++
  }
}

Write-Host "Testing $base" -ForegroundColor Cyan

Check "health endpoint answers 200" {
  $h = Invoke-RestMethod -Uri "$base/health" -TimeoutSec 5 -MaximumRedirection 0
  if (-not $h.ok) { throw "ok=false" }
}
Check "mock identity is explicit" {
  $h = Invoke-RestMethod -Uri "$base/health" -TimeoutSec 5 -MaximumRedirection 0
  if (-not $h.is_mock) { throw "gateway does not identify as mock" }
  if ($h.upstream.is_real_model -ne $false) { throw "upstream claims to be a real model" }
}
Check "requests without a token are rejected (401)" {
  try {
    Invoke-WebRequest -UseBasicParsing -Uri "$base/v1/messages" -Method Post -Body '{}' `
      -ContentType 'application/json' -TimeoutSec 5 -MaximumRedirection 0 | Out-Null
    throw "unauthenticated request unexpectedly succeeded"
  } catch {
    if ($_.Exception.Response.StatusCode.value__ -ne 401) { throw }
  }
}
Check "ordinary Messages request returns identified mock text" {
  $body = @{ model = "lab-mock-claude"; max_tokens = 32;
             messages = @(@{ role = "user"; content = "hello" }) } | ConvertTo-Json -Depth 6
  $r = Invoke-RestMethod -Uri "$base/v1/messages" -Method Post -Body $body `
        -ContentType 'application/json' -Headers @{ Authorization = "Bearer $token" } -TimeoutSec 15 -MaximumRedirection 0
  $text = ($r.content | Where-Object { $_.type -eq "text" }).text
  if (-not $text) { throw "no text block returned" }
  if ($text -notmatch 'not Claude') { throw "mock banner missing" }
}
Check "streaming endpoint emits SSE then message_stop" {
  $body = @{ model = "lab-mock-claude"; max_tokens = 32; stream = $true;
             messages = @(@{ role = "user"; content = "stream please" }) } | ConvertTo-Json -Depth 6
  $req = [System.Net.HttpWebRequest]::Create("$base/v1/messages")
  $req.Proxy = $null
  $req.AllowAutoRedirect = $false
  $req.Timeout = 5000
  $req.ReadWriteTimeout = 15000
  $req.Method = "POST"
  $req.ContentType = "application/json"
  $req.Headers.Add("Authorization", "Bearer $token")
  $bytes = [System.Text.Encoding]::UTF8.GetBytes($body)
  $req.ContentLength = $bytes.Length
  $stream = $req.GetRequestStream(); $stream.Write($bytes, 0, $bytes.Length); $stream.Close()
  $resp = $req.GetResponse()
  $reader = New-Object System.IO.StreamReader($resp.GetResponseStream())
  $raw = $reader.ReadToEnd(); $reader.Close(); $resp.Close()
  if ($raw -notmatch 'message_start') { throw "no message_start event" }
  if ($raw -notmatch 'message_stop')  { throw "stream did not end with message_stop" }
}
Check "admin route requires the admin token (401 for user token)" {
  try {
    Invoke-WebRequest -UseBasicParsing -Uri "$base/v1/gateway/sessions/x/cancel" -Method Post -Body '{}' `
      -ContentType 'application/json' -Headers @{ Authorization = "Bearer $token" } -TimeoutSec 5 -MaximumRedirection 0 | Out-Null
    throw "user token reached an admin route"
  } catch {
    if ($_.Exception.Response.StatusCode.value__ -ne 401) { throw }
  }
}

Write-Host ""
Write-Host "  $passed passed, $failed failed"
if ($failed -gt 0) { exit 1 }
exit 0
