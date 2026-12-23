"""Dark canvas Move page (stock b101 / page 37 replacement)."""

from __future__ import annotations

import time
from typing import List, Optional, Tuple

from ...compat.sv08max.pages import MoveWidget, Page
from ...moonraker.state import PrinterState
from ...panel.protocol import TouchEvent, visibility
from ...panel.serial import Panel
from ...screens.base import ScreenContext
from ...screens.placeholders import not_implemented
from ...ui.draw import fill, filled_circle, text_font
from .common.nav import (
    draw_nav_button,
    draw_sidebar,
    nav_hotspots,
    nav_index,
)
from .common.style import (
    ACCENT,
    BED_COLOR,
    BG,
    BORDER,
    BUTTON_ACTIVE,
    BUTTON_BG,
    CHAMBER_COLOR,
    MUTED,
    PANEL,
    PANEL_DARK,
    SCREEN_H,
    SCREEN_W,
    TEXT,
    WARNING,
    CachedText,
    draw_button,
    outline,
)

_HEADER = (62, 6, 408, 30)
_POS_CARD = (62, 42, 408, 32)
_JOG_CARD = (62, 80, 266, 182)
_ACTION_CARD = (334, 80, 136, 182)
_STEP_RECTS = tuple((132 + i * 48, 98, 44, 22) for i in range(4))
_Y_PLUS_RECT = (130, 128, 56, 40)
_X_MINUS_RECT = (70, 173, 56, 40)
_HOME_XY_RECT = (130, 173, 56, 40)
_X_PLUS_RECT = (190, 173, 56, 40)
_Y_MINUS_RECT = (130, 218, 56, 40)
_Z_PLUS_RECT = (254, 128, 66, 40)
_HOME_Z_RECT = (254, 173, 66, 40)
_Z_MINUS_RECT = (254, 218, 66, 40)
_EXTRUDER_RECT = (342, 98, 120, 34)
_HOME_ALL_RECT = (342, 140, 120, 34)
_GANTRY_RECT = (342, 182, 120, 34)
_UNLOCK_RECT = (342, 224, 120, 34)

_STEPS = (1, 5, 10, 50)
_MOVE_SPEED = 7800

_STATIC_BUTTONS = (
    ("extruder", _EXTRUDER_RECT, "EXTRUDER", BUTTON_BG, BORDER, TEXT),
    ("y+", _Y_PLUS_RECT, "Y+", BUTTON_BG, CHAMBER_COLOR, CHAMBER_COLOR),
    ("x-", _X_MINUS_RECT, "X-", BUTTON_BG, ACCENT, ACCENT),
    ("home_xy", _HOME_XY_RECT, "HOME XY", BUTTON_ACTIVE, ACCENT, ACCENT),
    ("x+", _X_PLUS_RECT, "X+", BUTTON_BG, ACCENT, ACCENT),
    ("y-", _Y_MINUS_RECT, "Y-", BUTTON_BG, CHAMBER_COLOR, CHAMBER_COLOR),
    ("z+", _Z_PLUS_RECT, "Z+", BUTTON_BG, BED_COLOR, BED_COLOR),
    ("home_z", _HOME_Z_RECT, "HOME Z", BUTTON_BG, BORDER, TEXT),
    ("z-", _Z_MINUS_RECT, "Z-", BUTTON_BG, BED_COLOR, BED_COLOR),
    ("home_all", _HOME_ALL_RECT, "HOME ALL", BUTTON_BG, BORDER, TEXT),
    ("gantry", _GANTRY_RECT, "GANTRY LEVEL", BUTTON_BG, BORDER, TEXT),
    ("unlock", _UNLOCK_RECT, "UNLOCK MOTORS", BUTTON_BG, WARNING, WARNING),
)
_STATIC_BY_ACTION = {entry[0]: entry[1:] for entry in _STATIC_BUTTONS}


class MoveScreen:
    page = Page.MOVE

    def __init__(
        self,
        panel: Panel,
        state: PrinterState,
        display_page: int = 1,
    ) -> None:
        self.panel = panel
        self.state = state
        self.display_page = display_page
        self._drawn = False
        self._text = CachedText()
        self._pressed: Optional[str] = None
        self.step = 1
        self.step_index = 0
        self.homing_started = 0.0
        self._homed_state: Optional[bool] = None

    def reset(self) -> None:
        self._drawn = False
        self._text.reset()
        self._homed_state = None
        self._pressed = None

    def update(self) -> None:
        if not self._drawn:
            self.panel.send(visibility("t0", 0))
            fill(self.panel, 0, 0, SCREEN_W, SCREEN_H, BG)
            draw_sidebar(self.panel, "move")
            self._draw_chrome()
            self._text.reset()
            self._drawn = True
        self._sync_values()

    def animate(self, now: float) -> None:
        pass

    def _sync_values(self) -> None:
        state = self.state
        x, y, z = state.position
        for key, value, px, color in (
            ("x", x, 70, ACCENT),
            ("y", y, 196, CHAMBER_COLOR),
            ("z", z, 322, BED_COLOR),
        ):
            self._text.set(
                self.panel,
                key,
                px,
                50,
                118,
                18,
                f"{key.upper()}: {value:.1f}",
                color,
                PANEL,
                2,
                0,
            )
        homed = bool(state.homed_axes)
        if self._homed_state != homed:
            self._homed_state = homed
            filled_circle(self.panel, 346, 21, 4, ACCENT if homed else WARNING)
        self._text.set(
            self.panel,
            "homed",
            282,
            12,
            176,
            18,
            f"HOMED: {state.homed_axes.upper()}" if homed else "NOT HOMED",
            ACCENT if homed else WARNING,
            PANEL,
            2,
            2,
        )

    def _draw_panel(self, rect: Tuple[int, int, int, int], title: str) -> None:
        x, y, w, h = rect
        fill(self.panel, x, y, w, h, PANEL)
        outline(self.panel, x, y, w, h, BORDER)
        if title:
            text_font(self.panel, x + 8, y + 4, w - 16, 10, title, MUTED, PANEL, 1, 0)

    def _draw_step_chips(self) -> None:
        for index, (rect, step) in enumerate(zip(_STEP_RECTS, _STEPS)):
            if index == self.step_index:
                draw_button(self.panel, rect, str(step), BUTTON_ACTIVE, ACCENT, ACCENT)
            else:
                draw_button(self.panel, rect, str(step), PANEL_DARK, BORDER, MUTED)

    def _draw_chrome(self) -> None:
        self._draw_panel(_HEADER, "")
        text_font(self.panel, 74, 12, 180, 18, "MOVE", ACCENT, PANEL, 2, 0)
        fill(self.panel, _POS_CARD[0], _POS_CARD[1], _POS_CARD[2], _POS_CARD[3], PANEL)
        outline(
            self.panel,
            _POS_CARD[0],
            _POS_CARD[1],
            _POS_CARD[2],
            _POS_CARD[3],
            BORDER,
        )
        text_font(self.panel, 444, 49, 18, 12, "mm", MUTED, PANEL, 1, 0)
        self._draw_panel(_JOG_CARD, "JOG XY + Z")
        text_font(self.panel, 70, 101, 56, 12, "STEP mm", MUTED, PANEL, 1, 0)
        self._draw_step_chips()
        self._draw_panel(_ACTION_CARD, "ACTIONS")
        for _action, rect, label, bg, border, color in _STATIC_BUTTONS:
            draw_button(self.panel, rect, label, bg, border, color)

    def _redraw_action(self, action: str, pressed: bool) -> None:
        index = nav_index(action)
        if index is not None:
            draw_nav_button(self.panel, index, "move", pressed)
            return
        if action.startswith("step:"):
            index = int(action.split(":", 1)[1])
            rect = _STEP_RECTS[index]
            step = str(_STEPS[index])
            if index == self.step_index:
                draw_button(
                    self.panel,
                    rect,
                    step,
                    BUTTON_ACTIVE,
                    ACCENT,
                    ACCENT,
                    pressed=pressed,
                )
            else:
                draw_button(
                    self.panel,
                    rect,
                    step,
                    PANEL_DARK,
                    BORDER,
                    MUTED,
                    pressed=pressed,
                )
            return
        spec = _STATIC_BY_ACTION.get(action)
        if spec is not None:
            rect, label, bg, border, color = spec
            draw_button(self.panel, rect, label, bg, border, color, pressed=pressed)

    def _select_step(self, index: int) -> None:
        self.step_index = index
        self.step = _STEPS[index]
        self._draw_step_chips()

    def _relative_move(self, axis: str, amount: float) -> str:
        return f"G91\nG1 {axis}{amount:+g} F{_MOVE_SPEED}\nG90"

    def _jog(self, axis: str, direction: int, ctx: ScreenContext) -> None:
        amount = float(self.step)
        if axis == "Z" and direction < 0:
            amount = min(amount, max(0.0, self.state.position[2]))
            if amount <= 0:
                return
        ctx.run_gcode(self._relative_move(axis, direction * amount))

    def _home(self, action: str, ctx: ScreenContext) -> None:
        self.homing_started = time.monotonic()
        if action == "home_xy":
            ctx.run_gcode("G28 X\nG28 Y")
        elif action == "home_z":
            ctx.run_gcode("G28 Z")
        else:
            ctx.run_gcode("G28")
        ctx.show_page(Page.HOMING)

    def _activate(self, action: str, ctx: ScreenContext) -> None:
        if action == "home":
            ctx.show_page(Page.MAIN)
        elif action == "move":
            return
        elif action == "files":
            not_implemented(self.state, "File selection")
        elif action == "settings":
            ctx.show_page(Page.SYSTEM)
        elif action == "extruder":
            ctx.show_page(Page.FILAMENT)
        elif action.startswith("step:"):
            self._select_step(int(action.split(":", 1)[1]))
        elif action == "x+":
            self.state.move_error = ""
            self._jog("X", 1, ctx)
        elif action == "x-":
            self.state.move_error = ""
            self._jog("X", -1, ctx)
        elif action == "y+":
            self.state.move_error = ""
            self._jog("Y", 1, ctx)
        elif action == "y-":
            self.state.move_error = ""
            self._jog("Y", -1, ctx)
        elif action == "z+":
            self.state.move_error = ""
            self._jog("Z", 1, ctx)
        elif action == "z-":
            self.state.move_error = ""
            self._jog("Z", -1, ctx)
        elif action in ("home_xy", "home_z", "home_all"):
            self.state.move_error = ""
            self._home(action, ctx)
        elif action == "gantry":
            ctx.start_calibration("gantry")
        elif action == "unlock":
            self.state.move_error = ""
            ctx.run_gcode("M84")

    def handle_touch(self, event: TouchEvent, ctx: ScreenContext) -> bool:
        if not event.valid():
            return False
        if not event.pressed:
            if self._pressed is not None:
                self._redraw_action(self._pressed, False)
                self._pressed = None
            return False
        items: List[Tuple[Tuple[int, int, int, int], str]] = [
            (_EXTRUDER_RECT, "extruder"),
            (_Y_PLUS_RECT, "y+"),
            (_X_MINUS_RECT, "x-"),
            (_HOME_XY_RECT, "home_xy"),
            (_X_PLUS_RECT, "x+"),
            (_Y_MINUS_RECT, "y-"),
            (_Z_MINUS_RECT, "z-"),
            (_Z_PLUS_RECT, "z+"),
            (_HOME_Z_RECT, "home_z"),
            (_HOME_ALL_RECT, "home_all"),
            (_GANTRY_RECT, "gantry"),
            (_UNLOCK_RECT, "unlock"),
        ]
        for index, rect in enumerate(_STEP_RECTS):
            items.append((rect, f"step:{index}"))
        items.extend(((x, y, w, h), action) for x, y, w, h, action in nav_hotspots())
        for (x, y, w, h), action in items:
            if x <= event.x < x + w and y <= event.y < y + h:
                if self._pressed is not None:
                    self._redraw_action(self._pressed, False)
                self._pressed = action
                if action.startswith("step:"):
                    self._activate(action, ctx)
                    self._redraw_action(action, True)
                else:
                    self._redraw_action(action, True)
                    self._activate(action, ctx)
                return True
        return False

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool:
        if widget == MoveWidget.MENU_MAIN:
            self._activate("home", ctx)
            return True
        if widget == MoveWidget.MENU_TOOLS:
            return True
        if widget == MoveWidget.MENU_FILES:
            self._activate("files", ctx)
            return True
        if widget == MoveWidget.MENU_SETTINGS:
            self._activate("settings", ctx)
            return True
        if widget == 121:
            self._activate("extruder", ctx)
            return True
        if widget in (0, 1, 2, 3):
            self._select_step(widget)
            return True
        actions: dict[int, str] = {
            MoveWidget.X_PLUS: "x+",
            MoveWidget.X_MINUS: "x-",
            MoveWidget.Y_PLUS: "y+",
            MoveWidget.Y_MINUS: "y-",
            MoveWidget.Z_PLUS: "z+",
            MoveWidget.Z_MINUS: "z-",
            MoveWidget.HOME_XY: "home_xy",
            MoveWidget.HOME_Z: "home_z",
            MoveWidget.HOME_ALL: "home_all",
            MoveWidget.UNLOCK: "unlock",
        }
        action = actions.get(widget)
        if action is None:
            return False
        self._activate(action, ctx)
        return True

    def handle_slider(self, widget: int, value: int, ctx: ScreenContext) -> bool:
        return False
