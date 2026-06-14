# Astro-Colibri Astronomical REPL Framework

<!--Screenshot -->

<div align="center">

# Astro-Colibri

An interactive astronomical REPL system

<img src="./docs/screenshots/repl.png" width="800">

<img src="./docs/screenshots/tui.png" width="800">

</div>

An interactive scientific shell environment for querying, browsing, analyzing,
and exporting astronomical transient event data through a hybrid REPL/TUI interface.

<!--Badges -->
![Python](https://img.shields.io/badge/python-3.12+-blue)
![Tests](https://img.shields.io/badge/tests-31%20passing-brightgreen)
![License](https://img.shields.io/badge/license-MIT-green)

**Version:** 0.3.0 | **Python:** 3.12+ | **Tests:** 31/31 passing

---

## Quick Start

```bash
# 1. Create environment
conda create -n acolibri python=3.12 -y
conda activate acolibri

# 2. Install
pip install /path/to/astro_Colibri

# 3. Run REPL
acolibri

# or one-shot commands
acolibri update --days 30
acolibri stats
acolibri tree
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
| `tui` | Launch Textual TUI (schema / stats / list) |
| `log` / `history` | View session log or browse saved logs |
| `help` / `?` | List all commands with descriptions |
| `quit` | Exit the REPL |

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
| **TUI** | Textual 8.x: 5 screens, DataTable with zebra stripes, clipboard copy (row/all) |
| **API** | Sync + async HTTP, cone search, UID validation, background tasks |
| **Persistence** | Cache JSON, session logs (`.json` + `.log`), saved filters, observer location |
| **Extensibility** | Plugin system with auto-discovery, 3 extension hooks (`on_startup`, `before_command`, `after_command`) |

---

## Project Structure

```
astro_Colibri/
├── src/acolibri/         # Package source (19 modules, 266/266 documented)
│   ├── cli.py            # Typer CLI entry point
│   ├── shell.py          # REPL kernel (AstroShell)
│   ├── models.py         # Event data model (Event dataclass)
│   ├── filters.py        # Filter system (EventFilter + factories)
│   ├── client.py         # API client (sync + async, cone search)
│   ├── renderers.py      # Rich terminal rendering (15 functions)
│   ├── export.py         # XML/JSON export
│   ├── storage.py        # Cache, session logs, saved filters
│   ├── observer.py       # Observer location management
│   ├── taxonomy.py       # Schema taxonomy builder
│   ├── plugin.py         # Plugin architecture (Plugin + PluginManager)
│   ├── util.py           # Shared utilities
│   ├── tui.py            # Textual TUI (5 screens, 40 docstrings)
│   ├── tui_runner.py     # TUI subprocess launcher
│   ├── commands.py       # Command registry
│   ├── classifier.py     # Event classification
│   ├── _paths.py         # Path resolution (DATA_DIR, PROJECT_ROOT)
│   ├── __init__.py       # Package init (__version__)
│   └── __main__.py       # python -m entry point
├── tests/                # 31 unit tests (all passing)
├── docs/                 # Bilingual documentation (14 files)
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
make test            # Run 31 unit tests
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
- **Synchronous REPL** — async used only for network/background operations
- **TUI subprocess** — isolated via `os.forkpty()` with SIGWINCH forwarding to avoid terminal hangs
- **Separation of concerns** — `renderers.py` (display) / `shell.py` (routing) / `models.py` (data)
- **100% docstring coverage** — 266/266 functions, classes, and modules documented
