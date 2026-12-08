"""Terminal-native multi-theme animated ASCII banner for Astro-Colibri's Welcome screen.

Provides two local, zero-dependency animated lettering themes inspired by ASCII Magic:
1. ``constellation`` — Constellation Lettering (star vertices connected by celestial lines).
2. ``particle-rain`` — Particle Rain Lettering (falling cosmic rain streams precipitating
   into glowing block letters with continuous background rain & sparks).

Each startup randomly selects a theme unless an explicit ``theme`` is requested.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable
from dataclasses import dataclass

from rich.text import Text
from textual.widgets import Static

# ── Theme 1: Constellation Lettering ──────────────────────────────────────────

_CONSTELLATION_GLYPHS: dict[str, tuple[str, ...]] = {
    "A": (
        "   *   ",
        "  / \\  ",
        " *   * ",
        " |   | ",
        " *---* ",
        " |   | ",
        " *   * ",
    ),
    "C": (
        " *---* ",
        "/      ",
        "*      ",
        "|      ",
        "*      ",
        "\\      ",
        " *---* ",
    ),
    "O": (
        " *---* ",
        "/     \\",
        "*     *",
        "|     |",
        "*     *",
        "\\     /",
        " *---* ",
    ),
    "L": (
        "*     ",
        "|     ",
        "|     ",
        "*     ",
        "|     ",
        "|     ",
        "*----*",
    ),
    "I": (
        "*-*-*",
        "  |  ",
        "  |  ",
        "  *  ",
        "  |  ",
        "  |  ",
        "*-*-*",
    ),
    "B": (
        "*---* ",
        "|    \\",
        "|    *",
        "*---* ",
        "|    *",
        "|    /",
        "*---* ",
    ),
    "R": (
        "*---* ",
        "|    \\",
        "|    *",
        "*---* ",
        "|  \\  ",
        "|   \\ ",
        "*    *",
    ),
}

_EDGE_DISPLAY: dict[str, str] = {
    "-": "─",
    "|": "│",
    "/": "╱",
    "\\": "╲",
}

_BG_STAR_GLYPHS: tuple[str, ...] = ("·", "˙", "·", "✧")


def _build_constellation_layout(
    word: str = "ACOLIBRI",
    *,
    pad_x: int = 5,
    pad_y: int = 1,
    letter_gap: int = 2,
) -> tuple[int, int, dict[tuple[int, int], tuple[str, int]], dict[tuple[int, int], float]]:
    """Precompute constellation vertices/edges and sparse ambient stars."""
    letters = [ch for ch in word.upper() if ch in _CONSTELLATION_GLYPHS] or list("ACOLIBRI")
    cells: dict[tuple[int, int], tuple[str, int]] = {}
    cursor_x = pad_x
    for letter_idx, ch in enumerate(letters):
        rows = _CONSTELLATION_GLYPHS[ch]
        width = max(len(r) for r in rows)
        for dy, row in enumerate(rows):
            for dx, sym in enumerate(row):
                if sym != " ":
                    cells[(cursor_x + dx, pad_y + dy)] = (sym, letter_idx)
        cursor_x += width + letter_gap

    total_w = cursor_x - letter_gap + pad_x
    total_h = 7 + pad_y * 2

    bg_map: dict[tuple[int, int], float] = {}
    for y in range(total_h):
        for x in range(total_w):
            if (x, y) in cells:
                continue
            if any((x + ox, y + oy) in cells for ox in (-1, 0, 1) for oy in (-1, 0, 1)):
                continue
            h = ((x * 37 + y * 83 + 11) ^ (x * y * 13 + 7)) % 53
            if h < 2:
                bg_map[(x, y)] = (h * 1.7 + x * 0.29 + y * 0.67) % (2 * math.pi)

    return total_w, total_h, cells, bg_map


def render_constellation_frame(word: str = "ACOLIBRI", tick: int = 0) -> Text:
    """Render one frame of the Constellation Lettering animation."""
    total_w, total_h, cells, bg_map = _build_constellation_layout(word)
    reveal_progress = tick * 0.75
    wave_pos = (tick * 2.2) % (total_w + 18) - 9

    out = Text()
    for y in range(total_h):
        for x in range(total_w):
            cell = cells.get((x, y))
            if cell is not None:
                sym, letter_idx = cell
                if reveal_progress < letter_idx:
                    out.append(" ")
                    continue
                just_ignited = reveal_progress < letter_idx + 1.1
                dist_wave = abs(x - wave_pos)

                if sym == "*":
                    phase = math.sin(tick * 0.42 + x * 0.37 + y * 0.89)
                    if just_ignited:
                        out.append("★", style="bold bright_white")
                    elif dist_wave < 3.0 or phase > 0.65:
                        out.append("✦", style="bold bright_white")
                    elif phase > 0.15:
                        out.append("✦", style="bold bright_cyan")
                    elif phase > -0.35:
                        out.append("✧", style="bold yellow")
                    else:
                        out.append("✧", style="cyan")
                else:
                    edge_ch = _EDGE_DISPLAY.get(sym, sym)
                    if just_ignited:
                        out.append(edge_ch, style="bold cyan")
                    elif dist_wave < 4.5:
                        out.append(edge_ch, style="bold bright_cyan")
                    elif dist_wave < 9.0:
                        out.append(edge_ch, style="cyan")
                    else:
                        out.append(edge_ch, style="blue")
            elif (x, y) in bg_map:
                phase = math.sin(tick * 0.31 + bg_map[(x, y)])
                if phase > 0.72:
                    out.append(_BG_STAR_GLYPHS[(x + y) % len(_BG_STAR_GLYPHS)], style="bright_cyan")
                elif phase > 0.0:
                    out.append("·", style="dim cyan")
                else:
                    out.append("·", style="dim")
            else:
                out.append(" ")
        if y < total_h - 1:
            out.append("\n")

    return out


# ── Theme 2: Particle Rain Lettering ──────────────────────────────────────────

_RAIN_GLYPHS: dict[str, tuple[str, ...]] = {
    "A": (
        "  ###  ",
        " #   # ",
        "#     #",
        "#######",
        "#     #",
        "#     #",
        "#     #",
    ),
    "C": (
        " #### ",
        "#    #",
        "#     ",
        "#     ",
        "#     ",
        "#    #",
        " #### ",
    ),
    "O": (
        " ##### ",
        "#     #",
        "#     #",
        "#     #",
        "#     #",
        "#     #",
        " ##### ",
    ),
    "L": (
        "#     ",
        "#     ",
        "#     ",
        "#     ",
        "#     ",
        "#     ",
        "######",
    ),
    "I": (
        "#####",
        "  #  ",
        "  #  ",
        "  #  ",
        "  #  ",
        "  #  ",
        "#####",
    ),
    "B": (
        "##### ",
        "#    #",
        "#    #",
        "##### ",
        "#    #",
        "#    #",
        "##### ",
    ),
    "R": (
        "##### ",
        "#    #",
        "#    #",
        "##### ",
        "#  #  ",
        "#   # ",
        "#    #",
    ),
}

_RAIN_DROPS: tuple[str, ...] = ("•", "∙", "┆", "·", "˙")


def _build_rain_layout(
    word: str = "ACOLIBRI",
    *,
    pad_x: int = 5,
    pad_y: int = 1,
    letter_gap: int = 2,
) -> tuple[int, int, dict[tuple[int, int], tuple[int, int]]]:
    """Precompute letter cells mapped to ``(letter_idx, landing_tick)``."""
    letters = [ch for ch in word.upper() if ch in _RAIN_GLYPHS] or list("ACOLIBRI")
    cells: dict[tuple[int, int], tuple[int, int]] = {}
    cursor_x = pad_x
    for letter_idx, ch in enumerate(letters):
        rows = _RAIN_GLYPHS[ch]
        width = max(len(r) for r in rows)
        for dy, row in enumerate(rows):
            for dx, sym in enumerate(row):
                if sym == "#":
                    gx = cursor_x + dx
                    gy = pad_y + dy
                    # Particles precipitate from top and settle bottom-up per column
                    jitter = ((gx * 17 + gy * 31) % 5)
                    landing_tick = 3 + letter_idx * 2 + (6 - dy) + jitter
                    cells[(gx, gy)] = (letter_idx, landing_tick)
        cursor_x += width + letter_gap

    total_w = cursor_x - letter_gap + pad_x
    total_h = 7 + pad_y * 2
    return total_w, total_h, cells


def render_particle_rain_frame(word: str = "ACOLIBRI", tick: int = 0) -> Text:
    """Render one frame of the Particle Rain Lettering animation."""
    total_w, total_h, cells = _build_rain_layout(word)

    # Precompute active falling rain particles currently in flight during assembly
    in_flight: dict[tuple[int, int], int] = {}
    for (tx, ty), (_letter_idx, land_tick) in cells.items():
        if tick < land_tick:
            steps_left = land_tick - tick
            cur_y = ty - steps_left
            if 0 <= cur_y < total_h:
                # 0 = bright head, 1 = trail
                in_flight[(tx, cur_y)] = 0
            if 0 <= cur_y - 1 < total_h and (tx, cur_y - 1) not in in_flight:
                in_flight[(tx, cur_y - 1)] = 1

    # Continuous ambient rain columns streaming softly through empty space
    ambient_rain: dict[tuple[int, int], int] = {}
    for x in range(total_w):
        col_hash = (x * 43 + 19) % 11
        if col_hash < 4:
            speed = 1 if col_hash % 2 == 0 else 2
            period = total_h + 7 + (col_hash * 3)
            head_y = ((tick * speed) + x * 5) % period - 3
            for tail in range(3):
                ry = head_y - tail
                if 0 <= ry < total_h:
                    ambient_rain[(x, ry)] = min(tail, ambient_rain.get((x, ry), 99))

    shimmer_x = (tick * 2.0) % (total_w + 14) - 7

    out = Text()
    for y in range(total_h):
        for x in range(total_w):
            cell = cells.get((x, y))
            if cell is not None:
                _letter_idx, land_tick = cell
                if tick >= land_tick:
                    age = tick - land_tick
                    dist_shimmer = abs(x - shimmer_x)
                    pulse = math.sin(tick * 0.45 + x * 0.31 + y * 0.53)
                    if age == 0:
                        out.append("✦", style="bold bright_white")
                    elif age == 1:
                        out.append("█", style="bold bright_white")
                    elif dist_shimmer < 2.8:
                        out.append("█", style="bold bright_white")
                    elif dist_shimmer < 6.5 or pulse > 0.55:
                        out.append("█", style="bold bright_cyan")
                    elif pulse > -0.2:
                        out.append("▓", style="cyan")
                    else:
                        out.append("▓", style="bright_blue")
                    continue

            if (x, y) in in_flight:
                if in_flight[(x, y)] == 0:
                    out.append("•", style="bold bright_white")
                else:
                    out.append("┆", style="cyan")
            elif (x, y) in ambient_rain:
                tail = ambient_rain[(x, y)]
                if tail == 0:
                    out.append(_RAIN_DROPS[x % 2], style="bright_cyan")
                elif tail == 1:
                    out.append("┆", style="dim cyan")
                else:
                    out.append("·", style="dim")
            else:
                out.append(" ")
        if y < total_h - 1:
            out.append("\n")

    return out


# ── Theme Registry & Random Selection ─────────────────────────────────────────


@dataclass(frozen=True)
class BannerTheme:
    """Descriptor for an animated ASCII banner theme."""

    id: str
    label: str
    renderer: Callable[[str, int], Text]


BANNER_THEMES: dict[str, BannerTheme] = {
    "constellation": BannerTheme(
        id="constellation",
        label="Constellation Lettering",
        renderer=render_constellation_frame,
    ),
    "particle-rain": BannerTheme(
        id="particle-rain",
        label="Particle Rain Lettering",
        renderer=render_particle_rain_frame,
    ),
}

THEME_IDS: tuple[str, ...] = tuple(BANNER_THEMES.keys())


def choose_banner_theme(
    theme: str | None = None,
    *,
    rng: random.Random | None = None,
) -> str:
    """Resolve an explicit theme id or pick one randomly across ``BANNER_THEMES``."""
    if theme and theme in BANNER_THEMES:
        return theme
    picker = rng if rng is not None else random.SystemRandom()
    return picker.choice(THEME_IDS)


class AnimatedBanner(Static):
    """Multi-theme animated ASCII lettering banner widget for WelcomeScreen."""

    def __init__(
        self,
        word: str = "ACOLIBRI",
        *,
        theme: str | None = None,
        fps: float = 9.0,
        animate: bool = True,
        rng: random.Random | None = None,
        **kwargs,
    ) -> None:
        super().__init__(**kwargs)
        self._word = word
        self._theme_id = choose_banner_theme(theme, rng=rng)
        self._fps = max(1.0, fps)
        self._animate = animate
        self._tick = 0
        self._timer = None

    @property
    def theme_id(self) -> str:
        """Return the active banner theme identifier."""
        return self._theme_id

    @property
    def theme_label(self) -> str:
        """Return the human-readable display name of the active banner theme."""
        return BANNER_THEMES[self._theme_id].label

    def set_theme(self, theme_id: str) -> str:
        """Switch to *theme_id* and restart the animation from tick 0."""
        self._theme_id = choose_banner_theme(theme_id)
        self._tick = 0
        self._render_frame()
        return self._theme_id

    def cycle_theme(self) -> str:
        """Advance to the next registered banner theme and replay its entrance."""
        idx = THEME_IDS.index(self._theme_id)
        next_id = THEME_IDS[(idx + 1) % len(THEME_IDS)]
        return self.set_theme(next_id)

    def on_mount(self) -> None:
        """Render initial frame and start lightweight animation timer."""
        self._render_frame()
        if self._animate:
            self._timer = self.set_interval(1.0 / self._fps, self._advance)

    def on_unmount(self) -> None:
        """Stop animation timer cleanly when leaving Welcome screen."""
        if self._timer is not None:
            self._timer.stop()
            self._timer = None

    def _advance(self) -> None:
        self._tick += 1
        self._render_frame()

    def _render_frame(self) -> None:
        renderer = BANNER_THEMES[self._theme_id].renderer
        self.update(renderer(self._word, self._tick))


class ConstellationBanner(AnimatedBanner):
    """Backward-compatible wrapper pinning ``AnimatedBanner`` to ``constellation``."""

    def __init__(self, word: str = "ACOLIBRI", **kwargs) -> None:
        kwargs.setdefault("theme", "constellation")
        super().__init__(word=word, **kwargs)
