"""Serializable filter AST and backward-compatible codec for ``saved_filters.json``.

Compiles ``FilterSpec`` expressions (supporting AND, OR, NOT, eq, contains) into
existing ``acolibri.filters.EventFilter`` predicates while preserving round-trip
compatibility with legacy flat dictionaries (e.g. ``{"type": "grb", "observatory": "Swift"}``).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

from .filters import EventFilter, by_field, by_field_contains, by_name, by_type
from .models import Event

RuleOp = Literal["eq", "contains"]
SpecOp = Literal["all", "rule", "and", "or", "not"]


@dataclass(frozen=True)
class FieldRule:
    """Leaf filter matching a single event field by equality or substring."""

    field: str
    value: str
    op: RuleOp = "eq"

    def label(self) -> str:
        """Return a human-readable label for this rule."""
        if self.op == "contains":
            return f"{self.field} contains {self.value}"
        return f"{self.field} == {self.value}"


@dataclass(frozen=True)
class FilterSpec:
    """Immutable, serializable filter AST supporting AND / OR / NOT composition."""

    op: SpecOp = "all"
    rule: FieldRule | None = None
    children: tuple[FilterSpec, ...] = ()

    @classmethod
    def empty(cls) -> FilterSpec:
        """Return a match-all filter specification."""
        return cls(op="all")

    @classmethod
    def eq(cls, field: str, value: str) -> FilterSpec:
        """Create a case-insensitive equality rule."""
        return cls(op="rule", rule=FieldRule(field=field, value=value, op="eq"))

    @classmethod
    def contains(cls, field: str, value: str) -> FilterSpec:
        """Create a case-insensitive substring rule."""
        return cls(op="rule", rule=FieldRule(field=field, value=value, op="contains"))

    @classmethod
    def by_type(cls, event_type: str) -> FilterSpec:
        """Create an event-type equality rule."""
        return cls.eq("type", event_type)

    @classmethod
    def by_observatory(cls, observatory: str) -> FilterSpec:
        """Create an observatory equality rule."""
        return cls.eq("observatory", observatory)

    @classmethod
    def by_instrument(cls, instrument: str) -> FilterSpec:
        """Create an instrument equality rule."""
        return cls.eq("instrument", instrument)

    @classmethod
    def all_of(cls, *specs: FilterSpec) -> FilterSpec:
        """Combine multiple specs with logical AND, ignoring empty specs."""
        parts: list[FilterSpec] = []
        for spec in specs:
            if spec.is_empty:
                continue
            if spec.op == "and":
                parts.extend(spec.children)
            else:
                parts.append(spec)
        if not parts:
            return cls.empty()
        if len(parts) == 1:
            return parts[0]
        return cls(op="and", children=tuple(parts))

    @classmethod
    def any_of(cls, *specs: FilterSpec) -> FilterSpec:
        """Combine multiple specs with logical OR, ignoring empty specs."""
        parts: list[FilterSpec] = []
        for spec in specs:
            if spec.is_empty:
                continue
            if spec.op == "or":
                parts.extend(spec.children)
            else:
                parts.append(spec)
        if not parts:
            return cls.empty()
        if len(parts) == 1:
            return parts[0]
        return cls(op="or", children=tuple(parts))

    def __and__(self, other: FilterSpec) -> FilterSpec:
        """Combine two filter specs with logical AND."""
        return FilterSpec.all_of(self, other)

    def __or__(self, other: FilterSpec) -> FilterSpec:
        """Combine two filter specs with logical OR."""
        return FilterSpec.any_of(self, other)

    def __invert__(self) -> FilterSpec:
        """Negate this filter spec with logical NOT."""
        if self.is_empty:
            return self
        if self.op == "not" and len(self.children) == 1:
            return self.children[0]
        return FilterSpec(op="not", children=(self,))

    @property
    def is_empty(self) -> bool:
        """Return True if this spec imposes no filtering constraints."""
        if self.op == "all":
            return True
        if self.op == "rule":
            return self.rule is None or not self.rule.value.strip()
        return len(self.children) == 0

    def summary(self) -> str:
        """Return a concise human-readable expression string."""
        if self.is_empty:
            return "All events"
        if self.op == "rule" and self.rule is not None:
            return self.rule.label()
        if self.op == "not" and self.children:
            return f"NOT ({self.children[0].summary()})"
        joiner = " AND " if self.op == "and" else " OR "
        return "(" + joiner.join(child.summary() for child in self.children) + ")"


def _by_name_contains(substring: str) -> EventFilter:
    """Create a filter matching substring across event name and primary identifiers."""
    needle = substring.lower()

    def _match(event: Event) -> bool:
        candidates = (
            event.name,
            str(event.get("source_name") or ""),
            str(event.get("identifier") or ""),
            str(event.get("archive_id") or ""),
            str(event.get("astro_colibri_id") or ""),
        )
        return any(needle in candidate.lower() for candidate in candidates)

    return EventFilter(_match, label=f"name contains {substring}")


def compile_filter_spec(spec: FilterSpec) -> EventFilter | None:
    """Compile a ``FilterSpec`` into an ``EventFilter`` using ``&``, ``|``, and ``~``."""
    if spec.is_empty:
        return None

    if spec.op == "rule" and spec.rule is not None:
        field = spec.rule.field
        value = spec.rule.value
        if spec.rule.op == "contains":
            if field == "name":
                return _by_name_contains(value)
            return by_field_contains(field, value)
        if field == "type":
            return by_type(value)
        if field == "name":
            return by_name(value)
        return by_field(field, value)

    if spec.op == "not" and spec.children:
        inner = compile_filter_spec(spec.children[0])
        return ~inner if inner is not None else None

    compiled = [c for child in spec.children if (c := compile_filter_spec(child)) is not None]
    if not compiled:
        return None

    result = compiled[0]
    for nxt in compiled[1:]:
        result = (result & nxt) if spec.op == "and" else (result | nxt)
    return result


def encode_filter_spec(spec: FilterSpec) -> dict[str, Any]:
    """Serialize ``FilterSpec`` to JSON-compatible dict.

    Simple single-rule or flat AND-of-equality specs with unique fields serialize
    as flat dicts (``{"type": "grb", "observatory": "Swift"}``) for 100% legacy CLI
    compatibility. Compound OR/NOT/contains specs serialize as ``{"_v": 2, ...}``.
    """
    if spec.is_empty:
        return {}

    if spec.op == "rule" and spec.rule is not None and spec.rule.op == "eq":
        return {spec.rule.field: spec.rule.value}

    if spec.op == "and" and all(
        c.op == "rule" and c.rule is not None and c.rule.op == "eq" for c in spec.children
    ):
        fields = [c.rule.field for c in spec.children if c.rule is not None]
        if len(fields) == len(set(fields)):
            return {c.rule.field: c.rule.value for c in spec.children if c.rule is not None}

    return {"_v": 2, **_encode_node(spec)}


def _encode_node(spec: FilterSpec) -> dict[str, Any]:
    """Recursively encode a FilterSpec AST node."""
    if spec.op == "rule" and spec.rule is not None:
        return {
            "op": "rule",
            "field": spec.rule.field,
            "value": spec.rule.value,
            "match": spec.rule.op,
        }
    return {
        "op": spec.op,
        "children": [_encode_node(c) for c in spec.children],
    }


def decode_filter_spec(data: dict[str, Any]) -> FilterSpec:
    """Deserialize either legacy flat dicts or v2 structured AST dicts into ``FilterSpec``."""
    if not isinstance(data, dict) or not data:
        return FilterSpec.empty()

    if data.get("_v") == 2 or ("op" in data and data["op"] in ("rule", "and", "or", "not", "all")):
        return _decode_node(data)

    # Legacy flat dict format: {"type": "grb", "observatory": "Swift"} or
    # legacy CLI `contains` entry: {"source_name contains SN": "source_name contains SN"}
    rules: list[FilterSpec] = []
    for key, value in data.items():
        if " contains " in key and str(value) == key:
            field, _, needle = key.partition(" contains ")
            rules.append(FilterSpec.contains(field.strip(), needle.strip()))
        else:
            rules.append(FilterSpec.eq(str(key), str(value)))
    return FilterSpec.all_of(*rules)


def _decode_node(node: dict[str, Any]) -> FilterSpec:
    """Recursively decode a v2 structured AST node."""
    op = node.get("op", "all")
    if op == "rule":
        field = str(node.get("field", ""))
        value = str(node.get("value", ""))
        match_op: RuleOp = "contains" if node.get("match") == "contains" else "eq"
        return FilterSpec(op="rule", rule=FieldRule(field=field, value=value, op=match_op))
    children = tuple(_decode_node(c) for c in node.get("children", []) if isinstance(c, dict))
    if op == "not":
        return ~children[0] if children else FilterSpec.empty()
    if op == "or":
        return FilterSpec.any_of(*children)
    if op == "and":
        return FilterSpec.all_of(*children)
    return FilterSpec.empty()
