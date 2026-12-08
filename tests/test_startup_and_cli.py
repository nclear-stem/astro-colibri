"""PR-01 tests: Startup state machine, 4-state UID semantics, CLI routing, and Textual wizard."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from rich.console import Console
from textual.widgets import Button, Input, Static
from typer.testing import CliRunner

from acolibri import client as raw_client
from acolibri.cli import AppDependencies, create_cli_app
from acolibri.ports import (
    ApiCheckStatus,
    ConnectionStatus,
    HttpColibriAdapter,
    UidCheckResult,
    UidSource,
)
from acolibri.startup import (
    InitStep,
    LaunchEnv,
    StartupPhase,
    StartupSession,
    StepStatus,
    resolve_launch_plan,
)
from acolibri.tui.wizard import (
    CredentialsScreen,
    ModeSelectScreen,
    StartupWizardApp,
    WelcomeScreen,
)
from acolibri.workspace import InvalidTransitionError, ValidationError
from tests.fakes import FakeColibriAdapter, MemoryClipboardAdapter, RecordingModeLauncher

SAMPLE_CACHE = [
    {
        "source_name": "GRB 260101A",
        "type": "grb",
        "observatory": "Swift",
        "instrument": "BAT",
        "time": "2026-01-01T12:00:00Z",
        "ra": 120.5,
        "dec": -22.3,
        "comment": "Long GRB trigger",
    },
    {
        "source_name": "SN 2026abc",
        "type": "sne",
        "observatory": "ZTF",
        "instrument": "ZTF-Cam",
        "time": "2026-01-02T04:15:00Z",
        "ra": 45.2,
        "dec": 15.8,
    },
]


def _seed_cache(tmp_path: Path, events: list[dict] | None = None) -> None:
    (tmp_path / "cache.json").write_text(
        json.dumps(SAMPLE_CACHE if events is None else events),
        encoding="utf-8",
    )


def _make_deps(
    tmp_path: Path,
    *,
    is_tty: bool = True,
    env_uid: str | None = None,
    client: FakeColibriAdapter | None = None,
    launcher: RecordingModeLauncher | None = None,
) -> tuple[AppDependencies, FakeColibriAdapter, RecordingModeLauncher]:
    fake_client = client or FakeColibriAdapter(latest_events=SAMPLE_CACHE)
    rec_launcher = launcher or RecordingModeLauncher()
    deps = AppDependencies(
        client=fake_client,
        clipboard=MemoryClipboardAdapter(),
        launcher=rec_launcher,
        data_dir=tmp_path,
        env=LaunchEnv(is_tty=is_tty, env_uid=env_uid),
        console=Console(force_terminal=False, color_system=None),
    )
    return deps, fake_client, rec_launcher


# ── 1. HttpColibriAdapter normalization of client.validate_uid quirk ──────────


def test_http_adapter_distinguishes_verified_rejected_and_unreachable(monkeypatch):
    adapter = HttpColibriAdapter()

    monkeypatch.setattr(raw_client, "validate_uid", lambda uid, timeout=15: (True, "UID validated"))
    res_ok = adapter.validate_uid("u1")
    assert res_ok.status is ApiCheckStatus.VERIFIED

    monkeypatch.setattr(
        raw_client,
        "validate_uid",
        lambda uid, timeout=15: (False, "UID rejected by Astro-COLIBRI: 401"),
    )
    res_rej = adapter.validate_uid("u2")
    assert res_rej.status is ApiCheckStatus.REJECTED

    monkeypatch.setattr(
        raw_client,
        "validate_uid",
        lambda uid, timeout=15: (
            True,
            "Could not reach Astro-COLIBRI for validation; continuing with local cache. timeout",
        ),
    )
    res_off = adapter.validate_uid("u3")
    assert res_off.status is ApiCheckStatus.UNREACHABLE


# ── 2. StartupSession state machine & UID precedence ──────────────────────────


def test_uid_precedence_cli_over_env_over_none(tmp_path: Path):
    s_none = StartupSession(client=FakeColibriAdapter(), clipboard=MemoryClipboardAdapter(), data_dir=tmp_path)
    assert s_none.prefilled_uid is None
    assert s_none.uid_source is UidSource.NONE

    s_env = StartupSession(
        client=FakeColibriAdapter(),
        clipboard=MemoryClipboardAdapter(),
        data_dir=tmp_path,
        env_uid="env-uid-1234",
    )
    assert s_env.prefilled_uid == "env-uid-1234"
    assert s_env.uid_source is UidSource.ENV

    s_cli = StartupSession(
        client=FakeColibriAdapter(),
        clipboard=MemoryClipboardAdapter(),
        data_dir=tmp_path,
        cli_uid="cli-uid-9999",
        env_uid="env-uid-1234",
    )
    assert s_cli.prefilled_uid == "cli-uid-9999"
    assert s_cli.uid_source is UidSource.CLI_ARG


def test_startup_empty_uid_rejected_locally(tmp_path: Path):
    fake = FakeColibriAdapter()
    session = StartupSession(client=fake, clipboard=MemoryClipboardAdapter(), data_dir=tmp_path)
    session.advance_welcome()
    with pytest.raises(ValidationError):
        session.submit_uid("   ")
    assert fake.validate_calls == []
    assert session.phase is StartupPhase.UID_INPUT


def test_startup_verified_runs_real_init_without_auto_fetch_and_scrubs_uid(tmp_path: Path):
    _seed_cache(tmp_path)
    fake = FakeColibriAdapter()
    session = StartupSession(
        client=fake,
        clipboard=MemoryClipboardAdapter(),
        data_dir=tmp_path,
        cli_uid="super-secret-uid-8888",
    )
    assert session.advance_welcome() is StartupPhase.UID_INPUT
    conn = session.submit_uid()
    assert conn.status is ConnectionStatus.CONNECTED
    assert conn.remote_available is True
    assert "super-secret-uid-8888" not in conn.uid_masked
    assert session.phase is StartupPhase.UID_VERIFIED

    emitted: list[InitStep] = []
    ws = session.initialize(on_step=emitted.append, load_plugins=True)
    assert session.phase is StartupPhase.MODE_SELECT
    assert fake.fetch_calls == [] and fake.async_fetch_calls == []
    assert any(s.id == "cache" and s.status is StepStatus.DONE for s in emitted)
    assert all(s.status in (StepStatus.DONE, StepStatus.WARNING) for s in session.steps)

    # Privacy invariant: raw UID never appears in snapshot or session log
    snap = ws.snapshot()
    assert "super-secret-uid-8888" not in snap.connection.uid_masked
    ws.record("command", "auth super-secret-uid-8888", mode="cli")
    assert all("super-secret-uid-8888" not in e.command for e in ws.history().entries)


def test_startup_rejected_allows_retry(tmp_path: Path):
    fake = FakeColibriAdapter(
        uid_results=[
            UidCheckResult(ApiCheckStatus.REJECTED, "UID rejected: 403"),
            UidCheckResult(ApiCheckStatus.VERIFIED, "UID validated"),
        ]
    )
    session = StartupSession(client=fake, clipboard=MemoryClipboardAdapter(), data_dir=tmp_path)
    session.advance_welcome()

    first = session.submit_uid("bad-uid")
    assert first.status is ConnectionStatus.UID_REJECTED
    assert session.phase is StartupPhase.UID_INPUT
    with pytest.raises(InvalidTransitionError):
        session.initialize()

    second = session.submit_uid("good-uid")
    assert second.status is ConnectionStatus.CONNECTED
    assert session.phase is StartupPhase.UID_VERIFIED


def test_startup_offline_with_cache_is_never_connected(tmp_path: Path):
    _seed_cache(tmp_path)
    fake = FakeColibriAdapter(
        uid_results=[UidCheckResult(ApiCheckStatus.UNREACHABLE, "Could not reach Astro-COLIBRI")]
    )
    session = StartupSession(client=fake, clipboard=MemoryClipboardAdapter(), data_dir=tmp_path)
    session.advance_welcome()
    conn = session.submit_uid("offline-uid")

    assert conn.status is ConnectionStatus.OFFLINE_CACHED
    assert conn.remote_available is False
    assert session.phase is StartupPhase.CACHE_AVAILABLE

    # Must explicitly confirm continue_offline before initialize
    with pytest.raises(InvalidTransitionError):
        session.initialize()

    assert session.continue_offline() is StartupPhase.INITIALIZING
    ws = session.initialize(load_plugins=False)
    assert ws.snapshot().connection.status is ConnectionStatus.OFFLINE_CACHED
    assert ws.snapshot().counts.events == 2
    assert any(s.id == "connection" and s.status is StepStatus.WARNING for s in session.steps)


def test_startup_offline_without_cache_blocks_continue_offline(tmp_path: Path):
    fake = FakeColibriAdapter(
        uid_results=[UidCheckResult(ApiCheckStatus.UNREACHABLE, "Could not reach Astro-COLIBRI")]
    )
    session = StartupSession(client=fake, clipboard=MemoryClipboardAdapter(), data_dir=tmp_path)
    session.advance_welcome()
    conn = session.submit_uid("offline-uid")

    assert conn.status is ConnectionStatus.OFFLINE_NO_CACHE
    assert conn.can_enter_workspace is False
    assert session.phase is StartupPhase.NO_CACHE

    with pytest.raises(InvalidTransitionError):
        session.continue_offline()


# ── 3. CLI routing & one-shot regression ──────────────────────────────────────


def test_resolve_launch_plan_non_tty_and_modes():
    non_tty = resolve_launch_plan(
        uid=None, mode=None, has_subcommand=False, env=LaunchEnv(is_tty=False, env_uid=None)
    )
    assert non_tty.action == "non_tty_notice"

    wizard = resolve_launch_plan(
        uid="u1", mode=None, has_subcommand=False, env=LaunchEnv(is_tty=True, env_uid="u2")
    )
    assert wizard.action == "wizard"
    assert wizard.prefilled_uid == "u1"
    assert wizard.uid_source is UidSource.CLI_ARG

    direct_cli = resolve_launch_plan(
        uid=None, mode="cli", has_subcommand=False, env=LaunchEnv(is_tty=True, env_uid="u2")
    )
    assert direct_cli.action == "direct_cli"

    direct_tui = resolve_launch_plan(
        uid=None, mode="tui", has_subcommand=False, env=LaunchEnv(is_tty=True, env_uid="u2")
    )
    assert direct_tui.action == "direct_tui"


def test_cli_interactive_wizard_and_modes_and_non_tty(tmp_path: Path):
    _seed_cache(tmp_path)
    runner = CliRunner()

    # Bare `acolibri` in TTY -> runs wizard -> launches TUI
    deps, _client, launcher = _make_deps(tmp_path, is_tty=True, env_uid="env-uid")
    res = runner.invoke(create_cli_app(deps), [])
    assert res.exit_code == 0
    assert len(launcher.wizard_calls) == 1
    assert launcher.wizard_calls[0]["prefilled_uid"] == "env-uid"
    assert len(launcher.tui_launches) == 1

    # `acolibri --uid explicit` -> prefill from CLI_ARG
    deps, _client, launcher = _make_deps(
        tmp_path, is_tty=True, env_uid="env-uid", launcher=RecordingModeLauncher(wizard_choice="cli")
    )
    res = runner.invoke(create_cli_app(deps), ["--uid", "explicit-uid"])
    assert res.exit_code == 0
    assert launcher.wizard_calls[0]["uid_source"] is UidSource.CLI_ARG
    assert len(launcher.cli_launches) == 1

    # `acolibri --mode cli` with env UID -> skips wizard and enters CLI directly
    deps, _client, launcher = _make_deps(tmp_path, is_tty=True, env_uid="env-uid")
    res = runner.invoke(create_cli_app(deps), ["--mode", "cli"])
    assert res.exit_code == 0
    assert launcher.wizard_calls == []
    assert len(launcher.cli_launches) == 1

    # `acolibri --mode tui` with env UID -> skips wizard and enters TUI directly
    deps, _client, launcher = _make_deps(tmp_path, is_tty=True, env_uid="env-uid")
    res = runner.invoke(create_cli_app(deps), ["--mode", "tui"])
    assert res.exit_code == 0
    assert launcher.wizard_calls == []
    assert len(launcher.tui_launches) == 1

    # Explicit `acolibri repl` and `acolibri tui`
    deps, _client, launcher = _make_deps(tmp_path, is_tty=True, env_uid="env-uid")
    assert runner.invoke(create_cli_app(deps), ["repl"]).exit_code == 0
    assert len(launcher.cli_launches) == 1

    deps, _client, launcher = _make_deps(tmp_path, is_tty=True, env_uid="env-uid")
    assert runner.invoke(create_cli_app(deps), ["tui"]).exit_code == 0
    assert len(launcher.tui_launches) == 1

    # Non-TTY bare `acolibri`: never invokes wizard or hangs
    deps, _client, launcher = _make_deps(tmp_path, is_tty=False)
    res = runner.invoke(create_cli_app(deps), [])
    assert res.exit_code == 0
    assert launcher.wizard_calls == []
    assert launcher.cli_launches == []
    assert launcher.tui_launches == []


def test_cli_existing_one_shot_commands_remain_compatible(tmp_path: Path):
    _seed_cache(tmp_path)
    runner = CliRunner()
    deps, fake_client, _launcher = _make_deps(tmp_path, is_tty=False, env_uid="one-shot-uid")
    cli_app = create_cli_app(deps)

    assert runner.invoke(cli_app, ["stats"]).exit_code == 0
    assert runner.invoke(cli_app, ["tree"]).exit_code == 0
    assert runner.invoke(cli_app, ["list"]).exit_code == 0
    assert runner.invoke(cli_app, ["list", "grb"]).exit_code == 0
    assert runner.invoke(cli_app, ["show", "GRB 260101A"]).exit_code == 0
    assert runner.invoke(cli_app, ["schema"]).exit_code == 0
    assert runner.invoke(cli_app, ["help"]).exit_code == 0

    upd = runner.invoke(cli_app, ["update", "--days", "30"])
    assert upd.exit_code == 0
    assert len(fake_client.fetch_calls) == 1
    assert fake_client.fetch_calls[0]["days"] == 30


# ── 4. Textual StartupWizardApp Pilot end-to-end tests ────────────────────────


def test_wizard_pilot_happy_path_mask_toggle_retry_and_mode_select(tmp_path: Path):
    _seed_cache(tmp_path)
    fake = FakeColibriAdapter(
        uid_results=[
            UidCheckResult(ApiCheckStatus.REJECTED, "UID rejected: 401"),
            UidCheckResult(ApiCheckStatus.VERIFIED, "UID validated"),
        ]
    )
    session = StartupSession(client=fake, clipboard=MemoryClipboardAdapter(), data_dir=tmp_path)
    wizard = StartupWizardApp(session)

    async def _run():
        async with wizard.run_test(size=(100, 32)) as pilot:
            await pilot.pause()
            assert isinstance(wizard.screen, WelcomeScreen)

            # Screen 01 -> Screen 02
            await pilot.click("#btn-continue")
            await pilot.pause()
            assert isinstance(wizard.screen, CredentialsScreen)

            # Password masked by default, toggle shows and hides cleanly
            uid_inp = wizard.screen.query_one("#uid-input", Input)
            assert uid_inp.password is True
            await pilot.click("#btn-toggle-uid")
            await pilot.pause(0.25)
            assert uid_inp.password is False
            await pilot.click("#btn-toggle-uid")
            await pilot.pause(0.25)
            assert uid_inp.password is True

            # Empty UID prevented
            await pilot.click("#btn-connect")
            await pilot.pause(0.25)
            assert fake.validate_calls == []

            # Rejected UID stays on CredentialsScreen for retry
            uid_inp.value = "wrong-uid"
            await pilot.click("#btn-connect")
            await pilot.pause(0.25)
            assert isinstance(wizard.screen, CredentialsScreen)
            assert session.connection.status is ConnectionStatus.UID_REJECTED

            # Valid UID -> Screen 03 Initialization -> Screen 04 Mode Select
            uid_inp.value = "valid-uid-1234"
            await pilot.click("#btn-connect")
            await pilot.pause(0.3)
            assert isinstance(wizard.screen, ModeSelectScreen)

            # Choose TUI Mode
            await pilot.click("#btn-mode-tui")
            await pilot.pause()
        return wizard.return_value

    result = asyncio.run(_run())
    assert result is not None
    ws, mode = result
    assert mode == "tui"
    assert ws.snapshot().connection.status is ConnectionStatus.CONNECTED
    assert fake.fetch_calls == []


def test_wizard_pilot_offline_cached_chooses_cli_mode(tmp_path: Path):
    _seed_cache(tmp_path)
    fake = FakeColibriAdapter(
        uid_results=[UidCheckResult(ApiCheckStatus.UNREACHABLE, "Could not reach Astro-COLIBRI")]
    )
    session = StartupSession(
        client=fake,
        clipboard=MemoryClipboardAdapter(),
        data_dir=tmp_path,
        env_uid="cached-user-uid",
    )
    wizard = StartupWizardApp(session)

    async def _run():
        async with wizard.run_test(size=(100, 32)) as pilot:
            await pilot.pause()
            await pilot.click("#btn-continue")
            await pilot.pause()
            assert "COLIBRI_UID" in str(wizard.screen.query_one("#uid-source-hint", Static).render())

            await pilot.click("#btn-connect")
            await pilot.pause(0.15)
            assert isinstance(wizard.screen, CredentialsScreen)
            assert session.connection.status is ConnectionStatus.OFFLINE_CACHED
            assert wizard.screen.query_one("#btn-continue-offline", Button).disabled is False

            await pilot.click("#btn-continue-offline")
            await pilot.pause(0.2)
            assert isinstance(wizard.screen, ModeSelectScreen)
            strip = str(wizard.screen.query_one("#mode-status-strip", Static).render())
            assert "OFFLINE" in strip
            assert "CONNECTED" not in strip

            await pilot.click("#btn-mode-cli")
            await pilot.pause()
        return wizard.return_value

    result = asyncio.run(_run())
    assert result is not None
    ws, mode = result
    assert mode == "cli"
    assert ws.snapshot().connection.status is ConnectionStatus.OFFLINE_CACHED


def test_wizard_pilot_offline_no_cache_and_escape_exit(tmp_path: Path):
    fake = FakeColibriAdapter(
        uid_results=[UidCheckResult(ApiCheckStatus.UNREACHABLE, "Could not reach Astro-COLIBRI")]
    )
    session = StartupSession(client=fake, clipboard=MemoryClipboardAdapter(), data_dir=tmp_path)
    wizard = StartupWizardApp(session)

    async def _run():
        async with wizard.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            await pilot.click("#btn-continue")
            await pilot.pause()
            wizard.screen.query_one("#uid-input", Input).value = "any-uid"
            await pilot.click("#btn-connect")
            await pilot.pause(0.15)
            assert session.connection.status is ConnectionStatus.OFFLINE_NO_CACHE
            assert wizard.screen.query_one("#btn-continue-offline", Button).disabled is True
            await pilot.click("#btn-offline-exit")
            await pilot.pause()
        return wizard.return_value

    assert asyncio.run(_run()) is None
    assert session.phase is StartupPhase.EXITED


def test_wizard_pilot_escape_exits_cleanly(tmp_path: Path):
    session = StartupSession(
        client=FakeColibriAdapter(),
        clipboard=MemoryClipboardAdapter(),
        data_dir=tmp_path,
    )
    wizard = StartupWizardApp(session)

    async def _run():
        async with wizard.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            await pilot.press("escape")
            await pilot.pause()
        return wizard.return_value

    assert asyncio.run(_run()) is None
    assert session.phase is StartupPhase.EXITED


def test_animated_banner_random_selection_and_particle_rain_and_switch(tmp_path: Path):
    import random

    from acolibri.tui.widgets.animated_banner import (
        BANNER_THEMES,
        AnimatedBanner,
        choose_banner_theme,
        render_constellation_frame,
        render_particle_rain_frame,
    )

    assert set(BANNER_THEMES.keys()) == {"constellation", "particle-rain"}

    # Random selection across multiple startups produces both themes
    rng = random.Random(42)
    picked = {choose_banner_theme(rng=rng) for _ in range(20)}
    assert picked == {"constellation", "particle-rain"}

    # Both renderers produce bounded <= 80-col frames cleanly across ticks
    for tick in (0, 8, 30):
        c_plain = render_constellation_frame("ACOLIBRI", tick=tick).plain
        r_plain = render_particle_rain_frame("ACOLIBRI", tick=tick).plain
        assert max(len(line) for line in c_plain.splitlines()) <= 78
        assert max(len(line) for line in r_plain.splitlines()) <= 78

    # WelcomeScreen starts with a valid theme and 't' cycles live between themes
    session = StartupSession(
        client=FakeColibriAdapter(),
        clipboard=MemoryClipboardAdapter(),
        data_dir=tmp_path,
    )
    wizard = StartupWizardApp(session)

    async def _run():
        async with wizard.run_test(size=(100, 32)) as pilot:
            await pilot.pause()
            banner = wizard.screen.query_one("#welcome-logo", AnimatedBanner)
            first_theme = banner.theme_id
            assert first_theme in BANNER_THEMES
            await pilot.press("t")
            await pilot.pause()
            assert banner.theme_id != first_theme
            await pilot.press("t")
            await pilot.pause()
            assert banner.theme_id == first_theme

    asyncio.run(_run())
