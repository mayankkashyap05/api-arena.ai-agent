$ErrorActionPreference = 'Stop'
$repo = 'C:\Users\kashy\OneDrive\Documents\api-arena.ai-agent'
$state = Join-Path $env:LOCALAPPDATA 'ArenaGateway-Phase4G'

if (Test-Path -LiteralPath $state) {
    throw "Phase4G state path already exists; stopping to preserve any credentials there: $state"
}

New-Item -ItemType Directory -Path $state | Out-Null
$sid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$grant = '*{0}:(OI)(CI)F' -f $sid
& "$env:WINDIR\System32\icacls.exe" $state /inheritance:r /grant:r $grant /q
if ($LASTEXITCODE -ne 0) { throw 'Could not protect the Phase4G runtime directory.' }

$acl = Get-Acl -LiteralPath $state
$allowedSids = @(
    $acl.Access |
        Where-Object AccessControlType -eq 'Allow' |
        ForEach-Object { $_.IdentityReference.Translate([Security.Principal.SecurityIdentifier]).Value }
)
if (-not $acl.AreAccessRulesProtected -or $allowedSids.Count -ne 1 -or $allowedSids[0] -ne $sid) {
    throw 'Phase4G runtime directory ACL did not verify as current-user-only.'
}
Write-Host 'Phase4G runtime directory ACL verified.'

$start = Join-Path $repo 'windows\START-GATEWAY.ps1'
$smoke = Join-Path $repo 'windows\TEST-GATEWAY.ps1'

& powershell.exe -NoProfile -File $start `
    -Port 8787 -Upstream lab -TraceLifecycle -StateDirectory $state
if ($LASTEXITCODE -ne 0) { throw 'Gateway startup failed.' }

& powershell.exe -NoProfile -File $smoke -StateDirectory $state
if ($LASTEXITCODE -ne 0) { throw 'Gateway smoke test failed.' }
