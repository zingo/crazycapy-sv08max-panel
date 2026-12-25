"""Compatibility-mode chamber-not-installed popup."""

from __future__ import annotations

from ..compat.sv08max.pages import ChamberTipWidget, Page
from .base import BaseScreen, ScreenContext


class ChamberTipScreen(BaseScreen):
    page = Page.CHAMBER_TIP

    def __init__(
        self, panel: object | None = None, display_page: int | None = None
    ) -> None:
        pass

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool:
        if widget == ChamberTipWidget.YES:
            ctx.return_page()
            return True
        return False
