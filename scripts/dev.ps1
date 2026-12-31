param([ValidateRange(0,79)][int]$Slot=0,[switch]$Preview)
$ErrorActionPreference='Stop'
Set-Location -LiteralPath (Split-Path $PSScriptRoot -Parent)
if (!(Test-Path '.venvs/python/Scripts/python.exe')) {throw 'Run scripts/setup.ps1 first.'}
if (!$Slot) { $Slot=1+([Convert]::ToInt32((Get-FileHash -InputStream ([IO.MemoryStream]::new([Text.Encoding]::UTF8.GetBytes($PWD.Path)))).Hash.Substring(0,6),16)%79) }
$env:ONETHREAD_DEV_SLOT=$Slot
$env:QIANXUN_DESKTOP=$null
$env:PYTHONNOUSERSITE='1'
$env:PYTHONDONTWRITEBYTECODE='1'
$space=if($Preview){'preview'}else{'personal'}
& '.venvs/python/Scripts/python.exe' -E -s -X utf8 -B desktop.py "--space=$space"
exit $LASTEXITCODE
