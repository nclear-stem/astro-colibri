"""Tests for acolibri.filters."""
from acolibri.models import Event
from acolibri.filters import (
    EventFilter,
    by_type,
    by_field,
    by_field_contains,
    by_observatory,
    by_instrument,
    by_name,
    filter_events,
)


def _make_events():
    """Return a list of test Event objects with known types/observatories/instruments."""
    return [
        Event.from_raw({"type": "grb", "observatory": "Swift", "instrument": "BAT", "source_name": "GRB_A"}),
        Event.from_raw({"type": "grb", "observatory": "Fermi", "instrument": "GBM", "source_name": "GRB_B"}),
        Event.from_raw({"type": "sne", "observatory": "ZTF", "instrument": "Camera", "source_name": "SN_01"}),
    ]


def test_by_type():
    """Test filtering events by type."""
    events = _make_events()
    result = filter_events(events, by_type("grb"))
    assert len(result) == 2
    assert all(e.event_type == "grb" for e in result)


def test_by_field():
    """Test filtering events by a specific field value."""
    events = _make_events()
    result = filter_events(events, by_field("observatory", "Swift"))
    assert len(result) == 1
    assert result[0].get("observatory") == "Swift"


def test_by_field_contains():
    """Test filtering events by field substring match."""
    events = _make_events()
    result = filter_events(events, by_field_contains("source_name", "GRB"))
    assert len(result) == 2
    result2 = filter_events(events, by_field_contains("source_name", "SN"))
    assert len(result2) == 1


def test_combined_filters():
    """Test combining multiple filters to narrow results."""
    events = _make_events()
    result = filter_events(events, by_type("grb"), by_observatory("Swift"))
    assert len(result) == 1
    assert result[0].get("source_name") == "GRB_A"


def test_filter_and_operator():
    """Test the & operator for combining filters."""
    f1 = by_type("grb")
    f2 = by_observatory("Swift")
    combined = f1 & f2
    events = _make_events()
    result = [e for e in events if combined(e)]
    assert len(result) == 1


def test_filter_or_operator():
    """Test the | operator for combining filters."""
    f1 = by_type("grb")
    f2 = by_type("sne")
    combined = f1 | f2
    events = _make_events()
    result = [e for e in events if combined(e)]
    assert len(result) == 3


def test_filter_not_operator():
    """Test the ~ operator for inverting filters."""
    f = ~by_type("grb")
    events = _make_events()
    result = [e for e in events if f(e)]
    assert len(result) == 1
    assert result[0].event_type == "sne"


def test_filter_label():
    """Test that filter labels contain field and value info."""
    f = by_type("grb")
    assert "type" in f.label
    assert "grb" in f.label


def test_no_filters_returns_all():
    """Test that filter_events returns all events with no filters."""
    events = _make_events()
    result = filter_events(events)
    assert len(result) == 3


def test_eventfilter_identity():
    """Test that by_field returns an EventFilter instance."""
    f = by_field("type", "grb")
    assert isinstance(f, EventFilter)
    event = Event.from_raw({"type": "grb"})
    assert f(event)
