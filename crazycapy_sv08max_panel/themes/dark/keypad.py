"""Dark canvas temperature keypad page."""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from ...compat.sv08max.pages import Page
from ...moonraker.state import PrinterState
from ...panel.protocol import TouchEvent, visibility
from ...panel.serial import Panel
from ...screens.base import ScreenContext
from ...screens.keypad import (
    KeypadScreen as StockKeypadScreen,
)
from ...screens.keypad import (
    keypad_presets,
)
from ...ui.draw import BACK_RECT, fill, text_font
from .common.dialogs import (
    draw_dialog_button,
    draw_dialog_chrome,
)
from .common.style import (
    ACCENT,
    BORDER,
    MUTED,
    PANEL,
    CachedText,
    contains,
    draw_back_button,
    outline,
)

_DISPLAY_RECT = (8, 52, 464, 38)
_VALUE_RECT = (262, 56, 200, 28)
_PRESET_Y = 94
_PRESET_H = 28
_PRESET_GAP = 4
_KEY_W = 94
_KEY_H = 32
_COLS = (8, 106, 204)
_ROWS = (128, 163, 198, 233)
_ACTION_X = 304
_ACTION_W = 168

KEY_RECTS: Dict[str, Tuple[int, int, int, int]] = {}
for _digit, _col, _row in (
    ("7", 0, 0),
    ("8", 1, 0),
    ("9", 2, 0),
    ("4", 0, 1),
    ("5", 1, 1),
    ("6", 2, 1),
    ("1", 0, 2),
    ("2", 1, 2),
    ("3", 2, 2),
):
    KEY_RECTS[_digit] = (_COLS[_col], _ROWS[_row], _KEY_W, _KEY_H)
KEY_RECTS["0"] = (8, _ROWS[3], 290, _KEY_H)
KEY_RECTS["DEL"] = (_ACTION_X, _ROWS[0], _ACTION_W, _KEY_H)
KEY_RECTS["CLEAR"] = (_ACTION_X, _ROWS[1], _ACTION_W, _KEY_H)
KEY_RECTS["CANCEL"] = (_ACTION_X, _ROWS[2], _ACTION_W, _KEY_H)
KEY_RECTS["OK"] = (_ACTION_X, _ROWS[3], _ACTION_W, _KEY_H)


class KeypadScreen(StockKeypadScreen):
    page = Page.TEMP_KEYPAD
    uses_stock_objects = False

    def __init__(
        self,
        state: PrinterState,
        panel: Panel,
        display_page: int = 1,
    ) -> None:
        super().__init__(state, panel, display_page)
        self.panel = panel
        self.display_page = display_page
        self._input = "0"
        self._drawn = False
        self._pressed: Optional[str] = None
        self._text = CachedText()
        self._presets: List[Tuple[Tuple[int, int, int, int], str, int]] = []

    def configure(self, heater: str, range_key: str, label: str) -> None:
        super().configure(heater, range_key, label)
        self._input = str(int(round(self._target())))

    def reset(self) -> None:
        self._drawn = False
        self._pressed = None
        self._text.reset()

    def _target(self) -> float:
        if self.heater == "extruder":
            return self.state.extruder.target
        if self.heater == "heater_bed":
            return self.state.bed.target
        if self.state.chamber is not None:
            return self.state.chamber.target
        return 0.0

    def _range(self) -> Tuple[int, int]:
        low, high = self.state.temp_ranges.get(self.range_key, (0.0, 300.0))
        return int(round(low)), int(round(high))

    def update(self) -> None:
        if not self._drawn:
            self.panel.send(visibility("t0", 0))
            self._draw_chrome()
            self._text.reset()
            self._drawn = True
        self._sync_value()

    def _build_presets(self) -> List[Tuple[Tuple[int, int, int, int], str, int]]:
        presets = keypad_presets(self.state, self.heater, self.range_key)
        count = len(presets)
        if not count:
            return []
        width = (464 - _PRESET_GAP * (count - 1)) // count
        total = width * count + _PRESET_GAP * (count - 1)
        x0 = (480 - total) // 2
        return [
            (
                (
                    x0 + index * (width + _PRESET_GAP),
                    _PRESET_Y,
                    width,
                    _PRESET_H,
                ),
                label,
                value,
            )
            for index, (label, value) in enumerate(presets)
        ]

    def _draw_chrome(self) -> None:
        draw_dialog_chrome(
            self.panel,
            "SET TEMPERATURE",
            accent=ACCENT,
            border=ACCENT,
            title_x=88,
        )
        draw_back_button(self.panel, BACK_RECT, pressed=self._pressed == "BACK")
        fill(self.panel, *_DISPLAY_RECT, PANEL)
        outline(self.panel, *_DISPLAY_RECT, BORDER)
        low, high = self._range()
        text_font(
            self.panel,
            _DISPLAY_RECT[0] + 10,
            _DISPLAY_RECT[1] + 6,
            240,
            12,
            f"{self.label}  {low}-{high}C",
            MUTED,
            PANEL,
            1,
            0,
        )
        self._presets = self._build_presets()
        for index in range(len(self._presets)):
            self._draw_action(f"preset:{index}", False)
        for action in KEY_RECTS:
            self._draw_action(action, False)

    def _sync_value(self) -> None:
        self._text.set(
            self.panel,
            "value",
            _VALUE_RECT[0],
            _VALUE_RECT[1],
            _VALUE_RECT[2],
            _VALUE_RECT[3],
            self._input,
            ACCENT,
            PANEL,
            2,
            2,
        )

    def _draw_action(self, action: str, pressed: bool) -> None:
        if action == "BACK":
            draw_back_button(self.panel, BACK_RECT, pressed=pressed)
            return
        if action.startswith("preset:"):
            index = int(action.split(":", 1)[1])
            if index >= len(self._presets):
                return
            rect, label, value = self._presets[index]
            draw_dialog_button(
                self.panel,
                rect,
                f"{label} {value}",
                accent=ACCENT,
                pressed=pressed,
            )
            return
        draw_dialog_button(
            self.panel,
            KEY_RECTS[action],
            action,
            primary=action == "OK",
            accent=ACCENT,
            pressed=pressed,
        )

    def _append_digit(self, digit: str) -> bool:
        _, high = self._range()
        max_digits = max(1, len(str(max(0, high))))
        if self._input == "0":
            candidate = digit
        elif len(self._input) < max_digits:
            candidate = self._input + digit
        else:
            return False
        if int(candidate) > high:
            return False
        self._input = candidate
        return True

    def _backspace(self) -> None:
        if len(self._input) <= 1:
            self._input = "0"
        else:
            self._input = self._input[:-1]

    def _activate(self, action: str, ctx: ScreenContext) -> None:
        if action.startswith("preset:"):
            index = int(action.split(":", 1)[1])
            if index < len(self._presets):
                self._input = str(self._presets[index][2])
                self._sync_value()
        elif action.isdigit():
            if self._append_digit(action):
                self._sync_value()
        elif action == "DEL":
            self._backspace()
            self._sync_value()
        elif action == "CLEAR":
            self._input = "0"
            self._sync_value()
        elif action in ("BACK", "CANCEL"):
            ctx.return_page()
        elif action == "OK":
            self.handle_slider(0, int(self._input or "0"), ctx)

    def handle_touch(self, event: TouchEvent, ctx: ScreenContext) -> bool:
        if not event.valid():
            return False
        if not event.pressed:
            if self._pressed is not None:
                action = self._pressed
                self._pressed = None
                self._draw_action(action, False)
            return False
        items = [(BACK_RECT, "BACK")]
        items.extend(
            (rect, f"preset:{index}") for index, (rect, _label, _value) in enumerate(self._presets)
        )
        items.extend((rect, action) for action, rect in KEY_RECTS.items())
        for rect, action in items:
            if contains(rect, event.x, event.y):
                if self._pressed is not None:
                    self._draw_action(self._pressed, False)
                self._pressed = action
                self._draw_action(action, True)
                self._activate(action, ctx)
                return True
        return False
