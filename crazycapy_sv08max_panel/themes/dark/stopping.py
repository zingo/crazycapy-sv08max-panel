"""Dark canvas stopping-progress page."""

from __future__ import annotations

from ...compat.sv08max.pages import Page
from ...moonraker.state import PrinterState
from ...panel.serial import Panel
from ...screens.base import ScreenContext
from ...screens.stopping import StoppingScreen as StockStoppingScreen
from .common.dialogs import (
    BUTTON_ONE,
    DialogButton,
    DialogScreen,
)
from .common.style import WARNING


class StoppingScreen(DialogScreen, StockStoppingScreen):
    page = Page.STOPPING
    title = "STOPPING PRINT"
    accent = WARNING
    border = WARNING
    buttons = (
        DialogButton("back", BUTTON_ONE, "BACK"),
    )

    def __init__(
        self,
        panel: Panel,
        state: PrinterState | None = None,
        display_page: int = 1,
    ) -> None:
        super().__init__(panel, state, display_page=display_page)

    def _dialog_message(self) -> str:
        if self.state is not None and self.state.stop_status:
            return self.state.stop_status
        return "Stopping, please wait..."

    def _dialog_key(self) -> object:
        return self._dialog_message()

    def _activate(self, action: str, ctx: ScreenContext) -> None:
        if action == "back":
            ctx.return_page()
