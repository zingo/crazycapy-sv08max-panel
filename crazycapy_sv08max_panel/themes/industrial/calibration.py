"""Industrial calibration page with bottom navigation."""

from __future__ import annotations

from typing import Dict, Optional, Tuple

from ...panel.protocol import TouchEvent, visibility
from ...screens.base import ScreenContext
from ...ui.draw import fill, text_font
from .. import load_theme_palette
from ..custom_common import draw_button_box
from ..dark.calibration import _ROWS
from ..dark.calibration import CalibrationScreen as DarkCalibrationScreen
from ..dark.common.style import draw_back_button

P = load_theme_palette("industrial")

_BACK_RECT = (8, 8, 66, 26)
_TITLE_RECT = (84, 12, 190, 18)
_HINT_RECT = (240, 15, 232, 10)
_ROW_X = 8
_ROW_W = 464
_ROW_Y0 = 44
_ROW_H = 28
_ROW_STEP = 32
_SAVE_RECT = (8, 174, 464, 28)


class CalibrationScreen(DarkCalibrationScreen):
    page = DarkCalibrationScreen.page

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
        bg = P["button_active"] if pressed else P["panel"]
        border = P["accent"] if (pressed or done) else P["border"]
        fill(self.panel, x, y, w, h, bg)
        _outline(self.panel, x, y, w, h, border)
        color = P["warning"] if warning else (P["accent"] if done else P["text"])
        text_font(
            self.panel,
            x + 10,
            y + 7,
            250,
            14,
            label,
            color,
            bg,
            2,
            0,
        )
        status = "DONE" if done else ("MAINSAIL/FLUIDD" if warning else "TAP")
        status_color = P["accent"] if done else (P["warning"] if warning else P["muted"])
        text_font(
            self.panel,
            x + 260,
            y + 8,
            w - 270,
            12,
            status,
            status_color,
            bg,
            1,
            2,
        )

    def _draw_save(self, pressed: bool) -> None:
        save_ready = bool(self.completed)
        bg = P["text"] if pressed else P["button_bg"]
        fg = P["bg"] if pressed else (P["accent"] if save_ready else P["muted"])
        border = P["accent"] if (pressed or save_ready) else P["border"]
        draw_button_box(self.panel, _SAVE_RECT, "SAVE", bg=bg, border=border, color=fg)

    def _draw(self) -> None:
        self.panel.send(visibility("t0", 0))
        fill(self.panel, 0, 0, 480, 272, P["bg"])
        self._sidebar.draw()
        draw_back_button(self.panel, _BACK_RECT, pressed=self._pressed == "back")
        text_font(self.panel, *_TITLE_RECT, "CALIBRATION", P["accent"], P["bg"], 2, 0)
        text_font(
            self.panel,
            *_HINT_RECT,
            "SELECT A CALIBRATION ROUTINE",
            P["muted"],
            P["bg"],
            1,
            2,
        )
        fill(self.panel, 8, 38, 464, 1, P["border"])
        for action, label, _widget, warning in _ROWS:
            self._draw_row(action, label, warning, False)
        self._draw_save(self._pressed == "save")

    def _redraw_action(self, action: str, pressed: bool) -> None:
        if action == "back":
            draw_back_button(self.panel, _BACK_RECT, pressed=pressed)
            return
        if action == "save":
            self._draw_save(pressed)
            return
        for candidate, label, _widget, warning in _ROWS:
            if candidate == action:
                self._draw_row(action, label, warning, pressed)
                return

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
        if _contains(_BACK_RECT, event.x, event.y):
            action = "back"
        elif _contains(_SAVE_RECT, event.x, event.y):
            action = "save"
        else:
            action = next(
                (
                    candidate
                    for candidate, rect in self._row_rects().items()
                    if _contains(rect, event.x, event.y)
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


def _contains(rect: Tuple[int, int, int, int], x: int, y: int) -> bool:
    left, top, width, height = rect
    return left <= x < left + width and top <= y < top + height


def _outline(panel, x: int, y: int, w: int, h: int, color: int) -> None:
    fill(panel, x, y, w, 1, color)
    fill(panel, x, y + h - 1, w, 1, color)
    fill(panel, x, y, 1, h, color)
    fill(panel, x + w - 1, y, 1, h, color)
