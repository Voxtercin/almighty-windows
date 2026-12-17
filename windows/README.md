# almighty on Windows

almighty on Windows 11, natively: no WSL. `install.ps1` does on Windows what [`install`](../install) does on Omarchy, from the same modules and lists, and the Linux files stay as they are, so changes from the original repo merge cleanly. [Decision](../docs/decisions/w001-windows-install.md).

## Installation

1. Install [Claude Code](https://code.claude.com) for Windows. winget comes with Windows 11; if it is missing, install App Installer from the Microsoft Store.
2. Clone this repo and run the installer, in Windows PowerShell or PowerShell 7:
   ```powershell
   git clone <this repo's URL> "$env:USERPROFILE\.local\share\almighty"
   powershell -NoProfile -ExecutionPolicy Bypass -File "$env:USERPROFILE\.local\share\almighty\install.ps1"
   ```
3. Sign in once to the services that ask for a free account, as in [the README](../README.md#installation):
   - in Claude Code, `/mcp` → `exa` → Authenticate, and `/mcp` → `context7` → Authenticate;
   - for the `compute` module, `kaggle auth login` and `modal setup` in a terminal, and Modal's workspace budget at or below its monthly free credits.

`install.ps1` can be run again at any time: it installs whatever is missing and re-applies almighty's configuration. It installs git, Node.js, uv and jq with winget when they are missing. A program's own installer may ask for administrator rights (UAC) the first time; almighty never changes UAC.

### The execution policy

Windows 11 runs no PowerShell script by default: its execution policy is `Restricted`. There are two ways to run `install.ps1`:

- **For one run**, as above: `powershell -ExecutionPolicy Bypass -File <path>\install.ps1`. The policy applies to that process only, changes nothing on the machine, and needs no administrator.
- **Once for your account:** `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, then `& <path>\install.ps1`. Scripts from a `git clone` run; a script downloaded in a browser or from a ZIP is marked as from the internet and needs `Unblock-File` first.

A policy set by Group Policy, as on some work computers, overrides both; then ask whoever manages the computer.

## Options

By default `install.ps1` installs every module in [`modules`](modules) and leaves two of Omarchy's defaults off.

| Option | What it does | Default |
|---|---|---|
| `-Bypass` | Claude Code runs without permission prompts (`bypassPermissions`). There is no passwordless sudo on Windows: Claude runs with your rights, and anything that needs an administrator still asks through UAC. | Off |
| `-NoMethod` | Leaves out the `method` module, the BMad Method, and uninstalls its plugin. Its skills stay in `~\.claude\skills`; [its decision](../docs/decisions/0009-bmad.md) says how to remove them. | Method on |
| `-DisableClaudeAiConnectors` | Turns off the claude.ai account's connectors (Gmail, Drive, Calendar…) in Claude Code, and the synced `google-workspace` skill that needs them. They keep working on claude.ai. | Off |
| `-Upgrade` | Also upgrades the modules' uv tools, npm tools and the BMad Method. | Off |

Pass the same options on every run: an option left out is not remembered.

## What differs from Omarchy

- **Modules.** [`modules`](modules) lists the modules for Windows: `web`, `library`, `compute`, `browser` and `method`. `data` and `documents` come later. An almighty plugin not on that list is uninstalled.
- **Settings.** [`claude/settings.json`](../claude/settings.json) is merged with the same jq filter as on Omarchy ([`settings.jq`](settings.jq)), after [`options.jq`](options.jq) leaves out what the options turn off. Without `documents`, the synced Office skills stay on, since nothing replaces them yet, and MinerU's settings are left out.
- **Lists.** Besides `uv-tools` and `plugins`, a module may have two lists that only `install.ps1` reads:
  - `winget-packages`: `<winget id> [winget install options]`. A package counts as installed when winget lists its id or, failing that, a program with the package's exact name, as winget shows a program installed outside it (such as Chrome from its own installer) by name only.
  - `npm-tools-windows`: command-line tools from npm, without a version, installed with `npm install --global`.

  `packages` and `aur-packages` are Omarchy's. `npm-packages` (Node libraries) is not read on Windows yet.
- **Updating.** For now: `git pull --ff-only` in the clone, then `install.ps1 -Upgrade` with your options. winget programs are not upgraded by almighty yet.
- **Not set up on Windows:** Omarchy's update hook and passwordless sudo.

## Keeping up with the original repo

```powershell
git remote add upstream https://github.com/almondsun/almighty
git fetch upstream
git merge upstream/main
```

The Windows files are new files: `install.ps1`, this folder, the Windows lists in `modules`, `.gitattributes`, `.github/workflows/windows.yml` and the `w` decision records. A merge touches them only when the original repo changes a module's files around them.

## Tests

In a process of their own, from the clone:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File windows\tests\test-manifests.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File windows\tests\test-install.ps1
```

Each prints `OK`. `test-install.ps1` installs into a temporary home and Claude configuration, with a stand-in for winget, so it installs no program on the machine. It shares uv's and npm's caches, so it may download into them, Python 3.12 among others. GitHub Actions runs both on `windows-latest`, and `tests/test-shellcheck` on Ubuntu. `tests/test-manifests` and `tests/test-install` need Omarchy.

The repo checks out with LF line endings and the PowerShell scripts with CRLF, whatever `core.autocrlf` says: that is `.gitattributes`. The scripts are plain ASCII: Windows PowerShell would read other bytes in the system's code page.
