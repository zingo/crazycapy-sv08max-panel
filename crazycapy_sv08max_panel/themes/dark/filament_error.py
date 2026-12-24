"""Dark canvas filament runout / encoder error page."""

from __future__ import annotations

from ...compat.sv08max.pages import FilamentErrorWidget, Page
from ...screens.base import ScreenContext
from ...screens.filament_error import (
    FilamentErrorScreen as StockFilamentErrorScreen,
)
from ...screens.filament_error import (
    filament_error_message,
)
from .common.dialogs import (
    BUTTON_ONE,
    DialogButton,
    DialogScreen,
)
from .common.style import STOP_BORDER


class FilamentErrorScreen(DialogScreen, StockFilamentErrorScreen):
    page = Page.FILAMENT_ERROR
    title = "FILAMENT ERROR"
    accent = STOP_BORDER
    border = STOP_BORDER
    message_wrap = 50
    buttons = (
        DialogButton("confirm", BUTTON_ONE, "CONFIRM", primary=True),
    )

    def _dialog_message(self) -> str:
        return filament_error_message(self.state.filament_error)

    def _dialog_key(self) -> object:
        return self.state.filament_error

    def _activate(self, action: str, ctx: ScreenContext) -> None:
        self.handle_component(FilamentErrorWidget.CONFIRM, ctx)
