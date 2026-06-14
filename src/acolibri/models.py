"""Data models representing astronomical events from Astro-COLIBRI."""

import json
from dataclasses import dataclass
from typing import Any


SHOW_FIELDS = [
    "archive_id",
    "assoc",
    "astro_colibri_id",
    "broker",
    "broker_attributes",
    "classification",
    "comment",
    "confidential_observatory",
    "constellation",
    "dec",
    "discoverer_internal_name",
    "distance",
    "distance_error",
    "dm",
    "energy",
    "energy_time_url",
    "err",
    "event_display_url",
    "event_url",
    "extinction_ebv",
    "far",
    "follow_up",
    "gw_BBH",
    "gw_BNS",
    "gw_MassGap",
    "gw_NSBH",
    "gw_Noise",
    "gw_contours",
    "Parameter",
    "gw_hasNS",
    "gw_hasSSM",
    "gw_pipeline",
    "identifier",
    "image_urls",
    "instrument",
    "ivorn",
    "ivorn_history",
    "ivorn_time",
    "last_modified",
    "latest_lc_url",
    "lc_url",
    "longterm_lc_url",
    "map_areas",
    "observatory",
    "photometry",
    "pkt_ser_num",
    "ra",
    "redshift",
    "reference",
    "sed_url",
    "signalness",
    "significance",
    "simbad_link",
    "slew",
    "source_name",
    "sun_distance",
    "time",
    "timestamp",
    "transient_flux",
    "transient_flux_band",
    "transient_flux_error",
    "transient_flux_units",
    "trigger_id",
    "type",
    "unistellar_deeplink",
    "url",
    "url_name",
]


@dataclass(frozen=True)
class Event:
    """An immutable astronomical event with parsed fields from a raw dict."""

    raw: dict[str, Any]

    @classmethod
    def from_raw(cls, raw: dict[str, Any]) -> "Event":
        """Create an Event from a raw dictionary."""
        return cls(raw=raw)

    @property
    def name(self) -> str:
        """Return the event name, falling back to identifier or archive_id."""
        return str(
            self.raw.get("source_name")
            or self.raw.get("identifier")
            or self.raw.get("archive_id")
            or ""
        )

    @property
    def event_type(self) -> str:
        """Return the event type (e.g. GRB, GW, neutrino)."""
        return str(self.raw.get("type") or "unknown")

    @property
    def observatory(self) -> str:
        """Return the observatory name."""
        return str(self.raw.get("observatory") or "")

    @property
    def instrument(self) -> str:
        """Return the instrument name."""
        return str(self.raw.get("instrument") or "")

    @property
    def time(self) -> str:
        """Return the event time string."""
        return str(self.raw.get("time") or "")

    @property
    def comment(self) -> str:
        """Return the event comment."""
        return str(self.raw.get("comment") or "")

    def get(self, field: str, default: Any = None) -> Any:
        """Retrieve a raw field value by name."""
        return self.raw.get(field, default)

    def matches_type(self, event_type: str) -> bool:
        """Check if the event type matches a given type (case-insensitive)."""
        return self.event_type.lower() == event_type.lower()

    def matches(self, field: str, value: str) -> bool:
        """Check if a given field matches a value (case-insensitive)."""
        return str(self.raw.get(field) or "").lower() == value.lower()

    def has_field(self, field: str) -> bool:
        """Return True if the field is present and non-empty."""
        return not is_empty(self.raw.get(field))

    def display_fields(self) -> list[tuple[str, str]]:
        """Return non-empty (field_name, string_value) pairs for display."""
        fields = []

        for field in SHOW_FIELDS:
            value = self.raw.get(field)

            if is_empty(value):
                continue

            fields.append((field, stringify(value)))

        return fields

    def compact_row(self) -> tuple[str, str, str, str, str]:
        """Return a 5-tuple of (name, time, observatory, instrument, comment)."""
        return (
            self.name,
            self.time,
            self.observatory,
            self.instrument,
            self.comment,
        )


def normalize_events(events: list[dict[str, Any]]) -> list[Event]:
    """Convert a list of raw dicts to a list of Event objects."""
    return [Event.from_raw(event) for event in events]


def is_empty(value: Any) -> bool:
    """Return True if value is None, empty string, empty list, or empty dict."""
    return value is None or value == "" or value == [] or value == {}


def stringify(value: Any) -> str:
    """Convert a value to its string representation, JSON for dicts/lists."""
    if isinstance(value, (dict, list)):
        return json.dumps(value, indent=2, sort_keys=True)

    return str(value)
