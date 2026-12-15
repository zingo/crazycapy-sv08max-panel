"""Compatibility-mode system settings page."""

from __future__ import annotations

from ..compat.sv08max.pages import Page, SystemWidget
from ..moonraker.state import PrinterState
from ..panel.serial import Panel
from .base import BaseScreen, ScreenContext
from .placeholders import not_implemented


class SettingsScreen(BaseScreen):
    page = Page.SYSTEM

    def __init__(self, panel: Panel, state: PrinterState) -> None:
        self.panel = panel
        self.state = state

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
            not_implemented(self.state, "Calibration")
            return True
        if widget == SystemWidget.OBICO:
            not_implemented(self.state, "Obico")
            return True
        if widget == SystemWidget.RESET:
            not_implemented(self.state, "Factory reset")
            return True
        return False
