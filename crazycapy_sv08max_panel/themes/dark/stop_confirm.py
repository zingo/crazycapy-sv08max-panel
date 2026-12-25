"""Dark canvas stop-print confirmation dialog."""

from __future__ import annotations

from ...compat.sv08max.pages import Page
from ...screens.base import ScreenContext
from ...screens.stop_confirm import (
    StopConfirmScreen as StockStopConfirmScreen,
)
from .common.dialogs import (
    BUTTON_LEFT,
    BUTTON_RIGHT,
    DialogButton,
    DialogScreen,
)
from .common.style import STOP_BORDER

_MESSAGE = "Stop the current print job?"


class StopConfirmScreen(DialogScreen, StockStopConfirmScreen):
    page = Page.IF_STOP
    title = "STOP PRINTING"
    accent = STOP_BORDER
    border = STOP_BORDER
    buttons = (
        DialogButton("cancel", BUTTON_LEFT, "CANCEL"),
        DialogButton("stop", BUTTON_RIGHT, "STOP", danger=True),
    )

    def _dialog_message(self) -> str:
        return _MESSAGE

    def _activate(self, action: str, ctx: ScreenContext) -> None:
        self.handle_component(0 if action == "stop" else 1, ctx)
