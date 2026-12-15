"""Compatibility-mode system settings page."""

from __future__ import annotations

from ..compat.sv08max.pages import Page, SystemWidget
from ..moonraker.state import PrinterState
from ..panel.serial import Panel
from .base import BaseScreen, ScreenContext
from .placeholders import not_implemented
from .widgets import TftWriter


class SettingsScreen(BaseScreen):
    page = Page.SYSTEM

    def __init__(self, panel: Panel, state: PrinterState) -> None:
        self.panel = panel
        self.state = state
        self.writer = TftWriter(panel)

    def reset(self) -> None:
        self.writer.reset()

    def update(self) -> None:
        self.writer.font("t1", 2)
        self.writer.font("t3", 2)
        self.writer.lines("t1", ["Not implemented", "- Obico"])
        self.writer.lines("t3", ["Not implemented", "- Factory Reset"])

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool:
        if widget == SystemWidget.ABOUT:
            ctx.show_page(Page.ABOUT)
            return True
        if widget == SystemWidget.MENU_NETWORK:
            ctx.show_page(Page.WIFI_LIST)
            return True
        if widget == SystemWidget.MENU_SYSTEM:
            ctx.show_page(Page.SYSTEM)
            return True
        if widget == SystemWidget.MENU_LEVEL:
            return True
        if widget == SystemWidget.MENU_MAIN:
            ctx.show_page(Page.MAIN)
            return True
        if widget == SystemWidget.MENU_TOOLS:
            ctx.show_page(Page.MOVE)
            return True
        if widget == SystemWidget.MENU_SETTINGS:
            ctx.show_page(Page.SYSTEM)
            return True
        if widget == SystemWidget.MENU_FILES:
            not_implemented(self.state, "File selection")
            return True
        if widget == SystemWidget.LANGUAGE:
            ctx.show_page(Page.LANGUAGE)
            return True
        if widget == SystemWidget.CALIBRATION:
            ctx.show_page(Page.CALIBRATION)
            return True
        if widget == SystemWidget.OBICO:
            self.state.messages.info(
                "Not implemented - Obico", "Panel", timeout=5.0
            )
            return True
        if widget == SystemWidget.RESET:
            self.state.messages.info(
                "Not implemented - Factory Reset", "Panel", timeout=5.0
            )
            return True
        return False
