"""Filament runout / encoder-no-movement page."""

from __future__ import annotations

from ..compat.sv08max.pages import FilamentErrorWidget, Page
from ..moonraker.state import PrinterState
from ..panel.serial import Panel
from .base import BaseScreen, ScreenContext
from .widgets import TftWriter

SWITCH_TEXT = (
    "Filament has run out. Replace the filament, then press Confirm."
)
ENCODER_TEXT = (
    "Encoder sensor detected no filament movement. "
    "Check for a clog or filament jam, then press Confirm."
)


def filament_error_message(kind: str) -> str:
    return ENCODER_TEXT if kind == "encoder" else SWITCH_TEXT


class FilamentErrorScreen(BaseScreen):
    page = Page.FILAMENT_ERROR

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
        self.writer.text(
            "t0", filament_error_message(self.state.filament_error)
        )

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
