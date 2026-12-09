"""Startup state machine, entry routing, and real step-by-step initialization.

Implements the exact state flow specified in ``UI_REDESIGN_SPEC.md`` §3–4:
``WELCOME -> UID_INPUT -> UID_VALIDATING -> UID_VERIFIED | (API_UNAVAILABLE ->
LOCAL_CACHE_CHECK -> CACHE_AVAILABLE | NO_CACHE) -> INITIALIZING -> MODE_SELECT
-> CLI_MODE | TUI_MODE``.
"""

from __future__ import annotations

import json
import os
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Literal

from . import observer, storage
from ._paths import DATA_DIR
from ._redact import mask_uid, redact_uid
from .models import Event, normalize_events
from .ports import (
    ApiCheckStatus,
    ClipboardPort,
    ColibriClientPort,
    ConnectionStatus,
    HttpColibriAdapter,
    PbcopyClipboardAdapter,
    SessionHandoff,
    UidSource,
)
from .taxonomy import FILTERS as DEFAULT_FILTERS_PATH
from .workspace import (
    ConnectionState,
    InvalidTransitionError,
    ValidationError,
    Workspace,
)


class StartupPhase(StrEnum):
    """Explicit states of the interactive startup flow."""

    START = "start"
    WELCOME = "welcome"
    UID_INPUT = "uid_input"
    UID_VALIDATING = "uid_validating"
    UID_VERIFIED = "uid_verified"
    API_UNAVAILABLE = "api_unavailable"
    LOCAL_CACHE_CHECK = "local_cache_check"
    CACHE_AVAILABLE = "cache_available"
    NO_CACHE = "no_cache"
    INITIALIZING = "initializing"
    MODE_SELECT = "mode_select"
    CLI_MODE = "cli_mode"
    TUI_MODE = "tui_mode"
    EXITED = "exited"


class StepStatus(StrEnum):
    """Truthful status of an individual initialization step."""

    PENDING = "pending"
    RUNNING = "running"
    DONE = "done"
    WARNING = "warning"
    FAILED = "failed"


@dataclass(frozen=True)
class InitStep:
    """Single real initialization step displayed on Screen 03."""

    id: Literal["connection", "cache", "taxonomy", "settings", "plugins", "ready"]
    label: str
    status: StepStatus = StepStatus.PENDING
    detail: str = ""


@dataclass(frozen=True)
class CacheCheck:
    """Result of inspecting ``cache.json`` when the Astro-COLIBRI API is unreachable."""

    exists: bool
    readable: bool
    event_count: int
    error: str | None = None

    @property
    def is_usable(self) -> bool:
        """Return True when the local cache exists, parses cleanly, and holds events."""
        return self.exists and self.readable and self.event_count > 0


@dataclass(frozen=True)
class LaunchEnv:
    """Immutable launch-environment facts captured at the composition root."""

    is_tty: bool
    env_uid: str | None
    saved_uid: str | None = None


@dataclass(frozen=True)
class LaunchPlan:
    """Deterministic entry decision produced before any interactive UI launches."""

    action: Literal["one_shot", "wizard", "direct_cli", "direct_tui", "non_tty_notice"]
    prefilled_uid: str | None
    uid_source: UidSource
    notice: str = ""


NON_INTERACTIVE_NOTICE = (
    "Non-interactive terminal detected (no TTY available); interactive startup wizard skipped.\n"
    "Available one-shot commands:\n"
    "  acolibri update [--days N] [--type TYPE] [--obs OBS] [--instrument INST] [--uid UID]\n"
    "  acolibri stats\n"
    "  acolibri tree\n"
    "  acolibri list [TYPE] [--limit N]\n"
    "  acolibri show <EVENT_NAME>\n"
    "  acolibri schema\n"
    "  acolibri logout\n"
    "  acolibri help\n"
    "Run in an interactive terminal for `acolibri`, `acolibri --mode cli`, `acolibri --mode tui`, "
    "`acolibri repl`, or `acolibri tui`."
)


def resolve_uid_precedence(
    cli_uid: str | None,
    env_uid: str | None,
    saved_uid: str | None = None,
) -> tuple[str | None, UidSource]:
    """Resolve UID precedence: ``--uid`` > ``COLIBRI_UID`` env > saved local login > none."""
    if cli_uid and cli_uid.strip():
        return cli_uid.strip(), UidSource.CLI_ARG
    if env_uid and env_uid.strip():
        return env_uid.strip(), UidSource.ENV
    if saved_uid and saved_uid.strip():
        return saved_uid.strip(), UidSource.SAVED_LOCAL
    return None, UidSource.NONE


def resolve_launch_plan(
    *,
    uid: str | None,
    mode: Literal["cli", "tui"] | None,
    has_subcommand: bool,
    env: LaunchEnv,
) -> LaunchPlan:
    """Determine startup routing without touching network or terminal state."""
    prefilled, source = resolve_uid_precedence(uid, env.env_uid, env.saved_uid)

    if has_subcommand:
        return LaunchPlan(action="one_shot", prefilled_uid=prefilled, uid_source=source)

    if not env.is_tty:
        return LaunchPlan(
            action="non_tty_notice",
            prefilled_uid=prefilled,
            uid_source=source,
            notice=NON_INTERACTIVE_NOTICE,
        )

    if mode == "cli":
        return LaunchPlan(action="direct_cli", prefilled_uid=prefilled, uid_source=source)
    if mode == "tui":
        return LaunchPlan(action="direct_tui", prefilled_uid=prefilled, uid_source=source)

    return LaunchPlan(action="wizard", prefilled_uid=prefilled, uid_source=source)


def inspect_local_cache(data_dir: Path) -> CacheCheck:
    """Check whether ``cache.json`` exists, parses as a JSON list, and holds events."""
    cpath = storage.cache_file(data_dir)
    if not cpath.exists():
        return CacheCheck(exists=False, readable=False, event_count=0)
    try:
        raw = json.loads(cpath.read_text(encoding="utf-8"))
        if not isinstance(raw, list):
            return CacheCheck(
                exists=True,
                readable=False,
                event_count=0,
                error="Cache file is not a JSON list.",
            )
        return CacheCheck(exists=True, readable=True, event_count=len(raw))
    except Exception as exc:
        return CacheCheck(exists=True, readable=False, event_count=0, error=str(exc))


_INITIAL_STEPS: tuple[InitStep, ...] = (
    InitStep("connection", "Resolve API UID & connection state"),
    InitStep("cache", "Load local event cache"),
    InitStep("taxonomy", "Build taxonomy and event counts"),
    InitStep("settings", "Load observer settings and saved filters"),
    InitStep("plugins", "Initialize plugin lifecycle"),
    InitStep("ready", "Prepare workspace"),
)


class StartupSession:
    """Deep state machine orchestrating Welcome -> UID -> Init -> Mode Select."""

    def __init__(
        self,
        *,
        client: ColibriClientPort | None = None,
        clipboard: ClipboardPort | None = None,
        data_dir: Path = DATA_DIR,
        cli_uid: str | None = None,
        env_uid: str | None = None,
        saved_uid: str | None = None,
        taxonomy_path: Path | None = None,
        plugins_dir: Path | None = None,
    ) -> None:
        """Initialize the startup session with injected external ports and UID sources."""
        self._client: ColibriClientPort = client or HttpColibriAdapter()
        self._clipboard: ClipboardPort = clipboard or PbcopyClipboardAdapter()
        self._data_dir = Path(data_dir)
        self._taxonomy_path = taxonomy_path
        self._plugins_dir = plugins_dir

        resolved_saved = (
            saved_uid if saved_uid is not None else storage.load_saved_uid(data_dir=self._data_dir)
        )
        prefilled, source = resolve_uid_precedence(cli_uid, env_uid, resolved_saved)
        self._prefilled_uid: str | None = prefilled
        self._uid: str | None = prefilled
        self._uid_source: UidSource = source

        self._phase: StartupPhase = StartupPhase.WELCOME
        self._connection_status: ConnectionStatus = ConnectionStatus.UNCHECKED
        self._connection_message: str = ""
        self._cache_check: CacheCheck | None = None
        self._steps: list[InitStep] = list(_INITIAL_STEPS)
        self._workspace: Workspace | None = None

    @property
    def phase(self) -> StartupPhase:
        """Return the current startup state machine phase."""
        return self._phase

    @property
    def prefilled_uid(self) -> str | None:
        """Return the prefilled UID from ``--uid`` or ``COLIBRI_UID`` (if any)."""
        return self._prefilled_uid

    @property
    def uid_source(self) -> UidSource:
        """Return where the current UID originated."""
        return self._uid_source

    @property
    def cache_check(self) -> CacheCheck | None:
        """Return the most recent local cache inspection result."""
        return self._cache_check

    @property
    def steps(self) -> tuple[InitStep, ...]:
        """Return the real initialization step checklist."""
        return tuple(self._steps)

    @property
    def workspace(self) -> Workspace | None:
        """Return the initialized workspace once ``initialize()`` succeeds."""
        return self._workspace

    @property
    def has_saved_login(self) -> bool:
        """Return True when a locally remembered UID exists in ``data_dir``."""
        return storage.has_saved_uid(data_dir=self._data_dir)

    @property
    def connection(self) -> ConnectionState:
        """Return a safe, masked connection summary."""
        return ConnectionState(
            status=self._connection_status,
            uid_source=self._uid_source,
            uid_masked=mask_uid(self._uid),
            message=self._connection_message,
            cache_event_count=self._cache_check.event_count if self._cache_check else 0,
            uid_persisted=self.has_saved_login,
        )

    def advance_welcome(self) -> StartupPhase:
        """Transition from ``WELCOME`` to ``UID_INPUT``."""
        if self._phase not in (StartupPhase.START, StartupPhase.WELCOME):
            raise InvalidTransitionError(f"Cannot advance welcome from {self._phase.value}.")
        self._phase = StartupPhase.UID_INPUT
        return self._phase

    def submit_uid(
        self,
        uid: str | None = None,
        *,
        source: UidSource | None = None,
        remember: bool = False,
    ) -> ConnectionState:
        """Validate *uid* against Astro-COLIBRI and transition strictly to the truthful state.

        Never collapses ``UNREACHABLE`` into ``CONNECTED``. When *remember* is True,
        persists the verified UID locally with 0600 permissions; rejected or unverified
        (offline) UIDs are never written to disk.
        """
        if self._phase is StartupPhase.UID_VALIDATING:
            raise InvalidTransitionError("UID validation is already in progress.")

        if self._phase in (StartupPhase.START, StartupPhase.WELCOME):
            self._phase = StartupPhase.UID_INPUT

        candidate = uid if uid is not None else (self._uid or "")
        cleaned = candidate.strip()
        if not cleaned:
            self._connection_message = "Astro-COLIBRI UID cannot be empty."
            raise ValidationError(self._connection_message, field="uid")

        if source is not None:
            resolved_source = source
        elif uid is not None and cleaned != (self._prefilled_uid or ""):
            resolved_source = UidSource.INPUT
        elif self._uid_source is UidSource.NONE:
            resolved_source = UidSource.INPUT
        else:
            resolved_source = self._uid_source

        self._uid = cleaned
        self._uid_source = resolved_source
        self._phase = StartupPhase.UID_VALIDATING

        check = self._client.validate_uid(cleaned)
        safe_msg = redact_uid(check.message, cleaned)

        if check.status is ApiCheckStatus.VERIFIED:
            if remember:
                storage.save_uid(cleaned, data_dir=self._data_dir)
                self._prefilled_uid = cleaned
                if source is None and resolved_source not in (UidSource.CLI_ARG, UidSource.ENV):
                    self._uid_source = UidSource.SAVED_LOCAL
            self._connection_status = ConnectionStatus.CONNECTED
            self._connection_message = safe_msg or "UID verified with Astro-COLIBRI."
            self._phase = StartupPhase.UID_VERIFIED
            return self.connection

        if check.status is ApiCheckStatus.REJECTED:
            self._connection_status = ConnectionStatus.UID_REJECTED
            self._connection_message = safe_msg or "UID rejected by Astro-COLIBRI."
            self._phase = StartupPhase.UID_INPUT
            return self.connection

        # API_UNAVAILABLE -> LOCAL_CACHE_CHECK -> CACHE_AVAILABLE | NO_CACHE
        self._phase = StartupPhase.API_UNAVAILABLE
        self._phase = StartupPhase.LOCAL_CACHE_CHECK
        self._cache_check = inspect_local_cache(self._data_dir)
        remember_note = (
            " Local login was not saved while offline."
            if remember
            else ""
        )
        if self._cache_check.is_usable:
            self._connection_status = ConnectionStatus.OFFLINE_CACHED
            self._connection_message = (
                f"API unreachable; local cache available ({self._cache_check.event_count} events). "
                f"Remote fetch, update, and cone search are unavailable offline.{remember_note}"
            )
            self._phase = StartupPhase.CACHE_AVAILABLE
        else:
            self._connection_status = ConnectionStatus.OFFLINE_NO_CACHE
            detail = f" ({self._cache_check.error})" if self._cache_check.error else ""
            self._connection_message = (
                f"API unreachable and no usable local cache found{detail}. "
                f"Remote operations cannot run until connectivity is restored.{remember_note}"
            )
            self._phase = StartupPhase.NO_CACHE
        return self.connection

    def clear_saved_login(self) -> bool:
        """Delete the locally saved UID file and clear prefilled saved-local state."""
        deleted = storage.clear_saved_uid(data_dir=self._data_dir)
        if self._uid_source is UidSource.SAVED_LOCAL:
            self._prefilled_uid = None
            # Keep an already-entered in-memory UID for this session (one-time login).
            self._uid_source = UidSource.INPUT if self._uid else UidSource.NONE
        return deleted

    def continue_offline(self) -> StartupPhase:
        """Enter offline initialization when local cache is verified usable."""
        if self._phase is not StartupPhase.CACHE_AVAILABLE:
            raise InvalidTransitionError(
                "Offline mode requires a usable local cache (phase must be CACHE_AVAILABLE)."
            )
        self._phase = StartupPhase.INITIALIZING
        return self._phase

    def retry_uid(self) -> StartupPhase:
        """Return to ``UID_INPUT`` so the user can re-enter or re-test a UID."""
        self._phase = StartupPhase.UID_INPUT
        return self._phase

    def initialize(
        self,
        *,
        on_step: Callable[[InitStep], None] | None = None,
        load_plugins: bool = True,
    ) -> Workspace:
        """Execute the 6 real local initialization steps and build ``Workspace``.

        Never triggers a remote ``fetch_latest`` update.
        """
        if self._phase is StartupPhase.UID_VERIFIED:
            self._phase = StartupPhase.INITIALIZING
        elif self._phase is not StartupPhase.INITIALIZING:
            raise InvalidTransitionError(
                f"Cannot initialize workspace from phase '{self._phase.value}'."
            )

        self._steps = list(_INITIAL_STEPS)

        def emit(index: int, status: StepStatus, detail: str = "") -> None:
            current = self._steps[index]
            updated = InitStep(id=current.id, label=current.label, status=status, detail=detail)
            self._steps[index] = updated
            if on_step is not None:
                on_step(updated)

        # Step 1: Resolve connection state
        emit(0, StepStatus.RUNNING)
        if self._connection_status is ConnectionStatus.CONNECTED:
            emit(0, StepStatus.DONE, f"Connected ({self._uid_source.value}, {mask_uid(self._uid)})")
        elif self._connection_status is ConnectionStatus.OFFLINE_CACHED:
            emit(0, StepStatus.WARNING, "Offline mode — using local cache only")
        else:
            emit(0, StepStatus.FAILED, self._connection_message or "Connection state not ready")
            raise InvalidTransitionError("Workspace initialization requires CONNECTED or OFFLINE_CACHED state.")

        # Step 2: Load local event cache
        emit(1, StepStatus.RUNNING)
        cache_info = inspect_local_cache(self._data_dir)
        self._cache_check = cache_info
        if cache_info.exists and not cache_info.readable:
            emit(1, StepStatus.FAILED, f"Failed to read local cache: {cache_info.error}")
            raise RuntimeError(f"Corrupt local cache: {cache_info.error}")
        elif not cache_info.exists:
            emit(1, StepStatus.WARNING, "No local cache yet — run Update Data inside workspace")
        else:
            emit(1, StepStatus.DONE, f"Loaded {cache_info.event_count} cached events")

        # Step 3: Build taxonomy & event counts
        emit(2, StepStatus.RUNNING)
        resolved_filters = self._taxonomy_path or (self._data_dir / "filters.json")
        if not resolved_filters.exists() and DEFAULT_FILTERS_PATH.exists():
            resolved_filters = DEFAULT_FILTERS_PATH
        workspace = Workspace(
            client=self._client,
            clipboard=self._clipboard,
            data_dir=self._data_dir,
            uid=self._uid,
            uid_source=self._uid_source,
            connection_status=self._connection_status,
            connection_message=self._connection_message,
            taxonomy_path=resolved_filters,
            plugins_dir=self._plugins_dir,
        )
        tax_snap = workspace.taxonomy()
        if resolved_filters.exists():
            emit(
                2,
                StepStatus.DONE,
                f"{len(tax_snap.schema.get('types', ()))} types, "
                f"{len(tax_snap.schema.get('observatories', ()))} observatories, "
                f"{len(tax_snap.schema.get('instruments', ()))} instruments",
            )
        else:
            emit(2, StepStatus.WARNING, "filters.json not found; derived taxonomy from cached events")

        # Step 4: Load observer settings & saved filters
        emit(3, StepStatus.RUNNING)
        pref_warnings: list[str] = []
        obs_path = observer.observer_file(self._data_dir)
        if obs_path.exists():
            try:
                observer.load_observer(path=obs_path)
            except Exception as exc:
                pref_warnings.append(f"observer.json unreadable ({exc})")
        sf_path = storage.saved_filters_file(self._data_dir)
        if sf_path.exists():
            try:
                storage.load_saved_filters(data_dir=self._data_dir)
            except Exception as exc:
                pref_warnings.append(f"saved_filters.json unreadable ({exc})")

        snap = workspace.snapshot()
        if pref_warnings:
            emit(3, StepStatus.WARNING, "; ".join(pref_warnings))
        else:
            obs_label = snap.observer.name or "configured" if snap.observer else "not set"
            emit(
                3,
                StepStatus.DONE,
                f"Observer: {obs_label}; {len(snap.saved_filters)} saved filter(s)",
            )

        # Step 5: Initialize plugin lifecycle
        emit(4, StepStatus.RUNNING)
        if load_plugins:
            loaded_plugins, plugin_warnings = workspace.init_plugins()
            if plugin_warnings:
                emit(4, StepStatus.WARNING, "; ".join(plugin_warnings))
            else:
                emit(4, StepStatus.DONE, f"{len(loaded_plugins)} plugin(s) initialized")
        else:
            emit(4, StepStatus.DONE, "Skipped")

        # Step 6: Prepare workspace
        emit(5, StepStatus.RUNNING)
        workspace.record(
            "transition",
            f"startup -> ready ({self._connection_status.value})",
            mode="startup",
            details=f"{snap.counts.events} cached events",
        )
        emit(5, StepStatus.DONE, "Workspace ready")

        self._workspace = workspace
        self._phase = StartupPhase.MODE_SELECT
        return workspace

    def select_mode(self, mode: Literal["cli", "tui"]) -> StartupPhase:
        """Record the chosen workspace mode (``cli`` or ``tui``)."""
        if self._workspace is None:
            raise InvalidTransitionError("Workspace must be initialized before selecting mode.")
        self._phase = StartupPhase.TUI_MODE if mode == "tui" else StartupPhase.CLI_MODE
        self._workspace.record("transition", f"mode_select -> {mode}", mode="startup")
        return self._phase

    def cancel(self) -> StartupPhase:
        """Mark the startup flow as cancelled/exited."""
        self._phase = StartupPhase.EXITED
        return self._phase

    def handoff(self) -> SessionHandoff:
        """Create a ``SessionHandoff`` for process or mode transitions."""
        return SessionHandoff(
            uid=self._uid,
            uid_source=self._uid_source,
            connection_status=self._connection_status,
            data_dir=self._data_dir,
            connection_message=self._connection_message,
        )

    @classmethod
    def from_handoff(
        cls,
        handoff: SessionHandoff,
        *,
        client: ColibriClientPort | None = None,
        clipboard: ClipboardPort | None = None,
        events_path: Path | None = None,
        load_plugins: bool = True,
    ) -> Workspace:
        """Reconstruct a ``Workspace`` inside a subprocess (e.g. ``tui_runner.py``)."""
        initial_events: list[Event] | None = None
        if events_path is not None and events_path.exists():
            raw = json.loads(events_path.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                initial_events = normalize_events(raw)

        ws = Workspace(
            client=client,
            clipboard=clipboard,
            data_dir=handoff.data_dir,
            uid=handoff.uid,
            uid_source=handoff.uid_source,
            connection_status=handoff.connection_status,
            connection_message=handoff.connection_message,
            initial_events=initial_events,
        )
        if load_plugins:
            ws.init_plugins()
        return ws

    @classmethod
    def quick_open(
        cls,
        *,
        uid: str | None = None,
        env_uid: str | None = None,
        validate: bool = True,
        allow_offline: bool = True,
        load_plugins: bool = True,
        data_dir: Path = DATA_DIR,
        client: ColibriClientPort | None = None,
        clipboard: ClipboardPort | None = None,
    ) -> Workspace:
        """Helper for direct launches (``--mode``, ``acolibri tui``, one-shot commands)."""
        resolved_env_uid = os.getenv("COLIBRI_UID") if env_uid is None else env_uid
        if not validate:
            resolved_saved = storage.load_saved_uid(data_dir=data_dir)
            resolved_uid, source = resolve_uid_precedence(uid, resolved_env_uid, resolved_saved)
            ws = Workspace(
                client=client,
                clipboard=clipboard,
                data_dir=data_dir,
                uid=resolved_uid,
                uid_source=source,
                connection_status=ConnectionStatus.UNCHECKED,
            )
            if load_plugins:
                ws.init_plugins()
            return ws

        session = cls(
            client=client,
            clipboard=clipboard,
            data_dir=data_dir,
            cli_uid=uid,
            env_uid=resolved_env_uid,
        )
        session.advance_welcome()
        conn = session.submit_uid()
        if conn.status is ConnectionStatus.OFFLINE_CACHED and allow_offline:
            session.continue_offline()
        elif conn.status is not ConnectionStatus.CONNECTED:
            raise InvalidTransitionError(conn.message)
        return session.initialize(load_plugins=load_plugins)
