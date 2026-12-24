"""Dark canvas chamber-heater help dialog."""

from __future__ import annotations

from ...compat.sv08max.pages import ChamberTipWidget, Page
from ...screens.base import ScreenContext
from ...screens.chamber_tip import ChamberTipScreen as StockChamberTipScreen
from .common.dialogs import (
    BUTTON_ONE,
    DialogButton,
    DialogScreen,
)
from .common.style import WARNING

_MESSAGE = (
    "Chamber heater is not configured. Add the chamber heating module and "
    "configuration to enable this control."
)


class ChamberTipScreen(DialogScreen, StockChamberTipScreen):
    page = Page.CHAMBER_TIP
    title = "CHAMBER HEATER"
    accent = WARNING
    border = WARNING
    buttons = (
        DialogButton("ok", BUTTON_ONE, "OK", primary=True),
    )

    def _dialog_message(self) -> str:
        return _MESSAGE

    def _activate(self, action: str, ctx: ScreenContext) -> None:
        self.handle_component(ChamberTipWidget.YES, ctx)
