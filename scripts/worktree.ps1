param([Parameter(Mandatory=$true)][ValidatePattern('^[a-z][a-z0-9-]{1,45}$')][string]$Task,[string]$Base='main')
$ErrorActionPreference='Stop'
Set-Location -LiteralPath (Split-Path $PSScriptRoot -Parent)
if($Base -notmatch '^[a-zA-Z0-9][a-zA-Z0-9/_-]*$'){throw 'Invalid base'}
$repo=Split-Path (git rev-parse --path-format=absolute --git-common-dir) -Parent
$target=Join-Path (Split-Path $repo -Parent) "OneThread-worktrees\$Task"
git worktree add -b "task/$Task" $target $Base
if($LASTEXITCODE){throw 'Worktree unavailable'}
Write-Output "Created $target. Run scripts/setup.ps1 there. Keep runtime private."
