param(
    [switch]$KeepRunning = $true,
    [string]$Scenario = 'normal'
)

& (Join-Path $PSScriptRoot 'start_demo.ps1') -KeepRunning:$KeepRunning -Scenario $Scenario
