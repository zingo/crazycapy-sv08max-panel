"""Dark canvas pause-before-filament prompt."""

from __future__ import annotations

from ...compat.sv08max.pages import Page
from ...screens.base import ScreenContext
from ...screens.pause_tip import PauseTipScreen as StockPauseTipScreen
from .common.dialogs import (
    BUTTON_ONE,
    DialogButton,
    DialogScreen,
)
from .common.style import WARNING

_MESSAGE = "Pause the print before loading or unloading filament."


class PauseTipScreen(DialogScreen, StockPauseTipScreen):
    page = Page.PAUSE_TIP
    title = "PAUSE PRINT"
    accent = WARNING
    border = WARNING
    buttons = (
        DialogButton("ok", BUTTON_ONE, "OK", primary=True),
    )

    def _dialog_message(self) -> str:
        return _MESSAGE

    def _activate(self, action: str, ctx: ScreenContext) -> None:
        self.handle_component(0, ctx)
