$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
$python = '.\.venv\Scripts\python.exe'
& $python -m unittest test_recovery test_restoration test_regional test_intensive test_jobs test_workflow test_deployment -v
if ($LASTEXITCODE -ne 0) { throw 'Workstation tests failed.' }
if (Get-Command ffmpeg -ErrorAction SilentlyContinue) {
    & $python -m unittest test_media -v
    if ($LASTEXITCODE -ne 0) { throw 'Media format tests failed.' }
}
