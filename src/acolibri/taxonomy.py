"""Taxonomy schema for event types, observatories, and instruments."""

import json
from pathlib import Path
from typing import Any

from .models import Event
from ._paths import DATA_DIR

FILTERS = DATA_DIR / "filters.json"
CACHE = DATA_DIR / "cache.json"


class Taxonomy:
    """Loads and provides taxonomy values (types, observatories, instruments) from filter definitions."""

    def __init__(self, path: Path = FILTERS):
        """Initialize with a path to the filters JSON file and load its data."""
        self.path = path
        self.data = self._load()

    def _load(self):
        """Load taxonomy data from the JSON file at self.path."""
        if not self.path.exists():
            return {}

        with self.path.open() as f:
            return json.load(f)

    def get_schema(self, events: list[Event] | None = None) -> dict[str, list[str]]:
        """Return a dict of known types, observatories, and instrument lists."""
        return {
            "types": self.get_types(events),
            "observatories": self.get_observatories(events),
            "instruments": self.get_instruments(events),
        }

    def get_schema_with_counts(
        self, events: list[Event] | None = None
    ) -> dict[str, dict[str, int]]:
        """Return a dict mapping types/observatories/instruments to their event counts."""
        types = self._counted("type", events)
        observatories = self._counted("observatory", events)
        instruments = self._counted("instrument", events)
        return {
            "types": types,
            "observatories": observatories,
            "instruments": instruments,
        }

    def get_types(self, events: list[Event] | None = None) -> list[str]:
        """Return the list of known event types."""
        return self._extract_values("type", events)

    def get_observatories(self, events: list[Event] | None = None) -> list[str]:
        """Return the list of known observatories."""
        return self._extract_values("observatory", events)

    def get_instruments(self, events: list[Event] | None = None) -> list[str]:
        """Return the list of known instruments."""
        return self._extract_values("instrument", events)

    def _extract_values(self, key: str, events: list[Event] | None = None) -> list[str]:
        """Collect unique values for a key from filters and optionally events."""
        values: list[str] = []

        def add(value: Any) -> None:
            """Append value to list if non-empty and not already present."""
            if value is None or value == "" or value in values:
                return
            values.append(str(value))

        self._extract_from_filters(key, add)
        if events:
            self._extract_from_events(key, events, add)

        return values

    def _extract_from_filters(self, key: str, add: Any) -> None:
        """Walk the JSON filter tree and collect values matching the given key."""
        direct_values = self.data.get(key)

        if isinstance(direct_values, list):
            for item in direct_values:
                add(item.get("value") if isinstance(item, dict) else item)
            return

        def walk(node: Any) -> None:
            """Recursively search filter tree nodes for matching field/value pairs."""
            if isinstance(node, dict):
                if node.get("field") == key and "value" in node:
                    add(node["value"])
                for value in node.values():
                    walk(value)
            elif isinstance(node, list):
                for item in node:
                    walk(item)

        walk(self.data)

    def _extract_from_events(self, key: str, events: list[Event], add: Any) -> None:
        """Collect field values from a list of events."""
        for event in events:
            add(event.get(key))

    def _counted(self, key: str, events: list[Event] | None) -> dict[str, int]:
        """Count occurrences of each value for a field across events, including known zero-counts."""
        from collections import Counter

        values = Counter()
        for event in (events or []):
            val = event.get(key)
            if val and str(val).strip():
                values[str(val)] += 1

        known = self._extract_values(key)
        for v in known:
            if v not in values:
                values[v] = 0

        return dict(values.most_common())


taxonomy = Taxonomy()
