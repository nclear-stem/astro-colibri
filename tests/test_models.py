"""Tests for acolibri.models."""
import pytest

from acolibri.models import Event, normalize_events, is_empty, stringify


def test_event_from_raw():
    """Test creating an Event from a raw dictionary."""
    raw = {"type": "grb", "source_name": "GRB123"}
    event = Event.from_raw(raw)
    assert event.name == "GRB123"
    assert event.event_type == "grb"


def test_event_defaults():
    """Test Event default values when created from empty data."""
    event = Event.from_raw({})
    assert event.name == ""
    assert event.event_type == "unknown"
    assert event.observatory == ""


def test_event_matches_type():
    """Test case-insensitive type matching on Event."""
    event = Event.from_raw({"type": "GRB"})
    assert event.matches_type("grb")
    assert event.matches_type("GRB")
    assert not event.matches_type("sne")


def test_event_matches():
    """Test generic field matching on Event."""
    event = Event.from_raw({"type": "grb", "observatory": "Swift"})
    assert event.matches("type", "grb")
    assert event.matches("observatory", "swift")
    assert not event.matches("type", "sne")


def test_event_has_field():
    """Test field existence checks on Event."""
    event = Event.from_raw({"type": "grb", "empty": None, "missing": ""})
    assert event.has_field("type")
    assert not event.has_field("empty")
    assert not event.has_field("missing")
    assert not event.has_field("nonexistent")


def test_event_display_fields():
    """Test display fields conversion to strings."""
    raw = {"type": "grb", "source_name": "GRB123", "ra": 10.5}
    event = Event.from_raw(raw)
    fields = dict(event.display_fields())
    assert fields.get("type") == "grb"
    assert fields.get("source_name") == "GRB123"
    assert fields.get("ra") == "10.5"


def test_event_compact_row():
    """Test compact row representation of an Event."""
    raw = {
        "source_name": "GRB123",
        "time": "2024-01-15T10:00:00",
        "observatory": "Swift",
        "instrument": "BAT",
        "comment": "test event",
    }
    event = Event.from_raw(raw)
    row = event.compact_row()
    assert len(row) == 5
    assert row[0] == "GRB123"


def test_normalize_events():
    """Test normalization of raw event dictionaries to Event objects."""
    raws = [{"type": "grb"}, {"type": "sne"}]
    events = normalize_events(raws)
    assert len(events) == 2
    assert all(isinstance(e, Event) for e in events)


def test_is_empty():
    """Test is_empty helper with various falsy and truthy values."""
    assert is_empty(None)
    assert is_empty("")
    assert is_empty([])
    assert is_empty({})
    assert not is_empty("hello")
    assert not is_empty(0)
    assert not is_empty(False)


def test_stringify():
    """Test stringify helper for different input types."""
    assert stringify("hello") == "hello"
    assert stringify(42) == "42"
    assert stringify(None) == "None"
