"""Rich console renderers for Astro-Colibri events and data."""

from collections import Counter, defaultdict
from datetime import datetime
from typing import Iterable

from rich.columns import Columns
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.tree import Tree
from rich.text import Text

from .classifier import classify
from .models import Event

_FIELD_GROUPS: dict[str, list[str]] = {
    "Identification": [
        "source_name", "identifier", "archive_id", "astro_colibri_id",
        "discoverer_internal_name", "ivorn", "ivorn_history", "ivorn_time",
        "trigger_id", "pkt_ser_num", "name",
    ],
    "Classification": [
        "type", "classification", "broker", "broker_attributes",
    ],
    "Observatory": [
        "observatory", "confidential_observatory", "instrument",
    ],
    "Coordinates": [
        "ra", "dec", "err", "constellation", "slew",
    ],
    "Time": [
        "time", "timestamp", "last_modified",
    ],
    "Distance & Redshift": [
        "distance", "distance_error", "redshift", "dm", "sun_distance", "extinction_ebv",
    ],
    "Flux & Energy": [
        "transient_flux", "transient_flux_band", "transient_flux_error", "transient_flux_units",
        "energy", "energy_time_url",
    ],
    "Gravitational Waves": [
        "gw_BBH", "gw_BNS", "gw_MassGap", "gw_NSBH", "gw_Noise",
        "gw_contours", "gw_hasNS", "gw_hasSSM", "gw_pipeline",
        "far", "signalness", "significance", "map_areas",
    ],
    "Links & References": [
        "event_url", "event_display_url", "lc_url", "latest_lc_url", "longterm_lc_url",
        "sed_url", "simbad_link", "image_urls", "url", "url_name",
        "reference", "unistellar_deeplink",
    ],
    "Other": [
        "assoc", "comment", "follow_up", "photometry", "Parameter",
    ],
}

_URL_FIELDS = {
    "event_url", "event_display_url", "lc_url", "latest_lc_url", "longterm_lc_url",
    "sed_url", "simbad_link", "image_urls", "url", "unistellar_deeplink",
    "energy_time_url",
}


def render_schema(
    console: Console,
    schema: dict[str, list[str]],
    counts: dict[str, dict[str, int]] | None = None,
) -> None:
    """Render schema overview with type, observatory, and instrument tables."""
    panels = []

    for category in ("types", "observatories", "instruments"):
        table = Table(show_header=False, box=None, expand=True)
        table.add_column("Value", overflow="fold")

        values = schema.get(category, [])
        category_counts = (counts or {}).get(category, {})

        if values:
            for value in values:
                count = category_counts.get(value)
                if count is not None:
                    table.add_row(f"{value}  [dim]({count})[/dim]")
                else:
                    table.add_row(str(value))
        else:
            table.add_row("[dim]No values found[/dim]")

        panels.append(Panel(table, title=category, border_style="cyan"))

    console.print(Columns(panels, equal=True, expand=True))


def render_stats(console: Console, events: list[Event]) -> None:
    """Render summary statistics for a list of events."""
    if not events:
        console.print("[yellow]No cached events.[/yellow]")
        return

    type_counts = Counter(event.event_type for event in events)
    observatory_counts = Counter(event.observatory or "unknown" for event in events)
    instrument_counts = Counter(event.instrument or "unknown" for event in events)

    times = [event.time for event in events if event.time]
    total = len(events)

    summary = Panel(
        f"[bold]Total events:[/bold] {total}  "
        f"[bold]Types:[/bold] {len(type_counts)}  "
        f"[bold]Observatories:[/bold] {len(observatory_counts)}  "
        f"[bold]Instruments:[/bold] {len(instrument_counts)}"
        + (f"  [dim]Earliest: {min(times)[:10]}  Latest: {max(times)[:10]}[/dim]" if times else ""),
        border_style="green",
    )
    console.print(summary)

    console.print(
        Columns(
            [
                _counter_table("Types", type_counts),
                _counter_table("Observatories", observatory_counts),
                _counter_table("Instruments", instrument_counts),
            ],
            equal=True,
            expand=True,
        )
    )


def render_type_list(
    console: Console,
    events: list[Event],
    event_type: str,
    limit: int = 20,
) -> None:
    """Render a filtered list of events matching a given type."""
    matches = [event for event in events if event.matches_type(event_type)]

    if not matches:
        available_types = sorted({event.event_type for event in events})
        console.print(f"[yellow]No cached events found for type '{event_type}'.[/yellow]")

        if available_types:
            console.print("Available cached types: " + ", ".join(available_types))

        return

    displayed = matches if limit <= 0 else matches[:limit]
    title = Text(f"{event_type} Events", style="bold")
    title.append(f" ({len(matches)})", style="dim")

    if len(displayed) < len(matches):
        title.append(f" - showing {len(displayed)}", style="dim")

    render_event_table(console, displayed, title)


def render_event_table(console: Console, events: Iterable[Event], title: str | Text) -> None:
    """Render a tabular listing of events with name, time, observatory, instrument, and comment."""
    table = Table(title=title)
    table.add_column("Name", overflow="fold")
    table.add_column("Time", overflow="fold")
    table.add_column("Observatory", overflow="fold")
    table.add_column("Instrument", overflow="fold")
    table.add_column("Comment", overflow="fold")

    for event in events:
        row = event.compact_row()
        table.add_row(*row, style=_type_style(event.event_type))

    console.print(table)


def render_tree(console: Console, events: list[Event]) -> None:
    """Render a hierarchical tree of events grouped by type, subtype, and observatory."""
    root = Tree("Universe")
    groups = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))

    for event in events:
        major, subtype, observatory = classify(event.raw)
        groups[major][subtype][observatory].append(event)

    for major in sorted(groups):
        major_branch = root.add(major)

        for subtype in sorted(groups[major]):
            subtype_branch = major_branch.add(subtype)

            for observatory in sorted(groups[major][subtype]):
                observatory_branch = subtype_branch.add(observatory)

                for event in groups[major][subtype][observatory]:
                    observatory_branch.add(event.name)

    console.print(root)


def render_event_detail(console: Console, event: Event) -> None:
    """Render a detailed view of a single event with grouped fields."""
    title = event.name or "Event"
    console.rule(f"[bold cyan]{title}")

    fields = event.display_fields()
    by_group: dict[str, list[tuple[str, str]]] = {}
    ungrouped: list[tuple[str, str]] = []

    all_grouped_fields = {f for group in _FIELD_GROUPS.values() for f in group}
    for field, value in fields:
        placed = False
        for group_name, group_fields in _FIELD_GROUPS.items():
            if field in group_fields:
                by_group.setdefault(group_name, []).append((field, value))
                placed = True
                break
        if not placed:
            ungrouped.append((field, value))

    for group_name in _FIELD_GROUPS:
        entries = by_group.get(group_name)
        if not entries:
            continue
        table = Table(show_lines=False, box=None, expand=True, pad_edge=False)
        table.add_column("Field", style="cyan", no_wrap=True, width=26)
        table.add_column("Value", overflow="fold")
        for field, value in entries:
            if field in _URL_FIELDS:
                table.add_row(field, f"[link={value}]{value}[/link]")
            else:
                table.add_row(field, value)
        console.print(Panel(table, title=group_name, border_style="blue", padding=(0, 1)))

    if ungrouped:
        table = Table(show_lines=False, box=None, expand=True, pad_edge=False)
        table.add_column("Field", style="cyan", no_wrap=True, width=26)
        table.add_column("Value", overflow="fold")
        for field, value in ungrouped:
            table.add_row(field, value)
        console.print(Panel(table, title="Other", border_style="blue", padding=(0, 1)))

    total = len(fields)
    console.print(f"[dim]{total} field{'s' if total != 1 else ''} displayed[/dim]")


def render_help(console: Console, commands: list[dict[str, str]]) -> None:
    """Render the help screen with categorized command listings."""
    categories: dict[str, list[dict[str, str]]] = {
        "Navigation": [],
        "Data": [],
        "Display": [],
        "System": [],
    }
    nav_commands = {"schema", "stats", "list", "back", "exit", "refresh"}
    data_commands = {"update", "filter", "show", "export", "save", "cone-search", "query"}
    display_commands = {"tree", "help", "?"}
    system_commands = {"quit", "log", "history", "observer", "bg", "tui"}

    for cmd in commands:
        name = cmd["name"]
        if name in nav_commands:
            categories["Navigation"].append(cmd)
        elif name in data_commands:
            categories["Data"].append(cmd)
        elif name in display_commands:
            categories["Display"].append(cmd)
        elif name in system_commands:
            categories["System"].append(cmd)
        else:
            categories["Display"].append(cmd)

    console.print("[bold]Astro-Colibri Commands[/bold]")
    for cat_name, cmds in categories.items():
        if not cmds:
            continue
        table = Table(box=None, expand=True, pad_edge=False)
        table.add_column("Command", style="cyan", no_wrap=True, width=14)
        table.add_column("Usage", overflow="fold", width=50)
        table.add_column("Description", overflow="fold")
        for cmd in cmds:
            table.add_row(cmd["name"], cmd["usage"], cmd["description"])
        console.print(Panel(table, title=cat_name, border_style="blue", padding=(0, 1)))


def render_advanced_stats(console: Console, events: list[Event]) -> None:
    """Render detailed statistics including monthly breakdowns, distributions, and sky coverage."""
    if not events:
        console.print("[yellow]No cached events.[/yellow]")
        return

    total = len(events)
    type_counts = Counter(event.event_type for event in events)
    obs_counts = Counter(event.observatory or "unknown" for event in events)
    inst_counts = Counter(event.instrument or "unknown" for event in events)

    times = [event.time for event in events if event.time]
    classified = sum(1 for event in events if event.get("classification"))

    coords = [
        (event.get("ra"), event.get("dec"))
        for event in events
        if event.get("ra") and event.get("dec")
    ]

    console.print(Panel(
        f"[bold]Total events:[/bold] {total}  "
        f"[bold]Classified:[/bold] {classified} ({classified * 100 // total}%)  "
        f"[bold]With coordinates:[/bold] {len(coords)} ({len(coords) * 100 // total}%)",
        title="Summary", border_style="green",
    ))

    monthly: Counter[str] = Counter()
    for t in times:
        monthly[t[:7]] += 1
    monthly_table = Table(title="Events per Month", title_style="bold")
    monthly_table.add_column("Month")
    monthly_table.add_column("Count", justify="right", style="cyan")
    for month, count in monthly.most_common(12):
        pct = count * 100 // total
        bar = "█" * (pct // 5)
        monthly_table.add_row(month, f"{count}  {bar}")

    type_pct = Table(title="Type Distribution", title_style="bold")
    type_pct.add_column("Type")
    type_pct.add_column("Count", justify="right", style="cyan")
    type_pct.add_column("%", justify="right", style="green")
    for t, c in type_counts.most_common():
        type_pct.add_row(t, str(c), f"{c * 100 // total}%")

    obs_pct = Table(title="Observatory Distribution", title_style="bold")
    obs_pct.add_column("Observatory")
    obs_pct.add_column("Count", justify="right", style="cyan")
    obs_pct.add_column("%", justify="right", style="green")
    for o, c in obs_counts.most_common(15):
        obs_pct.add_row(o, str(c), f"{c * 100 // total}%")

    inst_pct = Table(title="Instrument Distribution", title_style="bold")
    inst_pct.add_column("Instrument")
    inst_pct.add_column("Count", justify="right", style="cyan")
    inst_pct.add_column("%", justify="right", style="green")
    for i, c in inst_counts.most_common(15):
        inst_pct.add_row(i, str(c), f"{c * 100 // total}%")

    console.print(Columns([monthly_table], expand=True))
    console.print(Columns([type_pct, obs_pct, inst_pct], equal=True, expand=True))

    if coords:
        ra_vals = [float(c[0]) for c in coords]
        dec_vals = [float(c[1]) for c in coords]
        sky = Panel(
            f"[bold]RA range:[/bold] {min(ra_vals):.2f}° – {max(ra_vals):.2f}°  "
            f"[bold]Dec range:[/bold] {min(dec_vals):.2f}° – {max(dec_vals):.2f}°  "
            f"[dim]({len(coords)}/{total} events with coordinates)[/dim]",
            title="Sky Coverage", border_style="blue",
        )
        console.print(sky)

    if times:
        console.print(f"[dim]Time range: {min(times)[:10]} to {max(times)[:10]}  "
                      f"({(len(times))} events with timestamps)[/dim]")


def render_mode_hint(console: Console, mode: str) -> None:
    """Print a contextual hint for the current interactive mode."""
    hints = {
        "acolibri": "commands: schema, stats, list, tree, show, update, filter, bg, export, save, cone-search, observer, query, tui, log, help, quit",
        "schema": "schema commands: refresh, back, help, quit",
        "stats": "stats commands: refresh, back, help, quit",
        "list": "list commands: refresh, j/k (navigate), open (select type), show <n> (view event), back, help, quit",
        "help": "help commands: back, refresh, quit",
    }

    hint = hints.get(mode)

    if hint:
        console.print(f"[dim]{hint}[/dim]")


def render_status(console: Console, message: str, style: str = "green") -> None:
    """Render a styled status message."""
    console.print(f"[{style}]{message}[/{style}]")


def render_error(console: Console, message: str) -> None:
    """Render an error message in red."""
    console.print(f"[red]{message}[/red]")


def _type_style(event_type: str) -> str | None:
    """Return a Rich colour style for a given event type prefix."""
    palette: dict[str, str] = {
        "grb": "bright_yellow",
        "gw": "bright_magenta",
        "frb": "bright_cyan",
        "sne": "bright_green",
        "agn": "bright_red",
        "tde": "bright_blue",
        "nova": "bright_green",
        "tilepy": "dim",
    }
    for prefix, color in palette.items():
        if event_type.lower().startswith(prefix):
            return color
    return None


def _counter_table(title: str, counts: Counter) -> Table:
    """Build a Rich table showing the top 20 most common items from a counter."""
    table = Table(title=title, title_style="bold")
    table.add_column("Value", overflow="fold", no_wrap=True)
    table.add_column("Count", justify="right", style="cyan", width=8)

    for value, count in counts.most_common(20):
        table.add_row(str(value), str(count))

    if len(counts) > 20:
        table.add_row(f"[dim]... and {len(counts) - 20} more[/dim]", "")

    return table


_BANNER_ART = """\
 █████╗  ██████╗ ██████╗ ██╗     ██╗██████╗ ██████╗ ██╗
██╔══██╗██╔════╝██╔═══██╗██║     ██║██╔══██╗██╔══██╗██║
███████║██║     ██║   ██║██║     ██║██████╔╝██████╔╝██║
██╔══██║██║     ██║   ██║██║     ██║██╔══██╗██╔══██╗██║
██║  ██║╚██████╗╚██████╔╝███████╗██║██████╔╝██║  ██║██║
╚═╝  ╚═╝ ╚═════╝ ╚═════╝ ╚══════╝╚═╝╚═════╝ ╚═╝  ╚═╝╚═╝"""


def render_banner(console: Console, version: str = "0.3.0") -> None:
    """Print the Astro-Colibri ASCII art banner with version info."""
    colored = "\n".join(f"[bold cyan]{line}[/bold cyan]" for line in _BANNER_ART.split("\n"))
    console.print(colored)
    console.print(f"\n[bold]Astro-Colibri[/bold]  Astronomical REPL Framework  [dim]v{version}[/dim]")
    console.print("[dim]Type [bold]help[/bold] for commands  ·  https://astro-colibri.science[/dim]")
