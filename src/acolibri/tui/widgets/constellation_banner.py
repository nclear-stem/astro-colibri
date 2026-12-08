"""Backward-compatible re-exports for ``animated_banner``."""

from .animated_banner import (
    BANNER_THEMES,
    THEME_IDS,
    AnimatedBanner,
    BannerTheme,
    ConstellationBanner,
    choose_banner_theme,
    render_constellation_frame,
    render_particle_rain_frame,
)

__all__ = [
    "BANNER_THEMES",
    "THEME_IDS",
    "AnimatedBanner",
    "BannerTheme",
    "ConstellationBanner",
    "choose_banner_theme",
    "render_constellation_frame",
    "render_particle_rain_frame",
]
