# Registers a Task Scheduler task that starts the watcher at logon and restarts it if it stops.
# Run once from the project folder in PowerShell:  .\scripts\install-autostart.ps1
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root ".venv\Scripts\pythonw.exe"
$config = Join-Path $root "config.toml"
$log = Join-Path $root "bambuwatch.log"
if (-not (Test-Path $python)) { throw "Missing $python. Create the venv and run: pip install -e . (see docs/bambu-watch-setup.md)" }
if (-not (Test-Path $config)) { throw "Missing $config. Copy config.example.toml to config.toml and fill it in." }

$action = New-ScheduledTaskAction -Execute $python -WorkingDirectory $root `
    -Argument "-m bambuwatch --config `"$config`" run --log-file `"$log`""
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$settings = New-ScheduledTaskSettingsSet -RestartCount 5 -RestartInterval (New-TimeSpan -Minutes 1) `
    -ExecutionTimeLimit ([TimeSpan]::Zero) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable
Register-ScheduledTask -TaskName "BambuWatch" -Action $action -Trigger $trigger -Settings $settings `
    -Description "Bambu X2D status watcher" -Force | Out-Null
Start-ScheduledTask -TaskName "BambuWatch"
Write-Host "BambuWatch registered and started. Logs: $log"
