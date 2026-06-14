"""Command-line interface for Astro-Colibri.

Provides a Typer-based CLI with commands for fetching, browsing, filtering,
and exporting astronomical transient events from the Astro-COLIBRI service.
"""

from collections import Counter
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

from .client import fetch_latest
from .commands import COMMANDS
from .models import Event
from .renderers import (
    render_event_detail,
    render_help,
    render_schema,
    render_stats,
    render_tree,
    render_type_list,
)
from .shell import AstroShell
from .storage import save
from .taxonomy import taxonomy
from .util import cached_events, find_event


# Typer application defining all CLI subcommands.
app = typer.Typer(
    invoke_without_command=True,
    no_args_is_help=False,
    help="Astro-Colibri Astronomical REPL Framework",
)
console = Console()


@app.callback(invoke_without_command=True)
def main(
    ctx: typer.Context,
    uid: Optional[str] = typer.Option(None, "--uid", help="Astro-COLIBRI UID for REPL authentication."),
):
    """Launch the interactive REPL when no subcommand is invoked.

    Args:
        ctx: Typer context used to detect invoked subcommands.
        uid: Optional authentication UID for the Astro-COLIBRI API.
    """
    if ctx.invoked_subcommand is None:
        AstroShell(console=console, uid=uid).run()


@app.command()
def update(
    days: int = typer.Option(365, "--days", "-d", help="Number of days to fetch."),
    type: Optional[str] = typer.Option(None, "--type", help="Event type filter."),
    obs: Optional[str] = typer.Option(None, "--obs", help="Observatory filter."),
    instrument: Optional[str] = typer.Option(None, "--instrument", help="Instrument filter."),
    uid: Optional[str] = typer.Option(None, "--uid", help="Astro-COLIBRI UID override."),
):
    """Fetch latest events from the API and persist them to the local cache.

    Args:
        days: Look-back window in days.
        type: Optional event type filter.
        obs: Optional observatory filter.
        instrument: Optional instrument filter.
        uid: Optional API authentication UID override.

    Returns:
        None. Events are saved to disk; count is printed to console.
    """
    try:
        events = fetch_latest(
            days=days,
            event_type=type,
            observatory=obs,
            instrument=instrument,
            uid=uid,
        )
    except Exception as error:
        console.print(f"[red]Update failed: {error}[/red]")
        raise typer.Exit(1)

    save(events)
    console.print(f"[green]Saved {len(events)} events[/green]")


@app.command()
def tree():
    """Render cached events as a classification tree."""
    render_tree(console, cached_events())


@app.command()
def show(name: str):
    """Display all available fields for a cached event.

    Args:
        name: Event identifier (name or alias) to look up in the cache.
    """
    event = find_event(cached_events(), name)

    if not event:
        console.print("[red]Not found[/red]")
        raise typer.Exit(1)

    render_event_detail(console, event)


@app.command()
def stats():
    """Render cache statistics."""
    render_stats(console, cached_events())


@app.command("list")
def list_events(
    event_type: Optional[str] = typer.Argument(None, help="Event type to preview."),
    limit: int = typer.Option(20, "--limit", "-n", help="Maximum rows to display. Use 0 for all."),
):
    """Browse cached event types or preview events of a specific type.

    Args:
        event_type: If provided, show events of this type; otherwise list types with counts.
        limit: Maximum number of event rows to display. Use 0 for all.
    """
    events = cached_events()

    if event_type:
        render_type_list(console, events, event_type, limit)
        return

    counts = Counter(event.event_type for event in events)
    table = Table(title="Cached Event Types")
    table.add_column("Type")
    table.add_column("Count", justify="right")

    for name, count in counts.most_common():
        table.add_row(name, str(count))

    console.print(table)


@app.command()
def schema():
    """Render schema categories as independent panels."""
    render_schema(console, taxonomy.get_schema())


@app.command("help")
def help_command():
    """Render the Astro-Colibri command registry."""
    render_help(console, COMMANDS)


@app.command()
def repl(
    uid: Optional[str] = typer.Option(None, "--uid", help="Astro-COLIBRI UID for REPL authentication."),
):
    """Launch the interactive Astro-Colibri REPL explicitly.

    Args:
        uid: Optional authentication UID for the Astro-COLIBRI API.
    """
    AstroShell(console=console, uid=uid).run()


if __name__ == "__main__":
    app()
