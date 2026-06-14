"""Export event data to XML and JSON formats."""

import json
from pathlib import Path
from xml.dom import minidom
from xml.etree.ElementTree import Element, SubElement, tostring

from .models import Event


def export_xml(events: list[Event], output: Path | None = None) -> str:
    """Build a pretty-printed XML string from events. Optionally write to output path."""
    root = Element("voevents")
    for event in events:
        ev_elem = SubElement(root, "event")
        for field, value in event.display_fields():
            field_elem = SubElement(ev_elem, "field")
            field_elem.set("name", field)
            field_elem.text = value
    xml_str = minidom.parseString(tostring(root)).toprettyxml(indent="  ")
    if output:
        output.write_text(xml_str, encoding="utf-8")
    return xml_str


def export_json(events: list[Event], output: Path | None = None) -> str:
    """Build a JSON string from events. Optionally write to output path."""
    data = [event.raw for event in events]
    json_str = json.dumps(data, indent=2, default=str, ensure_ascii=False)
    if output:
        output.write_text(json_str, encoding="utf-8")
    return json_str


def export_events(
    events: list[Event],
    fmt: str = "json",
    output: Path | None = None,
) -> str:
    """Export events in the requested format (xml or json)."""
    if fmt == "xml":
        return export_xml(events, output)
    return export_json(events, output)
