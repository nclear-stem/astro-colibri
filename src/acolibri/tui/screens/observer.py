"""Observer location configuration pane backed by ``observer.py``."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Horizontal, VerticalScroll
from textual.widgets import Button, Input, Static

from ...workspace import ValidationError, Workspace, WorkspaceSnapshot
from ..widgets.modals import ConfirmModal


class ObserverPane(VerticalScroll):
    """View, validate, save, and confirm-clear the observer geographic location."""

    def _ws(self) -> Workspace:
        return self.app.workspace  # type: ignore[attr-defined]

    def compose(self) -> ComposeResult:
        yield Static("[bold]Observer Location[/bold]  [dim]Geographic Site Configuration (observer.json)[/dim]", classes="pane-title")
        yield Static("", id="obs-current-summary", classes="info-panel")

        with Horizontal(classes="form-row"):
            yield Input(placeholder="Site Name (optional, e.g. Paranal)", id="obs-name")
        with Horizontal(classes="form-row"):
            yield Input(placeholder="Latitude (-90 to 90 deg)", id="obs-lat")
            yield Input(placeholder="Longitude (-180 to 180 deg)", id="obs-lon")
            yield Input(placeholder="Elevation (-500 to 10000 m, default 0)", id="obs-elev")

        with Horizontal(classes="form-actions"):
            yield Button("Save Observer", id="btn-obs-save", variant="primary")
            yield Button("Clear Observer", id="btn-obs-clear", variant="warning")

        yield Static("", id="obs-status")

    def on_mount(self) -> None:
        self.refresh_from_snapshot(self._ws().snapshot(), populate_inputs=True)

    def refresh_from_snapshot(self, snap: WorkspaceSnapshot, *, populate_inputs: bool = False) -> None:
        """Render current observer configuration card."""
        loc = snap.observer
        summary = self.query_one("#obs-current-summary", Static)
        clear_btn = self.query_one("#btn-obs-clear", Button)

        if loc is None:
            summary.update("[yellow]No observer location configured.[/yellow]")
            clear_btn.disabled = True
            if populate_inputs:
                self.query_one("#obs-name", Input).value = ""
                self.query_one("#obs-lat", Input).value = ""
                self.query_one("#obs-lon", Input).value = ""
                self.query_one("#obs-elev", Input).value = "0.0"
            return

        summary.update(
            f"[bold]Site Name:[/bold] {loc.name or '(not set)'}\n"
            f"[bold]Latitude:[/bold]  {loc.latitude}°   |   "
            f"[bold]Longitude:[/bold] {loc.longitude}°   |   "
            f"[bold]Elevation:[/bold] {loc.elevation} m"
        )
        clear_btn.disabled = False
        if populate_inputs:
            self.query_one("#obs-name", Input).value = loc.name
            self.query_one("#obs-lat", Input).value = str(loc.latitude)
            self.query_one("#obs-lon", Input).value = str(loc.longitude)
            self.query_one("#obs-elev", Input).value = str(loc.elevation)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-obs-save":
            self._save_observer()
        elif event.button.id == "btn-obs-clear":
            self.app.push_screen(
                ConfirmModal(
                    "Clear Observer Location?",
                    "Remove the saved observer configuration from observer.json?",
                    confirm_label="Clear",
                ),
                lambda confirmed: self._clear_observer() if confirmed else None,
            )

    def _save_observer(self) -> None:
        status = self.query_one("#obs-status", Static)
        try:
            lat = float(self.query_one("#obs-lat", Input).value.strip())
            lon = float(self.query_one("#obs-lon", Input).value.strip())
            elev_raw = self.query_one("#obs-elev", Input).value.strip()
            elev = float(elev_raw) if elev_raw else 0.0
        except ValueError:
            status.update("[red]Latitude, Longitude, and Elevation must be valid numbers.[/red]")
            return

        name = self.query_one("#obs-name", Input).value.strip()
        try:
            loc = self._ws().set_observer(latitude=lat, longitude=lon, elevation=elev, name=name)
            status.update(
                f"[green]Observer saved: {loc.name or 'Unnamed'} ({loc.latitude}°, {loc.longitude}°, {loc.elevation}m).[/green]"
            )
            self.app.notify("Observer location saved.")
        except ValidationError as exc:
            status.update(f"[red]{exc}[/red]")

    def _clear_observer(self) -> None:
        self._ws().clear_observer()
        self.query_one("#obs-name", Input).value = ""
        self.query_one("#obs-lat", Input).value = ""
        self.query_one("#obs-lon", Input).value = ""
        self.query_one("#obs-elev", Input).value = "0.0"
        self.query_one("#obs-status", Static).update("[yellow]Observer location cleared.[/yellow]")
        self.app.notify("Observer location cleared.", severity="warning")
