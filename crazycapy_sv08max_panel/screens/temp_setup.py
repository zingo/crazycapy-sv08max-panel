from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple

from ..chamber import (
    MAX_CHAMBER_SENSORS,
    format_temp,
    normalize_selection,
    sensor_label,
)
from ..compat.sv08max.pages import Page
from ..moonraker.state import PrinterState
from ..panel.protocol import TouchEvent, visibility
from ..panel.serial import Panel
from ..theme import CHAMBER_RANGE, heat_color, rgb565
from ..ui.draw import fill, text_font
from ..ui.overlay_style import STOCK_OVERLAY_STYLE
from .base import BaseScreen, ScreenContext


@dataclass(frozen=True)
class TempSetupPalette:
    bg: int
    panel: int
    border: int
    text: int
    muted: int
    accent: int
    button: int
    row: int
    row_selected: int
    badge: int


STOCK_PALETTE = TempSetupPalette(
    bg=STOCK_OVERLAY_STYLE.bg,
    panel=STOCK_OVERLAY_STYLE.panel,
    border=rgb565(96, 108, 128),
    text=STOCK_OVERLAY_STYLE.text,
    muted=rgb565(155, 165, 182),
    accent=STOCK_OVERLAY_STYLE.accent,
    button=STOCK_OVERLAY_STYLE.button,
    row=STOCK_OVERLAY_STYLE.panel,
    row_selected=STOCK_OVERLAY_STYLE.button,
    badge=STOCK_OVERLAY_STYLE.bg,
)

_SCREEN_W = 480
_SCREEN_H = 272
_HEADER_RECT = (8, 6, 464, 36)
_ROW_X = 12
_ROW_W = 456
_ROW_H = 26
_ROW_GAP = 3
_LIST_Y = 48
_MAX_ROWS = 6
_AUTO_RECT = (12, 228, 96, 34)
_PREV_RECT = (116, 228, 64, 34)
_NEXT_RECT = (188, 228, 64, 34)
_BACK_RECT = (8, 10, 70, 28)
_TITLE_X = 88
_TITLE_WIDTH = 204
_BADGE_CENTER_X = _ROW_X + _ROW_W - 24


class TempSetupScreen(BaseScreen):
    page = Page.TEMP_SETUP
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
        self._rows: List[Tuple[int, int, int, int, str, Optional[str]]] = []
        self._buttons: List[Tuple[Tuple[int, int, int, int], str]] = []
        self._options: List[Tuple[str, Optional[str]]] = []
        self._page_count = 1

    def reset(self) -> None:
        self._page = 0
        self._drawn = False
        self._rows = []
        self._buttons = []
        self._options = []
        self._page_count = 1

    def update(self) -> None:
        if self._drawn:
            return
        self.panel.send(visibility("t0", 0))
        self._draw()

    def handle_touch(self, event: TouchEvent, ctx: ScreenContext) -> bool:
        if not event.pressed or not event.valid():
            return False
        for left, top, width, height, kind, name in self._rows:
            if _contains((left, top, width, height), event.x, event.y):
                self._tap_option(kind, name, ctx)
                return True
        for rect, action in self._buttons:
            if _contains(rect, event.x, event.y):
                self._tap_button(action, ctx)
                return True
        return False

    def _tap_option(
        self, kind: str, name: Optional[str], ctx: ScreenContext
    ) -> None:
        if kind == "heater":
            ctx.set_chamber_display("heater")
            self._draw()
            return
        if name is None:
            return
        selection = normalize_selection(self.state.chamber_selection)
        if isinstance(selection, list):
            selected = list(selection)
        else:
            mode, names = self.state.chamber_display_mode()
            selected = list(names) if mode == "sensors" else []
        if name in selected:
            selected.remove(name)
        elif len(selected) < MAX_CHAMBER_SENSORS:
            selected.append(name)
        else:
            return
        ctx.set_chamber_display(selected)
        self._draw()

    def _tap_button(self, action: str, ctx: ScreenContext) -> None:
        if action == "back":
            ctx.return_page()
            return
        if action == "auto":
            ctx.set_chamber_display("auto")
            self._draw()
            return
        if action == "prev" and self._page > 0:
            self._page -= 1
            self._draw()
            return
        if action == "next" and (self._page + 1) * _MAX_ROWS < len(self._options):
            self._page += 1
            self._draw()

    def _options_list(self) -> List[Tuple[str, Optional[str]]]:
        options: List[Tuple[str, Optional[str]]] = []
        if self.state.has_chamber():
            options.append(("heater", None))
        for name in self.state.temp_sensor_names():
            options.append(("sensor", name))
        return options

    def _draw(self) -> None:
        p = self.palette
        self._options = self._options_list()
        page_count = max(
            1, (len(self._options) + _MAX_ROWS - 1) // _MAX_ROWS
        )
        self._page_count = page_count
        self._page = max(0, min(self._page, page_count - 1))
        mode, display_names = self.state.chamber_display_mode()
        selection = normalize_selection(self.state.chamber_selection)
        fill(self.panel, 0, 0, _SCREEN_W, _SCREEN_H, p.bg)
        fill(self.panel, *_HEADER_RECT, p.panel)
        _outline(self.panel, *_HEADER_RECT, p.border)
        text_font(
            self.panel,
            _TITLE_X,
            13,
            _TITLE_WIDTH,
            22,
            "CHAMBER DISPLAY",
            p.accent,
            p.panel,
            2,
            0,
        )
        text_font(
            self.panel,
            300,
            17,
            160,
            12,
            "Tap up to 2 sensors",
            p.muted,
            p.panel,
            1,
            1,
        )
        self._rows = []
        start = self._page * _MAX_ROWS
        for index, (kind, name) in enumerate(
            self._options[start : start + _MAX_ROWS]
        ):
            y = _LIST_Y + index * (_ROW_H + _ROW_GAP)
            self._draw_option(y, kind, name, mode, display_names)
        if not self._options:
            text_font(
                self.panel,
                20,
                110,
                440,
                18,
                "No temperature sensors detected",
                p.muted,
                p.bg,
                2,
                1,
            )
        self._buttons = []
        auto_active = selection == "auto"
        self._draw_button(_AUTO_RECT, "AUTO", active=auto_active)
        self._buttons.append((_AUTO_RECT, "auto"))
        if page_count > 1:
            self._draw_button(_PREV_RECT, "PREV", active=False)
            self._draw_button(_NEXT_RECT, "NEXT", active=False)
            self._buttons.append((_PREV_RECT, "prev"))
            self._buttons.append((_NEXT_RECT, "next"))
            text_font(
                self.panel,
                256,
                238,
                90,
                18,
                f"{self._page + 1}/{page_count}",
                p.text,
                p.bg,
                2,
                1,
            )
        else:
            text_font(
                self.panel,
                120,
                238,
                220,
                18,
                "Tap 1 / 2 to choose slots",
                p.muted,
                p.bg,
                1,
                1,
            )
        self._draw_back_button()
        self._buttons.append((_BACK_RECT, "back"))
        self._drawn = True

    def _draw_back_button(self) -> None:
        p = self.palette
        x, y, w, h = _BACK_RECT
        fill(self.panel, x, y, w, h, p.button)
        _outline(self.panel, x, y, w, h, p.border)
        text_font(
            self.panel,
            x + 2,
            y + (h - 12) // 2,
            w - 4,
            12,
            "BACK",
            p.text,
            p.button,
            1,
            1,
        )

    def _draw_option(
        self,
        y: int,
        kind: str,
        name: Optional[str],
        mode: str,
        display_names: List[str],
    ) -> None:
        p = self.palette
        if kind == "heater":
            active = mode == "heater"
            label = "Chamber heater"
            chamber = self.state.chamber
            if chamber is None:
                value = "-- / --"
            else:
                value = (
                    f"{format_temp(chamber.temperature)} / "
                    f"{format_temp(chamber.target)}"
                )
            selected_number: Optional[int] = None
            if chamber is None:
                value_color = p.muted
            else:
                value_color = heat_color(
                    chamber.temperature,
                    self.state.temp_ranges.get("chamber", CHAMBER_RANGE),
                )
        else:
            assert name is not None
            active = name in display_names
            label = sensor_label(name)
            temp = self.state.temp_sensors.get(name)
            value = (
                f"{format_temp(temp)} C" if temp is not None else "--"
            )
            value_color = (
                heat_color(
                    temp,
                    self.state.temp_ranges.get("chamber", CHAMBER_RANGE),
                )
                if temp is not None
                else p.muted
            )
            selected_number = (
                display_names.index(name) + 1 if name in display_names else None
            )
        bg = p.row_selected if active else p.row
        border = p.accent if active else p.border
        fill(self.panel, _ROW_X, y, _ROW_W, _ROW_H, bg)
        _outline(self.panel, _ROW_X, y, _ROW_W, _ROW_H, border)
        text_font(
            self.panel,
            _ROW_X + 10,
            y + 4,
            230,
            18,
            label,
            p.accent if active else p.text,
            bg,
            2,
            0,
        )
        text_font(
            self.panel,
            _ROW_X + 250,
            y + 5,
            168,
            16,
            value,
            value_color,
            bg,
            2,
            1,
        )
        if kind == "sensor":
            self._draw_badge(y, selected_number)
        self._rows.append((_ROW_X, y, _ROW_W, _ROW_H, kind, name))

    def _draw_badge(self, y: int, number: Optional[int]) -> None:
        p = self.palette
        rect = (_BADGE_CENTER_X - 13, y + 3, 26, 20)
        if number is not None:
            fill(self.panel, *rect, p.accent)
            text_font(
                self.panel,
                rect[0],
                rect[1] + 1,
                rect[2],
                18,
                str(number),
                p.bg,
                p.accent,
                2,
                1,
            )
            return
        fill(self.panel, *rect, p.badge)
        _outline(self.panel, *rect, p.border)

    def _draw_button(
        self, rect: Tuple[int, int, int, int], label: str, active: bool
    ) -> None:
        p = self.palette
        x, y, w, h = rect
        bg = p.accent if active else p.button
        border = p.accent if active else p.border
        color = p.bg if active else p.text
        fill(self.panel, x, y, w, h, bg)
        _outline(self.panel, x, y, w, h, border)
        text_font(
            self.panel,
            x + 2,
            y + 7,
            w - 4,
            18,
            label,
            color,
            bg,
            2,
            1,
        )


def _contains(
    rect: Tuple[int, int, int, int], x: int, y: int
) -> bool:
    left, top, width, height = rect
    return left <= x < left + width and top <= y < top + height


def _outline(
    panel: Panel, x: int, y: int, w: int, h: int, color: int
) -> None:
    fill(panel, x, y, w, 1, color)
    fill(panel, x, y + h - 1, w, 1, color)
    fill(panel, x, y, 1, h, color)
    fill(panel, x + w - 1, y, 1, h, color)
