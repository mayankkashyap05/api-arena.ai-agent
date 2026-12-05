$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
Set-Location $repo

$python = 'C:\Python313\python.exe'
if (-not (Test-Path -LiteralPath $python)) { throw "Python executable missing: $python" }
if (-not (Test-Path -LiteralPath '.venv\Scripts\python.exe')) {
    & $python -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Could not create project venv.' }
}
$py = (Resolve-Path '.venv\Scripts\python.exe').Path
& $py -m pip install -r requirements.txt 'mcp>=1,<3'
if ($LASTEXITCODE -ne 0) { throw 'Test dependency installation failed.' }

$work = Join-Path $env:TEMP ('api-arena-phase4g-' + [guid]::NewGuid().ToString('N'))
$api = Join-Path $work 'api-anything'
New-Item -ItemType Directory -Path $work | Out-Null
git clone --no-checkout https://github.com/goodnight000/api-anything.git $api
if ($LASTEXITCODE -ne 0) { throw 'API Anything clone failed.' }
git -C $api checkout --detach 0a2f1c362efb27bc5cc35dc770aff4bf464fbad7
if ($LASTEXITCODE -ne 0) { throw 'Pinned API Anything checkout failed.' }
Push-Location $api
try {
    npm ci --no-audit --no-fund
    if ($LASTEXITCODE -ne 0) { throw 'Pinned API Anything npm ci failed.' }
} finally {
    Pop-Location
}
if (-not (Test-Path (Join-Path $api 'dist\cli.js'))) {
    throw 'npm ci did not produce dist\cli.js.'
}
$env:API_ANYTHING_DIR = $api

$out = Join-Path $repo ('reports\tmp\phase4g-win-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $out -Force | Out-Null

& $py scripts/run-tests.py --groups A --repeat 2 --out (Join-Path $out 'A')
if ($LASTEXITCODE -ne 0) { throw 'Group A failed.' }
& $py scripts/ci-verify.py --report (Join-Path $out 'A\test-groups.json') --groups A --no-skips --min-tests A=169
if ($LASTEXITCODE -ne 0) { throw 'Group A evidence check failed.' }

& $py scripts/run-tests.py --groups BE --repeat 1 --out (Join-Path $out 'BE')
if ($LASTEXITCODE -ne 0) { throw 'Group B/E failed.' }
& $py scripts/ci-verify.py --report (Join-Path $out 'BE\test-groups.json') --groups BE --no-skips --min-tests B=9,E=1
if ($LASTEXITCODE -ne 0) { throw 'Group B/E evidence check failed.' }

& $py scripts/run-tests.py --groups C --repeat 1 --out (Join-Path $out 'C')
if ($LASTEXITCODE -ne 0) { throw 'Group C failed.' }
& $py scripts/ci-verify.py --report (Join-Path $out 'C\test-groups.json') --groups C --no-skips --min-tests C=8
if ($LASTEXITCODE -ne 0) { throw 'Group C evidence check failed.' }

New-Item -ItemType Directory -Path (Join-Path $out 'F') -Force | Out-Null
$env:PHASE4G_GROUP_F_REPORT = Join-Path $out 'F\group-f.json'
$fcode = @'
import json, os, sys, unittest
import tests.phase4a.windows_lifecycle as m
m.POWERSHELL = ["powershell.exe", "-NoProfile"]
suite = unittest.defaultTestLoader.loadTestsFromTestCase(m.WindowsLifecycle)
result = unittest.TextTestRunner(verbosity=2).run(suite)
report = {
    "status": "PASS" if result.wasSuccessful() and result.testsRun == 3 and not result.skipped else "FAIL",
    "tests": result.testsRun,
    "passed": result.testsRun - len(result.failures) - len(result.errors) - len(result.skipped),
    "failures": [str(t) for t, _ in result.failures],
    "errors": [str(t) for t, _ in result.errors],
    "skips": [{"test": str(t), "reason": reason} for t, reason in result.skipped],
    "powershell_invocation": ["powershell.exe", "-NoProfile"]
}
with open(os.environ["PHASE4G_GROUP_F_REPORT"], "w", encoding="utf-8") as f:
    json.dump(report, f, indent=2)
print(json.dumps(report, indent=2))
sys.exit(0 if report["status"] == "PASS" else 1)
'@
$fcode | & $py -
if ($LASTEXITCODE -ne 0) { throw 'Group F failed; inspect its JSON report.' }

Write-Host "Phase 4G test reports: $((Resolve-Path $out).Path)"
Write-Host "API Anything checkout: $api"
