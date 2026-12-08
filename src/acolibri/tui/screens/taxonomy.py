"""Taxonomy & Catalog pane: 3-column Schema Browser and Classification Tree."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Label, ListItem, ListView, Static, TabbedContent, TabPane, Tree

from ...models import Event
from ...workspace import FilterSpec, TaxonomySnapshot, Workspace, WorkspaceSnapshot
from ..messages import NavigateRequested, OpenEventDetail


class _SchemaItem(ListItem):
    """ListItem holding a taxonomy category/value pair without static DOM IDs."""

    def __init__(self, category: str, value: str, count: int) -> None:
        label = f"{value}  [cyan]({count})[/cyan]" if count else f"{value}  [dim](0)[/dim]"
        super().__init__(Label(label))
        self.category = category
        self.value = value


class TaxonomyPane(Vertical):
    """Displays schema dimensions (Types, Observatories, Instruments) and classification tree."""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._snapshot: TaxonomySnapshot | None = None

    def _ws(self) -> Workspace:
        return self.app.workspace  # type: ignore[attr-defined]

    def compose(self) -> ComposeResult:
        yield Static("[bold]Taxonomy & Catalog[/bold]  [dim]Schema & Classification Tree (Enter to filter in Explorer)[/dim]", classes="pane-title")
        with TabbedContent(id="taxonomy-tabs"):
            with TabPane("Schema", id="tab-schema"):
                with Horizontal(id="taxonomy-schema-grid"):
                    for category, heading in (
                        ("types", "Event Types"),
                        ("observatories", "Observatories"),
                        ("instruments", "Instruments"),
                    ):
                        with Vertical(classes="schema-col"):
                            yield Static(f"[bold cyan]{heading}[/bold cyan]")
                            yield ListView(id=f"tax-list-{category}")

            with TabPane("Classification Tree", id="tab-tree"):
                yield Static(
                    "[dim]Hierarchy built via classifier.classify() (Group → Subtype → Observatory → Event). "
                    "Select an observatory/group to filter Explorer, or select an event to view Detail.[/dim]"
                )
                yield Tree("Universe", id="taxonomy-tree")

    def on_mount(self) -> None:
        self.refresh_taxonomy()

    def refresh_from_snapshot(self, _snap: WorkspaceSnapshot) -> None:
        self.refresh_taxonomy()

    def refresh_taxonomy(self) -> None:
        """Reload schema dimensions and classification tree from ``Workspace.taxonomy()``."""
        tax = self._ws().taxonomy()
        self._snapshot = tax

        for category in ("types", "observatories", "instruments"):
            lv = self.query_one(f"#tax-list-{category}", ListView)
            lv.clear()
            values = tax.schema.get(category, ())
            counts = tax.counts.get(category, {})
            for value in values:
                lv.append(_SchemaItem(category, value, counts.get(value, 0)))

        tree_widget = self.query_one("#taxonomy-tree", Tree)
        tree_widget.clear()
        root = tree_widget.root
        root.set_label(f"Universe ({tax.tree.count:,} events)")
        root.expand()

        for major in tax.tree.children:
            major_filter = FilterSpec.by_type(major.label.lower()) if major.label != "Unknown" else None
            major_node = root.add(
                f"{major.label} ({major.count:,})",
                data=("filter", major_filter),
                expand=True,
            )
            for subtype in major.children:
                sub_node = major_node.add(
                    f"{subtype.label} ({subtype.count:,})",
                    data=("filter", major_filter),
                )
                for obs in subtype.children:
                    obs_filter = FilterSpec.by_observatory(obs.label)
                    combined = (major_filter & obs_filter) if major_filter is not None else obs_filter
                    obs_node = sub_node.add(
                        f"{obs.label} ({obs.count:,})",
                        data=("filter", combined),
                    )
                    for ev in obs.events:
                        obs_node.add_leaf(ev.name, data=("event", ev))

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        """Jump to Event Explorer filtered by the selected schema value."""
        if not isinstance(event.item, _SchemaItem):
            return
        category = event.item.category
        value = event.item.value
        if category == "types":
            spec = FilterSpec.by_type(value)
        elif category == "observatories":
            spec = FilterSpec.by_observatory(value)
        else:
            spec = FilterSpec.by_instrument(value)
        self.post_message(NavigateRequested("explorer", filter_spec=spec))

    def on_tree_node_selected(self, event: Tree.NodeSelected) -> None:
        """Open Event Detail for event leaves or jump to Explorer for taxonomy branches."""
        data = event.node.data
        if not isinstance(data, tuple) or len(data) != 2:
            return
        kind, payload = data
        if kind == "event" and isinstance(payload, Event):
            self.post_message(OpenEventDetail(payload))
        elif kind == "filter" and isinstance(payload, FilterSpec):
            self.post_message(NavigateRequested("explorer", filter_spec=payload))
