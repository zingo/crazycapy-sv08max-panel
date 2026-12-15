"""Compatibility-mode fine-tune/operate page."""

from __future__ import annotations

from ..compat.sv08max.objects import (
    OPERATE_FLOW,
    OPERATE_SPEED,
    OPERATE_ZOFFSET,
)
from ..compat.sv08max.pages import Page
from ..moonraker.state import PrinterState
from ..panel.serial import Panel
from .base import BaseScreen, ScreenContext
from .widgets import TftWriter

_NORMAL_PIC = 36
_SELECTED_PIC = 37
_Z_BUTTONS = ("b1", "b2", "b3")
_PCT_BUTTONS = ("b4", "b5", "b6", "b7")


class OperateScreen(BaseScreen):
    page = Page.OPERATE

    def __init__(self, panel: Panel, state: PrinterState) -> None:
        self.panel = panel
        self.state = state
        self.writer = TftWriter(panel)
        self.z_step = 0.1
        self.percent_step = 1
        self._z_index = 1
        self._pct_index = 0

    def reset(self) -> None:
        self.writer.reset()

    def _set_step_images(self, buttons: tuple[str, ...], index: int) -> None:
        for button_index, button in enumerate(buttons):
            picture = _SELECTED_PIC if button_index == index else _NORMAL_PIC
            self.writer.picture(button, picture)

    def _select_z(self, index: int) -> None:
        self._z_index = index
        self.z_step = (0.01, 0.1, 0.5)[index]
        self._set_step_images(_Z_BUTTONS, index)

    def _select_pct(self, index: int) -> None:
        self._pct_index = index
        self.percent_step = (1, 5, 10, 25)[index]
        self._set_step_images(_PCT_BUTTONS, index)

    def update(self) -> None:
        self._set_step_images(_Z_BUTTONS, self._z_index)
        self._set_step_images(_PCT_BUTTONS, self._pct_index)
        self.writer.text(OPERATE_ZOFFSET, f"{self.state.z_offset:.2f}mm")
        self.writer.text(
            OPERATE_FLOW, f"{int(round(self.state.flow_factor * 100))}%"
        )
        self.writer.text(
            OPERATE_SPEED,
            f"{int(round(self.state.print_speed_factor * 100))}%",
        )

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool:
        if widget == 0:
            ctx.return_page()
            return True
        if widget in (1, 2, 3):
            self._select_z(widget - 1)
            return True
        if widget == 4:
            ctx.run_gcode(
                f"SET_GCODE_OFFSET Z_ADJUST=+{self.z_step} MOVE=1"
            )
            return True
        if widget == 5:
            ctx.run_gcode(
                f"SET_GCODE_OFFSET Z_ADJUST=-{self.z_step} MOVE=1"
            )
            return True
        if widget in (6, 7, 8, 9):
            self._select_pct(widget - 6)
            return True
        if widget in (10, 11):
            value = int(round(self.state.flow_factor * 100))
            value += self.percent_step if widget == 11 else -self.percent_step
            value = max(80, min(120, value))
            ctx.run_gcode(f"M221 S{value}")
            return True
        if widget in (12, 13):
            value = int(round(self.state.print_speed_factor * 100))
            value += self.percent_step if widget == 13 else -self.percent_step
            value = max(10, min(500, value))
            ctx.run_gcode(f"M220 S{value}")
            return True
        return False
