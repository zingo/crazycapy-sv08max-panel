"""Stock-TFT power-loss recovery prompt."""

from __future__ import annotations

from ..compat.sv08max.pages import Page, ReprintWidget
from .base import BaseScreen, ScreenContext


class PlrPromptScreen(BaseScreen):
    page = Page.IF_REPRINT

    def __init__(
        self, panel: object | None = None, display_page: int | None = None
    ) -> None:
        pass

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool:
        if widget == ReprintWidget.YES:
            ctx.resume_plr()
            return True
        if widget == ReprintWidget.NO:
            ctx.cancel_plr_prompt()
            return True
        return False
