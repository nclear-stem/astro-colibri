"""Paginated Event Explorer pane with filtering, search, sorting, multi-select, and save/export."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.widgets import Button, DataTable, Input, Select, Static, TextArea

from ...models import Event
from ...workspace import (
    EventPage,
    FilterSpec,
    SortField,
    Workspace,
    WorkspaceError,
    WorkspaceSnapshot,
)
from ..messages import EventHighlighted, NavigateRequested, OpenEventDetail

_SORT_OPTIONS: list[tuple[str, SortField]] = [
    ("Sort: Time", "time"),
    ("Sort: Name", "name"),
    ("Sort: Type", "type"),
    ("Sort: Observatory", "observatory"),
    ("Sort: Instrument", "instrument"),
]

_PAGE_SIZE_OPTIONS: list[tuple[str, int]] = [
    ("25 / page", 25),
    ("50 / page", 50),
    ("100 / page", 100),
]


class EventExplorerPane(Vertical):
    """Full-dataset paginated Event Explorer replacing hidden 50/200 caps."""

    BINDINGS = [
        Binding("space", "toggle_select", "Select", priority=False),
        Binding("c", "copy_row", "Copy row", priority=False),
        Binding("y", "copy_row", "Copy row", priority=False),
        Binding("[", "prev_page", "Prev page", priority=False),
        Binding("]", "next_page", "Next page", priority=False),
    ]

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._external_spec: FilterSpec = FilterSpec.empty()
        self._selected_type: str = "__all__"
        self._search_text: str = ""
        self._sort_by: SortField = "time"
        self._descending: bool = True
        self._page_num: int = 1
        self._page_size: int = 50
        self._page: EventPage | None = None
        self._cursor_idx: int = 0
        self._selected_events: dict[str, Event] = {}
        self._updating_controls: bool = False

    def _ws(self) -> Workspace:
        return self.app.workspace  # type: ignore[attr-defined]

    def _text_input_focused(self) -> bool:
        return isinstance(self.app.focused, (Input, TextArea))

    def compose(self) -> ComposeResult:
        """Compose filter bar, active filter badge, paginated DataTable, pager, and bulk actions."""
        yield Static("[bold]Event Explorer[/bold]  [dim]Paginated Local Cache Browser[/dim]", classes="pane-title")
        with Horizontal(id="explorer-controls"):
            yield Input(placeholder="Search name, ID, type, observatory...", id="explorer-search")
            yield Button("Clear", id="btn-explorer-clear", variant="default")
        with Horizontal(id="explorer-controls-row2"):
            yield Select([("All Types", "__all__")], value="__all__", allow_blank=False, id="explorer-type-select")
            yield Select(_SORT_OPTIONS, value="time", allow_blank=False, id="explorer-sort-select")
            yield Button("Desc ↓", id="btn-sort-dir", variant="default")

        yield Static("", id="explorer-filter-banner", classes="filter-banner hidden")
        yield Static("", id="explorer-empty-state", classes="empty-banner hidden")
        yield DataTable(id="explorer-table", cursor_type="row", zebra_stripes=True)

        with Horizontal(id="explorer-pager"):
            yield Button("← Prev", id="btn-page-prev", variant="default")
            yield Static("Page 1 / 1", id="explorer-page-info")
            yield Button("Next →", id="btn-page-next", variant="default")
            yield Select(_PAGE_SIZE_OPTIONS, value=50, allow_blank=False, id="explorer-pagesize-select")

        with Horizontal(id="explorer-actions"):
            yield Button("Detail", id="btn-exp-detail", variant="primary", compact=True)
            yield Button("Select", id="btn-exp-select", variant="default", compact=True)
            yield Button("Save JSON", id="btn-exp-save-json", variant="default", compact=True)
            yield Button("Save XML", id="btn-exp-save-xml", variant="default", compact=True)
            yield Button("Export", id="btn-exp-export", variant="default", compact=True)
            yield Button("Clear Sel", id="btn-exp-clear-sel", variant="default", compact=True)

    def on_mount(self) -> None:
        """Configure table columns and load initial page."""
        table = self.query_one("#explorer-table", DataTable)
        table.add_column("Sel", width=5)
        table.add_column("Name", width=28)
        table.add_column("Time", width=22)
        table.add_column("Type", width=14)
        table.add_column("Observatory", width=16)
        table.add_column("Instrument", width=16)
        self._sync_type_options()
        self.refresh_events()

    def refresh_from_snapshot(self, _snap: WorkspaceSnapshot) -> None:
        """Refresh options and current page whenever cache changes."""
        self._sync_type_options()
        self.refresh_events()

    def apply_filter(
        self,
        spec: FilterSpec | None = None,
        *,
        search: str | None = None,
        focus_search: bool = False,
    ) -> None:
        """Apply an incoming ``FilterSpec`` (e.g. from Taxonomy, Saved Filters, or Search)."""
        if spec is not None:
            self._external_spec = spec
            self._selected_type = "__all__"
            self._updating_controls = True
            try:
                self.query_one("#explorer-type-select", Select).value = "__all__"
            finally:
                self._updating_controls = False
        if search is not None:
            self._search_text = search
            self._updating_controls = True
            try:
                self.query_one("#explorer-search", Input).value = search
            finally:
                self._updating_controls = False
        self._page_num = 1
        self.refresh_events()
        if focus_search:
            self.query_one("#explorer-search", Input).focus()

    def _effective_spec(self) -> FilterSpec:
        """Combine external filter (Taxonomy/Saved Filter/Search) with quick Type dropdown."""
        type_spec = (
            FilterSpec.by_type(self._selected_type)
            if self._selected_type and self._selected_type != "__all__"
            else FilterSpec.empty()
        )
        return self._external_spec & type_spec

    def current_spec(self) -> FilterSpec:
        """Return the currently active combined ``FilterSpec``."""
        return self._effective_spec()

    def current_search(self) -> str:
        """Return the active free-text search string."""
        return self._search_text

    def selected_events(self) -> list[Event]:
        """Return multi-selected events, or the currently highlighted single event."""
        if self._selected_events:
            return list(self._selected_events.values())
        ev = self._highlighted_event()
        return [ev] if ev is not None else []

    def _highlighted_event(self) -> Event | None:
        if self._page and 0 <= self._cursor_idx < len(self._page.items):
            return self._page.items[self._cursor_idx]
        return None

    def _sync_type_options(self) -> None:
        """Keep the quick Type dropdown synchronized with cached events + taxonomy."""
        tax = self._ws().taxonomy()
        counts = tax.counts.get("types", {})
        present_types = sorted(t for t, c in counts.items() if c > 0)
        options: list[tuple[str, str]] = [("All Types", "__all__")] + [
            (f"{t} ({counts[t]})", t) for t in present_types
        ]
        sel = self.query_one("#explorer-type-select", Select)
        self._updating_controls = True
        try:
            current = self._selected_type
            sel.set_options(options)
            valid_vals = {val for _, val in options}
            sel.value = current if current in valid_vals else "__all__"
            self._selected_type = str(sel.value)
        finally:
            self._updating_controls = False

    def refresh_events(self) -> None:
        """Query the workspace for the active page and repopulate the table."""
        spec = self._effective_spec()
        page = self._ws().query_events(
            spec,
            search=self._search_text,
            sort_by=self._sort_by,
            descending=self._descending,
            page=self._page_num,
            page_size=self._page_size,
        )
        self._page = page
        self._page_num = page.page

        banner = self.query_one("#explorer-filter-banner", Static)
        if not spec.is_empty or self._search_text.strip():
            parts = []
            if not spec.is_empty:
                parts.append(f"Filter: [bold cyan]{spec.summary()}[/bold cyan]")
            if self._search_text.strip():
                parts.append(f"Search: [bold]{self._search_text.strip()}[/bold]")
            if self._selected_events:
                parts.append(f"Selected: [bold green]{len(self._selected_events)}[/bold green]")
            banner.update("  |  ".join(parts))
            banner.remove_class("hidden")
        elif self._selected_events:
            banner.update(f"Multi-selected: [bold green]{len(self._selected_events)} event(s)[/bold green]")
            banner.remove_class("hidden")
        else:
            banner.add_class("hidden")

        table = self.query_one("#explorer-table", DataTable)
        empty_box = self.query_one("#explorer-empty-state", Static)
        table.clear()

        if page.total_cached == 0:
            empty_box.update(
                "[yellow]No cached events available yet.[/yellow] "
                "Go to [bold]Data Management[/bold] to fetch events from Astro-COLIBRI."
            )
            empty_box.remove_class("hidden")
            table.add_class("hidden")
            self.post_message(EventHighlighted(None))
        elif page.total_items == 0:
            empty_box.update(
                "[yellow]No events match the current filter or search criteria.[/yellow] "
                "Click [bold]Clear[/bold] to reset filters."
            )
            empty_box.remove_class("hidden")
            table.add_class("hidden")
            self.post_message(EventHighlighted(None))
        else:
            empty_box.add_class("hidden")
            table.remove_class("hidden")
            for idx, ev in enumerate(page.items):
                ev_key = self._event_identity(ev)
                marker = "[x]" if ev_key in self._selected_events else "[ ]"
                table.add_row(
                    marker,
                    ev.name,
                    ev.time or "",
                    ev.event_type,
                    ev.observatory or "",
                    ev.instrument or "",
                    key=str(idx),
                )
            self._cursor_idx = min(self._cursor_idx, max(0, len(page.items) - 1))
            self.post_message(EventHighlighted(page.items[self._cursor_idx]))

        self.query_one("#explorer-page-info", Static).update(
            f"Showing {page.start_index:,}–{page.end_index:,} of {page.total_items:,} matched "
            f"({page.total_cached:,} cached)  |  Page {page.page} / {page.total_pages}"
        )
        self.query_one("#btn-page-prev", Button).disabled = not page.has_prev
        self.query_one("#btn-page-next", Button).disabled = not page.has_next

    @staticmethod
    def _event_identity(ev: Event) -> str:
        return str(ev.get("astro_colibri_id") or ev.get("archive_id") or ev.get("identifier") or ev.name)

    # ── Event Handlers ────────────────────────────────────────────────────────

    def on_input_changed(self, event: Input.Changed) -> None:
        if self._updating_controls or event.input.id != "explorer-search":
            return
        self._search_text = event.value
        self._page_num = 1
        self.refresh_events()

    def on_select_changed(self, event: Select.Changed) -> None:
        if self._updating_controls or event.value is Select.BLANK:
            return
        if event.select.id == "explorer-type-select":
            self._selected_type = str(event.value)
            self._page_num = 1
            self.refresh_events()
        elif event.select.id == "explorer-sort-select":
            self._sort_by = event.value  # type: ignore[assignment]
            self._page_num = 1
            self.refresh_events()
        elif event.select.id == "explorer-pagesize-select":
            self._page_size = int(event.value)
            self._page_num = 1
            self.refresh_events()

    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
        if event.data_table.id != "explorer-table":
            return
        try:
            self._cursor_idx = int(str(event.row_key.value))
        except ValueError:
            return
        self.post_message(EventHighlighted(self._highlighted_event()))

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        if event.data_table.id != "explorer-table":
            return
        try:
            self._cursor_idx = int(str(event.row_key.value))
        except ValueError:
            return
        ev = self._highlighted_event()
        if ev is not None:
            self.post_message(OpenEventDetail(ev))

    def on_button_pressed(self, event: Button.Pressed) -> None:
        btn = event.button.id
        if btn == "btn-sort-dir":
            self._descending = not self._descending
            event.button.label = "Desc ↓" if self._descending else "Asc ↑"
            self._page_num = 1
            self.refresh_events()
        elif btn == "btn-explorer-clear":
            self._external_spec = FilterSpec.empty()
            self._selected_type = "__all__"
            self._search_text = ""
            self._page_num = 1
            self._updating_controls = True
            try:
                self.query_one("#explorer-search", Input).value = ""
                self.query_one("#explorer-type-select", Select).value = "__all__"
            finally:
                self._updating_controls = False
            self.refresh_events()
        elif btn == "btn-page-prev":
            self.action_prev_page()
        elif btn == "btn-page-next":
            self.action_next_page()
        elif btn == "btn-exp-detail":
            ev = self._highlighted_event()
            if ev is not None:
                self.post_message(OpenEventDetail(ev))
        elif btn == "btn-exp-select":
            self.action_toggle_select()
        elif btn == "btn-exp-clear-sel":
            self._selected_events.clear()
            self.refresh_events()
        elif btn == "btn-exp-save-json":
            self._save_selection("json")
        elif btn == "btn-exp-save-xml":
            self._save_selection("xml")
        elif btn == "btn-exp-export":
            self.post_message(NavigateRequested("data", tab="export"))

    def _save_selection(self, fmt: str) -> None:
        targets = self.selected_events()
        if not targets:
            self.app.notify("No event selected to save.", severity="warning")
            return
        try:
            res = self._ws().export_events(targets, fmt=fmt, output="auto")  # type: ignore[arg-type]
            self.app.notify(f"Saved {res.count} event(s) to {res.output}", severity="information")
        except WorkspaceError as exc:
            self.app.notify(str(exc), severity="error")

    # ── Focus-Safe Actions ────────────────────────────────────────────────────

    def action_toggle_select(self) -> None:
        """Toggle multi-selection for the highlighted row."""
        if self._text_input_focused():
            return
        ev = self._highlighted_event()
        if ev is None:
            return
        ev_key = self._event_identity(ev)
        if ev_key in self._selected_events:
            del self._selected_events[ev_key]
        else:
            self._selected_events[ev_key] = ev
        self.refresh_events()

    def action_copy_row(self) -> None:
        """Copy highlighted event summary row to clipboard."""
        if self._text_input_focused():
            return
        ev = self._highlighted_event()
        if ev is None:
            return
        res = self._ws().copy_to_clipboard(f"{ev.name}\t{ev.time or ''}\t{ev.event_type}")
        self.app.notify(res.message, severity="information" if res.ok else "warning")

    def action_prev_page(self) -> None:
        """Go to previous page."""
        if self._text_input_focused():
            return
        if self._page and self._page.has_prev:
            self._page_num -= 1
            self._cursor_idx = 0
            self.refresh_events()

    def action_next_page(self) -> None:
        """Go to next page."""
        if self._text_input_focused():
            return
        if self._page and self._page.has_next:
            self._page_num += 1
            self._cursor_idx = 0
            self.refresh_events()
