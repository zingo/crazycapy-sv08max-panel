"""Filament runout / encoder-no-movement page."""

from __future__ import annotations

from ..compat.sv08max.pages import FilamentErrorWidget, Page
from ..moonraker.state import PrinterState
from ..panel.serial import Panel
from .base import BaseScreen, ScreenContext
from .widgets import TftWriter

_SWITCH_TEXT = (
    "Filament has run out. Replace the filament, then press Confirm."
)
_ENCODER_TEXT = (
    "Encoder sensor detected no filament movement. "
    "Check for a clog or filament jam, then press Confirm."
)


class FilamentErrorScreen(BaseScreen):
    page = Page.FILAMENT_ERROR

    def __init__(self, panel: Panel, state: PrinterState) -> None:
        self.panel = panel
        self.state = state
        self.writer = TftWriter(panel)

    def reset(self) -> None:
        self.writer.reset()

    def update(self) -> None:
        message = (
            _ENCODER_TEXT if self.state.filament_error == "encoder"
            else _SWITCH_TEXT
        )
        self.writer.text("t0", message)

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool:
        if widget == FilamentErrorWidget.CONFIRM:
            self.state.filament_error = ""
            target = (
                Page.PRINTING
                if self.state.print_state in ("printing", "paused")
                else Page.FILAMENT
            )
            ctx.show_page(target)
            return True
        return False
