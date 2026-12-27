"""Dark canvas fan and light control page."""

from __future__ import annotations

from typing import Optional

from ...compat.sv08max.pages import FanWidget, Page
from ...moonraker.state import PrinterState
from ...panel.protocol import TouchEvent, visibility
from ...panel.serial import Panel
from ...screens.base import ScreenContext
from ...screens.fan import FanScreen as StockFanScreen
from ...screens.fan import fan_label
from ...ui.draw import fill, text_font
from .common.style import (
    ACCENT,
    BG,
    BORDER,
    BUTTON_ACTIVE,
    BUTTON_BG,
    MUTED,
    PANEL,
    PANEL_DARK,
    TEXT,
    TRACK,
    CachedText,
    DeltaBars,
    contains,
    draw_button,
    outline,
)

_BACK_RECT = (8, 10, 70, 28)
_TITLE_RECT = (88, 15, 220, 18)
_LIGHT_RECT = (270, 12, 132, 28)
_ROW_X = 8
_ROW_W = 464
_ROW_GAP = 4
_ROW_AREA_TOP = 52
_ROW_AREA_HEIGHT = 212
_ROW_MAX_HEIGHT = 64
_TRACK_X = 18
_TRACK_W = 444
_TRACK_H = 14


class FanScreen(StockFanScreen):
    page = Page.FAN_LED

    def __init__(
        self,
        panel: Panel,
        state: PrinterState,
        display_page: int = 1,
    ) -> None:
        super().__init__(panel, state, display_page)
        self.panel = panel
        self.display_page = display_page
        self._drawn = False
        self._light_drawn: Optional[bool] = None
        self._pressed: Optional[str] = None
        self._drag_index: Optional[int] = None
        self._fan_count = -1
        self._row_ys: list[int] = []
        self._row_height = 0
        self._text = CachedText()
        self._bars = DeltaBars()

    def reset(self) -> None:
        self._drawn = False
        self._light_drawn = None
        self._pressed = None
        self._drag_index = None
        self._fan_count = -1
        self._row_ys = []
        self._row_height = 0
        self._text.reset()
        self._bars.reset()

    def update(self) -> None:
        count = min(4, len(self.state.fan_objects))
        if not self._drawn or count != self._fan_count:
            self.panel.send(visibility("t0", 0))
            self._draw_chrome()
            self._text.reset()
            self._bars.reset()
            self._drawn = True
        if self._light_drawn != self.state.lights_on:
            self._draw_light_button(False)
        self._sync_fans()

    def _draw_chrome(self) -> None:
        fill(self.panel, 0, 0, 480, 272, BG)
        outline(self.panel, 0, 0, 480, 272, ACCENT)
        fill(self.panel, 8, 8, 464, 38, PANEL)
        outline(self.panel, 8, 8, 464, 38, BORDER)
        fill(self.panel, 8, 46, 464, 2, ACCENT)
        draw_button(
            self.panel,
            _BACK_RECT,
            "BACK",
            BUTTON_ACTIVE if self._pressed == "back" else BUTTON_BG,
            ACCENT if self._pressed == "back" else BORDER,
            TEXT,
            pressed=self._pressed == "back",
        )
        text_font(
            self.panel, *_TITLE_RECT, "FANS / LIGHT", ACCENT, PANEL, 2, 0
        )
        self._draw_light_button(False)
        count = min(4, len(self.state.fan_objects))
        self._fan_count = count
        self._row_ys = []
        self._row_height = 0
        if count:
            gap = _ROW_GAP
            height = min(
                _ROW_MAX_HEIGHT,
                (_ROW_AREA_HEIGHT - gap * (count - 1)) // count,
            )
            total = height * count + gap * (count - 1)
            start = _ROW_AREA_TOP + (_ROW_AREA_HEIGHT - total) // 2
            self._row_height = height
            for index in range(count):
                y = start + index * (height + gap)
                self._row_ys.append(y)
                fill(self.panel, _ROW_X, y, _ROW_W, height, PANEL)
                outline(self.panel, _ROW_X, y, _ROW_W, height, BORDER)
                fill(
                    self.panel,
                    _TRACK_X,
                    y + height - 18,
                    _TRACK_W,
                    _TRACK_H,
                    TRACK,
                )

    def _draw_light_button(self, pressed: bool) -> None:
        on = self.state.lights_on
        label = "LIGHT ON" if on else "LIGHT OFF"
        if on:
            bg, border, color = BUTTON_ACTIVE, ACCENT, ACCENT
        else:
            bg, border, color = PANEL_DARK, BORDER, MUTED
        draw_button(
            self.panel,
            _LIGHT_RECT,
            label,
            bg,
            border,
            color,
            font=2,
            height=16,
            pressed=pressed,
        )
        self._light_drawn = on

    def _fan_percent(self, index: int) -> int:
        obj = self.fan_for_widget(index)
        if obj is None:
            return 0
        speed = self.state.fans.get(obj, 0.0)
        return int(round(max(0.0, min(1.0, speed)) * 100))

    def _sync_fans(self) -> None:
        if not self._row_ys:
            self._text.set(
                self.panel,
                "empty",
                20,
                142,
                440,
                24,
                "No fans configured",
                MUTED,
                BG,
                2,
                1,
            )
            return
        for index, y in enumerate(self._row_ys):
            obj = self.fan_for_widget(index)
            label = fan_label(obj) if obj else ""
            percent = self._fan_percent(index)
            self._text.set(
                self.panel,
                f"label{index}",
                _TRACK_X,
                y + 6,
                310,
                14,
                label,
                TEXT,
                PANEL,
                1,
                0,
            )
            self._draw_fan_value(index, percent, ACCENT)

    def _draw_fan_value(
        self,
        index: int,
        percent: int,
        color: int,
    ) -> None:
        y = self._row_ys[index]
        self._text.set(
            self.panel,
            f"value{index}",
            388,
            y + 4,
            74,
            18,
            f"{percent}%",
            color,
            PANEL,
            2,
            2,
        )
        track_area = _TRACK_W - 2
        width = int(round(track_area * max(0, min(100, percent)) / 100.0))
        self._bars.set(
            self.panel,
            f"fan{index}",
            _TRACK_X + 1,
            y + self._row_height - 17,
            track_area,
            _TRACK_H - 2,
            width,
            color,
        )

    def _percent_for_x(self, x: int) -> int:
        relative = x - _TRACK_X
        return int(
            round(
                max(0.0, min(1.0, relative / float(_TRACK_W - 1))) * 100
            )
        )

    def _redraw_button(self, action: str, pressed: bool) -> None:
        if action == "light":
            self._draw_light_button(pressed)
        elif action == "back":
            draw_button(
                self.panel,
                _BACK_RECT,
                "BACK",
                pressed=pressed,
            )

    def handle_touch(self, event: TouchEvent, ctx: ScreenContext) -> bool:
        if not event.valid():
            return False
        if self._drag_index is not None:
            index = self._drag_index
            obj = self.fan_for_widget(index)
            if obj is not None:
                percent = self._percent_for_x(event.x)
                self._draw_fan_value(index, percent, ACCENT)
                if event.pressed:
                    return True
                self.set_fan_percent(obj, percent, ctx)
            self._drag_index = None
            self._sync_fans()
            return True
        if not event.pressed:
            if self._pressed is not None:
                action = self._pressed
                self._pressed = None
                self._redraw_button(action, False)
            return False
        for rect, action in (
            (_LIGHT_RECT, "light"),
            (_BACK_RECT, "back"),
        ):
            if contains(rect, event.x, event.y):
                if self._pressed is not None:
                    self._redraw_button(self._pressed, False)
                self._pressed = action
                self._redraw_button(action, True)
                widget = (
                    FanWidget.SWITCH if action == "light" else FanWidget.CLOSE
                )
                self.handle_component(widget, ctx)
                return True
        for index, y in enumerate(self._row_ys):
            if not contains(
                (_ROW_X, y, _ROW_W, self._row_height), event.x, event.y
            ):
                continue
            if self.fan_for_widget(index) is None:
                return True
            self._drag_index = index
            percent = self._percent_for_x(event.x)
            self._draw_fan_value(index, percent, ACCENT)
            return True
        return False
