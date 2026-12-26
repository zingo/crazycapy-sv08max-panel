"""Dark canvas power-loss recovery prompt."""

from __future__ import annotations

from ...compat.sv08max.pages import Page, ReprintWidget
from ...screens.base import ScreenContext
from ...screens.plr_prompt import PlrPromptScreen as StockPlrPromptScreen
from .common.dialogs import (
    BUTTON_LEFT,
    BUTTON_RIGHT,
    DialogButton,
    DialogScreen,
)
from .common.style import WARNING

_MESSAGE = (
    "Your print was interrupted.\n"
    "Resume from the saved point or cancel recovery?"
)


class PlrPromptScreen(DialogScreen, StockPlrPromptScreen):
    page = Page.IF_REPRINT
    title = "POWER LOSS RECOVERY"
    accent = WARNING
    border = WARNING
    buttons = (
        DialogButton("cancel", BUTTON_LEFT, "CANCEL"),
        DialogButton("resume", BUTTON_RIGHT, "RESUME", primary=True),
    )

    def _dialog_message(self) -> str:
        return _MESSAGE

    def _activate(self, action: str, ctx: ScreenContext) -> None:
        self.handle_component(
            ReprintWidget.YES if action == "resume" else ReprintWidget.NO,
            ctx,
        )
