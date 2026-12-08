"""Internal background task runner with cooperative post-fetch cancellation.

Preserves the existing daemon-thread + ``async_fetch_latest`` architecture without
rewriting the HTTP layer, while exposing thread-safe immutable snapshots and
deterministic completion synchronization for tests.
"""

from __future__ import annotations

import asyncio
import threading
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Literal

from .ports import ColibriClientPort

TaskState = Literal["running", "completed", "failed", "cancelled"]


@dataclass(frozen=True)
class UpdateParams:
    """Parameters for fetching latest events from Astro-COLIBRI."""

    days: int = 365
    event_type: str | None = None
    observatory: str | None = None
    instrument: str | None = None


@dataclass(frozen=True)
class TaskSnapshot:
    """Immutable view of the current or most recent background task."""

    id: str
    kind: Literal["update"]
    status: TaskState
    started_at: str
    params: UpdateParams
    finished_at: str | None = None
    cancel_requested: bool = False
    cancel_mode: Literal["cooperative_post_fetch"] = "cooperative_post_fetch"
    result_count: int | None = None
    error: str | None = None


class BackgroundTaskRunner:
    """Single-slot background update coordinator guarded by an ``RLock``."""

    def __init__(self) -> None:
        """Initialize an idle task runner."""
        self._lock = threading.RLock()
        self._snapshot: TaskSnapshot | None = None
        self._cancel_flag = False
        self._done_event = threading.Event()
        self._done_event.set()

    def snapshot(self) -> TaskSnapshot | None:
        """Return the latest task snapshot, or None if no task has run."""
        with self._lock:
            return self._snapshot

    def is_running(self) -> bool:
        """Return True if a background task is currently active."""
        with self._lock:
            return self._snapshot is not None and self._snapshot.status == "running"

    def start(
        self,
        *,
        client: ColibriClientPort,
        uid: str,
        params: UpdateParams,
        on_success: Callable[[list[dict[str, Any]]], None],
        on_change: Callable[[TaskSnapshot], None],
        on_error: Callable[[str], None],
        redact: Callable[[str], str],
    ) -> TaskSnapshot:
        """Start an async cache update on a daemon thread.

        Raises:
            RuntimeError: If another background task is already running.
        """
        with self._lock:
            if self._snapshot is not None and self._snapshot.status == "running":
                raise RuntimeError("A background task is already running.")

            now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            self._cancel_flag = False
            self._done_event = threading.Event()
            snap = TaskSnapshot(
                id=now_iso,
                kind="update",
                status="running",
                started_at=now_iso,
                params=params,
                cancel_requested=False,
            )
            self._snapshot = snap

        on_change(snap)

        def _worker() -> None:
            try:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                try:
                    raw_events = loop.run_until_complete(
                        client.async_fetch_latest(
                            days=params.days,
                            event_type=params.event_type,
                            observatory=params.observatory,
                            instrument=params.instrument,
                            uid=uid,
                        )
                    )
                finally:
                    loop.close()

                finished_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                with self._lock:
                    cancelled = self._cancel_flag
                if cancelled:
                    with self._lock:
                        final = TaskSnapshot(
                            id=snap.id,
                            kind=snap.kind,
                            status="cancelled",
                            started_at=snap.started_at,
                            finished_at=finished_iso,
                            params=params,
                            cancel_requested=True,
                        )
                        self._snapshot = final
                        self._done_event.set()
                    on_change(final)
                    return

                on_success(raw_events)
                with self._lock:
                    final = TaskSnapshot(
                        id=snap.id,
                        kind=snap.kind,
                        status="completed",
                        started_at=snap.started_at,
                        finished_at=finished_iso,
                        params=params,
                        cancel_requested=False,
                        result_count=len(raw_events),
                    )
                    self._snapshot = final
                    self._done_event.set()
                on_change(final)
            except Exception as exc:
                finished_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                safe_error = redact(str(exc))
                with self._lock:
                    final = TaskSnapshot(
                        id=snap.id,
                        kind=snap.kind,
                        status="failed",
                        started_at=snap.started_at,
                        finished_at=finished_iso,
                        params=params,
                        cancel_requested=self._cancel_flag,
                        error=safe_error,
                    )
                    self._snapshot = final
                    self._done_event.set()
                on_error(safe_error)
                on_change(final)

        thread = threading.Thread(target=_worker, daemon=True, name="acolibri-bg-update")
        thread.start()
        return snap

    def request_cancel(self, on_change: Callable[[TaskSnapshot], None]) -> TaskSnapshot | None:
        """Mark the active background task for cooperative post-fetch cancellation."""
        with self._lock:
            if self._snapshot is None or self._snapshot.status != "running":
                return self._snapshot
            self._cancel_flag = True
            updated = TaskSnapshot(
                id=self._snapshot.id,
                kind=self._snapshot.kind,
                status="running",
                started_at=self._snapshot.started_at,
                params=self._snapshot.params,
                cancel_requested=True,
            )
            self._snapshot = updated
        on_change(updated)
        return updated

    def wait(self, timeout: float | None = None) -> TaskSnapshot | None:
        """Block until the active background task finishes (or *timeout* expires)."""
        self._done_event.wait(timeout=timeout)
        return self.snapshot()
