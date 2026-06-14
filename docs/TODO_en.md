# Astro-Colibri — Future Roadmap

> All 8 core phases are complete. This file tracks future enhancements and optimizations.

## Short-Term

- [ ] **Lint & type checking** — configure `ruff` and `mypy`, add `make lint` / `make typecheck` targets
- [ ] **CI pipeline** — GitHub Actions for `pytest` on push/PR
- [ ] **Multi-package export format** — allow simultaneous XML+JSON export in one command
- [ ] **Cone search result table** — display cone search results as a Rich table in REPL
- [ ] **Event list pagination** — extend beyond 200-item cap with scrollable pages

## Medium-Term

- [ ] **SSH / remote server support** — query remote Astro-COLIBRI instances
- [ ] **Light-curve visualization** — inline ASCII or external plot (matplotlib)
- [ ] **Multi-observatory filter combining** — cross-match events from multiple observatories
- [ ] **Plugin marketplace** — registry for community plugins
- [ ] **Caching improvements** — incremental cache updates, cache eviction policy
- [ ] **TUI embedded mode** — re-evaluate embedding TUI as an applet within the REPL (if Textual + PromptToolkit compatibility improves)

## Long-Term

- [ ] **Web interface** — Flask/FastAPI web dashboard wrapping the same data layer
- [ ] **Database backend** — SQLite/PostgreSQL for persistent event storage (replace JSON cache)
- [ ] **Alert system** — watch for new events matching user-defined criteria
- [ ] **Cross-match engine** — correlate events across catalogues (SIMBAD, TNS, etc.)
- [ ] **Machine learning integration** — classification models for transient event type prediction
- [ ] **Documentation site** — dedicated docs website with tutorials and API reference

## Infrastructure

- [ ] **Pre-commit hooks** — ruff, mypy, pytest before every commit
- [ ] **Release automation** — `bumpversion` + `twine publish` workflow
- [ ] **Coverage reporting** — `pytest-cov` with target ≥ 80%
- [ ] **Benchmark suite** — profile REPL startup time, cache load, TUI render speed
