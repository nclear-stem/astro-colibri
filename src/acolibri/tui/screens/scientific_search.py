"""Scientific Search pane: Cone Search form and composable AND / OR / NOT Query Workflow."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from textual import work
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import (
    Button,
    Checkbox,
    DataTable,
    Input,
    Label,
    ListItem,
    ListView,
    Select,
    Static,
    TabbedContent,
    TabPane,
)

from ...models import Event
from ...workspace import (
    ConeSearchParams,
    ConeSearchResult,
    FilterSpec,
    OfflineOperationError,
    OverwriteRequiredError,
    ValidationError,
    Workspace,
    WorkspaceError,
)
from ..messages import EventHighlighted, NavigateRequested, OpenEventDetail
from ..widgets.modals import ConfirmModal


@dataclass(frozen=True)
class _ClauseItem:
    field: str
    match_op: Literal["eq", "contains"]
    value: str
    negated: bool

    def to_spec(self) -> FilterSpec:
        spec = (
            FilterSpec.contains(self.field, self.value)
            if self.match_op == "contains"
            else FilterSpec.eq(self.field, self.value)
        )
        return ~spec if self.negated else spec


_QUERY_FIELDS: list[tuple[str, str]] = [
    ("Type", "type"),
    ("Observatory", "observatory"),
    ("Instrument", "instrument"),
    ("Name", "name"),
    ("Source Name", "source_name"),
    ("Classification", "classification"),
    ("Comment", "comment"),
]

_MATCH_OPS: list[tuple[str, str]] = [
    ("equals (==)", "eq"),
    ("contains", "contains"),
]

_COMBINATORS: list[tuple[str, str]] = [
    ("AND (all clauses)", "and"),
    ("OR (any clause)", "or"),
]


class ScientificSearchPane(Vertical):
    """Combines Cone Search (remote) and Composable Query Workflow (AND / OR / NOT)."""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._cone_results: list[Event] = []
        self._clauses: list[_ClauseItem] = []
        self._query_results: list[Event] = []
        self._cone_busy = False

    def _ws(self) -> Workspace:
        return self.app.workspace  # type: ignore[attr-defined]

    def compose(self) -> ComposeResult:
        yield Static("[bold]Scientific Search[/bold]  [dim]Cone Search & Composable Query Workflow[/dim]", classes="pane-title")
        with TabbedContent(id="search-tabs"):
            with TabPane("Cone Search", id="tab-cone"):
                with VerticalScroll():
                    yield Static(
                        "[dim]Search historical Astro-COLIBRI events around sky coordinates (RA, Dec, Radius in degrees). "
                        "Non-empty results update the local cache following existing CLI semantics.[/dim]",
                        classes="section-subtitle",
                    )
                    with Horizontal(classes="form-row"):
                        yield Input(placeholder="RA (0–360 deg)", id="cone-ra")
                        yield Input(placeholder="Dec (-90..90 deg)", id="cone-dec")
                        yield Input(placeholder="Radius (>0 deg)", id="cone-radius")
                        yield Input(value="365", placeholder="Days", id="cone-days")
                    with Horizontal(classes="form-actions"):
                        yield Button("Run Cone Search", id="btn-cone-run", variant="primary")
                        yield Button("Clear Results", id="btn-cone-clear", variant="default")
                    yield Static("", id="cone-status")
                    yield DataTable(id="cone-results-table", cursor_type="row", zebra_stripes=True)

            with TabPane("Query Workflow (AND/OR/NOT)", id="tab-query"):
                with VerticalScroll():
                    with Horizontal(classes="form-row"):
                        yield Select(_QUERY_FIELDS, value="type", allow_blank=False, id="q-field")
                        yield Select(_MATCH_OPS, value="eq", allow_blank=False, id="q-match")
                        yield Input(placeholder="Value (e.g. grb, Swift, SN2026)", id="q-value")
                        yield Checkbox("NOT", id="q-negate")
                        yield Button("Add Clause", id="btn-q-add", variant="primary")
                    with Horizontal(classes="form-row"):
                        yield Select(_COMBINATORS, value="and", allow_blank=False, id="q-combinator")
                        yield Checkbox("NOT (negate entire query)", id="q-negate-all")
                        yield Button("Remove Selected", id="btn-q-remove", variant="default")
                        yield Button("Clear All", id="btn-q-clear", variant="default")
                    yield Static("[dim]Active expression: All events[/dim]", id="q-summary", classes="filter-banner")
                    yield ListView(id="q-clauses")

                    with Horizontal(classes="form-actions"):
                        yield Button("Run Query", id="btn-q-run", variant="primary")
                        yield Button("Open in Explorer", id="btn-q-open-explorer", variant="default")

                    with Horizontal(classes="form-row"):
                        yield Input(placeholder="Pipeline name (to save)", id="q-save-name")
                        yield Button("Save Filter Pipeline", id="btn-q-save-filter", variant="default")

                    with Horizontal(classes="form-row"):
                        yield Select([("JSON", "json"), ("XML", "xml")], value="json", allow_blank=False, id="q-export-fmt")
                        yield Input(placeholder="Export path (e.g. /tmp/query.json)", id="q-export-path")
                        yield Button("Export Query Results", id="btn-q-export", variant="default")

                    yield Static("", id="q-status")
                    yield DataTable(id="q-results-table", cursor_type="row", zebra_stripes=True)

    def on_mount(self) -> None:
        for table_id in ("#cone-results-table", "#q-results-table"):
            tbl = self.query_one(table_id, DataTable)
            tbl.add_column("Name", width=28)
            tbl.add_column("Time", width=22)
            tbl.add_column("Type", width=14)
            tbl.add_column("Observatory", width=16)
            tbl.add_column("Instrument", width=16)

    def select_tab(self, tab: str) -> None:
        """Select either ``cone`` or ``query`` tab safely without focus snap-back."""
        tabs = self.query_one("#search-tabs", TabbedContent)
        if tab == "cone":
            self.app.set_focus(None)
            tabs.active = "tab-cone"
        elif tab == "query":
            self.app.set_focus(None)
            tabs.active = "tab-query"

    # ── Query AST Construction ────────────────────────────────────────────────

    def build_filter_spec(self) -> FilterSpec:
        """Compile UI clauses + combinator + negation flags into a ``FilterSpec``."""
        if not self._clauses:
            return FilterSpec.empty()
        specs = [clause.to_spec() for clause in self._clauses]
        combinator = str(self.query_one("#q-combinator", Select).value)
        combined = FilterSpec.any_of(*specs) if combinator == "or" else FilterSpec.all_of(*specs)
        if self.query_one("#q-negate-all", Checkbox).value:
            combined = ~combined
        return combined

    def _refresh_clause_list(self) -> None:
        lv = self.query_one("#q-clauses", ListView)
        lv.clear()
        for clause in self._clauses:
            prefix = "NOT " if clause.negated else ""
            op_txt = "contains" if clause.match_op == "contains" else "=="
            lv.append(ListItem(Label(f"{prefix}{clause.field} {op_txt} {clause.value}")))
        spec = self.build_filter_spec()
        self.query_one("#q-summary", Static).update(f"Active expression: [bold cyan]{spec.summary()}[/bold cyan]")

    def on_select_changed(self, event: Select.Changed) -> None:
        if event.select.id == "q-combinator":
            self._refresh_clause_list()

    def on_checkbox_changed(self, event: Checkbox.Changed) -> None:
        if event.checkbox.id == "q-negate-all":
            self._refresh_clause_list()

    # ── Button Actions ────────────────────────────────────────────────────────

    def on_button_pressed(self, event: Button.Pressed) -> None:
        btn = event.button.id
        if btn == "btn-cone-run":
            self._trigger_cone_search()
        elif btn == "btn-cone-clear":
            self._cone_results = []
            self.query_one("#cone-results-table", DataTable).clear()
            self.query_one("#cone-status", Static).update("")
        elif btn == "btn-q-add":
            self._add_clause()
        elif btn == "btn-q-remove":
            self._remove_selected_clause()
        elif btn == "btn-q-clear":
            self._clauses.clear()
            self.query_one("#q-negate-all", Checkbox).value = False
            self._refresh_clause_list()
        elif btn == "btn-q-run":
            self._run_query()
        elif btn == "btn-q-open-explorer":
            spec = self.build_filter_spec()
            self.post_message(NavigateRequested("explorer", filter_spec=spec))
        elif btn == "btn-q-save-filter":
            self._save_pipeline()
        elif btn == "btn-q-export":
            self._export_query_results(overwrite=False)

    def _add_clause(self) -> None:
        val = self.query_one("#q-value", Input).value.strip()
        if not val:
            self.query_one("#q-status", Static).update("[red]Enter a value before adding a clause.[/red]")
            return
        field = str(self.query_one("#q-field", Select).value)
        match_op: Literal["eq", "contains"] = (
            "contains" if str(self.query_one("#q-match", Select).value) == "contains" else "eq"
        )
        negated = bool(self.query_one("#q-negate", Checkbox).value)
        self._clauses.append(_ClauseItem(field=field, match_op=match_op, value=val, negated=negated))
        self.query_one("#q-value", Input).value = ""
        self.query_one("#q-negate", Checkbox).value = False
        self.query_one("#q-status", Static).update("")
        self._refresh_clause_list()

    def _remove_selected_clause(self) -> None:
        lv = self.query_one("#q-clauses", ListView)
        if lv.index is not None and 0 <= lv.index < len(self._clauses):
            self._clauses.pop(lv.index)
            self._refresh_clause_list()

    def _run_query(self) -> None:
        spec = self.build_filter_spec()
        page = self._ws().query_events(spec, page_size=None)
        self._query_results = list(page.items)
        tbl = self.query_one("#q-results-table", DataTable)
        tbl.clear()
        for idx, ev in enumerate(self._query_results):
            tbl.add_row(ev.name, ev.time or "", ev.event_type, ev.observatory or "", ev.instrument or "", key=str(idx))
        if self._query_results:
            self.query_one("#q-status", Static).update(
                f"[green]Matched {len(self._query_results):,} event(s) for {spec.summary()}.[/green]"
            )
            self.post_message(EventHighlighted(self._query_results[0]))
        else:
            self.query_one("#q-status", Static).update(
                f"[yellow]No cached events matched {spec.summary()}.[/yellow]"
            )

    def _save_pipeline(self) -> None:
        name = self.query_one("#q-save-name", Input).value.strip()
        spec = self.build_filter_spec()
        try:
            self._ws().save_filter(name, spec)
            self.query_one("#q-save-name", Input).value = ""
            self.query_one("#q-status", Static).update(f"[green]Saved filter pipeline '{name}'.[/green]")
            self.app.notify(f"Saved filter '{name}'")
        except ValidationError as exc:
            self.query_one("#q-status", Static).update(f"[red]{exc}[/red]")

    def _export_query_results(self, *, overwrite: bool) -> None:
        if not self._query_results:
            self._run_query()
        if not self._query_results:
            self.query_one("#q-status", Static).update("[yellow]No matching events to export.[/yellow]")
            return
        fmt = str(self.query_one("#q-export-fmt", Select).value)
        raw_path = self.query_one("#q-export-path", Input).value.strip()
        output: Path | Literal["auto"] = Path(raw_path) if raw_path else "auto"
        try:
            res = self._ws().export_events(
                self._query_results,
                fmt=fmt,  # type: ignore[arg-type]
                output=output,
                overwrite=overwrite,
            )
            self.query_one("#q-status", Static).update(
                f"[green]Exported {res.count} events ({res.fmt.upper()}) to {res.output}[/green]"
            )
            self.app.notify(f"Exported {res.count} events to {res.output}")
        except OverwriteRequiredError as err:
            self.app.push_screen(
                ConfirmModal(
                    "Overwrite Existing File?",
                    f"The file already exists:\n{err.path}\n\nOverwrite it with {len(self._query_results)} events?",
                    confirm_label="Overwrite",
                ),
                lambda confirmed: self._export_query_results(overwrite=True) if confirmed else None,
            )
        except WorkspaceError as exc:
            self.query_one("#q-status", Static).update(f"[red]{exc}[/red]")

    # ── Cone Search Execution ─────────────────────────────────────────────────

    def _trigger_cone_search(self) -> None:
        if self._cone_busy:
            return
        status = self.query_one("#cone-status", Static)
        try:
            ra = float(self.query_one("#cone-ra", Input).value.strip())
            dec = float(self.query_one("#cone-dec", Input).value.strip())
            radius = float(self.query_one("#cone-radius", Input).value.strip())
            days = int(self.query_one("#cone-days", Input).value.strip() or "365")
        except ValueError:
            status.update("[red]Enter valid numeric values for RA, Dec, Radius, and Days.[/red]")
            return

        params = ConeSearchParams(ra=ra, dec=dec, radius=radius, days=days)
        self._cone_busy = True
        self.query_one("#btn-cone-run", Button).disabled = True
        status.update("[bold yellow]◌ Executing cone search against Astro-COLIBRI...[/bold yellow]")
        self._run_cone_worker(params)

    @work(thread=True, exclusive=True)
    def _run_cone_worker(self, params: ConeSearchParams) -> None:
        try:
            result = self._ws().cone_search(params)
            self.app.call_from_thread(self._on_cone_done, result, None)
        except (ValidationError, OfflineOperationError, WorkspaceError) as exc:
            self.app.call_from_thread(self._on_cone_done, None, str(exc))
        except Exception as exc:
            self.app.call_from_thread(self._on_cone_done, None, f"Cone search failed: {exc}")

    def _on_cone_done(self, result: ConeSearchResult | None, error: str | None) -> None:
        self._cone_busy = False
        self.query_one("#btn-cone-run", Button).disabled = False
        status = self.query_one("#cone-status", Static)
        tbl = self.query_one("#cone-results-table", DataTable)
        tbl.clear()

        if error is not None or result is None:
            status.update(f"[red]{error or 'Cone search failed.'}[/red]")
            return

        self._cone_results = list(result.events)
        for idx, ev in enumerate(self._cone_results):
            tbl.add_row(ev.name, ev.time or "", ev.event_type, ev.observatory or "", ev.instrument or "", key=str(idx))

        if self._cone_results:
            note = " (local cache updated)" if result.cache_updated else ""
            status.update(f"[green]Cone search returned {len(self._cone_results)} event(s){note}.[/green]")
            self.post_message(EventHighlighted(self._cone_results[0]))
        else:
            status.update("[yellow]Cone search returned 0 events in the requested region.[/yellow]")

    # ── Table Row Interactions ────────────────────────────────────────────────

    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
        ev = self._lookup_table_event(event.data_table.id, str(event.row_key.value))
        if ev is not None:
            self.post_message(EventHighlighted(ev))

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        ev = self._lookup_table_event(event.data_table.id, str(event.row_key.value))
        if ev is not None:
            self.post_message(OpenEventDetail(ev))

    def _lookup_table_event(self, table_id: str | None, key: str) -> Event | None:
        try:
            idx = int(key)
        except ValueError:
            return None
        source = self._cone_results if table_id == "cone-results-table" else self._query_results
        if 0 <= idx < len(source):
            return source[idx]
        return None
