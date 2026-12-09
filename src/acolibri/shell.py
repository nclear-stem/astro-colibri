"""Interactive shell for the Astro-Colibri CLI application."""

import json
import os
import shlex
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

from prompt_toolkit import PromptSession
from prompt_toolkit.auto_suggest import AutoSuggestFromHistory
from prompt_toolkit.completion import WordCompleter
from prompt_toolkit.formatted_text import HTML
from prompt_toolkit.history import FileHistory
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from .client import async_fetch_latest, cone_search, fetch_latest, validate_uid
from .commands import COMMANDS
from .export import export_events
from .filters import EventFilter, by_field, by_field_contains, by_type, filter_events
from .models import Event, normalize_events
from .observer import ObserverLocation, clear_observer, load_observer, save_observer
from .renderers import (
    render_advanced_stats,
    render_banner,
    render_error,
    render_event_detail,
    render_event_table,
    render_help,
    render_mode_hint,
    render_schema,
    render_stats,
    render_status,
    render_tree,
    render_type_list,
)
from .storage import (
    clear_saved_uid,
    delete_saved_filter,
    list_session_logs,
    load,
    load_saved_uid,
    load_session_log,
    load_saved_filters,
    save,
    save_filter,
    save_session_log,
    save_uid,
)
from .taxonomy import taxonomy
from ._paths import DATA_DIR
from .ports import ConnectionStatus, SessionHandoff, UidSource
from .util import cached_events, find_event
from .workspace import Workspace


class AstroShell:
    """Interactive REPL shell for querying, browsing, and exporting astronomical transient events.

    Manages mode switching, command routing, session logging, background tasks,
    plugin hooks, and TUI subprocess launching.
    """
    def __init__(
        self,
        console: Console,
        uid: str | None = None,
        workspace: Workspace | None = None,
    ):
        """Initialize the shell with console, UID, optional workspace, completers, and hook system."""
        self.console = console
        self.workspace = workspace
        self._data_dir = workspace.handoff().data_dir if workspace is not None else DATA_DIR
        self.uid = uid or (workspace.handoff().uid if workspace is not None else None)
        self._preauthenticated = (
            workspace is not None
            and workspace.handoff().connection_status
            in (ConnectionStatus.CONNECTED, ConnectionStatus.OFFLINE_CACHED)
        )
        self.mode = "acolibri"
        self.running = True
        self.session_log = []
        self.list_cursor = 0
        self.last_list_events: list[Event] = []
        self._history_file = self._data_dir / ".repl_history"
        self._history_file.parent.mkdir(parents=True, exist_ok=True)
        self._session = PromptSession(
            history=FileHistory(str(self._history_file)),
            auto_suggest=AutoSuggestFromHistory(),
        )
        self._completers = self._build_completers()
        self._background_task: dict | None = None
        self._plugin_manager = workspace.plugins if workspace is not None else None
        self._hooks: dict[str, list] = {"before_command": [], "after_command": [], "on_startup": []}

    def _build_completers(self) -> dict[str, WordCompleter]:
        """Build tab-completion word lists for each shell mode."""
        acolibri_words = ["schema", "stats", "list", "tree", "show", "update", "filter", "export", "save", "cone-search", "observer", "query", "bg", "tui", "log", "history", "logout", "quit", "help", "?"]
        schema_words = ["back", "exit", "refresh"] + acolibri_words
        stats_words = ["back", "exit", "refresh"] + acolibri_words
        list_words = ["back", "exit", "refresh", "j", "down", "next", "k", "up", "prev", "open", "show"] + acolibri_words
        help_words = ["back", "exit", "refresh"] + acolibri_words
        return {
            "acolibri": WordCompleter(acolibri_words, ignore_case=True),
            "schema": WordCompleter(schema_words, ignore_case=True),
            "stats": WordCompleter(stats_words, ignore_case=True),
            "list": WordCompleter(list_words, ignore_case=True),
            "help": WordCompleter(help_words, ignore_case=True),
        }

    def _render_prompt(self) -> HTML:
        """Render the mode-colored prompt string."""
        styles = {
            "acolibri": "ansibrightgreen",
            "schema": "ansibrightcyan",
            "stats": "ansibrightmagenta",
            "list": "ansibrightyellow",
            "help": "ansibrightblue",
        }
        color = styles.get(self.mode, "ansibrightgreen")
        return HTML(f"<{color}>{self.mode}> </{color}>")

    def run(self) -> None:
        """Start the main REPL loop: authenticate, show banner, then process commands."""
        if not self.authenticate():
            return

        from . import __version__
        render_banner(self.console, version=__version__)

        self.init_plugin_manager()
        self.run_hooks("on_startup")

        while self.running:
            try:
                line = self._session.prompt(
                    self._render_prompt,
                    completer=self._completers[self.mode],
                )
            except (EOFError, KeyboardInterrupt):
                self.console.print()
                self.handle_quit()
                break

            line = line.strip()

            if not line:
                continue

            self.log_command(line)
            self.run_hooks("before_command", line)
            try:
                self.dispatch(line)
                self.run_hooks("after_command", line, None)
            except Exception as exc:
                render_error(self.console, f"Unhandled error: {exc}")
                self.log_error(f"Unhandled exception: {exc}")
                self.run_hooks("after_command", line, exc)

    def authenticate(self) -> bool:
        """Prompt for and validate the Astro-Colibri UID, or return False to quit."""
        if self._preauthenticated and self.workspace is not None:
            handoff = self.workspace.handoff()
            if handoff.uid:
                self.uid = handoff.uid
                os.environ["COLIBRI_UID"] = handoff.uid
            if handoff.connection_status is ConnectionStatus.OFFLINE_CACHED:
                render_status(
                    self.console,
                    handoff.connection_message or "Offline mode: continuing with local cache.",
                    "yellow",
                )
            else:
                render_status(self.console, "UID validated successfully")
            return True

        uid = self.uid or os.getenv("COLIBRI_UID") or load_saved_uid(data_dir=self._data_dir)
        entered_interactively = False

        while not uid:
            uid = self.console.input("Astro-Colibri UID: ").strip()
            entered_interactively = True

            if uid.lower() == "quit":
                return False

        while True:
            with self.console.status("[bold yellow]Validating UID..."):
                ok, message = validate_uid(uid)

            if ok:
                self.uid = uid
                os.environ["COLIBRI_UID"] = uid

                if "Could not reach" in message:
                    render_status(self.console, message, "yellow")
                else:
                    render_status(self.console, "UID validated successfully")
                    if entered_interactively:
                        remember = self.console.input(
                            "Remember login on this machine? [y/N]: "
                        ).strip().lower()
                        if remember in ("y", "yes"):
                            save_uid(uid, data_dir=self._data_dir)
                            render_status(self.console, "Saved local login (0600 permissions).")

                return True

            render_error(self.console, message)
            uid = self.console.input("Astro-Colibri UID: ").strip()
            entered_interactively = True

            if uid.lower() == "quit":
                return False

    def dispatch(self, line: str) -> None:
        """Parse and route a command line to the appropriate handler based on current mode."""
        if line == "?":
            self.enter_help_mode()
            return

        try:
            tokens = shlex.split(line)
        except ValueError as error:
            render_error(self.console, f"Could not parse command: {error}")
            self.log_error(f"Parse error: {error}")
            return

        if not tokens:
            return

        command = tokens[0].lower()
        args = tokens[1:]

        if command == "quit":
            self.handle_quit()
            return

        if command == "help":
            self.enter_help_mode()
            return

        if command == "tui":
            self.handle_tui(args)
            return

        handlers = {
            "acolibri": self.handle_acolibri,
            "schema": self.handle_schema_mode,
            "stats": self.handle_stats_mode,
            "list": self.handle_list_mode,
            "help": self.handle_help,
        }

        handlers[self.mode](command, args)

    def handle_acolibri(self, command: str, args: list[str]) -> None:
        """Handle commands in the default acolibri mode (schema, stats, list, tree, show, update, etc.)."""
        if command == "schema":
            self._set_mode("schema")
            events = self.load_events()
            render_schema(self.console, taxonomy.get_schema(events), taxonomy.get_schema_with_counts(events))
            return

        if command == "stats":
            self._set_mode("stats")
            render_advanced_stats(self.console, self.load_events())
            return

        if command == "list":
            if args:
                render_type_list(self.console, self.load_events(), args[0], self.parse_limit(args[1:]))
            else:
                self._set_mode("list")
                self.render_list_browser()
            return

        if command == "tree":
            render_tree(self.console, self.load_events())
            return

        if command == "show":
            self.show_event(args)
            return

        if command == "update":
            self.update_cache(args)
            return

        if command == "filter":
            self.handle_filter(args)
            return

        if command in ("log", "history"):
            self.show_log(args)
            return

        if command == "bg":
            self.handle_bg(args)
            return

        if command == "export":
            self.handle_export(args)
            return

        if command == "save":
            self.handle_save(args)
            return

        if command == "cone-search":
            self.handle_cone_search(args)
            return

        if command == "observer":
            self.handle_observer(args)
            return

        if command == "query":
            self.handle_query(args)
            return

        if command == "logout":
            self.handle_logout()
            return

        self.invalid(command)

    def handle_schema_mode(self, command: str, args: list[str]) -> None:
        """Handle commands while in schema mode (back/exit/refresh/schema, else fallback to acolibri)."""
        if command in ("back", "exit"):
            self._set_mode("acolibri")
            return
        if command in ("schema", "refresh"):
            events = self.load_events()
            render_schema(self.console, taxonomy.get_schema(events), taxonomy.get_schema_with_counts(events))
            return
        self.handle_acolibri(command, args)

    def handle_stats_mode(self, command: str, args: list[str]) -> None:
        """Handle commands while in stats mode (back/exit/refresh/stats, else fallback to acolibri)."""
        if command in ("back", "exit"):
            self._set_mode("acolibri")
            return
        if command in ("stats", "refresh"):
            render_advanced_stats(self.console, self.load_events())
            return
        self.handle_acolibri(command, args)

    def handle_list_mode(self, command: str, args: list[str]) -> None:
        """Handle commands while in list browser mode (navigation, open, show, back, etc.)."""
        if command in ("back", "exit"):
            self._set_mode("acolibri")
            return
        if command in ("list", "refresh"):
            self.render_list_browser()
            return
        if command in ("j", "down", "next"):
            self.move_list_cursor(1)
            return
        if command in ("k", "up", "prev"):
            self.move_list_cursor(-1)
            return
        if command == "open":
            self.open_type(self.selected_type())
            return
        if command == "show":
            self.show_from_list(args)
            return
        self.handle_acolibri(command, args)

    def handle_tui(self, args: list[str]) -> None:
        """Launch the Textual TUI workspace in an isolated subprocess."""
        valid_views = (
            "dashboard",
            "explorer",
            "search",
            "taxonomy",
            "analytics",
            "data",
            "observer",
            "tasks",
            "filters",
            "history",
            "settings",
            "help",
            "schema",
            "stats",
            "list",
        )
        subcommand = args[0].lower() if args else "dashboard"
        if subcommand not in valid_views:
            render_error(
                self.console,
                "Usage: tui [dashboard|explorer|search|taxonomy|analytics|data|observer|tasks|filters|history|schema|stats|list]",
            )
            return
        render_status(self.console, f"Launching Textual TUI ({subcommand})...", "cyan")
        self._run_tui_app(subcommand)

    @classmethod
    def spawn_tui_subprocess(cls, handoff: SessionHandoff, initial_section: str = "dashboard") -> None:
        """Spawn ``tui_runner.py`` in a PTY-isolated subprocess without leaking UID in argv."""
        runner = Path(__file__).resolve().parent / "tui_runner.py"
        src_path = str(Path(__file__).resolve().parent.parent)
        cmd = [
            sys.executable,
            str(runner),
            "--mode",
            initial_section,
            "--data-dir",
            str(handoff.data_dir),
            "--connection-status",
            handoff.connection_status.value,
            "--uid-source",
            handoff.uid_source.value,
        ]

        old_pp = os.environ.get("PYTHONPATH")
        old_uid = os.environ.get("COLIBRI_UID")
        os.environ["PYTHONPATH"] = src_path
        if handoff.uid:
            os.environ["COLIBRI_UID"] = handoff.uid
        try:
            cls._spawn_with_resize(cmd)
        finally:
            if old_pp is None:
                os.environ.pop("PYTHONPATH", None)
            else:
                os.environ["PYTHONPATH"] = old_pp
            if old_uid is None:
                os.environ.pop("COLIBRI_UID", None)
            else:
                os.environ["COLIBRI_UID"] = old_uid

    def _run_tui_app(self, mode: str) -> None:
        """Spawn the external TUI process with current connection state and cache directory."""
        if self.workspace is not None:
            handoff = self.workspace.handoff()
        else:
            handoff = SessionHandoff(
                uid=self.uid,
                uid_source=UidSource.ENV if self.uid else UidSource.NONE,
                connection_status=ConnectionStatus.CONNECTED if self.uid else ConnectionStatus.UNCHECKED,
                data_dir=self._data_dir,
            )

        try:
            self.spawn_tui_subprocess(handoff, initial_section=mode)
        except FileNotFoundError:
            render_error(self.console, "Could not find tui_runner.py")
        except Exception as exc:
            render_error(self.console, f"TUI launch failed: {exc}")

    @staticmethod
    def _spawn_with_resize(cmd: list[str]) -> None:
        """Fork a child process in a PTY, forwarding I/O and handling terminal resize signals."""
        import fcntl
        import os
        import select
        import signal
        import struct
        import termios
        import tty

        pid, master_fd = os.forkpty()
        if pid == 0:
            os.execvp(cmd[0], cmd)
            os._exit(1)

        def sigwinch(sig: int, frame: object) -> None:
            """Forward SIGWINCH to the child PTY so it receives terminal resize events."""
            try:
                sz = struct.pack("HHHH", 0, 0, 0, 0)
                result = fcntl.ioctl(sys.stdin.fileno(), termios.TIOCGWINSZ, sz)
                fcntl.ioctl(master_fd, termios.TIOCSWINSZ, result)
            except (OSError, IOError):
                pass

        old_handler = signal.signal(signal.SIGWINCH, sigwinch)
        sigwinch(None, None)

        try:
            old_tty = termios.tcgetattr(sys.stdin)
            tty.setraw(sys.stdin.fileno())
            stdin_fd = sys.stdin.fileno()
            stdout_fd = sys.stdout.fileno()
            try:
                while True:
                    try:
                        rfds, _wfds, _efds = select.select(
                            [master_fd, stdin_fd], [], []
                        )
                    except (OSError, select.error):
                        continue

                    if master_fd in rfds:
                        try:
                            data = os.read(master_fd, 65536)
                        except OSError:
                            break
                        if not data:
                            break
                        os.write(stdout_fd, data)

                    if stdin_fd in rfds:
                        try:
                            data = os.read(stdin_fd, 65536)
                        except OSError:
                            break
                        if not data:
                            break
                        os.write(master_fd, data)
            finally:
                termios.tcsetattr(sys.stdin, termios.TCSAFLUSH, old_tty)
        finally:
            signal.signal(signal.SIGWINCH, old_handler)
            os.close(master_fd)
            os.waitpid(pid, 0)

    def handle_help(self, command: str, args: list[str]) -> None:
        """Handle commands while in help mode (back/exit/refresh/help, else fallback to acolibri)."""
        if command in ("back", "exit"):
            self._set_mode("acolibri")
            return

        if command in ("help", "refresh"):
            render_help(self.console, COMMANDS)
            render_mode_hint(self.console, self.mode)
            return

        self.handle_acolibri(command, args)

    def enter_help_mode(self) -> None:
        """Switch to help mode and render the help screen."""
        self._set_mode("help")
        render_help(self.console, COMMANDS)
        render_mode_hint(self.console, self.mode)

    # ── Export ──────────────────────────────────────────────────────────────

    def handle_export(self, args: list[str]) -> None:
        """Export cached events to JSON or XML, optionally filtered by type or observatory."""
        from pathlib import Path as PPath

        fmt = "json"
        output: PPath | None = None
        event_type = None
        obs = None

        index = 0
        while index < len(args):
            key = args[index]
            if key in ("--format", "-f") and index + 1 < len(args):
                fmt = args[index + 1].lower()
                if fmt not in ("xml", "json"):
                    render_error(self.console, "Format must be xml or json")
                    return
                index += 2
            elif key in ("--output", "-o") and index + 1 < len(args):
                output = PPath(args[index + 1])
                index += 2
            elif key in ("--type", "-t") and index + 1 < len(args):
                event_type = args[index + 1]
                index += 2
            elif key in ("--obs",) and index + 1 < len(args):
                obs = args[index + 1]
                index += 2
            else:
                render_error(self.console, f"Unknown export option: {key}")
                return

        events = self.load_events()
        if event_type:
            events = [e for e in events if e.matches_type(event_type)]
        if obs:
            events = [e for e in events if e.matches("observatory", obs)]

        if not events:
            render_error(self.console, "No events match the given filters.")
            return

        result = export_events(events, fmt=fmt, output=output)
        if output:
            render_status(self.console, f"Exported {len(events)} events to {output}", "green")
        else:
            self.console.print(result[:2000])
            if len(result) > 2000:
                self.console.print("[dim]... (output truncated; use --output to write to file)[/dim]")

    # ── Save ────────────────────────────────────────────────────────────────

    def handle_save(self, args: list[str]) -> None:
        """Save selected events by index, name, or 'all' to a timestamped file in JSON or XML."""
        if not args:
            render_error(self.console, "Usage: save all | save <indices> | save <names> [--format xml|json]")
            return

        fmt = "json"
        fmt_index = -1
        for i, a in enumerate(args):
            if a in ("--format", "-f") and i + 1 < len(args):
                fmt = args[i + 1].lower()
                if fmt not in ("xml", "json"):
                    render_error(self.console, "Format must be xml or json")
                    return
                fmt_index = i
                break

        selectors = [a for i, a in enumerate(args) if i not in (fmt_index, fmt_index + 1)]
        if not selectors:
            render_error(self.console, "No selectors provided.")
            return

        events = self.load_events()
        selected: list[Event] = []

        for sel in selectors:
            if sel.lower() == "all":
                selected = events
                break
            if sel.isdigit():
                idx = int(sel) - 1
                if 0 <= idx < len(events):
                    selected.append(events[idx])
                else:
                    render_error(self.console, f"Index {sel} out of range (1-{len(events)})")
            else:
                ev = find_event(self.load_events(), sel)
                if ev:
                    selected.append(ev)
                else:
                    render_error(self.console, f"Event not found: {sel}")

        if not selected:
            render_error(self.console, "No matching events to save.")
            return

        from datetime import datetime as dt2

        DATA_DIR.mkdir(exist_ok=True)
        ts = dt2.now().strftime("%Y%m%d_%H%M%S")
        out = DATA_DIR / f"export_{ts}.{fmt}"
        export_events(selected, fmt=fmt, output=out)
        render_status(self.console, f"Saved {len(selected)} events to {out}", "green")

    # ── Cone Search ─────────────────────────────────────────────────────────

    def handle_cone_search(self, args: list[str]) -> None:
        """Perform a cone search by RA, Dec, and radius, optionally limiting by days."""
        ra = None
        dec = None
        radius = None
        days = 365

        index = 0
        while index < len(args):
            key = args[index]
            if key == "--ra" and index + 1 < len(args):
                ra = float(args[index + 1])
                index += 2
            elif key == "--dec" and index + 1 < len(args):
                dec = float(args[index + 1])
                index += 2
            elif key == "--radius" and index + 1 < len(args):
                radius = float(args[index + 1])
                index += 2
            elif key in ("--days", "-d") and index + 1 < len(args):
                days = int(args[index + 1])
                index += 2
            else:
                render_error(self.console, f"Unknown cone-search option: {key}")
                return

        if ra is None or dec is None or radius is None:
            render_error(self.console, "Usage: cone-search --ra DEG --dec DEG --radius DEG [--days N]")
            return

        with self.console.status("[bold yellow]Performing cone search..."):
            try:
                results = cone_search(ra=ra, dec=dec, radius=radius, days=days, uid=self.uid)
            except Exception as exc:
                render_error(self.console, f"Cone search failed: {exc}")
                self.log_error(f"Cone search failed: {exc}")
                return

        if results:
            events = normalize_events(results)
            render_status(self.console, f"Cone search returned {len(results)} events", "green")
            render_event_table(self.console, events, title="Cone Search Results")
            save(results)
        else:
            render_status(self.console, "Cone search returned no results.", "yellow")

    # ── Observer ────────────────────────────────────────────────────────────

    def handle_observer(self, args: list[str]) -> None:
        """Manage the observer location: show, set (--lat/--lon/--alt/--name), or clear."""
        sub = args[0] if args else "show"

        if sub == "show":
            loc = load_observer()
            if loc is None:
                render_status(self.console, "No observer location configured.", "yellow")
                return
            table = Table(title="Observer Location")
            table.add_column("Property", style="cyan")
            table.add_column("Value")
            table.add_row("Latitude", str(loc.latitude))
            table.add_row("Longitude", str(loc.longitude))
            table.add_row("Elevation", f"{loc.elevation} m")
            table.add_row("Site Name", loc.name or "(not set)")
            self.console.print(table)
            return

        if sub == "clear":
            clear_observer()
            render_status(self.console, "Observer location cleared.", "yellow")
            return

        if sub == "set":
            lat = None
            lon = None
            alt = 0.0
            name = ""
            index = 1
            while index < len(args):
                key = args[index]
                if key in ("--lat",) and index + 1 < len(args):
                    lat = float(args[index + 1])
                    index += 2
                elif key in ("--lon", "--long") and index + 1 < len(args):
                    lon = float(args[index + 1])
                    index += 2
                elif key in ("--alt", "--elevation") and index + 1 < len(args):
                    alt = float(args[index + 1])
                    index += 2
                elif key in ("--name",) and index + 1 < len(args):
                    name = args[index + 1]
                    index += 2
                else:
                    render_error(self.console, f"Unknown observer option: {key}")
                    return

            if lat is None or lon is None:
                render_error(self.console, "Usage: observer set --lat DEG --lon DEG [--alt M] [--name NAME]")
                return

            loc = ObserverLocation(latitude=lat, longitude=lon, elevation=alt, name=name)
            save_observer(loc)
            render_status(self.console, f"Observer location saved: {lat}°, {lon}°, alt={alt}m", "green")
            return

        render_error(self.console, "Usage: observer set | observer show | observer clear")

    # ── Query (Scientific Workflow) ─────────────────────────────────────────

    def handle_query(self, args: list[str]) -> None:
        """Filter events by type, observatory, or instrument and optionally export the results."""
        event_type = None
        obs = None
        instrument = None
        fmt = None
        output = None

        index = 0
        while index < len(args):
            key = args[index]
            if key in ("--type", "-t") and index + 1 < len(args):
                event_type = args[index + 1]
                index += 2
            elif key in ("--obs", "-o") and index + 1 < len(args):
                obs = args[index + 1]
                index += 2
            elif key in ("--instrument", "-i") and index + 1 < len(args):
                instrument = args[index + 1]
                index += 2
            elif key in ("--export", "-e") and index + 1 < len(args):
                fmt = args[index + 1].lower()
                if fmt not in ("xml", "json"):
                    render_error(self.console, "Export format must be xml or json")
                    return
                index += 2
            elif key in ("--output",) and index + 1 < len(args):
                output = args[index + 1]
                index += 2
            else:
                render_error(self.console, f"Unknown query option: {key}")
                return

        if not any([event_type, obs, instrument]):
            render_error(self.console, "Usage: query --type TYPE [--obs OBS] [--instrument INST] "
                         "[--export FORMAT] [--output FILE]")
            return

        events = self.load_events()
        filters_list: list[EventFilter] = []
        if event_type:
            filters_list.append(by_type(event_type))
        if obs:
            filters_list.append(by_field("observatory", obs))
        if instrument:
            filters_list.append(by_field("instrument", instrument))

        result = filter_events(events, *filters_list) if filters_list else events

        if result:
            render_event_table(self.console, result, f"Query results ({len(result)})")
            if fmt:
                from pathlib import Path as PPath3
                out_path = PPath3(output) if output else None
                export_events(result, fmt=fmt, output=out_path)
                loc = out_path or f"data/export_*.{fmt}"
                render_status(self.console, f"Exported {len(result)} events to {loc}", "green")
        else:
            render_status(self.console, "Query returned no results.", "yellow")

    # ── Enhanced filter (with pipeline support) ─────────────────────────────

    def handle_filter(self, args: list[str]) -> None:
        """Apply, save, load, or list event filters with pipeline support."""
        if not args:
            render_error(self.console, "Usage: filter --type TYPE | --obs OBS | --instrument INST "
                         "[--save NAME] [--load NAME] [--list]")
            return

        if "--list" in args:
            saved = load_saved_filters()
            if not saved:
                render_status(self.console, "No saved filter pipelines.", "yellow")
            else:
                table = Table(title="Saved Filter Pipelines")
                table.add_column("Name", style="cyan")
                table.add_column("Specification")
                for name, spec in sorted(saved.items()):
                    table.add_row(name, json.dumps(spec))
                self.console.print(table)
            return

        save_as = None
        load_as = None
        clean_args = list(args)
        for i, a in enumerate(args):
            if a == "--save" and i + 1 < len(args):
                save_as = args[i + 1]
                clean_args = [x for j, x in enumerate(args) if j not in (i, i + 1)]
                break
        for i, a in enumerate(args):
            if a == "--load" and i + 1 < len(args):
                load_as = args[i + 1]
                clean_args = [x for j, x in enumerate(args) if j not in (i, i + 1)]
                break

        if load_as:
            saved = load_saved_filters()
            if load_as not in saved:
                render_error(self.console, f"Filter pipeline '{load_as}' not found.")
                return
            from ._filter_codec import compile_filter_spec, decode_filter_spec

            spec = saved[load_as]
            events = self.load_events()
            compiled = compile_filter_spec(decode_filter_spec(spec))
            result = filter_events(events, compiled) if compiled is not None else events
            if result:
                render_event_table(self.console, result, f"Pipeline '{load_as}' ({len(result)})")
            else:
                render_status(self.console, f"Pipeline '{load_as}' matched no events.", "yellow")
            return

        events = self.load_events()
        filters_list: list[EventFilter] = []

        index = 0
        while index < len(clean_args):
            key = clean_args[index]
            if key in ("--type", "-t"):
                value = self.option_value(clean_args, index, key)
                if value is None:
                    return
                filters_list.append(by_type(value))
                index += 2
            elif key in ("--obs", "-o"):
                value = self.option_value(clean_args, index, key)
                if value is None:
                    return
                filters_list.append(by_field("observatory", value))
                index += 2
            elif key in ("--instrument", "-i"):
                value = self.option_value(clean_args, index, key)
                if value is None:
                    return
                filters_list.append(by_field("instrument", value))
                index += 2
            elif key in ("--contains", "-c"):
                value = self.option_value(clean_args, index, key)
                if value is None:
                    return
                filters_list.append(by_field_contains("source_name", value))
                index += 2
            else:
                render_error(self.console, f"Unknown filter option: {key}")
                self.log_error(f"Unknown filter option: {key}")
                return

        if filters_list:
            result = filter_events(events, *filters_list)
            if result:
                render_event_table(self.console, result, f"Filtered events ({len(result)})")
            else:
                self.console.print("[yellow]No events match the given filters.[/yellow]")

            if save_as and filters_list:
                spec = {}
                for f in filters_list:
                    spec[f.label.split(" == ")[0]] = f.label.split(" == ")[1] if " == " in f.label else f.label
                save_filter(save_as, spec)
                render_status(self.console, f"Filter pipeline saved as '{save_as}'", "green")
        else:
            self.console.print("[yellow]No filters specified.[/yellow]")

    def render_list_browser(self) -> None:
        """Render a browsable table of cached event types with counts."""
        counts = Counter(event.event_type for event in self.load_events())

        if not counts:
            self.console.print("[yellow]No cached events available. Run update first.[/yellow]")
            return

        types = sorted(counts)
        self.list_cursor = max(0, min(self.list_cursor, len(types) - 1))
        table = Table(title="Cached Event Types")
        table.add_column("")
        table.add_column("Type")
        table.add_column("Count", justify="right")

        for index, event_type in enumerate(types):
            marker = ">" if index == self.list_cursor else ""
            table.add_row(marker, event_type, str(counts[event_type]))

        self.console.print(table)

    def move_list_cursor(self, delta: int) -> None:
        """Move the list browser cursor by delta (wrapping) and re-render."""
        types = sorted(Counter(event.event_type for event in self.load_events()))

        if not types:
            self.console.print("[yellow]No cached event types available.[/yellow]")
            return

        self.list_cursor = (self.list_cursor + delta) % len(types)
        self.render_list_browser()

    def selected_type(self) -> str | None:
        """Return the event type at the current list cursor position, or None."""
        types = sorted(Counter(event.event_type for event in self.load_events()))

        if not types:
            return None

        return types[self.list_cursor]

    def open_type(self, event_type: str | None) -> None:
        """Display events of a given type, storing them in last_list_events for navigation."""
        if not event_type:
            self.console.print("[yellow]No event type selected.[/yellow]")
            return

        events = self.load_events()
        self.last_list_events = [event for event in events if event.matches_type(event_type)]
        render_type_list(self.console, events, event_type, 20)

    def show_from_list(self, args: list[str]) -> None:
        """Show event detail from the last list view by numeric index or name."""
        if not args:
            self.console.print("[yellow]Usage: show <number|name>[/yellow]")
            return

        selector = " ".join(args)

        if selector.isdigit():
            index = int(selector) - 1

            if 0 <= index < len(self.last_list_events):
                render_event_detail(self.console, self.last_list_events[index])
                return

            self.console.print("[red]List index out of range.[/red]")
            return

        self.show_event(args)

    def show_event(self, args: list[str]) -> None:
        """Look up an event by name and display its full detail."""
        if not args:
            self.console.print("[yellow]Usage: show NAME[/yellow]")
            return

        name = " ".join(args)
        event = find_event(self.load_events(), name)

        if not event:
            self.console.print("[red]Not found[/red]")
            return

        render_event_detail(self.console, event)

    def update_cache(self, args: list[str]) -> None:
        """Fetch latest events from the API and save them to the local cache."""
        options = self.parse_update_options(args)

        if options is None:
            return

        with self.console.status("[bold yellow]Fetching latest events..."):
            try:
                events = fetch_latest(uid=self.uid, **options)
            except Exception as error:
                render_error(self.console, f"Update failed: {error}")
                self.log_error(f"Update failed: {error}")
                return

        save(events)
        render_status(self.console, f"Saved {len(events)} events")

    def handle_bg(self, args: list[str]) -> None:
        """Manage background update tasks: start, status, or cancel."""
        sub = args[0] if args else "status"

        if sub == "start":
            opts = self.parse_update_options(args[1:]) if len(args) > 1 else {}
            if opts is None:
                return
            if self._background_task and self._background_task.get("status") == "running":
                render_error(self.console, "A background task is already running. Use 'bg cancel' first.")
                return
            self._start_background_update(opts)
            return

        if sub == "status":
            self._show_bg_status()
            return

        if sub == "cancel":
            if self._background_task and self._background_task.get("status") == "running":
                self._background_task["cancel"] = True
                render_status(self.console, "Background task cancelled.", "yellow")
            else:
                render_status(self.console, "No running background task.", "yellow")
            return

        render_error(self.console, "Usage: bg start [--days N] [--type TYPE] | bg status | bg cancel")

    def _start_background_update(self, options: dict) -> None:
        """Start an asynchronous update in a daemon thread, storing progress in _background_task."""
        import asyncio
        import threading

        task_id = datetime.now().isoformat(timespec="seconds")
        self._background_task = {
            "id": task_id,
            "status": "running",
            "started": task_id,
            "cancel": False,
            "result": None,
            "error": None,
        }
        render_status(self.console, "Background update started. Use 'bg status' to check progress.", "yellow")

        def run_async():
            """Run async_fetch_latest in a new event loop and save results."""
            try:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                events = loop.run_until_complete(
                    async_fetch_latest(uid=self.uid, **options)
                )
                loop.close()
                if self._background_task and self._background_task.get("cancel"):
                    self._background_task["status"] = "cancelled"
                    return
                save(events)
                self._background_task["status"] = "completed"
                self._background_task["result"] = len(events)
                self.console.print(f"[green]Background update completed: {len(events)} events saved.[/green]")
            except Exception as exc:
                self._background_task["status"] = "failed"
                self._background_task["error"] = str(exc)
                self.console.print(f"[red]Background update failed: {exc}[/red]")
                self.log_error(f"Background update failed: {exc}")

        t = threading.Thread(target=run_async, daemon=True)
        t.start()

    def _show_bg_status(self) -> None:
        """Display the status of the current background update task."""
        task = self._background_task
        if not task:
            render_status(self.console, "No background tasks.", "yellow")
            return

        status = task.get("status", "unknown")
        started = task.get("started", "")
        result = task.get("result")
        error = task.get("error")

        if status == "running":
            render_status(self.console, f"Background update running (started at {started}).", "yellow")
        elif status == "completed":
            render_status(self.console, f"Background update completed: {result} events saved.", "green")
        elif status == "failed":
            render_error(self.console, f"Background update failed: {error}")
        elif status == "cancelled":
            render_status(self.console, "Background update was cancelled.", "yellow")
        else:
            render_status(self.console, f"Background task status: {status}", "yellow")

    def parse_update_options(self, args: list[str]) -> dict | None:
        """Parse --days, --type, --obs, --instrument options from update/bg arguments. Returns None on error."""
        options = {
            "days": 365,
            "event_type": None,
            "observatory": None,
            "instrument": None,
        }

        index = 0

        while index < len(args):
            key = args[index]

            if key in ("--days", "-d"):
                value = self.option_value(args, index, key)

                if value is None:
                    return None

                options["days"] = int(value)
                index += 2
                continue

            if key == "--type":
                value = self.option_value(args, index, key)

                if value is None:
                    return None

                options["event_type"] = value
                index += 2
                continue

            if key == "--obs":
                value = self.option_value(args, index, key)

                if value is None:
                    return None

                options["observatory"] = value
                index += 2
                continue

            if key == "--instrument":
                value = self.option_value(args, index, key)

                if value is None:
                    return None

                options["instrument"] = value
                index += 2
                continue

            render_error(self.console, f"Unknown update option: {key}")
            return None

        return options

    def parse_limit(self, args: list[str], default: int = 20) -> int:
        """Extract --limit/-n from argument list, returning the default if not found."""
        if not args:
            return default
        for i, arg in enumerate(args):
            if arg in ("--limit", "-n") and i + 1 < len(args):
                return int(args[i + 1])
        return default

    def option_value(self, args: list[str], index: int, key: str) -> str | None:
        """Retrieve the value following a flag in args, printing an error if missing."""
        from .util import option_value as _opt
        val = _opt(args, index, key)
        if val is None:
            self.console.print(f"[red]Missing value for {key}[/red]")
        return val

    def load_events(self) -> list[Event]:
        """Load cached events from storage and normalize them."""
        return normalize_events(load())

    def _set_mode(self, new_mode: str) -> None:
        """Switch to a new mode, logging the transition if it changed."""
        if new_mode != self.mode:
            self.log_transition(self.mode, new_mode)
            self.mode = new_mode

    # ── Plugin and hook system ──────────────────────────────────────────────

    def init_plugin_manager(self) -> None:
        """Initialise the plugin manager for loading external plugins."""
        if self._plugin_manager is not None:
            return
        from .plugin import PluginManager
        self._plugin_manager = PluginManager()

    def register_hook(self, hook_name: str, callback) -> None:
        """Register a callback for a named hook (before_command, after_command, on_startup)."""
        self._hooks.setdefault(hook_name, []).append(callback)

    def run_hooks(self, hook_name: str, *args, **kwargs) -> None:
        """Execute all registered callbacks for the given hook name."""
        for hook in self._hooks.get(hook_name, []):
            try:
                hook(self, *args, **kwargs)
            except Exception as exc:
                render_error(self.console, f"Hook '{hook_name}' failed: {exc}")

    def show_log(self, args: list[str]) -> None:
        """Display recent session log entries or browse/list saved logs."""
        if args and args[0] in ("-l", "--load", "--list"):
            self._browse_saved_logs()
            return

        n = 20
        if args and args[0].lstrip("-").isdigit():
            n = int(args[0])

        recent = self.session_log[-n:] if self.session_log else []
        if not recent:
            self.console.print("[yellow]No log entries in this session.[/yellow]")
            return

        table = Table(title=f"Session Log (last {len(recent)} of {len(self.session_log)})")
        table.add_column("Time", style="dim", width=19)
        table.add_column("Type", width=11)
        table.add_column("Command", overflow="fold")
        table.add_column("Details", overflow="fold")

        for entry in recent:
            table.add_row(
                entry.get("timestamp", "")[-19:],
                entry.get("type", ""),
                entry.get("command", ""),
                entry.get("details", "") or "",
            )

        self.console.print(table)

    def _browse_saved_logs(self) -> None:
        """List all saved session log files from storage."""
        logs = list_session_logs()
        if not logs:
            self.console.print("[yellow]No saved session logs found.[/yellow]")
            return

        self.console.print("[bold]Saved session logs:[/bold]")
        for path in logs:
            self.console.print(f"  [cyan]{path.name}[/cyan]")

        self.console.print("[dim]Use: log --load <filename> to view a saved log.[/dim]")

    def handle_logout(self) -> None:
        """Clear any locally saved Astro-COLIBRI login credential on this machine."""
        cleared = (
            self.workspace.clear_saved_login()
            if self.workspace is not None
            else clear_saved_uid(data_dir=self._data_dir)
        )
        if cleared:
            render_status(self.console, "Cleared saved local Astro-COLIBRI login.")
        else:
            render_status(self.console, "No saved local login found on this machine.", "yellow")

    def handle_quit(self) -> None:
        """Prompt to save the session log, then exit the REPL loop."""
        self.console.print("1. Save the current session log file into the data/ directory")
        self.console.print("2. Exit the application")
        choice = self.console.input("Select [1/2]: ").strip()

        if choice == "1":
            path = save_session_log(self.session_log)
            self.console.print(f"[green]Session log saved to {path.name}[/green]")

        self.running = False

    def log_command(self, line: str) -> None:
        """Append a command entry to the session log."""
        self.session_log.append({
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "type": "command",
            "mode": self.mode,
            "command": line,
            "details": "",
        })

    def log_error(self, message: str) -> None:
        """Append an error entry to the session log."""
        self.session_log.append({
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "type": "error",
            "mode": self.mode,
            "command": "",
            "details": message,
        })

    def log_transition(self, from_mode: str, to_mode: str) -> None:
        """Append a mode-transition entry to the session log."""
        self.session_log.append({
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "type": "transition",
            "mode": from_mode,
            "command": f"{from_mode} -> {to_mode}",
            "details": f"Mode changed from {from_mode} to {to_mode}",
        })

    def invalid(self, command: str) -> None:
        """Display an error for an unrecognized command and log it."""
        msg = f"Invalid command '{command}' in {self.mode}> mode."
        render_error(self.console, f"{msg} Type help or back.")
        self.log_error(msg)
