# Astro-Colibri Astronomical Transient Research Workbench

<!-- Screenshots -->

<div align="center">

# Astro-Colibri

**Unified Astronomical Transient Research Workbench — Full-Screen Startup Wizard, Interactive CLI REPL & Full Textual TUI**

<table>
  <tr>
    <td align="center">
      <img src="./docs/screenshots/welcome.png" width="400" alt="Welcome — Constellation Lettering"><br>
      <sub><b>Full-Screen Welcome</b> · Constellation Lettering</sub>
    </td>
    <td align="center">
      <img src="./docs/screenshots/welcome_rain.png" width="400" alt="Welcome — Particle Rain Lettering"><br>
      <sub><b>Full-Screen Welcome</b> · Particle Rain Lettering (random on launch / press <code>T</code>)</sub>
    </td>
  </tr>
</table>

<p>
  <img src="./docs/screenshots/tui.png" width="820" alt="Astro-Colibri Full Textual TUI Workbench"><br>
  <sub><b>Textual TUI Workbench</b> · 10 Workspace Sections, Paginated Event Explorer &amp; Live Event Inspector</sub>
</p>

<p>
  <img src="./docs/screenshots/repl.png" width="820" alt="Astro-Colibri Interactive CLI REPL"><br>
  <sub><b>Interactive CLI REPL</b> · Contextual Prompt, Autocomplete, Rich Tables &amp; Pipeline Commands</sub>
</p>

</div>

An interactive scientific workbench for querying, browsing, analyzing,
and exporting Astro-COLIBRI astronomical transient event data through a unified
full-screen startup flow and equal CLI REPL / full-featured Textual TUI interfaces.

<!-- Badges -->
![Python](https://img.shields.io/badge/python-3.12+-blue)
![Tests](https://img.shields.io/badge/tests-65%20passing-brightgreen)
![License](https://img.shields.io/badge/license-MIT-green)

**Version:** 0.3.0 (UI Redesign) | **Python:** 3.12+ | **Tests:** 65/65 passing

---

## Quick Start

```bash
# 1. Create environment
conda create -n acolibri python=3.12 -y
conda activate acolibri

# 2. Clone & install
git clone https://github.com/nclear-stem/astro-colibri.git
cd astro-colibri
pip install -e .

# 3. Launch unified full-screen startup wizard (Welcome -> UID -> Init -> Mode Selection)
#    On the credentials screen choose "One-time (session only)" or "Remember on this machine".
#    With a remembered login, the next launch signs in straight from the Welcome screen.
acolibri

# Forget the remembered login on this machine
acolibri logout

# Pre-fill UID or jump directly into CLI REPL / full TUI workbench
acolibri --uid "YOUR_UID"
acolibri --mode tui
acolibri --mode cli
acolibri tui
acolibri repl

# or one-shot commands (non-interactive safe)
acolibri update --days 30
acolibri stats
acolibri tree
acolibri list grb
acolibri show "<event-name>"
```

> See [docs/SETUP_en.md](docs/SETUP_en.md) or [docs/SETUP_zh.md](docs/SETUP_zh.md) for detailed setup instructions.

---

## REPL Commands

| Command | Description |
|---------|-------------|
| `schema` | Browse event types, observatories, instruments |
| `stats` | Advanced event statistics with distributions |
| `list [type]` | Browse cached events, optionally filter by type |
| `show <name>` | Display all fields for an event |
| `tree` | Classification tree of cached events |
| `update` | Fetch latest events from Astro-COLIBRI API |
| `filter` | Filter events by type/observatory/instrument/name |
| `export` | Export events to XML or JSON |
| `save` | Save specific events to disk |
| `cone-search` | Astronomical cone search by RA/Dec/radius |
| `observer` | Manage observer location settings |
| `query` | Scientific workflow: filter + export pipeline |
| `bg` | Background async update tasks |
| `tui` | Launch full Textual TUI workspace (`dashboard` / `explorer` / `search` / `taxonomy` / `analytics` / `data` / `observer` / `tasks` / `filters` / `history` / `schema` / `stats` / `list`) |
| `log` / `history` | View session log or browse saved logs |
| `help` / `?` | List all commands with descriptions |
| `quit` | Exit the REPL |
| `logout` | Forget the remembered login on this machine |

> See [docs/USAGE_en.md](docs/USAGE_en.md) or [docs/USAGE_zh.md](docs/USAGE_zh.md) for detailed examples of every command.

---

## Feature Overview

| Category | Features |
|----------|----------|
| **REPL** | Mode-switching shell, contextual prompts, `FileHistory`, `AutoSuggest`, `WordCompleter` |
| **Data** | Event model with 50+ fields, schema taxonomy (types/observatories/instruments) |
| **Filtering** | `AND`/`OR`/`NOT` operators, filter pipelines (save/load/list), 6 filter functions |
| **Rendering** | Rich tables, panels, statistics (monthly bars, percentages, sky coverage), ASCII banner |
| **Export** | XML (`ElementTree` + prettified), JSON, filtered export, batch save |
| **Startup** | Full-screen 4-step wizard with randomly selected multi-theme animated ASCII banners (`Constellation Lettering` & `Particle Rain Lettering`, toggleable via `T`), masked UID credentials, 6-step real initialization, CLI/TUI mode selection, 4-state online/offline semantics, non-TTY safe |
| **Login** | Choose **One-time** (UID kept in memory only) or **Remember on this machine** (verified UID saved to git-ignored `data/.credentials.json`, owner-only `0600`). Remembered logins sign in from the Welcome screen and are reused by `--mode`, `repl`, `tui` and `update`. Forget via the credentials screen, TUI Settings, REPL `logout`, or `acolibri logout`. UID precedence: `--uid` > `COLIBRI_UID` > remembered login |
| **TUI** | Full Textual 8.x workbench: 10 workspace sections + Settings/Help, 3-panel paginated Event Explorer (no 50/200 cap) + live Event Inspector, 100%-fidelity `Event.display_fields()` Event Detail, Command Palette (`Ctrl+P`), responsive 3-tier layout |
| **API** | Sync + async HTTP, cone search, UID validation, background tasks |
| **Persistence** | Cache JSON, session logs (`.json` + `.log`), saved filters, observer location |
| **Extensibility** | Plugin system with auto-discovery, 3 extension hooks (`on_startup`, `before_command`, `after_command`) |

---

## Project Structure

```
astro-colibri/
├── src/acolibri/         # Package source
│   ├── cli.py            # Typer CLI entry point & composition root
│   ├── startup.py        # Startup state machine, launch routing & 6-step init
│   ├── workspace.py      # Shared deep Workspace module (CLI / REPL / TUI)
│   ├── ports.py          # Category-4 external ports & production adapters
│   ├── shell.py          # REPL kernel (AstroShell)
│   ├── models.py         # Event data model (Event dataclass & display_fields)
│   ├── filters.py        # Filter system (EventFilter + factories)
│   ├── client.py         # API client (sync + async, cone search)
│   ├── renderers.py      # Rich terminal rendering (shares analytics/detail math)
│   ├── export.py         # XML/JSON export
│   ├── storage.py        # Cache, session logs, saved filters
│   ├── observer.py       # Observer location management
│   ├── taxonomy.py       # Schema taxonomy builder
│   ├── plugin.py         # Plugin architecture (Plugin + PluginManager)
│   ├── util.py           # Shared utilities
│   ├── tui/              # Full Textual TUI package (wizard, app, navigation, multi-theme animated_banner, 12 screens)
│   ├── tui_runner.py     # TUI subprocess launcher (REPL PTY isolation)
│   ├── commands.py       # Command registry
│   ├── classifier.py     # Event classification
│   ├── _paths.py         # Path resolution (DATA_DIR, PROJECT_ROOT)
│   ├── __init__.py       # Package init (__version__)
│   └── __main__.py       # python -m entry point
├── tests/                # 65 unit & Textual Pilot tests (all passing)
├── docs/                 # Bilingual documentation & screenshots (welcome, welcome_rain, tui, repl)
├── data/                 # Runtime data (cache, logs, filters)
├── Makefile              # install / test / lint / typecheck / clean
├── pyproject.toml        # Build config, dependencies, metadata
└── .env.example          # COLIBRI_UID environment template
```

---

## Documentation

| Document | English | 中文 | Description |
|----------|---------|------|-------------|
| Usage Guide | [USAGE_en.md](docs/USAGE_en.md) | [USAGE_zh.md](docs/USAGE_zh.md) | Full usage examples for every command |
| Setup Guide | [SETUP_en.md](docs/SETUP_en.md) | [SETUP_zh.md](docs/SETUP_zh.md) | Environment setup and installation |
| Current State | [CURRENT_STATE_en.md](docs/CURRENT_STATE_en.md) | [CURRENT_STATE_zh.md](docs/CURRENT_STATE_zh.md) | Project status, architecture, test results |
| Specification | [document_en.md](docs/document_en.md) | [document_zh.md](docs/document_zh.md) | Original design specification |
| Development Process | [process_en.md](docs/process_en.md) | [process_zh.md](docs/process_zh.md) | 8-phase development roadmap |
| Roadmap | [TODO_en.md](docs/TODO_en.md) | [TODO_zh.md](docs/TODO_zh.md) | Short/medium/long-term plans |
| API Credentials | [API_en.markdown](docs/API_en.markdown) | [API_zh.md](docs/API_zh.md) | UID setup for API access |

---

## Development

```bash
make install-dev     # Install with dev dependencies (pytest, ruff)
make test            # Run all 65 unit & TUI Pilot tests
make lint            # Code style check (ruff)
make typecheck       # Type annotation check (mypy)
make clean           # Remove build artifacts
```

---

## Dependencies

| Package | Minimum Version | Purpose |
|---------|----------------|---------|
| `typer` | 0.15 | CLI framework |
| `prompt-toolkit` | 3.0 | REPL prompt, history, autocomplete |
| `rich` | 13.0 | Terminal rendering (tables, panels, colors) |
| `textual` | 2.0 | TUI interface |
| `requests` | 2.32 | Synchronous HTTP API client |
| `aiohttp` | 3.10 | Asynchronous HTTP for background tasks |

---

## Architecture Highlights

- **`src/` layout** (PEP 517/518) — standard modern Python packaging
- **Shared deep core** — `StartupSession` and `Workspace` power CLI, REPL, and TUI equally with a single source of truth for analytics, filters, pagination, and `Event.display_fields()` detail rendering
- **Isolated external boundaries** — HTTP, clipboard, and process-mode launch ports defined in `ports.py`, tested end-to-end across 65 unit & Textual Pilot tests
- **TUI subprocess isolation** — launched from REPL via `os.forkpty()` with SIGWINCH forwarding to prevent terminal hangs
- **Zero-disruption persistence** — keeps existing JSON cache, session logs, saved filters, and HTTP client fully compatible
