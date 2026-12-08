"""Standalone launcher for the Astro-Colibri Textual TUI.

Runs in its own process to avoid terminal/event-loop conflicts when spawned
from the prompt-toolkit REPL, while also supporting direct standalone startup.

Usage:
    python3 tui_runner.py --mode dashboard [--data-dir PATH] [--connection-status STATUS]
    python3 tui_runner.py --mode schema|stats|list --events /path/to/events.json
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

from acolibri._paths import DATA_DIR
from acolibri.ports import ConnectionStatus, SessionHandoff, UidSource
from acolibri.startup import StartupSession
from acolibri.tui import AstroTUIApp


def build_parser() -> argparse.ArgumentParser:
    """Create the argument parser for ``tui_runner.py``."""
    parser = argparse.ArgumentParser(description="Astro-Colibri Textual TUI runner")
    parser.add_argument("--mode", "--view", dest="mode", default="dashboard")
    parser.add_argument("--events", type=Path, default=None, help="Optional legacy events JSON file.")
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR, help="Workspace data directory.")
    parser.add_argument(
        "--connection-status",
        default=ConnectionStatus.UNCHECKED.value,
        choices=[status.value for status in ConnectionStatus],
        help="Connection status handed off from startup/REPL.",
    )
    parser.add_argument(
        "--uid-source",
        default=UidSource.ENV.value,
        choices=[src.value for src in UidSource],
        help="Source of the COLIBRI_UID passed via environment.",
    )
    return parser


def main(argv: list[str] | None = None) -> None:
    """Parse arguments, reconstruct Workspace from handoff, and launch the Textual TUI."""
    args = build_parser().parse_args(argv)
    uid = os.getenv("COLIBRI_UID")
    uid_source = UidSource(args.uid_source) if uid else UidSource.NONE
    handoff = SessionHandoff(
        uid=uid,
        uid_source=uid_source,
        connection_status=ConnectionStatus(args.connection_status),
        data_dir=args.data_dir,
    )
    workspace = StartupSession.from_handoff(handoff, events_path=args.events)
    app = AstroTUIApp(workspace=workspace, mode=args.mode)
    app.run()


if __name__ == "__main__":
    main()
