"""Dark canvas calibration page."""

from __future__ import annotations

from typing import Dict, Optional, Tuple

from ...compat.sv08max.pages import CalibrationWidget, Page
from ...moonraker.state import PrinterState
from ...panel.protocol import TouchEvent, visibility
from ...panel.serial import Panel
from ...screens.base import ScreenContext
from ...screens.calibration import CalibrationScreen as StockCalibrationScreen
from ...ui.draw import fill, text_font
from .common.nav import SidebarController
from .common.style import (
    ACCENT,
    BG,
    BORDER,
    BUTTON_ACTIVE,
    BUTTON_BG,
    MUTED,
    PANEL,
    SCREEN_H,
    SCREEN_W,
    TEXT,
    WARNING,
    contains,
    draw_button,
    outline,
)

_BACK_RECT = (64, 8, 66, 26)
_TITLE_RECT = (138, 12, 320, 18)
_ROW_X = 64
_ROW_W = 408
_ROW_Y0 = 46
_ROW_H = 30
_ROW_STEP = 34
_SAVE_RECT = (316, 196, 156, 32)
_HINT_RECT = (64, 242, 408, 14)
_ROWS = (
    ("gantry", "Gantry Level", CalibrationWidget.GANTRY, False),
    ("vibration", "Vibration", CalibrationWidget.VIBRATION, False),
    ("pid", "Temp PID", CalibrationWidget.PID, False),
    ("eddy", "Eddy Calibration", CalibrationWidget.EDDY, True),
)
_ACTIONS: Dict[str, CalibrationWidget] = {
    action: widget for action, _label, widget, _warn in _ROWS
}


class CalibrationScreen(StockCalibrationScreen):
    page = Page.CALIBRATION

    def __init__(
        self,
        panel: Panel,
        state: PrinterState,
        display_page: int = 1,
    ) -> None:
        super().__init__(panel, state)
        self.panel = panel
        self.state = state
        self.display_page = display_page
        self._sidebar = SidebarController(panel, "settings")
        self._drawn_key: Optional[object] = None
        self._pressed: Optional[str] = None

    def reset(self) -> None:
        self._sidebar.reset()
        self._drawn_key = None
        self._pressed = None

    def _row_rects(self) -> Dict[str, Tuple[int, int, int, int]]:
        rects = {}
        for index, (action, _label, _widget, _warning) in enumerate(_ROWS):
            y = _ROW_Y0 + index * _ROW_STEP
            rects[action] = (_ROW_X, y, _ROW_W, _ROW_H)
        return rects

    def _draw_row(
        self,
        action: str,
        label: str,
        warning: bool,
        pressed: bool,
    ) -> None:
        x, y, w, h = self._row_rects()[action]
        done = action in self.completed
        bg = BUTTON_ACTIVE if pressed else PANEL
        border = ACCENT if (pressed or done) else BORDER
        fill(self.panel, x, y, w, h, bg)
        outline(self.panel, x, y, w, h, border)
        color = WARNING if warning else (ACCENT if done else TEXT)
        text_font(
            self.panel, x + 10, y + 8, 250, 14, label,
            color, bg, 2, 0,
        )
        status = (
            "DONE" if done else (
                "MAINSAIL/FLUIDD" if warning else "TAP"
            )
        )
        status_color = (
            ACCENT if done else (WARNING if warning else MUTED)
        )
        text_font(
            self.panel, x + 260, y + 9, w - 270, 12, status,
            status_color, bg, 1, 2,
        )

    def _draw(self) -> None:
        self.panel.send(visibility("t0", 0))
        fill(self.panel, 0, 0, SCREEN_W, SCREEN_H, BG)
        self._sidebar.draw()
        draw_button(self.panel, _BACK_RECT, "BACK", BUTTON_BG, BORDER, TEXT)
        text_font(self.panel, *_TITLE_RECT, "CALIBRATION", ACCENT, BG, 2, 0)
        fill(self.panel, 64, 36, 408, 1, BORDER)
        for action, label, _widget, warning in _ROWS:
            self._draw_row(action, label, warning, False)
        save_ready = bool(self.completed)
        draw_button(
            self.panel, _SAVE_RECT, "SAVE",
            BUTTON_BG, ACCENT if save_ready else BORDER,
            ACCENT if save_ready else MUTED,
            pressed=self._pressed == "save",
        )
        text_font(
            self.panel, *_HINT_RECT,
            "SELECT A CALIBRATION ROUTINE", MUTED, BG, 1, 0,
        )

    def update(self) -> None:
        key = (frozenset(self.completed),)
        if key == self._drawn_key:
            return
        self._drawn_key = key
        self._pressed = None
        self._draw()

    def _redraw_action(self, action: str, pressed: bool) -> None:
        if action == "back":
            draw_button(
                self.panel, _BACK_RECT, "BACK", BUTTON_BG, BORDER, TEXT,
                pressed=pressed,
            )
            return
        if action == "save":
            save_ready = bool(self.completed)
            draw_button(
                self.panel, _SAVE_RECT, "SAVE",
                BUTTON_BG, ACCENT if save_ready else BORDER,
                ACCENT if save_ready else MUTED,
                pressed=pressed,
            )
            return
        for candidate, label, _widget, warning in _ROWS:
            if candidate == action:
                self._draw_row(action, label, warning, pressed)
                return

    def _activate(self, action: str, ctx: ScreenContext) -> None:
        if action == "back":
            self.handle_component(CalibrationWidget.BACK, ctx)
        elif action == "save":
            self.handle_component(CalibrationWidget.SAVE, ctx)
        else:
            widget = _ACTIONS.get(action)
            if widget is not None:
                self.handle_component(widget, ctx)

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool:
        handled = super().handle_component(widget, ctx)
        if handled:
            self._drawn_key = None
        return handled

    def handle_touch(self, event: TouchEvent, ctx: ScreenContext) -> bool:
        if not event.valid():
            return False
        if self._sidebar.handle_touch(event, ctx):
            return True
        if not event.pressed:
            if self._pressed is not None:
                pressed_action = self._pressed
                self._pressed = None
                self._redraw_action(pressed_action, False)
            return False
        action: Optional[str] = None
        if contains(_BACK_RECT, event.x, event.y):
            action = "back"
        elif contains(_SAVE_RECT, event.x, event.y):
            action = "save"
        else:
            action = next(
                (
                    candidate
                    for candidate, rect in self._row_rects().items()
                    if contains(rect, event.x, event.y)
                ),
                None,
            )
        if action is None:
            return False
        if self._pressed is not None:
            self._redraw_action(self._pressed, False)
        self._pressed = action
        self._redraw_action(action, True)
        self._activate(action, ctx)
        return True

    def handle_slider(self, widget: int, value: int, ctx: ScreenContext) -> bool:
        return False
