# Optional diagnosis for a previous failed run of the same CI workflow and branch.
# GitHub-hosted runner only. Report tracked test identifiers, never raw log lines.
$ErrorActionPreference='Stop'
if ($env:GITHUB_ACTIONS -ne 'true' -or $env:GITHUB_EVENT_NAME -ne 'push') { exit 0 }
$repo=$env:GITHUB_REPOSITORY
$last=gh run list -R $repo -w ci.yml -b $env:GITHUB_REF_NAME --event push --status failure --limit 1 --json databaseId --jq '.[0].databaseId // empty' 2>$null
if ($LASTEXITCODE -or $last -notmatch '^\d+$') {exit 0}
$text = gh run view $last -R $repo --log-failed 2>$null
if ($LASTEXITCODE) {exit 0}
$ids = [Collections.Generic.HashSet[string]]::new()
foreach($line in $text) {
    if($line -match '\b(?:FAIL|ERROR): (test_\w{1,100}) \(((?:tests\.)?test_\w{1,80})\.') {
        $testName = $Matches[1]
        $file = $Matches[2].Replace('.','/')+'.py'
        if((Test-Path -LiteralPath $file) -and (Select-String -SimpleMatch -Quiet -LiteralPath $file -Pattern "def $testName(")) {
            [void]$ids.Add("$file $testName")
        }
    }
}
foreach($id in $ids) {
    Write-Output "::notice title=Previous failed test::Run $last - $id"
}
