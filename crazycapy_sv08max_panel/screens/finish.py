"""Print-finished summary page."""

from __future__ import annotations

from ..compat.sv08max.pages import FinishWidget, Page
from ..formatting import format_duration_compact
from ..moonraker.state import PrinterState
from ..panel.serial import Panel
from ..plr import strip_plr_prefix
from .base import BaseScreen, ScreenContext
from .widgets import TftWriter


class FinishScreen(BaseScreen):
    page = Page.PRINT_FINISH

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
        duration = self.state.total_duration or self.state.print_duration
        self.writer.text("t0", self.state.filename or "-")
        self.writer.text("t1", format_duration_compact(duration))

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool:
        if widget == FinishWidget.DONE:
            ctx.show_page(Page.MAIN)
            return True
        if widget == FinishWidget.REPRINT:
            filename = strip_plr_prefix(self.state.filename)
            if not filename:
                self.state.messages.warning("No file available to reprint", "Print")
                return True
            filename = filename.replace('"', "'")
            ctx.run_gcode(f'SDCARD_PRINT_FILE FILENAME="{filename}"')
            ctx.show_page(Page.PRINTING)
            return True
        return False
