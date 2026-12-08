"""Textual TUI package for Astro-Colibri."""

from ._legacy import (
    EventListScreen,
    ListBrowserScreen,
    SchemaScreen,
    StatsScreen,
    _copy,
)
from .app import AstroTUIApp
from .screens.event_detail import EventDetailScreen
from .wizard import (
    CredentialsScreen,
    InitializationScreen,
    ModeSelectScreen,
    StartupWizardApp,
    WelcomeScreen,
)

__all__ = [
    "AstroTUIApp",
    "CredentialsScreen",
    "EventDetailScreen",
    "EventListScreen",
    "InitializationScreen",
    "ListBrowserScreen",
    "ModeSelectScreen",
    "SchemaScreen",
    "StartupWizardApp",
    "StatsScreen",
    "WelcomeScreen",
    "_copy",
]
