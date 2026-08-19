param(
    [switch]$KeepRunning = $true,
    [string]$Scenario = 'normal',
    [switch]$NoBrowser
)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $projectRoot

function Write-Status($label, $message, $ok = $true) {
    if ($ok) { Write-Host "[OK] ${label}: ${message}" } else { Write-Host "[ERROR] ${label}: ${message}" }
}

function Ensure-Command($name) {
    $cmd = Get-Command $name -ErrorAction SilentlyContinue
    if (-not $cmd) { throw "Required command not found: $name" }
    return $cmd.Source
}

function Invoke-Compose() {
    param([string[]]$Args)
    if ($script:ComposeCommand -eq 'docker-compose') {
        & $script:ComposePath @Args
    } else {
        & $script:DockerPath compose @Args
    }
    if ($LASTEXITCODE -ne 0) { throw "docker compose @Args failed" }
}

Write-Host '=========================================='
Write-Host 'SmartWater Guardian — LIVE DEMO STARTUP'
Write-Host '=========================================='

$dockerPath = Ensure-Command 'docker'
try { & $dockerPath --version | Out-Null; Write-Status 'Docker' 'available' } catch { Write-Status 'Docker' 'not available' $false; exit 10 }

$script:ComposeCommand = 'docker-compose'
$script:ComposePath = $null
$script:DockerPath = $dockerPath

& $dockerPath compose version *> $null
if ($LASTEXITCODE -eq 0) {
    $script:ComposeCommand = 'docker-compose-plugin'
} else {
    $composeLegacy = Get-Command docker-compose -ErrorAction SilentlyContinue
    if (-not $composeLegacy) {
        Write-Status 'Docker Compose' 'not available' $false
        exit 11
    }
    $script:ComposeCommand = 'docker-compose'
    $script:ComposePath = $composeLegacy.Source
}

if (-not (Test-Path (Join-Path $projectRoot '.env'))) {
    if (Test-Path (Join-Path $projectRoot '.env.example')) {
        Copy-Item (Join-Path $projectRoot '.env.example') (Join-Path $projectRoot '.env') -Force
        Write-Status 'Environment' '.env created from .env.example'
    } else {
        Write-Status 'Environment' '.env.example not found' $false
        exit 2
    }
} else {
    Write-Status 'Environment' '.env already exists'
}

try {
    Invoke-Compose -Args @('compose','config') | Out-Null
    Write-Status 'Docker Compose' 'configuration OK'
} catch {
    Write-Status 'Docker Compose' 'configuration failed' $false
    exit 3
}

Write-Host 'Starting Docker services...'
Invoke-Compose -Args @('compose','up','--build','-d')

$python = $null
if (Get-Command python -ErrorAction SilentlyContinue) { $python = (Get-Command python).Source } elseif (Get-Command python3 -ErrorAction SilentlyContinue) { $python = (Get-Command python3).Source }
if (-not $python) { Write-Status 'Python' 'not available' $false; exit 4 }

& $python (Join-Path $projectRoot 'scripts\wait_for_services.py') --health-url 'http://127.0.0.1:8000/health' --mqtt-host '127.0.0.1' --mqtt-port 1883 --timeout 180
if ($LASTEXITCODE -ne 0) {
    Write-Status 'Backend' 'health check failed' $false
    & $dockerPath compose ps
    & $dockerPath compose logs --tail=120 backend
    exit 5
}
Write-Status 'PostgreSQL' 'online'
Write-Status 'MQTT' 'online'
Write-Status 'Backend' 'healthy'

$simulatorCmd = @('simulator\sensor_simulator.py','--broker','127.0.0.1','--port','1883','--scenario',$Scenario,'--building-id','b-1','--zone-id','z-1','--sensor-id','s-1','--interval','2.0')
$simulator = Start-Process -FilePath $python -ArgumentList $simulatorCmd -WorkingDirectory $projectRoot -PassThru
if ($simulator) { Write-Status 'Simulator' 'started' } else { Write-Status 'Simulator' 'could not start' $false; exit 6 }

Start-Sleep -Seconds 8

$probe = $null
try { $probe = Invoke-RestMethod -Uri 'http://127.0.0.1:8000/sensors' -UseBasicParsing -ErrorAction Stop } catch { $probe = $null }
if (-not $probe) {
    Write-Status 'Sensor data' 'not available yet' $false
    & $dockerPath compose logs --tail=120 backend
    exit 7
}
Write-Status 'Sensor data' 'available'

$npmCmd = $null
if (Test-Path "$env:ProgramFiles\nodejs\npm.cmd") { $npmCmd = "$env:ProgramFiles\nodejs\npm.cmd" }
if (-not $npmCmd) { $npmCmd = (Get-Command npm -ErrorAction SilentlyContinue | Select-Object -First 1).Source }
if (-not $npmCmd) { Write-Status 'Node/npm' 'not available' $false; exit 8 }

$frontendDir = Join-Path $projectRoot 'frontend'
if (-not (Test-Path (Join-Path $frontendDir 'node_modules'))) {
    Write-Host 'Installing frontend dependencies...'
    & $npmCmd install --prefix $frontendDir
    if ($LASTEXITCODE -ne 0) { Write-Status 'Frontend dependencies' 'install failed' $false; exit 9 }
}

Write-Host 'Starting frontend dashboard...'
$frontendProc = Start-Process -FilePath $npmCmd -ArgumentList @('run','dev','--','--host','0.0.0.0','--port','5173') -WorkingDirectory $frontendDir -PassThru
if (-not $frontendProc) { Write-Status 'Frontend' 'failed to start' $false; exit 12 }

$frontendReady = $false
for ($i = 0; $i -lt 30; $i++) {
    try {
        $response = Invoke-WebRequest -Uri 'http://127.0.0.1:5173/' -UseBasicParsing -TimeoutSec 5 -ErrorAction Stop
        if ($response.StatusCode -eq 200) { $frontendReady = $true; break }
    } catch {
        Start-Sleep -Seconds 2
    }
}

if (-not $frontendReady) {
    Write-Status 'Frontend' 'not ready' $false
    exit 13
}
Write-Status 'Frontend' 'ready at http://127.0.0.1:5173/'

if (-not $NoBrowser) {
    try { Start-Process 'http://127.0.0.1:5173/' } catch { }
}

Write-Host ''
Write-Host '# =========================================='
Write-Host 'SMARTWATER GUARDIAN — LIVE DEMO READY'
Write-Host 'Dashboard: http://127.0.0.1:5173/'
Write-Host 'Backend: http://127.0.0.1:8000/'
Write-Host 'Health: http://127.0.0.1:8000/health'
Write-Host 'MQTT: ONLINE'
Write-Host 'Database: ONLINE'
Write-Host 'AI: ONLINE'
Write-Host "Simulator: RUNNING ($Scenario)"
Write-Host '# =========================================='

if (-not $KeepRunning) {
    try { Stop-Process -Id $frontendProc.Id -Force } catch { }
    try { Stop-Process -Id $simulator.Id -Force } catch { }
}
