"""Dark canvas print-finished summary page."""

from __future__ import annotations

from ...compat.sv08max.pages import FinishWidget, Page
from ...formatting import format_duration_compact
from ...screens.base import ScreenContext
from ...screens.finish import FinishScreen as StockFinishScreen
from ...ui.draw import fill, text_font
from .common.dialogs import (
    BUTTON_LEFT,
    BUTTON_RIGHT,
    DialogButton,
    DialogScreen,
)
from .common.style import (
    ACCENT,
    BORDER,
    MUTED,
    PANEL,
    TEXT,
    outline,
)

_FILE_CARD = (12, 58, 456, 54)
_TIME_CARD = (12, 120, 456, 58)


class FinishScreen(DialogScreen, StockFinishScreen):
    page = Page.PRINT_FINISH
    title = "PRINT FINISHED"
    accent = ACCENT
    border = ACCENT
    buttons = (
        DialogButton("reprint", BUTTON_LEFT, "PRINT AGAIN", primary=True),
        DialogButton("done", BUTTON_RIGHT, "DONE"),
    )

    def _duration(self) -> float:
        return self.state.total_duration or self.state.print_duration

    def _dialog_key(self) -> object:
        return self.state.filename, self._duration()

    def _draw_card(
        self, rect: tuple[int, int, int, int], label: str
    ) -> None:
        x, y, w, h = rect
        fill(self.panel, x, y, w, h, PANEL)
        outline(self.panel, x, y, w, h, BORDER)
        text_font(self.panel, x + 10, y + 6, w - 20, 10, label, MUTED, PANEL, 1, 0)

    def _draw_body(self) -> None:
        self._draw_card(_FILE_CARD, "FILE")
        self._draw_card(_TIME_CARD, "TIME TAKEN")
        text_font(
            self.panel,
            _FILE_CARD[0] + 10,
            _FILE_CARD[1] + 22,
            _FILE_CARD[2] - 20,
            22,
            self.state.filename or "-",
            TEXT,
            PANEL,
            2,
            0,
        )
        text_font(
            self.panel,
            _TIME_CARD[0] + 10,
            _TIME_CARD[1] + 22,
            _TIME_CARD[2] - 20,
            24,
            format_duration_compact(self._duration()),
            ACCENT,
            PANEL,
            2,
            0,
        )

    def _activate(self, action: str, ctx: ScreenContext) -> None:
        widget = (
            FinishWidget.REPRINT
            if action == "reprint"
            else FinishWidget.DONE
        )
        self.handle_component(widget, ctx)
