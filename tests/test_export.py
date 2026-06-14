"""Tests for acolibri.export."""
import tempfile
from pathlib import Path


from acolibri.models import Event, normalize_events
from acolibri.export import export_xml, export_json, export_events


def _events():
    """Return a list of test Event objects."""
    raw = [
        {"type": "grb", "source_name": "GRB123", "ra": 10.5, "dec": 45.0},
        {"type": "sne", "source_name": "SN2024abc"},
    ]
    return normalize_events(raw)


def test_export_json_string():
    """Test exporting events to a JSON string."""
    events = _events()
    result = export_json(events)
    assert '"type": "grb"' in result
    assert '"source_name": "GRB123"' in result


def test_export_xml_string():
    """Test exporting events to an XML string."""
    events = _events()
    result = export_xml(events)
    assert "<voevents>" in result
    assert "<field name=\"type\">grb</field>" in result


def test_export_json_to_file():
    """Test exporting events to a JSON file."""
    events = _events()
    with tempfile.NamedTemporaryFile(suffix=".json", mode="w", delete=False) as f:
        path = Path(f.name)
    try:
        export_json(events, output=path)
        content = path.read_text()
        assert '"type": "grb"' in content
    finally:
        path.unlink(missing_ok=True)


def test_export_xml_to_file():
    """Test exporting events to an XML file."""
    events = _events()
    with tempfile.NamedTemporaryFile(suffix=".xml", mode="w", delete=False) as f:
        path = Path(f.name)
    try:
        export_xml(events, output=path)
        content = path.read_text()
        assert "<voevents>" in content
    finally:
        path.unlink(missing_ok=True)


def test_export_events_default_json():
    """Test export_events defaults to JSON format."""
    events = _events()
    result = export_events(events)
    assert isinstance(result, str)
    assert '"type": "grb"' in result


def test_export_events_xml():
    """Test export_events with explicit XML format."""
    events = _events()
    result = export_events(events, fmt="xml")
    assert "<voevents>" in result


def test_export_empty():
    """Test exporting an empty event list."""
    result = export_json([])
    assert result == "[]"
    result = export_xml([])
    assert "voevents" in result
