[CmdletBinding()]
param(
    [switch]$Live,
    [switch]$NoBrowser,
    [switch]$SkipInstall,
    [switch]$Smoke,
    [ValidateRange(1, 65535)][int]$Port = 8000,
    [string]$Python
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Push-Location -LiteralPath $root
$server = $null
$previous = @{}
foreach ($name in @('PYTHONUTF8', 'NUTRICAMPUS_ENABLE_LIVE', 'NUTRICAMPUS_AGENT_MODULE',
                    'NUTRICAMPUS_OPTIMIZER_MODULE', 'NUTRICAMPUS_CAMPUS_DB')) {
    $previous[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
}
try {
    if (-not $Python) {
        $conda = Join-Path $env:USERPROFILE 'anaconda3\python.exe'
        $Python = if (Test-Path -LiteralPath $conda) { $conda } else { 'python' }
    }
    $pythonExe = (Get-Command $Python -CommandType Application -ErrorAction Stop).Source
    & $pythonExe -c "import sys; raise SystemExit(sys.version_info < (3, 11))"
    if ($LASTEXITCODE -ne 0) { throw 'NutriCampus needs Python 3.11 or newer.' }

    $checkSolver = "import importlib.util; raise SystemExit(importlib.util.find_spec('ortools') is None)"
    & $pythonExe -c $checkSolver
    if ($LASTEXITCODE -ne 0 -and -not $SkipInstall) {
        & $pythonExe -m pip install --disable-pip-version-check --timeout 8 --retries 1 -r services/api/optimization/requirements.txt
    }
    & $pythonExe -c $checkSolver
    if ($LASTEXITCODE -ne 0) {
        Write-Warning 'OR-Tools is unavailable. The system will use enumeration.'
    }

    $env:PYTHONUTF8 = '1'
    $env:NUTRICAMPUS_ENABLE_LIVE = if ($Live) { '1' } else { '0' }
    $env:NUTRICAMPUS_AGENT_MODULE = 'agents'
    $env:NUTRICAMPUS_OPTIMIZER_MODULE = 'services.api.optimization'
    $importArgs = @('-m', 'services.api.campus_menu',
                    '--menu', 'services/api/campus_data/zjut-20261202.csv',
                    '--sources', 'services/api/campus_data/zjut-20261202-sources.csv')
    & $pythonExe @importArgs
    if ($LASTEXITCODE -ne 0) { throw 'Campus SQLite import failed.' }
    $statusCheck = "from pathlib import Path; from services.api import config; p=Path('.env'); p.is_file() and config.load_env(p); raise SystemExit(not config.text_model_configured())"
    if ($Live) {
        & $pythonExe -c $statusCheck
        if ($LASTEXITCODE -ne 0) {
            $env:NUTRICAMPUS_ENABLE_LIVE = '0'
            Write-Warning 'Live text configuration is incomplete. Starting in rule mode.'
        }
    }

    $output = Join-Path $root 'test-results\launcher'
    New-Item -ItemType Directory -Path $output -Force | Out-Null
    $log = Join-Path $output "server-$PID.log"
    $errors = Join-Path $output "server-$PID.stderr.log"
    $server = Start-Process -FilePath $pythonExe -ArgumentList @(
        '-m', 'services.api.server', '--port', "$Port", '--web-dir', 'apps/web', '--menu-mode', 'campus'
    ) -WorkingDirectory $root -WindowStyle Hidden -RedirectStandardOutput $log -RedirectStandardError $errors -PassThru
    $url = "http://127.0.0.1:$Port/"
    $deadline = [DateTime]::UtcNow.AddSeconds(15)
    $ready = $null
    do {
        if ($server.HasExited) { throw "Campus server stopped. See $errors" }
        try {
            $ready = Invoke-RestMethod -Uri ($url + 'api/status') -TimeoutSec 1
        } catch {
            Start-Sleep -Milliseconds 200
        }
    } until ($ready -or [DateTime]::UtcNow -ge $deadline)
    if (-not $ready -or $ready.menu_mode -ne 'campus') {
        throw "Campus server did not pass its startup check. See $errors"
    }

    $mode = if ($ready.model_configured) { 'live text' } else { 'rule' }
    Write-Host "Campus ($mode): $url"
    Write-Host "Logs: $log and $errors"
    if ($Smoke) {
        $menu = Invoke-RestMethod -Uri ($url + 'api/menu') -TimeoutSec 5
        $plan = Invoke-RestMethod -Uri ($url + 'api/plan') -Method Post -ContentType 'application/json' -Body '{"budget_fen":1500}' -TimeoutSec 15
        if ($menu.dishes.Count -ne 1197 -or $plan.status -ne 'ok') {
            throw 'Campus smoke failed to load 1197 dishes or produce a rule plan.'
        }
        Write-Host "Startup smoke passed: $($menu.dishes.Count) dishes, solver=$($plan.backend), mode=$($plan.mode)."
        return
    }
    if (-not $NoBrowser) { Start-Process $url }
    Wait-Process -Id $server.Id
} finally {
    if ($server -and -not $server.HasExited) {
        Stop-Process -Id $server.Id -ErrorAction SilentlyContinue
    }
    foreach ($name in $previous.Keys) {
        [Environment]::SetEnvironmentVariable($name, $previous[$name], 'Process')
    }
    Pop-Location
}
