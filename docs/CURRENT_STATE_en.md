# Astro-Colibri — Current State

**Version:** 0.3.0 (UI Redesign Complete)
**Python:** 3.12+ (tested on 3.12.14, conda env `acolibri`)
**Textual:** 8.2.8 (declared `textual>=2.0` in `pyproject.toml`)

---

## Project Status: UI Redesign Complete (PR-01 through PR-06)

Astro-Colibri now provides a full-screen unified startup flow (`Welcome` with randomly selected multi-theme animated ASCII banners `Constellation Lettering` / `Particle Rain Lettering` -> `API Credentials` -> `6-Step Real Initialization` -> `Mode Selection`), equal CLI REPL and full-featured Textual TUI entrypoints, shared deep `StartupSession` and `Workspace` modules, full pagination in Event Explorer, 100%-fidelity `Event.display_fields()` Event Detail, Command Palette (`Ctrl+P`), and responsive 3-tier layouts.

No HTTP client rewrite, SQLite migration, or performance-specific refactor was performed in this phase ("UI First, Performance Later").

---

## Module Overview

| Module | Role |
|--------|------|
| `cli.py` | Typer CLI composition root (`create_cli_app`), unified startup routing (`--mode`, `--uid`, `repl`, `tui`, non-TTY safety), and all one-shot commands |
| `startup.py` | `StartupSession` state machine, 4-state connection classification (`CONNECTED`, `OFFLINE_CACHED`, `OFFLINE_NO_CACHE`, `UID_REJECTED`), 6-step real initialization |
| `workspace.py` | Deep application module shared equally by CLI, REPL, and TUI (paginated queries, `EventDetail`, canonical analytics/taxonomy, AND/OR/NOT filters, cone search, updates, export/save, observer, tasks, UID-scrubbed session history) |
| `ports.py` | Category-4 external ports and production adapters (`ColibriClientPort`, `ClipboardPort`, `ModeLauncherPort`) |
| `_analytics.py` / `_detail.py` / `_filter_codec.py` / `_tasks.py` / `_redact.py` | Internal implementation helpers shared across `Workspace` and `renderers.py` |
| `shell.py` | Prompt-toolkit REPL kernel (accepts pre-authenticated `Workspace`, preserves history, completion, hooks, and PTY-isolated TUI subprocess launch) |
| `tui/` | Full Textual TUI package (`wizard.py`, `app.py`, `navigation.py`, `messages.py`, `widgets/` including multi-theme `animated_banner.py`, `screens/` for all 10 workspace sections + Settings & Help + full-fidelity `EventDetailScreen`) |
| `tui_runner.py` | Standalone subprocess TUI launcher preserving REPL PTY isolation and `--events` compatibility |
| `models.py` / `filters.py` / `client.py` / `export.py` / `storage.py` / `observer.py` / `taxonomy.py` / `classifier.py` / `plugin.py` / `renderers.py` / `commands.py` / `util.py` / `_paths.py` | Existing domain, persistence, HTTP, and rendering modules (formats & HTTP client unchanged) |

---

## Tests

**65 tests, all passing** (verified in conda env `acolibri`, Python 3.12.14, pytest 9.1.1):

| Test File | Tests | Coverage |
|-----------|-------|----------|
| `tests/test_models.py` | 10 | Event construction, matching, `display_fields()`, `compact_row()`, `normalize_events()`, helpers |
| `tests/test_filters.py` | 10 | Filter factories, `&` / `|` / `~` operators, composition |
| `tests/test_export.py` | 7 | JSON & XML string/file export, empty export |
| `tests/test_observer.py` | 4 | Observer save/load/clear/defaults |
| `tests/test_startup_and_cli.py` | 15 | 4-state UID semantics, `HttpColibriAdapter`, UID precedence, 6-step init (no auto-update), CLI routing, non-TTY safety, one-shot regression, multi-theme animated Welcome banner & Textual Pilot wizard flows |
| `tests/test_event_detail_fidelity.py` | 3 | 3-tier responsive layout, >200 event pagination & context retention, 100% `Event.display_fields()` fidelity, grouped bijection, Copy Row & Copy All |
| `tests/test_workspace_core.py` | 5 | Analytics CLI/TUI parity, AND/OR/NOT + legacy `saved_filters.json` compatibility, Cone Search validation/cache update, cooperative background task cancel/completion/conflict, observer validation, overwrite protection, UID log redaction & `.repl_history` safety |
| `tests/test_tui_workflows.py` | 3 | End-to-end Textual Pilot workflows across Scientific Search, Taxonomy, Analytics, Data Management, Observer, Task Manager, Saved Filters, Session & History, Command Palette (`Ctrl+P`), Settings, Help (`F1`), and focus-safe keybindings |
| `tests/test_login_persistence.py` | 8 | One-time vs. remembered login: 0600 atomic credential storage, UID precedence (`--uid` > env > saved), only verified UIDs persisted (never rejected/offline), quick sign-in from Welcome, forget/logout via wizard, Workspace, and `acolibri logout`, saved login reused by `--mode` and `update` |

Note: `ruff` and `mypy` are not installed in the `acolibri` conda environment; syntax/AST checks were run via `python -m compileall`.

---

## Known Limitations

- The remembered login (`data/.credentials.json`) is stored as plain JSON protected by owner-only `0600` permissions and `.gitignore`, not by the OS keychain. Use One-time login on shared machines.
- Background task cancellation remains cooperative (post-fetch discard) because underlying `client.py` HTTP transport was intentionally left unchanged in this phase.
- Clipboard uses existing `pbcopy` integration (gracefully reports unavailable if `pbcopy` is absent).
- Local persistence remains JSON-based under `data/` (SQLite/indexing and HTTP pooling are deferred to the performance phase).
- Cone search and cache updates require connectivity to Astro-COLIBRI with a verified UID.
