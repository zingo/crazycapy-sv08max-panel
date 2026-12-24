"""Dark canvas move-out-of-range error page."""

from __future__ import annotations

from ...compat.sv08max.pages import MoveErrorWidget, Page
from ...screens.base import ScreenContext
from ...screens.move_error import MoveErrorScreen as StockMoveErrorScreen
from .common.dialogs import (
    BUTTON_LEFT,
    BUTTON_RIGHT,
    DialogButton,
    DialogScreen,
)
from .common.style import STOP_BORDER


class MoveErrorScreen(DialogScreen, StockMoveErrorScreen):
    page = Page.MOVE_ERROR
    title = "MOVE ERROR"
    accent = STOP_BORDER
    border = STOP_BORDER
    buttons = (
        DialogButton("ok", BUTTON_LEFT, "OK", primary=True),
        DialogButton("restart", BUTTON_RIGHT, "RESTART FIRMWARE", danger=True),
    )

    def _dialog_message(self) -> str:
        return self.state.move_error or "Move out of range"

    def _dialog_key(self) -> object:
        return self._dialog_message()

    def _activate(self, action: str, ctx: ScreenContext) -> None:
        widget = (
            MoveErrorWidget.RESTART
            if action == "restart"
            else MoveErrorWidget.OK
        )
        self.handle_component(widget, ctx)
