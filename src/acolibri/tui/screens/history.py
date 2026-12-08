"""Session & History pane: active session log, error filter, and saved log browser."""

from __future__ import annotations

from pathlib import Path

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import (
    Button,
    Checkbox,
    DataTable,
    Label,
    ListItem,
    ListView,
    Static,
    TabbedContent,
    TabPane,
)

from ...workspace import Workspace, WorkspaceSnapshot


class _LogFileItem(ListItem):
    """ListItem holding a saved session log file path without static DOM IDs."""

    def __init__(self, path: Path) -> None:
        super().__init__(Label(path.name))
        self.log_path = path


class HistoryPane(Vertical):
    """Displays active session history and persisted ``session_*.json`` logs without touching ``.repl_history``."""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._saved_paths: list[Path] = []
        self._errors_only: bool = False

    def _ws(self) -> Workspace:
        return self.app.workspace  # type: ignore[attr-defined]

    def compose(self) -> ComposeResult:
        yield Static("[bold]Session & History[/bold]  [dim]Active Operations, Errors & Saved Session Logs[/dim]", classes="pane-title")
        with TabbedContent(id="hist-tabs"):
            with TabPane("Current Session", id="tab-hist-current"):
                with Horizontal(classes="form-actions"):
                    yield Checkbox("Errors only", id="hist-errors-only")
                    yield Button("Save Session Log", id="btn-hist-save", variant="primary")
                    yield Button("Refresh", id="btn-hist-refresh", variant="default")
                yield Static("", id="hist-status")
                yield DataTable(id="hist-current-table", cursor_type="row", zebra_stripes=True)

            with TabPane("Saved Session Logs", id="tab-hist-saved"):
                with Horizontal(id="hist-saved-grid"):
                    with Vertical(id="hist-files-col"):
                        yield Static("[bold cyan]Saved Files[/bold cyan]")
                        yield ListView(id="hist-saved-files")
                    with Vertical(id="hist-entries-col"):
                        yield Static("[bold cyan]Log Entries[/bold cyan]", id="hist-loaded-title")
                        yield DataTable(id="hist-saved-table", cursor_type="row", zebra_stripes=True)

    def on_mount(self) -> None:
        for tid in ("#hist-current-table", "#hist-saved-table"):
            tbl = self.query_one(tid, DataTable)
            tbl.add_column("Time", width=20)
            tbl.add_column("Type", width=12)
            tbl.add_column("Mode", width=12)
            tbl.add_column("Action / Command", width=32)
            tbl.add_column("Details")
        self.refresh_history()

    def on_section_activated(self) -> None:
        self.refresh_history()

    def refresh_from_snapshot(self, _snap: WorkspaceSnapshot) -> None:
        self.refresh_history()

    def refresh_history(self) -> None:
        """Populate active session table and saved session file list."""
        snap = self._ws().history(errors_only=self._errors_only)
        tbl = self.query_one("#hist-current-table", DataTable)
        tbl.clear()
        for idx, entry in enumerate(snap.entries):
            tbl.add_row(entry.timestamp, entry.type, entry.mode, entry.command, entry.details, key=str(idx))

        self._saved_paths = list(snap.saved_logs)
        file_list = self.query_one("#hist-saved-files", ListView)
        file_list.clear()
        for path in self._saved_paths:
            file_list.append(_LogFileItem(path))

    def on_checkbox_changed(self, event: Checkbox.Changed) -> None:
        if event.checkbox.id == "hist-errors-only":
            self._errors_only = bool(event.value)
            self.refresh_history()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-hist-save":
            path = self._ws().save_session_log()
            self.query_one("#hist-status", Static).update(f"[green]Session log saved to {path.name}[/green]")
            self.app.notify(f"Saved session log to {path.name}")
            self.refresh_history()
        elif event.button.id == "btn-hist-refresh":
            self.refresh_history()

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        if event.list_view.id != "hist-saved-files" or not isinstance(event.item, _LogFileItem):
            return
        selected_path = event.item.log_path
        hist = self._ws().history(path=selected_path)
        self.query_one("#hist-loaded-title", Static).update(
            f"[bold cyan]{selected_path.name}[/bold cyan]  [dim]({len(hist.entries)} entries)[/dim]"
        )
        tbl = self.query_one("#hist-saved-table", DataTable)
        tbl.clear()
        for i, entry in enumerate(hist.entries):
            tbl.add_row(entry.timestamp, entry.type, entry.mode, entry.command, entry.details, key=str(i))
