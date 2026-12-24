"""Compatibility-mode homing page."""

from __future__ import annotations

from ..compat.sv08max.pages import Page
from ..panel.serial import Panel
from .base import BaseScreen
from .widgets import TftWriter


class HomingScreen(BaseScreen):
    page = Page.HOMING

    def __init__(self, panel: Panel, display_page: int | None = None) -> None:
        self.panel = panel
        self.writer = TftWriter(panel)

    def reset(self) -> None:
        self.writer.reset()

    def update(self) -> None:
        self.writer.text("t0", "Homing, please wait...")
