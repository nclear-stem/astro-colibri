"""Event classification into (group, subtype, observatory) tuples."""

from .taxonomy import taxonomy


def classify(event):
    """Classify an event dict into a (group, subtype, observatory) tuple.

    Uses the event type, observatory, and comment fields to determine
    the classification group and subtype.

    Args:
        event: Raw event dictionary.

    Returns:
        Tuple of (group, subtype, observatory).
    """
    event_type = event.get("type", "unknown")
    obs = event.get("observatory", "unknown")
    comment = event.get("comment", "").lower()

    known_types = taxonomy.get_types()

    if event_type not in known_types:
        return ("Unknown", "misc", obs)

    if event_type == "grb":
        if "short" in comment:
            return ("GRB", "short", obs)
        if "long" in comment:
            return ("GRB", "long", obs)
        return ("GRB", "unknown", obs)

    return (event_type.upper(), "general", obs)