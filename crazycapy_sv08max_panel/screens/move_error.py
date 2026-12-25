"""Compatibility-mode move-out-of-range page."""

from __future__ import annotations

from ..compat.sv08max.pages import MoveErrorWidget, Page
from ..moonraker.state import PrinterState
from ..panel.serial import Panel
from .base import BaseScreen, ScreenContext
from .widgets import TftWriter


class MoveErrorScreen(BaseScreen):
    page = Page.MOVE_ERROR

    def __init__(
        self,
        panel: Panel,
        state: PrinterState,
        display_page: int | None = None,
    ) -> None:
        self.panel = panel
        self.state = state
        self.writer = TftWriter(panel)

    def reset(self) -> None:
        self.writer.reset()

    def update(self) -> None:
        self.writer.text("t0", self.state.move_error or "Move out of range")

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool:
        if widget == MoveErrorWidget.OK:
            self.state.move_error = ""
            ctx.show_page(Page.MOVE)
            return True
        if widget == MoveErrorWidget.RESTART:
            self.state.move_error = ""
            self.state.klippy_state = "startup"
            ctx.run_gcode("FIRMWARE_RESTART")
            ctx.show_page(Page.STARTING)
            return True
        return False
