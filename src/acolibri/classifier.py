"""Event classification into (group, subtype, observatory) tuples."""

from collections.abc import Collection

from .taxonomy import taxonomy


def classify(event, known_types: Collection[str] | None = None):
    """Classify an event dict into a (group, subtype, observatory) tuple.

    Uses the event type, observatory, and comment fields to determine
    the classification group and subtype.

    Args:
        event: Raw event dictionary.
        known_types: Optional collection of known event types; defaults to ``taxonomy.get_types()``.

    Returns:
        Tuple of (group, subtype, observatory).
    """
    event_type = event.get("type", "unknown")
    obs = event.get("observatory", "unknown")
    comment = str(event.get("comment") or "").lower()

    resolved_types = known_types if known_types is not None else taxonomy.get_types()

    if event_type not in resolved_types:
        return ("Unknown", "misc", obs)

    if event_type == "grb":
        if "short" in comment:
            return ("GRB", "short", obs)
        if "long" in comment:
            return ("GRB", "long", obs)
        return ("GRB", "unknown", obs)

    return (str(event_type).upper(), "general", obs)