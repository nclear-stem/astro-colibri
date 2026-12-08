"""Top global status bar and bottom context footer for Astro-Colibri TUI."""

from __future__ import annotations

from textual.widgets import Static

from ...ports import ConnectionStatus
from ...workspace import WorkspaceSnapshot


def format_api_badge(status: ConnectionStatus) -> str:
    """Return a truthful color-coded API badge (never green when offline)."""
    if status is ConnectionStatus.CONNECTED:
        return "[bold green]API ● CONNECTED[/bold green]"
    if status is ConnectionStatus.OFFLINE_CACHED:
        return "[bold yellow]API ▲ OFFLINE (CACHE)[/bold yellow]"
    if status is ConnectionStatus.OFFLINE_NO_CACHE:
        return "[bold red]API ✖ OFFLINE (NO CACHE)[/bold red]"
    if status is ConnectionStatus.UID_REJECTED:
        return "[bold red]API ✖ UID REJECTED[/bold red]"
    return "[dim]API ○ LOCAL[/dim]"


class TopStatusBar(Static):
    """Global top bar displaying app version, API state, cache count, tasks, and UTC."""

    def update_from_snapshot(self, snap: WorkspaceSnapshot) -> None:
        """Render live status metrics from *snap*."""
        api_badge = format_api_badge(snap.connection.status)
        cache_badge = (
            f"[bold cyan]CACHE ● READY[/bold cyan] ({snap.counts.events:,})"
            if snap.cache_ready
            else "[yellow]CACHE ○ EMPTY[/yellow] (0)"
        )
        task = snap.task
        if task is None:
            task_badge = "[dim]TASKS: 0[/dim]"
        elif task.status == "running":
            suffix = " (cancelling)" if task.cancel_requested else ""
            task_badge = f"[bold yellow]TASKS: 1 RUNNING{suffix}[/bold yellow]"
        elif task.status == "completed":
            task_badge = f"[green]TASKS: DONE ({task.result_count or 0})[/green]"
        elif task.status == "cancelled":
            task_badge = "[yellow]TASKS: CANCELLED[/yellow]"
        else:
            task_badge = "[red]TASKS: FAILED[/red]"

        self.update(
            f" [bold]ASTRO-COLIBRI[/bold] [dim]v{snap.version}[/dim]   "
            f"{api_badge}   |   {cache_badge}   |   {task_badge}   |   [dim]UTC[/dim]"
        )


class BottomStatusBar(Static):
    """Global bottom status bar showing counts, keybinding hints, and action feedback."""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._section_title = "Dashboard"
        self._cached_count = 0
        self._task_count = 0
        self._feedback = ""

    def update_from_snapshot(self, snap: WorkspaceSnapshot) -> None:
        """Refresh event and task counters from *snap*."""
        self._cached_count = snap.counts.events
        self._task_count = 1 if (snap.task and snap.task.status == "running") else 0
        self._render_bar()

    def set_section(self, title: str) -> None:
        """Update the active section label."""
        self._section_title = title
        self._render_bar()

    def set_feedback(self, text: str) -> None:
        """Display transient feedback on the bottom status bar."""
        self._feedback = text
        self._render_bar()

    def _render_bar(self) -> None:
        """Compose the single-line bottom status text."""
        feedback_part = f"   |   [cyan]{self._feedback}[/cyan]" if self._feedback else ""
        self.update(
            f" [bold]{self._section_title}[/bold]  |  "
            f"EVENTS: {self._cached_count:,}  |  TASKS: {self._task_count}  |  "
            f"[dim]F1 Help  Ctrl+P Commands  Ctrl+K Search  B Nav  I Inspector  Q Quit[/dim]"
            f"{feedback_part}"
        )
