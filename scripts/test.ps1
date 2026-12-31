param([string[]]$Module=@('discover','-v'))
$ErrorActionPreference='Stop'
Set-Location -LiteralPath (Split-Path $PSScriptRoot -Parent)
New-Item -ItemType Directory -Force -Path runtime,.work |Out-Null
$env:QIANXUN_DESKTOP=$null
$env:SHIWEN_TEST_DIR=(Resolve-Path .work).Path
$env:TEMP=$env:SHIWEN_TEST_DIR
$env:TMP=$env:TEMP
$env:ONETHREAD_TEST='1'
$python='.venvs/python/Scripts/python.exe'
if ($env:GITHUB_ACTIONS -ne 'true') {
    & $python -E -s -B -X utf8 -m unittest @Module
    exit $LASTEXITCODE
}
# Never send arbitrary tracebacks, model replies or fixture bodies to public CI.
$report = & $python -E -s -B -X utf8 -m unittest @Module 2>&1
$result = $LASTEXITCODE
foreach ($entry in $report) {
    $line=$entry.ToString()
    if ($line -match '^(FAIL|ERROR): (test_\w{1,100}) \(((?:tests\.)?test_\w{1,80})\.') {
        $kind=$Matches[1]
        $name=$Matches[2]
        $file=$Matches[3].Replace('.','/')+'.py'
        if ((Test-Path -LiteralPath $file) -and (Select-String -SimpleMatch -Quiet -LiteralPath $file -Pattern "def $name(")) {
            Write-Output "::error file=$file,title=${kind}::$name failed in $file"
        }
    } elseif ($line -match '^(Ran \d+ tests in \d+(\.\d+)?s|OK|FAILED \([a-z=, 0-9]+\))$') {
        Write-Output $line
    } elseif ($line -match '^(AssertionError|TimeoutError|PermissionError|ImportError|ConnectionError|FileNotFoundError|RuntimeError|KeyError|ValueError|TypeError):') {
        Write-Output "Exception type $($Matches[1])"
    }
}
exit $result
