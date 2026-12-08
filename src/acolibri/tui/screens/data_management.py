"""Data Management pane: Update Data, Save Events, and Export Events."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from textual import work
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import Button, Input, Select, Static, TabbedContent, TabPane

from ...models import Event
from ...workspace import (
    OfflineOperationError,
    OverwriteRequiredError,
    TaskConflictError,
    UpdateParams,
    UpdateResult,
    ValidationError,
    Workspace,
    WorkspaceError,
    WorkspaceSnapshot,
)
from ..messages import NavigateRequested
from ..widgets.modals import ConfirmModal
from .event_explorer import EventExplorerPane


class DataManagementPane(Vertical):
    """Provides three top-level workflows: Update Data, Save Events, and Export Events."""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._updating = False

    def _ws(self) -> Workspace:
        return self.app.workspace  # type: ignore[attr-defined]

    def compose(self) -> ComposeResult:
        yield Static("[bold]Data Management[/bold]  [dim]Update Cache, Save & Export Events[/dim]", classes="pane-title")
        with TabbedContent(id="dm-tabs"):
            with TabPane("Update Data", id="tab-update"):
                with VerticalScroll():
                    yield Static(
                        "[dim]Fetch latest transient events from Astro-COLIBRI and persist them to local cache.json.[/dim]",
                        classes="section-subtitle",
                    )
                    with Horizontal(classes="form-row"):
                        yield Input(value="30", placeholder="Days (e.g. 30, 365)", id="dm-days")
                        yield Input(placeholder="Event Type (optional, e.g. grb)", id="dm-type")
                    with Horizontal(classes="form-row"):
                        yield Input(placeholder="Observatory (optional, e.g. Swift)", id="dm-obs")
                        yield Input(placeholder="Instrument (optional, e.g. BAT)", id="dm-inst")
                    with Horizontal(classes="form-actions"):
                        yield Button("Update Now", id="btn-dm-update-now", variant="primary")
                        yield Button("Start Background Update", id="btn-dm-update-bg", variant="default")
                        yield Button("Cancel Background Task", id="btn-dm-cancel-bg", variant="warning", disabled=True)
                        yield Button("View Task Manager", id="btn-dm-open-tasks", variant="default")
                    yield Static("", id="dm-update-status", classes="info-panel")

            with TabPane("Save Events", id="tab-save"):
                with VerticalScroll():
                    yield Static(
                        "[dim]Save selected, filtered, named, or all cached events to a timestamped JSON/XML file under data/.[/dim]",
                        classes="section-subtitle",
                    )
                    with Horizontal(classes="form-row"):
                        yield Select(
                            [
                                ("All Cached Events", "all"),
                                ("Current Explorer Selection", "selected"),
                                ("Current Explorer Filtered View", "filtered"),
                                ("By Name / ID (comma-separated)", "by_name"),
                            ],
                            value="all",
                            allow_blank=False,
                            id="dm-save-scope",
                        )
                        yield Select([("JSON", "json"), ("XML", "xml")], value="json", allow_blank=False, id="dm-save-fmt")
                    yield Input(
                        placeholder="Event names / IDs (comma-separated, used for 'By Name / ID' scope)",
                        id="dm-save-names",
                    )
                    with Horizontal(classes="form-actions"):
                        yield Button("Save Events", id="btn-dm-save-run", variant="primary")
                    yield Static("", id="dm-save-status", classes="info-panel")

            with TabPane("Export Events", id="tab-export"):
                with VerticalScroll():
                    yield Static(
                        "[dim]Export all cached events or the current Explorer view to a chosen JSON or XML path. "
                        "Existing files prompt before overwriting.[/dim]",
                        classes="section-subtitle",
                    )
                    with Horizontal(classes="form-row"):
                        yield Select(
                            [
                                ("All Cached Events", "all"),
                                ("Current Explorer Filtered View", "filtered"),
                                ("Current Explorer Selection", "selected"),
                            ],
                            value="all",
                            allow_blank=False,
                            id="dm-export-scope",
                        )
                        yield Select([("JSON", "json"), ("XML", "xml")], value="json", allow_blank=False, id="dm-export-fmt")
                    yield Input(placeholder="Target file path (e.g. /tmp/astro_events.json)", id="dm-export-path")
                    with Horizontal(classes="form-actions"):
                        yield Button("Export to File", id="btn-dm-export-run", variant="primary")
                    yield Static("", id="dm-export-status", classes="info-panel")

    def on_mount(self) -> None:
        self.refresh_from_snapshot(self._ws().snapshot())

    def select_tab(self, tab: str) -> None:
        """Select ``update``, ``save``, or ``export`` tab safely without focus snap-back."""
        tabs = self.query_one("#dm-tabs", TabbedContent)
        mapping = {"update": "tab-update", "save": "tab-save", "export": "tab-export"}
        if tab in mapping:
            self.app.set_focus(None)
            tabs.active = mapping[tab]

    def refresh_from_snapshot(self, snap: WorkspaceSnapshot) -> None:
        """Reflect background task availability on the Update tab."""
        task = snap.task
        running = task is not None and task.status == "running"
        self.query_one("#btn-dm-cancel-bg", Button).disabled = not running
        if task is not None and not self._updating:
            extra = f" ({task.result_count} events saved)" if task.result_count is not None else ""
            err = f" — {task.error}" if task.error else ""
            cancel_note = " [cooperative cancel requested]" if task.cancel_requested else ""
            self.query_one("#dm-update-status", Static).update(
                f"[bold]Latest Task:[/bold] {task.status}{cancel_note}{extra}{err}\n"
                f"[dim]Started: {task.started_at}  |  Cached events: {snap.counts.events:,}[/dim]"
            )

    def _collect_update_params(self) -> UpdateParams | None:
        status = self.query_one("#dm-update-status", Static)
        try:
            days = int(self.query_one("#dm-days", Input).value.strip() or "365")
        except ValueError:
            status.update("[red]Days must be an integer (e.g. 30).[/red]")
            return None
        return UpdateParams(
            days=days,
            event_type=self.query_one("#dm-type", Input).value.strip() or None,
            observatory=self.query_one("#dm-obs", Input).value.strip() or None,
            instrument=self.query_one("#dm-inst", Input).value.strip() or None,
        )

    def _resolve_scope_events(self, scope: str, names_text: str = "") -> tuple[list[Event], str | None]:
        ws = self._ws()
        if scope == "all":
            return list(ws.query_events(page_size=None).items), None
        if scope == "by_name":
            tokens = [tok.strip() for tok in names_text.split(",") if tok.strip()]
            if not tokens:
                return [], "Enter at least one event name or ID."
            found: list[Event] = []
            missing: list[str] = []
            for tok in tokens:
                ev = ws.find_event(tok)
                if ev is not None:
                    found.append(ev)
                else:
                    missing.append(tok)
            if not found:
                return [], f"No matching events found for: {', '.join(missing)}"
            warn = f"Not found: {', '.join(missing)}" if missing else None
            return found, warn

        explorer = self.app.query_one("#pane-explorer", EventExplorerPane)
        if scope == "selected":
            events = explorer.selected_events()
            if not events:
                return [], "No event currently selected in Event Explorer."
            return events, None
        # filtered
        page = ws.query_events(explorer.current_spec(), search=explorer.current_search(), page_size=None)
        return list(page.items), None

    def on_button_pressed(self, event: Button.Pressed) -> None:
        btn = event.button.id
        if btn == "btn-dm-update-now":
            self._start_sync_update()
        elif btn == "btn-dm-update-bg":
            self._start_bg_update()
        elif btn == "btn-dm-cancel-bg":
            self._cancel_bg_update()
        elif btn == "btn-dm-open-tasks":
            self.post_message(NavigateRequested("tasks"))
        elif btn == "btn-dm-save-run":
            self._run_save()
        elif btn == "btn-dm-export-run":
            self._run_export(overwrite=False)

    def _start_sync_update(self) -> None:
        if self._updating:
            return
        params = self._collect_update_params()
        if params is None:
            return
        self._updating = True
        self.query_one("#btn-dm-update-now", Button).disabled = True
        self.query_one("#dm-update-status", Static).update(
            "[bold yellow]◌ Fetching latest events from Astro-COLIBRI...[/bold yellow]"
        )
        self._run_update_worker(params)

    @work(thread=True, exclusive=True)
    def _run_update_worker(self, params: UpdateParams) -> None:
        try:
            res = self._ws().update_events(params)
            self.app.call_from_thread(self._on_sync_update_done, res, None)
        except (ValidationError, OfflineOperationError, WorkspaceError) as exc:
            self.app.call_from_thread(self._on_sync_update_done, None, str(exc))
        except Exception as exc:
            self.app.call_from_thread(self._on_sync_update_done, None, f"Update failed: {exc}")

    def _on_sync_update_done(self, res: UpdateResult | None, error: str | None) -> None:
        self._updating = False
        self.query_one("#btn-dm-update-now", Button).disabled = False
        status = self.query_one("#dm-update-status", Static)
        if error is not None or res is None:
            status.update(f"[red]{error or 'Update failed.'}[/red]")
            return
        status.update(
            f"[bold green]● Saved {res.count:,} events to local cache.[/bold green]\n"
            f"[dim]Completed at {res.saved_at_utc.strftime('%Y-%m-%d %H:%M:%S UTC')}[/dim]"
        )
        self.app.notify(f"Saved {res.count:,} events to cache.")

    def _start_bg_update(self) -> None:
        params = self._collect_update_params()
        if params is None:
            return
        status = self.query_one("#dm-update-status", Static)
        try:
            task = self._ws().start_background_update(params)
            status.update(f"[yellow]Background update started at {task.started_at}.[/yellow]")
            self.app.notify("Background update started.")
        except (ValidationError, OfflineOperationError, TaskConflictError, WorkspaceError) as exc:
            status.update(f"[red]{exc}[/red]")

    def _cancel_bg_update(self) -> None:
        task = self._ws().cancel_background_update()
        if task is not None and task.cancel_requested:
            self.query_one("#dm-update-status", Static).update(
                "[yellow]Cooperative cancel requested: fetched results will be discarded upon completion.[/yellow]"
            )
            self.app.notify("Cooperative cancel requested.", severity="warning")

    def _run_save(self) -> None:
        scope = str(self.query_one("#dm-save-scope", Select).value)
        fmt = str(self.query_one("#dm-save-fmt", Select).value)
        names = self.query_one("#dm-save-names", Input).value
        status = self.query_one("#dm-save-status", Static)

        events, note = self._resolve_scope_events(scope, names)
        if not events:
            status.update(f"[yellow]{note or 'No events available to save.'}[/yellow]")
            return
        try:
            res = self._ws().export_events(events, fmt=fmt, output="auto")  # type: ignore[arg-type]
            extra = f"\n[yellow]{note}[/yellow]" if note else ""
            status.update(f"[green]Saved {res.count:,} event(s) to {res.output}[/green]{extra}")
            self.app.notify(f"Saved {res.count:,} events.")
        except WorkspaceError as exc:
            status.update(f"[red]{exc}[/red]")

    def _run_export(self, *, overwrite: bool) -> None:
        scope = str(self.query_one("#dm-export-scope", Select).value)
        fmt = str(self.query_one("#dm-export-fmt", Select).value)
        raw_path = self.query_one("#dm-export-path", Input).value.strip()
        status = self.query_one("#dm-export-status", Static)

        if not raw_path:
            status.update("[red]Please provide a destination file path for export.[/red]")
            return

        events, note = self._resolve_scope_events(scope)
        if not events:
            status.update(f"[yellow]{note or 'No events available to export.'}[/yellow]")
            return

        target = Path(raw_path)
        try:
            res = self._ws().export_events(
                events,
                fmt=fmt,  # type: ignore[arg-type]
                output=target,
                overwrite=overwrite,
            )
            status.update(f"[green]Exported {res.count:,} event(s) ({res.fmt.upper()}) to {res.output}[/green]")
            self.app.notify(f"Exported {res.count:,} events to {res.output}")
        except OverwriteRequiredError as err:
            self.app.push_screen(
                ConfirmModal(
                    "Overwrite Existing File?",
                    f"Destination file already exists:\n{err.path}\n\nOverwrite with {len(events):,} events?",
                    confirm_label="Overwrite",
                ),
                lambda confirmed: self._run_export(overwrite=True) if confirmed else None,
            )
        except WorkspaceError as exc:
            status.update(f"[red]{exc}[/red]")
