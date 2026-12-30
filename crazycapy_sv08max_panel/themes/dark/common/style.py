"""Shared palette and partial-update helpers for dark theme canvas pages."""

from __future__ import annotations

from typing import Dict, Optional, Tuple

from ....panel.serial import Panel
from ....theme import rgb565
from ....ui.draw import fill, text_font
from ...shared.coordinate_cube import CubeStyle

BG = rgb565(12, 24, 29)
PANEL = rgb565(24, 41, 47)
PANEL_DARK = rgb565(16, 30, 35)
HEADER = rgb565(52, 96, 110)
BORDER = rgb565(64, 112, 126)
TEXT = rgb565(238, 245, 248)
MUTED = rgb565(146, 175, 185)
ACCENT = rgb565(80, 205, 230)
GRID = rgb565(40, 66, 76)
PLOT_BG = rgb565(9, 18, 22)
BUTTON_BG = rgb565(36, 75, 86)
BUTTON_ACTIVE = rgb565(31, 64, 74)
ICON_MUTED = rgb565(111, 166, 181)
HEATER_BG = rgb565(14, 28, 33)
TRACK = rgb565(38, 60, 68)
STOP_BG = rgb565(145, 38, 44)
STOP_BORDER = rgb565(255, 90, 90)
WARNING = rgb565(255, 180, 60)

NOZZLE_COLOR = rgb565(255, 150, 70)
BED_COLOR = rgb565(80, 210, 255)
CHAMBER_COLOR = rgb565(150, 240, 130)

SCREEN_W = 480
SCREEN_H = 272

CUBE_STYLE = CubeStyle(
    background=PLOT_BG,
    border=BORDER,
    back=PANEL_DARK,
    floor=PANEL,
    side=BUTTON_ACTIVE,
    top=HEADER,
    edge=BORDER,
    front_edge=MUTED,
    guide=MUTED,
    marker=ACCENT,
    inner=PLOT_BG,
    grid=GRID,
    padding=12,
    marker_radius=4,
)


def contains(rect: Tuple[int, int, int, int], x: int, y: int) -> bool:
    left, top, width, height = rect
    return left <= x < left + width and top <= y < top + height


def outline(panel: Panel, x: int, y: int, w: int, h: int, color: int) -> None:
    fill(panel, x, y, w, 1, color)
    fill(panel, x, y + h - 1, w, 1, color)
    fill(panel, x, y, 1, h, color)
    fill(panel, x + w - 1, y, 1, h, color)


def draw_button_frame(
    panel: Panel,
    rect: Tuple[int, int, int, int],
    bg: int = BUTTON_BG,
    border: int = BORDER,
) -> None:
    x, y, w, h = rect
    fill(panel, x, y, w, h, bg)
    outline(panel, x, y, w, h, border)


def draw_button(
    panel: Panel,
    rect: Tuple[int, int, int, int],
    label: str,
    bg: int = BUTTON_BG,
    border: int = BORDER,
    color: int = TEXT,
    font: int = 1,
    height: int = 12,
    pressed: bool = False,
) -> None:
    x, y, w, h = rect
    if pressed:
        bg, border, color = ACCENT, TEXT, BG
    draw_button_frame(panel, rect, bg, border)
    text_font(
        panel,
        x + 2,
        y + (h - height) // 2,
        w - 4,
        height,
        label,
        color,
        bg,
        font,
        1,
    )


def draw_back_button(
    panel: Panel,
    rect: Tuple[int, int, int, int],
    pressed: bool = False,
    label: str = "BACK",
) -> None:
    draw_button(panel, rect, label, BUTTON_BG, BORDER, TEXT, pressed=pressed)


class CachedText:
    def __init__(self) -> None:
        self._cache: Dict[str, Tuple[object, int, int]] = {}

    def reset(self) -> None:
        self._cache.clear()

    def set(
        self,
        panel: Panel,
        key: str,
        x: int,
        y: int,
        w: int,
        h: int,
        value: object,
        color: int,
        bg: int,
        font: int = 2,
        align: int = 0,
    ) -> None:
        state = (value, color, bg)
        if self._cache.get(key) == state:
            return
        text_font(panel, x, y, w, h, str(value), color, bg, font, align)
        self._cache[key] = state


class DeltaBars:
    def __init__(self, track: int = TRACK) -> None:
        self.track = track
        self._states: Dict[str, Tuple[int, int]] = {}

    def reset(self) -> None:
        self._states.clear()

    def set(
        self,
        panel: Panel,
        key: str,
        x: int,
        y: int,
        w: int,
        h: int,
        width: int,
        color: int,
    ) -> None:
        width = max(0, min(w, width))
        state = (width, color)
        old: Optional[Tuple[int, int]] = self._states.get(key)
        if old == state:
            return
        self._states[key] = state
        old_width, old_color = old if old is not None else (0, color)
        if old is not None and old_width == width:
            if width:
                fill(panel, x, y, width, h, color)
            return
        if width > old_width:
            fill(panel, x + old_width, y, width - old_width, h, color)
        elif old_width > width:
            fill(
                panel,
                x + width,
                y,
                old_width - width,
                h,
                self.track,
            )
        elif width and old_color != color:
            fill(panel, x, y, width, h, color)
