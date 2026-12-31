param([switch]$Full,[switch]$NoMemory,[string]$Python='python')
$ErrorActionPreference='Stop'
Set-Location -LiteralPath (Split-Path $PSScriptRoot -Parent)
function Invoke-Checked([string]$File, [string[]]$Flags) {
    & $File @Flags
    if ($LASTEXITCODE) { throw "Failed to run $File ($LASTEXITCODE)" }
}
Invoke-Checked $Python @('-I','-c','import sys; assert sys.version_info[:2]==(3,12) and sys.platform==''win32'' and sys.maxsize>2**32, ''Windows x64 Python 3.12 required''')
Invoke-Checked 'node.exe' @('-e','if(process.versions.node.split(''.'')[0]!=24 || process.arch!=''x64'') process.exit(1)')
New-Item -ItemType Directory -Force -Path runtime,.work | Out-Null
$env:PIP_CONFIG_FILE='NUL'
$env:PYTHONNOUSERSITE='1'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD='1'
foreach ($name in @('python','memory')) {
    if ($NoMemory -and $name -eq 'memory') {continue}
    $exe=".venvs\$name\Scripts\python.exe"
    if (!(Test-Path $exe)) { Invoke-Checked $Python @('-I','-m','venv',".venvs\$name") }
    Invoke-Checked $exe @('-m','pip','--isolated','install','--disable-pip-version-check','--timeout','90','--index-url','https://pypi.org/simple','-r',"tools\components-$name.lock")
    Invoke-Checked $exe @('-m','pip','--isolated','check')
}
$env:npm_config_userconfig=Join-Path $PWD '.work\empty.npmrc'
Set-Content -LiteralPath $env:npm_config_userconfig -Value ''
Invoke-Checked 'npm.cmd' @('ci','--ignore-scripts','--no-fund','--no-audit','--prefix','connectors/cn-research/connectors')
Invoke-Checked 'npm.cmd' @('ci','--ignore-scripts','--no-fund','--no-audit','--prefix','vendor/dsh-search')
if ($Full) {Invoke-Checked '.venvs\python\Scripts\python.exe' @('-B','tools/fetch_models.py')}
