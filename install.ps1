#Requires -Version 5.1
<#
.SYNOPSIS
Configures Claude Code on this Windows machine from almighty.

.DESCRIPTION
The Windows counterpart of install, which stays as it is for Omarchy. It
installs the modules listed in windows/modules. Safe to run any number of
times: it installs what is missing and re-applies almighty's own settings.
How to run it under Windows' default execution policy: windows/README.md.

.PARAMETER Upgrade
Also upgrades the modules' uv tools (within the range each list line allows),
npm tools and the BMad Method (to the latest).

.PARAMETER Bypass
Applies almighty's bypass mode: Claude Code runs without permission prompts.

.PARAMETER NoMethod
Leaves out the method module (the BMad Method), and uninstalls its plugin if
it is installed.

.PARAMETER DisableClaudeAiConnectors
Turns off the claude.ai account's connectors in Claude Code, and the synced
google-workspace skill that needs them.
#>
[CmdletBinding()]
param(
  [switch]$Upgrade,
  [switch]$Bypass,
  [switch]$NoMethod,
  [switch]$DisableClaudeAiConnectors
)

Set-StrictMode -Version 2.0
# Native commands are checked by their exit codes, one by one. With 'Stop',
# Windows PowerShell would end the script whenever one writes to stderr.
$ErrorActionPreference = 'Continue'

$AlmightyPath = $PSScriptRoot
$ClaudeDir = if ($env:CLAUDE_CONFIG_DIR) { $env:CLAUDE_CONFIG_DIR } else { Join-Path $env:USERPROFILE '.claude' }
$ClaudeSettings = Join-Path $ClaudeDir 'settings.json'
# Skills that other installers copy go here, whatever CLAUDE_CONFIG_DIR says,
# as in install.
$UserSkills = Join-Path $env:USERPROFILE '.claude\skills'
$Utf8 = New-Object System.Text.UTF8Encoding $false
$WingetCommon = @('--accept-source-agreements', '--disable-interactivity')
# Items that failed to install; install.ps1 carries on and reports them at the end.
$script:Failed = New-Object System.Collections.Generic.List[string]
# The installed plugin ids, and npm's global prefix, once they are read.
$script:Installed = @()
$script:NpmPrefix = $null

# An error install.ps1 does not expect ends the run with a failure, as set -e
# does in install, rather than letting it stop quietly with success.
trap {
  [Console]::Error.WriteLine("install.ps1 stopped: $_")
  [Console]::Error.WriteLine($_.InvocationInfo.PositionMessage)
  exit 1
}

function Write-Step([string]$Text) { Write-Host ''; Write-Host "==> $Text" }

function Add-Failure([string]$Item) { $script:Failed.Add($Item) }

# Ends the run with a message, as set -e does in install.
function Stop-Install([string]$Message) {
  [Console]::Error.WriteLine($Message)
  exit 1
}

# A line of a native command's output. Windows PowerShell wraps each line the
# command writes to stderr in an error record, whose text, when the line is
# blank, is the record's type name: the line itself is its target.
function Format-Line($Line) {
  if ($Line -is [System.Management.Automation.ErrorRecord]) { return [string]$Line.TargetObject }
  return [string]$Line
}

# Runs a native command with empty input, as install's </dev/null, and returns
# whether it succeeded. It shows the command's output; with -Quiet, only if the
# command fails, to say why.
function Invoke-Tool {
  param([string]$Command, [string[]]$Arguments = @(), [switch]$Quiet)
  if (-not (Get-Command $Command -ErrorAction SilentlyContinue)) {
    Write-Host "${Command}: not found."
    return $false
  }
  if ($Quiet) {
    $output = @($null | & $Command @Arguments 2>&1 | ForEach-Object { Format-Line $_ })
    $ok = ($LASTEXITCODE -eq 0)
    if (-not $ok) { $output | ForEach-Object { Write-Host $_ } }
    return $ok
  }
  $null | & $Command @Arguments 2>&1 | ForEach-Object { Write-Host (Format-Line $_) }
  return ($LASTEXITCODE -eq 0)
}

# Runs a native command and returns its standard output as one string, or
# $null if it fails.
function Get-ToolOutput([string]$Command, [string[]]$Arguments = @()) {
  if (-not (Get-Command $Command -ErrorAction SilentlyContinue)) { return $null }
  $out = $null | & $Command @Arguments 2>$null
  if ($LASTEXITCODE -ne 0) { return $null }
  return (@($out) -join "`n")
}

# A property of an object read from JSON, or $null when it has none.
function Get-Field($Object, [string]$Name) {
  if ($null -eq $Object) { return $null }
  $property = $Object.PSObject.Properties[$Name]
  if ($property) { return $property.Value }
  return $null
}

# Adds the machine's and the user's PATH entries that this session lacks, such
# as those an installer has just added. The session's own entries keep their order.
function Update-Path {
  $have = @($env:Path -split ';' | Where-Object { $_ })
  $new = foreach ($scope in 'Machine', 'User') {
    [Environment]::GetEnvironmentVariable('Path', $scope) -split ';' |
      Where-Object { $_ -and $have -notcontains $_ }
  }
  if ($new) { $env:Path = (@($have) + @($new | Select-Object -Unique)) -join ';' }
}

# The items of a one-item-per-line list: blank lines and # comments are skipped.
function Read-List([string]$Path) {
  if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { return @() }
  return @(Get-Content -LiteralPath $Path -Encoding UTF8 |
    ForEach-Object { $_.Trim() } | Where-Object { $_ -and -not $_.StartsWith('#') })
}

# The file a path names, through any symbolic links, as readlink -f.
function Resolve-Link([string]$Path) {
  for ($i = 0; $i -lt 40; $i++) {
    $item = Get-Item -LiteralPath $Path -Force -ErrorAction SilentlyContinue
    if (-not $item -or $item.LinkType -ne 'SymbolicLink') { return $Path }
    $target = @($item.Target)[0]
    if (-not [IO.Path]::IsPathRooted($target)) { $target = Join-Path (Split-Path -Parent $Path) $target }
    $Path = [IO.Path]::GetFullPath($target)
  }
  return $Path
}

# For each item of a list, runs "<Check> <item>" and, if that fails,
# "<Install> <item>". With -Upgrade, an installed item also gets
# "<UpgradeItem> <item>", if one is given.
function Install-Each([string]$List, [string]$Check, [string]$Install, [string]$UpgradeItem = '') {
  foreach ($item in (Read-List $List)) {
    if (& $Check $item) {
      Write-Host "${item}: already installed."
      if ($Upgrade -and $UpgradeItem -and -not (& $UpgradeItem $item)) { Add-Failure "upgrade $item" }
    } elseif (-not (& $Install $item)) {
      Add-Failure $item
    }
  }
}

# A winget-packages line is "<id> [winget install options...]", separated by
# spaces (no quoting). A package counts as installed when winget lists its id,
# or else a program with the package's exact name: winget lists a program
# installed outside it (such as Chrome from its own installer) by name only.
function Test-Winget([string]$Line) {
  $id = @($Line -split '\s+')[0]
  $null | & winget list --id $id --exact @WingetCommon > $null 2>&1
  if ($LASTEXITCODE -eq 0) { return $true }
  # The package's name, from its "Found <name> [<id>]" line, in English
  # whatever the system's language.
  $shown = $null | & winget show --id $id --exact --output-locale en-US @WingetCommon 2>$null
  if ($LASTEXITCODE -ne 0) { return $false }
  $pattern = '^Found (.+) \[' + [regex]::Escape($id) + '\]$'
  $name = $null
  foreach ($line in @($shown)) {
    # Progress output ends in a carriage return: the line starts after the last one.
    $text = ([string]$line -split "`r")[-1].Trim()
    if ($text -cmatch $pattern) { $name = $Matches[1]; break }
  }
  if (-not $name) { return $false }
  # --exact: the whole name, in the same case, not a part of a longer one.
  $null | & winget list --name $name --exact @WingetCommon > $null 2>&1
  return ($LASTEXITCODE -eq 0)
}
function Install-Winget([string]$Line) {
  $words = @($Line -split '\s+')
  $arguments = @('install', '--id', $words[0], '--exact', '--silent', '--accept-package-agreements') +
    $WingetCommon + @($words | Select-Object -Skip 1)
  $ok = Invoke-Tool winget $arguments
  Update-Path
  return $ok
}

# A uv-tools line is "<tool spec> [uv tool install options...]", separated by
# spaces (no quoting); the tool is the spec without extras or version.
function Test-Uv([string]$Line) {
  $name = (@($Line -split '\s+')[0] -split '[^A-Za-z0-9._-]', 2)[0]
  $listed = @($null | & uv tool list 2>$null)
  return [bool]($listed | Where-Object { ([string]$_ -split '\s+')[0] -ceq $name })
}
function Install-Uv([string]$Line) { return (Invoke-Tool uv (@('tool', 'install') + @($Line -split '\s+'))) }
# To the newest version the list line allows; an edited line takes effect too.
function Update-Uv([string]$Line) { return (Invoke-Tool uv (@('tool', 'install', '--upgrade') + @($Line -split '\s+'))) }

# npm-tools-windows: command-line tools, installed with npm install --global
# into npm's own prefix, which Node's installer puts on the PATH.
function Test-NpmTool([string]$Package) {
  if (-not $script:NpmPrefix) { $script:NpmPrefix = Get-ToolOutput npm.cmd @('prefix', '--global') }
  if (-not $script:NpmPrefix) { return $false }
  return (Test-Path -LiteralPath (Join-Path $script:NpmPrefix "node_modules\$Package\package.json"))
}
function Install-NpmTool([string]$Package) {
  return ((Invoke-Tool npm.cmd @('install', '--global', $Package)) -and (Test-NpmTool $Package))
}
# To the latest version.
function Update-NpmTool([string]$Package) { return (Invoke-Tool npm.cmd @('update', '--global', $Package)) }

# The installed plugins, from claude plugin list.
function Get-Plugins {
  $json = Get-ToolOutput claude @('plugin', 'list', '--json')
  if ($null -eq $json) { Stop-Install 'claude plugin list failed.' }
  return @((ConvertFrom-Json $json) | ForEach-Object { $_ })
}

# Installs the plugins in a list: lines "<plugin> <marketplace owner/repo>".
function Install-Plugins([string]$List) {
  $items = Read-List $List
  if (-not $items) { return }
  $json = Get-ToolOutput claude @('plugin', 'marketplace', 'list', '--json')
  if ($null -eq $json) { Stop-Install 'claude plugin marketplace list failed.' }
  $marketplaces = @((ConvertFrom-Json $json) | ForEach-Object { $_ })
  foreach ($line in $items) {
    $plugin, $marketplace = @($line -split '\s+')
    $wanted = ([string]$marketplace).ToLowerInvariant()
    # Installed from that marketplace: a plugin of the same name from another
    # one does not count. A marketplace may have been added as owner/repo, in
    # other capitals, or by its GitHub URL.
    $names = foreach ($m in $marketplaces) {
      $repo = ([string](Get-Field $m 'repo')).ToLowerInvariant()
      $url = (([string](Get-Field $m 'url')).ToLowerInvariant() -replace '^(https://github\.com/|git@github\.com:)', '') -replace '\.git$', ''
      if ($repo -eq $wanted -or $url -eq $wanted) { $m.name }
    }
    if (@($names | Where-Object { $script:Installed -ccontains "$plugin@$_" }).Count) {
      Write-Host "${plugin}: already installed."
    } elseif (-not (Invoke-Tool claude @('plugin', 'install', $plugin, '--marketplace', $marketplace, '--scope', 'user'))) {
      Add-Failure $plugin
    }
  }
}

$savedEncoding = [Console]::OutputEncoding
$savedPythonEncoding = $env:PYTHONIOENCODING
$savedGitPrompt = $env:GIT_TERMINAL_PROMPT
try {
  # The tools' output, JSON included, is read as UTF-8.
  [Console]::OutputEncoding = $Utf8
  # Python tools (modal) write it in UTF-8 too: through a pipe they would use
  # the system's code page, and fail on characters it lacks, such as a check mark.
  $env:PYTHONIOENCODING = 'utf-8'
  # Tools that read config files from the working directory upwards: run from
  # a neutral one, whatever project the caller is in.
  Push-Location -LiteralPath ([IO.Path]::GetPathRoot($env:SystemRoot))

  Write-Step 'Requirements'
  # A program installed after this terminal opened is on the PATH in the
  # registry, not yet in this session.
  Update-Path
  # What install.ps1 runs, and the winget package that provides it when missing.
  $required = [ordered]@{ claude = ''; git = 'Git.Git'; node = 'OpenJS.NodeJS.LTS'; uv = 'astral-sh.uv'; jq = 'jqlang.jq' }
  foreach ($command in $required.Keys) {
    if (Get-Command $command -ErrorAction SilentlyContinue) { Write-Host "${command}: found."; continue }
    $id = $required[$command]
    if (-not $id) { Stop-Install "almighty needs $command`: install Claude Code first." }
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
      Stop-Install "almighty needs $command, and winget to install it: install App Installer from the Microsoft Store."
    }
    if (-not (Install-Winget $id)) { Stop-Install "Could not install $command ($id) with winget." }
    if (-not (Get-Command $command -ErrorAction SilentlyContinue)) {
      Stop-Install "$command was installed but is not on the PATH yet: open a new terminal and run install.ps1 again."
    }
  }

  # The modules for Windows; -NoMethod leaves out method.
  $listedModules = @(Read-List (Join-Path $AlmightyPath 'windows\modules'))
  # Every almighty plugin not on the list is uninstalled: a missing or empty
  # list would uninstall them all.
  if (-not $listedModules.Count) { Stop-Install "windows/modules lists no module: nothing installed or uninstalled." }
  $modules = @($listedModules | Where-Object { -not ($NoMethod -and $_ -eq 'method') })

  Write-Step 'Claude Code settings'
  New-Item -ItemType Directory -Force -Path (Split-Path -Parent $ClaudeSettings) | Out-Null
  # Written to the real file, through a link if settings.json is one.
  $settingsFile = Resolve-Link $ClaudeSettings
  if (-not (Test-Path -LiteralPath $settingsFile) -or (Get-Item -LiteralPath $settingsFile -Force).Length -eq 0) {
    [IO.File]::WriteAllText($settingsFile, "{}`n", $Utf8)
  }
  # almighty's settings without what the options leave out, then merged with the
  # same jq filter as install: the user's permission rules and denied MCP
  # servers are kept, and almighty's are appended without duplicates.
  $flag = @{ $true = 'true'; $false = 'false' }
  $ours = Get-ToolOutput jq @('--arg', 'bypass', $flag[[bool]$Bypass],
    '--arg', 'connectors', $flag[[bool]$DisableClaudeAiConnectors],
    '--arg', 'documents', $flag[$modules -contains 'documents'],
    '-f', (Join-Path $AlmightyPath 'windows\options.jq'), (Join-Path $AlmightyPath 'claude\settings.json'))
  if ($null -eq $ours) { Stop-Install "Could not read almighty's settings." }
  $oursFile = [IO.Path]::GetTempFileName()
  try {
    [IO.File]::WriteAllText($oursFile, $ours, $Utf8)
    $merged = Get-ToolOutput jq @('-s', '-f', (Join-Path $AlmightyPath 'windows\settings.jq'), $settingsFile, $oursFile)
  } finally {
    Remove-Item -LiteralPath $oursFile -Force -ErrorAction SilentlyContinue
  }
  if ($null -eq $merged) { Stop-Install "Could not merge almighty's settings into $ClaudeSettings." }
  # Written beside the real file and swapped in with File.Replace, which keeps
  # its permissions, so an interrupted write never leaves it half-written. If
  # that cannot be done, it is written in place instead.
  $tmp = $settingsFile + '.' + [IO.Path]::GetRandomFileName()
  try {
    [IO.File]::WriteAllText($tmp, "$merged`n", $Utf8)
    [IO.File]::Replace($tmp, $settingsFile, [NullString]::Value)
  } catch {
    Remove-Item -LiteralPath $tmp -Force -ErrorAction SilentlyContinue
    [IO.File]::WriteAllText($settingsFile, "$merged`n", $Utf8)
  }
  Write-Host "Merged into $ClaudeSettings"

  Write-Step 'almighty marketplace'
  if (-not (Invoke-Tool claude @('plugin', 'marketplace', 'add', $AlmightyPath))) {
    Stop-Install 'Could not add the almighty marketplace.'
  }

  Write-Step 'Modules'
  # The installed plugin ids, read once for every check below.
  $script:Installed = @(Get-Plugins | ForEach-Object { $_.id })
  # The plugin names of the modules for Windows: any other almighty plugin leaves.
  $wanted = @()
  foreach ($module in $modules) {
    $dir = Join-Path $AlmightyPath "modules\$module"
    $manifest = Join-Path $dir '.claude-plugin\plugin.json'
    if (-not (Test-Path -LiteralPath $manifest)) { Add-Failure "$module (not a module)"; continue }
    Install-Each (Join-Path $dir 'winget-packages') Test-Winget Install-Winget
    Install-Each (Join-Path $dir 'uv-tools') Test-Uv Install-Uv Update-Uv
    Install-Each (Join-Path $dir 'npm-tools-windows') Test-NpmTool Install-NpmTool Update-NpmTool
    Install-Plugins (Join-Path $dir 'plugins')
    $name = (Get-Content -LiteralPath $manifest -Raw | ConvertFrom-Json).name
    $wanted += $name
    if ($script:Installed -ccontains "$name@almighty") {
      Write-Host "${name}: already installed."
    } elseif (-not (Invoke-Tool claude @('plugin', 'install', "$name@almighty", '--scope', 'user'))) {
      Add-Failure "$name@almighty"
    }
  }

  # A module that is not for Windows (removed, renamed, or left out with
  # -NoMethod) leaves the machine too.
  foreach ($plugin in (Get-Plugins)) {
    $id = [string]$plugin.id
    if ((Get-Field $plugin 'scope') -ne 'user' -or -not $id.EndsWith('@almighty')) { continue }
    if ($wanted -cnotcontains $id.Substring(0, $id.Length - '@almighty'.Length)) {
      if (-not (Invoke-Tool claude @('plugin', 'uninstall', $id, '--scope', 'user'))) { Add-Failure "uninstall $id" }
    }
  }

  Write-Step 'Browser'
  # playwright-cli's own skill ships inside its package, and its installer copies
  # it into ~/.claude/skills. It does so on every run, so the copy follows the
  # package's updates. Its snapshots and screenshots go to ~/.cache/playwright-cli,
  # not into the project. An outputDir the user set, and any other setting, is kept.
  $pwConfig = Join-Path $env:USERPROFILE '.playwright\cli.config.json'
  if ($modules -notcontains 'browser') {
    Write-Host 'No browser module: skipped.'
  } else {
    Update-Path
    $pw = Get-Command playwright-cli -ErrorAction SilentlyContinue
    if (-not $pw -and $script:NpmPrefix) { $pw = Get-Command (Join-Path $script:NpmPrefix 'playwright-cli.cmd') -ErrorAction SilentlyContinue }
    if (-not $pw) {
      Add-Failure 'playwright-cli skill'
    } else {
      if (Invoke-Tool $pw.Source @('install', '--skills', '--global') -Quiet) {
        Write-Host 'playwright-cli skill: copied.'
      } else {
        Add-Failure 'playwright-cli skill'
      }
      New-Item -ItemType Directory -Force -Path (Split-Path -Parent $pwConfig) | Out-Null
      if (-not (Test-Path -LiteralPath $pwConfig) -or (Get-Item -LiteralPath $pwConfig).Length -eq 0) {
        [IO.File]::WriteAllText($pwConfig, "{}`n", $Utf8)
      }
      $null | & jq -e --arg k outputDir 'has($k)' $pwConfig > $null 2>&1
      if ($LASTEXITCODE -eq 0) {
        Write-Host 'playwright-cli config: already set.'
      } else {
        $pwJson = Get-ToolOutput jq @('--arg', 'k', 'outputDir', '--arg', 'd', (Join-Path $env:USERPROFILE '.cache\playwright-cli'), '.[$k] = $d', $pwConfig)
        if ($null -ne $pwJson) {
          [IO.File]::WriteAllText($pwConfig, "$pwJson`n", $Utf8)
          Write-Host 'playwright-cli config: outputDir set.'
        } else {
          Add-Failure 'playwright-cli config'
        }
      }
    }
  }

  Write-Step 'Compute'
  # The platforms' official skills, copied into ~/.claude/skills on every run so
  # the copies follow upstream. Kaggle's lives in its CLI's repo, kept as a
  # shallow clone, and a failed refresh keeps the copy already in place. Modal's
  # CLI installs its own, into ~/.claude/skills whatever CLAUDE_CONFIG_DIR says.
  function Copy-KaggleSkill {
    $repo = Join-Path $env:USERPROFILE '.cache\almighty\kaggle-cli'
    $dst = Join-Path $UserSkills 'kaggle-cli'
    $env:GIT_TERMINAL_PROMPT = '0'
    if (Test-Path -LiteralPath (Join-Path $repo '.git')) {
      if (-not (Invoke-Tool git @('-C', $repo, 'fetch', '-q', '--depth', '1', 'origin', 'HEAD'))) { return $false }
      if (-not (Invoke-Tool git @('-C', $repo, 'checkout', '-qf', 'FETCH_HEAD'))) { return $false }
    } else {
      Remove-Item -LiteralPath $repo -Recurse -Force -ErrorAction SilentlyContinue
      New-Item -ItemType Directory -Force -Path (Split-Path -Parent $repo) | Out-Null
      if (-not (Invoke-Tool git @('clone', '-q', '--depth', '1', 'https://github.com/Kaggle/kaggle-cli', $repo))) { return $false }
    }
    $src = Join-Path $repo 'skills'
    if (-not (Test-Path -LiteralPath (Join-Path $src 'SKILL.md'))) { return $false }
    try {
      Remove-Item -LiteralPath "$dst.new" -Recurse -Force -ErrorAction SilentlyContinue
      New-Item -ItemType Directory -Force -Path $UserSkills | Out-Null
      Copy-Item -LiteralPath $src -Destination "$dst.new" -Recurse -ErrorAction Stop
      if (Test-Path -LiteralPath $dst) { Remove-Item -LiteralPath $dst -Recurse -Force -ErrorAction Stop }
      Move-Item -LiteralPath "$dst.new" -Destination $dst -ErrorAction Stop
      return $true
    } catch {
      return $false
    }
  }
  if ($modules -notcontains 'compute') {
    Write-Host 'No compute module: skipped.'
  } else {
    if (Copy-KaggleSkill) { Write-Host 'kaggle-cli skill: copied.' } else { Add-Failure 'kaggle-cli skill' }
    $uvBin = Get-ToolOutput uv @('tool', 'dir', '--bin')
    if ($uvBin -and (Invoke-Tool (Join-Path $uvBin 'modal.exe') @('skills', 'install', '--claude', '--global', '--yes') -Quiet)) {
      Write-Host 'modal skill: copied.'
    } else {
      Add-Failure 'modal skill'
    }
  }

  Write-Step 'BMad Method'
  # The method module's skills, from BMAD's own installer, into ~/.claude/skills
  # for every project. Its installer always writes to <directory>/.claude,
  # whatever CLAUDE_CONFIG_DIR says, and leaves ~/skills-lock.json.
  function Install-Bmad {
    return (Invoke-Tool npx.cmd @('-y', 'bmad-method@latest', 'install', '-d', $env:USERPROFILE, '-m', 'method',
      '-t', 'claude-code', '-y', '--no-telemetry') -Quiet)
  }
  if ($modules -notcontains 'method') {
    Write-Host 'No method module: skipped.'
  } elseif ((Test-Path -LiteralPath (Join-Path $UserSkills 'bmad\SKILL.md')) -and
    (Test-Path -LiteralPath (Join-Path $UserSkills 'bmad-build\SKILL.md'))) {
    Write-Host 'BMad Method: already installed.'
    if ($Upgrade -and -not (Install-Bmad)) { Add-Failure 'upgrade BMad Method' }
  } elseif (-not (Install-Bmad)) {
    Add-Failure 'BMad Method'
  }

  if ($script:Failed.Count) {
    [Console]::Error.WriteLine('')
    [Console]::Error.WriteLine("Failed: $($script:Failed -join ' ')")
    exit 1
  }
  Write-Host ''
  Write-Host 'Done. Start a new Claude Code session to load the configuration.'
} finally {
  Pop-Location -ErrorAction SilentlyContinue
  [Console]::OutputEncoding = $savedEncoding
  $env:PYTHONIOENCODING = $savedPythonEncoding
  $env:GIT_TERMINAL_PROMPT = $savedGitPrompt
}
