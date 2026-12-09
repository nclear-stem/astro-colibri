"""Global Command Palette modal (Ctrl+P) backed by ``TuiActionSpec`` catalog.

Directly invokes real workspace actions and section navigation — never simulates
CLI text commands.
"""

from __future__ import annotations

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.widgets import Input, Label, ListItem, ListView, Static

from ...ports import ConnectionStatus
from ..navigation import TuiActionSpec, search_actions


class _PaletteItem(ListItem):
    """ListItem storing a Command Palette match index without static DOM IDs."""

    def __init__(self, label: str, match_index: int) -> None:
        super().__init__(Label(label))
        self.match_index = match_index


class CommandPaletteModal(ModalScreen[None]):
    """Fuzzy-searchable modal invoking declarative ``TuiActionSpec`` handlers."""

    BINDINGS = [
        Binding("escape", "close", "Close"),
    ]

    DEFAULT_CSS = """
    CommandPaletteModal {
        align: center top;
    }

    #palette-dialog {
        width: 76;
        max-width: 92%;
        height: auto;
        max-height: 24;
        margin-top: 2;
        border: round $accent;
        background: $surface;
        padding: 1 2;
    }

    #palette-dialog:ansi {
        background: ansi_default;
    }

    #palette-title {
        margin-bottom: 1;
    }

    #palette-input {
        margin-bottom: 1;
    }

    #palette-results {
        height: auto;
        max-height: 14;
        border: round $secondary;
    }

    #palette-results ListItem {
        padding: 0 1;
        height: 1;
    }
    """

    def __init__(self, connection_status: ConnectionStatus) -> None:
        super().__init__()
        self._connection_status = connection_status
        self._matches: list[tuple[TuiActionSpec, bool, str]] = []

    def compose(self) -> ComposeResult:
        with Vertical(id="palette-dialog"):
            yield Static("[bold cyan]Command Palette[/bold cyan]  [dim]Type to filter · Enter to run · Esc to close[/dim]", id="palette-title")
            yield Input(placeholder="Search actions (e.g. cone, stats, export, observer, tasks)...", id="palette-input")
            yield ListView(id="palette-results")

    def on_mount(self) -> None:
        self._refresh_matches("")
        self.query_one("#palette-input", Input).focus()

    def _refresh_matches(self, query: str) -> None:
        self._matches = search_actions(query, connection_status=self._connection_status)
        lv = self.query_one("#palette-results", ListView)
        lv.clear()
        for idx, (spec, available, _reason) in enumerate(self._matches):
            shortcut_part = f"  [dim][{spec.shortcut}][/dim]" if spec.shortcut else ""
            avail_part = "" if available else "  [yellow](Offline)[/yellow]"
            lv.append(_PaletteItem(f"{spec.title}{shortcut_part}{avail_part}", idx))
        if self._matches:
            lv.index = 0

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id == "palette-input":
            self._refresh_matches(event.value)

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "palette-input" and self._matches:
            self._run_index(0)

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        if event.list_view.id != "palette-results" or not isinstance(event.item, _PaletteItem):
            return
        self._run_index(event.item.match_index)

    def _run_index(self, idx: int) -> None:
        if not (0 <= idx < len(self._matches)):
            return
        spec, available, reason = self._matches[idx]
        if not available:
            self.app.notify(reason, severity="warning")
            return
        self.dismiss(None)
        self.app.execute_palette_action(spec)  # type: ignore[attr-defined]

    def action_close(self) -> None:
        self.dismiss(None)
