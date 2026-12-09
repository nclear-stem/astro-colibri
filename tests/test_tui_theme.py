"""Tests for Astro-Colibri's transparent frosted-glass TUI theme and theme cycling."""

from __future__ import annotations

import asyncio
import json
import re
from collections import Counter
from pathlib import Path

from rich.color import ColorType
from textual.widgets import Static

from acolibri.ports import ConnectionStatus, UidSource
from acolibri.startup import StartupSession
from acolibri.tui import DEFAULT_TUI_THEME, AstroTUIApp, StartupWizardApp
from acolibri.tui._legacy import AstroTUIApp as LegacyAstroTUIApp
from acolibri.tui.theme import resolve_initial_theme
from acolibri.tui.widgets.modals import ConfirmModal
from acolibri.workspace import Workspace
from tests.fakes import FakeColibriAdapter, MemoryClipboardAdapter
from tests.test_tui_workflows import SAMPLE_EVENTS

_SGR_RE = re.compile(r"\x1b\[([0-9;]*)m")


def _parse_explicit_bg_sgr(ansi_text: str) -> Counter[str]:
    """Return counts of explicit non-default background SGR codes in rendered ANSI text."""
    counts: Counter[str] = Counter()
    for match in _SGR_RE.finditer(ansi_text):
        raw = match.group(1)
        if not raw:
            continue
        params = [int(p) if p else 0 for p in raw.split(";")]
        i = 0
        while i < len(params):
            code = params[i]
            if code in (38, 48, 58) and i + 1 < len(params):
                mode = params[i + 1]
                if mode == 2 and i + 4 < len(params):
                    if code == 48:
                        counts[f"48;2;{params[i+2]};{params[i+3]};{params[i+4]}"] += 1
                    i += 5
                    continue
                if mode == 5 and i + 2 < len(params):
                    if code == 48:
                        counts[f"48;5;{params[i+2]}"] += 1
                    i += 3
                    continue
            elif (40 <= code <= 47) or (100 <= code <= 107):
                counts[str(code)] += 1
            i += 1
    return counts


def _measure_default_background_ratio(app) -> tuple[float, Counter[str]]:
    """Measure fraction of screen cells using terminal default background and raw bg SGRs."""
    compositor = app.screen._compositor
    strips = compositor.render_strips()
    raw_ansi = compositor.render_full_update(simplify=False).render_segments(app.console)

    total = 0
    default_bg = 0
    for strip in strips:
        for seg in strip._segments:
            n = len(seg.text)
            if not n:
                continue
            total += n
            bg = seg.style.bgcolor if seg.style is not None else None
            if bg is None or bg.type == ColorType.DEFAULT:
                default_bg += n

    ratio = (default_bg / total) if total else 0.0
    return ratio, _parse_explicit_bg_sgr(raw_ansi)


def _make_workspace(tmp_path: Path) -> Workspace:
    (tmp_path / "cache.json").write_text(json.dumps(SAMPLE_EVENTS), encoding="utf-8")
    fake = FakeColibriAdapter(latest_events=SAMPLE_EVENTS)
    return Workspace(
        client=fake,
        clipboard=MemoryClipboardAdapter(),
        data_dir=tmp_path,
        uid="theme-test-uid",
        uid_source=UidSource.ENV,
        connection_status=ConnectionStatus.CONNECTED,
    )


def test_resolve_initial_theme_env_and_fallback(monkeypatch):
    monkeypatch.delenv("ACOLIBRI_THEME", raising=False)
    assert resolve_initial_theme() == DEFAULT_TUI_THEME == "astro-glass"

    monkeypatch.setenv("ACOLIBRI_THEME", "astro-dark")
    assert resolve_initial_theme() == "astro-dark"

    monkeypatch.setenv("ACOLIBRI_THEME", "unknown-theme")
    assert resolve_initial_theme() == "astro-glass"


def test_startup_wizard_defaults_to_transparent_frosted_glass(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("ACOLIBRI_THEME", raising=False)
    (tmp_path / "cache.json").write_text(json.dumps(SAMPLE_EVENTS), encoding="utf-8")
    session = StartupSession(
        client=FakeColibriAdapter(latest_events=SAMPLE_EVENTS),
        clipboard=MemoryClipboardAdapter(),
        data_dir=tmp_path,
        env_uid="wizard-theme-uid",
    )
    wizard = StartupWizardApp(session)

    async def _run():
        async with wizard.run_test(size=(120, 36)) as pilot:
            await pilot.pause(0.1)
            assert wizard.theme == "astro-glass"
            assert wizard.native_ansi_color is True

            ratio, bg_sgrs = _measure_default_background_ratio(wizard)
            assert ratio == 1.0
            assert bg_sgrs == {}

    asyncio.run(_run())


def test_main_tui_screens_and_modals_preserve_transparent_glass(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("ACOLIBRI_THEME", raising=False)
    ws = _make_workspace(tmp_path)
    app = AstroTUIApp(workspace=ws, mode="dashboard")

    async def _run():
        async with app.run_test(size=(130, 38)) as pilot:
            await pilot.pause(0.1)
            assert app.theme == "astro-glass"
            assert app.native_ansi_color is True

            # Verify core workspace screens emit native terminal default bg (no #121212 / ansi_black)
            for section in ("dashboard", "explorer", "taxonomy", "analytics", "settings", "help"):
                app.navigate(section)
                await pilot.pause(0.05)
                ratio, bg_sgrs = _measure_default_background_ratio(app)
                assert ratio >= 0.98, f"Expected transparent glass on {section}, got {ratio:.3f}"
                assert "48;2;18;18;18" not in bg_sgrs  # no textual-dark #121212
                assert "48;2;30;30;30" not in bg_sgrs  # no textual-dark #1e1e1e
                assert "40" not in bg_sgrs  # no solid ansi_black

            # Event Detail screen stays transparent except active cursor row
            ev = ws.query_events(page_size=10).items[0]
            app.open_event_detail(ev)
            await pilot.pause(0.05)
            ratio, bg_sgrs = _measure_default_background_ratio(app)
            assert ratio >= 0.95
            assert "40" not in bg_sgrs
            await pilot.press("escape")
            await pilot.pause(0.05)

            # Command Palette modal stays transparent AND occludes workspace inside dialog bounds
            app.navigate("dashboard")
            await pilot.pause(0.05)
            await pilot.press("ctrl+p")
            await pilot.pause(0.05)
            ratio, bg_sgrs = _measure_default_background_ratio(app)
            assert ratio >= 0.98
            assert "40" not in bg_sgrs
            rendered_lines = [
                "".join(seg.text for seg in strip._segments)
                for strip in app.screen._compositor.render_strips()
            ]
            # Underlying sidebar still peeks through outside the floating modal
            assert any("WORKSPACE" in line for line in rendered_lines)
            # Modal content renders cleanly without bleed-through
            assert any("Command Palette" in line for line in rendered_lines)
            await pilot.press("escape")
            await pilot.pause(0.05)

            # ConfirmModal also stays transparent with clean backdrop
            app.push_screen(ConfirmModal("Confirm Action", "Proceed?"))
            await pilot.pause(0.05)
            ratio, bg_sgrs = _measure_default_background_ratio(app)
            assert ratio >= 0.98
            assert "40" not in bg_sgrs
            await pilot.press("escape")
            await pilot.pause(0.05)

    asyncio.run(_run())


def test_theme_cycling_between_glass_dark_and_ansi(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("ACOLIBRI_THEME", raising=False)
    ws = _make_workspace(tmp_path)
    app = AstroTUIApp(workspace=ws, mode="settings")

    async def _run():
        async with app.run_test(size=(130, 38)) as pilot:
            await pilot.pause(0.1)
            assert app.theme == "astro-glass"
            assert app.native_ansi_color is True
            assert "Frosted Glass" in str(app.query_one("#settings-theme-status", Static).render())

            # Cycle 1: Frosted Glass -> Deep Space Dark (opaque fallback)
            await pilot.click("#btn-settings-theme")
            await pilot.pause(0.05)
            assert app.theme == "astro-dark"
            assert app.native_ansi_color is False
            assert "Deep Space Dark" in str(app.query_one("#settings-theme-status", Static).render())

            # Cycle 2: Deep Space Dark -> ANSI High-Contrast (native ANSI transparent)
            await pilot.click("#btn-settings-theme")
            await pilot.pause(0.05)
            assert app.theme == "ansi-dark"
            assert app.native_ansi_color is True
            assert "ANSI High-Contrast" in str(app.query_one("#settings-theme-status", Static).render())

            # Cycle 3: ANSI High-Contrast -> Frosted Glass
            await pilot.click("#btn-settings-theme")
            await pilot.pause(0.05)
            assert app.theme == "astro-glass"
            assert app.native_ansi_color is True
            assert "Frosted Glass" in str(app.query_one("#settings-theme-status", Static).render())

    asyncio.run(_run())


def test_legacy_tui_app_also_uses_frosted_glass_default(monkeypatch):
    monkeypatch.delenv("ACOLIBRI_THEME", raising=False)
    legacy = LegacyAstroTUIApp(events=[], mode="schema")
    assert legacy.theme == "astro-glass"
    assert legacy.native_ansi_color is True
