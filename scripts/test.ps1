param([string[]]$Module=@('discover','-v'))
$ErrorActionPreference='Stop'
Set-Location -LiteralPath (Split-Path $PSScriptRoot -Parent)
New-Item -ItemType Directory -Force -Path runtime,.work |Out-Null
$env:QIANXUN_DESKTOP=$null
$env:SHIWEN_TEST_DIR=(Resolve-Path .work).Path
$env:TEMP=$env:SHIWEN_TEST_DIR
$env:TMP=$env:TEMP
$env:ONETHREAD_TEST='1'
& '.venvs/python/Scripts/python.exe' -E -s -B -X utf8 -m unittest @Module
exit $LASTEXITCODE
