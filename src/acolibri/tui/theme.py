"""Transparent frosted-glass and dark theme definitions for Astro-Colibri TUI.

Modern terminal emulators (Ghostty, iTerm2, Warp, WezTerm, Kitty, Alacritty,
Terminal.app) render translucency and backdrop blur ("frosted glass") only on
cells that use the terminal's default background color (SGR 49 / ``ansi_default``).
Textual's default ``textual-dark`` theme paints opaque ``#121212`` / ``#1e1e1e``
RGB backgrounds over every cell, blocking terminal translucency.

This module defines:
* ``astro-glass`` (default): Uses ``ansi=True`` so Textual disables its
  ``ANSIToTruecolor`` background conversion and preserves native ``ansi_default``
  across the canvas, panels, status bars, tables, inputs, and scrollbars, paired
  with a refined celestial accent palette and crisp borders.
* ``astro-dark``: Opaque deep-space slate theme for terminals where solid
  backing is preferred.
* ``ansi-dark``: Built-in pure 16-color ANSI theme for maximal terminal
  compatibility.
"""

from __future__ import annotations

import os
from typing import Any

from textual.app import App
from textual.theme import Theme

DEFAULT_TUI_THEME = "astro-glass"

ASTRO_GLASS_THEME = Theme(
    name="astro-glass",
    ansi=True,
    dark=True,
    primary="#38BDF8",
    secondary="#5B7A9D",
    accent="#7DD3FC",
    warning="#F5B971",
    error="#F87171",
    success="#4ADE80",
    foreground="ansi_default",
    background="ansi_default",
    surface="transparent",
    panel="transparent",
    boost="transparent",
    variables={
        # Keep native terminal glass everywhere — never paint solid ansi_black slabs.
        "ansi-background": "ansi_default",
        "ansi-foreground": "ansi_default",
        "surface": "transparent",
        "surface-active": "transparent",
        "panel": "transparent",
        "boost": "transparent",
        # Luminous celestial edges for glass surfaces.
        "border": "#38BDF8",
        "border-blurred": "#5B7A9D",
        # Focused cursor: high-contrast cosmic ocean pill; blurred: glowing cyan text on glass.
        "block-cursor-foreground": "#F8FAFC",
        "block-cursor-background": "#0369A1",
        "block-cursor-text-style": "bold",
        "block-cursor-blurred-foreground": "#38BDF8",
        "block-cursor-blurred-background": "ansi_default",
        "block-cursor-blurred-text-style": "bold",
        "block-hover-background": "ansi_default",
        # Transparent scrollbar track with subtle frosted-slate thumb.
        "scrollbar": "#5B7A9D",
        "scrollbar-hover": "#38BDF8",
        "scrollbar-active": "#7DD3FC",
        "scrollbar-background": "ansi_default",
        "scrollbar-background-hover": "ansi_default",
        "scrollbar-background-active": "ansi_default",
        "scrollbar-corner-color": "ansi_default",
        # Floating glass footer with crisp sky-cyan key hints.
        "footer-foreground": "ansi_default",
        "footer-background": "ansi_default",
        "footer-key-foreground": "#38BDF8",
        "footer-key-background": "transparent",
        "footer-description-foreground": "ansi_default",
        "footer-description-background": "ansi_default",
        "footer-item-background": "ansi_default",
        # Inputs & text selection readable over both dark and light translucent terminals.
        "input-cursor-background": "ansi_default",
        "input-cursor-foreground": "ansi_default",
        "input-cursor-text-style": "reverse",
        "input-selection-background": "#0369A1",
        "input-selection-foreground": "#F8FAFC",
        "screen-selection-background": "#0369A1",
        "screen-selection-foreground": "#F8FAFC",
        # Links & buttons.
        "link-color": "#38BDF8",
        "link-background": "transparent",
        "link-color-hover": "#F8FAFC",
        "link-background-hover": "#0369A1",
        "button-foreground": "ansi_default",
        "button-color-foreground": "ansi_default",
        "button-focus-text-style": "bold reverse",
    },
)

ASTRO_DARK_THEME = Theme(
    name="astro-dark",
    ansi=False,
    dark=True,
    primary="#38BDF8",
    secondary="#5B7A9D",
    accent="#7DD3FC",
    warning="#F5B971",
    error="#F87171",
    success="#4ADE80",
    foreground="#E2E8F0",
    background="#0F172A",
    surface="#162033",
    panel="#1E293B",
    variables={
        "footer-key-foreground": "#38BDF8",
        "block-cursor-background": "#0369A1",
        "block-cursor-foreground": "#F8FAFC",
        "button-color-foreground": "#0F172A",
    },
)

CUSTOM_THEMES: tuple[Theme, ...] = (
    ASTRO_GLASS_THEME,
    ASTRO_DARK_THEME,
)

THEME_CYCLE: tuple[tuple[str, str], ...] = (
    ("astro-glass", "Frosted Glass"),
    ("astro-dark", "Deep Space Dark"),
    ("ansi-dark", "ANSI High-Contrast"),
)

_THEME_LABELS: dict[str, str] = dict(THEME_CYCLE)

# Shared CSS refinements active only in native-ANSI / glass themes (`:ansi`).
# Ensures built-in Textual widgets never inject opaque `ansi_black` or
# `ansi_bright_blue` rectangles, while floating overlays/modals use
# `background: ansi_default` (opaque to lower TUI layers, transparent to
# the terminal's frosted glass backdrop).
GLASS_SURFACE_CSS = """
Screen:ansi {
    background: ansi_default;
    color: ansi_default;
}

ModalScreen:ansi {
    background: transparent;
}

Header:ansi {
    background: ansi_default;
    color: ansi_default;
}

Footer:ansi {
    background: ansi_default;
    color: ansi_default;
}

DataTable:ansi {
    background: ansi_default;
    color: ansi_default;
}

DataTable:ansi > .datatable--header {
    background: ansi_default;
    color: $accent;
    text-style: bold underline;
}

DataTable:ansi > .datatable--header-hover {
    background: ansi_default;
    color: $primary;
    text-style: bold underline;
}

DataTable:ansi > .datatable--header-cursor {
    background: $block-cursor-background;
    color: $block-cursor-foreground;
    text-style: bold;
}

DataTable:ansi > .datatable--even-row,
DataTable:ansi > .datatable--odd-row {
    background: ansi_default;
}

DataTable:ansi > .datatable--fixed {
    background: ansi_default;
    color: $secondary;
}

DataTable:ansi > .datatable--hover {
    background: ansi_default;
    text-style: underline;
}

ListView:ansi {
    background: ansi_default;
}

ListView:ansi > ListItem.-hovered {
    background: ansi_default;
    text-style: underline;
}

Tree:ansi {
    background: ansi_default;
    color: ansi_default;
}

Tree:ansi > .tree--guides,
Tree:ansi > .tree--guides-hover {
    color: $border-blurred;
}

Tree:ansi:focus > .tree--guides,
Tree:ansi:focus > .tree--guides-hover {
    color: $secondary;
}

Input:ansi > .input--cursor {
    background: ansi_default;
    color: ansi_default;
    text-style: reverse;
}

RadioSet:ansi {
    background: transparent;
}

RadioSet:ansi > RadioButton > .toggle--button {
    background: ansi_default;
    color: $border-blurred;
}

RadioSet:ansi > RadioButton.-on > .toggle--button {
    background: ansi_default;
    color: $success;
    text-style: bold;
}

Button:ansi.-style-flat:focus,
Button:ansi.-style-default:focus {
    border: tall $border;
}

Button:ansi.-style-flat.-primary:focus,
Button:ansi.-style-default.-primary:focus {
    border: tall $primary;
}

Button:ansi.-style-flat.-warning:focus,
Button:ansi.-style-default.-warning:focus {
    border: tall $warning;
}

Button:ansi.-style-flat.-error:focus,
Button:ansi.-style-default.-error:focus {
    border: tall $error;
}

Button:ansi.-style-flat.-success:focus,
Button:ansi.-style-default.-success:focus {
    border: tall $success;
}

Tab:ansi.-active {
    color: $primary;
    text-style: not dim bold;
}

SelectOverlay:ansi {
    background: ansi_default;
    border: round $primary;
}

Toast:ansi {
    background: ansi_default;
    border: round $border-blurred;
}

Toast:ansi.-information {
    border-left: thick $success;
}

Toast:ansi.-warning {
    border-left: thick $warning;
}

Toast:ansi.-error {
    border-left: thick $error;
}
"""


def resolve_initial_theme(requested: str | None = None) -> str:
    """Resolve the startup theme from explicit argument, ``ACOLIBRI_THEME``, or default."""
    candidate = (requested or os.getenv("ACOLIBRI_THEME") or "").strip().lower()
    if candidate in _THEME_LABELS:
        return candidate
    return DEFAULT_TUI_THEME


def install_themes(app: App[Any], *, initial_theme: str | None = None) -> str:
    """Register Astro-Colibri themes on *app* and activate the initial frosted-glass theme."""
    for theme in CUSTOM_THEMES:
        app.register_theme(theme)
    chosen = resolve_initial_theme(initial_theme)
    app.theme = chosen
    return chosen


def theme_display_label(theme_name: str) -> str:
    """Return a human-readable display label for *theme_name*."""
    return _THEME_LABELS.get(theme_name, theme_name)


def next_theme(current_theme: str) -> tuple[str, str]:
    """Return ``(theme_name, display_label)`` for the next theme in ``THEME_CYCLE``."""
    names = [name for name, _ in THEME_CYCLE]
    try:
        idx = (names.index(current_theme) + 1) % len(THEME_CYCLE)
    except ValueError:
        idx = 0
    return THEME_CYCLE[idx]
