"""Internal canonical analytics and classification-tree computation.

Shared by both CLI Rich renderers (``renderers.py``) and Textual TUI pages
so statistical metrics and taxonomy groupings can never diverge.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Collection, Sequence
from dataclasses import dataclass

from .classifier import classify
from .models import Event


@dataclass(frozen=True)
class DistributionRow:
    """Single row of a frequency distribution with integer percentage."""

    label: str
    count: int
    percent: int


@dataclass(frozen=True)
class SkyCoverage:
    """Right-ascension and declination span for events with coordinates."""

    ra_min: float
    ra_max: float
    dec_min: float
    dec_max: float
    event_count: int


@dataclass(frozen=True)
class AnalyticsSnapshot:
    """Canonical event statistics matching ``render_advanced_stats`` semantics."""

    total: int
    classified_count: int
    classified_pct: int
    coord_count: int
    coord_pct: int
    types: tuple[DistributionRow, ...]
    observatories: tuple[DistributionRow, ...]
    instruments: tuple[DistributionRow, ...]
    monthly: tuple[DistributionRow, ...]
    all_types_count: int
    all_observatories_count: int
    all_instruments_count: int
    sky_coverage: SkyCoverage | None
    earliest_date: str | None
    latest_date: str | None
    timestamped_count: int


@dataclass(frozen=True)
class ClassificationNode:
    """Node in the ``group -> subtype -> observatory -> events`` classification tree."""

    label: str
    level: str
    count: int
    children: tuple[ClassificationNode, ...] = ()
    events: tuple[Event, ...] = ()


def compute_analytics(events: Sequence[Event]) -> AnalyticsSnapshot:
    """Compute summary statistics matching existing ``render_advanced_stats`` definitions."""
    total = len(events)
    if total == 0:
        return AnalyticsSnapshot(
            total=0,
            classified_count=0,
            classified_pct=0,
            coord_count=0,
            coord_pct=0,
            types=(),
            observatories=(),
            instruments=(),
            monthly=(),
            all_types_count=0,
            all_observatories_count=0,
            all_instruments_count=0,
            sky_coverage=None,
            earliest_date=None,
            latest_date=None,
            timestamped_count=0,
        )

    type_counts = Counter(event.event_type for event in events)
    obs_counts = Counter(event.observatory or "unknown" for event in events)
    inst_counts = Counter(event.instrument or "unknown" for event in events)

    times = [event.time for event in events if event.time]
    classified = sum(1 for event in events if event.get("classification"))

    coords: list[tuple[float, float]] = []
    for event in events:
        ra = event.get("ra")
        dec = event.get("dec")
        if ra and dec:
            try:
                coords.append((float(ra), float(dec)))
            except (TypeError, ValueError):
                continue

    monthly_counter: Counter[str] = Counter()
    for t in times:
        monthly_counter[t[:7]] += 1

    def to_rows(counter: Counter[str], limit: int | None = None) -> tuple[DistributionRow, ...]:
        pairs = counter.most_common(limit) if limit is not None else counter.most_common()
        return tuple(DistributionRow(label=k, count=v, percent=v * 100 // total) for k, v in pairs)

    sky: SkyCoverage | None = None
    if coords:
        ra_vals = [c[0] for c in coords]
        dec_vals = [c[1] for c in coords]
        sky = SkyCoverage(
            ra_min=min(ra_vals),
            ra_max=max(ra_vals),
            dec_min=min(dec_vals),
            dec_max=max(dec_vals),
            event_count=len(coords),
        )

    earliest = min(times)[:10] if times else None
    latest = max(times)[:10] if times else None

    return AnalyticsSnapshot(
        total=total,
        classified_count=classified,
        classified_pct=classified * 100 // total,
        coord_count=len(coords),
        coord_pct=len(coords) * 100 // total,
        types=to_rows(type_counts),
        observatories=to_rows(obs_counts, 15),
        instruments=to_rows(inst_counts, 15),
        monthly=to_rows(monthly_counter, 12),
        all_types_count=len(type_counts),
        all_observatories_count=len(obs_counts),
        all_instruments_count=len(inst_counts),
        sky_coverage=sky,
        earliest_date=earliest,
        latest_date=latest,
        timestamped_count=len(times),
    )


def build_classification_tree(
    events: Sequence[Event],
    known_types: Collection[str] | None = None,
) -> ClassificationNode:
    """Build the hierarchical ``Universe -> major -> subtype -> observatory`` tree."""
    groups: dict[str, dict[str, dict[str, list[Event]]]] = defaultdict(
        lambda: defaultdict(lambda: defaultdict(list))
    )

    for event in events:
        major, subtype, observatory = classify(event.raw, known_types=known_types)
        groups[major][subtype][observatory].append(event)

    major_nodes: list[ClassificationNode] = []
    for major in sorted(groups):
        subtype_nodes: list[ClassificationNode] = []
        major_total = 0
        for subtype in sorted(groups[major]):
            obs_nodes: list[ClassificationNode] = []
            subtype_total = 0
            for observatory in sorted(groups[major][subtype]):
                obs_events = tuple(groups[major][subtype][observatory])
                subtype_total += len(obs_events)
                obs_nodes.append(
                    ClassificationNode(
                        label=observatory,
                        level="observatory",
                        count=len(obs_events),
                        events=obs_events,
                    )
                )
            major_total += subtype_total
            subtype_nodes.append(
                ClassificationNode(
                    label=subtype,
                    level="subtype",
                    count=subtype_total,
                    children=tuple(obs_nodes),
                )
            )
        major_nodes.append(
            ClassificationNode(
                label=major,
                level="group",
                count=major_total,
                children=tuple(subtype_nodes),
            )
        )

    return ClassificationNode(
        label="Universe",
        level="root",
        count=len(events),
        children=tuple(major_nodes),
    )
