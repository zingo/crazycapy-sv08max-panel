"""Industrial Move page with bottom navigation."""

from __future__ import annotations

import time
from typing import List, Tuple

from ...panel.protocol import TouchEvent, visibility
from ...screens.base import ScreenContext
from ...theme import rgb565
from ...ui.draw import fill, text_font
from .. import load_theme_palette, theme_for_package
from ..dark.common.nav import draw_sidebar, nav_hotspots, redraw_nav_button
from ..dark.move import MoveScreen as DarkMoveScreen
from ..shared.coordinate_cube import CoordinateCube, CubeStyle
from ..shared.custom_common import draw_button_box
from ..shared.move_glyphs import draw_move_icon

P = load_theme_palette(theme_for_package(__package__))

_HEADER = (0, 0, 480, 40)
_TABLE_RECT = (150, 4, 140, 32)
_TABLE_XS = (154, 200, 246)
_JOG_CARD = (8, 44, 312, 160)
_CUBE_CARD = (324, 44, 148, 160)
_CUBE_RECT = (332, 64, 132, 130)
_STEP_LABEL_RECT = (112, 52, 56, 10)
_STEP_RECTS = tuple((170 + i * 36, 47, 32, 20) for i in range(4))
_XY_RECTS = {
    "y+": (65, 76, 46, 34),
    "x-": (14, 115, 46, 34),
    "x+": (116, 115, 46, 34),
    "y-": (65, 154, 46, 34),
}
_HOME_XY_RECT = (65, 115, 46, 34)
_Z_PLUS_RECT = (221, 76, 46, 34)
_HOME_Z_RECT = (221, 115, 46, 34)
_Z_MINUS_RECT = (221, 154, 46, 34)
CUBE_STYLE = CubeStyle(
    background=P["plot_bg"],
    border=P["grid"],
    back=rgb565(27, 28, 26),
    floor=rgb565(34, 35, 32),
    side=rgb565(39, 40, 36),
    top=rgb565(63, 64, 58),
    edge=P["border"],
    front_edge=P["muted"],
    guide=P["muted"],
    marker=P["accent"],
    inner=P["plot_bg"],
    grid=P["grid"],
)
_STEPS = (1, 5, 10, 50)
_BUTTON_COLORS = (P["button_bg"], P["border"], P["text"])
_HOME_COLORS = (P["button_active"], P["accent"], P["accent"])
_HEADER_SYMBOLS = (
    ("home_all", (296, 5, 32, 30), "home", *_HOME_COLORS),
    ("extruder", (332, 5, 32, 30), "extruder", *_BUTTON_COLORS),
    ("gantry", (368, 5, 32, 30), "gantry", *_BUTTON_COLORS),
    ("unlock", (404, 5, 32, 30), "unlock", *_BUTTON_COLORS),
)


def _outline(panel, x: int, y: int, w: int, h: int, color: int) -> None:
    fill(panel, x, y, w, 1, color)
    fill(panel, x, y + h - 1, w, 1, color)
    fill(panel, x, y, 1, h, color)
    fill(panel, x + w - 1, y, 1, h, color)


def _draw_button(
    panel,
    rect: Tuple[int, int, int, int],
    label: str,
    bg: int,
    border: int,
    color: int,
    pressed: bool = False,
    font: int = 1,
    height: int = 14,
) -> None:
    if pressed:
        bg, border, color = P["text"], P["accent"], P["bg"]
    draw_button_box(
        panel,
        rect,
        label,
        bg=bg,
        border=border,
        color=color,
        font=font,
        height=height,
    )


def _draw_symbol_button(
    panel,
    rect: Tuple[int, int, int, int],
    icon: str,
    bg: int,
    border: int,
    color: int,
    pressed: bool = False,
) -> None:
    if pressed:
        bg, border, color = P["accent"], P["accent"], P["bg"]
    x, y, w, h = rect
    fill(panel, x, y, w, h, bg)
    _outline(panel, x, y, w, h, border)
    draw_move_icon(panel, icon, x + (w - 16) // 2, y + (h - 16) // 2, color)


def _draw_icon_button(
    panel,
    rect: Tuple[int, int, int, int],
    icon: str,
    bg: int,
    border: int,
    color: int,
    pressed: bool = False,
) -> None:
    if pressed:
        bg, border, color = P["text"], P["accent"], P["bg"]
    x, y, w, h = rect
    fill(panel, x, y, w, h, bg)
    _outline(panel, x, y, w, h, border)
    draw_move_icon(panel, icon, x + (w - 16) // 2, y + (h - 16) // 2, color)


class MoveScreen(DarkMoveScreen):
    page = DarkMoveScreen.page

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._cube = CoordinateCube(self.panel, _CUBE_RECT, CUBE_STYLE)

    def reset(self) -> None:
        super().reset()
        self._homed_state = None
        self._cube.reset()

    def _home(self, action: str, ctx: ScreenContext) -> None:
        self.homing_started = time.monotonic()
        if action == "home_xy":
            ctx.run_gcode("G28 X\nG28 Y")
        elif action == "home_z":
            ctx.run_gcode("G28 Z")
        else:
            ctx.run_gcode("G28")

    def _activate(self, action: str, ctx: ScreenContext) -> None:
        if action == "gantry":
            if self.state.has_quad_gantry_level:
                self.state.move_error = ""
                ctx.run_gcode("G28\nQUAD_GANTRY_LEVEL")
            elif self.state.has_z_tilt:
                self.state.move_error = ""
                ctx.run_gcode("G28\nZ_TILT_ADJUST")
            else:
                self.state.messages.info("No gantry leveling configured", "Calibration")
            return
        super()._activate(action, ctx)

    def update(self) -> None:
        if not self._drawn:
            self.panel.send(visibility("t0", 0))
            fill(self.panel, 0, 0, 480, 272, P["bg"])
            draw_sidebar(self.panel, "move")
            self._draw_chrome()
            self._text.reset()
            self._drawn = True
        self._sync_values()

    def _draw_card(
        self,
        rect: Tuple[int, int, int, int],
        number: str,
        title: str,
    ) -> None:
        x, y, w, h = rect
        fill(self.panel, x, y, w, h, P["panel"])
        _outline(self.panel, x, y, w, h, P["grid"])
        fill(self.panel, x + 8, y + 5, 2, 9, P["accent"])
        text_font(
            self.panel,
            x + 14,
            y + 4,
            22,
            10,
            number,
            P["accent"],
            P["panel"],
            1,
            0,
        )
        text_font(
            self.panel,
            x + 36,
            y + 4,
            w - 44,
            10,
            title,
            P["muted"],
            P["panel"],
            1,
            0,
        )

    def _draw_step_chips(self) -> None:
        for index, (rect, step) in enumerate(zip(_STEP_RECTS, _STEPS)):
            if index == self.step_index:
                _draw_button(
                    self.panel,
                    rect,
                    str(step),
                    P["accent"],
                    P["accent"],
                    P["bg"],
                )
            else:
                _draw_button(
                    self.panel,
                    rect,
                    str(step),
                    P["panel_dark"],
                    P["border"],
                    P["muted"],
                )

    def _draw_chrome(self) -> None:
        fill(self.panel, *_HEADER, P["text"])
        text_font(
            self.panel,
            12,
            3,
            130,
            20,
            "SV08 MAX",
            P["bg"],
            P["text"],
            2,
            0,
        )
        fill(self.panel, 0, 38, 480, 2, P["accent"])

        fill(self.panel, *_TABLE_RECT, P["panel"])
        _outline(self.panel, *_TABLE_RECT, P["grid"])
        fill(self.panel, 196, 6, 1, 28, P["grid"])
        fill(self.panel, 242, 6, 1, 28, P["grid"])
        for label, x in zip(("X", "Y", "Z"), _TABLE_XS):
            text_font(
                self.panel,
                x,
                8,
                40,
                8,
                label,
                P["muted"],
                P["panel"],
                1,
                0,
            )
        for action, rect, icon, bg, border, color in _HEADER_SYMBOLS:
            _draw_symbol_button(self.panel, rect, icon, bg, border, color)
        fill(self.panel, 446, 7, 26, 26, P["accent"])
        fill(self.panel, 454, 15, 10, 10, P["text"])

        self._draw_card(_JOG_CARD, "01", "MOVE")
        for action, rect in _XY_RECTS.items():
            _draw_button(
                self.panel,
                rect,
                action.upper(),
                *_BUTTON_COLORS,
                font=2,
                height=16,
            )
        _draw_icon_button(self.panel, _HOME_XY_RECT, "home", *_HOME_COLORS)
        fill(self.panel, 16, 71, 296, 1, P["grid"])
        fill(self.panel, 170, 76, 1, 112, P["grid"])
        text_font(
            self.panel,
            *_STEP_LABEL_RECT,
            "STEP mm",
            P["muted"],
            P["panel"],
            1,
            0,
        )
        self._draw_step_chips()
        _draw_button(
            self.panel,
            _Z_PLUS_RECT,
            "Z+",
            *_BUTTON_COLORS,
            font=2,
            height=16,
        )
        _draw_icon_button(self.panel, _HOME_Z_RECT, "home", *_HOME_COLORS)
        _draw_button(
            self.panel,
            _Z_MINUS_RECT,
            "Z-",
            *_BUTTON_COLORS,
            font=2,
            height=16,
        )

        self._draw_card(_CUBE_CARD, "02", "POSITION")
        self._cube.draw_static()

    def _sync_values(self) -> None:
        state = self.state
        x, y, z = state.position
        for key, value, px in (
            ("x", x, _TABLE_XS[0]),
            ("y", y, _TABLE_XS[1]),
            ("z", z, _TABLE_XS[2]),
        ):
            self._text.set(
                self.panel,
                f"coord:{key}",
                px,
                17,
                40,
                14,
                f"{value:.1f}",
                P["accent"],
                P["panel"],
                2,
                0,
            )
        axes = state.homed_axes.lower()
        homed = bool(axes)
        all_homed = all(axis in axes for axis in "xyz")
        self._text.set(
            self.panel,
            "homed",
            12,
            23,
            130,
            10,
            f"HOMED: {axes.upper()}" if homed else "NOT HOMED",
            P["accent"] if homed else P["stop_bg"],
            P["text"],
            1,
            0,
        )
        self._cube.set_position(x, y, z, all_homed)

    def _redraw_action(self, action: str, pressed: bool) -> None:
        if redraw_nav_button(self.panel, action, "move", pressed):
            return
        if action.startswith("step:"):
            index = int(action.split(":", 1)[1])
            rect = _STEP_RECTS[index]
            step = str(_STEPS[index])
            if index == self.step_index:
                _draw_button(
                    self.panel,
                    rect,
                    step,
                    P["accent"],
                    P["accent"],
                    P["bg"],
                    pressed=pressed,
                )
            else:
                _draw_button(
                    self.panel,
                    rect,
                    step,
                    P["panel_dark"],
                    P["border"],
                    P["muted"],
                    pressed=pressed,
                )
            return
        for candidate, rect, icon, bg, border, color in _HEADER_SYMBOLS:
            if candidate == action:
                _draw_symbol_button(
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
            _draw_icon_button(
                self.panel,
                _HOME_XY_RECT,
                "home",
                *_HOME_COLORS,
                pressed=pressed,
            )
            return
        if action == "home_z":
            _draw_icon_button(
                self.panel,
                _HOME_Z_RECT,
                "home",
                *_HOME_COLORS,
                pressed=pressed,
            )
            return
        if action in _XY_RECTS:
            _draw_button(
                self.panel,
                _XY_RECTS[action],
                action.upper(),
                *_BUTTON_COLORS,
                pressed=pressed,
                font=2,
                height=16,
            )
            return
        if action == "z+":
            _draw_button(
                self.panel,
                _Z_PLUS_RECT,
                "Z+",
                *_BUTTON_COLORS,
                pressed=pressed,
                font=2,
                height=16,
            )
            return
        if action == "z-":
            _draw_button(
                self.panel,
                _Z_MINUS_RECT,
                "Z-",
                *_BUTTON_COLORS,
                pressed=pressed,
                font=2,
                height=16,
            )
            return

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
