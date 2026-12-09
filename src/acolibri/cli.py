"""Command-line interface and composition root for Astro-Colibri.

Provides unified startup routing (interactive Welcome -> UID -> Init -> Mode Select
wizard, direct ``--mode cli|tui``, explicit ``repl`` and ``tui`` commands, non-TTY
safety) while preserving 100% compatibility with all existing one-shot commands.
"""

from __future__ import annotations

import os
import sys
from collections import Counter
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Literal, Optional

import typer
from rich.console import Console
from rich.table import Table

from ._paths import DATA_DIR
from .commands import COMMANDS
from .models import normalize_events
from .ports import (
    ClipboardPort,
    ColibriClientPort,
    ConnectionStatus,
    HttpColibriAdapter,
    ModeLauncherPort,
    PbcopyClipboardAdapter,
    ProcessModeLauncher,
    UidSource,
)
from .renderers import (
    render_event_detail,
    render_help,
    render_schema,
    render_stats,
    render_tree,
    render_type_list,
)
from .startup import LaunchEnv, StartupSession, resolve_launch_plan
from .storage import clear_saved_uid, load, load_saved_uid, save
from .taxonomy import taxonomy
from .util import find_event


class LaunchMode(str, Enum):
    """Explicit interactive workspace target for ``--mode``."""

    cli = "cli"
    tui = "tui"


@dataclass(frozen=True)
class AppDependencies:
    """Injectable external dependencies at the CLI composition root."""

    client: ColibriClientPort
    clipboard: ClipboardPort
    launcher: ModeLauncherPort
    data_dir: Path
    env: LaunchEnv
    console: Console


console = Console()


def default_dependencies(active_console: Console | None = None) -> AppDependencies:
    """Capture live runtime dependencies at command invocation time."""
    return AppDependencies(
        client=HttpColibriAdapter(),
        clipboard=PbcopyClipboardAdapter(),
        launcher=ProcessModeLauncher(),
        data_dir=DATA_DIR,
        env=LaunchEnv(
            is_tty=bool(sys.stdin.isatty() and sys.stdout.isatty()),
            env_uid=os.getenv("COLIBRI_UID"),
            saved_uid=load_saved_uid(data_dir=DATA_DIR),
        ),
        console=active_console or console,
    )


def _direct_launch(
    deps: AppDependencies,
    *,
    uid: str | None,
    target_mode: Literal["cli", "tui"],
    initial_section: str = "dashboard",
) -> None:
    """Validate UID (or show credentials wizard if absent), initialize, and enter target mode."""
    session = StartupSession(
        client=deps.client,
        clipboard=deps.clipboard,
        data_dir=deps.data_dir,
        cli_uid=uid,
        env_uid=deps.env.env_uid,
    )

    if not session.prefilled_uid:
        result = deps.launcher.run_startup_wizard(
            session,
            skip_welcome=True,
            target_mode=target_mode,
        )
        if result is None:
            return
        workspace, chosen = result
    else:
        session.advance_welcome()
        conn = session.submit_uid()
        if conn.status is ConnectionStatus.CONNECTED:
            workspace = session.initialize()
        elif conn.status is ConnectionStatus.OFFLINE_CACHED:
            deps.console.print(f"[yellow]{conn.message}[/yellow]")
            session.continue_offline()
            workspace = session.initialize()
        elif conn.status is ConnectionStatus.UID_REJECTED and session.uid_source is UidSource.SAVED_LOCAL:
            deps.console.print(f"[yellow]{conn.message} Opening credentials screen...[/yellow]")
            result = deps.launcher.run_startup_wizard(
                session,
                skip_welcome=True,
                target_mode=target_mode,
            )
            if result is None:
                return
            workspace, chosen = result
            if chosen == "tui":
                deps.launcher.launch_tui(workspace, initial_section=initial_section, isolate_subprocess=False)
            else:
                deps.launcher.launch_cli(workspace, deps.console)
            return
        else:
            deps.console.print(f"[red]{conn.message}[/red]")
            raise typer.Exit(1)
        session.select_mode(target_mode)
        chosen = target_mode

    if chosen == "tui":
        deps.launcher.launch_tui(workspace, initial_section=initial_section, isolate_subprocess=False)
    else:
        deps.launcher.launch_cli(workspace, deps.console)


def create_cli_app(deps: AppDependencies | None = None) -> typer.Typer:
    """Build the Typer CLI application with optional injected dependencies for testing."""
    cli_app = typer.Typer(
        invoke_without_command=True,
        no_args_is_help=False,
        help="Astro-Colibri Astronomical Transient Research Workspace",
    )

    def _deps() -> AppDependencies:
        return deps if deps is not None else default_dependencies()

    def _cached_events(d: AppDependencies):
        return normalize_events(load(data_dir=d.data_dir))

    @cli_app.callback(invoke_without_command=True)
    def main(
        ctx: typer.Context,
        uid: Optional[str] = typer.Option(
            None,
            "--uid",
            help="Astro-COLIBRI UID for API authentication.",
        ),
        mode: Optional[LaunchMode] = typer.Option(
            None,
            "--mode",
            help="Skip mode selection and enter 'cli' or 'tui' directly.",
        ),
    ) -> None:
        """Launch the unified startup wizard or route directly to CLI / TUI."""
        d = _deps()
        plan = resolve_launch_plan(
            uid=uid,
            mode=mode.value if mode is not None else None,
            has_subcommand=ctx.invoked_subcommand is not None,
            env=d.env,
        )

        if plan.action == "one_shot":
            return

        if plan.action == "non_tty_notice":
            d.console.print(f"[yellow]{plan.notice}[/yellow]")
            return

        if plan.action == "wizard":
            session = StartupSession(
                client=d.client,
                clipboard=d.clipboard,
                data_dir=d.data_dir,
                cli_uid=uid,
                env_uid=d.env.env_uid,
            )
            result = d.launcher.run_startup_wizard(session)
            if result is None:
                return
            workspace, chosen = result
            if chosen == "tui":
                d.launcher.launch_tui(workspace, initial_section="dashboard", isolate_subprocess=False)
            else:
                d.launcher.launch_cli(workspace, d.console)
            return

        target: Literal["cli", "tui"] = "tui" if plan.action == "direct_tui" else "cli"
        _direct_launch(d, uid=uid, target_mode=target)

    @cli_app.command()
    def update(
        days: int = typer.Option(365, "--days", "-d", help="Number of days to fetch."),
        type: Optional[str] = typer.Option(None, "--type", help="Event type filter."),
        obs: Optional[str] = typer.Option(None, "--obs", help="Observatory filter."),
        instrument: Optional[str] = typer.Option(None, "--instrument", help="Instrument filter."),
        uid: Optional[str] = typer.Option(None, "--uid", help="Astro-COLIBRI UID override."),
    ) -> None:
        """Fetch latest events from the API and persist them to the local cache."""
        d = _deps()
        effective_uid = uid or d.env.env_uid or d.env.saved_uid or load_saved_uid(data_dir=d.data_dir)
        try:
            events = d.client.fetch_latest(
                days=days,
                event_type=type,
                observatory=obs,
                instrument=instrument,
                uid=effective_uid,
            )
        except Exception as error:
            d.console.print(f"[red]Update failed: {error}[/red]")
            raise typer.Exit(1)

        save(events, data_dir=d.data_dir)
        d.console.print(f"[green]Saved {len(events)} events[/green]")

    @cli_app.command()
    def tree() -> None:
        """Render cached events as a classification tree."""
        d = _deps()
        render_tree(d.console, _cached_events(d))

    @cli_app.command()
    def show(name: str) -> None:
        """Display all available fields for a cached event."""
        d = _deps()
        event = find_event(_cached_events(d), name)

        if not event:
            d.console.print("[red]Not found[/red]")
            raise typer.Exit(1)

        render_event_detail(d.console, event)

    @cli_app.command()
    def stats() -> None:
        """Render cache statistics."""
        d = _deps()
        render_stats(d.console, _cached_events(d))

    @cli_app.command("list")
    def list_events(
        event_type: Optional[str] = typer.Argument(None, help="Event type to preview."),
        limit: int = typer.Option(20, "--limit", "-n", help="Maximum rows to display. Use 0 for all."),
    ) -> None:
        """Browse cached event types or preview events of a specific type."""
        d = _deps()
        events = _cached_events(d)

        if event_type:
            render_type_list(d.console, events, event_type, limit)
            return

        counts = Counter(event.event_type for event in events)
        table = Table(title="Cached Event Types")
        table.add_column("Type")
        table.add_column("Count", justify="right")

        for name, count in counts.most_common():
            table.add_row(name, str(count))

        d.console.print(table)

    @cli_app.command()
    def schema() -> None:
        """Render schema categories as independent panels."""
        d = _deps()
        render_schema(d.console, taxonomy.get_schema(_cached_events(d)))

    @cli_app.command()
    def logout() -> None:
        """Clear the locally saved Astro-COLIBRI login credential on this machine."""
        d = _deps()
        if clear_saved_uid(data_dir=d.data_dir):
            d.console.print("[green]Cleared saved local Astro-COLIBRI login.[/green]")
        else:
            d.console.print("[yellow]No saved local login found on this machine.[/yellow]")

    @cli_app.command("help")
    def help_command() -> None:
        """Render the Astro-Colibri command registry."""
        d = _deps()
        render_help(d.console, COMMANDS)

    @cli_app.command()
    def repl(
        uid: Optional[str] = typer.Option(None, "--uid", help="Astro-COLIBRI UID for REPL authentication."),
    ) -> None:
        """Launch the interactive Astro-Colibri REPL explicitly."""
        d = _deps()
        if not d.env.is_tty:
            d.console.print("[yellow]REPL mode requires an interactive TTY.[/yellow]")
            raise typer.Exit(1)
        _direct_launch(d, uid=uid, target_mode="cli")

    @cli_app.command()
    def tui(
        uid: Optional[str] = typer.Option(None, "--uid", help="Astro-COLIBRI UID for TUI authentication."),
        section: str = typer.Option("dashboard", "--section", help="Initial TUI workspace section."),
    ) -> None:
        """Launch the full-featured interactive Textual TUI workspace explicitly."""
        d = _deps()
        if not d.env.is_tty:
            d.console.print("[yellow]TUI mode requires an interactive TTY.[/yellow]")
            raise typer.Exit(1)
        _direct_launch(d, uid=uid, target_mode="tui", initial_section=section)

    return cli_app


app = create_cli_app()


if __name__ == "__main__":
    app()
