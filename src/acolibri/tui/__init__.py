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
from .theme import (
    ASTRO_DARK_THEME,
    ASTRO_GLASS_THEME,
    DEFAULT_TUI_THEME,
    THEME_CYCLE,
    install_themes,
)
from .wizard import (
    CredentialsScreen,
    InitializationScreen,
    ModeSelectScreen,
    StartupWizardApp,
    WelcomeScreen,
)

__all__ = [
    "ASTRO_DARK_THEME",
    "ASTRO_GLASS_THEME",
    "AstroTUIApp",
    "CredentialsScreen",
    "DEFAULT_TUI_THEME",
    "EventDetailScreen",
    "EventListScreen",
    "InitializationScreen",
    "ListBrowserScreen",
    "ModeSelectScreen",
    "SchemaScreen",
    "StartupWizardApp",
    "StatsScreen",
    "THEME_CYCLE",
    "WelcomeScreen",
    "_copy",
    "install_themes",
]
