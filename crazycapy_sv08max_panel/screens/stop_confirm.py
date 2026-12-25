"""Compatibility-mode stop-print confirmation page."""

from __future__ import annotations

from ..compat.sv08max.pages import Page
from .base import BaseScreen, ScreenContext


class StopConfirmScreen(BaseScreen):
    page = Page.IF_STOP

    def __init__(
        self, panel: object | None = None, display_page: int | None = None
    ) -> None:
        pass

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool:
        if widget == 0:
            cancel_print = getattr(ctx, "cancel_print", None)
            if cancel_print is not None:
                cancel_print()
            else:
                ctx.run_gcode("CANCEL_PRINT")
            ctx.show_page(Page.STOPPING)
            return True
        if widget == 1:
            ctx.return_page()
            return True
        return False
