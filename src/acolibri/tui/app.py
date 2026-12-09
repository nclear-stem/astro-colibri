"""Main Textual workspace application (``AstroTUIApp``) with responsive 3-tier layout.

Provides:
* Global top status bar (API / Cache / Tasks / UTC) and bottom context status bar.
* Fixed left sidebar navigation covering all 10 primary sections + Settings & Help.
* Central ``ContentSwitcher`` workspace preserving pane state across switches & detail pushes.
* Optional right-hand Event Inspector panel on wide screens (>= 120 cols).
* Thread-safe reactive subscription bridge from ``Workspace`` to all mounted panes.
* Focus-safe keybindings (single-letter shortcuts never steal typing inside Inputs).
"""

from __future__ import annotations

import threading

from textual import on
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.events import Resize
from textual.widgets import ContentSwitcher, Input, Label, ListItem, ListView, Static, TextArea

from ..models import Event
from ..workspace import FilterSpec, Workspace
from .messages import EventHighlighted, NavigateRequested, OpenEventDetail, WorkspaceChanged
from .navigation import (
    ALL_SECTIONS,
    PRIMARY_SECTIONS,
    SYSTEM_SECTIONS,
    SectionId,
    TuiActionSpec,
    resolve_section,
)
from .screens.analytics import AnalyticsPane
from .screens.dashboard import DashboardPane
from .screens.data_management import DataManagementPane
from .screens.event_detail import EventDetailScreen
from .screens.event_explorer import EventExplorerPane
from .screens.history import HistoryPane
from .screens.observer import ObserverPane
from .screens.saved_filters import SavedFiltersPane
from .screens.scientific_search import ScientificSearchPane
from .screens.settings_help import HelpPane, SettingsPane
from .screens.task_manager import TaskManagerPane
from .screens.taxonomy import TaxonomyPane
from .theme import GLASS_SURFACE_CSS, install_themes, next_theme
from .widgets.event_inspector import EventInspectorPanel
from .widgets.status_bar import BottomStatusBar, TopStatusBar


class AstroTUIApp(App[None]):
    """Full-featured Astro-Colibri Textual workbench."""

    TITLE = "Astro-Colibri"
    ENABLE_COMMAND_PALETTE = False
    BINDINGS = [
        Binding("f1", "open_help", "Help"),
        Binding("ctrl+p", "open_palette", "Commands"),
        Binding("ctrl+k", "focus_global_search", "Search"),
        Binding("b", "toggle_sidebar", "Nav", priority=False),
        Binding("i", "toggle_inspector", "Inspector", priority=False),
        Binding("q", "request_quit", "Quit", priority=False),
    ]

    CSS = (
        GLASS_SURFACE_CSS
        + """
    Screen {
        layout: vertical;
    }

    #top-status-bar {
        dock: top;
        height: 2;
        background: $panel;
        color: $text;
        border-bottom: solid $secondary;
    }

    #bottom-status-bar {
        dock: bottom;
        height: 2;
        background: $panel;
        color: $text;
        border-top: solid $secondary;
    }

    #workspace-body {
        height: 1fr;
        width: 100%;
    }

    #sidebar {
        width: 24;
        height: 1fr;
        border-right: solid $secondary;
        background: $surface;
        padding: 0 0 1 0;
    }

    #sidebar-heading {
        padding: 1 1 0 1;
        color: $accent;
    }

    #sidebar-system-heading {
        padding: 1 1 0 1;
        color: $text-muted;
    }

    #nav-primary {
        height: auto;
        max-height: 14;
    }

    #nav-system {
        height: auto;
    }

    #sidebar ListItem {
        padding: 0 1;
        height: 1;
    }

    #main-content {
        width: 1fr;
        height: 1fr;
        padding: 1 2;
    }

    #main-content TabbedContent {
        height: 1fr;
    }

    #main-content TabbedContent > ContentSwitcher {
        height: 1fr;
    }

    #main-content TabPane {
        height: 1fr;
    }

    #event-inspector {
        width: 34;
        height: 1fr;
        border-left: solid $secondary;
        background: $surface;
        padding: 1;
    }

    #inspector-header {
        margin-bottom: 1;
    }

    #inspector-scroll {
        height: 1fr;
        margin-bottom: 1;
    }

    #inspector-actions {
        height: auto;
    }

    #inspector-actions Button {
        width: 100%;
        margin-top: 1;
    }

    .pane-title {
        margin-bottom: 1;
    }

    .section-subtitle {
        margin-top: 1;
        margin-bottom: 0;
    }

    .info-panel {
        border: round $secondary;
        padding: 1;
        margin: 1 0;
    }

    #dash-metrics {
        height: auto;
        margin-bottom: 1;
    }

    .metric-card {
        width: 1fr;
        height: auto;
        border: round $primary;
        padding: 0 1;
        margin-right: 1;
    }

    .metric-value {
        margin-top: 0;
    }

    #dash-quick-actions {
        height: auto;
        margin: 1 0;
    }

    #dash-quick-actions Button {
        margin-right: 1;
    }

    #dash-recent-list {
        height: auto;
        max-height: 8;
        border: solid $secondary;
        margin-top: 1;
    }

    #explorer-controls, #explorer-controls-row2 {
        height: auto;
        margin-bottom: 1;
    }

    #explorer-search {
        width: 1fr;
        margin-right: 1;
    }

    #explorer-type-select {
        width: 1fr;
        margin-right: 1;
    }

    #explorer-sort-select {
        width: 1fr;
        margin-right: 1;
    }

    #explorer-controls Button, #explorer-controls-row2 Button {
        margin-right: 1;
        min-width: 10;
    }

    .filter-banner {
        background: $boost;
        padding: 0 1;
        margin-bottom: 1;
    }

    .filter-banner:ansi {
        background: ansi_default;
        border-left: thick $primary;
    }

    .empty-banner {
        border: round $warning;
        padding: 1 2;
        margin: 1 0;
    }

    #explorer-table {
        height: 1fr;
        border: round $secondary;
    }

    #explorer-table:focus {
        border: round $primary;
    }

    #explorer-pager {
        height: auto;
        align-vertical: middle;
        margin-top: 1;
    }

    #explorer-page-info {
        width: 1fr;
        text-align: center;
        padding: 1 1 0 1;
    }

    #explorer-pagesize-select {
        width: 16;
        margin-left: 1;
    }

    #explorer-actions {
        height: auto;
        margin-top: 1;
    }

    #explorer-actions Button {
        margin-right: 1;
        min-width: 10;
    }

    .form-row {
        height: auto;
        margin-bottom: 1;
    }

    .form-row Input, .form-row Select {
        width: 1fr;
        margin-right: 1;
    }

    .form-actions {
        height: auto;
        margin: 1 0;
    }

    .form-actions Button {
        margin-right: 1;
    }

    #taxonomy-schema-grid {
        height: 1fr;
    }

    .schema-col {
        width: 1fr;
        height: 1fr;
        border: solid $primary;
        margin-right: 1;
        padding: 0 1;
    }

    .schema-col > ListView {
        height: 1fr;
    }

    #taxonomy-tree {
        height: 1fr;
        border: solid $primary;
    }

    #analytics-monthly-table {
        height: auto;
        max-height: 15;
        border: solid $primary;
        margin-bottom: 1;
    }

    #analytics-dist-grid {
        height: auto;
        min-height: 14;
    }

    .dist-col {
        width: 1fr;
        height: auto;
        border: solid $secondary;
        margin-right: 1;
        padding: 0 1;
    }

    .dist-col > DataTable {
        height: auto;
        max-height: 18;
    }

    #q-clauses {
        height: auto;
        max-height: 6;
        border: solid $secondary;
        margin-bottom: 1;
    }

    #cone-results-table, #q-results-table {
        height: 12;
        border: solid $primary;
        margin-top: 1;
    }

    #sf-table {
        height: 1fr;
        border: solid $primary;
    }

    #hist-current-table, #hist-saved-table {
        height: 1fr;
        border: solid $primary;
    }

    #hist-saved-grid {
        height: 1fr;
    }

    #hist-files-col {
        width: 28;
        height: 1fr;
        border: solid $secondary;
        margin-right: 1;
        padding: 0 1;
    }

    #hist-entries-col {
        width: 1fr;
        height: 1fr;
    }

    #settings-versions-table, #help-shortcuts-table, #help-commands-table {
        height: auto;
        max-height: 18;
        border: solid $secondary;
        margin-bottom: 1;
    }

    .hidden {
        display: none;
    }
    """
    )

    def __init__(
        self,
        events: list[Event] | None = None,
        mode: str = "dashboard",
        workspace: Workspace | None = None,
    ) -> None:
        """Initialize the workspace TUI (compatible with legacy ``(events, mode)`` callers)."""
        super().__init__()
        install_themes(self)
        if workspace is not None:
            self.workspace = workspace
        else:
            self.workspace = Workspace(initial_events=events or [])
        self._initial_section: SectionId = resolve_section(mode)
        self._current_section: SectionId = self._initial_section
        self._sidebar_user_override: bool | None = None
        self._inspector_user_override: bool | None = None
        self._ui_thread_id: int | None = None
        self._unsubscribe = None
        self._syncing_nav = False

    def compose(self) -> ComposeResult:
        """Compose the global status bars, sidebar navigation, main switcher, and inspector."""
        yield TopStatusBar(id="top-status-bar")
        with Horizontal(id="workspace-body"):
            with Vertical(id="sidebar"):
                yield Static("[bold]WORKSPACE[/bold]", id="sidebar-heading")
                yield ListView(
                    *[
                        ListItem(Label(spec.title), id=f"nav-{spec.section_id}")
                        for spec in PRIMARY_SECTIONS
                    ],
                    id="nav-primary",
                )
                yield Static("[dim]SYSTEM[/dim]", id="sidebar-system-heading")
                yield ListView(
                    *[
                        ListItem(Label(spec.title), id=f"nav-{spec.section_id}")
                        for spec in SYSTEM_SECTIONS
                    ],
                    id="nav-system",
                )

            with ContentSwitcher(initial=f"pane-{self._initial_section}", id="main-content"):
                yield DashboardPane(id="pane-dashboard")
                yield EventExplorerPane(id="pane-explorer")
                yield ScientificSearchPane(id="pane-search")
                yield TaxonomyPane(id="pane-taxonomy")
                yield AnalyticsPane(id="pane-analytics")
                yield DataManagementPane(id="pane-data")
                yield ObserverPane(id="pane-observer")
                yield TaskManagerPane(id="pane-tasks")
                yield SavedFiltersPane(id="pane-filters")
                yield HistoryPane(id="pane-history")
                yield SettingsPane(id="pane-settings")
                yield HelpPane(id="pane-help")

            yield EventInspectorPanel(id="event-inspector")
        yield BottomStatusBar(id="bottom-status-bar")

    def on_mount(self) -> None:
        """Subscribe to workspace snapshots, sync layout responsiveness, and select initial section."""
        self._ui_thread_id = threading.get_ident()
        self._unsubscribe = self.workspace.subscribe(self._handle_workspace_update)
        snap = self.workspace.snapshot()
        self._apply_snapshot(snap)
        self._apply_responsive_layout(self.size.width)
        self.navigate(self._initial_section)

    def on_unmount(self) -> None:
        """Unsubscribe cleanly when the TUI closes."""
        if self._unsubscribe is not None:
            self._unsubscribe()
            self._unsubscribe = None

    def on_resize(self, event: Resize) -> None:
        """Adapt sidebar and inspector visibility across wide/medium/narrow widths."""
        self._apply_responsive_layout(event.size.width)

    def _apply_responsive_layout(self, width: int) -> None:
        """Apply responsive visibility rules for wide (>=120), medium (88-119), narrow (<88)."""
        sidebar = self.query_one("#sidebar", Vertical)
        inspector = self.query_one("#event-inspector", EventInspectorPanel)

        default_sidebar = width >= 88
        default_inspector = width >= 120

        show_sidebar = (
            self._sidebar_user_override
            if self._sidebar_user_override is not None
            else default_sidebar
        )
        show_inspector = (
            self._inspector_user_override
            if self._inspector_user_override is not None
            else default_inspector
        )

        sidebar.set_class(not show_sidebar, "hidden")
        inspector.set_class(not show_inspector, "hidden")

    def _handle_workspace_update(self, snap) -> None:
        """Forward workspace snapshot updates onto Textual's message loop without blocking worker threads."""
        if threading.get_ident() == self._ui_thread_id:
            self.post_message(WorkspaceChanged(snap))
        else:
            loop = getattr(self, "_loop", None)
            if loop is not None and not loop.is_closed():
                try:
                    loop.call_soon_threadsafe(self.post_message, WorkspaceChanged(snap))
                except RuntimeError:
                    pass

    @on(WorkspaceChanged)
    def _on_workspace_changed(self, _message: WorkspaceChanged) -> None:
        # Always pull the latest monotonic snapshot so a delayed background notification
        # can never overwrite a newer UI-thread mutation.
        self._apply_snapshot(self.workspace.snapshot())

    def _apply_snapshot(self, snap) -> None:
        """Propagate an updated ``WorkspaceSnapshot`` to global bars and mounted panes."""
        self.query_one("#top-status-bar", TopStatusBar).update_from_snapshot(snap)
        self.query_one("#bottom-status-bar", BottomStatusBar).update_from_snapshot(snap)
        for pane in self.query("#main-content > *"):
            refresh = getattr(pane, "refresh_from_snapshot", None)
            if callable(refresh):
                refresh(snap)

    def _text_input_focused(self) -> bool:
        """Return True if a text entry widget currently owns keyboard focus."""
        return isinstance(self.focused, (Input, TextArea))

    # ── Navigation & Cross-Pane Message Handling ──────────────────────────────

    @property
    def current_section(self) -> SectionId:
        """Return the currently active workspace section identifier."""
        return self._current_section

    def navigate(
        self,
        section: str,
        *,
        filter_spec: FilterSpec | None = None,
        search: str | None = None,
        focus_search: bool = False,
        tab: str | None = None,
    ) -> None:
        """Switch the central ``ContentSwitcher`` to *section* and forward optional context."""
        target = resolve_section(section)
        self._current_section = target
        switcher = self.query_one("#main-content", ContentSwitcher)
        switcher.current = f"pane-{target}"

        title = next((s.title for s in ALL_SECTIONS if s.section_id == target), target.title())
        self.query_one("#bottom-status-bar", BottomStatusBar).set_section(title)
        self._sync_sidebar_selection(target)

        pane = self.query_one(f"#pane-{target}")
        if target == "explorer" and isinstance(pane, EventExplorerPane):
            if filter_spec is not None or search is not None or focus_search:
                pane.apply_filter(filter_spec, search=search, focus_search=focus_search)
        if tab is not None:
            select_tab = getattr(pane, "select_tab", None)
            if callable(select_tab):
                select_tab(tab)

        on_activate = getattr(pane, "on_section_activated", None)
        if callable(on_activate):
            on_activate()

    def _sync_sidebar_selection(self, target: SectionId) -> None:
        """Highlight the active section inside the sidebar without re-triggering navigation."""
        self._syncing_nav = True
        try:
            primary_ids = [s.section_id for s in PRIMARY_SECTIONS]
            system_ids = [s.section_id for s in SYSTEM_SECTIONS]
            primary_list = self.query_one("#nav-primary", ListView)
            system_list = self.query_one("#nav-system", ListView)
            if target in primary_ids:
                primary_list.index = primary_ids.index(target)
                system_list.index = None
            elif target in system_ids:
                system_list.index = system_ids.index(target)
                primary_list.index = None
        finally:
            self._syncing_nav = False

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        """Navigate when a sidebar item is selected."""
        if self._syncing_nav:
            return
        if event.list_view.id not in ("nav-primary", "nav-system"):
            return
        item_id = event.item.id or ""
        if item_id.startswith("nav-"):
            self.navigate(item_id.removeprefix("nav-"))

    @on(NavigateRequested)
    def _on_navigate_requested(self, message: NavigateRequested) -> None:
        self.navigate(
            message.section,
            filter_spec=message.filter_spec,
            search=message.search or None,
            focus_search=message.focus_search,
            tab=message.tab,
        )

    @on(EventHighlighted)
    def _on_event_highlighted(self, message: EventHighlighted) -> None:
        self.query_one("#event-inspector", EventInspectorPanel).set_event(message.event)

    @on(OpenEventDetail)
    def _on_open_event_detail(self, message: OpenEventDetail) -> None:
        self.open_event_detail(message.event)

    def open_event_detail(self, event: Event) -> None:
        """Push the full-fidelity ``EventDetailScreen`` over the current workspace."""
        self.push_screen(EventDetailScreen(event, workspace=self.workspace))

    def execute_palette_action(self, spec: TuiActionSpec) -> None:
        """Execute a declarative ``TuiActionSpec`` directly (never via CLI strings)."""
        if spec.action_name == "focus_global_search":
            self.action_focus_global_search()
            return
        if spec.action_name == "reload_cache":
            snap = self.workspace.reload_cache()
            self.notify(f"Reloaded local cache ({snap.counts.events:,} events).")
            return
        if spec.action_name == "toggle_inspector":
            self.action_toggle_inspector()
            return
        if spec.action_name == "toggle_sidebar":
            self.action_toggle_sidebar()
            return
        if spec.action_name == "toggle_theme":
            self.action_toggle_theme()
            return
        if spec.section_id is not None:
            self.navigate(spec.section_id, tab=spec.tab)

    # ── Global Focus-Safe Actions ─────────────────────────────────────────────

    def action_open_help(self) -> None:
        """Open the Help & About section."""
        self.navigate("help")

    def action_open_palette(self) -> None:
        """Open the global Command Palette modal (implemented in PR-06)."""
        from .widgets.command_palette import CommandPaletteModal

        self.push_screen(CommandPaletteModal(self.workspace.snapshot().connection.status))

    def action_focus_global_search(self) -> None:
        """Jump to Event Explorer and focus the search input."""
        self.navigate("explorer", focus_search=True)

    def action_toggle_sidebar(self) -> None:
        """Toggle sidebar visibility (ignored while typing in an input)."""
        if self._text_input_focused():
            return
        sidebar = self.query_one("#sidebar", Vertical)
        currently_visible = not sidebar.has_class("hidden")
        self._sidebar_user_override = not currently_visible
        self._apply_responsive_layout(self.size.width)

    def action_toggle_inspector(self) -> None:
        """Toggle right Event Inspector visibility (ignored while typing in an input)."""
        if self._text_input_focused():
            return
        inspector = self.query_one("#event-inspector", EventInspectorPanel)
        currently_visible = not inspector.has_class("hidden")
        self._inspector_user_override = not currently_visible
        self._apply_responsive_layout(self.size.width)

    def action_toggle_theme(self) -> None:
        """Cycle between Frosted Glass (transparent), Deep Space Dark, and ANSI High-Contrast."""
        theme_name, label = next_theme(self.theme)
        self.theme = theme_name
        for pane in self.query("#pane-settings"):
            update_theme = getattr(pane, "refresh_theme_indicator", None)
            if callable(update_theme):
                update_theme()
        self.query_one("#bottom-status-bar", BottomStatusBar).set_feedback(f"Theme: {label}")
        self.notify(f"Switched theme to {label}")

    def action_request_quit(self) -> None:
        """Exit the TUI when not typing in a text input."""
        if self._text_input_focused():
            return
        self.exit()
