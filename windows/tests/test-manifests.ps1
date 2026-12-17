#Requires -Version 5.1
<#
Structural checks for the Windows side, as tests/test-manifests does for the
whole repo. Run it in a process of its own:

  powershell -NoProfile -ExecutionPolicy Bypass -File windows\tests\test-manifests.ps1

It needs git, jq, claude and winget.
#>
Set-StrictMode -Version 2.0
$ErrorActionPreference = 'Continue'

$repo = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)

function Stop-Test([string]$Message) {
  [Console]::Error.WriteLine("FAIL: $Message")
  exit 1
}

# The repo's files, tracked or new, as git sees them.
$files = @(& git -C $repo -c core.quotePath=false ls-files --cached --others --exclude-standard |
  Where-Object { Test-Path -LiteralPath (Join-Path $repo $_) -PathType Leaf })

# Windows PowerShell reads a script without a byte order mark in the system's
# code page, so any byte above 127 would change meaning with the system's
# language: the scripts are plain ASCII, which also rules out a mark.
foreach ($file in ($files | Where-Object { $_ -like '*.ps1' })) {
  $bytes = [IO.File]::ReadAllBytes((Join-Path $repo $file))
  for ($i = 0; $i -lt $bytes.Length; $i++) {
    if ($bytes[$i] -gt 127) { Stop-Test "$file is not ASCII: byte $($bytes[$i]) at offset $i" }
  }
  $errors = $null
  [System.Management.Automation.Language.Parser]::ParseFile((Join-Path $repo $file), [ref]$null, [ref]$errors) | Out-Null
  if ($errors) { Stop-Test "$file does not parse: $($errors[0])" }
}

# install.ps1 merges the settings with the same filter as install.
$install = [IO.File]::ReadAllText((Join-Path $repo 'install')) -replace "`r`n", "`n"
if ($install -notmatch "(?s)merged=\`$\(jq -s '(.*?)' \\\n") { Stop-Test "no jq filter found in install" }
$filter = $Matches[1]
$copy = (([IO.File]::ReadAllText((Join-Path $repo 'windows\settings.jq')) -replace "`r`n", "`n") -split "`n" |
  Where-Object { -not $_.StartsWith('#') }) -join "`n"
if ($copy.Trim() -cne $filter.Trim()) { Stop-Test "windows/settings.jq is not the jq filter of install" }
# The options' filter runs on almighty's settings with every option on or off.
foreach ($value in 'true', 'false') {
  $null | & jq --arg bypass $value --arg connectors $value --arg documents $value `
    -f (Join-Path $repo 'windows\options.jq') (Join-Path $repo 'claude\settings.json') > $null 2>&1
  if ($LASTEXITCODE) { Stop-Test "windows/options.jq fails with every option $value" }
}

# Every module for Windows is a module listed in the marketplace, and lists only
# what install.ps1 reads.
$listed = @((Get-Content -LiteralPath (Join-Path $repo '.claude-plugin\marketplace.json') -Raw | ConvertFrom-Json).plugins |
  ForEach-Object { $_.source })
$modules = @(Get-Content -LiteralPath (Join-Path $repo 'windows\modules') | ForEach-Object { $_.Trim() } |
  Where-Object { $_ -and -not $_.StartsWith('#') })
foreach ($module in $modules) {
  $dir = Join-Path $repo "modules\$module"
  if (-not (Test-Path -LiteralPath (Join-Path $dir '.claude-plugin\plugin.json'))) { Stop-Test "windows/modules names $module, which is not a module" }
  if ($listed -notcontains "./modules/$module") { Stop-Test "the marketplace does not list modules/$module" }
  # npm-packages (Node libraries) is not read on Windows yet.
  if (Test-Path -LiteralPath (Join-Path $dir 'npm-packages')) { Stop-Test "$module has npm-packages, which install.ps1 does not read yet" }
}

# Lists are well formed: every winget package exists, under that exact id, and
# npm tools carry no version.
function Read-List([string]$Path) {
  return @(Get-Content -LiteralPath $Path | ForEach-Object { $_.Trim() } | Where-Object { $_ -and -not $_.StartsWith('#') })
}
foreach ($list in (Get-ChildItem -LiteralPath (Join-Path $repo 'modules') -Recurse -Filter winget-packages)) {
  foreach ($line in (Read-List $list.FullName)) {
    $id = @($line -split '\s+')[0]
    if ($id -notmatch '^[A-Za-z0-9][A-Za-z0-9.+_-]*$') { Stop-Test "$($list.FullName) has a line that is not <id> [options]: $line" }
    $null | & winget show --id $id --exact --accept-source-agreements --disable-interactivity > $null 2>&1
    if ($LASTEXITCODE) { Stop-Test "$($list.FullName) names $id, which winget does not have" }
  }
}
foreach ($list in (Get-ChildItem -LiteralPath (Join-Path $repo 'modules') -Recurse -Filter npm-tools-windows)) {
  foreach ($line in (Read-List $list.FullName)) {
    if ($line.Substring(1).Contains('@') -or $line -match '\s') { Stop-Test "$($list.FullName) names a tool with a version: $line" }
  }
}

$null | & claude plugin validate $repo > $null 2>&1
if ($LASTEXITCODE) { Stop-Test 'the marketplace does not validate' }

# Every relative link in the Windows docs resolves.
$docs = @($files | Where-Object { $_ -like 'windows/*.md' -or $_ -like 'docs/decisions/w*.md' })
foreach ($doc in $docs) {
  $text = [IO.File]::ReadAllText((Join-Path $repo $doc))
  foreach ($match in [regex]::Matches($text, '\]\(([^)#][^)]*)\)')) {
    $target = $match.Groups[1].Value
    if ($target -match '^[a-z]+:') { continue }
    $path = Join-Path (Split-Path -Parent (Join-Path $repo $doc)) ($target -split '#')[0]
    if (-not (Test-Path -LiteralPath $path)) { Stop-Test "$doc links $target, which does not exist" }
  }
}

Write-Host 'OK'
