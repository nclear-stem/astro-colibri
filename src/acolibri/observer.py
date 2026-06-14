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


def load_observer() -> ObserverLocation | None:
    """Load the saved observer location from disk, or return None."""
    if not OBSERVER_FILE.exists():
        return None
    with OBSERVER_FILE.open() as f:
        data = json.load(f)
    return ObserverLocation(**data)


def save_observer(location: ObserverLocation) -> None:
    """Persist *location* to ``observer.json`` under the data directory."""
    OBSERVER_FILE.parent.mkdir(exist_ok=True)
    with OBSERVER_FILE.open("w") as f:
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


def clear_observer() -> None:
    """Delete the saved observer file if it exists."""
    if OBSERVER_FILE.exists():
        OBSERVER_FILE.unlink()
