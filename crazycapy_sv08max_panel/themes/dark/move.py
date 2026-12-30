"""Dark canvas Move page (stock b101 / page 37 replacement)."""

from __future__ import annotations

import time
from typing import List, Optional, Tuple

from ...compat.sv08max.pages import MoveWidget, Page
from ...moonraker.state import PrinterState
from ...panel.protocol import TouchEvent, visibility
from ...panel.serial import Panel
from ...screens.base import ScreenContext
from ...ui.draw import fill, filled_circle, text_font
from ..shared.coordinate_cube import CoordinateCube
from ..shared.move_glyphs import draw_move_icon
from .common.nav import (
    activate_nav,
    draw_sidebar,
    nav_hotspots,
    redraw_nav_button,
)
from .common.style import (
    ACCENT,
    BG,
    BORDER,
    BUTTON_ACTIVE,
    BUTTON_BG,
    CUBE_STYLE,
    MUTED,
    PANEL,
    PANEL_DARK,
    SCREEN_H,
    SCREEN_W,
    TEXT,
    WARNING,
    CachedText,
    contains,
    draw_button,
    outline,
)

_HEADER = (62, 6, 408, 28)
_POS_CARD = (62, 38, 408, 30)
_MOVE_CARD = (62, 72, 244, 184)
_CUBE_CARD = (310, 72, 160, 184)
_CUBE_RECT = (318, 96, 144, 148)
_STEP_LABEL_RECT = (70, 82, 52, 10)
_STEP_RECTS = tuple((128 + i * 36, 76, 32, 22) for i in range(4))
_XY_RECTS = {
    "y+": (125, 112, 50, 42),
    "x-": (70, 159, 50, 42),
    "x+": (180, 159, 50, 42),
    "y-": (125, 206, 50, 42),
}
_HOME_XY_RECT = (125, 159, 50, 42)
_Z_PLUS_RECT = (244, 112, 50, 42)
_HOME_Z_RECT = (244, 159, 50, 42)
_Z_MINUS_RECT = (244, 206, 50, 42)
_HEADER_SYMBOLS = (
    ("home_all", (330, 8, 30, 24), "home", BUTTON_ACTIVE, ACCENT, ACCENT),
    ("extruder", (364, 8, 30, 24), "extruder", BUTTON_BG, BORDER, TEXT),
    ("gantry", (398, 8, 30, 24), "gantry", BUTTON_BG, BORDER, TEXT),
    ("unlock", (432, 8, 30, 24), "unlock", BUTTON_BG, BORDER, TEXT),
)
_STEPS = (1, 5, 10, 50)
_MOVE_SPEED = 7800
_BUTTON_COLORS = (BUTTON_BG, BORDER, TEXT)
_HOME_COLORS = (BUTTON_ACTIVE, ACCENT, ACCENT)
_NAV_WIDGETS: dict[int, str] = {
    MoveWidget.MENU_MAIN: "home",
    MoveWidget.MENU_TOOLS: "move",
    MoveWidget.MENU_FILES: "files",
    MoveWidget.MENU_SETTINGS: "settings",
}


def _draw_symbol(
    panel: Panel,
    rect: Tuple[int, int, int, int],
    icon: str,
    bg: int,
    border: int,
    color: int,
    pressed: bool = False,
) -> None:
    if pressed:
        bg, border, color = ACCENT, TEXT, BG
    x, y, w, h = rect
    fill(panel, x, y, w, h, bg)
    outline(panel, x, y, w, h, border)
    draw_move_icon(panel, icon, x + (w - 16) // 2, y + (h - 16) // 2, color)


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
        self._cube = CoordinateCube(panel, _CUBE_RECT, CUBE_STYLE)

    def reset(self) -> None:
        self._drawn = False
        self._text.reset()
        self._homed_state = None
        self._pressed = None
        self._cube.reset()

    def update(self) -> None:
        if not self._drawn:
            self.panel.send(visibility("t0", 0))
            fill(self.panel, 0, 0, SCREEN_W, SCREEN_H, BG)
            draw_sidebar(self.panel, "move")
            self._draw_chrome()
            self._text.reset()
            self._drawn = True
        self._sync_values()

    def _sync_values(self) -> None:
        state = self.state
        x, y, z = state.position
        axes = state.homed_axes.lower()
        homed = bool(axes)
        all_homed = all(axis in axes for axis in "xyz")
        for key, value, px in (
            ("x", x, 70),
            ("y", y, 200),
            ("z", z, 330),
        ):
            self._text.set(
                self.panel,
                key,
                px,
                45,
                118,
                18,
                f"{key.upper()}: {value:.1f}",
                ACCENT,
                PANEL,
                2,
                0,
            )
        if self._homed_state != homed:
            self._homed_state = homed
            filled_circle(self.panel, 158, 21, 4, ACCENT if homed else WARNING)
        self._text.set(
            self.panel,
            "homed",
            168,
            13,
            146,
            14,
            f"HOMED: {axes.upper()}" if homed else "NOT HOMED",
            ACCENT if homed else WARNING,
            PANEL,
            1,
            0,
        )
        self._cube.set_position(x, y, z, all_homed)

    def _draw_panel(self, rect: Tuple[int, int, int, int], title: str) -> None:
        x, y, w, h = rect
        fill(self.panel, x, y, w, h, PANEL)
        outline(self.panel, x, y, w, h, BORDER)
        if title:
            text_font(self.panel, x + 8, y + 4, w - 16, 10, title, MUTED, PANEL, 1, 0)

    def _draw_step_chips(self) -> None:
        for index, (rect, step) in enumerate(zip(_STEP_RECTS, _STEPS)):
            if index == self.step_index:
                draw_button(
                    self.panel,
                    rect,
                    str(step),
                    BUTTON_ACTIVE,
                    ACCENT,
                    ACCENT,
                    height=14,
                )
            else:
                draw_button(
                    self.panel,
                    rect,
                    str(step),
                    PANEL_DARK,
                    BORDER,
                    MUTED,
                    height=14,
                )

    def _draw_chrome(self) -> None:
        self._draw_panel(_HEADER, "")
        text_font(self.panel, 74, 11, 80, 18, "MOVE", ACCENT, PANEL, 2, 0)
        fill(self.panel, *_POS_CARD, PANEL)
        outline(self.panel, *_POS_CARD, BORDER)
        text_font(self.panel, 450, 47, 16, 10, "mm", MUTED, PANEL, 1, 2)
        for _action, rect, icon, bg, border, color in _HEADER_SYMBOLS:
            _draw_symbol(self.panel, rect, icon, bg, border, color)

        self._draw_panel(_MOVE_CARD, "")
        text_font(
            self.panel,
            *_STEP_LABEL_RECT,
            "STEP mm",
            MUTED,
            PANEL,
            1,
            0,
        )
        self._draw_step_chips()
        fill(self.panel, 70, 102, 228, 1, BORDER)
        fill(self.panel, 237, 108, 1, 144, BORDER)
        for action, rect in _XY_RECTS.items():
            draw_button(
                self.panel,
                rect,
                action.upper(),
                *_BUTTON_COLORS,
                font=2,
                height=20,
            )
        _draw_symbol(
            self.panel,
            _HOME_XY_RECT,
            "home",
            *_HOME_COLORS,
        )
        for rect, label in (
            (_Z_PLUS_RECT, "Z+"),
            (_Z_MINUS_RECT, "Z-"),
        ):
            draw_button(
                self.panel,
                rect,
                label,
                *_BUTTON_COLORS,
                font=2,
                height=20,
            )
        _draw_symbol(self.panel, _HOME_Z_RECT, "home", *_HOME_COLORS)

        self._draw_panel(_CUBE_CARD, "POSITION")
        self._cube.draw_static()

    def _redraw_action(self, action: str, pressed: bool) -> None:
        if redraw_nav_button(self.panel, action, "move", pressed):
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
                    height=14,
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
                    height=14,
                    pressed=pressed,
                )
            return
        for candidate, rect, icon, bg, border, color in _HEADER_SYMBOLS:
            if candidate == action:
                _draw_symbol(
                    self.panel,
                    rect,
                    icon,
                    bg,
                    border,
                    color,
                    pressed=pressed,
                )
                return
        if action == "home_xy":
            _draw_symbol(
                self.panel,
                _HOME_XY_RECT,
                "home",
                *_HOME_COLORS,
                pressed=pressed,
            )
            return
        if action == "home_z":
            _draw_symbol(
                self.panel,
                _HOME_Z_RECT,
                "home",
                *_HOME_COLORS,
                pressed=pressed,
            )
            return
        if action in _XY_RECTS:
            draw_button(
                self.panel,
                _XY_RECTS[action],
                action.upper(),
                *_BUTTON_COLORS,
                font=2,
                height=20,
                pressed=pressed,
            )
            return
        if action == "z+":
            draw_button(
                self.panel,
                _Z_PLUS_RECT,
                "Z+",
                *_BUTTON_COLORS,
                font=2,
                height=20,
                pressed=pressed,
            )
            return
        if action == "z-":
            draw_button(
                self.panel,
                _Z_MINUS_RECT,
                "Z-",
                *_BUTTON_COLORS,
                font=2,
                height=20,
                pressed=pressed,
            )
            return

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

    def _activate(self, action: str, ctx: ScreenContext) -> None:
        if activate_nav(action, ctx):
            return
        if action == "extruder":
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
        items: List[Tuple[Tuple[int, int, int, int], str]] = []
        for action, rect, _icon, _bg, _border, _color in _HEADER_SYMBOLS:
            items.append((rect, action))
        for index, rect in enumerate(_STEP_RECTS):
            items.append((rect, f"step:{index}"))
        for action, rect in _XY_RECTS.items():
            items.append((rect, action))
        items.append((_HOME_XY_RECT, "home_xy"))
        items.append((_Z_PLUS_RECT, "z+"))
        items.append((_HOME_Z_RECT, "home_z"))
        items.append((_Z_MINUS_RECT, "z-"))
        items.extend(((x, y, w, h), action) for x, y, w, h, action in nav_hotspots())
        for (x, y, w, h), action in items:
            if contains((x, y, w, h), event.x, event.y):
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
        nav_action = _NAV_WIDGETS.get(widget)
        if nav_action is not None:
            self._activate(nav_action, ctx)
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
