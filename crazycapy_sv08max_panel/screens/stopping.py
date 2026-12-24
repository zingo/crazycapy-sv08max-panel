"""Stopping-progress page."""

from __future__ import annotations

from ..compat.sv08max.pages import Page
from ..moonraker.state import PrinterState
from ..panel.serial import Panel
from .base import BaseScreen
from .widgets import TftWriter


class StoppingScreen(BaseScreen):
    page = Page.STOPPING

    def __init__(
        self,
        panel: Panel,
        state: PrinterState | None = None,
        display_page: int | None = None,
    ) -> None:
        self.panel = panel
        self.state = state
        self.writer = TftWriter(panel)

    def reset(self) -> None:
        self.writer.reset()

    def update(self) -> None:
        message = (
            self.state.stop_status
            if self.state is not None and self.state.stop_status
            else "Stopping, please wait..."
        )
        self.writer.text("t0", message)
