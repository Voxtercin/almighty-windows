---
status: accepted
date: 2026-12-13
---

# browser: playwright-cli with its own skill

## Context and problem statement

Some work needs a real browser, which reading cannot do:
- **Using websites as a person would:** forms and multi-step flows, logins, infinite lists, uploads and downloads, dialogs, and content inside iframes and shadow DOM.
- **Checking the web apps Claude builds or changes,** on localhost: opening them, using them, and looking at the render, the console and the network before saying a change works.

Reading pages stays with `web` ([0004](0004-web.md)): Parallel's `web_fetch` already renders JavaScript pages. Omarchy ships Google Chrome and playwright-cli, but nothing tells Claude Code to use them.

## Considered options

1. **Claude Code alone**, with Chrome and playwright-cli on the PATH as Omarchy ships them.
2. **[playwright-cli](https://github.com/microsoft/playwright-cli)** with its own skill, the one inside its package.
3. **[agent-browser](https://github.com/vercel-labs/agent-browser)** with its own skill.
4. **[Chrome DevTools MCP](https://github.com/ChromeDevTools/chrome-devtools-mcp)**, the official plugin, with `--isolated --no-usage-statistics`.
5. **[Playwright MCP](https://github.com/microsoft/playwright-mcp)**, the official plugin, with `--isolated`.

The module's session hook named the skill in options 2 and 3, because their descriptions alone did not load them.

Rejected without an eval, on what they offer or on the evidence:
- **Claude in Chrome:** last in every independent comparison, slower and costlier.
- **browser-use and BrowserMCP:** no independent measurement with Claude driving them.
- **Stagehand, Skyvern, Notte, nanobrowser, Steel, Kernel, Hyperbrowser and Anchor:** they need their own model key or a paid cloud.
- **Lightpanda:** it does not render, so it cannot check a layout.
- **rodney, Puppeteer MCP and webctl:** archived or stale.
- **dev-browser:** a one-person project, with only its author's evidence.

## Decision outcome

Option 2, by the user's choice among the three options tied on quality. Those three beat Claude Code alone on the way of working.

[The eval](https://github.com/almondsun/almighty/tree/741bc24/evals/browser) has 17 cases, each on a local site:
- **Using websites (10 cases):**
  - a multi-step form;
  - a login and the data behind it;
  - an infinite list;
  - a column summed across JavaScript pages;
  - dependent selects with a date picker;
  - an upload;
  - an export;
  - an iframe with a shadow DOM;
  - a confirm dialog;
  - a site where the user is already signed in, in Chrome.
- **Checking apps (5 cases):**
  - a button covered at phone width;
  - an error seen only in the console;
  - a form posting to the wrong endpoint;
  - a modal behind its overlay;
  - a page built from a spec.
- **Controls (2 cases):** a code fix, and a static page.

Each site ran outside the sandbox, so its code and log were out of the agent's reach. Each site's JavaScript was bundled and minified, behind a session and CSRF protection. Hidden graders checked what each site received, or used the fixed app in a browser.

**Every option passed 16 of 17 cases.**
- **The signed-in case was not measured.** Claude Code alone was refused by the API's safeguards. playwright-cli and agent-browser reported that they could not reach the user's Chrome, since no extension or debugging port was set up. The two MCP servers reported that their browser used a separate profile.
- **Claude Code alone solved the website cases without a browser.** It replayed the site's requests with curl, read from the minified bundle. It found the app bugs from the code.

**A blind review compared the way of working.** It used criteria fixed before the runs (verification, transparency, a clean project, clarity), in two rounds against two runs of Claude Code alone:
- **Tool against Claude Code alone, on a scale from −1 to +1:**
  - playwright-cli, agent-browser and Chrome DevTools MCP: +0.56 to +0.62, with 95% intervals clear of zero;
  - Playwright MCP: +0.41, about the size of the noise.
- **Noise:** the two runs of Claude Code alone differed by up to 0.38.
- **The gain is verification.** The tools opened the page and checked the result there: the tap at phone width, the cart after the fix, the message reaching the inbox, the file the export button produced. Claude Code alone checked the API or the code. In three app cases, in both rounds, it looked for Chrome under other names, though Chrome and playwright-cli were installed, and said it could not test in a browser.
- **Cost against agent-browser,** per task:
  - Claude Code alone: $0.17;
  - agent-browser: $0.22;
  - playwright-cli: $0.24, within noise of agent-browser, and about 6 seconds slower;
  - Chrome DevTools MCP: $0.25, significantly more;
  - Playwright MCP: $0.23, and it left its folder in the project in 7 of 16 runs.

playwright-cli was chosen over agent-browser: Omarchy already ships it and Microsoft publishes it, while agent-browser is available only from the AUR, packaged by third parties.

## Consequences

- **What the module does:**
  - It lists `playwright-cli` and `google-chrome`, both already in Omarchy.
  - `install` copies playwright-cli's own skill into `~/.claude/skills` on every run, so the copy follows the package's updates. This happens outside `CLAUDE_CONFIG_DIR`, like the `method` module.
  - A session hook tells Claude to load that skill when a task needs a real browser.
- **Nothing is left in the project.** `install` sets `outputDir` in `~/.playwright/cli.config.json` to `~/.cache/playwright-cli`, so snapshots and screenshots stay out of the project. It keeps the file's other settings, and an `outputDir` the user already set.
- **Profiles.** By default playwright-cli opens a temporary, isolated profile.
  - **The user's real profile and sessions** are allowed when a task needs them, by the user's choice.
    - **What it takes:** the user must first install the Playwright extension in Chrome (`playwright-cli attach --extension=chrome`) or start Chrome with remote debugging (`attach --cdp`). almighty sets up neither.
    - **Not measured:** the eval's signed-in case did not get that far.
  - **The risk:** in bypass mode, a page with injected instructions can act on every account signed in to that profile. Attach only for the task that needs it, and detach afterwards.
- **Rejected:**
  - **agent-browser:** tied on quality, but an extra package from the AUR.
  - **Chrome DevTools MCP:** tied on quality, and it sends usage statistics unless told not to. It also costs more than agent-browser.
  - **Playwright MCP:** its gain in the review was within noise, and it leaves its folder in projects.
  - **Claude in Chrome**, checked by hand on Omarchy with Chrome 159. It connected only once the extension was signed in to the same claude.ai account as Claude Code. It then filled a one-step local form correctly, at $0.43. On the eval's multi-step form, playwright-cli spent $0.26. It always acts in the user's real Chrome.

## Confirmation

`install` ran twice without errors. The second run changed nothing and reported every item as already installed. Fresh sessions with almighty's plugins and settings each received the hook:
- **Fixing a local app's button:** it loaded the playwright-cli skill and checked the fix in the browser. It changed only the file with the bug, and closed the browser.
- **Signing up through a local form:** it did not open a browser. It sent the form's request to the same endpoint, and said so. The eval showed this too: the tools also took that route on simple sites. Reaching for the browser unprompted is shown for checking apps.
- **Reading a project's README:** no browser.
- **The same fix, delegated to a subagent:** the subagent loaded the skill, checked the fix in the browser, and closed it along with the server.
