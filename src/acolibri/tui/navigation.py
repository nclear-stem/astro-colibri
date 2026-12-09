"""Declarative TUI navigation registry and Command Palette action catalog.

Single source of truth for:
* Left sidebar primary navigation (10 sections) and system navigation (Settings, Help).
* Legacy mode alias mapping (``schema``, ``stats``, ``list``).
* ``Ctrl+P`` Command Palette fuzzy search & offline availability indicators.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from ..ports import ConnectionStatus

SectionId = Literal[
    "dashboard",
    "explorer",
    "search",
    "taxonomy",
    "analytics",
    "data",
    "observer",
    "tasks",
    "filters",
    "history",
    "settings",
    "help",
]

LEGACY_MODE_MAP: dict[str, SectionId] = {
    "dashboard": "dashboard",
    "explorer": "explorer",
    "list": "explorer",
    "search": "search",
    "cone-search": "search",
    "query": "search",
    "taxonomy": "taxonomy",
    "schema": "taxonomy",
    "tree": "taxonomy",
    "analytics": "analytics",
    "stats": "analytics",
    "data": "data",
    "update": "data",
    "export": "data",
    "save": "data",
    "observer": "observer",
    "tasks": "tasks",
    "bg": "tasks",
    "filters": "filters",
    "history": "history",
    "log": "history",
    "settings": "settings",
    "help": "help",
}


@dataclass(frozen=True)
class TuiActionSpec:
    """Declarative descriptor for a sidebar section or Command Palette action."""

    id: str
    title: str
    group: Literal["workspace", "system", "action"]
    section_id: SectionId | None = None
    keywords: tuple[str, ...] = ()
    shortcut: str = ""
    requires_network: bool = False
    action_name: str | None = None
    tab: str | None = None
    description: str = ""


PRIMARY_SECTIONS: tuple[TuiActionSpec, ...] = (
    TuiActionSpec(
        id="nav.dashboard",
        title="Dashboard",
        group="workspace",
        section_id="dashboard",
        keywords=("home", "overview", "summary"),
        description="Workspace summary, recent events, and quick actions",
    ),
    TuiActionSpec(
        id="nav.explorer",
        title="Event Explorer",
        group="workspace",
        section_id="explorer",
        keywords=("events", "browse", "list", "table", "pagination"),
        description="Browse, search, sort, paginate, save, and export cached events",
    ),
    TuiActionSpec(
        id="nav.search",
        title="Scientific Search",
        group="workspace",
        section_id="search",
        keywords=("cone", "query", "filter", "ra", "dec", "and", "or", "not"),
        description="Cone search by sky coordinates and composable AND/OR/NOT query workflow",
    ),
    TuiActionSpec(
        id="nav.taxonomy",
        title="Taxonomy & Catalog",
        group="workspace",
        section_id="taxonomy",
        keywords=("schema", "tree", "classification", "types", "observatories", "instruments"),
        description="Schema dimensions and event classification tree",
    ),
    TuiActionSpec(
        id="nav.analytics",
        title="Analytics",
        group="workspace",
        section_id="analytics",
        keywords=("stats", "statistics", "monthly", "sky", "coverage", "distribution"),
        description="Event counts, monthly distribution, and sky coverage statistics",
    ),
    TuiActionSpec(
        id="nav.data",
        title="Data Management",
        group="workspace",
        section_id="data",
        keywords=("update", "fetch", "save", "export", "json", "xml"),
        description="Fetch latest events, save selections, and export JSON or XML",
    ),
    TuiActionSpec(
        id="nav.observer",
        title="Observer",
        group="workspace",
        section_id="observer",
        keywords=("location", "latitude", "longitude", "elevation", "site"),
        description="Configure geographic observer location",
    ),
    TuiActionSpec(
        id="nav.tasks",
        title="Task Manager",
        group="workspace",
        section_id="tasks",
        keywords=("background", "bg", "jobs", "cancel", "async"),
        description="Start, monitor, and cooperatively cancel background update tasks",
    ),
    TuiActionSpec(
        id="nav.filters",
        title="Saved Filters",
        group="workspace",
        section_id="filters",
        keywords=("pipelines", "presets", "load", "delete"),
        description="Manage and apply saved filter pipelines",
    ),
    TuiActionSpec(
        id="nav.history",
        title="Session & History",
        group="workspace",
        section_id="history",
        keywords=("log", "logs", "errors", "audit", "session"),
        description="View active session log, errors, and saved historical logs",
    ),
)

SYSTEM_SECTIONS: tuple[TuiActionSpec, ...] = (
    TuiActionSpec(
        id="nav.settings",
        title="Settings",
        group="system",
        section_id="settings",
        keywords=("uid", "connection", "theme", "version", "preferences"),
        description="Connection status, UID source, theme toggle, and version info",
    ),
    TuiActionSpec(
        id="nav.help",
        title="Help & About",
        group="system",
        section_id="help",
        keywords=("shortcuts", "keybindings", "docs", "about"),
        shortcut="F1",
        description="Keyboard shortcuts, navigation guide, and CLI reference",
    ),
)

PALETTE_ACTIONS: tuple[TuiActionSpec, ...] = (
    TuiActionSpec(
        id="action.open_dashboard",
        title="Open Dashboard",
        group="action",
        section_id="dashboard",
        keywords=("dashboard", "home", "summary"),
    ),
    TuiActionSpec(
        id="action.browse_events",
        title="Browse Events",
        group="action",
        section_id="explorer",
        keywords=("events", "explorer", "list", "table"),
    ),
    TuiActionSpec(
        id="action.focus_search",
        title="Search Events (Global Focus)",
        group="action",
        section_id="explorer",
        keywords=("find", "search", "lookup"),
        shortcut="Ctrl+K",
        action_name="focus_global_search",
    ),
    TuiActionSpec(
        id="action.open_cone_search",
        title="Open Cone Search",
        group="action",
        section_id="search",
        tab="cone",
        keywords=("cone", "ra", "dec", "radius", "sky"),
        requires_network=True,
    ),
    TuiActionSpec(
        id="action.open_query_workflow",
        title="Open Query Workflow (AND / OR / NOT)",
        group="action",
        section_id="search",
        tab="query",
        keywords=("query", "filter", "and", "or", "not"),
    ),
    TuiActionSpec(
        id="action.update_latest",
        title="Update Latest Events",
        group="action",
        section_id="data",
        tab="update",
        keywords=("update", "fetch", "refresh", "download"),
        requires_network=True,
    ),
    TuiActionSpec(
        id="action.export_events",
        title="Export Events (JSON / XML)",
        group="action",
        section_id="data",
        tab="export",
        keywords=("export", "save", "json", "xml"),
    ),
    TuiActionSpec(
        id="action.open_taxonomy",
        title="Open Taxonomy & Classification Tree",
        group="action",
        section_id="taxonomy",
        keywords=("taxonomy", "schema", "tree", "catalog"),
    ),
    TuiActionSpec(
        id="action.open_statistics",
        title="Open Statistics & Analytics",
        group="action",
        section_id="analytics",
        keywords=("stats", "analytics", "monthly", "sky"),
    ),
    TuiActionSpec(
        id="action.configure_observer",
        title="Configure Observer Location",
        group="action",
        section_id="observer",
        keywords=("observer", "lat", "lon", "elevation"),
    ),
    TuiActionSpec(
        id="action.open_task_manager",
        title="Open Task Manager",
        group="action",
        section_id="tasks",
        keywords=("tasks", "background", "bg", "cancel"),
    ),
    TuiActionSpec(
        id="action.open_saved_filters",
        title="Open Saved Filters",
        group="action",
        section_id="filters",
        keywords=("filters", "pipelines", "saved"),
    ),
    TuiActionSpec(
        id="action.open_session_history",
        title="Open Session & History",
        group="action",
        section_id="history",
        keywords=("history", "log", "session", "errors"),
    ),
    TuiActionSpec(
        id="action.reload_cache",
        title="Reload Local Cache from Disk",
        group="action",
        keywords=("reload", "cache", "disk"),
        action_name="reload_cache",
    ),
    TuiActionSpec(
        id="action.toggle_inspector",
        title="Toggle Event Inspector Panel",
        group="action",
        keywords=("inspector", "panel", "detail", "layout"),
        shortcut="I",
        action_name="toggle_inspector",
    ),
    TuiActionSpec(
        id="action.toggle_sidebar",
        title="Toggle Navigation Sidebar",
        group="action",
        keywords=("sidebar", "navigation", "collapse", "layout"),
        shortcut="B",
        action_name="toggle_sidebar",
    ),
    TuiActionSpec(
        id="action.toggle_theme",
        title="Cycle Theme (Frosted Glass / Dark / ANSI)",
        group="action",
        keywords=("theme", "glass", "transparent", "contrast", "dark", "ansi"),
        action_name="toggle_theme",
    ),
    TuiActionSpec(
        id="action.open_settings",
        title="Open Settings",
        group="action",
        section_id="settings",
        keywords=("settings", "uid", "reconnect", "theme"),
    ),
    TuiActionSpec(
        id="action.open_help",
        title="Open Help & Keyboard Shortcuts",
        group="action",
        section_id="help",
        keywords=("help", "shortcuts", "keys", "about"),
        shortcut="F1",
    ),
)

ALL_SECTIONS: tuple[TuiActionSpec, ...] = PRIMARY_SECTIONS + SYSTEM_SECTIONS


def resolve_section(mode: str | None) -> SectionId:
    """Resolve a CLI/REPL mode name or section id into a canonical ``SectionId``."""
    if not mode:
        return "dashboard"
    return LEGACY_MODE_MAP.get(mode.strip().lower(), "dashboard")


def search_actions(
    query: str,
    *,
    connection_status: ConnectionStatus,
) -> list[tuple[TuiActionSpec, bool, str]]:
    """Return matching Command Palette entries with live offline availability."""
    needle = query.strip().lower()
    tokens = [tok for tok in needle.split() if tok]
    results: list[tuple[TuiActionSpec, bool, str]] = []

    for spec in PALETTE_ACTIONS:
        haystack = " ".join([spec.title, spec.description, *spec.keywords]).lower()
        if tokens and not all(tok in haystack for tok in tokens):
            continue
        if spec.requires_network and connection_status is not ConnectionStatus.CONNECTED:
            results.append((spec, False, "Offline — reconnect with verified UID to run remote actions"))
        else:
            results.append((spec, True, ""))

    return results
