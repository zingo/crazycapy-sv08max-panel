"""Compatibility-mode move page."""

from __future__ import annotations

import time

from ..compat.sv08max.pages import MoveWidget, Page
from ..moonraker.state import PrinterState
from ..panel.protocol import number, picture, raw
from ..panel.serial import Panel
from .base import BaseScreen, ScreenContext
from .placeholders import not_implemented
from .widgets import TftWriter

_STEP_VALUES = (1, 5, 10, 50)
_STEP_BUTTONS = ("b3", "b4", "b5", "b17")
_STEP_NORMAL = 40
_STEP_SELECTED = 41
_MOTOR_BUTTON = "b14"
_MOTOR_HELD = (40, 41)
_MOTOR_RELEASED = (42, 43)
_MOVE_SPEED = 7800


class MoveScreen(BaseScreen):
    page = Page.MOVE

    def __init__(self, panel: Panel, state: PrinterState) -> None:
        self.panel = panel
        self.state = state
        self.writer = TftWriter(panel)
        self.step = 1
        self.step_index = 0
        self.homing_started = 0.0

    def reset(self) -> None:
        self.writer.reset()

    def update(self) -> None:
        self.panel.send(raw("tm1.en=0"))
        self.panel.send(number("variable24", 0))
        self.writer.text("t2", "OFF" if self.state.homed_axes else "ON")
        normal, pressed = (
            _MOTOR_HELD if self.state.homed_axes else _MOTOR_RELEASED
        )
        self.writer.picture(_MOTOR_BUTTON, normal)
        self.writer.picture2(_MOTOR_BUTTON, pressed)
        self._show_steps()

    def _show_steps(self) -> None:
        for index, button in enumerate(_STEP_BUTTONS):
            image = _STEP_SELECTED if index == self.step_index else _STEP_NORMAL
            self.panel.send(picture(button, image))
            self.panel.send(raw(f"{button}.picc2={image}"))

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool:
        state = self.state
        state.move_error = ""
        if widget == MoveWidget.MENU_MAIN:
            ctx.show_page(Page.MAIN)
            return True
        if widget == MoveWidget.MENU_TOOLS:
            return True
        if widget == MoveWidget.MENU_FILES:
            not_implemented(self.state, "File selection")
            return True
        if widget == MoveWidget.MENU_SETTINGS:
            ctx.show_page(Page.SYSTEM)
            return True
        if widget == 121:
            ctx.show_page(Page.FILAMENT)
            return True
        if widget in (0, 1, 2, 3):
            self.step_index = widget
            self.step = _STEP_VALUES[widget]
            self._show_steps()
            return True
        if widget in (4, 5, 6, 7, 8, 9):
            axis, direction = _axis_move(widget)
            amount = float(self.step)
            if widget == MoveWidget.Z_MINUS:
                amount = min(amount, max(0.0, state.position[2]))
                if amount <= 0:
                    return True
            ctx.run_gcode(_relative_move(axis, direction * amount))
            return True
        if widget == MoveWidget.HOME_XY:
            self.homing_started = time.monotonic()
            ctx.run_gcode("G28 X\nG28 Y")
            ctx.show_page(Page.HOMING)
            return True
        if widget == MoveWidget.HOME_Z:
            self.homing_started = time.monotonic()
            ctx.run_gcode("G28 Z")
            ctx.show_page(Page.HOMING)
            return True
        if widget == MoveWidget.HOME_ALL:
            self.homing_started = time.monotonic()
            ctx.run_gcode("G28")
            ctx.show_page(Page.HOMING)
            return True
        if widget == MoveWidget.UNLOCK:
            ctx.run_gcode("M84")
            return True
        return False


def _axis_move(widget: int) -> tuple[str, int]:
    if widget in (MoveWidget.X_PLUS, MoveWidget.X_MINUS):
        return "X", 1 if widget == MoveWidget.X_PLUS else -1
    if widget in (MoveWidget.Y_PLUS, MoveWidget.Y_MINUS):
        return "Y", 1 if widget == MoveWidget.Y_PLUS else -1
    return "Z", 1 if widget == MoveWidget.Z_PLUS else -1


def _relative_move(axis: str, amount: float) -> str:
    return f"G91\nG1 {axis}{amount:+g} F{_MOVE_SPEED}\nG90"
