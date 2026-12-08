"""Analytics pane displaying canonical statistics shared with CLI ``render_advanced_stats``."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import DataTable, Static

from ...workspace import AnalyticsSnapshot, FilterSpec, Workspace, WorkspaceSnapshot
from ..messages import NavigateRequested


class AnalyticsPane(VerticalScroll):
    """Canonical statistics dashboard (zero statistical divergence from CLI ``stats``)."""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._report: AnalyticsSnapshot | None = None

    def _ws(self) -> Workspace:
        return self.app.workspace  # type: ignore[attr-defined]

    def compose(self) -> ComposeResult:
        yield Static("[bold]Analytics[/bold]  [dim]Canonical Cache Statistics (Enter on a distribution row to filter Explorer)[/dim]", classes="pane-title")
        yield Static("", id="analytics-summary", classes="info-panel")
        yield Static("", id="analytics-sky", classes="info-panel")

        yield Static("[bold]Events per Month (Top 12)[/bold]", classes="section-subtitle")
        yield DataTable(id="analytics-monthly-table", cursor_type="row", zebra_stripes=True)

        with Horizontal(id="analytics-dist-grid"):
            with Vertical(classes="dist-col"):
                yield Static("[bold cyan]Type Distribution[/bold cyan]")
                yield DataTable(id="analytics-types-table", cursor_type="row", zebra_stripes=True)
            with Vertical(classes="dist-col"):
                yield Static("[bold cyan]Observatory Distribution (Top 15)[/bold cyan]")
                yield DataTable(id="analytics-obs-table", cursor_type="row", zebra_stripes=True)
            with Vertical(classes="dist-col"):
                yield Static("[bold cyan]Instrument Distribution (Top 15)[/bold cyan]")
                yield DataTable(id="analytics-inst-table", cursor_type="row", zebra_stripes=True)

    def on_mount(self) -> None:
        m_tbl = self.query_one("#analytics-monthly-table", DataTable)
        m_tbl.add_column("Month", width=12)
        m_tbl.add_column("Count", width=10)
        m_tbl.add_column("%", width=6)
        m_tbl.add_column("Bar")

        for tid, label in (
            ("#analytics-types-table", "Type"),
            ("#analytics-obs-table", "Observatory"),
            ("#analytics-inst-table", "Instrument"),
        ):
            tbl = self.query_one(tid, DataTable)
            tbl.add_column(label)
            tbl.add_column("Count", width=8)
            tbl.add_column("%", width=6)

        self.refresh_analytics()

    def refresh_from_snapshot(self, _snap: WorkspaceSnapshot) -> None:
        self.refresh_analytics()

    def refresh_analytics(self) -> None:
        """Render the exact ``AnalyticsSnapshot`` produced by ``Workspace.analytics()``."""
        report = self._ws().analytics()
        self._report = report

        summary_widget = self.query_one("#analytics-summary", Static)
        sky_widget = self.query_one("#analytics-sky", Static)
        m_tbl = self.query_one("#analytics-monthly-table", DataTable)
        t_tbl = self.query_one("#analytics-types-table", DataTable)
        o_tbl = self.query_one("#analytics-obs-table", DataTable)
        i_tbl = self.query_one("#analytics-inst-table", DataTable)

        for tbl in (m_tbl, t_tbl, o_tbl, i_tbl):
            tbl.clear()

        if report.total == 0:
            summary_widget.update("[yellow]No cached events available for analytics.[/yellow]")
            sky_widget.update("[dim]Sky coverage and time range unavailable without cached events.[/dim]")
            return

        summary_widget.update(
            f"[bold]Total events:[/bold] {report.total:,}   |   "
            f"[bold]Classified:[/bold] {report.classified_count:,} ({report.classified_pct}%)   |   "
            f"[bold]With coordinates:[/bold] {report.coord_count:,} ({report.coord_pct}%)   |   "
            f"[bold]Types:[/bold] {report.all_types_count}  "
            f"[bold]Observatories:[/bold] {report.all_observatories_count}  "
            f"[bold]Instruments:[/bold] {report.all_instruments_count}"
        )

        sky_lines: list[str] = []
        if report.sky_coverage is not None:
            sky = report.sky_coverage
            sky_lines.append(
                f"[bold]Sky Coverage:[/bold] RA {sky.ra_min:.2f}° – {sky.ra_max:.2f}°   |   "
                f"Dec {sky.dec_min:.2f}° – {sky.dec_max:.2f}°   "
                f"[dim]({sky.event_count}/{report.total} events)[/dim]"
            )
        else:
            sky_lines.append("[dim]Sky Coverage: No events with RA/Dec coordinates.[/dim]")

        if report.earliest_date and report.latest_date:
            sky_lines.append(
                f"[bold]Time Range:[/bold] {report.earliest_date} to {report.latest_date}   "
                f"[dim]({report.timestamped_count} events with timestamps)[/dim]"
            )
        sky_widget.update("\n".join(sky_lines))

        for idx, row in enumerate(report.monthly):
            bar = "█" * (row.percent // 5)
            m_tbl.add_row(row.label, str(row.count), f"{row.percent}%", bar, key=f"m-{idx}")

        for idx, row in enumerate(report.types):
            t_tbl.add_row(row.label, str(row.count), f"{row.percent}%", key=f"t-{idx}")

        for idx, row in enumerate(report.observatories):
            o_tbl.add_row(row.label, str(row.count), f"{row.percent}%", key=f"o-{idx}")

        for idx, row in enumerate(report.instruments):
            i_tbl.add_row(row.label, str(row.count), f"{row.percent}%", key=f"i-{idx}")

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        """Jump to Event Explorer filtered by the selected distribution row."""
        if self._report is None:
            return
        tid = event.data_table.id
        key = str(event.row_key.value or "")
        try:
            idx = int(key.split("-", 1)[1])
        except (IndexError, ValueError):
            return

        if tid == "analytics-types-table" and 0 <= idx < len(self._report.types):
            self.post_message(NavigateRequested("explorer", filter_spec=FilterSpec.by_type(self._report.types[idx].label)))
        elif tid == "analytics-obs-table" and 0 <= idx < len(self._report.observatories):
            self.post_message(NavigateRequested("explorer", filter_spec=FilterSpec.by_observatory(self._report.observatories[idx].label)))
        elif tid == "analytics-inst-table" and 0 <= idx < len(self._report.instruments):
            self.post_message(NavigateRequested("explorer", filter_spec=FilterSpec.by_instrument(self._report.instruments[idx].label)))
