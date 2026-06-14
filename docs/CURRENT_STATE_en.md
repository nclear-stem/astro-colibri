# Astro-Colibri — Current State

**Version:** 0.3.0
**Python:** 3.12+
**Conda Env:** acolibri

---

## Project Status: COMPLETE (All 8 Phases Done)

All eight development phases defined in `docs/process.md` are implemented, tested, and stable. The project is a production-ready astronomical REPL framework.

---

## Module Overview

| Module | Description | Lines |
|--------|-------------|-------|
| `cli.py` | Typer CLI entry point (`acolibri` command) | ~60 |
| `shell.py` | REPL kernel with mode switching, routing, TUI subprocess, background tasks | ~600 |
| `models.py` | `Event` dataclass — canonical internal representation | ~120 |
| `filters.py` | `EventFilter` with AND/OR/NOT, factory helpers (`by_type`, `by_field`, etc.) | ~140 |
| `client.py` | Sync + async API client (`fetch_latest`, `cone_search`, `validate_uid`) | ~180 |
| `renderers.py` | All Rich rendering — tables, panels, stats, banner, help | ~350 |
| `export.py` | XML (`ElementTree`) + JSON export to string/file | ~120 |
| `storage.py` | Cache load/save, session logs, saved filter pipeline | ~170 |
| `observer.py` | `ObservatoryLocation` dataclass, persisted to `data/observer.json` | ~80 |
| `taxonomy.py` | `Taxonomy` schema builder from filters + cached events | ~70 |
| `plugin.py` | `Plugin` base class + `PluginManager` with auto-discovery | ~80 |
| `util.py` | Shared helpers: `cached_events`, `find_event`, `option_value`, `parse_limit` | ~50 |
| `tui.py` | Textual 8.x TUI — 5 screens (`SchemaScreen`, `StatsScreen`, `ListBrowserScreen`, `EventListScreen`, `EventDetailScreen`) | ~450 |
| `tui_runner.py` | Standalone subprocess entry point for TUI | ~30 |

## Tests

**31 tests, all passing.**

| Test file | Tests | What it covers |
|-----------|-------|----------------|
| `test_models.py` | 9 | Event construction, `matches`, `has_field`, `display_fields`, `compact_row`, `normalize`, `is_empty`, `stringify` |
| `test_filters.py` | 10 | Factory functions, AND/OR/NOT operators, combined filters, identity, edge cases |
| `test_export.py` | 7 | JSON string/file, XML string/file, batch export, empty events |
| `test_observer.py` | 4 | Save/load/clear/defaults of observer location |

Run: `make test` or `pytest tests/`

## Architecture Decisions

- **`src/` layout** (PEP 517/518) — all source in `src/acolibri/`, tests import from installed package
- **Synchronous REPL** — only network/background ops use `asyncio` via `aiohttp`
- **TUI runs as subprocess** — launched via `_spawn_with_resize()` in `shell.py` (custom `os.forkpty()` + `select.select()` I/O loop + SIGWINCH forwarding)
- **Rendering in `renderers.py`**, routing in `shell.py` — data, display, and control layers are separated
- **`_paths.py`** — resolves `DATA_DIR`/`PROJECT_ROOT` with zero internal imports, breaking circular dependency chains
- **Widget IDs** in TUI use `[a-zA-Z0-9_-]` only (Textual constraint), index-based format (`s_types_0`, `el-5`)
- **Event type matching** uses `e.event_type.lower() == value.lower()` (reads `raw["type"]`), not `e.matches("type", value)`

## Key Features

- [x] Interactive REPL with mode switching (`acolibri>` / `schema>` / `stats>` / `help>`)
- [x] Rich terminal rendering (tables, panels, stats, help, banner)
- [x] Textual TUI (schema browser, stats browser, event list, event detail)
- [x] Event filtering with AND/OR/NOT operators
- [x] Session logging (structured `.json` + `.log`)
- [x] Filter pipeline (save/load/list/delete saved filters)
- [x] XML + JSON export
- [x] Cone search
- [x] Observer location management
- [x] Background async tasks (`bg start` / `bg status` / `bg cancel`)
- [x] Plugin system with auto-discovery
- [x] Extension hooks (`on_startup`, `before_command`, `after_command`)
- [x] 31 unit tests

## Known Limitations

- TUI runs as subprocess (not embedded in REPL) — intentional to avoid terminal hangs
- Event list capped at 200 items
- Cone search requires network access to Astro-COLIBRI API
- No SSH/remote deployment support
- No GUI/web interface
