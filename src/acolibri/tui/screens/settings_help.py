"""Settings and Help & About panes (minimal UI-essential settings per spec §6.12)."""

from __future__ import annotations

import importlib.metadata
import sys

from textual import work
from textual.app import ComposeResult
from textual.containers import Horizontal, VerticalScroll
from textual.widgets import Button, Checkbox, DataTable, Input, Static

from ... import __version__
from ...commands import COMMANDS
from ...ports import ConnectionStatus
from ...workspace import ValidationError, Workspace, WorkspaceSnapshot
from ..theme import theme_display_label


def _dependency_versions() -> list[tuple[str, str]]:
    """Safely read installed runtime dependency versions without crashing if unavailable."""
    pkgs = ("textual", "typer", "rich", "prompt-toolkit", "requests", "aiohttp")
    rows: list[tuple[str, str]] = [("acolibri", __version__), ("python", sys.version.split()[0])]
    for name in pkgs:
        try:
            ver = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            ver = "unknown"
        rows.append((name, ver))
    return rows


class SettingsPane(VerticalScroll):
    """Minimal Settings view: UID connection state & reconnect, theme toggle, versions."""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._reconnecting = False

    def _ws(self) -> Workspace:
        return self.app.workspace  # type: ignore[attr-defined]

    def compose(self) -> ComposeResult:
        yield Static("[bold]Settings[/bold]  [dim]Connection, Theme & Runtime Info[/dim]", classes="pane-title")
        yield Static("", id="settings-conn-card", classes="info-panel")

        yield Static("[bold]Appearance[/bold]", classes="section-subtitle")
        yield Static("", id="settings-theme-status")
        with Horizontal(classes="form-actions"):
            yield Button("Cycle Theme (Glass / Dark / ANSI)", id="btn-settings-theme", variant="default")
            yield Button("Reload Local Cache", id="btn-settings-reload", variant="default")

        yield Static("[bold]Reconnect / Update Astro-COLIBRI UID[/bold]", classes="section-subtitle")
        yield Static(
            "[dim]UID is never written to session logs or history. Tick 'Keep me logged in' to save it "
            "locally (data/.credentials.json, owner-only 0600); leave it unticked for a one-time session login.[/dim]"
        )
        with Horizontal(classes="form-row"):
            yield Input(password=True, placeholder="Enter Astro-COLIBRI UID to reconnect (optional)", id="settings-uid-input")
            yield Button("Show", id="btn-settings-toggle-uid", variant="default")
            yield Button("Reconnect / Validate", id="btn-settings-reconnect", variant="primary")
        with Horizontal(classes="form-actions"):
            yield Checkbox("Keep me logged in on this machine", value=False, id="settings-remember-login")
            yield Button("Forget Saved Login", id="btn-settings-forget-login", variant="error")
        yield Static("", id="settings-reconnect-status")

        yield Static("[bold]Version & Dependencies[/bold]", classes="section-subtitle")
        yield DataTable(id="settings-versions-table", cursor_type="row", zebra_stripes=True)

    def on_mount(self) -> None:
        tbl = self.query_one("#settings-versions-table", DataTable)
        tbl.add_column("Package", width=22)
        tbl.add_column("Version")
        for pkg, ver in _dependency_versions():
            tbl.add_row(pkg, ver)
        snap = self._ws().snapshot()
        self.query_one("#settings-remember-login", Checkbox).value = snap.connection.uid_persisted
        self.refresh_theme_indicator()
        self.refresh_from_snapshot(snap)

    def refresh_theme_indicator(self) -> None:
        """Display the currently active TUI theme."""
        active = self.app.theme
        label = theme_display_label(active)
        self.query_one("#settings-theme-status", Static).update(
            f"[dim]Active theme:[/dim] [bold cyan]{label}[/bold cyan] [dim]({active}) — "
            "Frosted Glass uses native terminal transparency.[/dim]"
        )

    def refresh_from_snapshot(self, snap: WorkspaceSnapshot) -> None:
        conn = snap.connection
        status_label = {
            ConnectionStatus.CONNECTED: "[bold green]CONNECTED (UID Verified)[/bold green]",
            ConnectionStatus.OFFLINE_CACHED: "[bold yellow]OFFLINE (Local Cache Only)[/bold yellow]",
            ConnectionStatus.OFFLINE_NO_CACHE: "[bold red]OFFLINE (No Local Cache)[/bold red]",
            ConnectionStatus.UID_REJECTED: "[bold red]UID REJECTED[/bold red]",
            ConnectionStatus.UNCHECKED: "[dim]UNCHECKED (Local)[/dim]",
        }[conn.status]

        self.query_one("#settings-conn-card", Static).update(
            f"[bold]API Status:[/bold]    {status_label}\n"
            f"[bold]UID Source:[/bold]    {conn.uid_source.value}\n"
            f"[bold]Masked UID:[/bold]    {conn.uid_masked or '(not set)'}\n"
            f"[bold]Login Mode:[/bold]    {'[green]Saved on this machine[/green]' if conn.uid_persisted else 'One-time (session only)'}\n"
            f"[bold]Data Dir:[/bold]      {snap.data_dir}\n"
            f"[bold]Clipboard:[/bold]     {'Available (pbcopy)' if snap.clipboard_available else 'Unavailable'}\n"
            f"[bold]Plugins:[/bold]       {', '.join(snap.plugins) if snap.plugins else 'None loaded'}"
        )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        btn = event.button.id
        if btn == "btn-settings-toggle-uid":
            inp = self.query_one("#settings-uid-input", Input)
            inp.password = not inp.password
            event.button.label = "Show" if inp.password else "Hide"
        elif btn == "btn-settings-reconnect":
            self._trigger_reconnect()
        elif btn == "btn-settings-forget-login":
            deleted = self._ws().clear_saved_login()
            self.query_one("#settings-remember-login", Checkbox).value = False
            self.query_one("#settings-reconnect-status", Static).update(
                "[green]Saved login removed from this machine (current session stays connected).[/green]"
                if deleted
                else "[yellow]No saved login found on this machine.[/yellow]"
            )
            self.refresh_from_snapshot(self._ws().snapshot())
        elif btn == "btn-settings-theme":
            self.app.action_toggle_theme()  # type: ignore[attr-defined]
        elif btn == "btn-settings-reload":
            snap = self._ws().reload_cache()
            self.app.notify(f"Reloaded local cache ({snap.counts.events:,} events).")

    def _trigger_reconnect(self) -> None:
        if self._reconnecting:
            return
        uid_text = self.query_one("#settings-uid-input", Input).value.strip() or None
        remember = bool(self.query_one("#settings-remember-login", Checkbox).value)
        self._reconnecting = True
        self.query_one("#btn-settings-reconnect", Button).disabled = True
        self.query_one("#settings-reconnect-status", Static).update(
            "[yellow]◌ Validating UID against Astro-COLIBRI...[/yellow]"
        )
        self._run_reconnect_worker(uid_text, remember)

    @work(thread=True, exclusive=True)
    def _run_reconnect_worker(self, uid_text: str | None, remember: bool = False) -> None:
        try:
            conn = self._ws().reconnect(uid_text, remember=remember)
            self.app.call_from_thread(self._on_reconnect_done, conn, None)
        except ValidationError as exc:
            self.app.call_from_thread(self._on_reconnect_done, None, str(exc))
        except Exception as exc:
            self.app.call_from_thread(self._on_reconnect_done, None, f"Reconnect failed: {exc}")

    def _on_reconnect_done(self, conn, error: str | None) -> None:
        self._reconnecting = False
        self.query_one("#btn-settings-reconnect", Button).disabled = False
        status = self.query_one("#settings-reconnect-status", Static)
        if error is not None or conn is None:
            status.update(f"[red]{error or 'Reconnect failed.'}[/red]")
            return
        self.query_one("#settings-uid-input", Input).value = ""
        if conn.status is ConnectionStatus.CONNECTED:
            note = " Login saved on this machine." if conn.uid_persisted else ""
            status.update(f"[green]● Connected — Astro-COLIBRI UID verified.{note}[/green]")
        elif conn.status is ConnectionStatus.OFFLINE_CACHED:
            status.update(f"[yellow]▲ Offline (cache available): {conn.message}[/yellow]")
        else:
            status.update(f"[red]✖ {conn.status.value}: {conn.message}[/red]")


class HelpPane(VerticalScroll):
    """Keyboard shortcuts, usage overview, and registered CLI/REPL command reference."""

    def compose(self) -> ComposeResult:
        yield Static("[bold]Help & About[/bold]  [dim]Astro-Colibri v" + __version__ + "[/dim]", classes="pane-title")
        yield Static(
            "[bold cyan]Astro-Colibri — Astronomical Transient Research Workspace[/bold cyan]\n"
            "Unified CLI REPL and interactive Textual TUI workbench for querying, browsing, "
            "filtering, analyzing, and exporting Astro-COLIBRI transient events.\n"
            "Documentation & UID registration: https://astro-colibri.science",
            classes="info-panel",
        )

        yield Static("[bold]Global & Workspace Keyboard Shortcuts[/bold]", classes="section-subtitle")
        yield DataTable(id="help-shortcuts-table", cursor_type="row", zebra_stripes=True)

        yield Static("[bold]CLI & REPL Commands[/bold]", classes="section-subtitle")
        yield DataTable(id="help-commands-table", cursor_type="row", zebra_stripes=True)

    def on_mount(self) -> None:
        stbl = self.query_one("#help-shortcuts-table", DataTable)
        stbl.add_column("Shortcut", width=18)
        stbl.add_column("Action")
        for key, desc in (
            ("F1", "Open Help & Keyboard Shortcuts"),
            ("Ctrl+P", "Open Command Palette (fuzzy search actions)"),
            ("Ctrl+K", "Focus Event Explorer search bar"),
            ("Tab / Shift+Tab", "Move focus between interactive controls"),
            ("Enter", "Confirm / Open selected Event Detail / Filter item"),
            ("Esc", "Close modal dialog or return from Event Detail"),
            ("Q", "Back / Exit (ignored while typing inside text inputs)"),
            ("B", "Toggle left navigation sidebar (ignored in text inputs)"),
            ("I", "Toggle right Event Inspector panel (ignored in text inputs)"),
            ("Space", "Toggle multi-selection in Event Explorer"),
            ("[ / ]", "Previous / Next page in Event Explorer"),
            ("C / Y", "Copy highlighted row to clipboard"),
            ("A", "Copy all Event.display_fields() rows in Event Detail"),
            ("V", "Expand full long/multi-line value in Event Detail"),
            ("G", "Toggle Ordered vs Grouped view in Event Detail"),
        ):
            stbl.add_row(key, desc)

        ctbl = self.query_one("#help-commands-table", DataTable)
        ctbl.add_column("Command", width=14)
        ctbl.add_column("Usage", width=44)
        ctbl.add_column("Description")
        for cmd in COMMANDS:
            ctbl.add_row(cmd["name"], cmd["usage"], cmd["description"])
