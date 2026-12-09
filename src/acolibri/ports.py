"""External seam ports and production adapters (Category 4 dependencies only).

Only three true external seams exist across Astro-Colibri:
1. ``ColibriClientPort`` — external Astro-COLIBRI HTTP API (wraps ``client.py`` untouched).
2. ``ClipboardPort`` — host clipboard side effects (wraps macOS ``pbcopy`` with safe fallback).
3. ``ModeLauncherPort`` — interactive terminal takeover & PTY subprocess isolation.
"""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal, Protocol

from . import client as _client

if TYPE_CHECKING:
    from rich.console import Console

    from .startup import StartupSession
    from .workspace import Workspace


class ApiCheckStatus(StrEnum):
    """Normalized outcome of testing a UID against the Astro-COLIBRI HTTP endpoint."""

    VERIFIED = "verified"
    REJECTED = "rejected"
    UNREACHABLE = "unreachable"


class ConnectionStatus(StrEnum):
    """Truthful 4-state (+ unchecked) workspace connection semantics."""

    CONNECTED = "connected"
    OFFLINE_CACHED = "offline_cached"
    OFFLINE_NO_CACHE = "offline_no_cache"
    UID_REJECTED = "uid_rejected"
    UNCHECKED = "unchecked"


class UidSource(StrEnum):
    """Where the active Astro-COLIBRI UID originated."""

    CLI_ARG = "cli_arg"
    ENV = "env"
    SAVED_LOCAL = "saved_local"
    INPUT = "input"
    NONE = "none"


@dataclass(frozen=True)
class UidCheckResult:
    """Result returned by ``ColibriClientPort.validate_uid``."""

    status: ApiCheckStatus
    message: str


@dataclass(frozen=True)
class ClipboardResult:
    """Outcome of a clipboard copy attempt."""

    ok: bool
    message: str


@dataclass(frozen=True)
class SessionHandoff:
    """In-memory handoff state between startup, CLI REPL, and TUI subprocesses.

    Raw ``uid`` is never logged, written to disk, or passed in CLI argv.
    """

    uid: str | None
    uid_source: UidSource
    connection_status: ConnectionStatus
    data_dir: Path
    connection_message: str = ""


class ColibriClientPort(Protocol):
    """Port for external Astro-COLIBRI HTTP calls."""

    def validate_uid(self, uid: str, *, timeout: int = 15) -> UidCheckResult:
        """Validate *uid* against the Astro-COLIBRI HTTP endpoint."""
        ...

    def fetch_latest(
        self,
        *,
        days: int = 365,
        event_type: str | None = None,
        observatory: str | None = None,
        instrument: str | None = None,
        uid: str | None = None,
        timeout: int = 30,
    ) -> list[dict[str, Any]]:
        """Fetch latest transient events synchronously."""
        ...

    async def async_fetch_latest(
        self,
        *,
        days: int = 365,
        event_type: str | None = None,
        observatory: str | None = None,
        instrument: str | None = None,
        uid: str | None = None,
        timeout: int = 30,
    ) -> list[dict[str, Any]]:
        """Fetch latest transient events asynchronously."""
        ...

    def cone_search(
        self,
        *,
        ra: float,
        dec: float,
        radius: float,
        days: int = 365,
        uid: str | None = None,
        timeout: int = 30,
    ) -> list[dict[str, Any]]:
        """Execute a sky cone search."""
        ...


class ClipboardPort(Protocol):
    """Port for copying text to the host clipboard."""

    @property
    def available(self) -> bool:
        """Return True if a clipboard backend is currently usable."""
        ...

    def copy(self, text: str) -> ClipboardResult:
        """Copy *text* to the clipboard without raising OS errors."""
        ...


class ModeLauncherPort(Protocol):
    """Port for launching interactive wizard, CLI REPL, or TUI workspaces."""

    def run_startup_wizard(
        self,
        session: StartupSession,
        *,
        skip_welcome: bool = False,
        target_mode: Literal["cli", "tui"] | None = None,
    ) -> tuple[Workspace, Literal["cli", "tui"]] | None:
        """Run the interactive Welcome -> UID -> Init -> Mode Select wizard."""
        ...

    def launch_cli(self, workspace: Workspace, console: Console) -> int:
        """Start the interactive CLI REPL using an initialized workspace."""
        ...

    def launch_tui(
        self,
        workspace: Workspace,
        *,
        initial_section: str = "dashboard",
        isolate_subprocess: bool = False,
    ) -> int:
        """Start the full-featured Textual TUI workspace."""
        ...


class HttpColibriAdapter:
    """Production adapter delegating to existing ``acolibri.client`` functions untouched."""

    def validate_uid(self, uid: str, *, timeout: int = 15) -> UidCheckResult:
        """Normalize ``client.validate_uid``'s ``(ok, msg)`` into a strict 3-way status."""
        ok, message = _client.validate_uid(uid, timeout=timeout)
        if not ok:
            return UidCheckResult(status=ApiCheckStatus.REJECTED, message=message)
        if "Could not reach" in message:
            return UidCheckResult(status=ApiCheckStatus.UNREACHABLE, message=message)
        return UidCheckResult(status=ApiCheckStatus.VERIFIED, message=message)

    def fetch_latest(
        self,
        *,
        days: int = 365,
        event_type: str | None = None,
        observatory: str | None = None,
        instrument: str | None = None,
        uid: str | None = None,
        timeout: int = 30,
    ) -> list[dict[str, Any]]:
        """Delegate synchronous event fetch to ``client.fetch_latest``."""
        return _client.fetch_latest(
            days=days,
            event_type=event_type,
            observatory=observatory,
            instrument=instrument,
            uid=uid,
            timeout=timeout,
        )

    async def async_fetch_latest(
        self,
        *,
        days: int = 365,
        event_type: str | None = None,
        observatory: str | None = None,
        instrument: str | None = None,
        uid: str | None = None,
        timeout: int = 30,
    ) -> list[dict[str, Any]]:
        """Delegate asynchronous event fetch to ``client.async_fetch_latest``."""
        return await _client.async_fetch_latest(
            days=days,
            event_type=event_type,
            observatory=observatory,
            instrument=instrument,
            uid=uid,
            timeout=timeout,
        )

    def cone_search(
        self,
        *,
        ra: float,
        dec: float,
        radius: float,
        days: int = 365,
        uid: str | None = None,
        timeout: int = 30,
    ) -> list[dict[str, Any]]:
        """Delegate cone search to ``client.cone_search``."""
        return _client.cone_search(
            ra=ra,
            dec=dec,
            radius=radius,
            days=days,
            uid=uid,
            timeout=timeout,
        )


class PbcopyClipboardAdapter:
    """Production clipboard adapter preserving existing macOS ``pbcopy`` semantics."""

    @property
    def available(self) -> bool:
        """Return True if ``pbcopy`` is present on PATH."""
        return shutil.which("pbcopy") is not None

    def copy(self, text: str) -> ClipboardResult:
        """Copy *text* via ``pbcopy``, returning a non-throwing status result."""
        if not self.available:
            return ClipboardResult(ok=False, message="Clipboard unavailable (pbcopy not found).")
        try:
            proc = subprocess.run(["pbcopy"], input=text, text=True, check=False)
        except OSError as exc:
            return ClipboardResult(ok=False, message=f"Clipboard copy failed: {exc}")
        if proc.returncode != 0:
            return ClipboardResult(ok=False, message=f"Clipboard copy failed (exit {proc.returncode}).")
        return ClipboardResult(ok=True, message=f"Copied {len(text)} characters to clipboard.")


class ProcessModeLauncher:
    """Production launcher connecting ``cli.py`` to StartupWizardApp, AstroShell, and AstroTUIApp."""

    def run_startup_wizard(
        self,
        session: StartupSession,
        *,
        skip_welcome: bool = False,
        target_mode: Literal["cli", "tui"] | None = None,
    ) -> tuple[Workspace, Literal["cli", "tui"]] | None:
        """Launch the Textual Startup Wizard and return the selected mode + initialized workspace."""
        from .tui.wizard import StartupWizardApp

        return StartupWizardApp(
            session,
            skip_welcome=skip_welcome,
            target_mode=target_mode,
        ).run()

    def launch_cli(self, workspace: Workspace, console: Console) -> int:
        """Launch the prompt-toolkit REPL with the pre-initialized workspace."""
        from .shell import AstroShell

        AstroShell(console=console, workspace=workspace).run()
        return 0

    def launch_tui(
        self,
        workspace: Workspace,
        *,
        initial_section: str = "dashboard",
        isolate_subprocess: bool = False,
    ) -> int:
        """Launch the full Textual TUI directly or via PTY-isolated subprocess."""
        if isolate_subprocess:
            from .shell import AstroShell

            AstroShell.spawn_tui_subprocess(workspace.handoff(), initial_section=initial_section)
            return 0

        from .tui import AstroTUIApp

        AstroTUIApp(workspace=workspace, mode=initial_section).run()
        return 0
