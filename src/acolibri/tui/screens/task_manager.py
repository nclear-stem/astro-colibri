"""Task Manager pane exposing real background task start, live status, and cooperative cancel."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Horizontal, VerticalScroll
from textual.widgets import Button, Input, Static

from ...workspace import (
    OfflineOperationError,
    TaskConflictError,
    UpdateParams,
    ValidationError,
    Workspace,
    WorkspaceError,
    WorkspaceSnapshot,
)


class TaskManagerPane(VerticalScroll):
    """Graphical interface over the existing background async cache update runner."""

    def _ws(self) -> Workspace:
        return self.app.workspace  # type: ignore[attr-defined]

    def compose(self) -> ComposeResult:
        yield Static("[bold]Task Manager[/bold]  [dim]Background Data Update Tasks (bg start / status / cancel)[/dim]", classes="pane-title")
        yield Static(
            "[dim]Cancellation note: the underlying background worker uses cooperative post-fetch "
            "cancellation. Requesting cancel discards fetched results before writing cache.json "
            "once the active request finishes; it does not force-abort an in-flight HTTP socket.[/dim]",
            classes="info-panel",
        )

        yield Static("[bold]Launch Background Update[/bold]", classes="section-subtitle")
        with Horizontal(classes="form-row"):
            yield Input(value="30", placeholder="Days", id="tm-days")
            yield Input(placeholder="Event Type (optional)", id="tm-type")
            yield Input(placeholder="Observatory (optional)", id="tm-obs")
            yield Input(placeholder="Instrument (optional)", id="tm-inst")

        with Horizontal(classes="form-actions"):
            yield Button("Start Background Update", id="btn-tm-start", variant="primary")
            yield Button("Cancel Active Task", id="btn-tm-cancel", variant="warning", disabled=True)

        yield Static("", id="tm-feedback")
        yield Static("[bold]Current / Last Task Status[/bold]", classes="section-subtitle")
        yield Static("", id="tm-status-card", classes="info-panel")

    def on_mount(self) -> None:
        self.refresh_from_snapshot(self._ws().snapshot())

    def refresh_from_snapshot(self, snap: WorkspaceSnapshot) -> None:
        """Render truthful background task telemetry from *snap*."""
        task = snap.task
        card = self.query_one("#tm-status-card", Static)
        start_btn = self.query_one("#btn-tm-start", Button)
        cancel_btn = self.query_one("#btn-tm-cancel", Button)

        if task is None:
            card.update("[dim]No background tasks have been started in this session.[/dim]")
            start_btn.disabled = False
            cancel_btn.disabled = True
            return

        running = task.status == "running"
        start_btn.disabled = running
        cancel_btn.disabled = not running

        status_style = {
            "running": "[bold yellow]RUNNING[/bold yellow]",
            "completed": "[bold green]COMPLETED[/bold green]",
            "cancelled": "[yellow]CANCELLED[/yellow]",
            "failed": "[bold red]FAILED[/bold red]",
        }.get(task.status, task.status)

        lines = [
            f"[bold]Task ID:[/bold]      {task.id}",
            f"[bold]Task Type:[/bold]    {task.kind} (days={task.params.days}"
            + (f", type={task.params.event_type}" if task.params.event_type else "")
            + (f", obs={task.params.observatory}" if task.params.observatory else "")
            + (f", inst={task.params.instrument}" if task.params.instrument else "")
            + ")",
            f"[bold]Status:[/bold]       {status_style}"
            + ("  [yellow](cancel requested — awaiting request completion)[/yellow]" if task.cancel_requested and running else ""),
            f"[bold]Started At:[/bold]   {task.started_at}",
            f"[bold]Finished At:[/bold]  {task.finished_at or 'In progress'}",
            f"[bold]Cancel Mode:[/bold]  {task.cancel_mode}",
        ]
        if task.result_count is not None:
            lines.append(f"[bold]Result:[/bold]       Saved {task.result_count:,} event(s) to local cache")
        if task.error:
            lines.append(f"[bold red]Error:[/bold red]        {task.error}")

        card.update("\n".join(lines))

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-tm-start":
            self._start_task()
        elif event.button.id == "btn-tm-cancel":
            self._cancel_task()

    def _start_task(self) -> None:
        feedback = self.query_one("#tm-feedback", Static)
        try:
            days = int(self.query_one("#tm-days", Input).value.strip() or "365")
        except ValueError:
            feedback.update("[red]Days must be a valid integer.[/red]")
            return

        params = UpdateParams(
            days=days,
            event_type=self.query_one("#tm-type", Input).value.strip() or None,
            observatory=self.query_one("#tm-obs", Input).value.strip() or None,
            instrument=self.query_one("#tm-inst", Input).value.strip() or None,
        )
        try:
            task = self._ws().start_background_update(params)
            feedback.update(f"[yellow]Started background update ({task.started_at}).[/yellow]")
            self.app.notify("Background update started.")
        except (ValidationError, OfflineOperationError, TaskConflictError, WorkspaceError) as exc:
            feedback.update(f"[red]{exc}[/red]")

    def _cancel_task(self) -> None:
        task = self._ws().cancel_background_update()
        feedback = self.query_one("#tm-feedback", Static)
        if task is not None and task.cancel_requested:
            feedback.update(
                "[yellow]Cooperative cancellation requested; result will be discarded when fetch returns.[/yellow]"
            )
            self.app.notify("Cancel requested.", severity="warning")
        else:
            feedback.update("[dim]No running background task to cancel.[/dim]")
