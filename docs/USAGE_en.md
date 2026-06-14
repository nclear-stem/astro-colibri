# Astro-Colibri — Complete Usage Manual

## Quick Start

```bash
# Enter REPL interactive environment
acolibri

# Or specify a UID
acolibri --uid "YOUR_UID"

# One-shot commands (without entering REPL)
acolibri update --days 30
acolibri stats
acolibri list grb
acolibri show "AC 2026pmm"
```

---

## update — Fetch Latest Data

Fetch the latest transient source events from the Astro-COLIBRI API and save them to the local cache.

```bash
# Fetch all events from the last 7 days
update --days 7

# Fetch all events from the last 365 days (default)
update

# Filter by type
update --type grb --days 30

# Filter by observatory
update --obs Swift --days 90

# Filter by instrument
update --instrument BAT --days 90

# Combined filters
update --type sne --obs ZTF --days 60
```

### One-shot CLI Mode
```bash
acolibri update --days 30
acolibri update --type grb --days 7
```

---

## schema — Browse Category Structure

Display all possible values across three dimensions: type / observatory / instrument.

```bash
# Enter schema mode, shows category panel
schema

# In this mode, press Enter to browse specific events
# Press q or escape to return
```

### One-shot CLI Mode
```bash
acolibri schema
```

---

## stats — Statistics

Display detailed statistical distributions: monthly histogram, type/observatory/instrument percentages, sky coverage.

```bash
# Enter stats mode
stats

# View directly from any mode
stats
```

### One-shot CLI Mode
```bash
acolibri stats
```

---

## list — Browse Events

List all cached event types, or preview detailed events of a given type.

```bash
# List all types with counts
list

# Preview the first 20 events of type grb
list grb

# Specify number of rows to display
list grb --limit 50
list sne --limit 0    # Show all
```

### One-shot CLI Mode
```bash
acolibri list
acolibri list grb --limit 10
```

---

## show — View Event Details

Display the complete field information for an event (50+ fields across 10 categories).

```bash
# Look up by name
show "AC 2026pmm"
show "SN 2026oyv"

# Can use spaces or full ID
show TNS2026oyv
```

### One-shot CLI Mode
```bash
acolibri show "AC 2026pmm"
```

---

## tree — Classification Tree

Display the classification hierarchy of cached events in a tree structure (category → subcategory → observatory).

```bash
# Display classification tree
tree
```

### One-shot CLI Mode
```bash
acolibri tree
```

---

## filter — Filter Events

Filter locally cached events by criteria, supporting AND logic and pipeline save/load.

```bash
# Filter by type
filter --type grb

# Filter by observatory
filter --obs Swift

# Filter by instrument
filter --instrument BAT

# Filter by name keyword
filter --contains SN2026

# Combined filter (AND)
filter --type sne --obs ZTF

# Triple combination
filter --type grb --obs Fermi --instrument GBM

# Save as pipeline after filtering
filter --type grb --obs Swift --save swift_grb

# Load a saved pipeline
filter --load swift_grb

# List all saved pipelines
filter --list
```

---

## export — Export

Export cached events as XML or JSON, optionally filtered by type/observatory.

```bash
# Export all as JSON (print to terminal)
export

# Export as XML
export --format xml

# Save to file
export --format json --output /tmp/events.json

# Filter by type then export
export --type grb
export --type sne --format xml

# Filter by observatory then export
export --obs Swift --format json --output /tmp/swift.json

# Combined filter and export
export --type grb --obs Fermi --format xml --output /tmp/fermi_grb.xml
```

---

## save — Save Events to Disk

Select specific events to save to the `data/` directory.

```bash
# Save all events
save all

# Save by index (index starts at 1)
save 1 3 5

# Save by name
save "AC 2026pmm" "SN 2026oyv"

# Specify format
save all --format xml
save 1 2 3 --format json
```

---

## cone-search — Cone Search

Search for historical events within a given sky coordinate and radius. Results are automatically saved to cache and displayed as a table.

```bash
# Basic usage: RA, Dec, radius (degrees)
cone-search --ra 348.39 --dec 4.33 --radius 0.5

# Specify time window
cone-search --ra 348.39 --dec 4.33 --radius 0.5 --days 30

# Common radius references:
#   0.5°  = approximately one full moon width
#   1.0°  = small precise search
#   3.0°  = typical neutrino event error radius
#   10.0° = wide-area search
cone-search --ra 0.29 --dec -25.98 --radius 3.0 --days 90
```

---

## observer — Observer Location

Manage observer geographic location (used for visibility calculations, etc.).

```bash
# View current settings
observer show

# Set observer location
observer set --lat 45.5 --lon -73.5 --alt 200 --name Montreal

# Set latitude/longitude only
observer set --lat 28.3 --lon -16.6

# Clear settings
observer clear
```

---

## query — Scientific Workflow Query

Filter events with optional direct export, suitable for one-shot scientific workflows.

```bash
# Filter by type and display
query --type grb

# Filter and export JSON
query --type sne --obs ZTF --export json

# Filter and export to file
query --type grb --obs Fermi --instrument GBM --export json --output /tmp/result.json
```

---

## bg — Background Tasks

Fetch data asynchronously without blocking the REPL.

```bash
# Start background update
bg start --days 30

# Check task status
bg status

# Cancel background task
bg cancel
```

---

## tui — Textual TUI (Experimental)

Launch an interactive terminal GUI (runs in a subprocess).

```bash
# Category browsing interface
tui schema

# Statistics browsing interface
tui stats

# Event browsing interface
tui list
```

TUI keyboard shortcuts:
- `Tab` / `Arrow keys` — Navigate between/within panels
- `Enter` — Select/expand
- `c` / `y` — Copy current line
- `a` — Copy all (detail page)
- `q` / `escape` — Return / exit

---

## log / history — Session Log

View current session command history or browse historical logs.

```bash
# Show last 20 commands
log

# Show last 50 commands
log 50

# Browse saved history log files
log --list

# Synonym command
history
```

---

## help — Help

```bash
# Enter help mode
help

# Shortcut
?
```

---

## quit — Exit

```bash
# Exit REPL, prompts to save session log
quit
```

---

## Mode Switching Notes

All commands can be executed directly from any mode; the prompt is only a visual reminder:

```
acolibri>  update --days 30   # Fetch data
schema>    show "AC 2026pmm"  # View details, still shows schema>
stats>     cone-search ...    # Search, still shows stats>
help>      filter --type grb  # Filter, still shows help>

# Use back or exit to return to main mode
back
```
