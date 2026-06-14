# Astro-Colibri Development Roadmap

## Phase 1 — REPL Kernel Foundation
Goal:
Build the core interactive shell environment.

Tasks:
- Implement the base REPL loop
- Add dynamic prompts:
  - acolibri>
  - schema>
  - stats>
- Implement mode switching
- Add:
  - quit
  - help
  - ?
- Implement centralized command routing
- Add basic command parsing
- Add contextual error handling
- Implement session startup flow
- Add UID validation workflow

Recommended stack:
- Typer
- PromptToolkit
- Rich

Important notes:
- Keep everything synchronous
- Do NOT integrate Textual yet
- Focus only on shell stability

Estimated complexity:
Low to Medium

**Status: ✅ COMPLETE**
`cli.py` — Typer entry point; `shell.py` — `AstroShell` class with `PromptSession`, `FileHistory`, `AutoSuggestFromHistory`, `WordCompleter` per mode, styled `<HTML>` prompts per mode color; UID validation via `validate_uid()`; quit handler with save-prompt.

---

## Phase 2 — Event Data Model and Schema System
Goal:
Build the internal scientific event representation system.

Tasks:
- Create standardized event models
- Add:
  - dataclass
  - or Pydantic models
- Implement schema representation
- Add categorized metadata collections:
  - types
  - observatories
  - instruments
- Add filtering support
- Add schema navigation logic
- Implement extended show command fields
- Preserve full URL rendering

Important notes:
- Treat the event model as the canonical internal representation
- Keep rendering and data layers separated

Estimated complexity:
Medium

**Status: ✅ COMPLETE**
`models.py` — `Event` dataclass with `matches()`, `has_field()`, `display_fields()`; `filters.py` — `EventFilter` with AND/OR/NOT, factory functions (`by_type`, `by_observatory`, `by_instrument`, `by_field_contains`); `taxonomy.py` — `Taxonomy` schema builder from `filters.json` + cached events.

---

## Phase 3 — Logging and Session Persistence
Goal:
Add persistent shell behavior and session tracking.

Tasks:
- Implement structured session logging
- Save:
  - commands
  - timestamps
  - errors
  - mode transitions
- Add timestamped log files
- Save logs into:
  - data/
- Add command history support
- Add session restoration helpers

Important notes:
- Logging should never block the REPL
- Prepare for future async integration

Estimated complexity:
Low

**Status: ✅ COMPLETE**
`storage.py` — structured dict entries (timestamp, type, mode, command, details); dual `.json` + `.log` output; `list_session_logs()` / `load_session_log()` helpers; `log` / `history` commands in shell.

---

## Phase 4 — Rich Terminal Rendering
Goal:
Improve terminal visualization and output formatting.

Tasks:
- Add Rich tables
- Add colored prompts
- Add formatted show output
- Add panel rendering
- Add status indicators
- Add formatted help system
- Add structured statistics display

Important notes:
- Keep rendering modular
- Avoid mixing rendering logic with routing logic

Estimated complexity:
Medium

**Status: ✅ COMPLETE**
`renderers.py` — `render_event_detail` (10 categories, field/value/raw columns, highlighted URLs with `[link]`); `render_stats` (summary Header Panel); `render_help` (grouped Navigation/Data/Display/System); `render_event_table` (color-coded rows by type); `render_advanced_stats` (monthly bar charts, percentage breakdowns, sky coverage); `render_banner` (pyfiglet `ansi_shadow` font).

---

## Phase 5 — Textual TUI Integration
Goal:
Build interactive terminal dashboards and panel systems.

Tasks:
- Implement schema TUI panels
- Add keyboard navigation
- Add event selection interface
- Add stats dashboard
- Add multi-panel layouts
- Add reactive updates
- Add interactive browsing system

Recommended stack:
- Textual

Important notes:
- This phase is highly token-expensive
- TUI state management becomes significantly more complex
- Expect debugging overhead

Estimated complexity:
High

**Status: ✅ COMPLETE**
`tui.py` — `AstroTUIApp(App)` with 5 screens: `SchemaScreen` (3-column ListView by type/obs/instrument), `StatsScreen` (summary + 3 interactive ListViews with counts), `ListBrowserScreen` (type→event→detail drill-down), `EventListScreen` (DataTable with zebra stripes, 3 columns, 200-event cap), `EventDetailScreen` (DataTable field/value display). All use Textual 8.x patterns with CSS class var, `height: 1fr`, `ListItem compact`. TUI launched via `tui` command in `shell.py` using `_spawn_with_resize()` (custom `os.forkpty()` + `select.select()` + SIGWINCH forwarding).

---

## Phase 6 — Async Event and Background Task System
Goal:
Support asynchronous scientific workflows.

Tasks:
- Add asynchronous API requests
- Add background event fetching
- Add live updates
- Add async-safe logging
- Add task queue handling
- Add non-blocking shell operations

Recommended stack:
- asyncio

Important notes:
- Do NOT introduce async too early
- Only asyncify network and background operations
- Avoid turning the entire REPL into async unnecessarily

Estimated complexity:
High

**Status: ✅ COMPLETE**
`client.py` — `async_fetch_latest()` and `async_validate_uid()` via `aiohttp`; `shell.py` — background task infrastructure (`bg start` / `bg status` / `bg cancel`) using `asyncio.get_event_loop().run_in_executor()` for concurrent fetch tasks, `update --async` flag.

---

## Phase 7 — Export and Scientific Workflow Features
Goal:
Transform the shell into a complete scientific workflow environment.

Tasks:
- Add XML export
- Add JSON export
- Add batch save support
- Add cone search
- Add observer location management
- Add filtering pipelines
- Add advanced event statistics
- Add scientific query workflows

Estimated complexity:
Medium to High

**Status: ✅ COMPLETE**
`export.py` — XML via `ElementTree` + `lxml` prettify, JSON via `json.dump`; `observer.py` — `ObservatoryLocation` dataclass persisted to `data/observer.json`; `client.py` — `cone_search(ra, dec, radius)`; `storage.py` — `save_filter()` / `load_saved_filters()` / `delete_saved_filter()`; `renderers.py` — `render_advanced_stats()` (monthly distribution bar charts, percentage breakdowns, sky coverage); `shell.py` — handlers for `export`, `save`, `cone-search`, `observer`, `query`; `filter --save/--load/--list` pipeline support.

---

## Phase 8 — Stability, Refactoring, and Extensibility
Goal:
Prepare the framework for long-term maintenance and future expansion.

Tasks:
- Refactor duplicated logic
- Improve modularity
- Add plugin architecture
- Add extension hooks
- Improve command routing abstraction
- Add testing infrastructure
- Improve error recovery
- Optimize TUI responsiveness

Important notes:
- Prioritize maintainability over feature count
- Keep the architecture modular

Estimated complexity:
Very High

**Status: ✅ COMPLETE**
Dead files removed (`query.py`, `schema.py`); `util.py` created (`cached_events()`, `find_event()`, `option_value()`, `parse_limit()`); `plugin.py` created (`Plugin` base class, `PluginManager` with auto-discovery, `on_startup/before_command/after_command` hooks); 31 unit tests across 4 test files; project restructured to `src/` layout (PEP 517/518); `_paths.py` for shared DATA_DIR/PROJECT_ROOT; TUI subprocess terminal hang fixed with `_spawn_with_resize()`; banner added; all screens rewritten with proper Textual 8.x patterns (DataTable, zebra_stripes, CSS class var, index-based IDs).

---

# Next Milestone

All 8 phases complete. See `CURRENT_STATE.md` for current status and `TODO.md` for future roadmap.

---

# Recommended Development Workflow

For every major milestone:

1. Update:
   - document.md
   - CURRENT_STATE.md
   - TODO.md

2. Create git checkpoints:
bash git commit -m "implemented repl core" 

3. Resume Codex sessions using:
bash codex continue 

4. Restore project context with:
text Read document.md and CURRENT_STATE.md before continuing. 

---

# Important Engineering Recommendations

- Do not generate the entire project in one step
- Build incrementally
- Keep architecture modular
- Separate:
  - routing
  - rendering
  - data
  - state management
- Avoid early async complexity
- Treat Textual integration as a later-stage system
- Use the specification document as persistent external memory