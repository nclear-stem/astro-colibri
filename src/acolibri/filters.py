"""Filtering system for Event objects using composable predicates."""

from collections.abc import Callable
from typing import Any

from .models import Event


Predicate = Callable[[Event], bool]


class EventFilter:
    """A composable filter that wraps a predicate function for Event matching."""

    def __init__(self, predicate: Predicate, label: str = ""):
        """Initialize filter with a callable predicate and optional label."""
        self.predicate = predicate
        self.label = label

    def __call__(self, event: Event) -> bool:
        """Evaluate the filter against an event."""
        return self.predicate(event)

    def __and__(self, other: "EventFilter") -> "EventFilter":
        """Combine two filters with logical AND."""
        return EventFilter(
            predicate=lambda e: self(e) and other(e),
            label=f"({self.label} AND {other.label})",
        )

    def __or__(self, other: "EventFilter") -> "EventFilter":
        """Combine two filters with logical OR."""
        return EventFilter(
            predicate=lambda e: self(e) or other(e),
            label=f"({self.label} OR {other.label})",
        )

    def __invert__(self) -> "EventFilter":
        """Negate the filter with logical NOT."""
        return EventFilter(
            predicate=lambda e: not self(e),
            label=f"NOT ({self.label})",
        )


def by_field(field: str, value: str) -> EventFilter:
    """Create a filter that matches events where field equals value (case-insensitive)."""
    def _match(event: Event) -> bool:
        """Check if event field matches value (case-insensitive)."""
        return str(event.get(field) or "").lower() == value.lower()

    return EventFilter(_match, label=f"{field} == {value}")


def by_type(event_type: str) -> EventFilter:
    """Create a filter matching events of a given type."""
    return by_field("type", event_type)


def by_observatory(observatory: str) -> EventFilter:
    """Create a filter matching events from a given observatory."""
    return by_field("observatory", observatory)


def by_instrument(instrument: str) -> EventFilter:
    """Create a filter matching events from a given instrument."""
    return by_field("instrument", instrument)


def by_archive_id(archive_id: str) -> EventFilter:
    """Create a filter matching events by archive ID."""
    return by_field("archive_id", archive_id)


def by_astro_colibri_id(astro_colibri_id: str) -> EventFilter:
    """Create a filter matching events by Astro-COLIBRI ID."""
    return by_field("astro_colibri_id", astro_colibri_id)


def by_identifier(identifier: str) -> EventFilter:
    """Create a filter matching events by identifier."""
    return by_field("identifier", identifier)


def by_name(name: str) -> EventFilter:
    """Create a filter matching events by display name (case-insensitive)."""
    def _match(event: Event) -> bool:
        """Check if event name matches (case-insensitive)."""
        return event.name.lower() == name.lower()

    return EventFilter(_match, label=f"name == {name}")


def by_field_contains(field: str, substring: str) -> EventFilter:
    """Create a filter matching events where field contains the substring (case-insensitive)."""
    def _match(event: Event) -> bool:
        """Check if event field contains substring (case-insensitive)."""
        return substring.lower() in str(event.get(field) or "").lower()

    return EventFilter(_match, label=f"{field} contains {substring}")


def filter_events(events: list[Event], *filters: EventFilter) -> list[Event]:
    """Apply one or more filters to a list of events, combining them with AND."""
    if not filters:
        return events

    combined = filters[0]
    for f in filters[1:]:
        combined = combined & f

    return [e for e in events if combined(e)]
