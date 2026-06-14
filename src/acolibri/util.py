"""Utility functions for event lookups and argument parsing."""

from .models import Event, normalize_events
from .storage import load


def cached_events() -> list[Event]:
    """Load and normalise all cached events."""
    return normalize_events(load())


def find_event(events: list[Event], name: str) -> Event | None:
    """Find an event by exact match on name, identifier, archive_id, or astro_colibri_id.

    Args:
        events: List of events to search.
        name: Search string (case-insensitive).

    Returns:
        The matching event, or *None* if not found.
    """
    needle = name.lower()
    for event in events:
        identifiers = [
            event.name,
            str(event.get("identifier") or ""),
            str(event.get("archive_id") or ""),
            str(event.get("astro_colibri_id") or ""),
        ]
        if any(identifier.lower() == needle for identifier in identifiers):
            return event
    return None


def option_value(args: list[str], index: int, key: str) -> str | None:
    """Return the argument immediately following *key* at *index*, or None."""
    if index + 1 >= len(args):
        return None
    return args[index + 1]


def parse_limit(args: list[str], default: int = 20) -> int:
    """Extract ``--limit`` or ``-n`` value from *args*, falling back to *default*."""
    if not args:
        return default
    for i, arg in enumerate(args):
        if arg in ("--limit", "-n") and i + 1 < len(args):
            return int(args[i + 1])
    return default
