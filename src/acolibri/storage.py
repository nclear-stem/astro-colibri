"""Disk persistence for cached events, session logs, and saved filters."""

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from ._paths import DATA_DIR

CACHE = DATA_DIR / "cache.json"
SAVED_FILTERS = DATA_DIR / "saved_filters.json"


def save(events):
    """Write events list to the cache JSON file."""
    DATA_DIR.mkdir(exist_ok=True)

    with CACHE.open("w") as f:
        json.dump(events, f, indent=2)


def load():
    """Read events from the cache JSON file; return [] if missing."""
    if not CACHE.exists():
        return []

    with CACHE.open() as f:
        return json.load(f)


def save_session_log(entries: list[dict[str, Any]]) -> Path:
    """Persist session log entries as JSON and a human-readable .log file. Returns the JSON path."""
    DATA_DIR.mkdir(exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    json_path = DATA_DIR / f"session_{timestamp}.json"
    with json_path.open("w") as f:
        json.dump(entries, f, indent=2, default=str)

    text_path = DATA_DIR / f"session_{timestamp}.log"
    with text_path.open("w") as f:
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


def list_session_logs() -> list[Path]:
    """Return sorted list of session JSON log paths (newest first)."""
    DATA_DIR.mkdir(exist_ok=True)
    return sorted(DATA_DIR.glob("session_*.json"), reverse=True)


def load_session_log(path: Path) -> list[dict[str, Any]]:
    """Load session log entries from the given JSON path; return [] if missing."""
    if not path.exists():
        return []
    with path.open() as f:
        return json.load(f)


def load_saved_filters() -> dict[str, dict]:
    """Load saved filters dict from disk; return {} if missing."""
    if not SAVED_FILTERS.exists():
        return {}
    with SAVED_FILTERS.open() as f:
        return json.load(f)


def save_filter(name: str, spec: dict) -> None:
    """Save or overwrite a named filter spec to disk."""
    DATA_DIR.mkdir(exist_ok=True)
    filters = load_saved_filters()
    filters[name] = spec
    with SAVED_FILTERS.open("w") as f:
        json.dump(filters, f, indent=2)


def delete_saved_filter(name: str) -> bool:
    """Delete a saved filter by name. Returns True if deleted, False if not found."""
    filters = load_saved_filters()
    if name not in filters:
        return False
    del filters[name]
    with SAVED_FILTERS.open("w") as f:
        json.dump(filters, f, indent=2)
    return True
