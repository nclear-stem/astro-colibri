"""Core deep Workspace module shared equally by CLI, REPL, and Textual TUI.

Provides immutable snapshots, thread-safe reactive subscriptions, paginated
event browsing without hidden truncation caps, 100%-fidelity Event Detail
projection, canonical analytics & taxonomy, composable AND/OR/NOT filter
pipelines, scientific search, data export/save, observer CRUD with validation,
cooperative background updates, and UID-scrubbed session history.
"""

from __future__ import annotations

import math
import threading
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from types import MappingProxyType
from typing import Any, Literal

from . import __version__, export, observer, storage
from ._analytics import (
    AnalyticsSnapshot,
    ClassificationNode,
    DistributionRow,
    SkyCoverage,
    build_classification_tree,
    compute_analytics,
)
from ._detail import EventDetail, FieldGroup, build_event_detail
from ._filter_codec import (
    FieldRule,
    FilterSpec,
    compile_filter_spec,
    decode_filter_spec,
    encode_filter_spec,
)
from ._paths import DATA_DIR
from ._redact import mask_uid, redact_uid
from ._tasks import BackgroundTaskRunner, TaskSnapshot, TaskState, UpdateParams
from .models import Event, normalize_events
from .observer import ObserverLocation
from .plugin import PluginManager
from .ports import (
    ApiCheckStatus,
    ClipboardPort,
    ClipboardResult,
    ColibriClientPort,
    ConnectionStatus,
    HttpColibriAdapter,
    PbcopyClipboardAdapter,
    SessionHandoff,
    UidSource,
)
from .taxonomy import FILTERS as DEFAULT_FILTERS_PATH
from .taxonomy import Taxonomy
from .util import find_event as _find_event

SortField = Literal["time", "name", "type", "observatory", "instrument"]
ExportFormat = Literal["json", "xml"]
LogKind = Literal["command", "action", "error", "transition"]


class WorkspaceError(Exception):
    """Base error raised across the StartupSession / Workspace seam."""


class ValidationError(WorkspaceError):
    """Raised when caller input violates domain constraints prior to I/O."""

    def __init__(self, message: str, *, field: str | None = None) -> None:
        super().__init__(message)
        self.field = field


class InvalidTransitionError(WorkspaceError):
    """Raised on illegal state transitions in the startup state machine."""


class OfflineOperationError(WorkspaceError):
    """Raised when a remote operation is attempted offline or without a valid UID."""


class OverwriteRequiredError(WorkspaceError):
    """Raised when exporting to an existing file with ``overwrite=False``."""

    def __init__(self, path: Path) -> None:
        super().__init__(f"Target file already exists: {path}")
        self.path = path


class TaskConflictError(WorkspaceError):
    """Raised when starting a background update while another is already running."""


@dataclass(frozen=True)
class ConnectionState:
    """Truthful connection summary safe for display (never holds raw UID)."""

    status: ConnectionStatus
    uid_source: UidSource
    uid_masked: str
    message: str
    cache_event_count: int = 0
    uid_persisted: bool = False

    @property
    def remote_available(self) -> bool:
        """Return True only when the Astro-COLIBRI HTTP API verified the UID."""
        return self.status is ConnectionStatus.CONNECTED

    @property
    def can_enter_workspace(self) -> bool:
        """Return True when the user can enter the local or online workspace."""
        return self.status in (
            ConnectionStatus.CONNECTED,
            ConnectionStatus.OFFLINE_CACHED,
            ConnectionStatus.UNCHECKED,
        )


@dataclass(frozen=True)
class WorkspaceCounts:
    """High-level entity counts displayed on the status bar and Dashboard."""

    events: int
    types: int
    observatories: int
    instruments: int


@dataclass(frozen=True)
class WorkspaceSnapshot:
    """Thread-safe immutable point-in-time view of workspace state."""

    version: str
    connection: ConnectionState
    cache_ready: bool
    cache_updated_utc: datetime | None
    counts: WorkspaceCounts
    observer: ObserverLocation | None
    saved_filters: Mapping[str, FilterSpec]
    task: TaskSnapshot | None
    recent_events: tuple[Event, ...]
    plugins: tuple[str, ...]
    data_dir: Path
    clipboard_available: bool


@dataclass(frozen=True)
class EventPage:
    """Paginated slice of filtered and sorted events (never capped at 50 or 200)."""

    items: tuple[Event, ...]
    page: int
    page_size: int
    total_items: int
    total_cached: int
    total_pages: int
    start_index: int
    end_index: int
    has_prev: bool
    has_next: bool
    filter_summary: str


@dataclass(frozen=True)
class TaxonomySnapshot:
    """Combined schema categories, event counts, and classification tree."""

    schema: Mapping[str, tuple[str, ...]]
    counts: Mapping[str, Mapping[str, int]]
    tree: ClassificationNode


@dataclass(frozen=True)
class ConeSearchParams:
    """Validated parameters for a sky cone search."""

    ra: float
    dec: float
    radius: float
    days: int = 365


@dataclass(frozen=True)
class UpdateResult:
    """Outcome of a synchronous cache update."""

    count: int
    saved_at_utc: datetime
    events: tuple[Event, ...]


@dataclass(frozen=True)
class ConeSearchResult:
    """Outcome of a sky cone search."""

    params: ConeSearchParams
    events: tuple[Event, ...]
    cache_updated: bool


@dataclass(frozen=True)
class ExportResult:
    """Outcome of an export or timestamped save operation."""

    count: int
    fmt: ExportFormat
    output: Path | None
    content: str


@dataclass(frozen=True)
class SessionEntry:
    """Single structured session log entry matching existing ``storage.py`` schema."""

    timestamp: str
    type: LogKind
    mode: str
    command: str
    details: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Serialize to the exact dict schema persisted by ``storage.save_session_log``."""
        return {
            "timestamp": self.timestamp,
            "type": self.type,
            "mode": self.mode,
            "command": self.command,
            "details": self.details,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> SessionEntry:
        """Construct a ``SessionEntry`` from a persisted JSON dict."""
        raw_type = str(data.get("type", "command"))
        kind: LogKind = (
            raw_type if raw_type in ("command", "action", "error", "transition") else "command"
        )
        return cls(
            timestamp=str(data.get("timestamp", "")),
            type=kind,
            mode=str(data.get("mode", "")),
            command=str(data.get("command", "")),
            details=str(data.get("details", "") or ""),
        )


@dataclass(frozen=True)
class HistorySnapshot:
    """Session log snapshot for either the active session or a saved log file."""

    source: Path | None
    entries: tuple[SessionEntry, ...]
    saved_logs: tuple[Path, ...]


def _validate_finite(value: float, name: str, lo: float | None = None, hi: float | None = None) -> float:
    """Validate that *value* is a finite number within optional inclusive bounds."""
    if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value):
        raise ValidationError(f"{name} must be a finite number.", field=name.lower())
    fval = float(value)
    if lo is not None and fval < lo:
        raise ValidationError(f"{name} must be >= {lo}.", field=name.lower())
    if hi is not None and fval > hi:
        raise ValidationError(f"{name} must be <= {hi}.", field=name.lower())
    return fval


def _validate_update_params(params: UpdateParams) -> UpdateParams:
    """Validate lookback window and optional filter parameters for event updates."""
    if not isinstance(params.days, int) or isinstance(params.days, bool) or params.days < 1:
        raise ValidationError("Days must be a positive integer (>= 1).", field="days")
    return UpdateParams(
        days=params.days,
        event_type=params.event_type.strip() if params.event_type and params.event_type.strip() else None,
        observatory=params.observatory.strip() if params.observatory and params.observatory.strip() else None,
        instrument=params.instrument.strip() if params.instrument and params.instrument.strip() else None,
    )


def _validate_cone_params(params: ConeSearchParams) -> ConeSearchParams:
    """Validate sky coordinates, search radius, and days window."""
    ra = _validate_finite(params.ra, "RA", 0.0, 360.0)
    dec = _validate_finite(params.dec, "Dec", -90.0, 90.0)
    radius = _validate_finite(params.radius, "Radius", None, 180.0)
    if radius <= 0.0:
        raise ValidationError("Radius must be greater than 0 degrees.", field="radius")
    if not isinstance(params.days, int) or isinstance(params.days, bool) or params.days < 1:
        raise ValidationError("Days must be a positive integer (>= 1).", field="days")
    return ConeSearchParams(ra=ra, dec=dec, radius=radius, days=params.days)


def _validate_observer_params(
    latitude: float,
    longitude: float,
    elevation: float,
    name: str,
) -> ObserverLocation:
    """Validate observer geographic coordinates and elevation."""
    lat = _validate_finite(latitude, "Latitude", -90.0, 90.0)
    lon = _validate_finite(longitude, "Longitude", -180.0, 180.0)
    elev = _validate_finite(elevation, "Elevation", -500.0, 10000.0)
    return ObserverLocation(latitude=lat, longitude=lon, elevation=elev, name=name.strip())


def _sort_key(event: Event, sort_by: SortField) -> str:
    """Return a normalized case-insensitive sort key for supported Event columns."""
    if sort_by == "name":
        return event.name.lower()
    if sort_by == "type":
        return event.event_type.lower()
    if sort_by == "observatory":
        return event.observatory.lower()
    if sort_by == "instrument":
        return event.instrument.lower()
    return event.time


def _matches_search(event: Event, needle: str) -> bool:
    """Return True if *needle* (already lowercased) matches key event identifiers."""
    candidates = (
        event.name,
        str(event.get("source_name") or ""),
        str(event.get("identifier") or ""),
        str(event.get("archive_id") or ""),
        str(event.get("astro_colibri_id") or ""),
        event.event_type,
        event.observatory,
        event.instrument,
    )
    return any(needle in value.lower() for value in candidates if value)


class Workspace:
    """Deep application module shared by CLI, REPL, TUI, and automated tests."""

    def __init__(
        self,
        *,
        client: ColibriClientPort | None = None,
        clipboard: ClipboardPort | None = None,
        data_dir: Path = DATA_DIR,
        uid: str | None = None,
        uid_source: UidSource = UidSource.NONE,
        connection_status: ConnectionStatus = ConnectionStatus.UNCHECKED,
        connection_message: str = "",
        taxonomy_path: Path | None = None,
        plugins_dir: Path | None = None,
        initial_events: list[Event] | None = None,
    ) -> None:
        """Create a workspace bound to *data_dir* and injected external ports."""
        self._lock = threading.RLock()
        self._client: ColibriClientPort = client or HttpColibriAdapter()
        self._clipboard: ClipboardPort = clipboard or PbcopyClipboardAdapter()
        self._data_dir = Path(data_dir)
        self._uid: str | None = uid.strip() if uid and uid.strip() else None
        self._uid_source: UidSource = uid_source
        self._connection_status: ConnectionStatus = connection_status
        self._connection_message: str = connection_message
        self._plugins_dir = plugins_dir

        resolved_filters = taxonomy_path or (self._data_dir / "filters.json")
        if not resolved_filters.exists() and DEFAULT_FILTERS_PATH.exists():
            resolved_filters = DEFAULT_FILTERS_PATH
        self._taxonomy_path = resolved_filters
        self._taxonomy = Taxonomy(path=self._taxonomy_path)

        self._events: list[Event] = []
        self._cache_ready: bool = False
        self._cache_updated_utc: datetime | None = None
        self._cache_revision: int = 0
        self._cached_analytics: tuple[int, AnalyticsSnapshot] | None = None
        self._cached_taxonomy: tuple[int, TaxonomySnapshot] | None = None

        self._observer: ObserverLocation | None = None
        self._saved_filters: dict[str, FilterSpec] = {}
        self._recent_events: list[Event] = []
        self._session_entries: list[SessionEntry] = []
        self._plugin_manager = PluginManager()
        self._loaded_plugin_names: list[str] = []
        self._tasks = BackgroundTaskRunner()
        self._listeners: list[Callable[[WorkspaceSnapshot], None]] = []

        if initial_events is not None:
            self._events = list(initial_events)
            self._cache_ready = len(self._events) > 0
            self._cache_revision += 1
        else:
            self._load_cache_locked()
        self._load_preferences_locked()

    # ── Private loading & notification helpers ────────────────────────────────

    def _load_cache_locked(self) -> None:
        """Reload normalized events and mtime metadata from ``cache.json``."""
        cpath = storage.cache_file(self._data_dir)
        if cpath.exists():
            raw = storage.load(data_dir=self._data_dir)
            if not isinstance(raw, list):
                raise WorkspaceError("Local cache file does not contain a JSON list of events.")
            self._events = normalize_events(raw)
            self._cache_ready = True
            self._cache_updated_utc = datetime.fromtimestamp(cpath.stat().st_mtime, tz=timezone.utc)
        else:
            self._events = []
            self._cache_ready = False
            self._cache_updated_utc = None
        self._cache_revision += 1
        self._cached_analytics = None
        self._cached_taxonomy = None

    def _load_preferences_locked(self) -> None:
        """Reload observer settings and saved filter pipelines from ``data_dir``."""
        obs_path = observer.observer_file(self._data_dir)
        try:
            self._observer = observer.load_observer(path=obs_path)
        except Exception:
            self._observer = None

        try:
            raw_filters = storage.load_saved_filters(data_dir=self._data_dir)
            self._saved_filters = {
                str(name): decode_filter_spec(spec)
                for name, spec in raw_filters.items()
                if isinstance(spec, dict)
            }
        except Exception:
            self._saved_filters = {}

    def _notify(self) -> None:
        """Broadcast a fresh immutable snapshot to all registered subscribers."""
        snap = self.snapshot()
        with self._lock:
            listeners = list(self._listeners)
        for listener in listeners:
            try:
                listener(snap)
            except Exception:
                continue

    def _redact(self, text: str) -> str:
        """Mask the active UID inside *text*."""
        return redact_uid(text, self._uid)

    def _require_remote(self, uid_override: str | None = None) -> str:
        """Ensure remote calls are permitted and return the effective UID."""
        with self._lock:
            if uid_override and uid_override.strip():
                return uid_override.strip()
            if self._connection_status in (
                ConnectionStatus.OFFLINE_CACHED,
                ConnectionStatus.OFFLINE_NO_CACHE,
            ):
                raise OfflineOperationError(
                    "Astro-COLIBRI API is currently offline. Reconnect with a valid UID to perform remote operations."
                )
            if self._connection_status is ConnectionStatus.UID_REJECTED:
                raise OfflineOperationError(
                    "Current Astro-COLIBRI UID was rejected. Provide a valid UID before running remote operations."
                )
            if not self._uid:
                raise OfflineOperationError(
                    "Astro-COLIBRI UID is not configured. Provide a UID to perform remote operations."
                )
            return self._uid

    # ── State, Reactivity & Lifecycle ─────────────────────────────────────────

    def snapshot(self) -> WorkspaceSnapshot:
        """Return a thread-safe immutable snapshot of current workspace state."""
        with self._lock:
            types = {e.event_type for e in self._events}
            obs = {e.observatory or "unknown" for e in self._events} if self._events else set()
            insts = {e.instrument or "unknown" for e in self._events} if self._events else set()
            conn = ConnectionState(
                status=self._connection_status,
                uid_source=self._uid_source,
                uid_masked=mask_uid(self._uid),
                message=self._connection_message,
                cache_event_count=len(self._events),
                uid_persisted=storage.has_saved_uid(self._data_dir),
            )
            return WorkspaceSnapshot(
                version=__version__,
                connection=conn,
                cache_ready=self._cache_ready,
                cache_updated_utc=self._cache_updated_utc,
                counts=WorkspaceCounts(
                    events=len(self._events),
                    types=len(types),
                    observatories=len(obs),
                    instruments=len(insts),
                ),
                observer=self._observer,
                saved_filters=MappingProxyType(dict(self._saved_filters)),
                task=self._tasks.snapshot(),
                recent_events=tuple(self._recent_events),
                plugins=tuple(self._loaded_plugin_names),
                data_dir=self._data_dir,
                clipboard_available=self._clipboard.available,
            )

    def subscribe(self, listener: Callable[[WorkspaceSnapshot], None]) -> Callable[[], None]:
        """Register a snapshot listener and return an unsubscribe callback."""
        with self._lock:
            self._listeners.append(listener)

        def _unsubscribe() -> None:
            with self._lock:
                if listener in self._listeners:
                    self._listeners.remove(listener)

        return _unsubscribe

    def handoff(self) -> SessionHandoff:
        """Return a ``SessionHandoff`` suitable for passing to CLI REPL or TUI subprocess."""
        with self._lock:
            return SessionHandoff(
                uid=self._uid,
                uid_source=self._uid_source,
                connection_status=self._connection_status,
                data_dir=self._data_dir,
                connection_message=self._connection_message,
            )

    @property
    def plugins(self) -> PluginManager:
        """Expose the initialized ``PluginManager`` for lifecycle hook reuse."""
        return self._plugin_manager

    def reload_cache(self) -> WorkspaceSnapshot:
        """Reload cached events and local preferences from disk and broadcast updates."""
        with self._lock:
            self._load_cache_locked()
            self._load_preferences_locked()
        self._notify()
        return self.snapshot()

    def reconnect(
        self,
        uid: str | None = None,
        *,
        source: UidSource | None = None,
        remember: bool = False,
    ) -> ConnectionState:
        """Re-validate the active or newly supplied UID against the Astro-COLIBRI API.

        When *remember* is True and the API verifies the UID, persist it locally
        with owner-only (0600) permissions for future launches.
        """
        candidate = (uid if uid is not None else self._uid) or ""
        cleaned = candidate.strip()
        if not cleaned:
            raise ValidationError("Please enter a non-empty Astro-COLIBRI UID.", field="uid")

        check = self._client.validate_uid(cleaned)
        saved_local = False
        if check.status is ApiCheckStatus.VERIFIED and remember:
            storage.save_uid(cleaned, data_dir=self._data_dir)
            saved_local = True

        with self._lock:
            self._uid = cleaned
            if source is not None:
                self._uid_source = source
            elif saved_local:
                self._uid_source = UidSource.SAVED_LOCAL
            elif uid is not None:
                self._uid_source = UidSource.INPUT

            if check.status is ApiCheckStatus.VERIFIED:
                self._connection_status = ConnectionStatus.CONNECTED
                self._connection_message = check.message
            elif check.status is ApiCheckStatus.REJECTED:
                self._connection_status = ConnectionStatus.UID_REJECTED
                self._connection_message = self._redact(check.message)
            else:
                has_cache = self._cache_ready and len(self._events) > 0
                self._connection_status = (
                    ConnectionStatus.OFFLINE_CACHED if has_cache else ConnectionStatus.OFFLINE_NO_CACHE
                )
                self._connection_message = self._redact(check.message)

        detail = self._connection_message
        if saved_local:
            detail = f"{detail} (saved on this machine)" if detail else "Saved on this machine"
        self.record(
            "action",
            f"reconnect ({self._connection_status.value})",
            mode="settings",
            details=detail,
        )
        self._notify()
        return self.snapshot().connection

    def clear_saved_login(self) -> bool:
        """Remove any locally remembered Astro-COLIBRI login credential on this machine."""
        deleted = storage.clear_saved_uid(data_dir=self._data_dir)
        if deleted:
            self.record(
                "action",
                "auth logout",
                mode="settings",
                details="Cleared saved local login credential",
            )
            self._notify()
        return deleted

    # ── Event Browsing & 100%-Fidelity Detail ─────────────────────────────────

    def query_events(
        self,
        spec: FilterSpec | None = None,
        *,
        search: str = "",
        sort_by: SortField = "time",
        descending: bool = True,
        page: int = 1,
        page_size: int | None = 50,
    ) -> EventPage:
        """Filter, search, sort, and paginate cached events with zero hidden 50/200 limits."""
        with self._lock:
            all_events = list(self._events)

        total_cached = len(all_events)
        active_spec = spec if spec is not None else FilterSpec.empty()
        compiled = compile_filter_spec(active_spec)
        matched = [e for e in all_events if compiled(e)] if compiled is not None else all_events

        needle = search.strip().lower()
        if needle:
            matched = [e for e in matched if _matches_search(e, needle)]

        matched.sort(key=lambda e: _sort_key(e, sort_by), reverse=descending)

        total_items = len(matched)
        if page_size is None or page_size <= 0:
            items = tuple(matched)
            return EventPage(
                items=items,
                page=1,
                page_size=0,
                total_items=total_items,
                total_cached=total_cached,
                total_pages=1,
                start_index=1 if total_items else 0,
                end_index=total_items,
                has_prev=False,
                has_next=False,
                filter_summary=active_spec.summary(),
            )

        total_pages = max(1, math.ceil(total_items / page_size))
        clamped_page = max(1, min(page, total_pages))
        start = (clamped_page - 1) * page_size
        end = min(start + page_size, total_items)
        slice_items = tuple(matched[start:end])

        return EventPage(
            items=slice_items,
            page=clamped_page,
            page_size=page_size,
            total_items=total_items,
            total_cached=total_cached,
            total_pages=total_pages,
            start_index=(start + 1) if slice_items else 0,
            end_index=end if slice_items else 0,
            has_prev=clamped_page > 1,
            has_next=clamped_page < total_pages,
            filter_summary=active_spec.summary(),
        )

    def find_event(self, identifier: str) -> Event | None:
        """Find a cached event by name, identifier, archive_id, or astro_colibri_id."""
        with self._lock:
            return _find_event(self._events, identifier)

    def inspect_event(self, event: Event) -> EventDetail:
        """Build the canonical ``EventDetail`` and record *event* in recent views."""
        detail = build_event_detail(event)
        with self._lock:
            self._recent_events = [e for e in self._recent_events if e.name != event.name]
            self._recent_events.insert(0, event)
            self._recent_events = self._recent_events[:10]
        self._notify()
        return detail

    def copy_to_clipboard(self, text: str) -> ClipboardResult:
        """Copy *text* through the injected ``ClipboardPort``."""
        return self._clipboard.copy(text)

    # ── Taxonomy & Analytics (Canonical Math) ─────────────────────────────────

    def taxonomy(self) -> TaxonomySnapshot:
        """Return schema categories, counts, and classification tree (memoized per cache revision)."""
        with self._lock:
            if self._cached_taxonomy and self._cached_taxonomy[0] == self._cache_revision:
                return self._cached_taxonomy[1]
            events = list(self._events)
            revision = self._cache_revision

        raw_schema = self._taxonomy.get_schema(events)
        raw_counts = self._taxonomy.get_schema_with_counts(events)
        known_types = self._taxonomy.get_types()
        tree = build_classification_tree(events, known_types=known_types)

        snap = TaxonomySnapshot(
            schema=MappingProxyType({k: tuple(v) for k, v in raw_schema.items()}),
            counts=MappingProxyType({k: MappingProxyType(dict(v)) for k, v in raw_counts.items()}),
            tree=tree,
        )
        with self._lock:
            if self._cache_revision == revision:
                self._cached_taxonomy = (revision, snap)
        return snap

    def analytics(self) -> AnalyticsSnapshot:
        """Return canonical event statistics matching CLI ``render_advanced_stats``."""
        with self._lock:
            if self._cached_analytics and self._cached_analytics[0] == self._cache_revision:
                return self._cached_analytics[1]
            events = list(self._events)
            revision = self._cache_revision

        report = compute_analytics(events)
        with self._lock:
            if self._cache_revision == revision:
                self._cached_analytics = (revision, report)
        return report

    # ── Remote Operations & Background Tasks ──────────────────────────────────

    def update_events(
        self,
        params: UpdateParams | None = None,
        *,
        uid_override: str | None = None,
    ) -> UpdateResult:
        """Synchronously fetch latest events, persist to ``cache.json``, and refresh state."""
        validated = _validate_update_params(params or UpdateParams())
        uid = self._require_remote(uid_override=uid_override)
        try:
            raw_events = self._client.fetch_latest(
                days=validated.days,
                event_type=validated.event_type,
                observatory=validated.observatory,
                instrument=validated.instrument,
                uid=uid,
            )
        except Exception as exc:
            safe = self._redact(str(exc))
            self.record("error", "update_events", mode="data", details=safe)
            raise WorkspaceError(f"Update failed: {safe}") from exc

        storage.save(raw_events, data_dir=self._data_dir)
        saved_at = datetime.now(timezone.utc)
        with self._lock:
            self._load_cache_locked()
            normalized = tuple(self._events)
        self.record(
            "action",
            f"update --days {validated.days}",
            mode="data",
            details=f"Saved {len(raw_events)} events",
        )
        self._notify()
        return UpdateResult(count=len(raw_events), saved_at_utc=saved_at, events=normalized)

    def cone_search(self, params: ConeSearchParams) -> ConeSearchResult:
        """Execute a cone search; update local cache iff non-empty (matching existing CLI rule)."""
        validated = _validate_cone_params(params)
        uid = self._require_remote()
        try:
            raw_results = self._client.cone_search(
                ra=validated.ra,
                dec=validated.dec,
                radius=validated.radius,
                days=validated.days,
                uid=uid,
            )
        except Exception as exc:
            safe = self._redact(str(exc))
            self.record("error", "cone_search", mode="search", details=safe)
            raise WorkspaceError(f"Cone search failed: {safe}") from exc

        events = tuple(normalize_events(raw_results))
        cache_updated = False
        if raw_results:
            storage.save(raw_results, data_dir=self._data_dir)
            with self._lock:
                self._load_cache_locked()
            cache_updated = True

        self.record(
            "action",
            f"cone-search ra={validated.ra} dec={validated.dec} r={validated.radius} d={validated.days}",
            mode="search",
            details=f"{len(events)} results",
        )
        if cache_updated:
            self._notify()
        return ConeSearchResult(params=validated, events=events, cache_updated=cache_updated)

    def start_background_update(self, params: UpdateParams | None = None) -> TaskSnapshot:
        """Launch a non-blocking async cache update via the cooperative background runner."""
        validated = _validate_update_params(params or UpdateParams())
        uid = self._require_remote()
        if self._tasks.is_running():
            raise TaskConflictError("A background update task is already running.")

        def _on_success(raw_events: list[dict[str, Any]]) -> None:
            storage.save(raw_events, data_dir=self._data_dir)
            with self._lock:
                self._load_cache_locked()
            self.record(
                "action",
                f"bg update --days {validated.days}",
                mode="tasks",
                details=f"Saved {len(raw_events)} events",
            )

        def _on_error(safe_msg: str) -> None:
            self.record("error", "bg update", mode="tasks", details=safe_msg)

        def _on_change(_snap: TaskSnapshot) -> None:
            self._notify()

        try:
            snap = self._tasks.start(
                client=self._client,
                uid=uid,
                params=validated,
                on_success=_on_success,
                on_change=_on_change,
                on_error=_on_error,
                redact=self._redact,
            )
        except RuntimeError as exc:
            raise TaskConflictError(str(exc)) from exc

        self.record(
            "action",
            f"bg start --days {validated.days}",
            mode="tasks",
            details="Background update started",
        )
        return snap

    def cancel_background_update(self) -> TaskSnapshot | None:
        """Request cooperative post-fetch cancellation of the active background task."""
        updated = self._tasks.request_cancel(lambda _snap: self._notify())
        if updated is not None and updated.cancel_requested:
            self.record(
                "action",
                "bg cancel",
                mode="tasks",
                details="Cooperative cancellation requested (fetched result will be discarded)",
            )
        return updated

    def wait_for_task(self, timeout: float | None = None) -> TaskSnapshot | None:
        """Wait for the active background task to finish (deterministic synchronization helper)."""
        return self._tasks.wait(timeout=timeout)

    # ── Export, Save, Saved Filters, Observer, Session History ────────────────

    def export_events(
        self,
        events: Sequence[Event],
        *,
        fmt: ExportFormat = "json",
        output: Path | Literal["auto"] | None = None,
        overwrite: bool = False,
    ) -> ExportResult:
        """Export *events* to JSON or XML string, explicit path, or timestamped data-dir file."""
        if fmt not in ("json", "xml"):
            raise ValidationError("Export format must be 'json' or 'xml'.", field="fmt")
        event_list = list(events)
        if not event_list:
            raise ValidationError("No events selected to export.", field="events")

        target_path: Path | None
        if output == "auto":
            self._data_dir.mkdir(parents=True, exist_ok=True)
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            target_path = self._data_dir / f"export_{ts}.{fmt}"
        elif isinstance(output, Path):
            target_path = output
            if target_path.exists() and not overwrite:
                raise OverwriteRequiredError(target_path)
            target_path.parent.mkdir(parents=True, exist_ok=True)
        else:
            target_path = None

        content = export.export_events(event_list, fmt=fmt, output=target_path)
        self.record(
            "action",
            f"export ({fmt})",
            mode="data",
            details=f"{len(event_list)} events" + (f" -> {target_path}" if target_path else ""),
        )
        return ExportResult(count=len(event_list), fmt=fmt, output=target_path, content=content)

    def save_filter(self, name: str, spec: FilterSpec, *, overwrite: bool = True) -> WorkspaceSnapshot:
        """Persist a named filter pipeline to ``saved_filters.json``."""
        cleaned = name.strip()
        if not cleaned:
            raise ValidationError("Filter name must not be empty.", field="name")
        if spec.is_empty:
            raise ValidationError("Cannot save an empty filter specification.", field="spec")

        with self._lock:
            if not overwrite and cleaned in self._saved_filters:
                raise ValidationError(f"Filter '{cleaned}' already exists.", field="name")
            encoded = encode_filter_spec(spec)
            storage.save_filter(cleaned, encoded, data_dir=self._data_dir)
            self._saved_filters[cleaned] = spec

        self.record("action", f"filter save {cleaned}", mode="filters", details=spec.summary())
        self._notify()
        return self.snapshot()

    def delete_filter(self, name: str) -> bool:
        """Delete a saved filter pipeline by name."""
        deleted = storage.delete_saved_filter(name, data_dir=self._data_dir)
        if deleted:
            with self._lock:
                self._saved_filters.pop(name, None)
            self.record("action", f"filter delete {name}", mode="filters")
            self._notify()
        return deleted

    def set_observer(
        self,
        *,
        latitude: float,
        longitude: float,
        elevation: float = 0.0,
        name: str = "",
    ) -> ObserverLocation:
        """Validate and persist the observer geographical location."""
        loc = _validate_observer_params(latitude, longitude, elevation, name)
        observer.save_observer(loc, path=observer.observer_file(self._data_dir))
        with self._lock:
            self._observer = loc
        self.record(
            "action",
            "observer set",
            mode="observer",
            details=f"lat={loc.latitude}, lon={loc.longitude}, elev={loc.elevation}m",
        )
        self._notify()
        return loc

    def clear_observer(self) -> None:
        """Delete the saved observer configuration."""
        observer.clear_observer(path=observer.observer_file(self._data_dir))
        with self._lock:
            self._observer = None
        self.record("action", "observer clear", mode="observer")
        self._notify()

    def record(
        self,
        kind: LogKind,
        command: str,
        *,
        mode: str = "tui",
        details: str = "",
    ) -> SessionEntry:
        """Append a UID-scrubbed entry to the live session log."""
        entry = SessionEntry(
            timestamp=datetime.now().isoformat(timespec="seconds"),
            type=kind,
            mode=mode,
            command=self._redact(command),
            details=self._redact(details),
        )
        with self._lock:
            self._session_entries.append(entry)
        return entry

    def history(
        self,
        path: Path | None = None,
        *,
        errors_only: bool = False,
        limit: int | None = None,
    ) -> HistorySnapshot:
        """Return entries from either the current session or a saved log file."""
        saved_logs = tuple(storage.list_session_logs(data_dir=self._data_dir))
        if path is not None:
            raw_entries = storage.load_session_log(path)
            entries = [SessionEntry.from_dict(item) for item in raw_entries if isinstance(item, dict)]
        else:
            with self._lock:
                entries = list(self._session_entries)

        if errors_only:
            entries = [e for e in entries if e.type == "error"]
        if limit is not None and limit > 0:
            entries = entries[-limit:]

        return HistorySnapshot(source=path, entries=tuple(entries), saved_logs=saved_logs)

    def save_session_log(self) -> Path:
        """Persist the current session log entries as ``session_<ts>.json`` and ``.log``."""
        with self._lock:
            payload = [entry.to_dict() for entry in self._session_entries]
        return storage.save_session_log(payload, data_dir=self._data_dir)

    # ── Plugin Lifecycle ──────────────────────────────────────────────────────

    def init_plugins(self, host: Any | None = None) -> tuple[list[str], list[str]]:
        """Discover and initialize plugins safely; returns ``(loaded_names, warnings)``."""
        warnings: list[str] = []
        loaded: list[str] = []
        discovered = self._plugin_manager.discover_plugins(path=self._plugins_dir)
        for plugin in discovered:
            name = plugin.name or plugin.__class__.__name__
            try:
                self._plugin_manager.init_plugin(plugin, host or self)
                loaded.append(name)
            except Exception as exc:
                warnings.append(f"Plugin '{name}' failed to load: {exc}")
        try:
            self._plugin_manager.run_hooks("on_startup", host or self)
        except Exception as exc:
            warnings.append(f"Plugin on_startup hook warning: {exc}")
        with self._lock:
            self._loaded_plugin_names = loaded
        return loaded, warnings


__all__ = [
    "AnalyticsSnapshot",
    "ClassificationNode",
    "ClipboardResult",
    "ConeSearchParams",
    "ConeSearchResult",
    "ConnectionState",
    "ConnectionStatus",
    "DistributionRow",
    "EventDetail",
    "EventPage",
    "ExportFormat",
    "ExportResult",
    "FieldGroup",
    "FieldRule",
    "FilterSpec",
    "HistorySnapshot",
    "InvalidTransitionError",
    "LogKind",
    "OfflineOperationError",
    "OverwriteRequiredError",
    "SessionEntry",
    "SkyCoverage",
    "SortField",
    "TaskConflictError",
    "TaskSnapshot",
    "TaskState",
    "TaxonomySnapshot",
    "UidSource",
    "UpdateParams",
    "UpdateResult",
    "ValidationError",
    "Workspace",
    "WorkspaceCounts",
    "WorkspaceError",
    "WorkspaceSnapshot",
]
