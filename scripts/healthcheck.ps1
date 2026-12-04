# Health-check the gateway on Windows.
param([int]$Port = 8787, [string]$Token = $env:GATEWAY_TOKEN)
$base = "http://127.0.0.1:$Port"
if (-not $Token) { throw "Set GATEWAY_TOKEN or pass -Token" }
$h = Invoke-RestMethod -Uri "$base/health" -Method Get
Write-Host "health: ok=$($h.ok) upstream=$($h.upstream.adapter) is_mock=$($h.is_mock)"
$body = @{ model = "mock-claude-model"; max_tokens = 16; messages = @(@{ role = "user"; content = "ping" }) } | ConvertTo-Json -Depth 5
$r = Invoke-RestMethod -Uri "$base/v1/messages" -Method Post -Body $body -ContentType "application/json" -Headers @{ Authorization = "Bearer $Token" }
Write-Host "chat ok: $($r.content[0].text.Substring(0, [Math]::Min(40, $r.content[0].text.Length)))"
