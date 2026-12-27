"""Dynamic theme selection page on the canvas."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Tuple

from ..compat.sv08max.pages import Page
from ..moonraker.state import PrinterState
from ..panel.protocol import TouchEvent, visibility
from ..panel.serial import Panel
from ..theme import rgb565
from ..themes import available_themes, normalize_theme
from ..ui.draw import BACK_RECT, draw_back_button, fill, text_font
from .base import BaseScreen, ScreenContext

_TITLE_RECT = (88, 15, 150, 18)
_CURRENT_RECT = (250, 18, 222, 14)
_ROW_X = 8
_ROW_W = 464
_ROW_Y = 50
_ROW_H = 36
_ROW_STEP = 40
_MAX_ROWS = 4
_PREV_RECT = (8, 218, 90, 32)
_NEXT_RECT = (382, 218, 90, 32)
_PAGE_RECT = (110, 226, 260, 16)
_HINT_RECT = (8, 254, 464, 14)


@dataclass(frozen=True)
class ThemeSelectPalette:
    bg: int
    border: int
    text: int
    muted: int
    accent: int
    button: int
    row: int
    row_selected: int


STOCK_PALETTE = ThemeSelectPalette(
    bg=rgb565(57, 60, 65),
    border=rgb565(123, 121, 131),
    text=rgb565(255, 255, 255),
    muted=rgb565(179, 189, 204),
    accent=rgb565(0, 246, 255),
    button=rgb565(98, 101, 106),
    row=rgb565(49, 48, 49),
    row_selected=rgb565(70, 74, 82),
)


class ThemeSelectScreen(BaseScreen):
    page = Page.THEME_SELECT
    palette = STOCK_PALETTE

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
        self._rows: List[Tuple[Tuple[int, int, int, int], str]] = []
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
        for rect, theme in self._rows:
            if _contains(rect, event.x, event.y):
                ctx.set_theme(theme)
                return True
        if _contains(BACK_RECT, event.x, event.y):
            ctx.return_page()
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

    def _page_count(self) -> int:
        return max(1, (len(self._themes) + _MAX_ROWS - 1) // _MAX_ROWS)

    def _outline(self, x: int, y: int, w: int, h: int, color: int) -> None:
        fill(self.panel, x, y, w, 1, color)
        fill(self.panel, x, y + h - 1, w, 1, color)
        fill(self.panel, x, y, 1, h, color)
        fill(self.panel, x + w - 1, y, 1, h, color)

    def _draw_button(
        self,
        rect: Tuple[int, int, int, int],
        label: str,
        *,
        enabled: bool = True,
        font: int = 2,
        height: int = 16,
    ) -> None:
        p = self.palette
        x, y, w, h = rect
        border = p.border if enabled else p.muted
        color = p.text if enabled else p.muted
        fill(self.panel, x, y, w, h, p.button)
        self._outline(x, y, w, h, border)
        text_font(
            self.panel,
            x + 2,
            y + (h - height) // 2,
            w - 4,
            height,
            label,
            color,
            p.button,
            font,
            1,
        )

    def _draw_row(
        self,
        rect: Tuple[int, int, int, int],
        theme: str,
        current: str,
    ) -> None:
        p = self.palette
        x, y, w, h = rect
        active = theme == current
        bg = p.row_selected if active else p.row
        border = p.accent if active else p.border
        fill(self.panel, x, y, w, h, bg)
        self._outline(x, y, w, h, border)
        label = f"{theme}  (current)" if active else theme
        text_font(
            self.panel,
            x + 12,
            y + 9,
            w - 24,
            18,
            label,
            p.accent if active else p.text,
            bg,
            2,
            0,
        )

    def _draw(self) -> None:
        p = self.palette
        self._themes = available_themes()
        current = normalize_theme(self.state.ui_theme)
        page_count = self._page_count()
        self._page = max(0, min(self._page, page_count - 1))
        fill(self.panel, 0, 0, 480, 272, p.bg)
        draw_back_button(
            self.panel,
            BACK_RECT,
            button=p.button,
            border=p.border,
            color=p.text,
        )
        text_font(self.panel, *_TITLE_RECT, "THEME", p.accent, p.bg, 2, 0)
        text_font(
            self.panel,
            *_CURRENT_RECT,
            f"CURRENT: {current.upper()}",
            p.muted,
            p.bg,
            1,
            2,
        )
        fill(self.panel, 8, 42, 464, 1, p.border)
        self._rows = []
        start = self._page * _MAX_ROWS
        for index, theme in enumerate(
            self._themes[start : start + _MAX_ROWS]
        ):
            y = _ROW_Y + index * _ROW_STEP
            rect = (_ROW_X, y, _ROW_W, _ROW_H)
            self._draw_row(rect, theme, current)
            self._rows.append((rect, theme))
        if page_count > 1:
            self._draw_button(
                _PREV_RECT, "<", enabled=self._page > 0
            )
            self._draw_button(
                _NEXT_RECT, ">", enabled=self._page < page_count - 1
            )
            text_font(
                self.panel,
                *_PAGE_RECT,
                f"{self._page + 1}/{page_count}",
                p.muted,
                p.bg,
                1,
                1,
            )
        text_font(
            self.panel,
            *_HINT_RECT,
            "SELECT A THEME",
            p.muted,
            p.bg,
            1,
            0,
        )
        self._drawn = True


def _contains(
    rect: Tuple[int, int, int, int], x: int, y: int
) -> bool:
    left, top, width, height = rect
    return left <= x < left + width and top <= y < top + height
