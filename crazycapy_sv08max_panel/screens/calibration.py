"""Stock calibration page using one action per checkbox/row."""

from __future__ import annotations

from ..compat.sv08max.pages import CalibrationWidget, Page
from ..moonraker.state import PrinterState
from ..panel.serial import Panel
from .base import BaseScreen, ScreenContext
from .placeholders import not_implemented
from .widgets import TftWriter

_CHECKED = 96
_UNCHECKED = 97
_ROWS = (
    (CalibrationWidget.EDDY, "eddy"),
    (CalibrationWidget.GANTRY, "gantry"),
    (CalibrationWidget.VIBRATION, "vibration"),
    (CalibrationWidget.PID, "pid"),
)


class CalibrationScreen(BaseScreen):
    page = Page.CALIBRATION

    def __init__(self, panel: Panel, state: PrinterState) -> None:
        self.writer = TftWriter(panel)
        self.state = state
        self.completed: set[str] = set()

    def reset(self) -> None:
        self.writer.reset()

    def mark_success(self, action: str) -> None:
        self.completed.add(action)

    def clear(self) -> None:
        self.completed.clear()

    def update(self) -> None:
        self.writer.font("t0", 2)
        self.writer.text("t0", "TBD Eddy current Calibration")
        self.writer.text("b0", "Back")
        self.writer.text("b1", "Save")
        self.writer.text("t1", "Gantry Level")
        self.writer.text("t3", "Temp PID Calibration")
        for widget, action in _ROWS:
            picture = _CHECKED if action in self.completed else _UNCHECKED
            self.writer.picture(f"b{widget}", picture)
            self.writer.picture2(f"b{widget}", picture)

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool:
        if widget == CalibrationWidget.BACK:
            self.clear()
            ctx.show_page(Page.SYSTEM)
            return True
        if widget == CalibrationWidget.SAVE:
            if not self.completed:
                self.state.messages.info("Nothing to save", "Calibration")
                return True
            ctx.start_calibration("save")
            return True
        if widget == CalibrationWidget.EDDY:
            if self.state.has_demon:
                text = (
                    "Eddy calibration is not implemented yet. Use Mainsail/Fluidd "
                    "and follow the Demon setup guide."
                )
            else:
                text = (
                    "Eddy calibration is not implemented yet. Use Mainsail/Fluidd "
                    "and follow the Klipper Eddy setup guide."
                )
            self.state.messages.info(text, "Calibration", timeout=10.0)
            return True
        if widget == CalibrationWidget.GANTRY:
            ctx.start_calibration("gantry")
            return True
        if widget == CalibrationWidget.VIBRATION:
            ctx.start_calibration("vibration")
            return True
        if widget == CalibrationWidget.PID:
            ctx.start_calibration("pid")
            return True
        if widget == CalibrationWidget.MENU_MAIN:
            ctx.show_page(Page.MAIN)
            return True
        if widget == CalibrationWidget.MENU_TOOLS:
            ctx.show_page(Page.MOVE)
            return True
        if widget == CalibrationWidget.MENU_FILES:
            not_implemented(self.state, "File selection")
            return True
        if widget in (
            CalibrationWidget.MENU_SETTINGS,
            CalibrationWidget.MENU_SYSTEM,
        ):
            ctx.show_page(Page.SYSTEM)
            return True
        if widget == CalibrationWidget.MENU_NETWORK:
            ctx.show_page(Page.WIFI_LIST)
            return True
        return False
