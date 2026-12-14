"""Compatibility-mode version/about page."""

from __future__ import annotations

import re

from .. import __version__
from ..compat.sv08max.pages import AboutWidget, Page
from ..moonraker.state import PrinterState
from ..panel.serial import Panel
from .base import BaseScreen, ScreenContext
from .placeholders import not_implemented
from .widgets import TftWriter

_VERSION = re.compile(r"v?(\d+(?:\.\d+){1,2}(?:-\d+)?)")


def short_version(value: str) -> str:
    value = value.strip()
    if not value:
        return "-"
    match = _VERSION.match(value)
    if match:
        return match.group(1)
    return value[:20]


class AboutScreen(BaseScreen):
    page = Page.ABOUT

    def __init__(self, panel: Panel, state: PrinterState) -> None:
        self.writer = TftWriter(panel)
        self.state = state

    def reset(self) -> None:
        self.writer.reset()

    def update(self) -> None:
        state = self.state
        self.writer.text("b1", "TBD Update")
        self.writer.text("t0", "Current Klipper:")
        self.writer.text("t5", "Latest Klipper:")
        self.writer.text("t2", short_version(state.klipper_version))
        self.writer.text("t3", __version__)
        self.writer.text("t6", short_version(state.latest_klipper_version))

        secondary = ""
        if state.demon_version:
            secondary = f"Demon {short_version(state.demon_version)}"
        elif state.moonraker_version:
            secondary = f"Moonraker {short_version(state.moonraker_version)}"
        self.writer.text("t4", secondary)
        self.writer.alpha("t4", 127 if secondary else 0)

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool:
        if widget == AboutWidget.OK:
            ctx.show_page(Page.SYSTEM)
            return True
        if widget == AboutWidget.UPDATE:
            not_implemented(self.state, "TBD Update")
            return True
        return False
