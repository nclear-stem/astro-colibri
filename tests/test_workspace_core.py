"""PR-04 & PR-05 core Workspace tests: Analytics parity, AND/OR/NOT filters, Cone Search, Tasks, Observer, History."""

from __future__ import annotations

import io
import json
import threading
from pathlib import Path

import pytest
from rich.console import Console

from acolibri.models import normalize_events
from acolibri.ports import ConnectionStatus, UidSource
from acolibri.renderers import render_advanced_stats
from acolibri.workspace import (
    ConeSearchParams,
    FilterSpec,
    OfflineOperationError,
    OverwriteRequiredError,
    TaskConflictError,
    UpdateParams,
    ValidationError,
    Workspace,
)
from tests.fakes import FakeColibriAdapter, MemoryClipboardAdapter

EVENTS_RAW = [
    {
        "source_name": "GRB 260101A",
        "type": "grb",
        "observatory": "Swift",
        "instrument": "BAT",
        "time": "2026-01-10T10:00:00Z",
        "ra": 100.0,
        "dec": -15.0,
        "classification": "Long GRB",
        "comment": "long burst",
    },
    {
        "source_name": "GRB 260102B",
        "type": "grb",
        "observatory": "Fermi",
        "instrument": "GBM",
        "time": "2026-01-15T12:00:00Z",
        "ra": 210.5,
        "dec": 35.0,
        "comment": "short burst",
    },
    {
        "source_name": "SN 2026xyz",
        "type": "sne",
        "observatory": "ZTF",
        "instrument": "ZTF-Cam",
        "time": "2026-02-05T08:00:00Z",
        "ra": 42.0,
        "dec": 12.5,
        "classification": "SN Ia",
    },
    {
        "source_name": "GW 260209",
        "type": "gw",
        "observatory": "LIGO",
        "instrument": "O4",
        "time": "2026-02-09T22:00:00Z",
    },
]


def _make_ws(
    tmp_path: Path,
    *,
    events: list[dict] | None = None,
    client: FakeColibriAdapter | None = None,
    status: ConnectionStatus = ConnectionStatus.CONNECTED,
) -> tuple[Workspace, FakeColibriAdapter, MemoryClipboardAdapter]:
    if events is not None:
        (tmp_path / "cache.json").write_text(json.dumps(events), encoding="utf-8")
    fake = client or FakeColibriAdapter(latest_events=EVENTS_RAW)
    clip = MemoryClipboardAdapter()
    ws = Workspace(
        client=fake,
        clipboard=clip,
        data_dir=tmp_path,
        uid="core-secret-uid-42",
        uid_source=UidSource.CLI_ARG,
        connection_status=status,
    )
    return ws, fake, clip


def test_analytics_matches_cli_render_advanced_stats_exact_metrics(tmp_path: Path):
    ws, _, _ = _make_ws(tmp_path, events=EVENTS_RAW)
    report = ws.analytics()

    assert report.total == 4
    assert report.classified_count == 2
    assert report.classified_pct == 50
    assert report.coord_count == 3
    assert report.coord_pct == 75
    assert report.sky_coverage is not None
    assert report.sky_coverage.ra_min == 42.0
    assert report.sky_coverage.ra_max == 210.5
    assert report.sky_coverage.dec_min == -15.0
    assert report.sky_coverage.dec_max == 35.0
    assert report.earliest_date == "2026-01-10"
    assert report.latest_date == "2026-02-09"
    assert dict((r.label, r.count) for r in report.monthly) == {"2026-01": 2, "2026-02": 2}

    # Verify CLI renderer prints identical metrics without divergence
    buf = io.StringIO()
    console = Console(file=buf, force_terminal=False, color_system=None, width=140)
    render_advanced_stats(console, normalize_events(EVENTS_RAW))
    rendered = buf.getvalue()
    assert "Total events: 4" in rendered
    assert "Classified: 2 (50%)" in rendered
    assert "With coordinates: 3 (75%)" in rendered
    assert "42.00° – 210.50°" in rendered
    assert "-15.00° – 35.00°" in rendered
    assert "2026-01-10 to 2026-02-09" in rendered


def test_filter_spec_and_or_not_and_legacy_saved_filters_compatibility(tmp_path: Path):
    # Pre-seed a legacy flat saved filter exactly like CLI v0.3.0 writes
    (tmp_path / "saved_filters.json").write_text(
        json.dumps({"legacy_swift_grb": {"type": "grb", "observatory": "Swift"}}),
        encoding="utf-8",
    )
    ws, _, _ = _make_ws(tmp_path, events=EVENTS_RAW)

    # Legacy flat filter loads cleanly
    loaded_legacy = ws.snapshot().saved_filters["legacy_swift_grb"]
    res_legacy = ws.query_events(loaded_legacy, page_size=None)
    assert [e.name for e in res_legacy.items] == ["GRB 260101A"]

    # Simple AND-of-equality stays stored as backward-compatible flat dict
    simple = FilterSpec.by_type("grb") & FilterSpec.by_observatory("Fermi")
    ws.save_filter("fermi_grb", simple)
    raw_disk = json.loads((tmp_path / "saved_filters.json").read_text(encoding="utf-8"))
    assert raw_disk["fermi_grb"] == {"type": "grb", "observatory": "Fermi"}

    # Compound OR + NOT + contains round-trips cleanly and matches exact expected events
    compound = (FilterSpec.by_type("grb") & ~FilterSpec.by_observatory("Swift")) | FilterSpec.contains("name", "GW")
    ws.save_filter("fermi_or_gw", compound)
    ws.reload_cache()
    reloaded = ws.snapshot().saved_filters["fermi_or_gw"]
    matched = ws.query_events(reloaded, page_size=None)
    assert sorted(e.name for e in matched.items) == ["GRB 260102B", "GW 260209"]

    assert ws.delete_filter("fermi_or_gw") is True
    assert "fermi_or_gw" not in ws.snapshot().saved_filters


def test_cone_search_validation_offline_guard_and_cache_update_rule(tmp_path: Path):
    new_hit = [{"source_name": "GRB_CONE_HIT", "type": "grb", "ra": 10.0, "dec": 20.0}]
    ws, fake, _ = _make_ws(tmp_path, events=EVENTS_RAW, client=FakeColibriAdapter(cone_events=new_hit))

    # Validation happens before network call
    with pytest.raises(ValidationError):
        ws.cone_search(ConeSearchParams(ra=400.0, dec=0.0, radius=1.0))
    with pytest.raises(ValidationError):
        ws.cone_search(ConeSearchParams(ra=10.0, dec=-95.0, radius=1.0))
    with pytest.raises(ValidationError):
        ws.cone_search(ConeSearchParams(ra=10.0, dec=0.0, radius=0.0))
    assert fake.cone_calls == []

    # Non-empty cone search updates cache.json (preserving existing CLI rule)
    res = ws.cone_search(ConeSearchParams(ra=10.0, dec=20.0, radius=1.5, days=30))
    assert len(res.events) == 1
    assert res.cache_updated is True
    assert ws.snapshot().counts.events == 1
    assert ws.find_event("GRB_CONE_HIT") is not None

    # Zero-result cone search does NOT overwrite cache
    fake.cone_events = []
    empty_res = ws.cone_search(ConeSearchParams(ra=10.0, dec=20.0, radius=0.1, days=7))
    assert len(empty_res.events) == 0
    assert empty_res.cache_updated is False
    assert ws.snapshot().counts.events == 1

    # Offline workspace blocks remote cone search
    ws_off, _, _ = _make_ws(tmp_path, events=EVENTS_RAW, status=ConnectionStatus.OFFLINE_CACHED)
    with pytest.raises(OfflineOperationError):
        ws_off.cone_search(ConeSearchParams(ra=10.0, dec=20.0, radius=1.0))


def test_background_task_cooperative_cancel_and_completion_and_conflict(tmp_path: Path):
    started = threading.Event()
    release = threading.Event()
    fake = FakeColibriAdapter(latest_events=[{"source_name": "NEW_BG", "type": "grb"}])
    fake.async_started = started
    fake.async_release = release

    ws, _, _ = _make_ws(tmp_path, events=EVENTS_RAW, client=fake)

    # 1. Start gated background update -> conflict on second start -> cooperative cancel discards result
    snap = ws.start_background_update(UpdateParams(days=7))
    assert snap.status == "running"
    assert snap.cancel_mode == "cooperative_post_fetch"
    assert started.wait(timeout=3.0)

    with pytest.raises(TaskConflictError):
        ws.start_background_update(UpdateParams(days=7))

    cancel_snap = ws.cancel_background_update()
    assert cancel_snap is not None and cancel_snap.cancel_requested is True
    release.set()

    final = ws.wait_for_task(timeout=3.0)
    assert final is not None and final.status == "cancelled"
    # Original 4 cached events preserved because cancelled fetch was discarded
    assert ws.snapshot().counts.events == 4

    # 2. Uncancelled completion updates cache.json and broadcasts snapshot
    fake.async_started = None
    fake.async_release = None
    seen_snapshots = []
    unsub = ws.subscribe(seen_snapshots.append)
    try:
        ws.start_background_update(UpdateParams(days=14))
        done = ws.wait_for_task(timeout=3.0)
    finally:
        unsub()

    assert done is not None and done.status == "completed" and done.result_count == 1
    assert ws.snapshot().counts.events == 1
    assert any(s.task and s.task.status == "completed" for s in seen_snapshots)


def test_observer_validation_export_overwrite_and_repl_history_safety(tmp_path: Path):
    repl_hist = tmp_path / ".repl_history"
    repl_hist.write_text("+stats\n+list grb\n", encoding="utf-8")
    ws, _, _ = _make_ws(tmp_path, events=EVENTS_RAW)

    # Observer validation & persistence
    with pytest.raises(ValidationError):
        ws.set_observer(latitude=91.0, longitude=0.0)
    with pytest.raises(ValidationError):
        ws.set_observer(latitude=0.0, longitude=181.0)
    loc = ws.set_observer(latitude=-24.627, longitude=-70.404, elevation=2635.0, name="Paranal")
    assert loc.name == "Paranal"
    assert ws.snapshot().observer == loc
    ws.clear_observer()
    assert ws.snapshot().observer is None

    # Export overwrite protection
    target = tmp_path / "export_target.json"
    target.write_text("[]", encoding="utf-8")
    events = list(ws.query_events(page_size=None).items)
    with pytest.raises(OverwriteRequiredError):
        ws.export_events(events, fmt="json", output=target, overwrite=False)
    res = ws.export_events(events, fmt="json", output=target, overwrite=True)
    assert res.count == 4 and target.exists()

    # Session log persistence & UID redaction without altering .repl_history
    ws.record("command", "connect core-secret-uid-42", mode="tui")
    log_path = ws.save_session_log()
    assert log_path.exists()
    assert "core-secret-uid-42" not in log_path.read_text(encoding="utf-8")
    loaded_hist = ws.history(path=log_path)
    assert len(loaded_hist.entries) >= 1
    assert repl_hist.read_text(encoding="utf-8") == "+stats\n+list grb\n"
