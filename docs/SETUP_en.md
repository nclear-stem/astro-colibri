# Environment Setup Guide

## System Requirements

- macOS / Linux
- Python 3.12+
- conda or pip

---

## Method 1: conda Environment (Recommended)

```bash
# 1. Create environment
conda create -n acolibri python=3.12 -y
conda activate acolibri

# 2. Install dependencies (6 core packages)
pip install typer>=0.15 prompt-toolkit>=3.0 rich>=13.0 \
            textual>=2.0 requests>=2.32 aiohttp>=3.10

# 3. Install the project itself
cd /path/to/astro_Colibri
pip install -e .

# 4. Set UID (obtain from https://astro-colibri.science)
export COLIBRI_UID="your_uid_here"

# 5. Launch
acolibri
```

## Method 2: pip venv

```bash
python3.12 -m venv acolibri-env
source acolibri-env/bin/activate
pip install -e /path/to/astro_Colibri
export COLIBRI_UID="your_uid_here"
acolibri
```

---

## Dependency List

A total of **6 third-party packages** (all defined in `pyproject.toml`):

| Package | Minimum Version | Purpose |
|---------|-----------------|---------|
| `typer` | 0.15 | CLI entry point (`acolibri update --days 30`, etc.) |
| `prompt-toolkit` | 3.0 | REPL interaction (command history, auto-completion, colored prompts) |
| `rich` | 13.0 | Terminal rendering (tables, panels, colors, statistical charts) |
| `textual` | 2.0 | TUI interface (`tui schema / stats / list`) |
| `requests` | 2.32 | Synchronous HTTP requests (`update`, `cone-search`, `validate_uid`) |
| `aiohttp` | 3.10 | Asynchronous HTTP requests (`bg start` background tasks) |

> **Does not include** pyfiglet / numpy / pandas / matplotlib / scipy and other scientific computing packages.

---

## Development Environment (Optional)

For running tests and code checks:

```bash
pip install pytest>=8.0 ruff>=0.6

# Run tests
pytest tests/ -v        # 31 tests, all passing

# Code linting
ruff check src/acolibri/ tests/

# Or one-command setup
make install-dev   # Install all dev dependencies
make test          # Run tests
make lint          # Code linting
```

---

## Verify Installation

After launching, run the following commands to verify functionality:

```bash
acolibri> update --days 7          # API connectivity
acolibri> stats                     # Rendering system
acolibri> tui schema                # TUI interface
acolibri> cone-search --ra 348.39 --dec 4.33 --radius 0.5  # Cone search
acolibri> filter --type grb         # Filtering system
acolibri> export --format xml       # Export system
acolibri> help                      # Help system
```

---

## Frequently Asked Questions

**Q: Got `ModuleNotFoundError: No module named 'acolibri'`**

A: You did not run `pip install -e .`. The project uses a `src/` layout (PEP 517) and must be installed before Python can find it.

```bash
pip install -e /path/to/astro_Colibri
```

**Q: Login shows UID is invalid**

A: Make sure a valid `COLIBRI_UID` environment variable is set, or pass it at startup:

```bash
acolibri --uid "your_uid_here"
```

You can also paste the UID when prompted at startup.

**Q: TUI interface won't start or is unresponsive**

A: TUI runs in a subprocess and requires a terminal that supports PTY. Ensure `textual>=2.0` is installed. If you don't need TUI at all, `textual` can be omitted (only the `tui` command will be unavailable).
