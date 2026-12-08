"""Observer location persistence (JSON-backed)."""

import json
from dataclasses import dataclass
from pathlib import Path

from ._paths import DATA_DIR

OBSERVER_FILE = DATA_DIR / "observer.json"


@dataclass
class ObserverLocation:
    """A geographical observing site with latitude, longitude, elevation, and an optional name."""

    latitude: float
    longitude: float
    elevation: float = 0.0
    name: str = ""


def observer_file(data_dir: Path | None = None) -> Path:
    """Return the path to the observer configuration JSON file."""
    return (data_dir / "observer.json") if data_dir is not None else OBSERVER_FILE


def load_observer(path: Path | None = None) -> ObserverLocation | None:
    """Load the saved observer location from disk, or return None."""
    target = path if path is not None else OBSERVER_FILE
    if not target.exists():
        return None
    with target.open(encoding="utf-8") as f:
        data = json.load(f)
    return ObserverLocation(**data)


def save_observer(location: ObserverLocation, path: Path | None = None) -> None:
    """Persist *location* to ``observer.json`` under the data directory."""
    target = path if path is not None else OBSERVER_FILE
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8") as f:
        json.dump(
            {
                "latitude": location.latitude,
                "longitude": location.longitude,
                "elevation": location.elevation,
                "name": location.name,
            },
            f,
            indent=2,
        )


def clear_observer(path: Path | None = None) -> None:
    """Delete the saved observer file if it exists."""
    target = path if path is not None else OBSERVER_FILE
    if target.exists():
        target.unlink()
