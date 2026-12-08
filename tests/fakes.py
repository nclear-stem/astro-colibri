"""Reusable deterministic test adapters for Category-4 external ports."""

from __future__ import annotations

import asyncio
from typing import Any, Literal

from rich.console import Console

from acolibri.ports import (
    ApiCheckStatus,
    ClipboardResult,
    UidCheckResult,
)
from acolibri.startup import StartupSession
from acolibri.workspace import Workspace


class FakeColibriAdapter:
    """In-memory test adapter for ``ColibriClientPort`` with optional async gate."""

    def __init__(
        self,
        *,
        uid_results: list[UidCheckResult] | None = None,
        latest_events: list[dict[str, Any]] | None = None,
        cone_events: list[dict[str, Any]] | None = None,
        fetch_error: Exception | None = None,
        cone_error: Exception | None = None,
    ) -> None:
        self._uid_results = list(
            uid_results
            or [UidCheckResult(status=ApiCheckStatus.VERIFIED, message="UID validated")]
        )
        self.latest_events = list(latest_events or [])
        self.cone_events = list(cone_events if cone_events is not None else self.latest_events)
        self.fetch_error = fetch_error
        self.cone_error = cone_error
        self.validate_calls: list[str] = []
        self.fetch_calls: list[dict[str, Any]] = []
        self.async_fetch_calls: list[dict[str, Any]] = []
        self.cone_calls: list[dict[str, Any]] = []
        self.async_started = None  # optional threading.Event
        self.async_release = None  # optional threading.Event

    def validate_uid(self, uid: str, *, timeout: int = 15) -> UidCheckResult:
        self.validate_calls.append(uid)
        if len(self._uid_results) > 1:
            return self._uid_results.pop(0)
        return self._uid_results[0]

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
        self.fetch_calls.append(
            {
                "days": days,
                "event_type": event_type,
                "observatory": observatory,
                "instrument": instrument,
                "uid": uid,
            }
        )
        if self.fetch_error is not None:
            raise self.fetch_error
        return list(self.latest_events)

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
        self.async_fetch_calls.append(
            {
                "days": days,
                "event_type": event_type,
                "observatory": observatory,
                "instrument": instrument,
                "uid": uid,
            }
        )
        if self.async_started is not None:
            self.async_started.set()
        if self.async_release is not None:
            while not self.async_release.is_set():
                await asyncio.sleep(0.01)
        if self.fetch_error is not None:
            raise self.fetch_error
        return list(self.latest_events)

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
        self.cone_calls.append(
            {"ra": ra, "dec": dec, "radius": radius, "days": days, "uid": uid}
        )
        if self.cone_error is not None:
            raise self.cone_error
        return list(self.cone_events)


class MemoryClipboardAdapter:
    """In-memory test adapter for ``ClipboardPort`` (never invokes ``pbcopy``)."""

    def __init__(self, *, available: bool = True) -> None:
        self._available = available
        self.copied: list[str] = []

    @property
    def available(self) -> bool:
        return self._available

    def copy(self, text: str) -> ClipboardResult:
        if not self._available:
            return ClipboardResult(ok=False, message="Clipboard unavailable.")
        self.copied.append(text)
        return ClipboardResult(ok=True, message=f"Copied {len(text)} characters.")


class RecordingModeLauncher:
    """Test adapter for ``ModeLauncherPort`` recording wizard/CLI/TUI launches."""

    def __init__(
        self,
        *,
        wizard_choice: Literal["cli", "tui"] | None = "tui",
        wizard_uid: str = "wizard-uid-001",
    ) -> None:
        self.wizard_choice = wizard_choice
        self.wizard_uid = wizard_uid
        self.wizard_calls: list[dict[str, Any]] = []
        self.cli_launches: list[Workspace] = []
        self.tui_launches: list[tuple[Workspace, str, bool]] = []

    def run_startup_wizard(
        self,
        session: StartupSession,
        *,
        skip_welcome: bool = False,
        target_mode: Literal["cli", "tui"] | None = None,
    ) -> tuple[Workspace, Literal["cli", "tui"]] | None:
        self.wizard_calls.append(
            {
                "prefilled_uid": session.prefilled_uid,
                "uid_source": session.uid_source,
                "skip_welcome": skip_welcome,
                "target_mode": target_mode,
            }
        )
        chosen = target_mode or self.wizard_choice
        if chosen is None:
            session.cancel()
            return None
        session.advance_welcome()
        conn = session.submit_uid(session.prefilled_uid or self.wizard_uid)
        if conn.status.value == "offline_cached":
            session.continue_offline()
        ws = session.initialize(load_plugins=False)
        session.select_mode(chosen)
        return ws, chosen

    def launch_cli(self, workspace: Workspace, console: Console) -> int:
        self.cli_launches.append(workspace)
        return 0

    def launch_tui(
        self,
        workspace: Workspace,
        *,
        initial_section: str = "dashboard",
        isolate_subprocess: bool = False,
    ) -> int:
        self.tui_launches.append((workspace, initial_section, isolate_subprocess))
        return 0
