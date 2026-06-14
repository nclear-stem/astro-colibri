###### Project Goal

The Astro-Colibri Astronomical REPL Framework aims to provide an interactive scientific shell environment for querying, browsing, analyzing, and exporting astronomical transient event data through a hybrid REPL/TUI interface.

# Astro-Colibri Astronomical REPL Framework

## 1. REPL-Based Interactive CLI System
The Astro-Colibri CLI should support an alias-based interactive REPL system with dynamic mode switching and contextual prompts.
When the user launches the terminal program using:
bash (acolibri) 
the application should start an interactive shell session.
Upon startup, the user should be prompted to enter an Astro-Colibri UID in order to access the schema interface.
If the entered UID is invalid, the system should display an error message indicating that the UID is incorrect and request the user to re-enter a valid UID before proceeding.
After successful authentication or UID validation, the primary command prompt should become:
text acolibri> 

---

### Schema Mode
When the user enters:
text schema 
the prompt should switch to:
text schema> 
and a TUI-based interface should appear.
The schema TUI should contain two primary sections:
- category
- values

The interface should visually separate the following schema groups into independent panels rather than combining all entries into a single container:

- types
- observatories
- instruments

Each category panel should display its corresponding values independently.
The interface behavior should resemble a hybrid REPL/TUI system inspired by tools such as:

- ranger
- htop
- Julia REPL mode switching

Navigation inside the TUI should be keyboard-driven.

---

### Stats Mode
When the user enters:
text stats 
the command prompt should switch to:
text stats> 
and display a statistics-oriented TUI interface.

---

### List Mode
When the user enters:
text list 
a TUI interface should appear that allows users to browse and select sub-items interactively using keyboard navigation.

---

### Global Quit Behavior

At any command prompt state, including:

- acolibri>
- schema>
- stats>
- help>

the command:

text quit 

should terminate the application.

Before exiting, the user should be prompted with the following options:

1. Save the current session log file into the data/ directory
2. Exit the application

---

## 2. Help System

The CLI should provide a dedicated help interface.
When the user enters:
text help 
or:
text ? 
the prompt should switch to:
text help> 
The help interface should automatically enumerate all commands registered through:
python @app.command() 
For each command, the following information should be displayed:

- command name
- usage syntax
- available parameters/options
- concise functional description

The help output should be formatted clearly and consistently for terminal readability.

---

## 3. Planned Features (TODO)
The following functionality should be added in future updates:

### Cone Search Support
Add support for astronomical cone searches, including optional parameters.

---

### Observer Location Management
Allow users to modify and store observer location settings dynamically.

---

### Event Export and Batch Saving
Support saving individual or multiple events using syntax such as:
bash -M 001,002 
Supported export formats should include:

- official XML
- JSON

---

## 4. Extended show Command Output
Enhance the show command by adding support for the following fields.
If a queried object contains a given field, it should be displayed.
If a field is unavailable or empty, it should be omitted automatically from the output.
URLs must always be displayed in full form and should never be truncated or shortened.
Supported fields:

- archive_id
- assoc
- astro_colibri_id
- broker
- broker_attributes
- classification
- comment
- confidential_observatory
- constellation
- dec
- discoverer_internal_name
- distance
- distance_error
- dm
- energy
- energy_time_url
- err
- event_display_url
- event_url
- extinction_ebv
- far
- follow_up
- gw_BBH
- gw_BNS
- gw_MassGap
- gw_NSBH
- gw_Noise
- gw_contours
- Parameter
- gw_hasNS
- gw_hasSSM
- gw_pipeline
- identifier
- image_urls
- instrument
- ivorn
- ivorn_history
- ivorn_time
- last_modified
- latest_lc_url
- lc_url
- longterm_lc_url
- map_areas
- observatory
- photometry
- pkt_ser_num
- ra
- redshift
- reference
- sed_url
- signalness
- significance
- simbad_link
- slew
- source_name
- sun_distance
- time
- timestamp
- transient_flux
- transient_flux_band
- transient_flux_error
- transient_flux_units
- trigger_id
- type
- unistellar_deeplink
- url
- url_name

## 5. Shell Architecture
The Astro-Colibri CLI should distinguish between:
Modes
Persistent interactive environments with dedicated prompts and contextual behavior.
Examples:

* schema>
* stats>
* help>

Commands

Single-execution actions that do not permanently alter shell state.

Examples:

* show
* export
* save
* cone-search


## 6.Event Data Model
Define a standardized internal event representation for:
The event model should serve as the canonical internal representation across all REPL subsystems.

* schema rendering
* TUI navigation
* export serialization
* filtering
* statistics generation

## 7. State Transition Model
Define valid transitions between shell modes and interactive contexts.

Example transitions:
current State       command         next State
acolibri>           schema          schema>
acolibri>           stats           stats>
acolibri>           quit            exit
acolibri>           help            help>
Invalid transitions should produce contextual error messages without terminating the session.


## 8. Schema Representation
The internal schema structure should organize event metadata into categorized collections:

* types
* observatories
* instruments

Each category should maintain an independent value registry to support:

* TUI rendering
* filtering
* interactive navigation
* statistical aggregation

## 9. Session Logging
The CLI should optionally persist:

* executed commands
* timestamps
* mode transitions
* query results
* export operations
* runtime errors

Logs should be saved under the data/ directory using timestamped filenames.


## 10. Command Routing System
The REPL environment should include a centralized command router responsible for:

* parsing user input
* validating arguments
* dispatching commands
* handling mode-aware behavior
* generating contextual error messages

Commands should be interpreted relative to the current shell mode.

Example:
        Current Mode        Input           Behavior

        acolibri>           schema           enter schema mode

        schema              show             display schema-related content

        stats>              export           export statistical data



## 11. Error Handling System
The REPL environment should gracefully handle:

* invalid commands
* unsupported transitions
* malformed parameters
* network/API failures
* invalid event identifiers
* export errors

Errors should never terminate the shell session unless explicitly fatal.
All errors should produce contextual, human-readable feedback.


## 12. Extensibility
The CLI architecture should support future extension modules, including:

* new scientific query systems
* additional TUI dashboards
* custom exporters
* observatory plugins
* external API integrations

## 13. Recommended Framework Stack
The Astro-Colibri Astronomical REPL Framework may be implemented using the following Python frameworks and libraries:

### Terminal Rendering
- Rich
  - colored terminal rendering
  - tables
  - live console updates
  - formatted logging

### Interactive TUI System
- Textual
  - panel-based layouts
  - keyboard navigation
  - reactive terminal UI
  - interactive dashboards

### REPL and Prompt Handling
- PromptToolkit
  - command history
  - syntax highlighting
  - auto-completion
  - multiline input
  - custom prompts

The framework architecture should remain modular so that individual UI or REPL backends can be replaced in future versions.