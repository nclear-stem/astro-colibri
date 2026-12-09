"""Full-fidelity Event Detail screen preserving 100% of ``Event.display_fields()``.

Mandatory requirements enforced here:
* Displays every ``(field, value)`` returned by ``Event.display_fields()`` in exact order.
* Never silently truncates long or multi-line values (uses automatic row heights plus
  an expandable full-value modal).
* Preserves Copy Row (``c``/``y``), Copy All (``a``), Save/Export, optional grouped view
  toggle (verified bijection over ``display_fields()``), and Back navigation (``q``/``Esc``).
"""

from __future__ import annotations

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Button, DataTable, Footer, Header, Input, Static, TextArea

from ...models import Event
from ...workspace import EventDetail, Workspace, WorkspaceError
from ..widgets.modals import LongValueModal


class EventDetailScreen(Screen[None]):
    """Full Event Detail screen displaying every field from ``Event.display_fields()``."""

    BINDINGS = [
        Binding("q", "back", "Back", priority=False),
        Binding("escape", "back", "Back"),
        Binding("c", "copy_row", "Copy row", priority=False),
        Binding("y", "copy_row", "Copy row", priority=False),
        Binding("a", "copy_all", "Copy all", priority=False),
        Binding("v", "expand_value", "Expand value", priority=False),
        Binding("g", "toggle_groups", "Toggle groups", priority=False),
    ]

    DEFAULT_CSS = """
    EventDetailScreen {
        layout: vertical;
    }

    #detail-header-bar {
        height: auto;
        padding: 1 2;
        border-bottom: solid $secondary;
        background: $surface;
    }

    #detail-toolbar {
        height: auto;
        padding: 0 2 1 2;
        background: $surface;
    }

    #detail-toolbar Button {
        margin-right: 1;
    }

    #event-detail-table {
        height: 1fr;
        border: round $secondary;
        margin: 0 1;
    }

    #event-detail-table:focus {
        border: round $primary;
    }

    #detail-status {
        height: 1;
        padding: 0 2;
        color: $text-muted;
    }
    """

    def __init__(self, event: Event, workspace: Workspace | None = None) -> None:
        """Initialize the detail screen for *event* (supports legacy 1-arg construction)."""
        super().__init__()
        self._event = event
        self._workspace = workspace
        self._detail: EventDetail | None = None
        self._grouped = False
        self._row_entries: list[tuple[str, str] | None] = []
        self._current_index: int = 0

    def _get_workspace(self) -> Workspace:
        if self._workspace is not None:
            return self._workspace
        return self.app.workspace  # type: ignore[attr-defined]

    def _text_input_focused(self) -> bool:
        return isinstance(self.focused, (Input, TextArea))

    def compose(self) -> ComposeResult:
        """Build the header summary, action toolbar, full-fidelity table, and footer."""
        yield Header(show_clock=False)
        with Vertical(id="detail-header-bar"):
            yield Static(
                f"[bold cyan]{self._event.name or 'Event Detail'}[/bold cyan]  "
                f"[bold]{self._event.event_type}[/bold]  "
                f"[dim]{self._event.time or ''}  ·  {self._event.observatory or 'unknown'} / "
                f"{self._event.instrument or 'unknown'}[/dim]",
                id="detail-title-banner",
            )
        with Horizontal(id="detail-toolbar"):
            yield Button("← Back (Esc)", id="btn-detail-back", variant="default")
            yield Button("Copy Row (C)", id="btn-detail-copy-row", variant="primary")
            yield Button("Copy All (A)", id="btn-detail-copy-all", variant="primary")
            yield Button("Expand Value (V)", id="btn-detail-expand", variant="default")
            yield Button("View: Ordered (G)", id="btn-detail-groups", variant="default")
            yield Button("Save JSON", id="btn-detail-save-json", variant="default")
            yield Button("Save XML", id="btn-detail-save-xml", variant="default")
        yield DataTable(id="event-detail-table", cursor_type="row", zebra_stripes=True)
        yield Static("", id="detail-status")
        yield Footer()

    def on_mount(self) -> None:
        """Load canonical ``EventDetail`` from ``Workspace.inspect_event`` and populate rows."""
        ws = self._get_workspace()
        self._detail = ws.inspect_event(self._event)
        self.title = self._event.name or "Event Detail"
        self.sub_title = "C/Y: copy row | A: copy all | V/Enter: expand | G: group view | Q/Esc: back"

        table = self.query_one("#event-detail-table", DataTable)
        table.add_column("Field", width=28)
        table.add_column("Value")
        self._populate_table()
        table.focus()

    def _populate_table(self) -> None:
        """Render either canonical ``display_fields()`` order or grouped bijection view."""
        assert self._detail is not None
        table = self.query_one("#event-detail-table", DataTable)
        table.clear()
        self._row_entries = []
        self._current_index = 0

        if not self._grouped:
            for idx, (field, value) in enumerate(self._detail.fields):
                self._row_entries.append((field, value))
                table.add_row(field, value, height=None, key=f"row-{idx}")
        else:
            row_idx = 0
            for group in self._detail.groups:
                self._row_entries.append(None)
                table.add_row(
                    f"── {group.name} ──",
                    f"({len(group.fields)} fields)",
                    height=1,
                    key=f"grp-{row_idx}",
                )
                row_idx += 1
                for field, value in group.fields:
                    self._row_entries.append((field, value))
                    table.add_row(field, value, height=None, key=f"row-{row_idx}")
                    row_idx += 1

        mode_label = "Grouped" if self._grouped else "Ordered"
        self.query_one("#btn-detail-groups", Button).label = f"View: {mode_label} (G)"
        self.query_one("#detail-status", Static).update(
            f"{len(self._detail.fields)} fields displayed from Event.display_fields()  |  Mode: {mode_label}"
        )

    @property
    def rendered_fields(self) -> list[tuple[str, str]]:
        """Return all field-value pairs currently populated in the table (excluding group dividers)."""
        return [entry for entry in self._row_entries if entry is not None]

    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
        """Track the currently highlighted row index."""
        key = str(event.row_key.value or "")
        if key.startswith("row-"):
            try:
                self._current_index = int(key.removeprefix("row-"))
            except ValueError:
                pass
        elif key.startswith("grp-"):
            try:
                self._current_index = int(key.removeprefix("grp-"))
            except ValueError:
                pass

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        """Open the scrollable full-value viewer when pressing Enter on a field row."""
        self.action_expand_value()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Dispatch toolbar button actions."""
        btn = event.button.id
        if btn == "btn-detail-back":
            self.action_back()
        elif btn == "btn-detail-copy-row":
            self.action_copy_row()
        elif btn == "btn-detail-copy-all":
            self.action_copy_all()
        elif btn == "btn-detail-expand":
            self.action_expand_value()
        elif btn == "btn-detail-groups":
            self.action_toggle_groups()
        elif btn == "btn-detail-save-json":
            self._save_event("json")
        elif btn == "btn-detail-save-xml":
            self._save_event("xml")

    def _current_pair(self) -> tuple[str, str] | None:
        if 0 <= self._current_index < len(self._row_entries):
            return self._row_entries[self._current_index]
        return None

    def _save_event(self, fmt: str) -> None:
        """Save this event to a timestamped JSON/XML file under data_dir."""
        ws = self._get_workspace()
        try:
            res = ws.export_events([self._event], fmt=fmt, output="auto")  # type: ignore[arg-type]
            self.app.notify(f"Saved event to {res.output}", severity="information")
        except WorkspaceError as exc:
            self.app.notify(str(exc), severity="error")

    def action_copy_row(self) -> None:
        """Copy the highlighted field-value pair as tab-separated text."""
        if self._text_input_focused():
            return
        pair = self._current_pair()
        if pair is None:
            self.app.notify("Select a field row to copy.", severity="warning")
            return
        field, value = pair
        res = self._get_workspace().copy_to_clipboard(f"{field}\t{value}")
        self.app.notify(res.message, severity="information" if res.ok else "warning")

    def action_copy_all(self) -> None:
        """Copy every ``Event.display_fields()`` row in canonical order."""
        if self._text_input_focused() or self._detail is None:
            return
        res = self._get_workspace().copy_to_clipboard(self._detail.format_all())
        self.app.notify(res.message, severity="information" if res.ok else "warning")

    def action_expand_value(self) -> None:
        """Open a scrollable modal displaying the full value of the highlighted field."""
        if self._text_input_focused():
            return
        pair = self._current_pair()
        if pair is None:
            return
        field, value = pair
        self.app.push_screen(LongValueModal(field, value))

    def action_toggle_groups(self) -> None:
        """Toggle between canonical ``display_fields()`` order and grouped view."""
        if self._text_input_focused():
            return
        self._grouped = not self._grouped
        self._populate_table()

    def action_back(self) -> None:
        """Return cleanly to the previous screen (preserving Event Explorer context)."""
        if self._text_input_focused():
            return
        self.app.pop_screen()
