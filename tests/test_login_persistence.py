"""Tests for one-time vs. keep-me-logged-in (saved local) Astro-COLIBRI login."""

from __future__ import annotations

import asyncio
import json
import os
import stat
from pathlib import Path

from rich.console import Console
from textual.widgets import Button, Input, RadioButton
from typer.testing import CliRunner

from acolibri import storage
from acolibri.cli import AppDependencies, create_cli_app
from acolibri.ports import ApiCheckStatus, ConnectionStatus, UidCheckResult, UidSource
from acolibri.startup import LaunchEnv, StartupSession, resolve_uid_precedence
from acolibri.tui.wizard import CredentialsScreen, ModeSelectScreen, StartupWizardApp, WelcomeScreen
from tests.fakes import FakeColibriAdapter, MemoryClipboardAdapter, RecordingModeLauncher

SAMPLE = [{"source_name": "GRB 260101A", "type": "grb", "time": "2026-01-01T12:00:00Z"}]


def _seed(tmp_path: Path) -> None:
    (tmp_path / "cache.json").write_text(json.dumps(SAMPLE), encoding="utf-8")


def test_storage_save_load_clear_uid_with_owner_only_permissions(tmp_path: Path):
    assert storage.load_saved_uid(tmp_path) is None
    path = storage.save_uid("  secret-uid-1234  ", data_dir=tmp_path)
    assert path == tmp_path / ".credentials.json"
    assert storage.load_saved_uid(tmp_path) == "secret-uid-1234"
    if os.name == "posix":
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert not list(tmp_path.glob(".credentials.*.tmp"))
    assert storage.clear_saved_uid(tmp_path) is True
    assert storage.clear_saved_uid(tmp_path) is False
    assert storage.load_saved_uid(tmp_path) is None

    # Corrupt file is ignored safely
    (tmp_path / ".credentials.json").write_text("{not json", encoding="utf-8")
    assert storage.load_saved_uid(tmp_path) is None


def test_uid_precedence_cli_env_saved_none():
    assert resolve_uid_precedence("cli", "env", "saved") == ("cli", UidSource.CLI_ARG)
    assert resolve_uid_precedence(None, "env", "saved") == ("env", UidSource.ENV)
    assert resolve_uid_precedence(None, None, "saved") == ("saved", UidSource.SAVED_LOCAL)
    assert resolve_uid_precedence(None, None, None) == (None, UidSource.NONE)


def test_session_one_time_login_never_writes_disk(tmp_path: Path):
    _seed(tmp_path)
    session = StartupSession(client=FakeColibriAdapter(), clipboard=MemoryClipboardAdapter(), data_dir=tmp_path)
    session.advance_welcome()
    conn = session.submit_uid("one-time-uid", remember=False)
    assert conn.status is ConnectionStatus.CONNECTED
    assert conn.uid_persisted is False
    assert not (tmp_path / ".credentials.json").exists()


def test_session_remember_persists_only_verified_uid(tmp_path: Path):
    _seed(tmp_path)
    fake = FakeColibriAdapter(
        uid_results=[
            UidCheckResult(ApiCheckStatus.REJECTED, "rejected"),
            UidCheckResult(ApiCheckStatus.UNREACHABLE, "Could not reach"),
            UidCheckResult(ApiCheckStatus.VERIFIED, "ok"),
        ]
    )
    session = StartupSession(client=fake, clipboard=MemoryClipboardAdapter(), data_dir=tmp_path)
    session.advance_welcome()

    assert session.submit_uid("bad-uid", remember=True).status is ConnectionStatus.UID_REJECTED
    assert not session.has_saved_login

    session.retry_uid()
    offline = session.submit_uid("offline-uid", remember=True)
    assert offline.status is ConnectionStatus.OFFLINE_CACHED
    assert not session.has_saved_login
    assert "not saved" in offline.message

    session.retry_uid()
    ok = session.submit_uid("good-uid", remember=True)
    assert ok.status is ConnectionStatus.CONNECTED
    assert ok.uid_persisted is True
    assert session.uid_source is UidSource.SAVED_LOCAL
    assert storage.load_saved_uid(tmp_path) == "good-uid"

    # Next launch picks up the saved login automatically
    next_session = StartupSession(client=FakeColibriAdapter(), clipboard=MemoryClipboardAdapter(), data_dir=tmp_path)
    assert next_session.prefilled_uid == "good-uid"
    assert next_session.uid_source is UidSource.SAVED_LOCAL

    # Env var still overrides the saved login
    env_session = StartupSession(
        client=FakeColibriAdapter(), clipboard=MemoryClipboardAdapter(), data_dir=tmp_path, env_uid="env-uid"
    )
    assert env_session.uid_source is UidSource.ENV

    # Forgetting keeps current in-memory session usable
    assert next_session.clear_saved_login() is True
    assert next_session.uid_source is UidSource.NONE or next_session.uid_source is UidSource.INPUT
    assert not (tmp_path / ".credentials.json").exists()


def test_workspace_reconnect_remember_and_clear(tmp_path: Path):
    _seed(tmp_path)
    session = StartupSession(client=FakeColibriAdapter(), clipboard=MemoryClipboardAdapter(), data_dir=tmp_path)
    session.advance_welcome()
    session.submit_uid("first-uid")
    ws = session.initialize(load_plugins=False)
    assert ws.snapshot().connection.uid_persisted is False

    conn = ws.reconnect("second-uid-5555", remember=True)
    assert conn.status is ConnectionStatus.CONNECTED
    assert conn.uid_persisted is True
    assert conn.uid_source is UidSource.SAVED_LOCAL
    assert storage.load_saved_uid(tmp_path) == "second-uid-5555"
    assert all("second-uid-5555" not in e.details for e in ws.history().entries)

    assert ws.clear_saved_login() is True
    assert ws.snapshot().connection.uid_persisted is False
    assert ws.snapshot().connection.status is ConnectionStatus.CONNECTED


def test_cli_saved_login_used_for_direct_mode_and_logout(tmp_path: Path):
    _seed(tmp_path)
    storage.save_uid("saved-uid-7777", data_dir=tmp_path)
    fake = FakeColibriAdapter(latest_events=SAMPLE)
    launcher = RecordingModeLauncher()
    deps = AppDependencies(
        client=fake,
        clipboard=MemoryClipboardAdapter(),
        launcher=launcher,
        data_dir=tmp_path,
        env=LaunchEnv(is_tty=True, env_uid=None, saved_uid="saved-uid-7777"),
        console=Console(force_terminal=False, color_system=None),
    )
    runner = CliRunner()
    app = create_cli_app(deps)

    # `acolibri --mode cli` skips the wizard thanks to the saved login
    assert runner.invoke(app, ["--mode", "cli"]).exit_code == 0
    assert launcher.wizard_calls == []
    assert len(launcher.cli_launches) == 1
    assert fake.validate_calls[-1] == "saved-uid-7777"

    # One-shot update reuses the saved login
    assert runner.invoke(app, ["update", "--days", "7"]).exit_code == 0
    assert fake.fetch_calls[-1]["uid"] == "saved-uid-7777"

    res = runner.invoke(app, ["logout"])
    assert res.exit_code == 0
    assert "Cleared" in res.output
    assert not (tmp_path / ".credentials.json").exists()
    assert "No saved local login" in runner.invoke(app, ["logout"]).output


def test_wizard_remember_choice_then_quick_sign_in_next_launch(tmp_path: Path):
    _seed(tmp_path)

    # Launch 1: choose "Keep me logged in"
    session = StartupSession(client=FakeColibriAdapter(), clipboard=MemoryClipboardAdapter(), data_dir=tmp_path)
    wizard = StartupWizardApp(session)

    async def _first():
        async with wizard.run_test(size=(110, 40)) as pilot:
            await pilot.pause()
            await pilot.click("#btn-continue")
            await pilot.pause()
            scr = wizard.screen
            assert isinstance(scr, CredentialsScreen)
            assert scr.query_one("#login-once", RadioButton).value is True
            assert "hidden" in scr.query_one("#btn-forget-login", Button).classes
            scr.query_one("#login-remember", RadioButton).value = True
            scr.query_one("#uid-input", Input).value = "remember-me-uid"
            await pilot.click("#btn-connect")
            await pilot.pause(0.4)
            assert isinstance(wizard.screen, ModeSelectScreen)

    asyncio.run(_first())
    assert storage.load_saved_uid(tmp_path) == "remember-me-uid"

    # Launch 2: Welcome shows quick sign-in and auto-validates without typing
    fake2 = FakeColibriAdapter()
    session2 = StartupSession(client=fake2, clipboard=MemoryClipboardAdapter(), data_dir=tmp_path)
    wizard2 = StartupWizardApp(session2)

    async def _second():
        async with wizard2.run_test(size=(110, 40)) as pilot:
            await pilot.pause()
            assert isinstance(wizard2.screen, WelcomeScreen)
            assert wizard2.screen.query_one("#btn-welcome-other-uid", Button) is not None
            await pilot.click("#btn-continue")
            await pilot.pause(0.5)
            assert isinstance(wizard2.screen, ModeSelectScreen)

    asyncio.run(_second())
    assert fake2.validate_calls == ["remember-me-uid"]


def test_wizard_one_time_choice_removes_saved_login_and_forget_button(tmp_path: Path):
    _seed(tmp_path)
    storage.save_uid("old-saved-uid", data_dir=tmp_path)

    session = StartupSession(client=FakeColibriAdapter(), clipboard=MemoryClipboardAdapter(), data_dir=tmp_path)
    wizard = StartupWizardApp(session)

    async def _run():
        async with wizard.run_test(size=(110, 40)) as pilot:
            await pilot.pause()
            await pilot.click("#btn-welcome-other-uid")
            await pilot.pause()
            scr = wizard.screen
            assert isinstance(scr, CredentialsScreen)
            assert scr.query_one("#uid-input", Input).value == ""
            assert scr.query_one("#login-remember", RadioButton).value is True

            # Forget button deletes saved login immediately
            await pilot.click("#btn-forget-login")
            await pilot.pause(0.2)
            assert not (tmp_path / ".credentials.json").exists()
            assert scr.query_one("#login-once", RadioButton).value is True

            scr.query_one("#uid-input", Input).value = "fresh-one-time-uid"
            await pilot.click("#btn-connect")
            await pilot.pause(0.4)
            assert isinstance(wizard.screen, ModeSelectScreen)

    asyncio.run(_run())
    assert not (tmp_path / ".credentials.json").exists()

    # One-time choice with an existing saved login removes it after validation
    storage.save_uid("old-saved-uid", data_dir=tmp_path)
    session2 = StartupSession(client=FakeColibriAdapter(), clipboard=MemoryClipboardAdapter(), data_dir=tmp_path)
    wizard2 = StartupWizardApp(session2)

    async def _run2():
        async with wizard2.run_test(size=(110, 40)) as pilot:
            await pilot.pause()
            await pilot.click("#btn-welcome-other-uid")
            await pilot.pause()
            scr = wizard2.screen
            scr.query_one("#login-once", RadioButton).value = True
            scr.query_one("#uid-input", Input).value = "another-uid"
            await pilot.click("#btn-connect")
            await pilot.pause(0.4)
            assert isinstance(wizard2.screen, ModeSelectScreen)

    asyncio.run(_run2())
    assert not (tmp_path / ".credentials.json").exists()
