"""Compatibility-mode filament load/unload page."""

from __future__ import annotations

from ..compat.sv08max.pages import FilamentToolsWidget, Page
from ..moonraker.state import PrinterState
from ..panel.serial import Panel
from .base import BaseScreen, ScreenContext
from .placeholders import not_implemented


class FilamentScreen(BaseScreen):
    page = Page.PRINT_FILAMENT
    long_button = "button4"

    def __init__(
        self, panel: Panel | None = None, state: PrinterState | None = None
    ) -> None:
        self.panel = panel
        self.state = state

    def update(self) -> None:
        pass

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool:
        if widget == 8:
            ctx.return_page()
            return True
        if widget == 5:
            ctx.run_gcode("LOAD_FILAMENT")
            return True
        if widget == 6:
            ctx.run_gcode("UNLOAD_FILAMENT")
            return True
        if widget == 7:
            if self.state is None or self.state.has_long_unload:
                ctx.run_gcode("BUFFER_LONG_UNLOAD_FILAMENT")
            else:
                self.state.messages.warning(
                    "Buffer disabled in macros; long unload unavailable",
                    "Filament",
                    timeout=5.0,
                )
            return True
        return False

class FilamentToolsScreen(FilamentScreen):
    page = Page.FILAMENT
    long_button = "button13"

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool:
        if widget == FilamentToolsWidget.MENU_MAIN:
            ctx.show_page(Page.MAIN)
            return True
        if widget == FilamentToolsWidget.MENU_TOOLS:
            return True
        if widget == FilamentToolsWidget.MENU_FILES:
            if self.state is not None:
                not_implemented(self.state, "File selection")
            return True
        if widget == FilamentToolsWidget.MENU_SETTINGS:
            ctx.show_page(Page.SYSTEM)
            return True
        if widget == FilamentToolsWidget.MENU_MOVE:
            ctx.show_page(Page.MOVE)
            return True
        if widget == FilamentToolsWidget.MENU_FILAMENT:
            return True
        if widget in (5, 6, 7):
            return super().handle_component(widget, ctx)
        return False
