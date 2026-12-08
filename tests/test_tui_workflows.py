"""PR-04, PR-05 & PR-06 end-to-end Textual Pilot workflow tests across all TUI sections."""

from __future__ import annotations

import asyncio
import json
import threading
from pathlib import Path

from textual.widgets import Checkbox, DataTable, Input, Select, Static

from acolibri.ports import ConnectionStatus, UidSource
from acolibri.tui.app import AstroTUIApp
from acolibri.tui.screens.event_explorer import EventExplorerPane
from acolibri.tui.screens.scientific_search import ScientificSearchPane
from acolibri.tui.widgets.command_palette import CommandPaletteModal
from acolibri.tui.widgets.modals import ConfirmModal
from acolibri.workspace import FilterSpec, Workspace
from tests.fakes import FakeColibriAdapter, MemoryClipboardAdapter

SAMPLE_EVENTS = [
    {
        "source_name": "GRB 260101A",
        "type": "grb",
        "observatory": "Swift",
        "instrument": "BAT",
        "time": "2026-01-10T10:00:00Z",
        "ra": 120.0,
        "dec": -20.0,
        "classification": "Long GRB",
        "comment": "long burst",
    },
    {
        "source_name": "GRB 260102B",
        "type": "grb",
        "observatory": "Fermi",
        "instrument": "GBM",
        "time": "2026-01-12T15:30:00Z",
        "ra": 200.0,
        "dec": 30.0,
        "comment": "short burst",
    },
    {
        "source_name": "SN 2026aaa",
        "type": "sne",
        "observatory": "ZTF",
        "instrument": "ZTF-Cam",
        "time": "2026-02-01T06:00:00Z",
        "ra": 55.0,
        "dec": 10.0,
        "classification": "SN Ia",
    },
]


def _make_app(
    tmp_path: Path,
    *,
    mode: str = "dashboard",
    status: ConnectionStatus = ConnectionStatus.CONNECTED,
    client: FakeColibriAdapter | None = None,
) -> tuple[AstroTUIApp, Workspace, FakeColibriAdapter]:
    (tmp_path / "cache.json").write_text(json.dumps(SAMPLE_EVENTS), encoding="utf-8")
    fake = client or FakeColibriAdapter(
        latest_events=SAMPLE_EVENTS + [{"source_name": "FRB 260301", "type": "frb", "observatory": "CHIME"}],
        cone_events=[{"source_name": "CONE_EV_1", "type": "grb", "observatory": "Swift", "ra": 120.0, "dec": -20.0}],
    )
    ws = Workspace(
        client=fake,
        clipboard=MemoryClipboardAdapter(),
        data_dir=tmp_path,
        uid="tui-secret-uid-777",
        uid_source=UidSource.ENV,
        connection_status=status,
    )
    return AstroTUIApp(workspace=ws, mode=mode), ws, fake


def test_pilot_scientific_search_cone_and_or_not_and_taxonomy_analytics(tmp_path: Path):
    app, ws, fake = _make_app(tmp_path, mode="search")

    async def _run():
        async with app.run_test(size=(130, 38)) as pilot:
            await pilot.pause()

            # 1. Cone Search form -> real cone_search call & cache update
            pane = app.query_one("#pane-search", ScientificSearchPane)
            pane.query_one("#cone-ra", Input).value = "120.0"
            pane.query_one("#cone-dec", Input).value = "-20.0"
            pane.query_one("#cone-radius", Input).value = "2.0"
            pane.query_one("#cone-days", Input).value = "30"
            await pilot.click("#btn-cone-run")
            await pilot.pause(0.2)
            assert len(fake.cone_calls) == 1
            assert pane.query_one("#cone-results-table", DataTable).row_count == 1
            assert ws.snapshot().counts.events == 1

            # Restore 3-event cache for Query Workflow + Taxonomy + Analytics tests
            (tmp_path / "cache.json").write_text(json.dumps(SAMPLE_EVENTS), encoding="utf-8")
            ws.reload_cache()
            await pilot.pause()

            # 2. Query Workflow (OR + NOT)
            pane.select_tab("query")
            await pilot.pause()
            pane.query_one("#q-field", Select).value = "observatory"
            pane.query_one("#q-value", Input).value = "Swift"
            pane.query_one("#q-negate", Checkbox).value = True  # NOT observatory == Swift
            await pilot.click("#btn-q-add")
            await pilot.pause(0.25)

            pane.query_one("#q-combinator", Select).value = "and"
            pane.query_one("#q-field", Select).value = "type"
            pane.query_one("#q-value", Input).value = "grb"
            pane.query_one("#q-negate", Checkbox).value = False
            await pilot.click("#btn-q-add")
            await pilot.pause(0.25)

            await pilot.click("#btn-q-run")
            await pilot.pause()
            q_table = pane.query_one("#q-results-table", DataTable)
            assert q_table.row_count == 1  # Only Fermi GRB matches (grb AND NOT Swift)

            # Save pipeline from Query Workflow & jump to Explorer
            pane.query_one("#q-save-name", Input).value = "non_swift_grb"
            await pilot.click("#btn-q-save-filter")
            await pilot.pause()
            assert "non_swift_grb" in ws.snapshot().saved_filters

            await pilot.click("#btn-q-open-explorer")
            await pilot.pause()
            assert app.current_section == "explorer"
            explorer = app.query_one("#pane-explorer", EventExplorerPane)
            assert explorer.query_one("#explorer-table", DataTable).row_count == 1

            # 3. Taxonomy & Analytics render real data
            app.navigate("taxonomy")
            await pilot.pause()
            assert len(app.query_one("#tax-list-types").children) >= 2

            app.navigate("analytics")
            await pilot.pause()
            summary = str(app.query_one("#analytics-summary", Static).render())
            assert "Total events: 3" in summary

    asyncio.run(_run())


def test_pilot_data_management_observer_tasks_filters_history(tmp_path: Path):
    started = threading.Event()
    release = threading.Event()
    fake = FakeColibriAdapter(
        latest_events=SAMPLE_EVENTS + [{"source_name": "FRB 260301", "type": "frb", "observatory": "CHIME"}]
    )
    app, ws, _ = _make_app(tmp_path, mode="data", client=fake)

    async def _run():
        async with app.run_test(size=(130, 38)) as pilot:
            await pilot.pause()

            # 1. Data Management: Update Now updates cache from 3 -> 4
            app.query_one("#dm-days", Input).value = "7"
            await pilot.click("#btn-dm-update-now")
            await pilot.pause(0.2)
            assert ws.snapshot().counts.events == 4

            # Export with overwrite confirmation modal
            export_path = tmp_path / "existing.json"
            export_path.write_text("[]", encoding="utf-8")
            app.navigate("data", tab="export")
            await pilot.pause()
            app.query_one("#dm-export-path", Input).value = str(export_path)
            await pilot.click("#btn-dm-export-run")
            await pilot.pause()
            assert isinstance(app.screen, ConfirmModal)
            await pilot.click("#btn-confirm-yes")
            await pilot.pause()
            assert len(json.loads(export_path.read_text(encoding="utf-8"))) == 4

            # 2. Observer: focus-safe typing ('q' in site name must NOT quit!), save, and confirm-clear
            app.navigate("observer")
            await pilot.pause()
            name_inp = app.query_one("#obs-name", Input)
            name_inp.focus()
            await pilot.pause()
            await pilot.press("q")  # Must type 'q', NOT quit TUI!
            await pilot.pause()
            assert app.is_running
            assert name_inp.value == "q"

            name_inp.value = "Quito Observatory"
            app.query_one("#obs-lat", Input).value = "-0.18"
            app.query_one("#obs-lon", Input).value = "-78.47"
            app.query_one("#obs-elev", Input).value = "2850"
            await pilot.click("#btn-obs-save")
            await pilot.pause()
            assert ws.snapshot().observer is not None
            assert ws.snapshot().observer.name == "Quito Observatory"

            await pilot.click("#btn-obs-clear")
            await pilot.pause()
            assert isinstance(app.screen, ConfirmModal)
            await pilot.click("#btn-confirm-yes")
            await pilot.pause()
            assert ws.snapshot().observer is None

            # 3. Task Manager: start gated background update & cooperatively cancel
            fake.async_started = started
            fake.async_release = release
            app.navigate("tasks")
            await pilot.pause()
            await pilot.click("#btn-tm-start")
            await pilot.pause(0.1)
            assert started.wait(timeout=3.0)
            await pilot.click("#btn-tm-cancel")
            await pilot.pause(0.1)
            release.set()
            final = ws.wait_for_task(timeout=3.0)
            assert final is not None and final.status == "cancelled"

            # 4. Saved Filters: seed -> load into Explorer -> delete with confirmation
            ws.save_filter("only_sne", FilterSpec.by_type("sne"))
            app.navigate("filters")
            await pilot.pause()
            await pilot.click("#btn-sf-load")
            await pilot.pause()
            assert app.current_section == "explorer"
            assert app.query_one("#explorer-table", DataTable).row_count == 1

            app.navigate("filters")
            await pilot.pause()
            await pilot.click("#btn-sf-delete")
            await pilot.pause()
            assert isinstance(app.screen, ConfirmModal)
            await pilot.click("#btn-confirm-yes")
            await pilot.pause()
            assert "only_sne" not in ws.snapshot().saved_filters

            # 5. Session & History: save session log cleanly
            app.navigate("history")
            await pilot.pause()
            await pilot.click("#btn-hist-save")
            await pilot.pause()
            assert len(list(tmp_path.glob("session_*.json"))) == 1

    asyncio.run(_run())


def test_pilot_command_palette_offline_indication_settings_and_help(tmp_path: Path):
    app, ws, _ = _make_app(tmp_path, mode="dashboard", status=ConnectionStatus.OFFLINE_CACHED)

    async def _run():
        async with app.run_test(size=(130, 38)) as pilot:
            await pilot.pause()

            # Verify top status bar reflects OFFLINE (not CONNECTED)
            top = str(app.query_one("#top-status-bar", Static).render())
            assert "OFFLINE" in top
            assert "CONNECTED" not in top

            # Open Command Palette via Ctrl+P, search 'observer', run directly
            await pilot.press("ctrl+p")
            await pilot.pause()
            assert isinstance(app.screen, CommandPaletteModal)
            pal_input = app.screen.query_one("#palette-input", Input)
            pal_input.value = "observer"
            await pilot.pause()
            await pilot.press("enter")
            await pilot.pause()
            assert not isinstance(app.screen, CommandPaletteModal)
            assert app.current_section == "observer"

            # Open Command Palette and verify offline remote action stays blocked (does not jump)
            await pilot.press("ctrl+p")
            await pilot.pause()
            assert isinstance(app.screen, CommandPaletteModal)
            app.screen.query_one("#palette-input", Input).value = "cone"
            await pilot.pause()
            await pilot.press("enter")
            await pilot.pause()
            assert isinstance(app.screen, CommandPaletteModal)  # Blocked cleanly when offline
            await pilot.press("escape")
            await pilot.pause()

            # Settings theme toggle & Help via F1
            app.navigate("settings")
            await pilot.pause()
            initial_theme = app.theme
            await pilot.click("#btn-settings-theme")
            await pilot.pause()
            assert app.theme != initial_theme

            await pilot.press("f1")
            await pilot.pause()
            assert app.current_section == "help"
            assert app.query_one("#help-commands-table", DataTable).row_count >= 15

    asyncio.run(_run())
