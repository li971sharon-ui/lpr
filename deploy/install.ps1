$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
function Invoke-PlatewiseCommand {
    param([string]$Program, [string[]]$Arguments)
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Setup failed running $Program" }
}
Invoke-PlatewiseCommand 'py' @('-3.12','-m','venv','.venv')
$py = '.\.venv\Scripts\python.exe'
Invoke-PlatewiseCommand $py @('-m','pip','install','--only-binary=:all:','-r','requirements.txt')
New-Item -ItemType Directory -Force -Path '.venv\plate-models' | Out-Null
Copy-Item 'models\*' '.venv\plate-models'
Invoke-PlatewiseCommand $py @('-c', 'import vision,scripts_ocr,regional; [regional.session(k) for k in regional.DIGESTS]; [vision._model(k) for k in vision.DIGESTS]; scripts_ocr._model()')
Invoke-PlatewiseCommand $py @('-m','unittest','test_jobs','test_recovery','test_workflow')
Write-Output 'Ready. Start with deploy\start.cmd.'
