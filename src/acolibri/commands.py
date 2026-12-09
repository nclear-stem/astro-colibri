"""Registered REPL commands.

Each entry is a dict with keys ``name``, ``usage``, and ``description``.
"""

COMMANDS = [
    {
        "name": "update",
        "usage": "update [--days N] [--type TYPE] [--obs OBSERVATORY] [--instrument INSTRUMENT]",
        "description": "Fetch latest Astro-COLIBRI events and refresh the local cache.",
    },
    {
        "name": "tree",
        "usage": "tree",
        "description": "Render cached events grouped by broad class, subtype, and observatory.",
    },
    {
        "name": "show",
        "usage": "show NAME",
        "description": "Display all available fields for one cached event.",
    },
    {
        "name": "stats",
        "usage": "stats",
        "description": "Enter stats mode in the REPL or show cache statistics as a one-shot command.",
    },
    {
        "name": "list",
        "usage": "list [TYPE] [--limit N]",
        "description": "Browse cached event types or preview events for one type.",
    },
    {
        "name": "schema",
        "usage": "schema",
        "description": "Enter schema mode in the REPL or render schema categories as independent panels.",
    },
    {
        "name": "help",
        "usage": "help | ?",
        "description": "Enter help mode and enumerate registered commands.",
    },
    {
        "name": "quit",
        "usage": "quit",
        "description": "Exit the REPL, optionally saving the session log under data/.",
    },
    {
        "name": "filter",
        "usage": "filter --type TYPE --obs OBS --instrument INST [--contains STR]",
        "description": "Filter cached events by type, observatory, instrument, or source name.",
    },
    {
        "name": "log",
        "usage": "log [N] | log --list | history",
        "description": "Show the last N session log entries (default 20). Use --list to browse saved logs.",
    },
    {
        "name": "bg",
        "usage": "bg start | bg status | bg cancel",
        "description": "Manage background tasks: start a non-blocking cache update, check status, or cancel.",
    },
    {
        "name": "tui",
        "usage": "tui [dashboard|explorer|search|taxonomy|analytics|data|observer|tasks|filters|history|schema|stats|list]",
        "description": "Launch the full interactive Textual TUI workspace (also available via `acolibri tui` or `acolibri --mode tui`).",
    },
    {
        "name": "export",
        "usage": "export [--format xml|json] [--output FILE] [--type TYPE] [--obs OBS]",
        "description": "Export cached events to XML or JSON format, optionally filtering by type or observatory.",
    },
    {
        "name": "save",
        "usage": "save all | save <indices> | save <names> [--format xml|json]",
        "description": "Save specific events (by index, name, or all) to the data/ directory.",
    },
    {
        "name": "cone-search",
        "usage": "cone-search --ra DEG --dec DEG --radius DEG [--days N]",
        "description": "Perform an astronomical cone search by RA, Dec, and radius (degrees).",
    },
    {
        "name": "observer",
        "usage": "observer set --lat DEG --lon DEG [--alt M] [--name NAME] | observer show | observer clear",
        "description": "Manage observer location settings (latitude, longitude, elevation, site name).",
    },
    {
        "name": "query",
        "usage": "query --type TYPE [--obs OBS] [--instrument INST] [--export FORMAT] [--output FILE]",
        "description": "Run a scientific query: filter cached events and optionally export the results.",
    },
    {
        "name": "logout",
        "usage": "logout",
        "description": "Clear the locally saved Astro-COLIBRI login credential from this machine.",
    },
]
