# almighty

The state of the art, well integrated, so that [Claude Code](https://code.claude.com) works as a general agent that does each thing very well: searching and reading the web, documents, data, and whatever comes next. It runs on any computer with [Omarchy](https://omarchy.org), and after the first install it needs no attention.

almighty is only glue. Each capability is an upstream tool chosen by [the method](docs/method.md) and listed on [the Radar](docs/radar.md), and almighty installs and configures it.

## Installation

1. Install Omarchy, and Claude Code.
2. Clone the repo and run the installer:
   ```bash
   git clone https://github.com/almondsun/almighty ~/.local/share/almighty
   ~/.local/share/almighty/install
   ```
3. Sign in once to the services that ask for a free account:
   - in Claude Code, `/mcp` → `exa` → Authenticate, and `/mcp` → `context7` → Authenticate;
   - for the `compute` module, `kaggle auth login` and `modal setup` in a terminal. In Modal's settings, set the workspace budget at or below its monthly free credits, so it never bills past them.

`install` can be run again at any time: it installs whatever is missing and re-applies almighty's configuration.

## Updating

Nothing to do: **Update → Omarchy** (or `omarchy update`) also pulls this repo, runs `install`, and upgrades the modules' uv tools (within the range each list line allows), Node libraries and the BMad Method (to the latest), which Omarchy's update does not touch. If almighty's part takes over 30 minutes, it is stopped and reported, and Omarchy's update goes on. To update only almighty, run `~/.local/share/almighty/update`. The update follows `main` only: on another branch, or when local commits have diverged from it, it stops with a clear message and changes nothing.

## What it configures

> **Trust.** Every Omarchy update runs this repo's latest `main` with passwordless sudo, and installs the latest releases of the tools it lists, the BMad Method among them; Claude Code runs without permission prompts, and with the `browser` module, once you connect your Chrome to playwright-cli, it may use your real profile when a task needs your sessions. With the `compute` module, it uses your Kaggle and Modal credentials (in `~/.kaggle/` and `~/.modal.toml`) and can spend: Kaggle's GPU quota is free and enforced by Kaggle, while Modal bills your money past its monthly free credits unless you set a workspace budget at or below them. Install it only if you trust whoever can push here and those tools' publishers; otherwise, use a fork of your own.

**Claude Code settings** ([decision](docs/decisions/0003-claude-settings.md)). `claude/settings.json` is merged into `~/.claude/settings.json`. Other keys are left alone, and permission rules and denied MCP servers are added to the user's own rather than replacing them.
- Bypass mode, and passwordless sudo through `omarchy sudo passwordless permanent`.
- Connectors from the claude.ai account are off in Claude Code, so its tools come from almighty. They keep working on claude.ai.
- The skills that claude.ai syncs and that duplicate almighty's, or need the connectors, are off: the Office ones, `docs`, `google-workspace` and `deep-research`. The bundled `/deep-research` command stays, for when you type it.
- Parallel's own search and feedback tools, and Exa's research agent, are denied: Exa searches, and Claude researches directly.

**Modules**, in `modules/`:
- **web:** search with [Exa](https://exa.ai), and read pages, PDFs and spreadsheets with [Parallel](https://parallel.ai)'s `web_fetch`. A skill routes to both, inside bigger tasks too. Parallel sees every URL read through it. [Decision](docs/decisions/0004-web.md).
- **library:** current documentation for libraries and APIs with [Context7](https://context7.com). [Decision](docs/decisions/0005-library.md).
- **documents:**
  - native reading and [MinerU](https://github.com/opendatalab/MinerU) for PDFs;
  - Anthropic's Word, Excel, PowerPoint and PDF skills;
  - TeX Live, Typst, pandoc, LibreOffice, and OCRmyPDF with Tesseract in every language.

  It takes about 10 GB, mostly TeX Live. MinerU's settings are conservative defaults, safe on any machine. The skills need `python` to be the system one (`/usr/bin/python`). [Decision](docs/decisions/0007-documents.md).
- **data:** [Anthropic's data skills](https://github.com/anthropics/knowledge-work-plugins/tree/main/data) for analysis, statistics, SQL and charts: a session hook has Claude load them for data work; DuckDB, Polars, SciPy, statsmodels, scikit-learn and the SQLite, PostgreSQL and MariaDB clients. The plugin's cloud servers are blocked: its skills work on local files and databases. [Decision](docs/decisions/0010-data.md). Pipelines with dbt, dlt, Airflow or Dagster need nothing more ([decision](docs/decisions/0011-pipelines.md)), nor do dashboards with Streamlit, Shiny, Panel or plain HTML ([decision](docs/decisions/0012-dashboards.md)).
- **browser:** [playwright-cli](https://github.com/microsoft/playwright-cli) and Google Chrome, both shipped by Omarchy, for using websites and for checking the web apps Claude builds. A session hook has Claude load playwright-cli's own skill, which `install` copies into `~/.claude/skills`. Its snapshots go to `~/.cache/playwright-cli`, not into the project. It uses a temporary profile. It can use your real Chrome profile when a task needs your sessions, once you install the Playwright extension in Chrome or start Chrome with remote debugging. In bypass mode, a malicious page could then act on every account signed in there. [Decision](docs/decisions/0013-browser.md).
- **compute:** remote ML compute on [Kaggle](https://www.kaggle.com)'s free GPUs and on [Modal](https://modal.com), with their official CLIs, installed as uv tools. `install` copies each platform's official skill into `~/.claude/skills` on every run. A session hook has Claude load them, and says where to run ML work and how: locally when it fits the machine, on Kaggle when a free T4 is enough, on Modal when the project uses it or needs more; jobs detached on the platform, with their outputs persisted and brought back. Sign in once (Installation, step 3). [Decision](docs/decisions/0014-compute.md).
- **method:** [the BMad Method](https://github.com/bmad-code-org/BMAD-METHOD) as the working method, the user's choice: a session hook has every session build through it. `install` puts its skills in `~/.claude/skills` (not under another `CLAUDE_CONFIG_DIR`) and its lock file in `~/skills-lock.json`. In a project, BMad keeps its set-up in `_bmad/` and its plans in `_bmad-output/`. [Decision](docs/decisions/0009-bmad.md).

### How modules work

Each module is a Claude plugin in the `almighty` marketplace, which is this repo ([decision](docs/decisions/0001-modules-as-claude-plugins.md)).

Beside it go optional lists, one item per line:
- `packages` (`omarchy pkg add`; the missing ones go in one transaction);
- `aur-packages`;
- `uv-tools` (`<tool> [uv tool install options]`);
- `npm-packages` (installed under `~/.local`, and found by Node from any directory);
- `plugins` (`<plugin> <owner/repo>`).

If an item fails, the rest still install and the failures are listed at the end.

`claude plugin enable|disable <module>@almighty` turns a module on or off in Claude Code. It does not touch the external plugins the module installed, and `install` still installs its lists. A module removed from the repo is uninstalled on the next `install`; its packages, tools and external plugins stay, and its decision record says how to remove them.

**Outside almighty.** It does not manage what Omarchy itself adds to Claude Code: `~/.claude/CLAUDE.md`, the `omarchy` skills, its theme and hooks.

## Principles

| Principle | In practice |
|---|---|
| Evidence-based | Each tool is chosen against the alternatives, native Claude Code included, by [the method](docs/method.md); where the user chooses against the evidence, the decision record says so. |
| Upstream first | Official tools and procedures maintained by their own developers. No forks, patches or middlemen. |
| Zero cost | The only thing paid for is the Claude subscription. Local tools first; free hosted services where they are the best. |
| Minimalism | The most capability with the least redundancy and complexity. |
| Clean work | Each tool does the task as a senior professional would: rigorous and transparent, leaving in the user's projects only what the task needs, with no overhead. almighty itself is built the same way. |
| Modularity | Each module can be replaced on its own. almighty installs them all. |
| Installable | Works on any machine with Omarchy. |

**almighty is used, not maintained.** Its own code is only glue: small, idempotent, readable scripts. There are no registries or state machines of its own, and versions are managed by their owners: pacman, uv, npm and the Claude plugin system. The repo holds what almighty is, not how it was decided: git history keeps that. If a module needs more than a few dozen lines of its own, the chosen tool is not the right one.
