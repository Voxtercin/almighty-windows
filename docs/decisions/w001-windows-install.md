---
status: accepted
date: 2026-12-16
---

# Windows: a PowerShell installer beside install

## Context and problem statement

This fork runs almighty on Windows 11 natively, without WSL: Claude Code on Windows should use the same modules as on Omarchy. The Linux files must stay as they are, so the original repo's changes keep merging cleanly. Records for Windows are numbered `w001` onwards, so they never take a number the original repo will use.

This first phase covers installing: the settings, the marketplace, and the `web`, `library`, `compute`, `browser` and `method` modules. Updating on its own, and the `data` and `documents` modules, come in later phases.

## Considered options

1. **`install.ps1` beside `install`.** It reads the same modules and lists, plus lists of its own for Windows, and merges the settings with the same jq filter.
2. **`install` itself under Git Bash,** with winget behind stand-ins for `pacman` and `omarchy`. The Omarchy steps (the update hook, passwordless sudo, the AUR) have no counterpart, so `install` would need changes.
3. **WSL.** Claude Code would run in Linux, not on Windows. Ruled out by the user.
4. **The settings merge in PowerShell** instead of jq. Windows PowerShell's `ConvertFrom-Json` and `ConvertTo-Json` lose data: a one-item list becomes a value, and nesting is cut at a fixed depth.

## Decision outcome

Option 1, with jq for the merge.

- **Settings.** [`windows/settings.jq`](../../windows/settings.jq) is the filter of `install`, copied, and a test fails if the two differ.
  - [`windows/options.jq`](../../windows/options.jq) first leaves out of almighty's settings what the options turn off.
  - The result is written beside the real file, through a link, and swapped in with `File.Replace`, which keeps the file's permissions. Claude Code's own writes to the file, when it adds a marketplace or installs a plugin, do not keep them (checked in 2.1.351), so the test does not check them.
- **Options, by the user's choice.**
  - **Bypass mode is off.** `-Bypass` turns it on. Without passwordless sudo, Claude runs with the user's rights, and UAC still guards the administrator's.
  - **The `method` module is on.** `-NoMethod` leaves it out and uninstalls its plugin.
  - **`disableClaudeAiConnectors` is off.** `-DisableClaudeAiConnectors` turns it on. The synced `google-workspace` skill is turned off only with the connectors, since it needs them ([0003](0003-claude-settings.md)).
  - **The `documents` module's settings apply only once `documents` is in `windows/modules`.** These are the synced Office skills turned off, and MinerU's defaults. Until then, those skills stay on, since nothing replaces them.
- **Modules.** [`windows/modules`](../../windows/modules) lists the modules for Windows. Any other almighty plugin is uninstalled, as `install` does with a module that leaves the marketplace.
- **Lists.** `install.ps1` reads `uv-tools` and `plugins` as `install` does, and two lists that Omarchy's `install` never reads:
  - **`winget-packages`:** `<id> [winget install options]`.
    - A package counts as installed when winget lists its id, or a program with the package's exact name.
    - The name is read from `winget show` in English (`--output-locale en-US`), and searched with `--exact`: the whole name, in the same case.
    - Searching by name is needed because a program installed outside winget is listed by name only. On the user's machine, Chrome came from its own installer, and would otherwise be installed a second time.
  - **`npm-tools-windows`:** command-line tools from npm, installed with `npm install --global`. On Omarchy, `playwright-cli` comes from a system package. `npm-packages` could not hold it: `install` reads that list too, and would install it on Omarchy as well.
- **Requirements.**
  - git, Node.js, uv and jq are installed with winget when missing.
  - Claude Code is the one requirement left to the user.
  - The tool steps of `browser`, `compute` and `method` (the skills from playwright-cli, Kaggle, Modal and BMAD's installer) run as in `install`.
- **Not ported.** Omarchy's update hook and passwordless sudo. Updating has a phase of its own; nothing replaces sudo.
- **Rejected:** options 2 to 4, for the reasons above.

## Consequences

- **The Linux files are untouched.** Everything for Windows is a new file:
  - `install.ps1`, `windows/` and the `w` records;
  - `winget-packages` and `npm-tools-windows` in a module;
  - `.gitattributes` and `.github/workflows/windows.yml`.
- **The Radar is not updated.** Windows adds no capability and changes no tool's ring: it installs the tools the Radar already lists. winget and jq stand where pacman and jq stand on Omarchy, as installer glue, which the Radar does not list. Editing `docs/radar.md`, like the README, would also conflict with each change the original repo makes there. The Windows documentation is [`windows/README.md`](../../windows/README.md).
- **The three tests of `CLAUDE.md` do not all run on Windows.**
  - `tests/test-manifests` needs pacman, and `tests/test-install` needs Omarchy.
  - On Windows, `windows/tests/test-manifests.ps1` and `windows/tests/test-install.ps1` take their place. `tests/test-shellcheck` can run under Git Bash, with shellcheck from winget.
  - GitHub Actions runs the Windows tests on `windows-latest`, and `tests/test-shellcheck` on Ubuntu.
- **Execution policy.** Windows 11 runs no script by default. `windows/README.md` shows `-ExecutionPolicy Bypass` for one process, and `RemoteSigned` for the user.
- **Encoding.**
  - The `.ps1` files are ASCII, and a test checks it: Windows PowerShell reads a file without a byte order mark in the system's code page.
  - `install.ps1` reads the tools' output as UTF-8, and sets `PYTHONIOENCODING=utf-8` for the ones it runs. Through a pipe, Python writes in the system's code page (`cp1252` on the user's machine and on GitHub's runner), and `modal skills install` fails on its check mark. Claude Code's own shell sets `PYTHONIOENCODING`, so `test-install.ps1` clears it, as in a new terminal.
- **Line endings.** `.gitattributes` checks out LF everywhere and CRLF for `.ps1`. Before it, `core.autocrlf=true` gave the bash scripts CRLF, which Git Bash cannot run.
- **Options are not remembered.** Each run applies the options it is given. A key that an earlier run merged stays until the user removes it, as with any key almighty stops listing.
- **Leaving out `method`** keeps the BMad Method's skills, as a removed module keeps its tools ([0009](0009-bmad.md) says how to remove them).
- **Not yet guarded, for phase 2:**
  - A module that the original repo adds to the marketplace and that is not in `windows/modules` is left out without a word; a test should report it.
  - The steps copied from `install` (playwright-cli's skill, Kaggle's clone, Modal's skill and BMAD's installer) can drift from upstream's; a test should compare them.

## Confirmation

`windows/tests/test-install.ps1` runs `install.ps1` four times in a throwaway home and Claude configuration, with a stand-in for winget. It checks:
- the modules for Windows, and none of the others;
- the merge against a user's rules, and through a link where Windows allows making one;
- each option, and `-Upgrade` of uv and npm tools;
- the rename of a module;
- exact detection by name: a part of the name, or the name in other capitals, does not count;
- the report of failed items.

`windows/tests/test-manifests.ps1` checks the scripts are ASCII and parse, the filter is install's, and the lists are well formed, with every winget id in winget.

On 2026-12-17, `install.ps1` ran twice on the user's machine, with the default options, in Windows PowerShell 5.1:
- **First run:** it installed the plugins, the CLIs, the skills and the BMad Method. It added almighty's keys to `settings.json` and kept every key of the user's.
- **No reinstalls:** Node.js, installed under another winget id, was found on the PATH. Chrome, from its own installer, was found by its exact name. No UAC prompt opened.
- **Second run:** it reported everything installed and left `settings.json` byte for byte as it was.

The user then ran it in a terminal of their own, outside Claude Code, and it copied Modal's skill too.

Then fresh `claude -p` sessions ran on the real configuration, without bypass mode. Each session was allowed only the tools its task needed; a denied call is a prompt a user would see.
- **Session hooks:** those of `method`, `browser` and `compute` ran in Git Bash in every session, and each gave its note.
- **Building:** a small tool with tests loaded `bmad`, then `bmad-build`, and its tests passed. A one-line script and a plain question did not load it, as the hook says.
- **Browser:** opening a page loaded the playwright-cli skill. It drove the browser through Claude Code's PowerShell tool and closed it at the end.
- **Compute:** a question about Kaggle's GPU quota loaded the kaggle-cli skill.
- **Web:** a package's latest version was read with Parallel's `web_fetch` from GitHub and PyPI, without the `web` skill or Exa. A subagent read with Parallel too, though its brief did not name the tools. This matches what [0004](0004-web.md) found on Omarchy for a package's version.
- **Library:** a Polars example came from memory, without Context7, and the answer said so. [0005](0005-library.md) found Claude rarely calls it.
