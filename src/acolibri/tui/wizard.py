"""Interactive Textual Startup Wizard (Screens 01–04).

Implements the unified startup flow from ``UI_REDESIGN_SPEC.md`` §3:
Screen 01 Welcome / Splash -> Screen 02 API Credentials ->
Screen 03 Initialization -> Screen 04 Mode Selection.
"""

from __future__ import annotations

from typing import Literal

from textual import work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import Button, Footer, Input, RadioButton, RadioSet, Static

from .. import __version__
from .._redact import mask_uid
from ..ports import ConnectionStatus, UidSource
from ..startup import InitStep, StartupPhase, StartupSession, StepStatus
from ..workspace import ValidationError, Workspace
from .theme import GLASS_SURFACE_CSS, install_themes
from .widgets.animated_banner import AnimatedBanner

_STEP_BADGES: dict[StepStatus, str] = {
    StepStatus.PENDING: "[dim]○ PENDING[/dim]",
    StepStatus.RUNNING: "[bold yellow]◌ RUNNING[/bold yellow]",
    StepStatus.DONE: "[bold green]● DONE   [/bold green]",
    StepStatus.WARNING: "[bold yellow]▲ WARNING[/bold yellow]",
    StepStatus.FAILED: "[bold red]✖ FAILED [/bold red]",
}


class WelcomeScreen(Screen[None]):
    """Screen 01 — Welcome / Splash introducing Astro-Colibri."""

    BINDINGS = [
        Binding("enter", "continue", "Continue", priority=False),
        Binding("t", "cycle_banner_theme", "Switch Art", priority=False),
        Binding("escape", "exit_wizard", "Exit"),
    ]

    def _wizard_session(self) -> StartupSession:
        return self.app.session  # type: ignore[attr-defined]

    @property
    def _saved_quick_login(self) -> bool:
        """True when the active UID comes from a locally remembered login."""
        session = self._wizard_session()
        return session.uid_source is UidSource.SAVED_LOCAL and bool(session.prefilled_uid)

    def compose(self) -> ComposeResult:
        """Render the full-screen terminal splash page with randomly chosen animated banner."""
        banner = AnimatedBanner("ACOLIBRI", id="welcome-logo")
        yield Static(
            f" [bold]ASTRO-COLIBRI[/bold] [dim]v{__version__}[/dim]   |   "
            "[bold cyan]STEP 1 / 4 — WELCOME[/bold cyan]   |   "
            f"[dim]{banner.theme_label}[/dim]",
            id="wizard-topbar",
        )
        with VerticalScroll(id="wizard-stage", classes="wizard-stage wizard-stage-center"):
            with Vertical(id="welcome-inner", classes="wizard-inner"):
                yield banner
                yield Static(
                    f"[bold]Astro-Colibri[/bold]  [dim]v{__version__}[/dim]",
                    id="welcome-title",
                )
                yield Static(
                    "[bold cyan]Astronomical Transient Research Workspace[/bold cyan]",
                    id="welcome-subtitle",
                )
                yield Static(
                    "Query, explore, filter, analyze, and export Astro-COLIBRI transient events "
                    "through a unified CLI and interactive TUI workbench.",
                    id="welcome-desc",
                )
                if self._saved_quick_login:
                    yield Static(
                        f"[green]● Saved login on this machine ({mask_uid(self._wizard_session().prefilled_uid)})[/green]  "
                        "[dim]Continue signs in automatically.[/dim]",
                        id="welcome-saved-login",
                    )
                with Horizontal(classes="wizard-actions wizard-actions-center"):
                    yield Button(
                        "Sign In  →" if self._saved_quick_login else "Continue  →",
                        id="btn-continue",
                        variant="primary",
                    )
                    if self._saved_quick_login:
                        yield Button("Use Another UID", id="btn-welcome-other-uid", variant="default")
                    yield Button("Switch Art (T)", id="btn-welcome-theme", variant="default")
                    yield Button("Exit", id="btn-welcome-exit", variant="default")
        yield Footer()

    def on_mount(self) -> None:
        """Focus the primary Continue button."""
        self.query_one("#btn-continue", Button).focus()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Handle Continue, Switch Art, or Exit button clicks."""
        if event.button.id == "btn-continue":
            self.action_continue()
        elif event.button.id == "btn-welcome-other-uid":
            self._open_credentials(auto_submit=False, clear_prefill=True)
        elif event.button.id == "btn-welcome-theme":
            self.action_cycle_banner_theme()
        elif event.button.id == "btn-welcome-exit":
            self.action_exit_wizard()

    def action_cycle_banner_theme(self) -> None:
        """Switch to the next animated ASCII banner theme and update topbar label."""
        banner = self.query_one("#welcome-logo", AnimatedBanner)
        banner.cycle_theme()
        self.query_one("#wizard-topbar", Static).update(
            f" [bold]ASTRO-COLIBRI[/bold] [dim]v{__version__}[/dim]   |   "
            "[bold cyan]STEP 1 / 4 — WELCOME[/bold cyan]   |   "
            f"[dim]{banner.theme_label}[/dim]"
        )

    def action_continue(self) -> None:
        """Advance to Screen 02 (auto sign-in when a saved local login exists)."""
        self._open_credentials(auto_submit=self._saved_quick_login)

    def _open_credentials(self, *, auto_submit: bool, clear_prefill: bool = False) -> None:
        wizard: StartupWizardApp = self.app  # type: ignore[assignment]
        if wizard.session.phase in (StartupPhase.START, StartupPhase.WELCOME):
            wizard.session.advance_welcome()
        self.app.push_screen(CredentialsScreen(auto_submit=auto_submit, clear_prefill=clear_prefill))

    def action_exit_wizard(self) -> None:
        """Cancel startup and exit cleanly."""
        wizard: StartupWizardApp = self.app  # type: ignore[assignment]
        wizard.session.cancel()
        self.app.exit(None)


class CredentialsScreen(Screen[None]):
    """Screen 02 — Astro-COLIBRI UID input, masking toggle, and truthful validation."""

    BINDINGS = [
        Binding("escape", "go_back", "Back"),
    ]

    def __init__(self, *, auto_submit: bool = False, clear_prefill: bool = False) -> None:
        super().__init__()
        self._validating = False
        self._auto_submit = auto_submit
        self._clear_prefill = clear_prefill

    def compose(self) -> ComposeResult:
        """Render the API Credentials form and inline status controls."""
        wizard: StartupWizardApp = self.app  # type: ignore[assignment]
        session = wizard.session
        has_saved = session.has_saved_login
        prefill = "" if self._clear_prefill else (session.prefilled_uid or "")
        source_hint = ""
        if session.uid_source is UidSource.ENV:
            source_hint = "[cyan]● Using COLIBRI_UID from environment[/cyan]"
        elif session.uid_source is UidSource.CLI_ARG:
            source_hint = "[cyan]● Prefilled from --uid command-line option[/cyan]"
        elif session.uid_source is UidSource.SAVED_LOCAL and not self._clear_prefill:
            source_hint = "[green]● Using saved login on this machine[/green]"
        else:
            source_hint = "[dim]Enter your personal Astro-COLIBRI UID (obtainable from astro-colibri.science).[/dim]"

        yield Static(
            f" [bold]ASTRO-COLIBRI[/bold] [dim]v{__version__}[/dim]   |   "
            "[bold cyan]STEP 2 / 4 — API CREDENTIALS[/bold cyan]",
            id="wizard-topbar",
        )
        with VerticalScroll(id="wizard-stage", classes="wizard-stage"):
            with Vertical(id="credentials-card", classes="wizard-inner"):
                yield Static("[bold]Connect to Astro-COLIBRI[/bold]", classes="screen-heading")
                yield Static(
                    "Astro-COLIBRI authenticates API requests using your personal UID "
                    "(COLIBRI_UID). Your UID is never written to session logs or command history.",
                    classes="screen-help",
                )
                yield Static(source_hint, id="uid-source-hint")
                with Horizontal(id="uid-row"):
                    yield Input(
                        value=prefill,
                        password=True,
                        placeholder="Astro-COLIBRI UID",
                        id="uid-input",
                    )
                    yield Button("Show", id="btn-toggle-uid", variant="default")
                with RadioSet(id="login-mode"):
                    yield RadioButton(
                        "One-time (session only)",
                        value=not has_saved,
                        id="login-once",
                    )
                    yield RadioButton(
                        "Remember on this machine",
                        value=has_saved,
                        id="login-remember",
                    )
                yield Static(
                    "[dim]One-time forgets the saved login after sign-in.[/dim]"
                    if has_saved
                    else "[dim]Remembered login: data/.credentials.json (git-ignored, 0600).[/dim]",
                    id="login-mode-help",
                )
                yield Static("", id="uid-status")
                with Horizontal(classes="wizard-actions", id="uid-primary-actions"):
                    yield Button("Connect / Validate", id="btn-connect", variant="primary")
                    yield Button(
                        "Forget Saved Login",
                        id="btn-forget-login",
                        variant="error",
                        classes="" if has_saved else "hidden",
                    )
                    yield Button("Back", id="btn-cred-back", variant="default")
                    yield Button("Exit", id="btn-cred-exit", variant="default")
                with Horizontal(classes="wizard-actions hidden", id="uid-offline-actions"):
                    yield Button("Continue Offline", id="btn-continue-offline", variant="warning")
                    yield Button("Retry", id="btn-retry", variant="primary")
                    yield Button("Exit", id="btn-offline-exit", variant="default")
        yield Footer()

    def on_mount(self) -> None:
        """Focus the UID input field, or auto sign-in with a saved local login."""
        self.query_one("#uid-input", Input).focus()
        if self._auto_submit and self.query_one("#uid-input", Input).value.strip():
            self._start_validation()

    def _remember_selected(self) -> bool:
        """Return True when 'Keep me logged in on this machine' is selected."""
        return bool(self.query_one("#login-remember", RadioButton).value)

    def _forget_saved_login(self) -> None:
        """Delete the saved local login and reset the form to one-time mode."""
        wizard: StartupWizardApp = self.app  # type: ignore[assignment]
        deleted = wizard.session.clear_saved_login()
        inp = self.query_one("#uid-input", Input)
        inp.value = ""
        self.query_one("#login-once", RadioButton).value = True
        self.query_one("#btn-forget-login", Button).add_class("hidden")
        self.query_one("#uid-source-hint", Static).update(
            "[dim]Enter your personal Astro-COLIBRI UID (obtainable from astro-colibri.science).[/dim]"
        )
        self.query_one("#uid-status", Static).update(
            "[green]Saved login removed from this machine.[/green]"
            if deleted
            else "[yellow]No saved login found on this machine.[/yellow]"
        )
        inp.focus()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        """Submit validation when pressing Enter in the UID input."""
        if event.input.id == "uid-input":
            self._start_validation()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Route button actions for credentials screen."""
        btn = event.button.id
        if btn == "btn-toggle-uid":
            inp = self.query_one("#uid-input", Input)
            inp.password = not inp.password
            event.button.label = "Show" if inp.password else "Hide"
        elif btn == "btn-connect" or btn == "btn-retry":
            self._start_validation()
        elif btn == "btn-forget-login":
            self._forget_saved_login()
        elif btn == "btn-continue-offline":
            self._enter_offline()
        elif btn == "btn-cred-back":
            self.action_go_back()
        elif btn in ("btn-cred-exit", "btn-offline-exit"):
            wizard: StartupWizardApp = self.app  # type: ignore[assignment]
            wizard.session.cancel()
            self.app.exit(None)

    def action_go_back(self) -> None:
        """Return to Welcome screen unless validation is in flight."""
        if self._validating:
            return
        if len(self.app.screen_stack) > 2:
            self.app.pop_screen()
        else:
            wizard: StartupWizardApp = self.app  # type: ignore[assignment]
            wizard.session.cancel()
            self.app.exit(None)

    def _set_busy(self, busy: bool) -> None:
        """Disable/enable input and submit buttons while validating."""
        self._validating = busy
        self.query_one("#login-mode", RadioSet).disabled = busy
        self.query_one("#uid-input", Input).disabled = busy
        self.query_one("#btn-connect", Button).disabled = busy
        self.query_one("#btn-retry", Button).disabled = busy

    def _start_validation(self) -> None:
        """Validate non-empty UID locally, then execute API validation on a worker thread."""
        if self._validating:
            return
        uid_val = self.query_one("#uid-input", Input).value.strip()
        status_widget = self.query_one("#uid-status", Static)
        primary_row = self.query_one("#uid-primary-actions", Horizontal)
        offline_row = self.query_one("#uid-offline-actions", Horizontal)
        primary_row.remove_class("hidden")
        offline_row.add_class("hidden")

        if not uid_val:
            status_widget.update("[bold red]Please enter a non-empty Astro-COLIBRI UID.[/bold red]")
            self.query_one("#uid-input", Input).focus()
            return

        self._set_busy(True)
        status_widget.update("[bold yellow]◌ Validating UID against Astro-COLIBRI...[/bold yellow]")
        self._run_validate_worker(uid_val, self._remember_selected())

    @work(thread=True, exclusive=True)
    def _run_validate_worker(self, uid_val: str, remember: bool = False) -> None:
        """Run ``StartupSession.submit_uid`` off the UI thread."""
        wizard: StartupWizardApp = self.app  # type: ignore[assignment]
        try:
            conn = wizard.session.submit_uid(uid_val, remember=remember)
            if (
                conn.status is ConnectionStatus.CONNECTED
                and not remember
                and wizard.session.has_saved_login
            ):
                wizard.session.clear_saved_login()
                conn = wizard.session.connection
            self.app.call_from_thread(self._on_validation_done, conn, None)
        except ValidationError as exc:
            self.app.call_from_thread(self._on_validation_done, None, str(exc))
        except Exception as exc:
            self.app.call_from_thread(self._on_validation_done, None, f"Unexpected validation error: {exc}")

    def _on_validation_done(self, conn, error_text: str | None) -> None:
        """Update inline feedback or advance to Initialization based on truthful status."""
        self._set_busy(False)
        status_widget = self.query_one("#uid-status", Static)
        primary_row = self.query_one("#uid-primary-actions", Horizontal)
        offline_row = self.query_one("#uid-offline-actions", Horizontal)
        continue_offline_btn = self.query_one("#btn-continue-offline", Button)

        if error_text is not None or conn is None:
            primary_row.remove_class("hidden")
            offline_row.add_class("hidden")
            status_widget.update(f"[bold red]{error_text or 'Validation failed.'}[/bold red]")
            self.query_one("#uid-input", Input).focus()
            return

        if conn.status is ConnectionStatus.CONNECTED:
            saved_note = " Login saved on this machine." if conn.uid_persisted else " One-time login (not saved)."
            status_widget.update(
                f"[bold green]● Connected — Astro-COLIBRI UID verified.[/bold green][dim]{saved_note}[/dim]"
            )
            self.app.push_screen(InitializationScreen())
            return

        if conn.status is ConnectionStatus.UID_REJECTED:
            primary_row.remove_class("hidden")
            offline_row.add_class("hidden")
            status_widget.update(
                f"[bold red]✖ UID Rejected:[/bold red] {conn.message}\n"
                "[dim]Please verify your Astro-COLIBRI UID and try again.[/dim]"
            )
            self.query_one("#uid-input", Input).focus()
            return

        if conn.status is ConnectionStatus.OFFLINE_CACHED:
            status_widget.update(
                f"[bold yellow]▲ Offline / Local Cache Available[/bold yellow]\n"
                f"{conn.message}"
            )
            primary_row.add_class("hidden")
            continue_offline_btn.remove_class("hidden")
            continue_offline_btn.disabled = False
            offline_row.remove_class("hidden")
            continue_offline_btn.focus()
            return

        # OFFLINE_NO_CACHE
        status_widget.update(
            f"[bold red]✖ Offline / No Local Data[/bold red]\n"
            f"{conn.message}"
        )
        primary_row.add_class("hidden")
        continue_offline_btn.add_class("hidden")
        continue_offline_btn.disabled = True
        offline_row.remove_class("hidden")
        self.query_one("#btn-retry", Button).focus()

    def _enter_offline(self) -> None:
        """Proceed into Initialization in verified offline-cached mode."""
        wizard: StartupWizardApp = self.app  # type: ignore[assignment]
        wizard.session.continue_offline()
        self.app.push_screen(InitializationScreen())


class InitializationScreen(Screen[None]):
    """Screen 03 — Real step-by-step workspace initialization (no fake progress bars)."""

    BINDINGS = [
        Binding("escape", "go_back", "Back"),
    ]

    def __init__(self) -> None:
        super().__init__()
        self._running = False
        self._failed = False

    def compose(self) -> ComposeResult:
        """Render the 6 real initialization step rows."""
        wizard: StartupWizardApp = self.app  # type: ignore[assignment]
        yield Static(
            f" [bold]ASTRO-COLIBRI[/bold] [dim]v{__version__}[/dim]   |   "
            "[bold cyan]STEP 3 / 4 — INITIALIZATION[/bold cyan]",
            id="wizard-topbar",
        )
        with VerticalScroll(id="wizard-stage", classes="wizard-stage"):
            with Vertical(id="init-card", classes="wizard-inner"):
                yield Static("[bold]Preparing your workspace[/bold]", classes="screen-heading")
                yield Static(
                    "Initializing local cache, taxonomy, saved preferences, and plugins.",
                    classes="screen-help",
                )
                with Vertical(id="init-steps-list"):
                    for step in wizard.session.steps:
                        yield Static(
                            self._format_step(step),
                            id=f"step-{step.id}",
                            classes="init-step-row",
                        )
                yield Static("", id="init-error-msg")
                with Horizontal(classes="wizard-actions hidden", id="init-fail-actions"):
                    yield Button("Retry", id="btn-init-retry", variant="primary")
                    yield Button("Back", id="btn-init-back", variant="default")
                    yield Button("Exit", id="btn-init-exit", variant="default")
        yield Footer()

    def on_mount(self) -> None:
        """Kick off real local initialization steps immediately."""
        self._start_init()

    @staticmethod
    def _format_step(step: InitStep) -> str:
        """Render a single step row with truthful status badge and detail."""
        badge = _STEP_BADGES[step.status]
        detail = f"  [dim]— {step.detail}[/dim]" if step.detail else ""
        return f"{badge}  {step.label}{detail}"

    def _start_init(self) -> None:
        """Reset error banners and run initialization on a worker thread."""
        self._running = True
        self._failed = False
        self.query_one("#init-error-msg", Static).update("")
        self.query_one("#init-fail-actions", Horizontal).add_class("hidden")
        self._run_init_worker()

    @work(thread=True, exclusive=True)
    def _run_init_worker(self) -> None:
        """Execute ``StartupSession.initialize`` and forward real step updates."""
        wizard: StartupWizardApp = self.app  # type: ignore[assignment]
        try:
            workspace = wizard.session.initialize(
                on_step=lambda step: self.app.call_from_thread(self._update_step_row, step)
            )
            self.app.call_from_thread(self._on_init_complete, workspace, None)
        except Exception as exc:
            self.app.call_from_thread(self._on_init_complete, None, str(exc))

    def _update_step_row(self, step: InitStep) -> None:
        """Update one step row with its latest real status."""
        row = self.query_one(f"#step-{step.id}", Static)
        row.update(self._format_step(step))

    def _on_init_complete(self, workspace: Workspace | None, error: str | None) -> None:
        """Transition to Mode Selection or surface Retry / Back / Exit on critical failure."""
        self._running = False
        wizard: StartupWizardApp = self.app  # type: ignore[assignment]
        if error is not None or workspace is None:
            self._failed = True
            self.query_one("#init-error-msg", Static).update(
                f"[bold red]Initialization failed:[/bold red] {error}"
            )
            self.query_one("#init-fail-actions", Horizontal).remove_class("hidden")
            self.query_one("#btn-init-retry", Button).focus()
            return

        if wizard.target_mode is not None:
            wizard.session.select_mode(wizard.target_mode)
            self.app.exit((workspace, wizard.target_mode))
            return

        self.app.push_screen(ModeSelectScreen(workspace))

    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Handle failure recovery buttons."""
        btn = event.button.id
        if btn == "btn-init-retry":
            self._start_init()
        elif btn == "btn-init-back":
            self.action_go_back()
        elif btn == "btn-init-exit":
            wizard: StartupWizardApp = self.app  # type: ignore[assignment]
            wizard.session.cancel()
            self.app.exit(None)

    def action_go_back(self) -> None:
        """Return to credentials screen when not actively running."""
        if self._running:
            return
        wizard: StartupWizardApp = self.app  # type: ignore[assignment]
        wizard.session.retry_uid()
        self.app.pop_screen()


class ModeSelectScreen(Screen[None]):
    """Screen 04 — Equal choice between TUI Mode and CLI Mode."""

    BINDINGS = [
        Binding("escape", "exit_wizard", "Exit"),
    ]

    def __init__(self, workspace: Workspace) -> None:
        super().__init__()
        self._workspace = workspace

    def compose(self) -> ComposeResult:
        """Render the equal CLI / TUI workspace selection screen."""
        wizard: StartupWizardApp = self.app  # type: ignore[assignment]
        snap = self._workspace.snapshot()
        conn = snap.connection
        if conn.status is ConnectionStatus.CONNECTED:
            conn_badge = f"[bold green]API ● CONNECTED[/bold green] ({conn.uid_masked})"
        else:
            conn_badge = "[bold yellow]API ● OFFLINE (Local Cache Only)[/bold yellow]"

        warnings = [s for s in wizard.session.steps if s.status is StepStatus.WARNING]
        warning_text = ""
        if warnings:
            lines = "\n".join(f"  ▲ {s.label}: {s.detail}" for s in warnings)
            warning_text = f"[yellow]Initialization notices:\n{lines}[/yellow]"

        yield Static(
            f" [bold]ASTRO-COLIBRI[/bold] [dim]v{__version__}[/dim]   |   "
            "[bold cyan]STEP 4 / 4 — WORKSPACE MODE[/bold cyan]",
            id="wizard-topbar",
        )
        with VerticalScroll(id="wizard-stage", classes="wizard-stage"):
            with Vertical(id="mode-card", classes="wizard-inner"):
                yield Static("[bold]Choose your workspace[/bold]", classes="screen-heading")
                yield Static(
                    f"{conn_badge}   |   [bold]Cached Events:[/bold] {snap.counts.events:,}",
                    id="mode-status-strip",
                )
                if warning_text:
                    yield Static(warning_text, id="mode-warnings")

                with Horizontal(id="mode-choices"):
                    with Vertical(classes="mode-option", id="option-tui"):
                        yield Static("[bold cyan]TUI Mode[/bold cyan]  [dim](Recommended)[/dim]")
                        yield Static(
                            "Full interactive Textual workbench: navigation sidebar, paginated "
                            "Event Explorer, full Event Detail, Scientific Search, Analytics, "
                            "Data Management, Observer, Tasks, Saved Filters & History.",
                            classes="mode-desc",
                        )
                        yield Button("Enter TUI Mode", id="btn-mode-tui", variant="primary")

                    with Vertical(classes="mode-option", id="option-cli"):
                        yield Static("[bold green]CLI Mode[/bold green]")
                        yield Static(
                            "Existing prompt-toolkit REPL with command history, tab completion, "
                            "contextual prompts, plugin hooks, and direct command workflows.",
                            classes="mode-desc",
                        )
                        yield Button("Enter CLI Mode", id="btn-mode-cli", variant="default")

                with Horizontal(classes="wizard-actions"):
                    yield Button("Exit", id="btn-mode-exit", variant="default")
        yield Footer()

    def on_mount(self) -> None:
        """Focus TUI Mode as the recommended default without hiding CLI Mode."""
        self.query_one("#btn-mode-tui", Button).focus()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Finish startup and return the chosen mode + initialized workspace."""
        wizard: StartupWizardApp = self.app  # type: ignore[assignment]
        btn = event.button.id
        if btn == "btn-mode-tui":
            wizard.session.select_mode("tui")
            self.app.exit((self._workspace, "tui"))
        elif btn == "btn-mode-cli":
            wizard.session.select_mode("cli")
            self.app.exit((self._workspace, "cli"))
        elif btn == "btn-mode-exit":
            self.action_exit_wizard()

    def action_exit_wizard(self) -> None:
        """Exit without entering CLI or TUI."""
        wizard: StartupWizardApp = self.app  # type: ignore[assignment]
        wizard.session.cancel()
        self.app.exit(None)


class StartupWizardApp(App[tuple[Workspace, Literal["cli", "tui"]] | None]):
    """Textual application executing Screens 01–04 over a ``StartupSession``."""

    TITLE = "Astro-Colibri"
    ENABLE_COMMAND_PALETTE = False
    CSS = (
        GLASS_SURFACE_CSS
        + """
    Screen {
        layout: vertical;
    }

    #wizard-topbar {
        dock: top;
        height: 2;
        background: $panel;
        color: $text;
        border-bottom: solid $secondary;
        padding: 0 1;
    }

    .wizard-stage {
        width: 100%;
        height: 1fr;
        border: round $secondary;
        padding: 1 3;
        align: center middle;
    }

    .wizard-inner {
        width: 100%;
        height: auto;
    }

    #welcome-inner {
        align: center middle;
    }

    #welcome-logo {
        width: 100%;
        height: auto;
        content-align: center middle;
        text-align: center;
        margin-bottom: 1;
    }

    #welcome-title {
        width: 100%;
        text-align: center;
        margin-bottom: 0;
    }

    #welcome-subtitle {
        width: 100%;
        text-align: center;
        margin-bottom: 1;
    }

    #welcome-desc {
        width: 100%;
        text-align: center;
        margin-bottom: 2;
    }

    .screen-heading {
        margin-bottom: 1;
    }

    .screen-help {
        color: $text-muted;
        margin-bottom: 1;
    }

    #uid-source-hint {
        margin-bottom: 1;
    }

    #uid-row {
        height: auto;
        margin-bottom: 0;
    }

    #uid-input {
        width: 1fr;
        margin-right: 1;
    }

    #uid-status {
        min-height: 1;
        margin-bottom: 1;
    }

    #login-mode {
        width: 100%;
        height: 1;
        layout: horizontal;
        border: none;
        padding: 0;
        background: transparent;
    }

    #login-mode RadioButton {
        width: auto;
        height: 1;
        padding: 0 2 0 0;
        border: none;
        background: transparent;
    }

    #login-mode-help {
        margin-bottom: 0;
    }

    #welcome-saved-login {
        width: 100%;
        text-align: center;
        margin-bottom: 1;
    }

    .wizard-actions {
        width: 100%;
        height: auto;
        align-horizontal: left;
        margin-top: 1;
    }

    .wizard-actions-center {
        align-horizontal: center;
    }

    .wizard-actions Button {
        margin-right: 1;
    }

    #init-steps-list {
        height: auto;
        border: round $secondary;
        padding: 1 2;
        margin-bottom: 1;
    }

    .init-step-row {
        margin: 0 0 1 0;
    }

    #init-error-msg {
        margin-top: 1;
    }

    #mode-status-strip {
        margin-bottom: 1;
    }

    #mode-warnings {
        border: solid $warning;
        padding: 0 1;
        margin-bottom: 1;
    }

    #mode-choices {
        width: 100%;
        height: auto;
        margin: 1 0;
    }

    .mode-option {
        width: 1fr;
        height: auto;
        border: round $secondary;
        padding: 1 2;
        margin-right: 1;
    }

    .mode-desc {
        color: $text-muted;
        margin: 1 0;
    }

    .hidden {
        display: none;
    }
    """
    )

    def __init__(
        self,
        session: StartupSession,
        *,
        skip_welcome: bool = False,
        target_mode: Literal["cli", "tui"] | None = None,
    ) -> None:
        """Initialize the wizard bound to *session*."""
        super().__init__()
        install_themes(self)
        self.session = session
        self.skip_welcome = skip_welcome
        self.target_mode = target_mode

    def on_mount(self) -> None:
        """Push the initial screen (Welcome or Credentials when skipping Welcome)."""
        if self.skip_welcome:
            if self.session.phase in (StartupPhase.START, StartupPhase.WELCOME):
                self.session.advance_welcome()
            self.push_screen(CredentialsScreen())
        else:
            self.push_screen(WelcomeScreen())
