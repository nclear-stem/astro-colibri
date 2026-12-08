"""PR-02 & PR-03 tests: TUI shell responsiveness, Event Explorer pagination, and 100% Event Detail fidelity."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from textual.widgets import DataTable, Input, Static

from acolibri.models import Event
from acolibri.ports import ConnectionStatus, UidSource
from acolibri.tui.app import AstroTUIApp
from acolibri.tui.navigation import PRIMARY_SECTIONS
from acolibri.tui.screens.event_detail import EventDetailScreen
from acolibri.tui.screens.event_explorer import EventExplorerPane
from acolibri.tui.widgets.modals import LongValueModal
from acolibri.workspace import Workspace
from tests.fakes import FakeColibriAdapter, MemoryClipboardAdapter


def _rich_event_raw(index: int = 0) -> dict:
    """Create a realistic event rich in fields, empty values, multi-line JSON, Unicode, and special chars."""
    return {
        "source_name": f"GRB 2602{index:02d}A",
        "identifier": f"ID-{index:04d}",
        "archive_id": f"ARC-{index:04d}",
        "astro_colibri_id": f"AC-2026-{index:04d}",
        "type": "grb" if index % 3 != 0 else "gw",
        "classification": "Long GRB" if index % 2 == 0 else "",
        "broker": "Fink",
        "broker_attributes": {
            "score": 0.987,
            "tags": ["high-priority", "αβγ-burst"],
            "nested": {"a": 1, "b": "line1\nline2"},
        },
        "observatory": "Swift" if index % 2 == 0 else "Fermi",
        "instrument": "BAT" if index % 2 == 0 else "GBM",
        "ra": 123.456 + (index % 10),
        "dec": -22.5 + (index % 5),
        "err": 0.05,
        "constellation": "Ori",
        "time": f"2026-02-{(index % 28) + 1:02d}T{index % 24:02d}:30:00Z",
        "timestamp": 1770000000 + index,
        "distance": 450.2,
        "redshift": 1.234,
        "transient_flux": 1.4e-7,
        "transient_flux_band": "15-150 keV",
        "gw_BBH": 0.85 if index % 3 == 0 else None,
        "gw_contours": [{"level": 90, "area": 120.5}] if index % 3 == 0 else [],
        "comment": (
            f"Multi-line Unicode note #{index}: γ-ray burst — café [brackets] <xml> & \"quotes\"\n"
            + ("A" * 160)
        ),
        "event_url": f"https://astro-colibri.science/event/{index}",
        "simbad_link": f"https://simbad.u-strasbg.fr/?Ident=GRB+{index}",
        "photometry": [{"band": "r", "mag": 19.4, "err": 0.1}],
        "Parameter": None,        # empty None -> omitted by display_fields()
        "follow_up": "",          # empty str  -> omitted by display_fields()
        "image_urls": [],         # empty list -> omitted by display_fields()
        "map_areas": {},          # empty dict -> omitted by display_fields()
        "far": 0,                 # falsy zero -> MUST BE PRESERVED by display_fields()
    }


def _make_workspace(tmp_path: Path, raw_events: list[dict], *, status=ConnectionStatus.CONNECTED):
    (tmp_path / "cache.json").write_text(json.dumps(raw_events), encoding="utf-8")
    clip = MemoryClipboardAdapter()
    ws = Workspace(
        client=FakeColibriAdapter(),
        clipboard=clip,
        data_dir=tmp_path,
        uid="test-uid-9999",
        uid_source=UidSource.ENV,
        connection_status=status,
    )
    return ws, clip


def test_tui_layout_navigation_and_responsive_tiers(tmp_path: Path):
    ws, _clip = _make_workspace(tmp_path, [_rich_event_raw(i) for i in range(5)])
    app = AstroTUIApp(workspace=ws, mode="dashboard")

    async def _run():
        # Wide terminal (>= 120): sidebar + main + inspector all visible
        async with app.run_test(size=(130, 36)) as pilot:
            await pilot.pause()
            assert app.current_section == "dashboard"
            assert not app.query_one("#sidebar").has_class("hidden")
            assert not app.query_one("#event-inspector").has_class("hidden")

            # Verify all 10 planned primary sections exist in sidebar
            for spec in PRIMARY_SECTIONS:
                assert app.query_one(f"#nav-{spec.section_id}") is not None

            # Navigate without leaving TUI
            app.navigate("explorer")
            await pilot.pause()
            assert app.current_section == "explorer"

        # Medium terminal (100 cols): sidebar visible, inspector hidden
        app_med = AstroTUIApp(workspace=ws, mode="dashboard")
        async with app_med.run_test(size=(100, 32)) as pilot:
            await pilot.pause()
            assert not app_med.query_one("#sidebar").has_class("hidden")
            assert app_med.query_one("#event-inspector").has_class("hidden")

        # Narrow terminal (78 cols): sidebar collapsed, inspector hidden; 'b' toggles sidebar
        app_narrow = AstroTUIApp(workspace=ws, mode="dashboard")
        async with app_narrow.run_test(size=(78, 24)) as pilot:
            await pilot.pause()
            assert app_narrow.query_one("#sidebar").has_class("hidden")
            assert app_narrow.query_one("#event-inspector").has_class("hidden")
            await pilot.press("b")
            await pilot.pause()
            assert not app_narrow.query_one("#sidebar").has_class("hidden")

    asyncio.run(_run())


def test_explorer_pagination_past_200_and_context_preservation(tmp_path: Path):
    # 260 events proves neither 50 nor 200 cap limits Event Explorer
    raw_events = [_rich_event_raw(i) for i in range(260)]
    ws, clip = _make_workspace(tmp_path, raw_events)
    app = AstroTUIApp(workspace=ws, mode="explorer")

    async def _run():
        async with app.run_test(size=(130, 36)) as pilot:
            await pilot.pause()
            explorer = app.query_one("#pane-explorer", EventExplorerPane)
            table = explorer.query_one("#explorer-table", DataTable)

            # Page 1 of 6 (50/page)
            assert table.row_count == 50
            info = str(explorer.query_one("#explorer-page-info", Static).render())
            assert "260 matched" in info
            assert "Page 1 / 6" in info

            # Advance via Next button (page 2), then via ']' key to page 6 -> remaining 10 events (> 200!)
            await pilot.click("#btn-page-next")
            await pilot.pause()
            assert explorer._page_num == 2
            table.focus()
            await pilot.pause()
            for _ in range(4):
                await pilot.press("]")
                await pilot.pause()
            assert table.row_count == 10
            info6 = str(explorer.query_one("#explorer-page-info", Static).render())
            assert "Showing 251–260 of 260" in info6
            assert "Page 6 / 6" in info6

            # Typing 'q' in search box MUST NOT quit the app
            search_inp = explorer.query_one("#explorer-search", Input)
            search_inp.focus()
            await pilot.pause()
            await pilot.press("q")
            await pilot.pause()
            assert app.is_running
            search_inp.value = ""
            await pilot.pause()

            # Navigate to page 3, open detail, then return -> page 3 preserved!
            table.focus()
            await pilot.pause()
            await pilot.press("]")
            await pilot.press("]")
            await pilot.pause()
            assert explorer._page_num == 3

            table.focus()
            await pilot.pause()
            await pilot.press("c")  # Copy row
            await pilot.pause()
            assert len(clip.copied) == 1

            await pilot.click("#btn-exp-detail")
            await pilot.pause()
            assert isinstance(app.screen, EventDetailScreen)

            await pilot.press("escape")
            await pilot.pause()
            assert not isinstance(app.screen, EventDetailScreen)
            assert explorer._page_num == 3

            # Multi-select + batch save JSON
            table.focus()
            await pilot.press("space")
            await pilot.pause()
            assert len(explorer._selected_events) == 1
            await pilot.click("#btn-exp-save-json")
            await pilot.pause()
            saved_exports = list(tmp_path.glob("export_*.json"))
            assert len(saved_exports) == 1

    asyncio.run(_run())


def test_event_detail_100_percent_display_fields_fidelity_and_copy(tmp_path: Path):
    raw = _rich_event_raw(0)
    event = Event.from_raw(raw)
    expected = list(event.display_fields())
    assert len(expected) >= 20
    assert ("far", "0") in expected  # Falsy zero preserved
    assert all(k not in ("Parameter", "follow_up", "image_urls", "map_areas") for k, _ in expected)

    ws, clip = _make_workspace(tmp_path, [raw])
    app = AstroTUIApp(workspace=ws, mode="explorer")

    async def _run():
        async with app.run_test(size=(130, 36)) as pilot:
            await pilot.pause()
            app.open_event_detail(event)
            await pilot.pause()
            assert isinstance(app.screen, EventDetailScreen)

            screen: EventDetailScreen = app.screen
            table = screen.query_one("#event-detail-table", DataTable)

            # Exact count, field names, field order, and full values (Unicode, multi-line JSON, special chars)
            rendered = [
                (str(table.get_row_at(r)[0]), str(table.get_row_at(r)[1]))
                for r in range(table.row_count)
            ]
            assert rendered == expected
            assert screen.rendered_fields == expected

            # Verify Copy Row ('c') matches first display_fields() entry verbatim
            await pilot.press("c")
            await pilot.pause()
            assert clip.copied[-1] == f"{expected[0][0]}\t{expected[0][1]}"

            # Verify Copy All ('a') contains every single field in exact order
            await pilot.press("a")
            await pilot.pause()
            assert clip.copied[-1] == "\n".join(f"{k}\t{v}" for k, v in expected)

            # Verify Grouped View ('g') is a strict bijection over display_fields()
            await pilot.press("g")
            await pilot.pause()
            grouped_fields = screen.rendered_fields
            assert len(grouped_fields) == len(expected)
            assert sorted(grouped_fields) == sorted(expected)

            # Toggle back to canonical ordered view
            await pilot.press("g")
            await pilot.pause()
            assert screen.rendered_fields == expected

            # Verify Expand Value ('v') opens LongValueModal without truncation
            await pilot.press("v")
            await pilot.pause()
            assert isinstance(app.screen, LongValueModal)
            await pilot.press("escape")
            await pilot.pause()
            assert isinstance(app.screen, EventDetailScreen)

            # Recent events updated on Dashboard
            assert ws.snapshot().recent_events[0].name == event.name

    asyncio.run(_run())
