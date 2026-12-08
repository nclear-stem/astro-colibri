"""Textual message bus types shared across Astro-Colibri TUI panes and widgets."""

from __future__ import annotations

from textual.message import Message

from ..models import Event
from ..workspace import FilterSpec, WorkspaceSnapshot


class WorkspaceChanged(Message):
    """Broadcast whenever ``Workspace`` publishes an updated immutable snapshot."""

    def __init__(self, snapshot: WorkspaceSnapshot) -> None:
        super().__init__()
        self.snapshot = snapshot


class NavigateRequested(Message):
    """Request navigation to another workspace section with optional Explorer filter."""

    def __init__(
        self,
        section: str,
        *,
        filter_spec: FilterSpec | None = None,
        search: str = "",
        focus_search: bool = False,
        tab: str | None = None,
    ) -> None:
        super().__init__()
        self.section = section
        self.filter_spec = filter_spec
        self.search = search
        self.focus_search = focus_search
        self.tab = tab


class EventHighlighted(Message):
    """Emitted when an event is highlighted so the right-hand Inspector updates."""

    def __init__(self, event: Event | None) -> None:
        super().__init__()
        self.event = event


class OpenEventDetail(Message):
    """Request pushing the full-fidelity ``EventDetailScreen`` for *event*."""

    def __init__(self, event: Event) -> None:
        super().__init__()
        self.event = event
