"""Disk persistence for cached events, session logs, and saved filters."""

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from ._paths import DATA_DIR

CACHE = DATA_DIR / "cache.json"
SAVED_FILTERS = DATA_DIR / "saved_filters.json"


def cache_file(data_dir: Path | None = None) -> Path:
    """Return the path to the events cache JSON file."""
    return (data_dir / "cache.json") if data_dir is not None else CACHE


def saved_filters_file(data_dir: Path | None = None) -> Path:
    """Return the path to the saved filters JSON file."""
    return (data_dir / "saved_filters.json") if data_dir is not None else SAVED_FILTERS


def _resolve_dir(data_dir: Path | None) -> Path:
    """Return the active data directory, defaulting to DATA_DIR."""
    return data_dir if data_dir is not None else DATA_DIR


def save(events, data_dir: Path | None = None):
    """Write events list to the cache JSON file."""
    target_dir = _resolve_dir(data_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    target = cache_file(data_dir)

    with target.open("w", encoding="utf-8") as f:
        json.dump(events, f, indent=2)


def load(data_dir: Path | None = None):
    """Read events from the cache JSON file; return [] if missing."""
    target = cache_file(data_dir)
    if not target.exists():
        return []

    with target.open(encoding="utf-8") as f:
        return json.load(f)


def save_session_log(entries: list[dict[str, Any]], data_dir: Path | None = None) -> Path:
    """Persist session log entries as JSON and a human-readable .log file. Returns the JSON path."""
    target_dir = _resolve_dir(data_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    json_path = target_dir / f"session_{timestamp}.json"
    with json_path.open("w", encoding="utf-8") as f:
        json.dump(entries, f, indent=2, default=str)

    text_path = target_dir / f"session_{timestamp}.log"
    with text_path.open("w", encoding="utf-8") as f:
        for entry in entries:
            ts = entry.get("timestamp", "")
            typ = entry.get("type", "")
            mode = entry.get("mode", "")
            cmd = entry.get("command", "")
            details = entry.get("details", "")
            line = f"[{ts}] {typ:12s} {mode:>10s} | {cmd}"
            if details:
                line += f"  — {details}"
            f.write(line.rstrip() + "\n")

    return json_path


def list_session_logs(data_dir: Path | None = None) -> list[Path]:
    """Return sorted list of session JSON log paths (newest first)."""
    target_dir = _resolve_dir(data_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    return sorted(target_dir.glob("session_*.json"), reverse=True)


def load_session_log(path: Path) -> list[dict[str, Any]]:
    """Load session log entries from the given JSON path; return [] if missing."""
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def load_saved_filters(data_dir: Path | None = None) -> dict[str, dict]:
    """Load saved filters dict from disk; return {} if missing."""
    target = saved_filters_file(data_dir)
    if not target.exists():
        return {}
    with target.open(encoding="utf-8") as f:
        return json.load(f)


def save_filter(name: str, spec: dict, data_dir: Path | None = None) -> None:
    """Save or overwrite a named filter spec to disk."""
    target_dir = _resolve_dir(data_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    filters = load_saved_filters(data_dir=data_dir)
    filters[name] = spec
    with saved_filters_file(data_dir).open("w", encoding="utf-8") as f:
        json.dump(filters, f, indent=2)


def delete_saved_filter(name: str, data_dir: Path | None = None) -> bool:
    """Delete a saved filter by name. Returns True if deleted, False if not found."""
    filters = load_saved_filters(data_dir=data_dir)
    if name not in filters:
        return False
    del filters[name]
    with saved_filters_file(data_dir).open("w", encoding="utf-8") as f:
        json.dump(filters, f, indent=2)
    return True
