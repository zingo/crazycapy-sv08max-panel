"""Compatibility-mode version/about page."""

from __future__ import annotations

import re

from .. import __version__
from ..compat.sv08max.pages import AboutWidget, Page
from ..moonraker.state import PrinterState
from ..panel.serial import Panel
from .base import BaseScreen, ScreenContext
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
        lines = [
            f"Panel: {__version__}",
            f"Current Klipper: {short_version(state.klipper_version)}",
            f"Latest Klipper: {short_version(state.latest_klipper_version)}",
        ]
        if state.demon_version:
            lines.append(f"Demon {short_version(state.demon_version)}")
        elif state.moonraker_version:
            lines.append(
                f"Moonraker {short_version(state.moonraker_version)}"
            )
        lines.extend([
            "Icons: Bootstrap Icons (MIT)",
            "Update via Mainsail/Fluidd",
        ])
        self.writer.lines("t0", lines)
        self.writer.text("b0", "OK")

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool:
        if widget == AboutWidget.OK:
            ctx.show_page(Page.SYSTEM)
            return True
        if widget == AboutWidget.UPDATE:
            return True
        return False
