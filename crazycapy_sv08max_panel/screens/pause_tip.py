"""Compatibility-mode pause-before-filament prompt."""

from __future__ import annotations

from ..compat.sv08max.pages import Page
from ..panel.serial import Panel
from .base import BaseScreen, ScreenContext


class PauseTipScreen(BaseScreen):
    page = Page.PAUSE_TIP

    def __init__(
        self, panel: Panel | None = None, display_page: int | None = None
    ) -> None:
        pass

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool:
        ctx.return_page()
        return True
