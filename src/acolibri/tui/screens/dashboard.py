"""Dashboard screen pane displaying workspace overview and quick actions."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import Button, Label, ListItem, ListView, Static

from ...models import Event
from ...ports import ConnectionStatus
from ...workspace import WorkspaceSnapshot
from ..messages import EventHighlighted, NavigateRequested, OpenEventDetail


class _EventItem(ListItem):
    """ListItem holding a recently viewed Event without static DOM IDs."""

    def __init__(self, event: Event) -> None:
        super().__init__(Label(f"{event.name}  [dim]{event.event_type} · {event.time}[/dim]"))
        self.event_data = event


class DashboardPane(VerticalScroll):
    """Workspace home screen showing truthful local stats, tasks, recent views, and shortcuts."""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._recent: tuple[Event, ...] = ()

    def compose(self) -> ComposeResult:
        """Build the Dashboard overview grid, status cards, and quick actions."""
        yield Static("[bold]Dashboard[/bold]  [dim]Workspace Overview[/dim]", classes="pane-title")
        with Horizontal(id="dash-metrics"):
            with Vertical(classes="metric-card"):
                yield Static("[dim]Cached Events[/dim]")
                yield Static("0", id="dash-metric-events", classes="metric-value")
            with Vertical(classes="metric-card"):
                yield Static("[dim]Event Types[/dim]")
                yield Static("0", id="dash-metric-types", classes="metric-value")
            with Vertical(classes="metric-card"):
                yield Static("[dim]Observatories[/dim]")
                yield Static("0", id="dash-metric-obs", classes="metric-value")
            with Vertical(classes="metric-card"):
                yield Static("[dim]Instruments[/dim]")
                yield Static("0", id="dash-metric-inst", classes="metric-value")

        yield Static("", id="dash-status-summary", classes="info-panel")

        yield Static("[bold]Quick Actions[/bold]", classes="section-subtitle")
        with Horizontal(id="dash-quick-actions"):
            yield Button("Browse Events", id="dash-btn-browse", variant="primary")
            yield Button("Search Events", id="dash-btn-search", variant="default")
            yield Button("Update Data", id="dash-btn-update", variant="default")
            yield Button("Statistics", id="dash-btn-stats", variant="default")

        yield Static("[bold]Recently Viewed Events[/bold]", classes="section-subtitle")
        yield ListView(id="dash-recent-list")
        yield Static(
            "[dim]No events viewed in this session yet. Open an event from Event Explorer to inspect it.[/dim]",
            id="dash-recent-empty",
        )

    def on_mount(self) -> None:
        """Populate Dashboard from the current workspace snapshot without triggering remote calls."""
        self.refresh_from_snapshot(self.app.workspace.snapshot())  # type: ignore[attr-defined]

    def refresh_from_snapshot(self, snap: WorkspaceSnapshot) -> None:
        """Bind all Dashboard metrics, connection/cache summary, tasks, and recent events."""
        self.query_one("#dash-metric-events", Static).update(f"[bold cyan]{snap.counts.events:,}[/bold cyan]")
        self.query_one("#dash-metric-types", Static).update(f"[bold]{snap.counts.types}[/bold]")
        self.query_one("#dash-metric-obs", Static).update(f"[bold]{snap.counts.observatories}[/bold]")
        self.query_one("#dash-metric-inst", Static).update(f"[bold]{snap.counts.instruments}[/bold]")

        updated = (
            snap.cache_updated_utc.strftime("%Y-%m-%d %H:%M:%S UTC")
            if snap.cache_updated_utc is not None
            else "Not available (no local cache file)"
        )
        if snap.connection.status is ConnectionStatus.CONNECTED:
            conn_line = f"[bold green]Connected[/bold green] ({snap.connection.uid_source.value}, {snap.connection.uid_masked})"
        elif snap.connection.status is ConnectionStatus.OFFLINE_CACHED:
            conn_line = "[bold yellow]Offline (Local Cache)[/bold yellow] — remote update & cone search disabled"
        else:
            conn_line = f"[yellow]{snap.connection.status.value}[/yellow]"

        task = snap.task
        if task is None:
            task_line = "Idle (no background tasks)"
        else:
            detail = f" — {task.result_count} saved" if task.result_count is not None else ""
            err = f" — {task.error}" if task.error else ""
            task_line = f"{task.status} (started {task.started_at}){detail}{err}"

        obs_line = (
            f"{snap.observer.name or 'Unnamed'} ({snap.observer.latitude}°, {snap.observer.longitude}°, {snap.observer.elevation}m)"
            if snap.observer
            else "Not configured"
        )
        self.query_one("#dash-status-summary", Static).update(
            f"[bold]API Connection:[/bold] {conn_line}\n"
            f"[bold]Last Cache Update:[/bold] {updated}\n"
            f"[bold]Background Task:[/bold] {task_line}\n"
            f"[bold]Observer Site:[/bold] {obs_line}   |   "
            f"[bold]Saved Filters:[/bold] {len(snap.saved_filters)}"
        )

        # Update recent events list
        self._recent = snap.recent_events
        recent_view = self.query_one("#dash-recent-list", ListView)
        empty_note = self.query_one("#dash-recent-empty", Static)
        recent_view.clear()
        if self._recent:
            empty_note.add_class("hidden")
            recent_view.remove_class("hidden")
            for ev in self._recent:
                recent_view.append(_EventItem(ev))
        else:
            empty_note.remove_class("hidden")
            recent_view.add_class("hidden")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Navigate directly via quick action buttons."""
        mapping = {
            "dash-btn-browse": ("explorer", None),
            "dash-btn-search": ("search", None),
            "dash-btn-update": ("data", "update"),
            "dash-btn-stats": ("analytics", None),
        }
        if event.button.id in mapping:
            section, tab = mapping[event.button.id]
            self.post_message(NavigateRequested(section, tab=tab))

    def on_list_view_highlighted(self, event: ListView.Highlighted) -> None:
        """Update right Inspector when highlighting a recently viewed event."""
        if event.list_view.id != "dash-recent-list" or not isinstance(event.item, _EventItem):
            return
        self.post_message(EventHighlighted(event.item.event_data))

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        """Open full Event Detail when selecting a recently viewed event."""
        if event.list_view.id != "dash-recent-list" or not isinstance(event.item, _EventItem):
            return
        self.post_message(OpenEventDetail(event.item.event_data))
