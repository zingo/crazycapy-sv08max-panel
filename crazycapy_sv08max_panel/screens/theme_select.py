"""Dynamic theme selection page on the canvas."""

from __future__ import annotations

from typing import List, Tuple

from ..compat.sv08max.pages import Page
from ..moonraker.state import PrinterState
from ..panel.protocol import TouchEvent, visibility
from ..panel.serial import Panel
from ..theme import rgb565
from ..themes import available_themes, normalize_theme
from ..ui.draw import fill, text_font
from .base import BaseScreen, ScreenContext

_BG = rgb565(12, 24, 29)
_PANEL = rgb565(24, 41, 47)
_BORDER = rgb565(64, 112, 126)
_TEXT = rgb565(238, 245, 248)
_MUTED = rgb565(146, 175, 185)
_ACCENT = rgb565(80, 205, 230)
_BUTTON = rgb565(36, 75, 86)
_BUTTON_ACTIVE = rgb565(31, 64, 74)
_SCREEN_W = 480
_SCREEN_H = 272
_ROW_X = 16
_ROW_Y = 52
_ROW_W = 448
_ROW_H = 26
_ROW_GAP = 4
_MAX_ROWS = 5
_BACK_RECT = (16, 228, 120, 32)
_PREV_RECT = (164, 228, 70, 32)
_NEXT_RECT = (334, 228, 70, 32)


class ThemeSelectScreen(BaseScreen):
    page = Page.THEME_SELECT

    def __init__(
        self,
        panel: Panel,
        state: PrinterState,
        display_page: int = 1,
    ) -> None:
        self.panel = panel
        self.state = state
        self.display_page = display_page
        self._page = 0
        self._drawn = False
        self._rows: List[Tuple[int, int, int, int, str]] = []
        self._themes: List[str] = []

    def reset(self) -> None:
        self._page = 0
        self._drawn = False
        self._rows = []
        self._themes = []

    def update(self) -> None:
        if not self._drawn:
            self.panel.send(visibility("t0", 0))
            self._draw()

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool:
        return False

    def handle_slider(self, widget: int, value: int, ctx: ScreenContext) -> bool:
        return False

    def handle_touch(self, event: TouchEvent, ctx: ScreenContext) -> bool:
        if not event.pressed or not event.valid():
            return False
        for left, top, width, height, theme in self._rows:
            if left <= event.x < left + width and top <= event.y < top + height:
                ctx.set_theme(theme)
                return True
        if _contains(_BACK_RECT, event.x, event.y):
            ctx.show_page(Page.SYSTEM)
            return True
        if len(self._themes) > _MAX_ROWS:
            if _contains(_PREV_RECT, event.x, event.y) and self._page > 0:
                self._page -= 1
                self._draw()
                return True
            if _contains(_NEXT_RECT, event.x, event.y) and (
                (self._page + 1) * _MAX_ROWS < len(self._themes)
            ):
                self._page += 1
                self._draw()
                return True
        return False

    def _outline(self, x: int, y: int, w: int, h: int, color: int) -> None:
        fill(self.panel, x, y, w, 1, color)
        fill(self.panel, x, y + h - 1, w, 1, color)
        fill(self.panel, x, y, 1, h, color)
        fill(self.panel, x + w - 1, y, 1, h, color)

    def _button(
        self, rect: Tuple[int, int, int, int], label: str
    ) -> None:
        x, y, w, h = rect
        fill(self.panel, x, y, w, h, _BUTTON)
        self._outline(x, y, w, h, _BORDER)
        text_font(self.panel, x + 4, y + 7, w - 8, 18, label, _TEXT, _BUTTON, 2, 1)

    def _draw(self) -> None:
        self._themes = available_themes()
        current = normalize_theme(self.state.ui_theme)
        page_count = max(1, (len(self._themes) + _MAX_ROWS - 1) // _MAX_ROWS)
        self._page = max(0, min(self._page, page_count - 1))
        fill(self.panel, 0, 0, _SCREEN_W, _SCREEN_H, _BG)
        fill(self.panel, 8, 8, 464, 36, _PANEL)
        self._outline(8, 8, 464, 36, _BORDER)
        text_font(
            self.panel, 20, 15, 400, 22, "Theme", _ACCENT, _PANEL, 2, 0
        )
        text_font(
            self.panel,
            20,
            48,
            440,
            16,
            f"Current: {current}",
            _MUTED,
            _BG,
            1,
            0,
        )
        self._rows = []
        start = self._page * _MAX_ROWS
        for index, theme in enumerate(
            self._themes[start : start + _MAX_ROWS]
        ):
            y = _ROW_Y + 14 + index * (_ROW_H + _ROW_GAP)
            active = theme == current
            bg = _BUTTON_ACTIVE if active else _PANEL
            border = _ACCENT if active else _BORDER
            fill(self.panel, _ROW_X, y, _ROW_W, _ROW_H, bg)
            self._outline(_ROW_X, y, _ROW_W, _ROW_H, border)
            label = f"{theme}  (current)" if active else theme
            text_font(
                self.panel,
                _ROW_X + 12,
                y + 4,
                _ROW_W - 24,
                18,
                label,
                _ACCENT if active else _TEXT,
                bg,
                2,
                0,
            )
            self._rows.append((_ROW_X, y, _ROW_W, _ROW_H, theme))
        self._button(_BACK_RECT, "Back")
        if page_count > 1:
            self._button(_PREV_RECT, "Prev")
            self._button(_NEXT_RECT, "Next")
            text_font(
                self.panel,
                242,
                236,
                84,
                18,
                f"{self._page + 1}/{page_count}",
                _TEXT,
                _BG,
                2,
                1,
            )
        self._drawn = True


def _contains(
    rect: Tuple[int, int, int, int], x: int, y: int
) -> bool:
    left, top, width, height = rect
    return left <= x < left + width and top <= y < top + height
