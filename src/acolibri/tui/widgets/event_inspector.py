"""Right-hand Event Inspector summary panel (optional on wide screens).

Displays a concise summary of the highlighted event with quick actions, while
explicitly deferring complete ``Event.display_fields()`` inspection to the
dedicated full-fidelity ``EventDetailScreen``.
"""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Vertical, VerticalScroll
from textual.widgets import Button, Static

from ..._detail import build_event_detail
from ...models import Event
from ..messages import OpenEventDetail


class EventInspectorPanel(Vertical):
    """Contextual right-hand panel summarizing the currently selected event."""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._event: Event | None = None

    def compose(self) -> ComposeResult:
        """Render header, scrollable summary body, and quick action buttons."""
        yield Static("[bold cyan]EVENT INSPECTOR[/bold cyan]", id="inspector-header")
        with VerticalScroll(id="inspector-scroll"):
            yield Static(
                "[dim]Select an event in Event Explorer or Search to inspect its summary.\n\n"
                "Press Enter on any event to open the full Event Detail screen with all "
                "Event.display_fields() rows.[/dim]",
                id="inspector-body",
            )
        with Vertical(id="inspector-actions"):
            yield Button("Open Full Detail", id="btn-inspector-detail", variant="primary", disabled=True)
            yield Button("Copy Identifier", id="btn-inspector-copy", variant="default", disabled=True)

    def set_event(self, event: Event | None) -> None:
        """Update the Inspector to summarize *event*."""
        self._event = event
        body = self.query_one("#inspector-body", Static)
        detail_btn = self.query_one("#btn-inspector-detail", Button)
        copy_btn = self.query_one("#btn-inspector-copy", Button)

        if event is None:
            body.update("[dim]No event selected.[/dim]")
            detail_btn.disabled = True
            copy_btn.disabled = True
            return

        detail = build_event_detail(event)
        lines = [f"[bold]{label}:[/bold] {value}" for label, value in detail.summary]
        body.update("\n".join(lines))
        detail_btn.disabled = False
        copy_btn.disabled = False

    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Open full Event Detail or copy event identifier."""
        if self._event is None:
            return
        if event.button.id == "btn-inspector-detail":
            self.post_message(OpenEventDetail(self._event))
        elif event.button.id == "btn-inspector-copy":
            res = self.app.workspace.copy_to_clipboard(self._event.name)  # type: ignore[attr-defined]
            self.app.notify(res.message, severity="information" if res.ok else "warning")
