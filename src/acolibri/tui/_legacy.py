from __future__ import annotations

"""Textual TUI for browsing and inspecting astronomy event data."""

import subprocess
from collections import Counter

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import DataTable, Footer, Header, Label, ListItem, ListView, Static

from ..models import Event
from ..taxonomy import taxonomy
from .theme import GLASS_SURFACE_CSS, install_themes


def _copy(text: str) -> None:
    """Copy text to macOS clipboard via pbcopy."""
    subprocess.run(["pbcopy"], input=text, text=True, check=False)


class AstroTUIApp(App):
    """Main TUI application routing to the configured screen."""

    CSS = (
        GLASS_SURFACE_CSS
        + """
    Screen {
        layout: vertical;
    }

    #schema-grid {
        height: 1fr;
    }

    .schema-panel {
        width: 1fr;
        height: 1fr;
        border: solid $primary;
        margin: 0 1;
        overflow-y: auto;
    }

    .schema-panel > ListView {
        height: 1fr;
    }

    #stats-summary {
        padding: 1;
        dock: top;
    }

    #stats-grid {
        height: 1fr;
    }

    .stat-panel {
        width: 1fr;
        height: 1fr;
        border: solid $primary;
        margin: 0 1;
        overflow-y: auto;
        padding: 0 1;
    }

    .stat-panel > ListView {
        height: 1fr;
    }

    #event-list-title {
        padding: 1 2;
        dock: top;
    }

    #event-list-table {
        height: 1fr;
        border: solid $primary;
    }

    #event-detail-table {
        height: 1fr;
        border: solid $primary;
    }

    #type-list {
        width: 1fr;
        border: solid $secondary;
        margin: 0 1;
    }

    #event-list {
        width: 2fr;
        border: solid $secondary;
        margin: 0 1;
    }

    #event-items {
        height: 1fr;
    }

    ListItem {
        padding: 0 1;
        min-height: 1;
    }

    ListItem > Label {
        padding: 0;
    }

    #event-items ListItem {
        padding: 0 2;
    }
    """
    )

    def __init__(self, events: list[Event] | None = None, mode: str = "schema", workspace=None):
        """Initialize the app with events (or workspace) and display mode."""
        super().__init__()
        install_themes(self)
        if events is None and workspace is not None:
            events = list(workspace.query_events(page_size=None).items)
        self._events = events or []
        self._mode = mode
        self._workspace = workspace

    def on_mount(self) -> None:
        """Push the initial screen matching the configured mode."""
        screen_map = {
            "schema": SchemaScreen(events=self._events),
            "stats": StatsScreen(events=self._events),
            "list": ListBrowserScreen(events=self._events),
        }
        self.push_screen(screen_map.get(self._mode, screen_map["schema"]))


class SchemaScreen(Screen):
    """Screen displaying taxonomy schema by types, observatories, and instruments."""

    def __init__(self, events: list[Event] | None = None):
        """Initialize the schema screen with optional events."""
        super().__init__()
        self._events = events

    BINDINGS = [
        Binding("q", "quit", "Quit"),
        Binding("escape", "quit", "Quit"),
    ]

    def compose(self) -> ComposeResult:
        """Build the schema browser layout with category panels."""
        yield Header(show_clock=True)
        self._schema = taxonomy.get_schema(self._events)
        self._counts = (
            taxonomy.get_schema_with_counts(self._events) if self._events else {}
        )
        with Horizontal(id="schema-grid"):
            for category in ("types", "observatories", "instruments"):
                cat_schema = self._schema.get(category, [])
                cat_counts = self._counts.get(category, {})
                items = [
                    ListItem(
                        Label(
                            f"{value}  ({cat_counts.get(value)})"
                            if cat_counts.get(value)
                            else value
                        ),
                        id=f"s_{category}_{i}",
                    )
                    for i, value in enumerate(cat_schema)
                ]
                with Vertical(classes="schema-panel"):
                    yield Label(category.title())
                    yield ListView(*items, id=f"list-{category}")
        yield Footer()

    def on_mount(self) -> None:
        """Set title, subtitle, and focus the types list."""
        self.title = "Acolibri Schema Browser"
        self.sub_title = "Tab/arrows: navigate | Enter: browse events | Q: quit"
        first = self.query_one("#list-types", ListView)
        first.focus()

    def action_quit(self) -> None:
        """Exit the application."""
        self.app.exit()

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        """Navigate to matching events when a schema item is selected."""
        item_id = event.item.id or ""
        if not item_id.startswith("s_"):
            return
        parts = item_id.split("_", 2)
        if len(parts) < 3:
            return
        _, category, idx_str = parts
        try:
            idx = int(idx_str)
        except ValueError:
            return
        values = self._schema.get(category, [])
        if idx >= len(values):
            return
        value = values[idx]
        if category == "types":
            matched = [
                e
                for e in (self._events or [])
                if e.event_type.lower() == value.lower()
            ]
        else:
            field = category.rstrip("s")
            matched = [
                e for e in (self._events or []) if e.matches(field, value)
            ]
        if matched:
            self.app.push_screen(
                EventListScreen(matched, f"{category.title()}: {value}")
            )


class StatsScreen(Screen):
    """Screen displaying summary statistics for events."""

    def __init__(self, events: list[Event]):
        """Initialize the stats screen with a list of events."""
        super().__init__()
        self._events = events

    BINDINGS = [
        Binding("q", "quit", "Quit"),
        Binding("escape", "quit", "Quit"),
    ]

    def compose(self) -> ComposeResult:
        """Build the stats layout with count summaries and top-15 lists."""
        yield Header(show_clock=True)
        events = self._events
        self._type_counts = Counter(e.event_type for e in events)
        self._obs_counts = Counter(e.observatory or "unknown" for e in events)
        self._inst_counts = Counter(e.instrument or "unknown" for e in events)
        total = len(events)
        nd = len(self._type_counts)
        no = len(self._obs_counts)
        ni = len(self._inst_counts)
        yield Static(
            f"[bold]Total:[/bold] {total}  "
            f"[bold]Types:[/bold] {nd}  "
            f"[bold]Observatories:[/bold] {no}  "
            f"[bold]Instruments:[/bold] {ni}",
            id="stats-summary",
        )
        with Horizontal(id="stats-grid"):
            for field, title, counts in [
                ("type", "Types", self._type_counts),
                ("observatory", "Observatories", self._obs_counts),
                ("instrument", "Instruments", self._inst_counts),
            ]:
                items = [
                    ListItem(
                        Label(f"{name}  ({count})"),
                        id=f"st_{field}_{i}",
                    )
                    for i, (name, count) in enumerate(counts.most_common(15))
                ]
                with Vertical(classes="stat-panel"):
                    yield Label(f"[bold cyan]{title}[/bold cyan]")
                    yield ListView(*items, id=f"stats-list-{field}")
        yield Footer()

    def on_mount(self) -> None:
        """Set the title and subtitle for the stats screen."""
        self.title = "Acolibri Statistics"
        self.sub_title = "Enter: browse events | Q: quit"

    def action_quit(self) -> None:
        """Exit the application."""
        self.app.exit()

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        """Navigate to matching events when a stat item is selected."""
        item_id = event.item.id or ""
        if not item_id.startswith("st_"):
            return
        parts = item_id.split("_", 2)
        if len(parts) < 3:
            return
        _, field, idx_str = parts
        try:
            idx = int(idx_str)
        except ValueError:
            return
        counts_map = {
            "type": self._type_counts,
            "observatory": self._obs_counts,
            "instrument": self._inst_counts,
        }
        counts = counts_map.get(field)
        if counts is None:
            return
        values = counts.most_common(15)
        if idx >= len(values):
            return
        value = values[idx][0]
        if field == "type":
            matched = [
                e
                for e in self._events
                if e.event_type.lower() == value.lower()
            ]
        else:
            matched = [
                e
                for e in self._events
                if e.matches(field, value)
            ]
        if matched:
            self.app.push_screen(
                EventListScreen(matched, f"{field.title()}: {value}")
            )


class ListBrowserScreen(Screen):
    """Screen for browsing events by type in a two-panel list view."""

    def __init__(self, events: list[Event]):
        """Initialize the list browser with events."""
        super().__init__()
        self._events = events
        self._selected_type: str | None = None
        self._type_values: list[str] = []

    BINDINGS = [
        Binding("q", "quit", "Quit"),
        Binding("escape", "quit", "Quit"),
    ]

    def compose(self) -> ComposeResult:
        """Build the two-panel layout with type and event lists."""
        yield Header(show_clock=True)
        yield Horizontal(
            ListView(id="type-list"),
            ListView(id="event-list"),
        )
        yield Footer()

    def on_mount(self) -> None:
        """Set title and build the type list on startup."""
        self.title = "Acolibri Event Browser"
        self.sub_title = "Tab: switch panel | Enter: select | Q: quit"
        self._build_type_list()

    def _build_type_list(self) -> None:
        """Populate the left panel with sorted event types and their counts."""
        counts = Counter(e.event_type for e in self._events)
        self._type_values = sorted(counts)
        type_list = self.query_one("#type-list", ListView)
        type_list.clear()
        for i, event_type in enumerate(self._type_values):
            type_list.append(
                ListItem(
                    Label(f"{event_type}  ({counts[event_type]})"),
                    id=f"ts-{i}",
                )
            )

    def _build_event_list(self, event_type: str) -> None:
        """Populate the right panel with events matching the selected type."""
        event_list = self.query_one("#event-list", ListView)
        event_list.clear()
        for i, e in enumerate(
            [ev for ev in self._events if ev.matches_type(event_type)][:50]
        ):
            event_list.append(
                ListItem(
                    Label(f"{e.name}  [dim]{e.time or ''}[/dim]"),
                    id=f"ev-{i}",
                )
            )

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        """Handle selection of a type or an event in the list panels."""
        item_id = event.item.id or ""
        if item_id.startswith("ts-"):
            try:
                idx = int(item_id[len("ts-") :])
            except ValueError:
                return
            if 0 <= idx < len(self._type_values):
                self._selected_type = self._type_values[idx]
                self._build_event_list(self._selected_type)
        elif item_id.startswith("ev-"):
            try:
                idx = int(item_id[len("ev-") :])
            except ValueError:
                return
            type_events = [
                ev
                for ev in self._events
                if ev.matches_type(self._selected_type or "")
            ]
            if 0 <= idx < len(type_events):
                self.app.push_screen(EventDetailScreen(type_events[idx]))

    def action_quit(self) -> None:
        """Exit the application."""
        self.app.exit()


class EventListScreen(Screen):
    """Screen displaying a filtered list of events in a data table."""

    def __init__(self, events: list[Event], title: str = ""):
        """Initialize the event list screen with events and title."""
        super().__init__()
        self._events = events[:200]
        self._title = title
        self._current_row: int = 0

    BINDINGS = [
        Binding("q", "back", "Back"),
        Binding("escape", "back", "Back"),
        Binding("c", "copy", "Copy"),
        Binding("y", "copy", "Copy"),
    ]

    def compose(self) -> ComposeResult:
        """Build the data table layout for event listing."""
        yield Header(show_clock=True)
        yield Static(f"[bold]{self._title}  ({len(self._events)} events)[/bold]", id="event-list-title")
        yield DataTable(id="event-list-table", cursor_type="row", zebra_stripes=True)
        yield Footer()

    def on_mount(self) -> None:
        """Configure the data table columns and populate rows."""
        self.sub_title = "arrows: navigate | Enter: detail | C/Y: copy row | Q: back"
        table = self.query_one("#event-list-table", DataTable)
        table.add_column("Name", width=40)
        table.add_column("Time", width=30)
        table.add_column("Type", width=16)
        for i, e in enumerate(self._events):
            table.add_row(e.name, e.time or "", e.event_type or "", key=str(i))

    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
        """Track the currently highlighted row index."""
        self._current_row = int(event.row_key.value)

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        """Push the detail screen for the selected event."""
        idx = int(event.row_key.value)
        if 0 <= idx < len(self._events):
            self.app.push_screen(EventDetailScreen(self._events[idx]))

    def action_copy(self) -> None:
        """Copy the highlighted row as tab-separated values to clipboard."""
        idx = self._current_row
        if 0 <= idx < len(self._events):
            e = self._events[idx]
            _copy(f"{e.name}\t{e.time or ''}\t{e.event_type or ''}")

    def action_back(self) -> None:
        """Return to the previous screen."""
        self.app.pop_screen()


class EventDetailScreen(Screen):
    """Screen showing full details of a single event."""

    def __init__(self, event: Event):
        """Initialize the detail screen with an event."""
        super().__init__()
        self._event = event
        self._current_row: int = 0
        self._fields: list[tuple[str, str]] = []

    BINDINGS = [
        Binding("q", "back", "Back"),
        Binding("escape", "back", "Back"),
        Binding("c", "copy_row", "Copy row"),
        Binding("y", "copy_row", "Copy row"),
        Binding("a", "copy_all", "Copy all"),
    ]

    def compose(self) -> ComposeResult:
        """Build the detail layout with a field-value data table."""
        yield Header(show_clock=True)
        yield DataTable(id="event-detail-table", cursor_type="row", zebra_stripes=True)
        yield Footer()

    def on_mount(self) -> None:
        """Set title and populate the data table with event fields."""
        self.title = self._event.name or "Event Detail"
        self.sub_title = "arrows: navigate | C/Y: copy row | A: copy all | Q: back"
        self._fields = list(self._event.display_fields())
        table = self.query_one("#event-detail-table", DataTable)
        table.add_column("Field", width=28)
        table.add_column("Value")
        for field, value in self._fields:
            table.add_row(field, value, key=field)

    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
        """Track the currently highlighted field row."""
        matches = [i for i, (f, _) in enumerate(self._fields) if f == event.row_key.value]
        if matches:
            self._current_row = matches[0]

    def action_copy_row(self) -> None:
        """Copy the highlighted field-value row as tab-separated text."""
        idx = self._current_row
        if 0 <= idx < len(self._fields):
            field, value = self._fields[idx]
            _copy(f"{field}\t{value}")

    def action_copy_all(self) -> None:
        """Copy all field-value rows as tab-separated text to clipboard."""
        _copy("\n".join(f"{f}\t{v}" for f, v in self._fields))

    def action_back(self) -> None:
        """Return to the previous screen."""
        self.app.pop_screen()
