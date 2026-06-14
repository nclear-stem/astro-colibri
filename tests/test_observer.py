"""Tests for acolibri.observer."""
from pathlib import Path


from acolibri.observer import ObserverLocation, save_observer, load_observer, clear_observer, OBSERVER_FILE


def _clean():
    """Clear the saved observer before each test."""
    clear_observer()


def test_save_and_load():
    """Test saving an observer location and loading it back."""
    _clean()
    loc = ObserverLocation(latitude=45.5, longitude=-73.5, elevation=200.0, name="Montreal")
    save_observer(loc)
    loaded = load_observer()
    assert loaded is not None
    assert loaded.latitude == 45.5
    assert loaded.longitude == -73.5
    assert loaded.elevation == 200.0
    assert loaded.name == "Montreal"
    _clean()


def test_clear():
    """Test clearing the saved observer location removes the file."""
    _clean()
    loc = ObserverLocation(latitude=0.0, longitude=0.0)
    save_observer(loc)
    assert OBSERVER_FILE.exists()
    clear_observer()
    assert not OBSERVER_FILE.exists()


def test_load_none():
    """Test loading returns None when no observer is saved."""
    _clean()
    assert load_observer() is None


def test_defaults():
    """Test ObserverLocation default elevation and name values."""
    loc = ObserverLocation(latitude=10.0, longitude=20.0)
    assert loc.elevation == 0.0
    assert loc.name == ""
