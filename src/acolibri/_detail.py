"""Internal Event Detail projection preserving 100% ``Event.display_fields()`` fidelity."""

from __future__ import annotations

from dataclasses import dataclass

from .models import Event

FIELD_GROUPS: dict[str, list[str]] = {
    "Identification": [
        "source_name",
        "identifier",
        "archive_id",
        "astro_colibri_id",
        "discoverer_internal_name",
        "ivorn",
        "ivorn_history",
        "ivorn_time",
        "trigger_id",
        "pkt_ser_num",
        "name",
    ],
    "Classification": [
        "type",
        "classification",
        "broker",
        "broker_attributes",
    ],
    "Observatory": [
        "observatory",
        "confidential_observatory",
        "instrument",
    ],
    "Coordinates": [
        "ra",
        "dec",
        "err",
        "constellation",
        "slew",
    ],
    "Time": [
        "time",
        "timestamp",
        "last_modified",
    ],
    "Distance & Redshift": [
        "distance",
        "distance_error",
        "redshift",
        "dm",
        "sun_distance",
        "extinction_ebv",
    ],
    "Flux & Energy": [
        "transient_flux",
        "transient_flux_band",
        "transient_flux_error",
        "transient_flux_units",
        "energy",
        "energy_time_url",
    ],
    "Gravitational Waves": [
        "gw_BBH",
        "gw_BNS",
        "gw_MassGap",
        "gw_NSBH",
        "gw_Noise",
        "gw_contours",
        "gw_hasNS",
        "gw_hasSSM",
        "gw_pipeline",
        "far",
        "signalness",
        "significance",
        "map_areas",
    ],
    "Links & References": [
        "event_url",
        "event_display_url",
        "lc_url",
        "latest_lc_url",
        "longterm_lc_url",
        "sed_url",
        "simbad_link",
        "image_urls",
        "url",
        "url_name",
        "reference",
        "unistellar_deeplink",
    ],
    "Other": [
        "assoc",
        "comment",
        "follow_up",
        "photometry",
        "Parameter",
    ],
}

URL_FIELDS: frozenset[str] = frozenset(
    {
        "event_url",
        "event_display_url",
        "lc_url",
        "latest_lc_url",
        "longterm_lc_url",
        "sed_url",
        "simbad_link",
        "image_urls",
        "url",
        "unistellar_deeplink",
        "energy_time_url",
    }
)


@dataclass(frozen=True)
class FieldGroup:
    """A semantic group of ``(field_name, string_value)`` pairs."""

    name: str
    fields: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class EventDetail:
    """Canonical event detail model mirroring ``Event.display_fields()`` without loss.

    Invariants:
        * ``list(fields) == list(event.display_fields())`` (exact count, names, order, values).
        * Flattening ``groups`` contains the exact same ``(field, value)`` pairs as ``fields``.
    """

    event: Event
    fields: tuple[tuple[str, str], ...]
    groups: tuple[FieldGroup, ...]
    url_fields: frozenset[str]
    summary: tuple[tuple[str, str], ...]

    def format_row(self, index: int) -> str:
        """Format a single field-value row as tab-separated text for clipboard copy."""
        field, value = self.fields[index]
        return f"{field}\t{value}"

    def format_all(self) -> str:
        """Format all field-value rows as tab-separated lines for clipboard copy."""
        return "\n".join(f"{field}\t{value}" for field, value in self.fields)


def build_event_detail(event: Event) -> EventDetail:
    """Build an ``EventDetail`` directly from ``event.display_fields()``."""
    fields = tuple(event.display_fields())
    by_group: dict[str, list[tuple[str, str]]] = {}
    ungrouped: list[tuple[str, str]] = []

    for field, value in fields:
        placed = False
        for group_name, group_fields in FIELD_GROUPS.items():
            if field in group_fields:
                by_group.setdefault(group_name, []).append((field, value))
                placed = True
                break
        if not placed:
            ungrouped.append((field, value))

    groups: list[FieldGroup] = []
    for group_name in FIELD_GROUPS:
        entries = list(by_group.get(group_name, ()))
        if group_name == "Other" and ungrouped:
            entries.extend(ungrouped)
            ungrouped = []
        if entries:
            groups.append(FieldGroup(name=group_name, fields=tuple(entries)))

    if ungrouped:
        groups.append(FieldGroup(name="Other", fields=tuple(ungrouped)))

    summary_pairs: list[tuple[str, str]] = [
        ("Name", event.name or "(unnamed)"),
        ("Type", event.event_type),
    ]
    if event.time:
        summary_pairs.append(("Time", event.time))
    if event.observatory:
        summary_pairs.append(("Observatory", event.observatory))
    if event.instrument:
        summary_pairs.append(("Instrument", event.instrument))
    ra = event.get("ra")
    dec = event.get("dec")
    if ra is not None and dec is not None and ra != "" and dec != "":
        summary_pairs.append(("RA / Dec", f"{ra}, {dec}"))
    classification = event.get("classification")
    if classification:
        summary_pairs.append(("Classification", str(classification)))
    if event.comment:
        summary_pairs.append(("Comment", event.comment))
    summary_pairs.append(("Total Fields", str(len(fields))))

    return EventDetail(
        event=event,
        fields=fields,
        groups=tuple(groups),
        url_fields=URL_FIELDS,
        summary=tuple(summary_pairs),
    )
