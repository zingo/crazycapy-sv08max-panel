"""Compatibility-mode language selection page."""

from __future__ import annotations

from ..compat.sv08max.pages import LanguageWidget, Page
from ..moonraker.state import PrinterState
from ..panel.serial import Panel
from .base import BaseScreen, ScreenContext
from .placeholders import not_implemented


class LanguageScreen(BaseScreen):
    page = Page.LANGUAGE

    def __init__(self, panel: Panel, state: PrinterState) -> None:
        self.panel = panel
        self.state = state

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool:
        if widget == LanguageWidget.BACK:
            ctx.show_page(Page.SYSTEM)
            return True
        if widget == LanguageWidget.MENU_MAIN:
            ctx.show_page(Page.MAIN)
            return True
        if widget == LanguageWidget.MENU_TOOLS:
            ctx.show_page(Page.MOVE)
            return True
        if widget == LanguageWidget.MENU_FILES:
            not_implemented(self.state, "File selection")
            return True
        if widget == LanguageWidget.MENU_SETTINGS:
            ctx.show_page(Page.SYSTEM)
            return True
        if widget == LanguageWidget.MENU_SYSTEM:
            ctx.show_page(Page.SYSTEM)
            return True
        if widget == LanguageWidget.MENU_NETWORK:
            ctx.show_page(Page.WIFI_LIST)
            return True
        if widget == LanguageWidget.MENU_LEVEL:
            return True
        return False
