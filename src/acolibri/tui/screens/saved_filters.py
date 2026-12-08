"""Saved Filters pane for listing, loading into Explorer, saving, and deleting pipelines."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Button, DataTable, Input, Static

from ...workspace import FilterSpec, ValidationError, Workspace, WorkspaceSnapshot
from ..messages import NavigateRequested
from ..widgets.modals import ConfirmModal
from .event_explorer import EventExplorerPane


class SavedFiltersPane(Vertical):
    """Manage named filter pipelines persisted in ``saved_filters.json``."""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._names: list[str] = []
        self._selected_name: str | None = None

    def _ws(self) -> Workspace:
        return self.app.workspace  # type: ignore[attr-defined]

    def compose(self) -> ComposeResult:
        yield Static("[bold]Saved Filters[/bold]  [dim]Reusable Filter Pipelines (saved_filters.json)[/dim]", classes="pane-title")
        yield Static("", id="sf-current-explorer-filter", classes="info-panel")
        with Horizontal(classes="form-row"):
            yield Input(placeholder="Save current Explorer filter as...", id="sf-new-name")
            yield Button("Save Current Filter", id="btn-sf-save-current", variant="primary")

        yield Static("", id="sf-empty-state", classes="empty-banner hidden")
        yield DataTable(id="sf-table", cursor_type="row", zebra_stripes=True)

        with Horizontal(classes="form-actions"):
            yield Button("Load in Event Explorer (Enter)", id="btn-sf-load", variant="primary")
            yield Button("Delete Filter", id="btn-sf-delete", variant="warning")

        yield Static("", id="sf-status")

    def on_mount(self) -> None:
        tbl = self.query_one("#sf-table", DataTable)
        tbl.add_column("Name", width=26)
        tbl.add_column("Expression")
        self.refresh_from_snapshot(self._ws().snapshot())

    def on_section_activated(self) -> None:
        """Refresh both Explorer filter preview and saved filter rows whenever this tab opens."""
        self.refresh_from_snapshot(self._ws().snapshot())

    def _refresh_explorer_preview(self) -> None:
        explorer = self.app.query_one("#pane-explorer", EventExplorerPane)
        spec = explorer.current_spec()
        text = (
            f"[bold]Current Event Explorer Filter:[/bold] [cyan]{spec.summary()}[/cyan]"
            if not spec.is_empty
            else "[dim]Current Event Explorer Filter: None (apply a filter in Explorer or Scientific Search to save one here).[/dim]"
        )
        self.query_one("#sf-current-explorer-filter", Static).update(text)

    def refresh_from_snapshot(self, snap: WorkspaceSnapshot) -> None:
        """Repopulate saved filters table from *snap*."""
        self._refresh_explorer_preview()
        tbl = self.query_one("#sf-table", DataTable)
        empty_box = self.query_one("#sf-empty-state", Static)
        tbl.clear()
        self._names = sorted(snap.saved_filters.keys())

        if not self._names:
            self._selected_name = None
            empty_box.update("[yellow]No saved filter pipelines yet.[/yellow]")
            empty_box.remove_class("hidden")
            tbl.add_class("hidden")
            self.query_one("#btn-sf-load", Button).disabled = True
            self.query_one("#btn-sf-delete", Button).disabled = True
            return

        empty_box.add_class("hidden")
        tbl.remove_class("hidden")
        for idx, name in enumerate(self._names):
            spec = snap.saved_filters[name]
            tbl.add_row(name, spec.summary(), key=str(idx))

        if self._selected_name not in self._names:
            self._selected_name = self._names[0]
        self.query_one("#btn-sf-load", Button).disabled = False
        self.query_one("#btn-sf-delete", Button).disabled = False

    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
        if event.data_table.id != "sf-table":
            return
        try:
            idx = int(str(event.row_key.value))
        except ValueError:
            return
        if 0 <= idx < len(self._names):
            self._selected_name = self._names[idx]

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        if event.data_table.id == "sf-table":
            self._load_selected()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        btn = event.button.id
        if btn == "btn-sf-load":
            self._load_selected()
        elif btn == "btn-sf-delete":
            self._confirm_delete_selected()
        elif btn == "btn-sf-save-current":
            self._save_current_explorer_filter()

    def _load_selected(self) -> None:
        if not self._selected_name:
            return
        spec = self._ws().snapshot().saved_filters.get(self._selected_name)
        if spec is None:
            return
        self.post_message(NavigateRequested("explorer", filter_spec=spec))
        self.app.notify(f"Loaded filter '{self._selected_name}' into Event Explorer.")

    def _confirm_delete_selected(self) -> None:
        name = self._selected_name
        if not name:
            return
        self.app.push_screen(
            ConfirmModal(
                "Delete Saved Filter?",
                f"Permanently delete saved filter pipeline '{name}' from saved_filters.json?",
                confirm_label="Delete",
            ),
            lambda confirmed: self._do_delete(name) if confirmed else None,
        )

    def _do_delete(self, name: str) -> None:
        if self._ws().delete_filter(name):
            self.query_one("#sf-status", Static).update(f"[yellow]Deleted filter '{name}'.[/yellow]")
            self.app.notify(f"Deleted filter '{name}'.", severity="warning")

    def _save_current_explorer_filter(self) -> None:
        name = self.query_one("#sf-new-name", Input).value.strip()
        explorer = self.app.query_one("#pane-explorer", EventExplorerPane)
        spec: FilterSpec = explorer.current_spec()
        status = self.query_one("#sf-status", Static)
        try:
            self._ws().save_filter(name, spec)
            self.query_one("#sf-new-name", Input).value = ""
            status.update(f"[green]Saved filter '{name}': {spec.summary()}[/green]")
            self.app.notify(f"Saved filter '{name}'.")
        except ValidationError as exc:
            status.update(f"[red]{exc}[/red]")
