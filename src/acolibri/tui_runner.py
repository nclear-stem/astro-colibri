"""
Standalone launcher for Astro-Colibri Textual TUI.
Runs in its own process to avoid terminal/event-loop conflicts with the REPL.

Usage: python3 tui_runner.py --mode schema|stats|list --events /path/to/events.json
"""

import argparse
import json
import sys
from pathlib import Path

from acolibri.models import Event, normalize_events
from acolibri.tui import AstroTUIApp


def main() -> None:
    """Parse CLI arguments and launch the Textual TUI application."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", required=True, choices=["schema", "stats", "list"])
    parser.add_argument("--events", required=True, type=Path)
    args = parser.parse_args()

    raw_events: list[dict] = (
        json.loads(args.events.read_text()) if args.events.exists() else []
    )
    events = normalize_events(raw_events)

    app = AstroTUIApp(events=events, mode=args.mode)
    app.run()


if __name__ == "__main__":
    """Entry point when run as a standalone script."""
    main()
