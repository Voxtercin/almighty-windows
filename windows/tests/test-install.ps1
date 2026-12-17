#Requires -Version 5.1
<#
The Windows counterpart of tests/test-install, for install.ps1. Run it in a
process of its own:

  powershell -NoProfile -ExecutionPolicy Bypass -File windows\tests\test-install.ps1

It runs install.ps1 from a clone of a temporary copy of the repo, with empty
Claude, uv and npm configurations, and checks that it installs the modules for
Windows and merges the settings with the options off. Then it publishes a commit,
pulls it and runs install.ps1 -Upgrade with the options on, and checks that the
clone updates, almighty's settings come back, and uv tools and npm tools are
upgraded. Then -NoMethod, and finally a module whose items fail. winget is a
stand-in that records its calls: the test never installs a system program.
#>
Set-StrictMode -Version 2.0
$ErrorActionPreference = 'Continue'

$repo = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$tmp = Join-Path ([IO.Path]::GetTempPath()) ('almighty-test-' + [IO.Path]::GetRandomFileName())
# The clone's path needs quoting, to check that install.ps1 quotes it.
$clone = Join-Path $tmp 'al mighty'
$Utf8 = New-Object System.Text.UTF8Encoding $false
[Console]::OutputEncoding = $Utf8

# A failed run keeps its temporary directory, to look into.
$script:Keep = $false
function Stop-Test([string]$Message) {
  [Console]::Error.WriteLine("FAIL: $Message")
  $script:Keep = $true
  exit 1
}

function Write-File([string]$Path, [string]$Text) {
  New-Item -ItemType Directory -Force -Path (Split-Path -Parent $Path) | Out-Null
  [IO.File]::WriteAllText($Path, $Text, $Utf8)
}

function Invoke-Git { $null | & git @args > $null 2>&1; if ($LASTEXITCODE) { Stop-Test "git $args failed" } }
function Save-Commit([string]$Dir, [string]$Message) {
  Invoke-Git -C $Dir -c user.name=test -c user.email=test@example.invalid commit -qam $Message
}

# jq runs its filter from a file: Windows PowerShell does not pass double quotes
# inside arguments to native commands intact.
function Get-Jq([string]$Filter, [string[]]$Inputs, [string[]]$Options = @()) {
  $file = Join-Path $tmp 'filter.jq'
  [IO.File]::WriteAllText($file, $Filter, $Utf8)
  $out = $null | & jq @Options -f $file @Inputs 2>$null
  if ($LASTEXITCODE -ne 0) { return $null }
  return (@($out) -join "`n")
}
function Test-Jq([string]$Filter, [string[]]$Inputs, [string[]]$Options = @()) {
  return ($null -ne (Get-Jq $Filter $Inputs (@('-e') + $Options)))
}

# Runs install.ps1 in a process of its own, as a user does, and returns its exit
# code; its output goes to the log.
function Invoke-Install([string]$Log, [string[]]$Options = @()) {
  $arguments = "-NoProfile -ExecutionPolicy Bypass -File `"$clone\install.ps1`" $($Options -join ' ')"
  $p = Start-Process powershell.exe -ArgumentList $arguments -NoNewWindow -Wait -PassThru `
    -RedirectStandardOutput "$Log.out" -RedirectStandardError "$Log.err"
  $text = (Get-Content -LiteralPath "$Log.out", "$Log.err" -Encoding UTF8) -join "`n"
  [IO.File]::WriteAllText($Log, $text, $Utf8)
  return $p.ExitCode
}
function Get-Log([string]$Log) { return @(Get-Content -LiteralPath $Log -Encoding UTF8) }
function Test-LogLine([string]$Log, [string]$Line) { return ((Get-Log $Log) -ccontains $Line) }

function Get-Plugins { return @((ConvertFrom-Json ((& claude plugin list --json) -join "`n")) | ForEach-Object { $_ }) }
function Test-Enabled([object[]]$Plugins, [string]$Id) {
  return [bool]@($Plugins | Where-Object { $_.id -ceq $Id -and $_.enabled -eq $true }).Count
}

# Each session hook prints a fixed JSON file; run its command as Claude Code
# does on Windows, in Git Bash.
$gitBash = Join-Path (Split-Path -Parent (Split-Path -Parent (Get-Command git).Source)) 'bin\bash.exe'
function Get-SessionHook([string]$Module) {
  $hooks = Get-ChildItem -LiteralPath (Join-Path $env:CLAUDE_CONFIG_DIR "plugins\cache\almighty\$Module") -Recurse -Filter hooks.json |
    Where-Object { $_.Directory.Name -eq 'hooks' } | Select-Object -First 1
  if (-not $hooks) { return '' }
  $command = (Get-Content -LiteralPath $hooks.FullName -Raw | ConvertFrom-Json).hooks.SessionStart[0].hooks[0].command
  Write-File (Join-Path $tmp 'hook.sh') $command
  $env:CLAUDE_PLUGIN_ROOT = $hooks.Directory.Parent.FullName
  $out = & $gitBash (Join-Path $tmp 'hook.sh')
  Remove-Item Env:\CLAUDE_PLUGIN_ROOT
  return ((@($out) -join "`n" | ConvertFrom-Json).hookSpecificOutput.additionalContext)
}

# The environment is restored at the end, in case this ran in a shell of the user's.
$envNames = 'HOME', 'USERPROFILE', 'CLAUDE_CONFIG_DIR', 'UV_TOOL_DIR', 'UV_TOOL_BIN_DIR', 'UV_CACHE_DIR',
  'UV_PYTHON_INSTALL_DIR', 'npm_config_prefix', 'GIT_CONFIG_GLOBAL', 'GIT_CONFIG_NOSYSTEM', 'Path',
  'CLAUDE_CODE_PLUGIN_GIT_TIMEOUT_MS', 'PYTHONIOENCODING', 'PYTHONUTF8'
$savedEnv = @{}
foreach ($name in $envNames) { $savedEnv[$name] = [Environment]::GetEnvironmentVariable($name, 'Process') }

try {
  # Git must not read the user's or the system's configuration.
  New-Item -ItemType Directory -Force -Path $tmp | Out-Null
  Write-File (Join-Path $tmp 'gitconfig') ''
  $env:GIT_CONFIG_GLOBAL = Join-Path $tmp 'gitconfig'
  $env:GIT_CONFIG_NOSYSTEM = '1'

  # "Published" copy of the repo, with the working tree's files, a module with
  # no lists and a module whose lists have a comment, a blank line and no
  # trailing newline.
  $origin = Join-Path $tmp 'origin'
  foreach ($file in (& git -C $repo -c core.quotePath=false ls-files --cached --others --exclude-standard)) {
    $src = Join-Path $repo $file
    if (Test-Path -LiteralPath $src -PathType Leaf) {
      $dst = Join-Path $origin $file
      New-Item -ItemType Directory -Force -Path (Split-Path -Parent $dst) | Out-Null
      Copy-Item -LiteralPath $src -Destination $dst
    }
  }
  Write-File "$origin\modules\empty\.claude-plugin\plugin.json" "{`"name`":`"empty`"}`n"
  Write-File "$origin\modules\edge\.claude-plugin\plugin.json" "{`"name`":`"edge`"}`n"
  # A uv-tools line may carry uv's options after the tool, whose spec may have
  # extras and a version.
  Write-File "$origin\modules\edge\uv-tools" "# comment`n`npycowsay[none]>=0.0.0.2 --python 3.12`npyfiglet"
  # winget stand-in's catalog: Present is installed through winget, ByName
  # outside it. NearName's name is a part of ByName's, CaseName's is ByName's in
  # other capitals: an exact search by name must find neither.
  Write-File "$origin\modules\edge\winget-packages" ("# comment`n`nAlmighty.Present`nAlmighty.ByName`n" +
    "Almighty.NearName`nAlmighty.CaseName`nAlmighty.Missing --scope user")
  # A small npm package, installed under the temporary prefix.
  Write-File "$origin\modules\edge\npm-tools-windows" "# comment`n`nms"
  # The real modules' winget lists install system programs: not here.
  Get-ChildItem -LiteralPath "$origin\modules" -Recurse -Filter winget-packages |
    Where-Object { $_.Directory.Name -ne 'edge' } | Remove-Item
  $marketplace = Get-Jq '.plugins += [{"name":"empty","source":"./modules/empty"}, {"name":"edge","source":"./modules/edge"}]' `
    "$origin\.claude-plugin\marketplace.json"
  Write-File "$origin\.claude-plugin\marketplace.json" "$marketplace`n"
  Add-Content -LiteralPath "$origin\windows\modules" -Value 'empty', 'edge' -Encoding UTF8
  Invoke-Git -C $origin init -q -b main
  Invoke-Git -C $origin add -A
  Save-Commit $origin 'initial'
  Invoke-Git clone -q $origin $clone

  # Keep uv's caches before the home moves, so nothing is downloaded again.
  $env:UV_CACHE_DIR = (& uv cache dir)
  $env:UV_PYTHON_INSTALL_DIR = (& uv python dir)
  $home2 = Join-Path $tmp 'home'
  New-Item -ItemType Directory -Force -Path $home2 | Out-Null
  $env:HOME = $home2
  $env:USERPROFILE = $home2
  $env:CLAUDE_CONFIG_DIR = Join-Path $tmp 'claude'
  $env:UV_TOOL_DIR = Join-Path $tmp 'uv-tools'
  $env:UV_TOOL_BIN_DIR = Join-Path $tmp 'bin'
  $env:npm_config_prefix = Join-Path $tmp 'npm'
  # The test clones the plugins' marketplaces into an empty configuration: on a
  # slow connection that takes longer than Claude Code's two minutes.
  $env:CLAUDE_CODE_PLUGIN_GIT_TIMEOUT_MS = '1200000'
  # As in a new terminal: Python's output in the system's code page. A shell such
  # as Claude Code's may set UTF-8, and hide a tool that fails without it.
  Remove-Item Env:\PYTHONIOENCODING, Env:\PYTHONUTF8 -ErrorAction SilentlyContinue
  # Some tools read config files from the working directory upwards, or write
  # caches beside it: start in the temporary directory, outside the repo and the
  # user's home.
  Push-Location -LiteralPath $tmp

  # The winget stand-in records every call and answers from a fixed catalog as
  # winget does: a search without --exact matches any part of a name, in any
  # capitals. It answers in Spanish unless asked for --output-locale en-US.
  Write-File "$tmp\shims\winget.ps1" @'
$log = Join-Path $PSScriptRoot '..\winget.log'
$state = Join-Path $PSScriptRoot '..\winget-installed.txt'
Add-Content -LiteralPath $log -Value ($args -join ' ') -Encoding UTF8
$a = @($args)
function Get-Option([string]$Name) {
  $i = [array]::IndexOf($script:a, $Name)
  if ($i -ge 0 -and $i + 1 -lt $script:a.Count) { return $script:a[$i + 1] }
  return $null
}
$catalog = @{ 'Almighty.Present' = 'Almighty Present'; 'Almighty.ByName' = 'Almighty By Name';
  'Almighty.NearName' = 'Almighty By Nam'; 'Almighty.CaseName' = 'almighty by name';
  'Almighty.Missing' = 'Almighty Missing'; 'Almighty.FailOne' = 'Almighty Fail One' }
$ids = @('Almighty.Present') + @(if (Test-Path -LiteralPath $state) { Get-Content -LiteralPath $state })
$names = @('Almighty By Name')
$exact = $a -ccontains '--exact'
$notFound = -1978335212
switch ($a[0]) {
  'list' {
    $id = Get-Option '--id'
    $name = Get-Option '--name'
    foreach ($i in $ids) {
      if ($id -and (($exact -and $i -ceq $id) -or (-not $exact -and $i -like "*$id*"))) { 'Listed.'; exit 0 }
    }
    foreach ($n in $names) {
      if ($name -and (($exact -and $n -ceq $name) -or
        (-not $exact -and $n.IndexOf($name, [StringComparison]::OrdinalIgnoreCase) -ge 0))) { 'Listed.'; exit 0 }
    }
    'No installed package found matching input criteria.'
    exit $notFound
  }
  'show' {
    $id = Get-Option '--id'
    if (-not $id -or -not $catalog.ContainsKey($id)) { 'No package found matching input criteria.'; exit $notFound }
    $found = if ((Get-Option '--output-locale') -eq 'en-US') { 'Found' } else { 'Encontrado' }
    "   - `r$found $($catalog[$id]) [$id]"
    'Version: 1.0'
    exit 0
  }
  'install' {
    $id = Get-Option '--id'
    if (-not $id -or -not $catalog.ContainsKey($id) -or $id -like 'Almighty.Fail*') { 'Installer failed.'; exit 1 }
    Add-Content -LiteralPath $state -Value $id
    'Successfully installed'
    exit 0
  }
}
exit 0
'@
  $env:Path = "$tmp\shims;$($env:npm_config_prefix);$($env:UV_TOOL_BIN_DIR);$($env:Path)"

  # The user may keep settings.json as a link into their dotfiles: install.ps1
  # must write through it and leave no temporary file behind. Without the right
  # to make links (Windows asks for an administrator or developer mode), the
  # file is a plain one. Either way it holds a permission rule and a denied MCP
  # server of the user's own, which install.ps1 must keep. Its file permissions
  # are not checked: Claude Code's own writes to it, when it adds a marketplace
  # or installs a plugin, do not keep them.
  $settings = Join-Path $env:CLAUDE_CONFIG_DIR 'settings.json'
  $dotfile = Join-Path $tmp 'dotfiles\settings.json'
  Write-File $dotfile '{"permissions":{"deny":["Read(./user-secret)"]},"deniedMcpServers":[{"serverName":"user-own"}]}'
  New-Item -ItemType Directory -Force -Path $env:CLAUDE_CONFIG_DIR | Out-Null
  $linked = $true
  try {
    New-Item -ItemType SymbolicLink -Path $settings -Target $dotfile -ErrorAction Stop | Out-Null
  } catch {
    $linked = $false
    Write-Host 'SKIP: no right to make symbolic links here, so settings.json is a plain file.'
    Move-Item -LiteralPath $dotfile -Destination $settings
    $dotfile = $settings
  }

  # A plugin with the same name from another marketplace is not the listed one.
  Write-File "$tmp\decoy\.claude-plugin\marketplace.json" '{"name":"decoy","owner":{"name":"test"},"plugins":[{"name":"exa","source":"./exa"}]}'
  Write-File "$tmp\decoy\exa\.claude-plugin\plugin.json" '{"name":"exa"}'
  $null | & claude plugin marketplace add "$tmp\decoy" > $null 2>&1
  if ($LASTEXITCODE) { Stop-Test 'could not add the decoy marketplace' }
  $null | & claude plugin install exa@decoy --scope user > $null 2>&1
  if ($LASTEXITCODE) { Stop-Test 'could not install the decoy plugin' }

  # The user's own playwright-cli config: install.ps1 adds outputDir and keeps the rest.
  $pwConfig = Join-Path $home2 '.playwright\cli.config.json'
  Write-File $pwConfig '{"browser":{"isolated":true}}'

  # First run, with the options off.
  $first = Join-Path $tmp 'first.log'
  if ((Invoke-Install $first) -ne 0) { Get-Log $first; Stop-Test 'the first run failed' }

  $plugins = Get-Plugins
  foreach ($id in 'method@almighty', 'exa@claude-plugins-official', 'web@almighty',
    'context7@claude-plugins-official', 'library@almighty', 'empty@almighty', 'edge@almighty',
    'browser@almighty', 'compute@almighty') {
    if (-not (Test-Enabled $plugins $id)) { Stop-Test "$id is not installed and enabled" }
  }
  # Modules that are not for Windows yet are left alone.
  foreach ($id in 'documents@almighty', 'data@almighty', 'document-skills@anthropic-agent-skills', 'data@knowledge-work-plugins') {
    if (@($plugins | Where-Object { $_.id -ceq $id }).Count) { Stop-Test "$id was installed, but is not for Windows" }
  }
  foreach ($skill in 'bmad', 'bmad-build') {
    if (-not (Test-Path -LiteralPath "$home2\.claude\skills\$skill\SKILL.md")) {
      Stop-Test "install.ps1 did not put the BMad Method's $skill skill in ~/.claude/skills"
    }
  }
  if (-not (Get-SessionHook method).Contains('bmad skill')) { Stop-Test "the method module's session hook does not point to the bmad skill" }
  if (-not (Get-SessionHook browser).Contains('playwright-cli skill')) {
    Stop-Test "the browser module's session hook does not point to the playwright-cli skill"
  }
  $compute = Get-SessionHook compute
  if (-not ($compute.Contains('load the matching skill first: kaggle-cli, modal') -and
    $compute.Contains('`.spawn()` from `modal run --detach`'))) {
    Stop-Test "the compute module's session hook does not point to the kaggle-cli and modal skills, or lacks its note"
  }
  if (-not (Test-Path -LiteralPath "$home2\.claude\skills\playwright-cli\SKILL.md")) { Stop-Test "install.ps1 did not copy playwright-cli's skill" }
  if (-not (Test-Jq '.outputDir == $d and .browser.isolated == true' $pwConfig @('--arg', 'd', "$home2\.cache\playwright-cli"))) {
    Stop-Test "install.ps1 did not set outputDir, or lost the user's playwright-cli settings"
  }
  $pwFirst = Get-Content -LiteralPath $pwConfig -Raw
  # The platforms' CLIs run (kaggle needs six), and their official skills are in place.
  $null | & "$env:UV_TOOL_BIN_DIR\kaggle.exe" --version > $null 2>&1
  if ($LASTEXITCODE) { Stop-Test 'the kaggle CLI does not run' }
  $null | & "$env:UV_TOOL_BIN_DIR\modal.exe" --version > $null 2>&1
  if ($LASTEXITCODE) { Stop-Test 'the modal CLI does not run' }
  foreach ($skill in 'kaggle-cli', 'modal') {
    $file = "$home2\.claude\skills\$skill\SKILL.md"
    if (-not (Test-Path -LiteralPath $file)) { Stop-Test "install.ps1 did not copy the $skill skill" }
    # A stale copy, for the next run to refresh from upstream.
    Add-Content -LiteralPath $file -Value 'Stale mark.'
  }
  $uvTools = @(& uv tool list)
  if (-not ($uvTools -match '^pyfiglet ')) { Stop-Test 'pyfiglet is not installed' }
  if (-not ($uvTools -match '^pycowsay ')) { Stop-Test 'a uv-tools line with options did not install its tool' }
  if (-not (Select-String -LiteralPath "$env:UV_TOOL_DIR\pycowsay\pyvenv.cfg" -Pattern '^version_info = 3\.12\.' -Quiet)) {
    Stop-Test 'the options of a uv-tools line did not reach uv'
  }
  if (-not (Test-Path -LiteralPath "$env:npm_config_prefix\node_modules\ms\package.json")) { Stop-Test 'the npm tool ms is not installed' }

  # winget: the missing packages are installed with the line's options, and
  # those found by id or by their exact name are not. A name search is always
  # exact, and the name is read in English.
  $calls = @(Get-Content -LiteralPath "$tmp\winget.log")
  $installs = @($calls | Where-Object { $_ -like 'install *' } | ForEach-Object { ($_ -split ' ')[2] })
  if (($installs -join ' ') -cne 'Almighty.NearName Almighty.CaseName Almighty.Missing') {
    Stop-Test "winget installed '$($installs -join ' ')', not exactly the packages it could not find"
  }
  if (-not @($calls | Where-Object { $_ -like 'install --id Almighty.Missing *' -and $_ -like '* --scope user' }).Count) {
    Stop-Test 'the options of a winget-packages line did not reach winget'
  }
  if (@($calls | Where-Object { $_ -like 'list *--name*' -and $_ -cnotlike '* --exact*' }).Count) {
    Stop-Test 'winget was searched by name without --exact'
  }
  if (@($calls | Where-Object { $_ -like 'show *' -and $_ -cnotlike '*--output-locale en-US*' }).Count) {
    Stop-Test "winget show was not asked for English, so the package's name could not be read on another system language"
  }

  # The options are off: no bypass mode, the claude.ai connectors stay, and so
  # do the synced Office skills, since documents is not for Windows yet.
  $almighty = "$repo\claude\settings.json"
  if (-not (Test-Jq ('(has("disableClaudeAiConnectors") | not) and (.permissions | has("defaultMode") | not)' +
    ' and (has("skipDangerousModePermissionPrompt") | not) and (has("env") | not)' +
    ' and .skillOverrides == {"anthropic-skills:docs": "off", "anthropic-skills:deep-research": "off"}') $settings)) {
    Stop-Test "settings.json does not leave out what the options leave out: $(Get-Content -LiteralPath $settings -Raw)"
  }
  # jq's * replaces arrays: almighty's permission rules and denied MCP servers
  # must be appended to the user's, not replace them.
  if (-not (Test-Jq ('.[0].permissions.deny == ["Read(./user-secret)"] + .[1].permissions.deny' +
    ' and .[0].deniedMcpServers == [{serverName: "user-own"}] + .[1].deniedMcpServers') @($settings, $almighty) @('-s'))) {
    Stop-Test "install.ps1 did not append almighty's rules and denied servers to the user's: $(Get-Content -LiteralPath $settings -Raw)"
  }
  if ($linked) {
    if ((Get-Item -LiteralPath $settings -Force).LinkType -ne 'SymbolicLink') { Stop-Test 'install.ps1 replaced the settings.json link with a file' }
    if (-not (Test-Jq '.deniedMcpServers | length > 1' $dotfile)) { Stop-Test 'install.ps1 did not write through the settings.json link' }
  }
  # -like, not -Filter: there, Windows' ? also matches no character at all.
  if (Get-ChildItem -LiteralPath (Split-Path $settings), (Split-Path $dotfile) -Force | Where-Object { $_.Name -like 'settings.json?*' }) {
    Stop-Test 'install.ps1 left a temporary settings file'
  }
  $marketplaces = @((ConvertFrom-Json ((& claude plugin marketplace list --json) -join "`n")) | ForEach-Object { $_ })
  $ours = @($marketplaces | Where-Object { $_.name -eq 'almighty' })
  if (-not @($ours | ForEach-Object { $_.PSObject.Properties.Value } | Where-Object {
      $_ -is [string] -and $_.TrimEnd('\') -eq $clone }).Count) {
    Stop-Test "the almighty marketplace does not point to $clone"
  }

  # Publish a change, pull it, and run again with -Upgrade and both options on.
  # The user changes a value almighty owns and adds one of their own: the run
  # must restore almighty's value and keep the user's. The rename below also
  # swaps the module's entry in enabledPlugins.
  $expected = Get-Jq ('. + {theme: "dark"} | del(.enabledPlugins["empty@almighty"]) | .enabledPlugins["blank@almighty"] = true' +
    ' | .permissions.defaultMode = "bypassPermissions" | .skipDangerousModePermissionPrompt = true' +
    ' | .disableClaudeAiConnectors = true | .skillOverrides["anthropic-skills:google-workspace"] = "off"') $settings @('-S')
  $changed = Get-Jq '. + {theme: "dark"} | .skillOverrides["anthropic-skills:docs"] = "on"' $settings
  [IO.File]::WriteAllText((Resolve-Path -LiteralPath $dotfile).Path, "$changed`n", $Utf8)
  Add-Content -LiteralPath "$origin\modules\web\skills\web\SKILL.md" -Value 'Update mark.'
  # The published change also renames a module: the old one must be uninstalled.
  Invoke-Git -C $origin mv modules/empty modules/blank
  Write-File "$origin\modules\blank\.claude-plugin\plugin.json" "{`"name`":`"blank`"}`n"
  $marketplace = Get-Jq '(.plugins[] | select(.name == "empty")) |= {name: "blank", source: "./modules/blank"}' `
    "$origin\.claude-plugin\marketplace.json"
  Write-File "$origin\.claude-plugin\marketplace.json" "$marketplace`n"
  Write-File "$origin\windows\modules" ((((Get-Content -LiteralPath "$origin\windows\modules") -replace '^empty$', 'blank') -join "`n") + "`n")
  Save-Commit $origin 'publish a change'
  Invoke-Git -C $clone pull -q --ff-only
  # -Upgrade upgrades uv tools and npm tools: older versions are put in place
  # behind uv's and npm's backs.
  # Each is checked to be in place, or the upgrade checks below could not fail.
  $null | & uv pip install -q --python "$env:UV_TOOL_DIR\pycowsay\Scripts\python.exe" pycowsay==0.0.0.1 > $null 2>&1
  $version = @(& uv tool list) | Where-Object { $_ -match '^pycowsay ' } | ForEach-Object { ($_ -split ' ')[1] }
  if ($version -ne 'v0.0.0.1') { Stop-Test "could not put pycowsay 0.0.0.1 in place: uv lists $version" }
  $null | & npm.cmd install -s --global ms@2.0.0 > $null 2>&1
  if (-not (Test-Jq '.version == "2.0.0"' "$env:npm_config_prefix\node_modules\ms\package.json")) { Stop-Test 'could not put ms 2.0.0 in place' }
  $second = Join-Path $tmp 'second.log'
  if ((Invoke-Install $second @('-Upgrade', '-Bypass', '-DisableClaudeAiConnectors')) -ne 0) {
    Get-Log $second; Stop-Test 'the run with -Upgrade failed'
  }
  $version = @(& uv tool list) | Where-Object { $_ -match '^pycowsay ' } | ForEach-Object { ($_ -split ' ')[1] }
  if (-not $version -or $version -eq 'v0.0.0.1') { Stop-Test '-Upgrade did not upgrade a uv tool' }
  if (Test-Jq '.version == "2.0.0"' "$env:npm_config_prefix\node_modules\ms\package.json") { Stop-Test '-Upgrade did not upgrade an npm tool' }
  if ((& git -C $clone rev-parse HEAD) -ne (& git -C $origin rev-parse HEAD)) { Stop-Test 'the clone does not have the published commit' }
  $plugins = Get-Plugins
  if (-not (Test-Enabled $plugins 'blank@almighty')) { Stop-Test 'the renamed module blank@almighty is not installed and enabled' }
  if (@($plugins | Where-Object { $_.id -ceq 'empty@almighty' }).Count) { Stop-Test 'the module removed from the repo, empty@almighty, is still installed' }
  foreach ($line in 'web: already installed.', 'exa: already installed.', 'pyfiglet: already installed.',
    'context7: already installed.', 'library: already installed.', 'method: already installed.',
    'browser: already installed.', 'compute: already installed.', 'playwright-cli config: already set.',
    'kaggle --with six --python 3.13: already installed.', 'modal --python 3.13: already installed.',
    '@playwright/cli: already installed.', 'ms: already installed.', 'Almighty.Present: already installed.',
    'Almighty.ByName: already installed.', 'Almighty.Missing --scope user: already installed.',
    'pycowsay[none]>=0.0.0.2 --python 3.12: already installed.', 'BMad Method: already installed.',
    'kaggle-cli skill: copied.', 'modal skill: copied.') {
    if (-not (Test-LogLine $second $line)) { Get-Log $second; Stop-Test "the run with -Upgrade does not say '$line'" }
  }
  # Only the edge module lists pyfiglet and Almighty.Missing, as the last lines of their lists.
  if (@(Get-Log $second | Where-Object { $_ -ceq 'pyfiglet: already installed.' }).Count -ne 1) {
    Stop-Test 'the last line of a list without a trailing newline is ignored'
  }
  if ((Get-Content -LiteralPath $pwConfig -Raw) -cne $pwFirst) { Stop-Test 'the run with -Upgrade rewrote the playwright-cli config' }
  foreach ($skill in 'kaggle-cli', 'modal') {
    if (Select-String -LiteralPath "$home2\.claude\skills\$skill\SKILL.md" -Pattern 'Stale mark.' -SimpleMatch -Quiet) {
      Stop-Test "the run with -Upgrade did not refresh the $skill skill"
    }
  }
  $actual = Get-Jq '.' $settings @('-S')
  if ($actual -cne $expected) {
    Stop-Test "the run did not restore almighty's settings, apply the options and keep the user's:`n$actual`nexpected:`n$expected"
  }

  # -NoMethod leaves the method module out, and uninstalls its plugin.
  $third = Join-Path $tmp 'third.log'
  if ((Invoke-Install $third @('-NoMethod')) -ne 0) { Get-Log $third; Stop-Test 'the run with -NoMethod failed' }
  if (@(Get-Plugins | Where-Object { $_.id -ceq 'method@almighty' }).Count) { Stop-Test '-NoMethod did not uninstall method@almighty' }
  if (-not (Test-LogLine $third 'No method module: skipped.')) { Stop-Test '-NoMethod did not skip the BMad Method' }

  # One item that fails to install must not stop the rest: install.ps1 reports
  # it at the end and exits non-zero. A name in windows/modules that is not a
  # module is reported too.
  Write-File "$origin\modules\broken\.claude-plugin\plugin.json" "{`"name`":`"broken`"}`n"
  Write-File "$origin\modules\broken\uv-tools" "almighty-no-such-tool-xyz`n"
  Write-File "$origin\modules\broken\winget-packages" "Almighty.FailOne`n"
  $marketplace = Get-Jq '.plugins += [{"name":"broken","source":"./modules/broken"}]' "$origin\.claude-plugin\marketplace.json"
  Write-File "$origin\.claude-plugin\marketplace.json" "$marketplace`n"
  Add-Content -LiteralPath "$origin\windows\modules" -Value 'broken', 'ghost' -Encoding UTF8
  Invoke-Git -C $origin add -A
  Save-Commit $origin 'add a module whose items do not exist'
  Invoke-Git -C $clone pull -q --ff-only
  # Kaggle's repo cannot be reached: install.ps1 reports its skill and keeps the copy in place.
  Invoke-Git -C "$home2\.cache\almighty\kaggle-cli" remote set-url origin "$tmp\no-such-repo"
  $broken = Join-Path $tmp 'broken.log'
  if ((Invoke-Install $broken) -eq 0) { Get-Log $broken; Stop-Test 'a failed item did not fail the run' }
  $failedLine = @(Get-Log $broken | Where-Object { $_ -like 'Failed: *' })
  foreach ($item in 'kaggle-cli skill', 'almighty-no-such-tool-xyz', 'Almighty.FailOne', 'ghost (not a module)') {
    if (-not @($failedLine | Where-Object { $_.Contains($item) }).Count) { Get-Log $broken; Stop-Test "the failed item '$item' was not reported" }
  }
  if (-not (Test-Path -LiteralPath "$home2\.claude\skills\kaggle-cli\SKILL.md")) { Stop-Test 'a failed refresh removed the kaggle-cli skill' }
  foreach ($line in 'modal skill: copied.', 'web: already installed.', 'BMad Method: already installed.') {
    if (-not (Test-LogLine $broken $line)) { Get-Log $broken; Stop-Test "a failed item stopped what comes after it: no '$line'" }
  }

  Write-Host 'OK'
} finally {
  Pop-Location -ErrorAction SilentlyContinue
  foreach ($name in $envNames) { [Environment]::SetEnvironmentVariable($name, $savedEnv[$name], 'Process') }
  if ($script:Keep) {
    [Console]::Error.WriteLine("Kept $tmp")
  } else {
    Remove-Item -LiteralPath $tmp -Recurse -Force -ErrorAction SilentlyContinue
  }
}
