# Radar

Where each tool stands, by the rings in [the method](method.md). Adopt and Trial are what `install` sets up.

## Adopt

| Capability | Tool | Decision |
|---|---|---|
| Module structure, install and update | Claude plugins in an `almighty` marketplace; Omarchy's post-update hook | [0001](decisions/0001-modules-as-claude-plugins.md), [0002](decisions/0002-update-through-omarchy.md) |
| Claude Code settings | Bypass mode, passwordless sudo, claude.ai connectors and duplicate synced skills off | [0003](decisions/0003-claude-settings.md) |
| Web search and reading | Exa to search; Parallel's `web_fetch` to read pages, PDFs and spreadsheets | [0004](decisions/0004-web.md) |
| Library documentation | Context7, by the user's choice over a tie | [0005](decisions/0005-library.md) |
| Working method in every session | [The BMad Method](https://github.com/bmad-code-org/BMAD-METHOD), by the user's choice: it scored below Claude Code alone in the eval, and the user confirmed it on real work | [0009](decisions/0009-bmad.md) |
| Data analysis, statistics, SQL and charts | Anthropic's `data` plugin, loaded through a session hook, with its cloud servers denied; DuckDB, Polars, SciPy, statsmodels and scikit-learn | [0010](decisions/0010-data.md) |
| Browser: using websites and checking web apps | playwright-cli with its own skill, loaded through a session hook; Google Chrome | [0013](decisions/0013-browser.md) |
| Remote ML compute | Kaggle and Modal with their official CLIs and skills, and a routing note, loaded through a session hook. The blind review favoured it beyond noise; its gain in pass rate over Claude Code alone is within noise | [0014](decisions/0014-compute.md) |
| Documents | Native `Read` and MinerU to read PDFs; Anthropic's Office skills; TeX Live, Typst and pandoc; OCRmyPDF | [0007](decisions/0007-documents.md) |

## Trial

None at the moment.

## Assess

| Capability | Candidates |
|---|---|
| Data engineering | SQLMesh: not in the eval of [0011](decisions/0011-pipelines.md) |
| Dashboards | Dash: no case in the eval of [0012](decisions/0012-dashboards.md) |
| Browser | browser-use, BrowserMCP: no independent measurement with Claude driving them ([0013](decisions/0013-browser.md)) |
| Specialist statistics | R: strong in its field, but no agent evidence, and on Arch its packages build from source ([0010](decisions/0010-data.md)) |

Earlier ideas are in [the 2026-12-04 research](https://github.com/almondsun/almighty/blob/322a361/docs/research/2026-12-04-state-of-the-art.md), which predates every decision here.

## Hold

| Tool | Why | Use instead |
|---|---|---|
| Trafilatura, defuddle | Below Parallel when Claude reads pages ([0004](decisions/0004-web.md)) | Parallel `web_fetch` |
| Jina's reader | Very verbose ([0004](decisions/0004-web.md)) | Parallel `web_fetch` |
| DeepWiki | Never called in the eval ([0005](decisions/0005-library.md)) | Context7 |
| Synced `deep-research` skill | Several times the cost and time of researching directly ([0004](decisions/0004-web.md)) | Direct research with the `web` module; the bundled `/deep-research` when the user types it |
| Keenable, You.com | No gain over Exa ([0004](decisions/0004-web.md)) | Exa |
| Docling, markitdown (for reading), Tectonic | Measured below the chosen tools ([0007](decisions/0007-documents.md)) | MinerU and `Read`; TeX Live |
| texlab, tinymist | Tied with compiling alone on LaTeX and Typst tasks ([0007](decisions/0007-documents.md)) | The compiler's own errors |
| MinerU's official skill | A 2.3 GB resident server, and it routes everything to MinerU ([0007](decisions/0007-documents.md)) | `mineru-kit` through the `documents` skill |
| Official LSP plugins, bash-language-server | Tied with Claude Code alone on quality, cost and turns, while some servers take gigabytes of memory ([0006](decisions/0006-code.md)) | Claude Code alone, which runs the compiler and the tests |
| Serena, codegraph | No accuracy gain over Claude Code alone in independent measurements ([0006](decisions/0006-code.md)) | Claude Code alone |
| superpowers | Replaced by the user's choice of working method ([0009](decisions/0009-bmad.md)) | The BMad Method |
| ECC | About three times the cost of Claude Code alone for the same result ([0009](decisions/0009-bmad.md)) | The BMad Method |
| duckdb-skills | Left database copies and state files in projects, and its `read-memories` skill reads every past transcript ([0010](decisions/0010-data.md)) | Anthropic's `data` plugin, and DuckDB directly |
| marimo-pair | Tied with Claude Code alone on data tasks ([0010](decisions/0010-data.md)) | Anthropic's `data` plugin |
| Database MCP servers | The command-line clients do the same, and their read-only modes can be bypassed ([0010](decisions/0010-data.md)) | `sqlite3`, `psql`, `mariadb`, DuckDB |
| qsv, miller, xan, VisiData | DuckDB covers what they do ([0010](decisions/0010-data.md)) | DuckDB |
| dbt Labs' agent skills | No gain over Claude Code with the `data` module, at about 13% more cost ([0011](decisions/0011-pipelines.md)) | Claude Code with the `data` module |
| dlthub-init | About 30 files added to every project, with no gain ([0011](decisions/0011-pipelines.md)) | Claude Code with the `data` module |
| Astronomer's agents | Within noise of Claude Code with the `data` module on Airflow, at about a quarter more cost ([0011](decisions/0011-pipelines.md)) | Claude Code with the `data` module |
| Dagster's skills | No gain over Claude Code with the `data` module on Dagster ([0011](decisions/0011-pipelines.md)) | Claude Code with the `data` module |
| Streamlit's official skill | No gain over Claude Code with the `data` module, at about two thirds more cost ([0012](decisions/0012-dashboards.md)) | Claude Code with the `data` module |
| Posit's Shiny skills | No gain over Claude Code with the `data` module, at about a quarter more cost, and unrequested test files ([0012](decisions/0012-dashboards.md)) | Claude Code with the `data` module |
| HoloViz's skills | No gain over Claude Code with the `data` module on Panel, at about half more cost ([0012](decisions/0012-dashboards.md)) | Claude Code with the `data` module |
| Evidence, Observable Framework, Rill | Not measured: Evidence's agent tools come only with its hosted Studio, Observable Framework is in maintenance mode, Rill needs its own server ([0012](decisions/0012-dashboards.md)) | Claude Code with the `data` module |
| agent-browser | Tied with playwright-cli on quality, but an extra package, only in the AUR and packaged by third parties ([0013](decisions/0013-browser.md)) | playwright-cli |
| Chrome DevTools MCP | Tied with playwright-cli on quality, and it sends usage statistics by default ([0013](decisions/0013-browser.md)) | playwright-cli |
| Playwright MCP | Its gain in the blind review was within noise, and it leaves `.playwright-mcp/` in projects ([0013](decisions/0013-browser.md)) | playwright-cli |
| Claude in Chrome | Last in every independent comparison; costlier in the manual check, and always in the user's real Chrome ([0013](decisions/0013-browser.md)) | playwright-cli |
| Stagehand, Skyvern, Lightpanda | Their own model key or cloud, or no rendering ([0013](decisions/0013-browser.md)) | playwright-cli |
| Hugging Face Jobs, RunPod, SkyPilot | Paid GPUs, against the zero-cost principle ([0014](decisions/0014-compute.md)) | Kaggle and Modal |
| Kaggle's MCP server | No gain over Claude Code alone, at about 40% more cost ([0014](decisions/0014-compute.md)) | Kaggle's CLI and skill |
| Colab, Vertex AI, SageMaker, Azure ML, Paperspace Gradient, Lambda | No remote control of free runtimes, no GPUs on free accounts, deprecated, or no official CLI ([0014](decisions/0014-compute.md)) | Kaggle and Modal |
| oh-my-claudecode | About 39 state files written into every project ([0009](decisions/0009-bmad.md)) | The BMad Method |

## Native is enough

Memory (`CLAUDE.md` and automatic memory), task scheduling (`/loop`, Monitor, scheduled tasks), Remote Control.
