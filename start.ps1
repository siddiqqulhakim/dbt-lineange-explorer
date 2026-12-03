<#
.SYNOPSIS
  Menjalankan dbt Lineage Explorer (backend FastAPI + frontend Vite) di Windows.

.EXAMPLE
  .\start.ps1
  .\start.ps1 -BackendOnly
#>
param(
  [switch]$BackendOnly,
  [switch]$FrontendOnly,
  [switch]$SkipInstall
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$backend = Join-Path $root 'backend'
$web = Join-Path $root 'web'

function Write-Step($message) {
  Write-Host "==> $message" -ForegroundColor Cyan
}

function Ensure-BackendVenv {
  $venv = Join-Path $backend '.venv'
  $python = Join-Path $venv 'Scripts\python.exe'
  if (-not (Test-Path $python)) {
    Write-Step "Membuat virtual environment backend (.venv)"
    python -m venv $venv
  }
  if (-not $SkipInstall) {
    Write-Step "Memasang dependensi backend"
    & $python -m pip install --quiet --upgrade pip
    & $python -m pip install --quiet -r (Join-Path $backend 'requirements.txt')
  }
  return $python
}

function Ensure-FrontendDeps {
  if (-not (Test-Path (Join-Path $web 'node_modules'))) {
    Write-Step "Memasang dependensi frontend (npm install)"
    Push-Location $web
    npm install --no-audit --no-fund
    Pop-Location
  }
}

$python = Ensure-BackendVenv
if (-not $FrontendOnly) { Ensure-FrontendDeps }

$backendJob = $null
$frontendJob = $null

if (-not $FrontendOnly) {
  Write-Step "Menjalankan backend FastAPI di http://localhost:8000"
  $backendJob = Start-Process -FilePath $python `
    -ArgumentList '-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', '8000' `
    -WorkingDirectory $backend -PassThru -NoNewWindow
}

if (-not $BackendOnly) {
  Write-Step "Menjalankan frontend Vite di http://localhost:5173"
  $frontendJob = Start-Process -FilePath 'npm.cmd' `
    -ArgumentList 'run', 'dev' `
    -WorkingDirectory $web -PassThru -NoNewWindow
}

Write-Host ""
Write-Host "  dbt Lineage Explorer siap dipakai:" -ForegroundColor Green
Write-Host "    Frontend : http://localhost:5173"
Write-Host "    Backend  : http://localhost:8000  (dokumentasi: /docs)"
Write-Host "  Tekan Ctrl+C untuk menghentikan." -ForegroundColor Yellow
Write-Host ""

try {
  while ($true) {
    Start-Sleep -Seconds 2
    if ($backendJob -and $backendJob.HasExited) { Write-Host "Backend berhenti." -ForegroundColor Red; break }
    if ($frontendJob -and $frontendJob.HasExited) { Write-Host "Frontend berhenti." -ForegroundColor Red; break }
  }
}
finally {
  if ($backendJob -and -not $backendJob.HasExited) { Stop-Process -Id $backendJob.Id -Force }
  if ($frontendJob -and -not $frontendJob.HasExited) { Stop-Process -Id $frontendJob.Id -Force }
}
